"""Water management skill component for Maya settler agents."""

from __future__ import annotations

from concordia.components.agent import question_of_recent_memories
from concordia.language_model import language_model


WATER_QUESTION = (
    "What water management activities should {agent_name} consider in the "
    "Yalahau wetlands? Think about canal maintenance, check dam construction "
    "or repair, water storage, drainage, cenote access, and preparing for "
    "upcoming seasonal changes. Respond in 2-4 sentences."
)


class WaterManagementSkill(
    question_of_recent_memories.QuestionOfRecentMemories
):
    """What water management actions should the agent consider?"""

    def __init__(
        self,
        model: language_model.LanguageModel,
        pre_act_label: str = "\nWater management assessment",
        **kwargs,
    ):
        super().__init__(
            model=model,
            pre_act_label=pre_act_label,
            question=WATER_QUESTION,
            answer_prefix="{agent_name} should consider ",
            add_to_memory=False,
            memory_tag="[water management]",
            num_memories_to_retrieve=10,
            **kwargs,
        )
