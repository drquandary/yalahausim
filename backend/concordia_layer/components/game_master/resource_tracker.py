"""Yalahau-specific resource tracker built on Concordia's Inventory component.

Tracks per-settlement resources using the existing Inventory's LLM-mediated
chain-of-thought reasoning to determine whether events cause resource changes.
"""

from __future__ import annotations

import datetime
from typing import Callable, Mapping, Sequence

import numpy as np
from concordia.components.game_master import inventory as inventory_component
from concordia.language_model import language_model


# Yalahau resource types
YALAHAU_ITEM_TYPES: Sequence[inventory_component.ItemTypeConfig] = [
    inventory_component.ItemTypeConfig(
        name="food_stores", minimum=0, maximum=10_000
    ),
    inventory_component.ItemTypeConfig(
        name="water_reserves", minimum=0, maximum=50_000
    ),
    inventory_component.ItemTypeConfig(
        name="building_materials",
        minimum=0,
        maximum=5_000,
        force_integer=True,
    ),
    inventory_component.ItemTypeConfig(
        name="labor_hours", minimum=0, maximum=500
    ),
    inventory_component.ItemTypeConfig(
        name="fish_catch", minimum=0, maximum=2_000
    ),
    inventory_component.ItemTypeConfig(
        name="periphyton", minimum=0, maximum=1_000
    ),
    inventory_component.ItemTypeConfig(
        name="medicinal_plants",
        minimum=0,
        maximum=500,
        force_integer=True,
    ),
]

CHAIN_OF_THOUGHT_PREFIX = (
    "Considering the action and the Yalahau wetland context, determine "
    "what resources were gained or lost. Think about agricultural yields, "
    "water consumption, material usage, labor expenditure, fishing returns, "
    "periphyton harvesting, and medicinal plant gathering."
)


def default_initial_endowments(
    player_names: Sequence[str],
) -> dict[str, dict[str, float]]:
    """Reasonable starting resources for each settlement agent."""
    endowments: dict[str, dict[str, float]] = {}
    for name in player_names:
        endowments[name] = {
            "food_stores": 500.0,
            "water_reserves": 5_000.0,
            "building_materials": 200,
            "labor_hours": 100.0,
            "fish_catch": 50.0,
            "periphyton": 30.0,
            "medicinal_plants": 20,
        }
    return endowments


def create_resource_tracker(
    model: language_model.LanguageModel,
    player_names: Sequence[str],
    clock_now: Callable[[], datetime.datetime],
    initial_endowments: dict[str, dict[str, float]] | None = None,
) -> inventory_component.Inventory:
    """Create an Inventory configured with Yalahau resource types.

    This reuses Concordia's existing Inventory component which already
    handles LLM chain-of-thought reasoning for resource changes.
    """
    endowments = initial_endowments or default_initial_endowments(
        player_names
    )

    return inventory_component.Inventory(
        model=model,
        item_type_configs=YALAHAU_ITEM_TYPES,
        player_initial_endowments=endowments,
        clock_now=clock_now,
        chain_of_thought_prefix=CHAIN_OF_THOUGHT_PREFIX,
        pre_act_label="Settlement Resources",
    )
