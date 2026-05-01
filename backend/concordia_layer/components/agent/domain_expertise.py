"""Combined domain expertise component for Maya settler agents.

Consolidates survival knowledge, agricultural skill, and water management
into a single LLM call to reduce API usage and speed up simulation steps.
"""

from __future__ import annotations

from concordia.components.agent import question_of_recent_memories
from concordia.language_model import language_model


DOMAIN_QUESTION = (
    "Given the current conditions in the Yalahau wetlands, what should "
    "{agent_name} prioritize? Consider: (1) survival needs like water, food, "
    "and shelter, (2) agricultural work on raised fields, crops, and "
    "periphyton harvesting, (3) water infrastructure including canals, check "
    "dams, reservoirs, and cenote access, and (4) trade opportunities with "
    "neighboring settlements. Respond in 3-5 sentences."
)


class DomainExpertise(question_of_recent_memories.QuestionOfRecentMemories):
    """What should the agent prioritize given current wetland conditions?"""

    def __init__(
        self,
        model: language_model.LanguageModel,
        pre_act_label: str = "\nDomain expertise",
        **kwargs,
    ):
        super().__init__(
            model=model,
            pre_act_label=pre_act_label,
            question=DOMAIN_QUESTION,
            answer_prefix="{agent_name} should focus on ",
            add_to_memory=False,
            memory_tag="[domain expertise]",
            num_memories_to_retrieve=10,
            **kwargs,
        )
