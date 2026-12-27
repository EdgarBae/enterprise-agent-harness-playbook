"""A rule-based stand-in for the model that would propose tool calls."""
from collections.abc import Sequence

from .models import QuestionContext, ToolCall, ToolResult, ToolSpec
from .verification import base_reads, standby_read, window_is_short


class RulePlanner:
    """Asks for the three base reads, then for the standby history only if it matters."""

    def next_calls(self, context: QuestionContext, tools: Sequence[ToolSpec],
                   results: Sequence[tuple[ToolCall, ToolResult]]) -> list[ToolCall]:
        """Return the next calls, limited to visible tools."""
        visible = {spec.name for spec in tools}
        if not results:
            return [c for c in base_reads(context) if c.tool in visible]
        follow_up = standby_read(context)
        if follow_up is None or any(call == follow_up for call, _ in results):
            return []
        return [follow_up] if window_is_short(context, results) else []
