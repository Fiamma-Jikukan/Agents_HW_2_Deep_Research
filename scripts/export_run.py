"""Export one saved research as submission evidence: report, clarification transcript, plans, tool log.

Reads what the app saved (runs/states/<id>.json and runs/logs/<id>.jsonl), makes no API calls. Example:

    uv run python scripts/export_run.py R-1234abcd --out runs/real/run1_general

Writes into the output folder:
    report.md       the final report
    transcript.md   the original request, every question with its answer, and the assumptions
    plans.md        every plan version, and the queries before and after the plan change
    tool_log.md     each tool call (input, output summary, status, failure) and each event, in time order
    summary.json    status, counters, estimated cost, searched queries, sources (with the mock flag)
    state.json, log.jsonl   the raw saved files
"""

from __future__ import annotations

import argparse
import json
import shutil
import sys
from pathlib import Path

KIND_NAMES = {"pre_plan": "Before planning (A)", "plan_approval": "Plan approval (B)",
              "mid_research": "During the research (C)"}
ACTION_NAMES = {"answer": "answered", "approve_plan": "approved the plan (button)",
                "proceed_with_assumptions": "continued with assumptions (button)", "cancel": "cancelled"}


def cell(text: object, limit: int = 300) -> str:
    """Text for one Markdown table cell: one line, no pipes, cut to `limit` characters."""
    value = " ".join(str(text or "").split()).replace("|", "/")
    return value if len(value) <= limit else value[: limit - 1] + "…"


def estimated_cost(counters: dict) -> float:
    sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
    from deep_research.config import estimated_cost_usd
    from deep_research.state import Counters

    return round(estimated_cost_usd(Counters(**counters)), 4)


def plan_queries(plan_version: dict) -> list[str]:
    return [s["query"] for s in plan_version["plan"].get("searches", [])]


def searched_queries(state: dict) -> list[dict]:
    """The queries that were searched, in order, with their plan version and result."""
    rows = []
    for f in state.get("findings", []):
        rows.append({"query": f["query"], "plan_version": f.get("plan_version"), "sources": f.get("source_ids", []),
                     "mock": f.get("mock", False)})
    return rows


def transcript_md(state: dict) -> str:
    mock = " (MOCK search)" if state.get("mock_search") else " (real web search)"
    lines = [f"# Clarification transcript: {state['research_id']}{mock}", "",
             f"**Original request:** {state['original_request']}", ""]
    for c in state.get("clarifications", []):
        lines += [f"## {c['question_id']} · {KIND_NAMES.get(c['kind'], c['kind'])} · round {c['round']}", ""]
        if c.get("plan_version"):
            lines.append(f"Plan version shown: v{c['plan_version']}")
        lines.append(f"Asked at: {c['asked_at']}")
        if c.get("context"):
            lines += ["", f"**Why the manager asked:** {c['context']}"]
        lines.append("")
        for i, q in enumerate(c.get("questions", []), 1):
            lines.append(f"{i}. {q['text']}")
            for option in q.get("options") or []:
                lines.append(f"   - option: {option}")
        answer = c.get("answer")
        lines.append("")
        if answer:
            action = ACTION_NAMES.get(answer["action"], answer["action"])
            text = " | ".join([*answer.get("answers", []), answer.get("free_text", "")]).strip(" |")
            lines.append(f"**User ({action}, {c.get('answered_at')}):** {text or '(no text)'}")
        else:
            lines.append("**User:** (no answer)")
        lines.append("")
    if state.get("assumptions"):
        lines += ["## Assumptions used", ""] + [f"- {a}" for a in state["assumptions"]] + [""]
    lines += [f"**Final status:** {state['status']}" + (f": {state['end_note']}" if state.get("end_note") else ""), ""]
    return "\n".join(lines)


def plans_md(state: dict) -> str:
    plans = state.get("plans", [])
    approved = state.get("approved_plan_version")
    lines = [f"# Plans: {state['research_id']}", ""]
    if len(plans) >= 2:
        first, last = plans[0], plans[-1]
        lines += [f"## Queries before and after the plan change (v{first['version']} → v{last['version']})", "",
                  f"| # | Before (v{first['version']}) | After (v{last['version']}) |", "|---|---|---|"]
        before, after = plan_queries(first), plan_queries(last)
        for i in range(max(len(before), len(after))):
            b = before[i] if i < len(before) else ""
            a = after[i] if i < len(after) else ""
            lines.append(f"| {i + 1} | {cell(b)} | {cell(a)} |")
        lines += ["", "The queries of earlier versions were not searched; only an approved plan is searched.", ""]
    for pv in plans:
        plan = pv["plan"]
        scope = plan.get("scope", {})
        status = "approved" if pv["version"] == approved or pv.get("approval_note") else "not approved"
        lines += [f"## Plan v{pv['version']} ({status})", "",
                  f"- Created: {pv['created_at']}",
                  f"- Refined question: {plan.get('refined_question', '')}",
                  f"- Purpose: {scope.get('purpose', '')}", f"- Audience: {scope.get('audience', '')}",
                  f"- Geography: {scope.get('geography', '')}", f"- Time range: {scope.get('time_range', '')}"]
        if scope.get("comparisons"):
            lines.append(f"- Comparisons: {', '.join(scope['comparisons'])}")
        lines.append(f"- Topics: {'; '.join(plan.get('topics', []))}")
        if plan.get("assumptions"):
            lines.append(f"- Assumptions: {'; '.join(plan['assumptions'])}")
        if plan.get("change_summary"):
            lines.append(f"- Change from the previous plan: {plan['change_summary']}"
                         + (" (scope change)" if plan.get("scope_change_from_previous") else ""))
        if pv.get("approval_note"):
            lines.append(f"- Approval: {pv['approval_note']}")
        lines += ["", "| # | Query | Reason |", "|---|---|---|"]
        for i, s in enumerate(plan.get("searches", []), 1):
            lines.append(f"| {i} | {cell(s['query'])} | {cell(s.get('reason', ''))} |")
        lines.append("")
    rows = searched_queries(state)
    if rows:
        lines += ["## Queries actually searched", "", "| # | Plan | Query | Sources |", "|---|---|---|---|"]
        for i, r in enumerate(rows, 1):
            version = f"v{r['plan_version']}" if r["plan_version"] else ""
            lines.append(f"| {i} | {version} | {cell(r['query'])} | {', '.join(r['sources']) or '(none)'} |")
        lines.append("")
    return "\n".join(lines)


def read_log(path: Path) -> list[dict]:
    if not path.exists():
        return []
    return [json.loads(line) for line in path.read_text(encoding="utf-8").splitlines() if line.strip()]


def tool_log_md(state: dict, records: list[dict]) -> str:
    lines = [f"# Tool log: {state['research_id']}", "",
             "Tool calls with their input, output summary and status, and the conversation events "
             "(started, waiting, answered, cancelled, finished), in time order. "
             "`research` is the conversation state after the step.", "",
             "| # | Time (UTC) | Kind | Tool / event | Input | Output | Status | research | Failure |",
             "|---|---|---|---|---|---|---|---|---|"]
    ordered = sorted(enumerate(records), key=lambda pair: (pair[1].get("at", ""), pair[0]))
    for n, (_, r) in enumerate(ordered, 1):
        time = r.get("at", "")[11:19]
        if r.get("type") == "tool":
            lines.append(f"| {n} | {time} | tool | {r['tool']} | {cell(r.get('input_summary'), 240)} | "
                         f"{cell(r.get('output_summary'), 240)} | {r.get('status', '')} | "
                         f"{r.get('research_status', '')} | {cell(r.get('error'))} |")
        else:
            details = {k: v for k, v in r.items()
                       if k not in {"at", "type", "event", "research_id", "session_id", "status"}}
            lines.append(f"| {n} | {time} | event | {r.get('event', '')} | "
                         f"{cell(json.dumps(details, ensure_ascii=False), 240)} | | | {r.get('status', '')} | "
                         f"{cell(r.get('error', ''))} |")
    lines.append("")
    return "\n".join(lines)


def summary(state: dict) -> dict:
    return {
        "research_id": state["research_id"],
        "mock_search": state.get("mock_search", False),
        "status": state["status"],
        "end_note": state.get("end_note", ""),
        "error": state.get("error"),
        "original_request": state["original_request"],
        "approved_plan_version": state.get("approved_plan_version"),
        "estimated_cost_usd": estimated_cost(state["counters"]),
        "counters": state["counters"],
        "searched_queries": searched_queries(state),
        "sources": {k: {"title": s["title"], "url": s["url"], "query": s.get("query"), "mock": s.get("mock", False)}
                    for k, s in state.get("sources", {}).items()},
    }


def main() -> int:
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    p.add_argument("research_id")
    p.add_argument("--runs-dir", default="runs", help="the folder with logs/ and states/ (default: runs)")
    p.add_argument("--out", help="output folder (default: runs/real/<research_id>)")
    args = p.parse_args()

    runs = Path(args.runs_dir)
    state_path = runs / "states" / f"{args.research_id}.json"
    log_path = runs / "logs" / f"{args.research_id}.jsonl"
    if not state_path.exists():
        print(f"No saved state at {state_path}", file=sys.stderr)
        return 1
    state = json.loads(state_path.read_text(encoding="utf-8"))
    out = Path(args.out or f"runs/real/{args.research_id}")
    out.mkdir(parents=True, exist_ok=True)

    (out / "transcript.md").write_text(transcript_md(state), encoding="utf-8")
    (out / "plans.md").write_text(plans_md(state), encoding="utf-8")
    (out / "tool_log.md").write_text(tool_log_md(state, read_log(log_path)), encoding="utf-8")
    (out / "summary.json").write_text(json.dumps(summary(state), ensure_ascii=False, indent=1), encoding="utf-8")
    if state.get("final_markdown"):
        (out / "report.md").write_text(state["final_markdown"], encoding="utf-8")
    shutil.copyfile(state_path, out / "state.json")
    if log_path.exists():
        shutil.copyfile(log_path, out / "log.jsonl")
    print(f"{state['research_id']}: {state['status']}, mock={state.get('mock_search')}, "
          f"cost ~${summary(state)['estimated_cost_usd']} -> {out}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
