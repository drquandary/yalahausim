"""FastAPI backend for the Yalahau Maya Wetland Simulation.

Serves WebSocket events from a Concordia simulation.
Frontend connects to ws://localhost:8888/ws
"""

from __future__ import annotations

import asyncio
import json
import logging
from typing import Any

from fastapi import FastAPI, WebSocket, WebSocketDisconnect
from fastapi.middleware.cors import CORSMiddleware

from backend import config
from backend.concordia_layer.configs.base_scenario import create_base_config
from backend.concordia_layer.lm_factory import LMFactory
from backend.concordia_layer.simulation_manager import LOCATION_GRID, SimulationManager


logging.basicConfig(level=logging.INFO)

app = FastAPI(title="Yalahau Wetland Simulation")

app.add_middleware(
    CORSMiddleware,
    allow_origins=config.CORS_ORIGINS,
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

lm_factory = LMFactory()
sim_manager = SimulationManager(lm_factory)

_connections: list[WebSocket] = []
_current_sim_id: str | None = None
_is_running = False


async def _broadcast(data: dict[str, Any]) -> None:
    dead_connections: list[WebSocket] = []
    payload = json.dumps(data)
    for websocket in _connections:
        try:
            await websocket.send_text(payload)
        except Exception:
            dead_connections.append(websocket)
    for websocket in dead_connections:
        if websocket in _connections:
            _connections.remove(websocket)


def _concordia_event_to_frontend(event: dict[str, Any], tick: int) -> dict[str, Any]:
    """Translate a Concordia update into the schema expected by the frontend."""
    snapshot = event.get("snapshot", {})
    agent_positions = event.get("agent_positions", {})

    season_data = snapshot.get("season", {})
    season_name = season_data.get("season", "dry")
    frontend_season = "wet" if "wet" in season_name else "dry"
    rainfall = season_data.get("rainfall_mm", 50)
    precipitation = int(min(100, rainfall))

    cells = snapshot.get("cells", [])

    resources = snapshot.get("resources", {})
    inventories = resources.get("inventories", resources) if isinstance(resources, dict) else {}
    total_food = sum(
        value.get("food_stores", 0) if isinstance(value, dict) else 0
        for value in inventories.values()
    )

    agents: list[dict[str, Any]] = []
    for name, position in agent_positions.items():
        grid = position.get("grid", [10, 10])
        agent_resources = inventories.get(name, {}) if isinstance(inventories, dict) else {}
        periphyton = (
            int(agent_resources.get("periphyton", 0))
            if isinstance(agent_resources, dict)
            else 0
        )
        calories = (
            int(agent_resources.get("food_stores", 0))
            if isinstance(agent_resources, dict)
            else 0
        )

        agents.append(
            {
                "id": f"agent_{name.lower()}",
                "name": name,
                "x": grid[0] if len(grid) > 0 else 10,
                "y": grid[1] if len(grid) > 1 else 10,
                "health": position.get("health", 80),
                "action": str(position.get("action", "observing"))[:80],
                "strategy": position.get("strategy", "periphyton"),
                "life_stage": "adult",
                "age": 30,
                "site_name": position.get("location", ""),
                "site_id": "",
                "calories_produced": calories,
                "inventory": {
                    "periphyton": periphyton,
                    "rock": 0,
                },
                "caregiver_id": "",
            }
        )

    populations = snapshot.get(
        "populations",
        {"Makabil": 50, "Tisil": 30, "Yalahau": 40},
    )
    infrastructure = snapshot.get("infrastructure", {})
    sites: list[dict[str, Any]] = []
    for index, (site_name, population) in enumerate(populations.items()):
        grid = LOCATION_GRID.get(site_name, [10, 10])
        agriculture_level = int(infrastructure.get("raised_fields", 80))
        food = 0
        if isinstance(inventories, dict):
            for agent_name, agent_inventory in inventories.items():
                location = agent_positions.get(agent_name, {}).get("location", "")
                if location == site_name and isinstance(agent_inventory, dict):
                    food += agent_inventory.get("food_stores", 0)

        sites.append(
            {
                "id": f"site_{index}",
                "name": site_name,
                "x": grid[0],
                "y": grid[1],
                "population": population,
                "food_stores": float(food or 100),
                "agriculture_level": agriculture_level,
                "buildings": {
                    "huts": max(2, population // 5),
                    "granary": 1 if population > 20 else 0,
                    "temple": 1 if population > 30 else 0,
                    "garden": 1,
                },
                "trade_partners": [],
            }
        )

    metrics = {
        "swidden_calories": int(total_food * 0.4),
        "periphyton_calories": int(total_food * 0.6),
        "swidden_population": len(
            [agent for agent in agents if agent["strategy"] == "swidden"]
        ),
        "periphyton_population": len(
            [agent for agent in agents if agent["strategy"] == "periphyton"]
        ),
        "total_trade_events": 0,
        "births": 0,
        "deaths": 0,
    }

    return {
        "type": "state_update",
        "tick": tick,
        "agents": agents,
        "sites": sites,
        "environment": {
            "season": frontend_season,
            "precipitation": precipitation,
            "cells": cells,
            "metrics": metrics,
        },
    }


async def _run_concordia() -> None:
    """Create and run a Concordia simulation, streaming updates to clients."""
    global _current_sim_id, _is_running

    config_obj = create_base_config(max_steps=50)
    sim_id = sim_manager.create_simulation(config_obj)
    _current_sim_id = sim_id
    _is_running = True

    tick_counter = 0

    async def _on_event(event: dict[str, Any]) -> None:
        nonlocal tick_counter
        if event.get("type") == "step_update":
            tick_counter += 1
            await _broadcast(_concordia_event_to_frontend(event, tick_counter))
        elif event.get("type") in {"simulation_complete", "simulation_error"}:
            await _broadcast({"type": event["type"], "tick": tick_counter})

    try:
        await sim_manager.run_simulation(
            sim_id,
            event_callback=_on_event,
            max_steps=50,
        )
    except Exception as exc:
        logging.error("Concordia simulation error: %s", exc)
        await _broadcast({"type": "error", "message": str(exc)})
    finally:
        _is_running = False


@app.get("/")
async def root() -> dict[str, str]:
    return {"status": "Yalahau Simulator Backend Running"}


@app.get("/health")
async def health() -> dict[str, Any]:
    return {"status": "ok", "running": _is_running, "simulation_id": _current_sim_id}


@app.websocket("/ws")
async def ws_endpoint(websocket: WebSocket) -> None:
    global _is_running

    await websocket.accept()
    _connections.append(websocket)

    try:
        while True:
            message = await websocket.receive_text()
            data = json.loads(message)
            command = data.get("command")

            if not command and data.get("type") == "command":
                command = data.get("action")

            if command == "start" and not _is_running:
                asyncio.create_task(_run_concordia())
                await websocket.send_text(json.dumps({"status": "started"}))
            elif command == "pause":
                await websocket.send_text(
                    json.dumps(
                        {"status": "paused (not implemented for Concordia run loop)"}
                    )
                )
            elif command == "reset":
                _is_running = False
                await websocket.send_text(json.dumps({"status": "resetting"}))
            elif command == "step":
                await websocket.send_text(
                    json.dumps({"status": "manual stepping is not supported"})
                )
            elif command == "load_config":
                await websocket.send_text(
                    json.dumps({"status": "runtime config loading is not supported"})
                )
    except WebSocketDisconnect:
        pass
    except Exception as exc:
        logging.error("WebSocket error: %s", exc)
    finally:
        if websocket in _connections:
            _connections.remove(websocket)
