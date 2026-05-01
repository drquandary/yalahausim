"""Resource awareness component — injects current resource state without LLM.

Uses ActionSpecIgnored so this produces a pre_act value regardless of
the current action spec.  The actual resource data is pulled from the
GM's Inventory via a callback function.
"""

from __future__ import annotations

from typing import Callable

from concordia.components.agent import action_spec_ignored
from concordia.typing import entity_component


class ResourceAwareness(action_spec_ignored.ActionSpecIgnored):
    """Reports the agent's current resource levels (no LLM call)."""

    def __init__(
        self,
        resource_query_fn: Callable[[], str],
        pre_act_label: str = "\nAvailable Resources",
    ):
        super().__init__(pre_act_label=pre_act_label)
        self._resource_query_fn = resource_query_fn

    def _make_pre_act_value(self) -> str:
        return self._resource_query_fn()
