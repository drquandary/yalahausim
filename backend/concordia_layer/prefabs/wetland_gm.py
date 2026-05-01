"""Wetland Environment Game Master prefab for the Yalahau simulation.

Manages the simulation environment: seasonal cycles, water conditions,
resource tracking, infrastructure health, and event resolution.

Uses Concordia's standard GM components (MakeObservation, NextActing,
EventResolution, Terminate) with custom environment context components
that provide Yalahau-specific information to the LLM.
"""

from __future__ import annotations

import dataclasses
from typing import Any, Mapping, Sequence

from concordia.agents import entity_agent_with_logging
from concordia.associative_memory import basic_associative_memory
from concordia.components.agent import (
    memory as memory_component,
    observation,
)
from concordia.components.game_master import (
    event_resolution,
    make_observation,
    next_acting,
    switch_act,
    terminate,
)
from concordia.language_model import language_model
from concordia.thought_chains import thought_chains
from concordia.components.agent import action_spec_ignored
from concordia.typing import entity as entity_lib
from concordia.typing import entity_component
from concordia.typing import prefab as prefab_lib

from backend.concordia_layer.components.game_master.resource_tracker import (
    create_resource_tracker,
)
from backend.concordia_layer.components.game_master.seasonal_cycle import (
    SeasonalCycleComponent,
)
from backend.concordia_layer.components.game_master.wetland_state import (
    WetlandEnvironmentState,
)


# Default event resolution instructions for the Yalahau environment
EVENT_RESOLUTION_PREMISE = (
    "You are the Game Master for a simulation of ancient Maya survival in "
    "the Yalahau wetland region of northern Quintana Roo, Mexico. When "
    "resolving events, consider:\n"
    "- Physical constraints: raised fields are 1-2m high, canals are 1m wide\n"
    "- Seasonal constraints: dry season limits water, wet season risks floods\n"
    "- Labor constraints: tasks like canal repair take significant time\n"
    "- Resource constraints: food, water, and materials are finite\n"
    "- Ecological realism: crop growth follows seasonal patterns\n"
    "- Social dynamics: community cooperation is essential for survival\n"
    "- TRADE: Three settlements (Yalahau, Makabil, Tisil) regularly trade "
    "resources. Yalahau is water-rich (cenote), Makabil is food-rich "
    "(best farmland), Tisil is materials-rich (forest). When an agent "
    "proposes a trade, determine what is exchanged based on each settlement's "
    "surplus and needs. Trade takes time — half a day's travel between sites. "
    "Successful trades should transfer resources between the inventories of "
    "the trading agents.\n"
    "Resolve events realistically. Actions that contradict environmental "
    "conditions should fail or have reduced effect."
)


class _EnvironmentContext(action_spec_ignored.ActionSpecIgnored):
    """Provides environment context (season + wetland state) to GM prompts."""

    def __init__(
        self,
        seasonal: SeasonalCycleComponent,
        wetland: WetlandEnvironmentState,
        pre_act_label: str = "Yalahau Environment",
    ):
        super().__init__(pre_act_label=pre_act_label)
        self._seasonal = seasonal
        self._wetland = wetland

    def _make_pre_act_value(self) -> str:
        # Use a dummy action_spec since our components don't use it
        dummy_spec = entity_lib.ActionSpec(
            call_to_action="",
            output_type=entity_lib.OutputType.FREE,
        )
        season_text = self._seasonal.pre_act(dummy_spec)
        wetland_text = self._wetland.pre_act(dummy_spec)
        return f"{season_text}\n{wetland_text}"

    def post_act(self, action_attempt: str) -> str:
        self._seasonal.post_act(action_attempt)
        self._wetland.post_act(action_attempt)
        return ""

    def get_state(self) -> entity_component.ComponentState:
        return {}

    def set_state(self, state: entity_component.ComponentState) -> None:
        pass


@dataclasses.dataclass
class WetlandGMPrefab(prefab_lib.Prefab):
    """Game Master for Yalahau wetland survival simulation."""

    description: str = (
        "A game master for simulating Maya wetland survival in the "
        "Yalahau region with seasonal cycles, water management, "
        "agriculture, and resource tracking."
    )
    params: Mapping[str, Any] = dataclasses.field(
        default_factory=lambda: {
            "name": "Yalahau Wetland Rules",
            "start_year": -200,
            "start_month": 1,
            "step_duration_days": 7,
            "drought_severity": 0.0,
            "player_names": [],
            "initial_endowments": None,
        }
    )
    entities: Sequence[entity_agent_with_logging.EntityAgentWithLogging] = ()

    def build(
        self,
        model: language_model.LanguageModel,
        memory_bank: basic_associative_memory.AssociativeMemoryBank,
    ) -> entity_agent_with_logging.EntityAgentWithLogging:
        name = self.params.get("name", "Yalahau Wetland Rules")
        player_names = list(self.params.get("player_names", []))
        if not player_names and self.entities:
            player_names = [e.name for e in self.entities]

        # -- Deterministic environment components --
        seasonal_cycle = SeasonalCycleComponent(
            start_year=self.params.get("start_year", -200),
            start_month=self.params.get("start_month", 1),
            step_duration_days=self.params.get("step_duration_days", 7),
            drought_severity=self.params.get("drought_severity", 0.0),
        )

        # Resource tracking (reuses Concordia Inventory)
        resource_tracker = create_resource_tracker(
            model=model,
            player_names=player_names,
            clock_now=seasonal_cycle.clock_now,
            initial_endowments=self.params.get("initial_endowments"),
        )

        # Aggregate environment state
        wetland_state = WetlandEnvironmentState(
            seasonal_component=seasonal_cycle,
        )

        # Combined environment context for GM prompts
        env_context = _EnvironmentContext(
            seasonal=seasonal_cycle,
            wetland=wetland_state,
        )

        # -- Standard Concordia GM components --
        mem = memory_component.AssociativeMemory(memory_bank=memory_bank)

        obs = observation.LastNObservations(
            history_length=1000,
            pre_act_label="\nRecent events in the Yalahau wetlands",
        )

        obs_to_mem = observation.ObservationToMemory()

        # MakeObservation: generates what each agent perceives
        make_obs = make_observation.MakeObservation(
            model=model,
            player_names=player_names,
            components=["EnvironmentContext"],
        )

        # NextActing: decides which agent acts next
        next_act = next_acting.NextActing(
            model=model,
            player_names=player_names,
            components=["EnvironmentContext"],
        )

        # EventResolution: resolves agent actions into outcomes
        resolution = event_resolution.EventResolution(
            model=model,
            event_resolution_steps=[
                thought_chains.attempt_to_most_likely_outcome,
                thought_chains.result_to_who_what_where,
            ],
            components=["EnvironmentContext"],
            notify_observers=True,
        )

        # Terminate: decides when simulation should end
        term = terminate.Terminate()

        # -- Assemble all components with standard keys --
        components: dict[str, entity_component.ContextComponent] = {
            memory_component.DEFAULT_MEMORY_COMPONENT_KEY: mem,
            observation.DEFAULT_OBSERVATION_COMPONENT_KEY: obs,
            "observation_to_memory": obs_to_mem,
            "EnvironmentContext": env_context,
            "Resources": resource_tracker,
            make_observation.DEFAULT_MAKE_OBSERVATION_COMPONENT_KEY: make_obs,
            next_acting.DEFAULT_NEXT_ACTING_COMPONENT_KEY: next_act,
            event_resolution.DEFAULT_RESOLUTION_COMPONENT_KEY: resolution,
            terminate.DEFAULT_TERMINATE_COMPONENT_KEY: term,
        }

        act_comp = switch_act.SwitchAct(
            model=model,
            entity_names=player_names,
        )

        gm = entity_agent_with_logging.EntityAgentWithLogging(
            agent_name=name,
            act_component=act_comp,
            context_components=components,
        )

        return gm
