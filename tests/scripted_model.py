"""A scripted stand-in for Claude, so the manager loop can be tested offline.

One ScriptedModel serves every agent of a run (passed through RunConfig(model=...)):
- the manager follows a script of steps;
- the planner and the writer return prepared JSON;
- the search agent calls its web_search tool once, then summarises what the tool returned.
"""

from __future__ import annotations

import json
import re
from collections.abc import AsyncIterator, Callable
from itertools import count
from typing import Any

from agents.items import ModelResponse
from agents.models.interface import Model
from agents.usage import Usage
from openai.types.responses import ResponseFunctionToolCall, ResponseOutputMessage, ResponseOutputText

# A manager step: (tool_name, args), a list of those (several calls in one response), a final text,
# or a callable that receives the last tool output (parsed JSON or None) and returns one of those.
Step = tuple[str, dict] | list[tuple[str, dict]] | str | Callable[[dict | None], Any]

_ids = count(1)


def _call(name: str, args: dict) -> ResponseFunctionToolCall:
    n = next(_ids)
    return ResponseFunctionToolCall(type="function_call", name=name, arguments=json.dumps(args, ensure_ascii=False),
                                    call_id=f"call_{n}", id=f"fc_{n}", status="completed")


def _message(text: str) -> ResponseOutputMessage:
    n = next(_ids)
    return ResponseOutputMessage(id=f"msg_{n}", role="assistant", status="completed", type="message",
                                 content=[ResponseOutputText(type="output_text", text=text, annotations=[])])


def _last_tool_output(items: list) -> dict | None:
    for item in reversed(items if isinstance(items, list) else []):
        if isinstance(item, dict) and item.get("type") == "function_call_output":
            try:
                return json.loads(item["output"])
            except (TypeError, ValueError):
                return {"raw": item["output"]}
    return None


class ScriptedModel(Model):
    def __init__(self, manager_steps: list[Step], plans: list[dict] | None = None, report: dict | None = None):
        self.manager_steps = list(manager_steps)
        self.plans = list(plans or [])
        self.report = report
        self.manager_calls: list[list[str]] = []
        self.search_queries: list[str] = []
        self.inputs: dict[str, list[str]] = {"ResearchPlan": [], "ReportData": []}  # what planner/writer got

    async def get_response(self, system_instructions, input, model_settings, tools, output_schema, handoffs,
                           tracing, *, previous_response_id=None, conversation_id=None, prompt=None):
        schema = output_schema.name() if output_schema else None
        if schema in self.inputs:
            self.inputs[schema].append(input if isinstance(input, str) else json.dumps(input, ensure_ascii=False))
        if schema == "ResearchPlan":
            output = [_message(json.dumps(self.plans.pop(0), ensure_ascii=False))]
        elif schema == "ReportData":
            output = [_message(json.dumps(self.report, ensure_ascii=False))]
        elif schema == "SearchSummary":
            output = [self._search_step(input)]
        else:
            output = self._manager_step(input)
        return ModelResponse(output=output, usage=Usage(requests=1, input_tokens=10, output_tokens=5),
                             response_id=None)

    def _search_step(self, items):
        last = _last_tool_output(items)
        if last is None:
            text = items if isinstance(items, str) else items[0]["content"]
            query = re.search(r"Search term: (.*)", text).group(1).strip()
            self.search_queries.append(query)
            return _call("web_search", {"query": query})
        ids = [s["source_id"] for s in last.get("sources", [])]
        summary = f"{last.get('findings', 'nothing found')} " + "".join(f"[{i}]" for i in ids)
        return _message(json.dumps({"summary": summary, "source_ids": ids}))

    def _manager_step(self, items):
        if not self.manager_steps:
            return [_message("script ended")]
        step = self.manager_steps.pop(0)
        if callable(step):
            step = step(_last_tool_output(items))
        if isinstance(step, str):
            self.manager_calls.append([])
            return [_message(step)]
        calls = step if isinstance(step, list) else [step]
        self.manager_calls.append([name for name, _ in calls])
        return [_call(name, args) for name, args in calls]

    def stream_response(self, *args, **kwargs) -> AsyncIterator[Any]:
        raise NotImplementedError("streaming is not used")


class RoutedModel(Model):
    """Several research conversations in one service, each with its own script.

    A call goes to the script whose key appears in the call's input (the research request is in the
    manager's history, the planner input and the writer input); search-agent calls, which only carry the
    search term, go to the first script (they do not consume manager steps).
    """

    def __init__(self, routes: dict[str, ScriptedModel]):
        self.routes = routes

    async def get_response(self, system_instructions, input, *args, **kwargs):
        text = input if isinstance(input, str) else json.dumps(input, ensure_ascii=False)
        model = next((m for key, m in self.routes.items() if key in text), next(iter(self.routes.values())))
        return await model.get_response(system_instructions, input, *args, **kwargs)

    def stream_response(self, *args, **kwargs) -> AsyncIterator[Any]:
        raise NotImplementedError("streaming is not used")


def plan_json(topics=("הוראה", "הערכה"), queries=("AI tutors higher education", "AI assessment universities"),
              audience="השכלה גבוהה", scope_change=False, refined="סוכני AI בהשכלה גבוהה") -> dict:
    return {
        "searches": [{"reason": "r", "query": q} for q in queries],
        "refined_question": refined,
        "scope": {"purpose": "המלצה על פיילוט", "audience": audience, "geography": "ישראל",
                  "time_range": "2024-2026", "comparisons": []},
        "topics": list(topics),
        "assumptions": [],
        "scope_change_from_previous": scope_change,
        "change_summary": "",
    }


def report_json(cite=("S1",)) -> dict:
    ids = "".join(f"[{c}]" for c in cite)
    return {
        "short_summary": "תקציר",
        "markdown_report": f"# דוח\n## ממצאים\nטענה {ids} וטענה מומצאת [S99]\n## מסקנות\nמסקנה",
        "follow_up_questions": [],
        "findings": [{"claim": "טענה", "source_ids": list(cite)}],
        "conclusions": ["מסקנה"], "limitations": ["מגבלה"], "assumptions": [], "gaps": ["פער"],
        "cited_source_ids": list(cite),
    }
