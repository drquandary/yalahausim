"""Survival knowledge component for Maya settler agents.

Prompts the LLM to reason about what the agent knows about surviving
current environmental conditions in the Yalahau wetlands.
"""

from __future__ import annotations

from concordia.components.agent import question_of_recent_memories
from concordia.language_model import language_model


SURVIVAL_QUESTION = (
    "Given the current environmental conditions in the Yalahau wetlands, "
    "what does {agent_name} know about survival strategies? Consider water "
    "management, food sources, shelter needs, infrastructure maintenance, "
    "and community cooperation. Respond in 2-4 sentences."
)


class SurvivalKnowledge(question_of_recent_memories.QuestionOfRecentMemories):
    """What does the agent know about surviving current conditions?"""

    def __init__(
        self,
        model: language_model.LanguageModel,
        pre_act_label: str = "\nSurvival knowledge",
        **kwargs,
    ):
        super().__init__(
            model=model,
            pre_act_label=pre_act_label,
            question=SURVIVAL_QUESTION,
            answer_prefix="{agent_name} knows that ",
            add_to_memory=False,
            memory_tag="[survival knowledge]",
            num_memories_to_retrieve=10,
            **kwargs,
        )
