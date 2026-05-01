"""Aggregate wetland environment state summary for LLM context.

Reads from SeasonalCycleComponent and other GM components to produce
a unified natural-language environmental narrative.
"""

from __future__ import annotations

from typing import Any

from concordia.typing import entity as entity_lib
from concordia.typing import entity_component

from backend.concordia_layer.components.game_master.seasonal_cycle import (
    SeasonalCycleComponent,
)


# Location descriptions for the Yalahau region
YALAHAU_LOCATIONS = {
    "Makabil": (
        "A Late Preclassic settlement on the southeast uplands with the "
        "richest farmland in the region. Produces surplus maize, cassava, "
        "and root crops. Trades food for water and building materials."
    ),
    "Tisil": (
        "A Postclassic settlement on the northeast uplands near dense "
        "forest. Controls timber, thatch, and medicinal plant harvesting. "
        "Trades building materials for food and freshwater."
    ),
    "Yalahau": (
        "A multi-period occupation site on the northwest uplands near the "
        "best cenote springs. Controls the most reliable freshwater supply. "
        "Trades water and fish for food and building materials."
    ),
    "Wetland Fields": (
        "The raised agricultural fields built on 3-meter square blocks "
        "rising 1-2 meters above the water, separated by 1-meter canals."
    ),
    "Forest Edge": (
        "The boundary between managed wetlands and the surrounding tropical "
        "forest. Source of timber, thatch, and medicinal plants."
    ),
    "Cenote Springs": (
        "Natural freshwater springs in the limestone karst. Critical water "
        "sources during the dry season when wetland levels drop."
    ),
}

# Trade routes between settlements
TRADE_ROUTES = {
    ("Yalahau", "Makabil"): "Half a day's walk along the western wetland margin.",
    ("Yalahau", "Tisil"): "Half a day's walk along the northern upland path.",
    ("Makabil", "Tisil"): "Half a day's walk through the eastern forest edge.",
}

# Settlement resource specializations
SETTLEMENT_RESOURCES = {
    "Yalahau": {"surplus": ["freshwater", "fish"], "needs": ["maize", "timber"]},
    "Makabil": {"surplus": ["maize", "cassava", "root crops"], "needs": ["freshwater", "timber"]},
    "Tisil": {"surplus": ["timber", "thatch", "medicinal plants"], "needs": ["maize", "freshwater"]},
}


class WetlandEnvironmentState(entity_component.ContextComponent):
    """Aggregates environmental state into a narrative for LLM context."""

    def __init__(
        self,
        seasonal_component: SeasonalCycleComponent,
        settlement_populations: dict[str, int] | None = None,
        pre_act_label: str = "\nYalahau Wetland Environment",
    ):
        super().__init__()
        self._seasonal = seasonal_component
        self._populations = settlement_populations or {
            "Makabil": 50,
            "Tisil": 30,
            "Yalahau": 40,
        }
        self._pre_act_label = pre_act_label

        # Infrastructure health (0-100)
        self._infrastructure: dict[str, float] = {
            "raised_fields": 80.0,
            "canals": 75.0,
            "check_dams": 70.0,
            "reservoirs": 65.0,
        }

    def pre_act(self, action_spec: entity_lib.ActionSpec) -> str:
        snap = self._seasonal.get_state_snapshot()

        # Water conditions based on season
        if snap.season == "dry":
            water_desc = (
                "Water levels in the wetlands are low. The cenote springs "
                "remain the most reliable water source. Canals are partially "
                "dry and check dams hold only modest reserves."
            )
        elif snap.season == "wet":
            water_desc = (
                "The wetlands are full and some low-lying fields are at risk "
                "of flooding. Canals are flowing well and distributing water "
                "across the raised field system."
            )
        elif snap.season == "transition_to_wet":
            water_desc = (
                "Water levels are at their lowest but the first rains bring "
                "hope. The community prepares canals and fields for the "
                "coming wet season."
            )
        else:
            water_desc = (
                "Rains are tapering off. The community works to retain water "
                "in reservoirs and behind check dams for the approaching "
                "dry months."
            )

        # Infrastructure summary
        infra_lines = []
        for name, health in self._infrastructure.items():
            status = (
                "good condition"
                if health > 70
                else "needs repair" if health > 40 else "deteriorating"
            )
            infra_lines.append(f"  {name}: {status} ({health:.0f}%)")
        infra_text = "\n".join(infra_lines)

        # Population summary
        total_pop = sum(self._populations.values())
        pop_lines = [
            f"  {name}: {pop} people"
            for name, pop in self._populations.items()
        ]
        pop_text = "\n".join(pop_lines)

        # Location descriptions
        loc_lines = [
            f"  {name}: {desc}" for name, desc in YALAHAU_LOCATIONS.items()
        ]
        loc_text = "\n".join(loc_lines)

        # Trade route descriptions
        trade_lines = []
        for (a, b), desc in TRADE_ROUTES.items():
            trade_lines.append(f"  {a} <-> {b}: {desc}")
        trade_text = "\n".join(trade_lines)

        # Settlement specialization summary
        spec_lines = []
        for name, info in SETTLEMENT_RESOURCES.items():
            surplus = ", ".join(info["surplus"])
            needs = ", ".join(info["needs"])
            spec_lines.append(f"  {name}: surplus={surplus}; needs={needs}")
        spec_text = "\n".join(spec_lines)

        text = (
            f"{self._pre_act_label}:\n"
            f"Water conditions: {water_desc}\n"
            f"Infrastructure:\n{infra_text}\n"
            f"Settlements (total population: {total_pop}):\n{pop_text}\n"
            f"Locations:\n{loc_text}\n"
            f"Trade routes:\n{trade_text}\n"
            f"Settlement specializations:\n{spec_text}\n"
        )
        return text

    def post_act(self, action_attempt: str) -> str:
        """Degrade infrastructure slightly each step."""
        for key in self._infrastructure:
            self._infrastructure[key] = max(
                0.0, self._infrastructure[key] - 0.5
            )
        return ""

    def get_populations(self) -> dict[str, int]:
        return dict(self._populations)

    def get_infrastructure(self) -> dict[str, float]:
        return dict(self._infrastructure)

    def repair_infrastructure(self, name: str, amount: float) -> None:
        if name in self._infrastructure:
            self._infrastructure[name] = min(
                100.0, self._infrastructure[name] + amount
            )

    def get_state(self) -> dict[str, Any]:
        return {
            "populations": self._populations,
            "infrastructure": self._infrastructure,
        }

    def set_state(self, state: dict[str, Any]) -> None:
        self._populations = state["populations"]
        self._infrastructure = state["infrastructure"]
