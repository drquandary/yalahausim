"""Base scenario configuration factory for the Yalahau simulation.

Creates a Concordia Config with Maya settler agents and the Yalahau
wetland Game Master, seeded with formative memories about the region.
"""

from __future__ import annotations

from typing import Any

from concordia.typing import prefab as prefab_lib

from backend.concordia_layer.prefabs.maya_settler import MayaSettlerPrefab
from backend.concordia_layer.prefabs.wetland_gm import WetlandGMPrefab


# Shared memories injected into all agents via formative memory initializer
SHARED_MEMORIES = [
    "The Yalahau wetlands contain 174 freshwater springs fed by underground limestone aquifers.",
    "Raised agricultural fields are built on 3-meter square blocks rising 1-2 meters above the water.",
    "Canals 1 meter wide connect the raised fields and manage water flow between them.",
    "The dry season lasts from January to May. Water must be carefully conserved during these months.",
    "During the wet season from June to December, heavy rains can flood low-lying fields.",
    "Periphyton, the nitrogen-rich algae growing on wetland surfaces, is a valuable food supplement.",
    "Check dams built across drainage channels retain water during dry periods.",
    "Maize, cassava, squash, avocado, and amaranth are the primary crops of the raised fields.",
    "Fish, turtles, and mollusks from the wetland waterways supplement the community diet.",
    "The community must cooperate to maintain canals, check dams, and raised fields.",
    "Cenote springs in the limestone provide the most reliable year-round freshwater.",
    "Medicinal plants gathered from the forest edge treat illness and injury.",
    "Stone, wood, and thatch are the primary building materials for homes and infrastructure.",
    # Trade & inter-settlement knowledge
    "Three settlements share the Yalahau wetland region: Yalahau, Makabil, and Tisil.",
    "Yalahau sits near the northwest cenote and controls the best freshwater access.",
    "Makabil in the southeast has the richest upland soils and produces surplus maize and root crops.",
    "Tisil in the northeast has the densest forest and trades timber, thatch, and medicinal plants.",
    "Trade between settlements is essential — each produces what the others lack.",
    "Makabil regularly trades surplus food with Tisil for building materials and timber.",
    "Yalahau trades cenote water and fish for Makabil's maize during dry months.",
    "The path between any two settlements takes half a day's walk through the wetland margins.",
    "Traders carry goods in woven baskets along established paths between settlements.",
]

# Default agent configurations — distributed across all 3 settlements
DEFAULT_AGENTS = [
    {
        "name": "Ahkin",
        "goal": "Ensure the raised fields produce enough food to feed the settlement through the dry season",
        "role": "farmer",
        "settlement": "Makabil",
        "background": (
            "Ahkin has tended the raised fields of Makabil since childhood. "
            "He knows the soil intimately and can predict crop yields by "
            "observing the color of the earth and the height of the water."
        ),
    },
    {
        "name": "Ixchel",
        "goal": "Maintain the canal and check dam system to protect the settlement from drought and flood",
        "role": "water_engineer",
        "settlement": "Makabil",
        "background": (
            "Ixchel learned water management from her grandmother, who built "
            "the first check dams near Makabil. She understands how water "
            "flows through the limestone karst and can predict flooding."
        ),
    },
    {
        "name": "Kukulkan",
        "goal": "Coordinate trade between settlements and plan community survival through seasonal challenges",
        "role": "leader",
        "settlement": "Yalahau",
        "background": (
            "Kukulkan is the elder leader at Yalahau, the central settlement. "
            "He has seen many dry seasons and wet seasons, and organizes trade "
            "caravans between Yalahau, Makabil, and Tisil. He knows what each "
            "settlement needs and what it can offer."
        ),
    },
    {
        "name": "Kaan",
        "goal": "Supply the settlement with fish and freshwater, and trade surplus with neighboring communities",
        "role": "fisher",
        "settlement": "Yalahau",
        "background": (
            "Kaan is the best fisher at Yalahau. He knows every cenote spring "
            "and wetland channel. During dry months he trades fresh fish and "
            "cenote water with Makabil and Tisil for maize and building materials."
        ),
    },
    {
        "name": "Naom",
        "goal": "Gather forest resources and manage trade with neighboring settlements for food and water",
        "role": "farmer",
        "settlement": "Tisil",
        "background": (
            "Naom tends Tisil's upland gardens and harvests timber and thatch "
            "from the dense northeastern forest. She organizes regular trade "
            "trips to Makabil for maize and to Yalahau for fresh cenote water."
        ),
    },
]

# Default premise for the simulation
DEFAULT_PREMISE = (
    "It is the beginning of the dry season in the Yalahau wetlands of "
    "northern Quintana Roo. Three Maya settlements — Yalahau, Makabil, and "
    "Tisil — ring the central wetland, each on elevated upland ground near "
    "cenote springs. The raised fields still hold moisture from the last "
    "rains, but water levels are dropping. Each settlement has different "
    "strengths: Yalahau controls the best cenote water, Makabil has the "
    "richest farmland, and Tisil has the densest forest for building materials. "
    "Trade between settlements is vital for survival. The elders have "
    "gathered to discuss the season's priorities."
)


def create_base_config(
    agents: list[dict[str, str]] | None = None,
    start_year: int = -200,
    start_month: int = 1,
    step_duration_days: int = 7,
    drought_severity: float = 0.0,
    max_steps: int = 50,
    premise: str | None = None,
    premise_addon: str | None = None,
) -> prefab_lib.Config:
    """Create a Concordia Config for the base Yalahau scenario.

    Args:
        agents: List of agent parameter dicts. Defaults to 3 agents.
        start_year: Simulation start year (negative = BCE).
        start_month: Starting month (1-12).
        step_duration_days: Days per simulation step.
        drought_severity: 0.0 (normal) to 1.0 (extreme drought).
        max_steps: Maximum simulation steps.
        premise: Opening narrative. Defaults to DEFAULT_PREMISE.

    Returns:
        A prefab_lib.Config ready to pass to Simulation().
    """
    agent_configs = agents or DEFAULT_AGENTS
    player_names = [a["name"] for a in agent_configs]

    # Register prefabs
    prefabs: dict[str, prefab_lib.Prefab] = {
        "maya_settler": MayaSettlerPrefab(),
        "wetland_gm": WetlandGMPrefab(),
    }

    # Create entity instances
    instances: list[prefab_lib.InstanceConfig] = []

    for agent_cfg in agent_configs:
        instances.append(
            prefab_lib.InstanceConfig(
                prefab="maya_settler",
                role=prefab_lib.Role.ENTITY,
                params=agent_cfg,
            )
        )

    # Main game master
    instances.append(
        prefab_lib.InstanceConfig(
            prefab="wetland_gm",
            role=prefab_lib.Role.GAME_MASTER,
            params={
                "name": "Yalahau Wetland Rules",
                "start_year": start_year,
                "start_month": start_month,
                "step_duration_days": step_duration_days,
                "drought_severity": drought_severity,
                "player_names": player_names,
            },
        )
    )

    full_premise = premise or DEFAULT_PREMISE
    if premise_addon:
        full_premise += "\n" + premise_addon

    return prefab_lib.Config(
        prefabs=prefabs,
        instances=instances,
        default_premise=full_premise,
        default_max_steps=max_steps,
    )
