"""Manages Concordia simulation lifecycle, streaming events via callbacks."""

from __future__ import annotations

import asyncio
import dataclasses
import hashlib
import logging
import time
import uuid
from typing import Any, Callable

logger = logging.getLogger(__name__)

from concordia.prefabs.simulation import generic as simulation_generic
from concordia.typing import prefab as prefab_lib

from backend.concordia_layer.lm_factory import LMFactory


# Named locations → [lat, lng] for map display
LOCATION_COORDS: dict[str, list[float]] = {
    "Makabil": [20.85, -87.45],
    "Tisil": [20.9, -87.4],
    "Yalahau": [20.88, -87.38],
    "Western Wetland": [20.86, -87.44],
    "Central Wetland": [20.88, -87.4],
    "Southern Wetland": [20.84, -87.36],
    "Northern Spring": [20.91, -87.42],
    "Wetland Fields": [20.865, -87.42],
    "Forest Edge": [20.83, -87.41],
    "Cenote Springs": [20.905, -87.415],
    "Canal System": [20.87, -87.43],
}

# Named locations → grid (x, y) for canvas map
# Settlements are on UPLAND (outside the central wetland circle), near cenotes
LOCATION_GRID: dict[str, list[int]] = {
    "Yalahau": [3, 3],       # NW upland, near cenote at (3,3)
    "Makabil": [16, 16],     # SE upland, near cenote at (17,15)
    "Tisil": [17, 4],        # NE upland, near cenote at (12,4)
    "Western Wetland": [6, 10],
    "Central Wetland": [10, 10],
    "Southern Wetland": [14, 14],
    "Northern Spring": [10, 3],
    "Wetland Fields": [8, 11],
    "Forest Edge": [2, 16],
    "Cenote Springs": [17, 15],
    "Canal System": [7, 12],
}

# Agent roles → strategy labels for hypothesis display
ROLE_STRATEGY: dict[str, str] = {
    "farmer": "periphyton",
    "water_engineer": "periphyton",
    "leader": "periphyton",
    "fisher": "periphyton",
}

# Action keywords → map location.
# When the LLM narrative describes an action, these keywords determine
# where the agent should appear on the map. Checked in order; first match wins.
# This is the ONLY system that places agents — narrative drives position.
_ACTION_TO_LOCATION: list[tuple[list[str], str]] = [
    # Settlement names — agent is AT that settlement
    (["makabil"], "Makabil"),
    (["tisil", "t'isil"], "Tisil"),
    (["yalahau"], "Yalahau"),
    # Water infrastructure
    (["check dam", "dam repair", "dam inspect"], "Canal System"),
    (["canal", "irrigation", "water channel"], "Canal System"),
    (["reservoir", "water storage"], "Canal System"),
    (["cenote", "freshwater spring", "spring water", "water level"], "Cenote Springs"),
    # Agriculture
    (["raised field", "field repair", "planting", "sowing"], "Wetland Fields"),
    (["harvest", "crop", "maize", "cassava", "milpa"], "Wetland Fields"),
    (["periphyton", "algae"], "Western Wetland"),
    # Fishing & foraging
    (["fish", "fishing", "catch", "net", "turtle", "mollusk"], "Western Wetland"),
    (["gather", "forag", "medicinal plant"], "Forest Edge"),
    (["timber", "thatch", "wood", "lumber"], "Forest Edge"),
    # Trade & travel
    (["trade", "caravan", "barter", "exchang", "negotiat"], None),  # keep narrative loc
    (["meeting", "council", "summon", "assembl"], None),  # keep narrative loc
]

GRID_SIZE = 20


def _build_grid_cells(season: str | None, infrastructure: dict | None) -> list[dict]:
    """Generate a 20x20 grid of environment cells for canvas visualization."""
    cells = []
    infra = infrastructure or {}
    is_wet = season in ("wet", "transition_to_wet")

    for x in range(GRID_SIZE):
        for y in range(GRID_SIZE):
            zone_type = 0  # Default: Upland

            # Central wetland zone (El Eden-inspired)
            if (x - 10) ** 2 + (y - 10) ** 2 < 45:
                zone_type = 1  # Wetland

            # Cenotes at fixed locations
            elif (x == 3 and y == 3) or (x == 17 and y == 15) or (x == 12 and y == 4):
                zone_type = 2  # Cenote

            # Canal system cells
            elif 6 <= x <= 8 and 11 <= y <= 13:
                zone_type = 1  # Canals are wetland-type

            inundated = zone_type == 1 and is_wet
            periphyton = 0
            fertility = 0

            if zone_type == 1:
                # Periphyton grows in dry wetland fringes
                if not inundated:
                    periphyton = min(5, int((infra.get("raised_fields", 70) / 20)))
                else:
                    periphyton = 1
            elif zone_type == 0:
                fertility = 80  # Upland forest fertility

            cells.append({
                "x": x,
                "y": y,
                "type": zone_type,
                "inundated": inundated,
                "resources": {"periphyton": periphyton},
                "fertility": fertility,
            })

    return cells


@dataclasses.dataclass
class SimulationRun:
    """State for a single simulation run."""

    simulation_id: str
    config: prefab_lib.Config
    scenario_params: dict[str, Any]
    simulation: simulation_generic.Simulation | None = None
    status: str = "created"  # created, running, paused, completed, error
    step: int = 0
    logs: list[dict[str, Any]] = dataclasses.field(default_factory=list)
    metrics: list[dict[str, Any]] = dataclasses.field(default_factory=list)
    error: str | None = None


class SimulationManager:
    """Manages creation, execution, and monitoring of simulations."""

    def __init__(self, lm_factory: LMFactory):
        self._lm_factory = lm_factory
        self._runs: dict[str, SimulationRun] = {}

    def create_simulation(
        self,
        config: prefab_lib.Config,
        scenario_params: dict[str, Any] | None = None,
    ) -> str:
        """Create a new simulation. Returns simulation_id."""
        sim_id = str(uuid.uuid4())[:8]
        model = self._lm_factory.create_model()
        embedder = self._lm_factory.create_embedder()

        sim = simulation_generic.Simulation(
            config=config,
            model=model,
            embedder=embedder,
        )

        run = SimulationRun(
            simulation_id=sim_id,
            config=config,
            scenario_params=scenario_params or {},
            simulation=sim,
        )
        self._runs[sim_id] = run
        return sim_id

    def _extract_state_snapshot(self, run: SimulationRun) -> dict[str, Any]:
        """Extract visualization state from GM components after each step."""
        snapshot: dict[str, Any] = {}
        try:
            gm_list = run.simulation.game_masters
            if not gm_list:
                return snapshot
            gm = gm_list[0]
            components = gm._context_components

            # Seasonal state
            env_ctx = components.get("EnvironmentContext")
            if env_ctx and hasattr(env_ctx, "_seasonal"):
                s = env_ctx._seasonal.get_state_snapshot()
                snapshot["season"] = dataclasses.asdict(s)

            # Infrastructure & population
            if env_ctx and hasattr(env_ctx, "_wetland"):
                snapshot["infrastructure"] = env_ctx._wetland.get_infrastructure()
                snapshot["populations"] = env_ctx._wetland.get_populations()

            # Resources from Inventory
            resources_comp = components.get("Resources")
            if resources_comp:
                res_state = resources_comp.get_state()
                snapshot["resources"] = res_state

            # Generate grid cells for canvas map
            season_name = snapshot.get("season", {}).get("season")
            snapshot["cells"] = _build_grid_cells(
                season_name, snapshot.get("infrastructure")
            )

        except Exception:
            pass  # Don't crash the simulation if snapshot extraction fails

        return snapshot

    def _extract_agent_positions(
        self, run: SimulationRun
    ) -> dict[str, dict[str, Any]]:
        """Parse agent locations from recent log/action text via keyword matching."""
        positions: dict[str, dict[str, Any]] = {}

        # Default all agents to their settlement
        for inst in run.config.instances:
            if inst.role.name == "ENTITY":
                name = inst.params.get("name", "")
                settlement = inst.params.get("settlement", "Makabil")
                role = inst.params.get("role", "farmer")
                positions[name] = {
                    "location": settlement,
                    "coords": LOCATION_COORDS.get(settlement, [20.85, -87.4]),
                    "grid": LOCATION_GRID.get(settlement, [10, 10]),
                    "action": "",
                    "role": role,
                    "strategy": ROLE_STRATEGY.get(role, "periphyton"),
                    "health": 100,
                }

        # Search recent raw log entries for location keywords + action per agent.
        # Concordia raw_log entries have:
        #   - "Entity [Name]" keys with component data (questions/answers)
        #   - "GM --- Event: ..." keys with the actual event narratives
        #   - "Summary" key with overall step summary
        recent_logs = run.logs[-30:] if run.logs else []
        for name in positions:
            name_lower = name.lower()
            entity_key = f"Entity [{name}]"
            best_location = None
            best_action = ""

            for log_entry in reversed(recent_logs):
                if best_location and best_action:
                    break

                data = log_entry.get("data")
                if not isinstance(data, dict):
                    continue

                # 1) Check Event keys — these contain the actual GM narratives
                #    Key format: "GM Name --- Event: <narrative text>"
                if not best_action:
                    for key in data.keys():
                        if "Event:" in key and name_lower in key.lower():
                            # The key itself contains the narrative after "Event:"
                            event_text = key.split("Event:")[-1].strip()
                            if len(event_text) > 10:
                                best_action = event_text[:150]
                                break

                # 2) Check Summary key for this agent
                if not best_action:
                    summary = data.get("Summary", "")
                    if summary and name_lower in summary.lower():
                        best_action = summary[:150].strip()

                # 3) Infer location from action text using keyword mapping.
                #    This maps what the agent IS DOING to where they appear
                #    on the map, keeping narrative and position in sync.
                #    We check both the Event narrative (after "Event:") and
                #    the best_action text. We skip the GM name prefix
                #    (e.g. "Yalahau Wetland Rules ---") to avoid false matches.
                if not best_location:
                    texts_to_check = []
                    # Collect Event narrative text (after "Event:")
                    for key in data.keys():
                        key_str = str(key)
                        if "Event:" in key_str and name_lower in key_str.lower():
                            narrative = key_str.split("Event:")[-1].strip().lower()
                            if narrative:
                                texts_to_check.append(narrative)
                    # Also check best_action
                    if best_action:
                        texts_to_check.append(best_action.lower())

                    for text in texts_to_check:
                        for keywords, loc_name in _ACTION_TO_LOCATION:
                            for kw in keywords:
                                if kw in text:
                                    if loc_name is not None:
                                        best_location = loc_name
                                    # loc_name=None → keep at settlement
                                    # (trade, meetings — agent stays put)
                                    break
                            if best_location:
                                break
                        if best_location:
                            break

            if best_location:
                positions[name]["location"] = best_location
                positions[name]["coords"] = LOCATION_COORDS.get(
                    best_location, positions[name]["coords"]
                )
                positions[name]["grid"] = LOCATION_GRID.get(
                    best_location, positions[name]["grid"]
                )
            if best_action:
                positions[name]["action"] = best_action

        # Derive health from resource levels + add grid jitter
        snapshot = self._extract_state_snapshot(run) if run.simulation else {}
        resources = snapshot.get("resources", {})
        if isinstance(resources, dict):
            inventories = resources.get("inventories", resources)
            for name in positions:
                agent_res = inventories.get(name, {})
                if isinstance(agent_res, dict):
                    food = agent_res.get("food_stores", 500)
                    positions[name]["health"] = max(0, min(100, int(food / 5)))

        # Add small deterministic jitter so agents at the same location
        # don't stack perfectly on top of each other
        for name in positions:
            base_grid = positions[name]["grid"]
            # Hash name to get consistent per-agent offset
            h = int(hashlib.md5(name.encode()).hexdigest()[:4], 16)
            dx = ((h % 5) - 2) * 0.3  # -0.6 to +0.6
            dy = (((h >> 4) % 5) - 2) * 0.3
            positions[name]["grid"] = [
                base_grid[0] + dx,
                base_grid[1] + dy,
            ]

        return positions

    async def run_simulation(
        self,
        simulation_id: str,
        event_callback: Callable[[dict[str, Any]], Any] | None = None,
        max_steps: int | None = None,
    ) -> dict[str, Any]:
        """Run a simulation, streaming events via callback."""
        run = self._runs.get(simulation_id)
        if run is None:
            raise ValueError(f"Simulation {simulation_id} not found")

        run.status = "running"
        steps = max_steps or run.config.default_max_steps

        # Capture the running event loop BEFORE entering the thread
        main_loop = asyncio.get_running_loop()

        # Track how many raw_log entries we've already processed
        _seen_raw_log_count = 0

        def _on_checkpoint(state: dict[str, Any]) -> None:
            """Called by Concordia from thread after each step."""
            nonlocal _seen_raw_log_count
            run.step = state.get("checkpoint_counter", run.step + 1)

            # Parse the raw_log from Concordia state — this contains
            # Entity [Name] entries with actual agent actions.
            # Each checkpoint includes ALL entries from the start, so
            # we only process new ones.
            raw_log_entries = state.get("raw_log", [])
            if isinstance(raw_log_entries, list):
                new_entries = raw_log_entries[_seen_raw_log_count:]
                for step_entry in new_entries:
                    if not isinstance(step_entry, dict):
                        continue
                    raw_entry = {"type": "raw_state", "data": {}, "message": ""}
                    for key, val in step_entry.items():
                        key_str = str(key)
                        val_str = str(val)
                        raw_entry["data"][key_str] = val_str[:2000]
                        raw_entry["message"] += " " + val_str[:500]
                    if raw_entry["data"]:
                        run.logs.append(raw_entry)
                _seen_raw_log_count = len(raw_log_entries)

            logger.info(
                "Step %d: %d new raw_log entries, total logs: %d",
                run.step,
                len(raw_log_entries[_seen_raw_log_count:]) if isinstance(raw_log_entries, list) else 0,
                len(run.logs),
            )

            # Extract detailed state snapshot
            snapshot = self._extract_state_snapshot(run)
            agent_positions = self._extract_agent_positions(run)

            entry = {
                "type": "step_update",
                "simulation_id": simulation_id,
                "step": run.step,
                "timestamp": time.time(),
                "snapshot": snapshot,
                "agent_positions": agent_positions,
            }
            run.logs.append(entry)

            if event_callback:
                asyncio.run_coroutine_threadsafe(
                    event_callback(entry), main_loop
                )

        try:
            raw_log = await main_loop.run_in_executor(
                None,
                lambda: run.simulation.play(
                    max_steps=steps,
                    return_html_log=False,
                    get_state_callback=_on_checkpoint,
                ),
            )
            run.status = "completed"

            result = {
                "simulation_id": simulation_id,
                "status": "completed",
                "steps_run": run.step,
                "log_entries": len(run.logs),
            }

            # Parse raw log entries into structured events
            if isinstance(raw_log, list):
                for entry in raw_log:
                    log_entry = {"type": "raw", "data": dict(entry)}
                    run.logs.append(log_entry)
                    if event_callback:
                        await event_callback(log_entry)
                result["raw_log_entries"] = len(raw_log)

            if event_callback:
                await event_callback(
                    {"type": "simulation_complete", **result}
                )

            return result

        except Exception as e:
            run.status = "error"
            run.error = str(e)
            if event_callback:
                await event_callback(
                    {
                        "type": "simulation_error",
                        "simulation_id": simulation_id,
                        "error": str(e),
                    }
                )
            raise

    def get_run(self, simulation_id: str) -> SimulationRun | None:
        return self._runs.get(simulation_id)

    def list_runs(self) -> list[dict[str, Any]]:
        return [
            {
                "simulation_id": r.simulation_id,
                "status": r.status,
                "step": r.step,
                "scenario_params": r.scenario_params,
            }
            for r in self._runs.values()
        ]
