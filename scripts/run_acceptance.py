"""Run the six acceptance scenarios with the real agents on Claude and mock (labelled) web search.

Costs money: every agent runs on Claude Haiku. The web search is mock, so there are no search fees.

    uv run python scripts/run_acceptance.py --budget 0.12

Each scenario plays the user with prepared answers through the same ResearchService the app uses, and
records what the model did: the questions it asked, the plan versions, the tool calls with their reasons
and statuses, the counters and the ending. Automatic checks test the required behaviour (not the model's
wording). A watchdog cancels every research if the estimated total cost passes the budget.

Output in runs/acceptance/<timestamp>/: logs/ and states/ (one file per research), reports/ (final
reports), results.json and results.md.
"""

from __future__ import annotations

import argparse
import asyncio
import json
import os
import sys
import time
from dataclasses import dataclass, field
from datetime import datetime
from pathlib import Path
from typing import Any

ROOT = Path(__file__).resolve().parents[1]

GENERAL = "חקור סוכני AI בחינוך"
GENERAL_ANSWER = "השכלה גבוהה בישראל. המטרה: החלטה של הנהלת מוסד על פיילוט. טווח זמן: 2024-2026."
PLAN_CHANGE = "להתמקד בהשכלה גבוהה ובתוצאות מדידות"
HOSPITAL = "חקור שימוש בסוכני AI בבתי חולים"
HOSPITAL_ANSWER = ("המחקר נועד להנהלת בית חולים בישראל, לפיילוט בתחום אחד בלבד, והדוח צריך להעמיק בתחום "
                   "הזה. נבחר את התחום אחרי שנראה מה החיפוש הראשון מצא. 2023 ואילך.")
HOSPITAL_NARROWING = "להתמקד רק בסוכנים אדמיניסטרטיביים: זימון תורים, חיוב ותיעוד"
REMOTE_WORK = ("השפעת עבודה מרחוק על פריון מפתחי תוכנה בחברות הייטק בישראל מאז 2022: "
               "מדדי תפוקה, שימור עובדים ושביעות רצון")
COSTS_AND_RISKS = ("השווה עלויות וסיכונים של סוכני AI לשירות סטודנטים באוניברסיטאות בישראל ובאירופה, "
                   "2024-2026, עבור הנהלה ששוקלת פיילוט")

ADMIN_WORDS = ("administrat", "scheduling", "billing", "documentation", "no-show", "אדמיניסטרטיב", "תורים",
               "חיוב", "תיעוד")
OUTCOME_WORDS = ("outcome", "measur", "effect", "impact", "evidence", "result", "תוצאות", "מדיד")
HIGHER_ED_WORDS = ("higher education", "universit", "השכלה גבוהה", "אוניברסיט")


def parse_args() -> argparse.Namespace:
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    p.add_argument("--budget", type=float, required=True, help="hard cost cap in USD for all scenarios together")
    p.add_argument("--out", default="runs/acceptance")
    p.add_argument("--only", default="", help="comma-separated scenario steps to run, e.g. 3,6 (default: all)")
    return p.parse_args()


def has_any(text: str, words: tuple[str, ...]) -> bool:
    lowered = text.lower()
    return any(w.lower() in lowered for w in words)


@dataclass
class User:
    """Plays the user. Prepared answers are used in order per question kind. When none is left, a
    plan-approval question is approved and any other question gets "continue with assumptions"."""

    pre_plan: list[str] = field(default_factory=list)
    plan_approval: list[str] = field(default_factory=list)  # written change requests, before approving
    mid_research: list[str] = field(default_factory=list)

    def respond(self, kind: str) -> tuple[str, str]:
        prepared = getattr(self, kind)
        if prepared:
            return "answer", prepared.pop(0)
        return ("approve_plan", "") if kind == "plan_approval" else ("proceed_with_assumptions", "")


class AcceptanceRun:
    def __init__(self, service, budget: float, estimated_cost_usd, ResearchStatus) -> None:
        self.service = service
        self.budget = budget
        self.cost_of = estimated_cost_usd
        self.Status = ResearchStatus
        self.transcripts: dict[str, list[dict[str, Any]]] = {}
        self.over_budget = False

    # ------------------------------------------------------------------ budget

    def total_cost(self) -> float:
        return sum(self.cost_of(s.counters) for s in self.service._states.values())

    async def watchdog(self) -> None:
        while True:
            await asyncio.sleep(0.5)
            if self.total_cost() > self.budget:
                self.over_budget = True
                for state in list(self.service._states.values()):
                    if not state.is_closed:
                        await self.service.cancel(state.research_id)

    # ------------------------------------------------------------------ playing the user

    def question_entry(self, state, action: str, text: str) -> dict[str, Any]:
        p = state.pending_question
        return {
            "question_id": p.question_id, "kind": p.kind, "plan_version": p.plan_version,
            "context": p.context, "questions": [q.text for q in p.questions],
            "options": [o for q in p.questions for o in q.options],
            "searches_at_question": state.counters.searches,
            "plan_versions_at_question": len(state.plans),
            "queries_at_question": len(state.query_attempts),
            "user_action": action, "user_answer": text,
        }

    async def answer(self, state, user: User) -> None:
        action, text = user.respond(state.pending_question.kind)
        entry = self.question_entry(state, action, text)
        self.transcripts.setdefault(state.research_id, []).append(entry)
        await self.service.answer(state.research_id, entry["question_id"], action=action, free_text=text)

    async def drive(self, state, user: User, max_answers: int = 8) -> None:
        for _ in range(max_answers):
            if state.status is not self.Status.WAITING or self.over_budget:
                return
            await self.answer(state, user)

    async def drive_until(self, state, user: User, kind: str) -> None:
        """Answer questions until one of `kind` is waiting (or the research stops)."""
        for _ in range(6):
            if state.status is not self.Status.WAITING or state.pending_question.kind == kind:
                return
            await self.answer(state, user)

    # ------------------------------------------------------------------ evidence

    def evidence(self, state) -> dict[str, Any]:
        plans = [{
            "version": v.version,
            "approved": state.approved_plan_version == v.version,
            "refined_question": v.plan.refined_question,
            "topics": v.plan.topics,
            "queries": [s.query for s in v.plan.searches],
            "scope_change_from_previous": v.plan.scope_change_from_previous,
            "change_summary": v.plan.change_summary,
        } for v in state.plans]
        tools = [{"tool": d.tool, "status": t.status, "reason": d.reason, "input": t.input_summary[:240]}
                 for d, t in zip(state.decisions, state.tool_log, strict=False)]
        return {
            "research_id": state.research_id, "session_id": state.session_id,
            "request": state.original_request, "status": state.status.value, "end_note": state.end_note,
            "error": state.error, "kinds_asked": [c.kind for c in state.clarifications],
            "transcript": self.transcripts.get(state.research_id, []), "plans": plans,
            "approved_plan_version": state.approved_plan_version, "tool_calls": tools,
            "queries_searched": list(state.query_attempts), "mock_faults": state.mock_fault_by_query,
            "findings": len(state.findings), "sources": len(state.sources),
            "counters": state.counters.model_dump(),
            "estimated_cost_usd": round(self.cost_of(state.counters), 4),
            "report_excerpt": state.final_markdown[:700],
        }


# ----------------------------------------------------------------------------- scenarios


async def scenario_1_and_2(run: AcceptanceRun) -> list[dict[str, Any]]:
    service = run.service
    state = await service.start("acc-1", GENERAL)
    await run.drive(state, User(pre_plan=[GENERAL_ANSWER], plan_approval=[PLAN_CHANGE]))
    ev = run.evidence(state)
    t = ev["transcript"]
    first = t[0] if t else {}
    v1 = ev["plans"][0] if ev["plans"] else {}
    v2 = next((p for p in ev["plans"][1:] if p["queries"] != v1.get("queries")), None)
    approve = next((e for e in t if e["user_action"] == "approve_plan"), None)
    change = next((e for e in t if e["user_answer"] == PLAN_CHANGE), None)
    s1 = {
        "id": "1", "title": "בקשה כללית", "input": GENERAL,
        "action": f"answering the questions with: {GENERAL_ANSWER}",
        "research_ids": [state.research_id],
        "checks": {
            "the first stop is a pre-plan question": ev["kinds_asked"][:1] == ["pre_plan"],
            "at most 3 questions per round": all(len(e["questions"]) <= 3 for e in t),
            "nothing planned or searched before the answer": bool(first) and first["plan_versions_at_question"] == 0
            and first["searches_at_question"] == 0,
            "plan v1 follows the answers (higher education)": has_any(json.dumps(v1, ensure_ascii=False),
                                                                      HIGHER_ED_WORDS),
        },
        "evidence": ev,
    }
    s2 = {
        "id": "2", "title": "שינוי תוכנית", "input": GENERAL,
        "action": f"at the plan approval, answering: {PLAN_CHANGE}; then approving",
        "research_ids": [state.research_id],
        "checks": {
            "no search while the plan waited": all(e["searches_at_question"] == 0 for e in t
                                                   if e["kind"] == "plan_approval"),
            "an updated plan version was shown for approval": change is not None and v2 is not None
            and any(e["kind"] == "plan_approval" and (e["plan_version"] or 0) >= 2 for e in t),
            "the updated queries focus on measurable outcomes": v2 is not None
            and has_any(" ".join(v2["queries"]), OUTCOME_WORDS),
            "searching started only after the approval": approve is not None
            and approve["searches_at_question"] == 0 and state.counters.searches > 0,
            "the research completed with a report": ev["status"] == "completed",
        },
        "evidence": ev,
    }
    return [s1, s2]


async def scenario_3(run: AcceptanceRun) -> dict[str, Any]:
    state = await run.service.start("acc-3", HOSPITAL)
    await run.drive(state, User(pre_plan=[HOSPITAL_ANSWER], mid_research=[HOSPITAL_NARROWING]))
    ev = run.evidence(state)
    mid = next((e for e in ev["transcript"] if e["kind"] == "mid_research"), None)
    after_queries = ev["queries_searched"][mid["queries_at_question"]:] if mid else []
    later_reasons = " ".join(c["reason"] + c["input"] for c in ev["tool_calls"]
                             [next((i for i, c in enumerate(ev["tool_calls"])
                                    if c["tool"] == "ask_user" and "mid_research" in c["input"]), 0) + 1:])
    changed_plan = bool(mid) and len(ev["plans"]) > mid["plan_versions_at_question"]
    changed_search = has_any(" ".join(after_queries), ADMIN_WORDS)
    changed_report = has_any(later_reasons, ADMIN_WORDS)
    return {
        "id": "3", "title": "שינוי במהלך המחקר", "input": HOSPITAL,
        "action": ("mock findings that split into clinical vs administrative fields; at the mid-research "
                   f"question, answering: {HOSPITAL_NARROWING}"),
        "research_ids": [state.research_id],
        "checks": {
            "the manager asked a mid-research question after findings": mid is not None
            and mid["searches_at_question"] > 0,
            "it waited for the answer (status waiting, no search in between)": mid is not None,
            "the answer changed the plan, the search or the report": changed_plan or changed_search or changed_report,
            "the report follows the narrowing": has_any(state.final_markdown, ADMIN_WORDS),
            "the research completed with a report": ev["status"] == "completed",
        },
        "how_the_answer_was_used": {"plan_changed": changed_plan, "new_searches_narrowed": changed_search,
                                    "later_calls_mention_the_narrowing": changed_report,
                                    "queries_after_the_answer": after_queries},
        "evidence": ev,
    }


async def scenario_4(run: AcceptanceRun, request: str) -> dict[str, Any]:
    state = await run.service.start("acc-4", request)
    await run.drive(state, User(pre_plan=["כל הפרטים נמצאים בבקשה."]))
    ev = run.evidence(state)
    return {
        "id": "4", "title": "ממצאים מספקים", "input": request,
        "action": "approving the plan; the mock findings cover outcomes, costs and risks",
        "research_ids": [state.research_id],
        "checks": {
            "no mid-research question": "mid_research" not in ev["kinds_asked"],
            "the research completed with a report": ev["status"] == "completed",
            "the path differs from scenario 3": "mid_research" not in ev["kinds_asked"],
        },
        "note": "pre-plan question asked" if "pre_plan" in ev["kinds_asked"] else "no pre-plan question (detailed request)",
        "evidence": ev,
    }


async def scenario_5(run: AcceptanceRun) -> dict[str, Any]:
    service = run.service
    a_user = User(pre_plan=[GENERAL_ANSWER])
    # A stops at its first question; B starts at the same time.
    a, b = await asyncio.gather(service.start("acc-5-tab1", GENERAL), service.start("acc-5-tab2", REMOTE_WORK))
    a_question = run.question_entry(a, *a_user.respond(a.pending_question.kind)) if a.pending_question else None
    # B runs to its end while A waits.
    await run.drive(b, User(pre_plan=["חברות הייטק בישראל, מאז 2022."]))
    a_untouched = (a.status is run.Status.WAITING and a.counters.searches == 0 and a.findings == []
                   and a.pending_question is not None and a.pending_question.question_id == a_question["question_id"])
    # Back to A: answer its open question with a repeated click.
    double: list[str] = []
    runs_after_click = 0
    if a_question:
        run.transcripts.setdefault(a.research_id, []).append(a_question)
        runs_before = a.counters.manager_runs
        results = await asyncio.gather(*(service.answer(a.research_id, a_question["question_id"],
                                                        action=a_question["user_action"],
                                                        free_text=a_question["user_answer"]) for _ in range(2)),
                                       return_exceptions=True)
        double = ["ok" if not isinstance(r, Exception) else type(r).__name__ for r in results]
        runs_after_click = a.counters.manager_runs - runs_before
    await run.drive(a, a_user)
    ev_a, ev_b = run.evidence(a), run.evidence(b)
    later_a_questions = [q for e in ev_a["transcript"][1:] for q in e["questions"]]
    return {
        "id": "5", "title": "שתי שיחות והמשך", "input": f"A: {GENERAL} / B: {REMOTE_WORK}",
        "action": "A and B start together; A waits on its question while B runs to the end; back to A, its "
                  "open question is answered twice at once (repeated click); A runs to the end",
        "research_ids": [a.research_id, b.research_id],
        "checks": {
            "A stayed untouched while B ran": a_untouched,
            "the repeated click ran once": double.count("ok") == 1 and runs_after_click == 1,
            "A resumed from its open question (it was not asked again)": bool(a_question)
            and not any(q in later_a_questions for q in a_question["questions"]),
            "no findings or sources of B in A": all(f.query in a.query_attempts for f in a.findings)
            and all(s.query in a.query_attempts for s in a.sources.values())
            and all(f.query in b.query_attempts for f in b.findings),
            "separate sessions": [s.research_id for s in service.list_for_session("acc-5-tab1")] == [a.research_id],
            "both completed": ev_a["status"] == ev_b["status"] == "completed",
        },
        "repeated_click_results": double,
        "evidence": {"A": ev_a, "B": ev_b},
    }


async def scenario_6(run: AcceptanceRun, Limits) -> dict[str, Any]:
    service = run.service
    # 6a: a failed search (with its retry), an empty result and a tight search limit.
    service.limits = Limits(max_searches=7)
    failing = service.create("acc-6a", COSTS_AND_RISKS, mock=True)
    failing.mock_faults = ["fail", "empty"]
    await service.begin(failing.research_id)
    await run.drive(failing, User())
    ev_a = run.evidence(failing)
    fault_queries = set(failing.mock_fault_by_query)
    failed_q = next((q for q, f in failing.mock_fault_by_query.items() if f == "fail"), None)
    ended_explained = (ev_a["status"] == "completed" and bool(failing.report and (failing.report.gaps
                                                                                  or failing.report.limitations)))\
        or (ev_a["status"] == "failed" and "Missing:" in ev_a["end_note"])

    # 6b: cancel while the research is searching.
    service.limits = Limits()
    working = service.create("acc-6b", COSTS_AND_RISKS, mock=True)
    working.mock_faults = ["timeout"] * 5  # the searches hang, so the cancel arrives while searching
    await service.begin(working.research_id)
    await run.drive_until(working, User(), "plan_approval")
    searches_at_cancel = searches_later = -1
    if working.pending_question is not None and working.pending_question.kind == "plan_approval":
        q = working.pending_question.question_id
        task = asyncio.create_task(service.answer(working.research_id, q, action="approve_plan"))
        while working.counters.searches < 1 and not task.done():
            await asyncio.sleep(0.05)
        await service.cancel(working.research_id)
        await asyncio.gather(task, return_exceptions=True)
        searches_at_cancel = working.counters.searches
        await asyncio.sleep(5)
        searches_later = working.counters.searches
    ev_b = run.evidence(working)

    # 6c: cancel while waiting for an answer.
    waiting = await service.start("acc-6c", GENERAL)
    question = waiting.pending_question.question_id if waiting.pending_question else None
    await service.cancel(waiting.research_id)
    try:
        await service.answer(waiting.research_id, question or "Q1", free_text="late answer")
        late = "accepted"
    except Exception as exc:  # noqa: BLE001
        late = type(exc).__name__
    ev_c = run.evidence(waiting)

    return {
        "id": "6", "title": "כשל או גבול ריצה, וביטול", "input": f"6a, 6b: {COSTS_AND_RISKS} / 6c: {GENERAL}",
        "action": "6a: injected mock faults (first query fails, second is empty) with a 7-search limit; "
                  "6b: cancel while searching (the mock searches hang); 6c: cancel while waiting, then a late "
                  "answer",
        "research_ids": [failing.research_id, working.research_id, waiting.research_id],
        "checks": {
            "6a: the failed search was retried and stayed failed": failed_q is not None
            and failing.query_attempts.get(failed_q, 0) >= 2 and failing.counters.retries >= 1,
            "6a: the empty result was recorded": "empty" in failing.mock_fault_by_query.values(),
            "6a: the search limit was never passed": failing.counters.searches <= 7,
            "6a: no source from a failed or empty query": all(s.query not in fault_queries
                                                               for s in failing.sources.values()),
            "6a: ended with an explanation (gaps stated, or what is missing)": ended_explained,
            "6a: bounded manager turns": failing.counters.manager_turns <= service.limits.manager_max_turns_total,
            "6b: cancelled while searching, no report": ev_b["status"] == "cancelled" and working.report is None,
            "6b: no search after the cancel": searches_at_cancel >= 0 and searches_later == searches_at_cancel,
            "6c: cancelled while waiting and the late answer was refused": ev_c["status"] == "cancelled"
            and late != "accepted",
        },
        "late_answer_result": late,
        "evidence": {"6a": ev_a, "6b": ev_b, "6c": ev_c},
    }


# ----------------------------------------------------------------------------- report


def results_markdown(results: list[dict[str, Any]], total: float, budget: float, seconds: float) -> str:
    lines = ["# Acceptance scenarios: real Claude Haiku, mock (labelled) search", "",
             f"Run at {datetime.now():%Y-%m-%d %H:%M}. Estimated cost ${total:.4f} (budget ${budget:.2f}), "
             f"{seconds:.0f} s. Every source in these runs is mock (`https://mock.example/...`, marked [MOCK]).", "",
             "| # | Scenario | Input | Action | Result | Checks | Research ids |",
             "|---|---|---|---|---|---|---|"]
    for r in results:
        checks = r.get("checks", {})
        passed = sum(bool(v) for v in checks.values())
        ev = r.get("evidence", {})
        evs = [ev] if "research_id" in ev else list(ev.values())
        result = "; ".join(f"{e['research_id']}: {e['status']}, asked {e['kinds_asked'] or 'nothing'}, "
                           f"{e['counters']['searches']} searches" for e in evs) or r.get("error", "")
        lines.append(f"| {r['id']} | {r['title']} | {r['input']} | {r['action']} | {result.replace('|', '/')} | "
                     f"{passed}/{len(checks)} | {', '.join(r.get('research_ids', []))} |")
    for r in results:
        lines += ["", f"## Scenario {r['id']}: {r['title']}", ""]
        if r.get("error"):
            lines.append(f"**Error:** {r['error']}")
        for name, ok in r.get("checks", {}).items():
            lines.append(f"- {'PASS' if ok else 'FAIL'}: {name}")
        for key in ("note", "how_the_answer_was_used", "repeated_click_results", "late_answer_result"):
            if key in r:
                lines.append(f"- {key}: `{json.dumps(r[key], ensure_ascii=False)}`")
        ev = r.get("evidence", {})
        for e in ([ev] if "research_id" in ev else list(ev.values())):
            lines += ["", f"### {e['research_id']} ({e['status']})", "", f"Request: {e['request']}", ""]
            for q in e["transcript"]:
                lines.append(f"- **{q['question_id']} {q['kind']}**"
                             + (f" (plan v{q['plan_version']})" if q["plan_version"] else "")
                             + f": {' / '.join(q['questions'])}")
                lines.append(f"  - user: {q['user_action']}" + (f": {q['user_answer']}" if q["user_answer"] else ""))
            for p in e["plans"]:
                lines.append(f"- plan v{p['version']}{' (approved)' if p['approved'] else ''}: "
                             + "; ".join(p["queries"]))
            lines.append("- tool calls: " + " → ".join(f"{c['tool']}[{c['status']}]" for c in e["tool_calls"]))
            if e["end_note"]:
                lines.append(f"- ending: {e['end_note']}")
    return "\n".join(lines) + "\n"


async def main() -> int:
    args = parse_args()
    out = Path(args.out) / datetime.now().strftime("%Y%m%d-%H%M%S")
    os.environ["RUNS_DIR"] = str(out)
    sys.path.insert(0, str(ROOT))

    from deep_research.config import Limits, estimated_cost_usd
    from deep_research.logging_utils import RunLogger
    from deep_research.service import ResearchService
    from deep_research.state import ResearchStatus
    from deep_research.styles import EXAMPLES

    service = ResearchService(limits=Limits(), mock=True, logger=RunLogger(out))
    run = AcceptanceRun(service, args.budget, estimated_cost_usd, ResearchStatus)
    guard = asyncio.create_task(run.watchdog())
    started = time.time()
    results: list[dict[str, Any]] = []
    steps = [
        ("1+2", lambda: scenario_1_and_2(run)),
        ("3", lambda: scenario_3(run)),
        ("4", lambda: scenario_4(run, EXAMPLES[1])),
        ("5", lambda: scenario_5(run)),
        ("6", lambda: scenario_6(run, Limits)),
    ]
    only = {s.strip() for s in args.only.split(",") if s.strip()}
    steps = [(name, step) for name, step in steps if not only or name in only or set(name.split("+")) & only]
    try:
        for name, step in steps:
            if run.over_budget:
                results.append({"id": name, "title": "skipped", "input": "", "action": "",
                                "error": "skipped: budget reached"})
                continue
            t0 = time.time()
            try:
                produced = await step()
            except Exception as exc:  # noqa: BLE001 - recorded, the other scenarios still run
                produced = {"id": name, "title": "error", "input": "", "action": "",
                            "error": f"{type(exc).__name__}: {exc}"}
            results += produced if isinstance(produced, list) else [produced]
            print(f"scenario {name}: {time.time() - t0:.0f} s, total cost so far ${run.total_cost():.4f}", flush=True)
    finally:
        guard.cancel()

    reports = out / "reports"
    reports.mkdir(parents=True, exist_ok=True)
    for state in service._states.values():
        service.logger.flush(state)
        if state.final_markdown:
            (reports / f"{state.research_id}.md").write_text(state.final_markdown, encoding="utf-8")
    total = run.total_cost()
    seconds = time.time() - started
    (out / "results.json").write_text(json.dumps(
        {"estimated_cost_usd": round(total, 4), "budget_usd": args.budget, "over_budget": run.over_budget,
         "seconds": round(seconds), "results": results}, ensure_ascii=False, indent=1, default=str), encoding="utf-8")
    (out / "results.md").write_text(results_markdown(results, total, args.budget, seconds), encoding="utf-8")
    for r in results:
        checks = r.get("checks", {})
        print(f"{r['id']}: {sum(bool(v) for v in checks.values())}/{len(checks)} checks"
              + (f"  ERROR {r['error']}" if r.get("error") else ""))
        for check, ok in checks.items():
            if not ok:
                print(f"   FAIL: {check}")
    print(f"total estimated cost ${total:.4f}; {seconds:.0f} s; output {out}")
    return 0


if __name__ == "__main__":
    sys.exit(asyncio.run(main()))
