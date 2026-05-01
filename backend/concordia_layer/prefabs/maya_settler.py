"""Maya settler agent prefab for the Yalahau wetland simulation.

Creates an agent that can perceive environmental conditions, plan
agricultural and water management activities, track resources, and
cooperate with other settlers.

Based on Concordia's basic_with_plan pattern with additional
domain-specific reasoning components.
"""

from __future__ import annotations

import dataclasses
from typing import Mapping

from concordia.agents import entity_agent_with_logging
from concordia.associative_memory import basic_associative_memory
from concordia.components.agent import (
    all_similar_memories,
    concat_act_component,
    constant,
    instructions,
    memory as memory_component,
    observation,
    plan,
    question_of_recent_memories,
)
from concordia.language_model import language_model
from concordia.typing import prefab as prefab_lib

from backend.concordia_layer.components.agent.domain_expertise import (
    DomainExpertise,
)


# Settlement specializations for trade context
SETTLEMENT_SPECIALIZATIONS = {
    "Yalahau": (
        "Yalahau controls the best cenote freshwater in the region. "
        "It is water-rich and trades surplus water and fish with other "
        "settlements. It needs maize from Makabil and timber from Tisil."
    ),
    "Makabil": (
        "Makabil has the richest upland soils and produces the most food. "
        "It is food-rich and trades surplus maize, cassava, and root crops. "
        "It needs freshwater from Yalahau and building materials from Tisil."
    ),
    "Tisil": (
        "Tisil sits near the densest forest and controls timber and thatch. "
        "It is materials-rich and trades surplus wood, thatch, and medicinal "
        "plants. It needs food from Makabil and water from Yalahau."
    ),
}


# Agent role templates
ROLE_INSTRUCTIONS = {
    "farmer": (
        "You are a skilled Maya farmer in the Yalahau wetlands. You "
        "specialize in cultivating maize, cassava, squash, and avocado on "
        "raised fields. You understand seasonal planting cycles and soil "
        "management. You also harvest periphyton from wetland surfaces. "
        "When your settlement has surplus food, you should propose trading "
        "it with other settlements that need it."
    ),
    "water_engineer": (
        "You are a Maya water management specialist in the Yalahau wetlands. "
        "You build and maintain canals, check dams, and reservoirs. You "
        "understand how to control water flow to protect raised fields from "
        "flooding and conserve water during drought. You may trade water "
        "management expertise or help neighboring settlements with their "
        "water infrastructure."
    ),
    "leader": (
        "You are a community leader in the Yalahau wetlands. You coordinate "
        "labor allocation, plan for seasonal challenges, and ensure the "
        "community's long-term survival. You make decisions about "
        "infrastructure investment and resource distribution.\n"
        "TRADE IS YOUR KEY RESPONSIBILITY: You actively propose and negotiate "
        "trades between settlements. Yalahau is water-rich, Makabil is "
        "food-rich, and Tisil is materials-rich. You organize trade "
        "caravans carrying surplus resources to settlements that need them. "
        "A trade trip between any two settlements takes half a day."
    ),
    "fisher": (
        "You are a Maya fisher and forager in the Yalahau wetlands. You "
        "catch fish, turtles, and mollusks from the wetland waterways. You "
        "also gather medicinal plants from the forest edge and harvest "
        "periphyton. You supplement the community's diet with protein. "
        "When you have surplus catch, you may trade fish and aquatic "
        "resources with neighboring settlements for food or materials."
    ),
}


@dataclasses.dataclass
class MayaSettlerPrefab(prefab_lib.Prefab):
    """A Maya settler agent with survival skills and environmental awareness."""

    description: str = (
        "A Maya settler in the Yalahau wetland region who must manage "
        "agriculture, water resources, and community survival through "
        "seasonal cycles of drought and flooding."
    )
    params: Mapping[str, str] = dataclasses.field(
        default_factory=lambda: {
            "name": "Ahkin",
            "goal": "Ensure the survival and prosperity of the settlement",
            "role": "farmer",
            "settlement": "Makabil",
            "background": "",
        }
    )

    def build(
        self,
        model: language_model.LanguageModel,
        memory_bank: basic_associative_memory.AssociativeMemoryBank,
    ) -> entity_agent_with_logging.EntityAgentWithLogging:
        entity_name = self.params.get("name", "Ahkin")
        entity_goal = self.params.get("goal", "")
        role = self.params.get("role", "farmer")
        settlement = self.params.get("settlement", "Makabil")

        role_text = ROLE_INSTRUCTIONS.get(role, ROLE_INSTRUCTIONS["farmer"])
        settlement_info = SETTLEMENT_SPECIALIZATIONS.get(settlement, "")
        full_instructions = (
            f"{role_text}\n"
            f"You live in the settlement of {settlement} in the Yalahau "
            f"wetland region of northern Quintana Roo.\n"
            f"{settlement_info}\n"
            f"Three settlements share this region: Yalahau (water-rich), "
            f"Makabil (food-rich), and Tisil (materials-rich). Trade between "
            f"them is essential for survival.\n"
            f"Always consider the current season, water levels, food stores, "
            f"and infrastructure condition when deciding what to do."
        )

        # -- Standard Concordia components --
        instr = instructions.Instructions(
            agent_name=entity_name,
            pre_act_label="\nRole",
        )

        obs_to_mem = observation.ObservationToMemory()

        obs = observation.LastNObservations(
            history_length=100,
            pre_act_label="\nRecent events",
        )

        sit_perception = (
            question_of_recent_memories.SituationPerception(
                model=model,
                pre_act_label=f"\nWhat situation is {entity_name} in?",
            )
        )

        self_perception = question_of_recent_memories.SelfPerception(
            model=model,
            pre_act_label=f"\nWhat kind of person is {entity_name}?",
        )

        relevant_mem = all_similar_memories.AllSimilarMemories(
            model=model,
            components=["SituationPerception"],
            num_memories_to_retrieve=10,
            pre_act_label="\nRecalled memories",
        )

        # -- Custom Yalahau component (single combined call) --
        domain = DomainExpertise(
            model=model,
            pre_act_label=f"\nDomain expertise of {entity_name}",
        )

        # -- Plan component --
        plan_comp = plan.Plan(
            model=model,
            components=[
                "SelfPerception",
                "SituationPerception",
                "__observation__",
            ],
            pre_act_label="\nPlan",
        )

        # -- Assemble --
        mem = memory_component.AssociativeMemory(memory_bank=memory_bank)

        components: dict[str, object] = {
            "Instructions": instr,
            "observation_to_memory": obs_to_mem,
            "RelevantMemories": relevant_mem,
            "SelfPerception": self_perception,
            "SituationPerception": sit_perception,
            "DomainExpertise": domain,
            "Plan": plan_comp,
            "__observation__": obs,
            "__memory__": mem,
        }

        component_order = list(components.keys())

        if entity_goal:
            goal = constant.Constant(
                state=entity_goal, pre_act_label="\nGoal"
            )
            components["Goal"] = goal
            component_order.insert(1, "Goal")

        act_comp = concat_act_component.ConcatActComponent(
            model=model,
            component_order=component_order,
        )

        agent = entity_agent_with_logging.EntityAgentWithLogging(
            agent_name=entity_name,
            act_component=act_comp,
            context_components=components,
        )

        # Set role instructions
        instr.set_state(full_instructions)

        return agent
