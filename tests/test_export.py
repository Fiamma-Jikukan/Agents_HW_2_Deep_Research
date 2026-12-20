"""The evidence export reads a saved research (state and log) and writes the submission files."""

from __future__ import annotations

import importlib.util
import json
import sys
from pathlib import Path

from test_acceptance import ASK_APPROVAL, ASK_PRE, GENERAL, PLAN, WRITE, make_service, scripted
from scripted_model import plan_json

SCRIPT = Path(__file__).resolve().parents[1] / "scripts" / "export_run.py"
spec = importlib.util.spec_from_file_location("export_run", SCRIPT)
export_run = importlib.util.module_from_spec(spec)
spec.loader.exec_module(export_run)


async def test_export_writes_transcript_plans_and_tool_log(tmp_path, monkeypatch):
    narrowed = plan_json(topics=("תוצאות מדידות",), queries=("AI tutors measured outcomes",), scope_change=True)
    model = scripted(
        [ASK_PRE, PLAN, ASK_APPROVAL,
         ("plan_research", {"reason": "narrowed", "requested_change": "תוצאות מדידות"}),
         ("ask_user", {"kind": "plan_approval", "questions": ["לאשר את גרסה 2?"], "reason": "scope changed"}),
         ("search_web", {"queries": ["AI tutors measured outcomes"], "reason": "v2 approved"}),
         WRITE],
        plans=[plan_json(), narrowed])
    service = make_service(tmp_path, model)
    state = await service.start("s", GENERAL)
    await service.answer(state.research_id, "Q1", free_text="השכלה גבוהה")
    await service.answer(state.research_id, "Q2", free_text="תוצאות מדידות")
    await service.answer(state.research_id, "Q3", action="approve_plan")

    out = tmp_path / "evidence"
    monkeypatch.setattr(sys, "argv", ["export_run.py", state.research_id, "--runs-dir", str(tmp_path),
                                      "--out", str(out)])
    assert export_run.main() == 0

    transcript = (out / "transcript.md").read_text(encoding="utf-8")
    assert GENERAL in transcript and "השכלה גבוהה" in transcript and "approved the plan (button)" in transcript
    plans = (out / "plans.md").read_text(encoding="utf-8")
    assert "Queries before and after the plan change (v1 → v2)" in plans
    assert "AI tutors measured outcomes" in plans and "## Plan v1 (not approved)" in plans
    log = (out / "tool_log.md").read_text(encoding="utf-8")
    assert "| plan_research |" in log and "| answered |" in log
    summary = json.loads((out / "summary.json").read_text(encoding="utf-8"))
    assert summary["status"] == "completed" and summary["approved_plan_version"] == 2 and summary["mock_search"]
    assert [q["query"] for q in summary["searched_queries"]] == ["AI tutors measured outcomes"]
    assert (out / "report.md").exists() and (out / "state.json").exists() and (out / "log.jsonl").exists()
