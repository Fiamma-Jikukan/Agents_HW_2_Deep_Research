"""Tool-call log and state snapshots on disk (JSON Lines and JSON), one file per research."""

from __future__ import annotations

import json
import os
from pathlib import Path

from .contracts import utc_now
from .state import ResearchState

RUNS_DIR = Path(os.getenv("RUNS_DIR", "runs"))


class RunLogger:
    """Appends each research's new tool-log entries and events to runs/logs/<research_id>.jsonl,
    and writes the latest state to runs/states/<research_id>.json."""

    def __init__(self, runs_dir: Path | str | None = None) -> None:
        self.runs_dir = Path(runs_dir) if runs_dir else RUNS_DIR
        self._flushed: dict[str, int] = {}

    def _log_path(self, state: ResearchState) -> Path:
        path = self.runs_dir / "logs" / f"{state.research_id}.jsonl"
        path.parent.mkdir(parents=True, exist_ok=True)
        return path

    def event(self, state: ResearchState, event: str, **data) -> None:
        record = {"at": utc_now(), "type": "event", "event": event, "research_id": state.research_id,
                  "session_id": state.session_id, "status": state.status.value, **data}
        with self._log_path(state).open("a", encoding="utf-8") as f:
            f.write(json.dumps(record, ensure_ascii=False, default=str) + "\n")

    def flush(self, state: ResearchState) -> None:
        start = self._flushed.get(state.research_id, 0)
        entries = state.tool_log[start:]
        if entries:
            with self._log_path(state).open("a", encoding="utf-8") as f:
                for entry in entries:
                    record = {"type": "tool", "research_id": state.research_id, **entry.model_dump()}
                    f.write(json.dumps(record, ensure_ascii=False) + "\n")
        self._flushed[state.research_id] = len(state.tool_log)
        snapshot = self.runs_dir / "states" / f"{state.research_id}.json"
        snapshot.parent.mkdir(parents=True, exist_ok=True)
        snapshot.write_text(json.dumps(state.snapshot(), ensure_ascii=False, indent=1), encoding="utf-8")
