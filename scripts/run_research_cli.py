"""Run one research from the command line with prepared user answers, under a hard cost cap.

Uses the real agents on Claude (API calls, costs money). Example:

    uv run python scripts/run_research_cli.py --mock --budget 0.02 --max-searches 5 --out runs/dev

The user's answers are prepared per question kind; a plan-approval question is approved. A watchdog
estimates the cost from the usage counters and cancels the research if it passes the budget.
"""

from __future__ import annotations

import argparse
import asyncio
import json
import os
import sys
import time
from pathlib import Path

PRICE_INPUT_PER_M = 0.10   # Claude Haiku 5.5, USD per 1M input tokens
PRICE_OUTPUT_PER_M = 0.50  # USD per 1M output tokens
PRICE_PER_SEARCH = 0.01    # Anthropic web search, USD per search


def parse_args() -> argparse.Namespace:
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    p.add_argument("--request", default="חקור סוכני AI בחינוך")
    p.add_argument("--mock", action="store_true", help="mock web search (the agents still run on Claude)")
    p.add_argument("--budget", type=float, required=True, help="hard cost cap in USD")
    p.add_argument("--max-searches", type=int, default=5)
    p.add_argument("--web-search-max-uses", type=int, default=1)
    p.add_argument("--planned-searches", type=int, default=4)
    p.add_argument("--pre-plan-answer", default="השכלה גבוהה (אוניברסיטאות). המטרה: המלצה על פיילוט למוסד. "
                                                "אזור: ישראל ואירופה. טווח זמן: 2024-2026.")
    p.add_argument("--mid-research-answer", default="להתמקד ביישומי הוראה עם תוצאות מדידות.")
    p.add_argument("--out", default="runs/dev")
    return p.parse_args()


def cost(counters) -> float:
    return (counters.input_tokens * PRICE_INPUT_PER_M / 1e6
            + counters.output_tokens * PRICE_OUTPUT_PER_M / 1e6
            + counters.web_search_requests * PRICE_PER_SEARCH)


async def main() -> int:
    args = parse_args()
    # Settings read at import time must be set before importing the app.
    os.environ["WEB_SEARCH_MAX_USES"] = str(args.web_search_max_uses)
    os.environ["PLANNED_SEARCHES"] = str(args.planned_searches)
    os.environ["RUNS_DIR"] = args.out
    sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

    from deep_research.config import Limits
    from deep_research.logging_utils import RunLogger
    from deep_research.service import ResearchService
    from deep_research.state import ResearchStatus

    limits = Limits(max_searches=args.max_searches, max_clarification_rounds=4)
    service = ResearchService(limits=limits, mock=args.mock, logger=RunLogger(args.out))
    transcript: list[dict] = []
    over_budget = {"hit": False}
    holder: dict = {}

    async def watchdog() -> None:
        while True:
            await asyncio.sleep(0.25)
            state = holder.get("state") or next(iter(service._states.values()), None)
            if state is not None and not state.is_closed and cost(state.counters) > args.budget:
                over_budget["hit"] = True
                await service.cancel(state.research_id)
                return

    guard = asyncio.create_task(watchdog())
    started = time.time()
    try:
        state = await service.start("cli", args.request)
        holder["state"] = state
        while state.status is ResearchStatus.WAITING:
            pending = state.pending_question
            questions = [q.text for q in pending.questions]
            if pending.kind == "plan_approval":
                action, text = "approve_plan", ""
            elif pending.kind == "pre_plan":
                action, text = "answer", args.pre_plan_answer
            else:
                action, text = "answer", args.mid_research_answer
            transcript.append({"question_id": pending.question_id, "kind": pending.kind, "context": pending.context,
                               "questions": questions, "options": [q.options for q in pending.questions],
                               "user_action": action, "user_answer": text})
            await service.answer(state.research_id, pending.question_id, action=action, free_text=text)
    finally:
        guard.cancel()

    state = holder.get("state") or next(iter(service._states.values()))
    out = Path(args.out)
    out.mkdir(parents=True, exist_ok=True)
    summary = {
        "research_id": state.research_id,
        "mock_search": args.mock,
        "status": state.status.value,
        "end_note": state.end_note,
        "over_budget": over_budget["hit"],
        "estimated_cost_usd": round(cost(state.counters), 4),
        "budget_usd": args.budget,
        "seconds": round(time.time() - started, 1),
        "counters": state.counters.model_dump(),
        "transcript": transcript,
        "plans": [{"version": p.version, "approval_note": p.approval_note,
                   "refined_question": p.plan.refined_question, "topics": p.plan.topics,
                   "queries": [s.query for s in p.plan.searches]} for p in state.plans],
        "decisions": [d.model_dump() for d in state.decisions],
        "findings": [{"id": f.finding_id, "query": f.query, "sources": f.source_ids} for f in state.findings],
        "sources": {k: {"title": s.title, "url": s.url, "mock": s.mock} for k, s in state.sources.items()},
    }
    (out / f"{state.research_id}_summary.json").write_text(json.dumps(summary, ensure_ascii=False, indent=1),
                                                          encoding="utf-8")
    if state.final_markdown:
        (out / f"{state.research_id}_report.md").write_text(state.final_markdown, encoding="utf-8")
    print(json.dumps({k: summary[k] for k in ("research_id", "status", "end_note", "over_budget",
                                               "estimated_cost_usd", "seconds", "counters")},
                     ensure_ascii=False, indent=1))
    return 0


if __name__ == "__main__":
    sys.exit(asyncio.run(main()))
