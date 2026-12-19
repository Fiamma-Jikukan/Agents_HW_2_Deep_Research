# Acceptance scenarios

The six scenarios of the assignment, each shown in two ways:

- **Offline tests** (`tests/test_acceptance.py`, run with `uv run pytest`). A scripted model plays every
  agent and the search is mock. They prove the rules that code enforces: the stops, the approval gate,
  the resume point, the separation of conversations, the limits and the failure endings. They are
  deterministic and free.
- **Live runs** (`scripts/run_acceptance.py`). The manager and every inner agent run on **Claude Haiku
  5.5**; only the web search is mock. They show what the real model decides. Every mock source has a
  `https://mock.example/...` address and is marked **[MOCK]** in the app, the logs and the reports.
  Evidence from real web search is in the two full research runs, documented separately.

Reproduce the live runs (about $0.11 in Claude calls, no search fees):

```
uv run python scripts/run_acceptance.py --budget 0.12            # all scenarios
uv run python scripts/run_acceptance.py --budget 0.03 --only 3   # one scenario
```

Each run writes `runs/acceptance/<timestamp>/`: `results.md` (table, transcripts, plan versions, tool
calls), `results.json`, `logs/<research>.jsonl` (every tool call with input, output summary, status and
the manager's reason, plus events), `states/<research>.json` (the saved state) and `reports/`.

## Results

| # | Scenario | Input | Action | Result (live run) | Evidence |
|---|---|---|---|---|---|
| 1 | General request | `חקור סוכני AI בחינוך` | Answer the pre-plan questions: `השכלה גבוהה בישראל. המטרה: החלטה של הנהלת מוסד על פיילוט. טווח זמן: 2024-2026.` | Before planning, Haiku asked 3 questions: purpose and audience, geography, and which kind of agents. Nothing was planned or searched before the answer. Plan v1 followed the answers: higher-education pilots, outcomes and risks. | R-3517eae2 in `20261219-124931` · tests `test_scenario_1_*` |
| 2 | Plan change | Same research | At the plan approval, answer `להתמקד בהשכלה גבוהה ובתוצאות מדידות`, then approve | 0 searches while v1 waited. Plan v2 was created, not approved, and shown for approval; its queries changed to measured outcomes (RCTs, retention, response time, cost). Searching started only after v2 was approved (8 searches), and the research completed with a report. | R-3517eae2 in `20261219-124931` · tests `test_scenario_2_*` |
| 3 | Change during the research | `חקור שימוש בסוכני AI בבתי חולים`; pre-plan answer: a pilot in one field only, chosen after the first findings | Mock findings split into two fields that cannot be compared (clinical vs administrative). Answer the mid-research question: `להתמקד רק בסוכנים אדמיניסטרטיביים: זימון תורים, חיוב ותיעוד` | After the approved first batch (5 searches), the manager stopped with a mid-research question offering the two fields, and waited. The answer led to plan v2, marked as a scope change, which went back for approval. The new searches were on scheduling, billing and documentation, and the report is about administrative agents. | R-f6337ded in `20261219-131133` · tests `test_scenario_3_*` |
| 4 | Enough findings | The detailed example: compare AI agents for academic advising and student services in Israel and Europe, 2024-2026, for a pilot decision (outcomes, costs, risks) | Approve the plan | No pre-plan question and no mid-research question: plan → approval → search → report. This path differs from scenario 3. | R-5354520f in `20261219-124931` · test `test_scenario_4_*` |
| 5 | Two conversations and resume | A: `חקור סוכני AI בחינוך` · B: a detailed remote-work request | A and B start together. A waits on its question while B runs to the end. Then A's open question is answered twice at once (repeated click). | While B ran, A stayed untouched (same open question, 0 searches). The repeated click ran once: `ok` and `ResearchBusyError`. A resumed from its open question (it planned next and did not ask again), and each research holds only its own findings and sources. Both completed. | A R-da5c9448, B R-0758e421 in `20261219-124931` · test `test_scenario_5_*` |
| 6 | Failure or limit, and cancel | 6a, 6b: a detailed costs-and-risks request · 6c: `חקור סוכני AI בחינוך` | 6a: injected mock faults (one query fails, one is empty) with a 7-search limit. 6b: cancel while searching. 6c: cancel while waiting, then send a late answer. | 6a: the batch came back `partial`. The failure was retried once (retries = 1) and stayed failed, and the empty result was recorded. The limit was used exactly (7 of 7), no source came from the bad queries, and the report states the gaps. 6b: `cancelled` while a search ran, with no report and no search after the cancel; the ending says what was done and what is missing. 6c: `cancelled` while waiting; the late answer was refused (`DuplicateAnswerError`). | 6a R-57a64e3c, 6b R-d9c5efe7, 6c R-f6102b4a in `20261219-130217` · tests `test_scenario_6_*` |

Offline, all six scenarios pass (`tests/test_acceptance.py`, 14 tests). Live, every automatic check
passed in the runs listed above (scenarios 1-2: 9/9, 3: 5/5, 4: 3/3, 5: 6/6, 6: 9/9).

The offline tests also cover cases a live run cannot force reliably:

- a written "yes" at the plan approval is not an approval, so the search stays blocked;
- a search sent in the same model response as a question is blocked;
- a manager that keeps searching is stopped by the turn limit and ends with an explanation;
- when there are no findings at all, the report is refused (no simulated success) and the research ends
  `failed` with what was done and what is missing.

## Notes

- **Scenario 5, research A** asked one more question in the middle: write with the current limits, or
  wait for sources from the user. The scripted user answered "continue with assumptions". The question was
  legitimate (a gap only the user could fill), but scenario 4 shows the path without such a question.
- **Earlier attempts.** The first run (`20261219-124931`) also ran scenarios 3 and 6, and they fell short:
  - **Scenario 3.** The prepared pre-plan answer said "all kinds of uses", which had already chosen the
    direction, so the manager rightly did not ask again.
  - **Scenario 6.** The search agent had searched a failing query twice by itself, so the limit ran out
    before the tool's retry.
  - **Fixes.** The scenario answers were corrected. A failure is now retried only by `search_web`, where
    it is counted, and the search agent rewords only after an empty result. The manager is now told when
    the search is mock.
  - **The second attempt at scenario 3** (`20261219-130217`, research R-2d014480). The answer still said
    to "check all types first", and the manager wrote a comparative report instead of asking. The answer
    was then made explicit (one field, chosen after the first findings), and one example line was added
    to the manager's rule for mid-research questions.
  - All these runs are kept as they are.
- **Problems these tests found and fixed:**
  - **A plan-approval question offered an "approve" option.** Choosing it sent an ordinary answer, so
    the plan stayed unapproved. Plan-approval questions now have no options; only the Approve button
    approves, and the manager is told that a written answer is not an approval.
  - **The search agent sometimes searched the same query twice.** It now searches once per query.
- **Cost of the live runs:** $0.113 (`20261219-124931`), $0.037 (`20261219-130217`), $0.031
  (`20261219-131133`).
