"""Run hooks for the manager, and the rule that decides when a manager run pauses or ends."""

from __future__ import annotations

import json
from typing import Any

from agents import FunctionToolResult, RunContextWrapper, RunHooks, ToolsToFinalOutputResult

from .tools import ManagerContext


def _tool_calls(response: Any) -> list[str]:
    return [item.name for item in response.output
            if getattr(item, "type", "") == "function_call" and getattr(item, "name", None)]


class ManagerHooks(RunHooks[ManagerContext]):
    """Counts manager turns and tokens, and locks the research tools before they run when the same
    model response also asks the user a question (the SDK runs every tool of a response before it
    checks whether to stop)."""

    async def on_llm_end(self, context: RunContextWrapper[ManagerContext], agent, response) -> None:
        state = context.context.state
        state.counters.manager_turns += 1
        usage = getattr(response, "usage", None)
        if usage is not None:
            state.counters.input_tokens += usage.input_tokens
            state.counters.output_tokens += usage.output_tokens
        calls = _tool_calls(response)
        state.tools_locked = "ask_user" in calls or state.pending_question is not None
        if "ask_user" in calls and len(calls) > 1:
            state.log_tool("manager", input_summary=f"one response called {calls}",
                           output_summary="research tools locked until the question is answered", status="locked")


def _status(output: Any) -> str:
    try:
        return str(json.loads(output).get("status", ""))
    except (TypeError, ValueError, AttributeError):
        return ""


def pause_or_finish(
    context: RunContextWrapper[ManagerContext], tool_results: list[FunctionToolResult]
) -> ToolsToFinalOutputResult:
    """End the manager run when the user must answer, when the report is written, or on cancel.

    Unlike a bare StopAtTools(["ask_user"]), a failed ask_user call (e.g. invalid arguments) does not
    stop the run: the error goes back to the manager so it can retry.
    """
    for result in tool_results:
        name, status = result.tool.name, _status(result.output)
        if (name == "ask_user" and status == "waiting_for_user") or status == "cancelled" or (
            name == "write_report" and status == "ok"
        ):
            return ToolsToFinalOutputResult(is_final_output=True, final_output=result.output)
    return ToolsToFinalOutputResult(is_final_output=False, final_output=None)
