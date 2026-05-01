"""Agricultural skill component for Maya settler agents."""

from __future__ import annotations

from concordia.components.agent import question_of_recent_memories
from concordia.language_model import language_model


AGRICULTURE_QUESTION = (
    "What agricultural activities should {agent_name} prioritize right now "
    "in the Yalahau wetlands? Consider the season, water levels, crop "
    "status, available labor, raised field conditions, canal state, and "
    "periphyton harvesting opportunities. Respond in 2-4 sentences."
)


class AgriculturalSkill(
    question_of_recent_memories.QuestionOfRecentMemories
):
    """What agriculture actions should the agent prioritize?"""

    def __init__(
        self,
        model: language_model.LanguageModel,
        pre_act_label: str = "\nAgricultural assessment",
        **kwargs,
    ):
        super().__init__(
            model=model,
            pre_act_label=pre_act_label,
            question=AGRICULTURE_QUESTION,
            answer_prefix="{agent_name} should focus on ",
            add_to_memory=False,
            memory_tag="[agricultural assessment]",
            num_memories_to_retrieve=10,
            **kwargs,
        )
