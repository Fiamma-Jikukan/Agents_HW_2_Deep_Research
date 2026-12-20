# Deep Research with a manager agent and tools

Stav Tchizik, Aviram Yirmiyahu Levi

Assignment 2 of the AI Engineering course (Dr. Paul Avrahami). This is an upgrade of the Lab 4 deep-research app: the fixed
*plan → search → write* sequence is replaced by a **research manager agent** that chooses the next tool after
every result, asks the user focused questions at three points, pauses while it waits for an answer, and resumes the
same research from the same point.

- **Manager tools:** `plan_research`, `search_web`, `write_report`, `ask_user`. The first three wrap the lab's planner,
  search and writer agents.
- **Clarification points:**
  - **A**, before the plan: up to 3 questions, only if details are missing.
  - **B**, plan approval before the first search: mandatory, enforced in code.
  - **C**, during the research: only on a real need.
- **Stop and resume:**
  - The run pauses on `ask_user`.
  - The answer is matched by research id and question id, then the same manager continues with its history.
  - Repeated clicks and tool calls made in the same response as a question are blocked.
- **Limits:** searches, clarification rounds, retries, manager turns and inner-agent turns are all counted across the
  whole research and enforced in code.
- **Reports:** in Hebrew. They cite only sources that the search actually returned, and they state assumptions,
  limitations and gaps.

The explanation document (architecture, tool map, clarification points, stop/resume, impact analysis) is
[docs/explanation.pdf](docs/explanation.pdf) (Hebrew, 4 pages; source: [docs/explanation.md](docs/explanation.md)). The acceptance-scenario results are in
[docs/acceptance.md](docs/acceptance.md).

## Model and libraries

All agents (manager, planner, search and writer) run on **Claude Haiku 5.5** (`claude-haiku-5-5`):

- The agents run through the **OpenAI Agents SDK**, connected to Anthropic's OpenAI-compatible endpoint, as in Lab 4.
- Web search calls Anthropic's `web_search_20250305` tool through the official `anthropic` SDK. Only that API returns
  the result blocks with the real URLs, and the app takes source URLs only from those blocks.
- OpenAI tracing is off; the app keeps its own tool-call log instead.

| Library | Version |
|---|---|
| Python | 3.12.12 |
| openai-agents | 0.15.1 |
| openai | 2.34.0 |
| anthropic | 0.107.1 |
| gradio | 6.14.0 |
| pydantic | 2.13.3 |
| python-dotenv | 1.2.2 |
| pytest / pytest-asyncio (dev) | 9.2.0 / 1.5.0 |

Exact versions of every dependency are pinned in `uv.lock` and `requirements.txt`.

## Install

With [uv](https://docs.astral.sh/uv/), which is recommended:

```powershell
uv sync                      # creates .venv with Python 3.12 and installs the app and the test tools
copy .env.example .env       # then put your Anthropic API key in .env
```

With pip:

```powershell
py -3.12 -m venv .venv
.venv\Scripts\activate
pip install -r requirements.txt
pip install pytest pytest-asyncio   # only for the tests
copy .env.example .env
```

## Run

```powershell
uv run python -m deep_research.app        # or: python -m deep_research.app inside the venv
```

Open http://127.0.0.1:7860.

1. Write a research request and press **Investigate**.
2. When a question appears, answer it in the answer box (or pick an option) and press **שלח תשובה · Answer**.
3. A plan is approved **only** with the **אשר תוכנית · Approve plan** button. A written answer can ask for a change
   or a narrower plan, but it never approves.
4. **המשך לפי הנחות · Proceed with assumptions** continues without an answer; the assumptions are recorded and
   appear in the report. **בטל מחקר · Cancel** stops the research at any time.
5. Several researches can run in one session. Switch between them with the research list at the top. Each research
   keeps its own state and resumes from where it stopped.

The **חיפוש מדומה (mock)** checkbox applies to each new research:

- **Unchecked:** real web search.
- **Checked:** labelled fake results ([MOCK], `mock.example` URLs) for tests and failure demos. The agents still run
  on Claude.

`SEARCH_MODE` in `.env` only sets whether the box starts checked.

The plan, the findings and sources, the counters and the tool log are shown in the sections under the chat.

## Environment variables

Copy `.env.example` to `.env`. Only the key is required; the rest have the defaults shown.

| Variable | Default | Meaning |
|---|---|---|
| `ANTHROPIC_API_KEY` | (required) | Anthropic API key. `.env` is git-ignored; never commit it. |
| `MANAGER_MODEL`, `AGENT_MODEL`, `SEARCH_MODEL` | `claude-haiku-5-5` | Model of the manager; of the planner and writer; of web search. |
| `SEARCH_MODE` | `real` | `real` or `mock`: the default of the mock checkbox. |
| `WEB_SEARCH_MAX_USES` | `2` | Web search requests Anthropic may make within one search. |
| `PLANNED_SEARCHES` | `5` | How many queries the planner proposes. |
| `RUNS_DIR` | `runs` | Where the tool logs and state snapshots are written. |

## Run limits

They are set in `.env` and enforced in code. Counters cover the whole research, are never reset, and are kept across
stops and resumes.

| Variable | Default | What happens at the limit |
|---|---|---|
| `MAX_SEARCHES` | 15 | `search_web` returns `limit_reached`; the manager writes the report from the findings it has and states the gaps. |
| `MAX_QUERIES_PER_BATCH` | 5 | Extra queries in a batch are not run, and the manager is told. |
| `MAX_CLARIFICATION_ROUNDS` | 4 | Each question round counts as one, plan approvals included. At the limit `ask_user` is refused, and the research continues on explicit assumptions. |
| `MAX_RETRIES_PER_SEARCH` | 1 | A failed search is retried once, and the retry is counted. |
| `MANAGER_MAX_TURNS_PER_SEGMENT` | 12 | Manager turns between two stops. |
| `MANAGER_MAX_TURNS_TOTAL` | 40 | Manager turns in the whole research; at the limit the research fails with an explanation of what was done and what is missing. |
| `INNER_AGENT_MAX_TURNS` | 4 | Turns of each planner, search or writer run. |
| `SEARCH_TIMEOUT_S` | 90 | Timeout of one search; a timeout is a failed search. |

The mandatory plan approval is never skipped because of a limit.

## Tests and scripts

```powershell
uv run pytest            # 75 offline tests: scripted models and mock search, no API calls, no cost
```

The tests cover the contracts, the state rules, the search tool, the service (stop, resume, cancel, locks, limits),
the UI handlers, the evidence export, and the six acceptance scenarios (`tests/test_acceptance.py`).

These scripts call the real API and **cost money**. Each one has a hard budget that cancels the research when the
estimated cost passes it.

| Script | What it does |
|---|---|
| `scripts/run_acceptance.py --budget 0.12` | Runs the six acceptance scenarios on Claude with mock search, plays the user, checks the required behaviour and writes `runs/acceptance/<time>/`. `--only 3,6` runs some of them. |
| `scripts/run_research_cli.py --budget 0.05 [--mock]` | Runs one research from the command line with prepared answers. |

`scripts/export_run.py R-xxxxxxxx --out runs/real/<name>` makes no API calls. It turns a saved research into
submission evidence: `report.md`, `transcript.md` (questions and answers), `plans.md` (every plan version and the
queries before and after a change), `tool_log.md`, `summary.json`, and the raw `state.json` and `log.jsonl`.

`scripts/build_explanation_pdf.py` also makes no API calls. It rebuilds `docs/explanation.pdf` from the Markdown
(headless Edge through Playwright; the command is in the script's docstring).

## Evidence

Real-search runs and mock tests are kept apart.

| Folder | What | Search |
|---|---|---|
| `runs/real/run1_general/` | Run 1: a general request, clarifications, a plan change at B, the report | **real** |
| `runs/real/run2_detailed/` | Run 2: a detailed request with a short path (no questions before the plan) | **real** |
| `runs/acceptance/<time>/` | The live acceptance-scenario runs (logs, states, reports, `results.md`) | mock ([MOCK]) |
| `tests/` | Offline tests of every scenario and rule | mock / scripted |

While the app runs, every research is also logged to `runs/logs/<id>.jsonl` and `runs/states/<id>.json`. These are
local and git-ignored; export the ones you want to keep with `scripts/export_run.py`.

## Project layout

```
deep_research/
  app.py             Gradio UI (python -m deep_research.app)
  service.py         ResearchService: start, answer (resume), cancel, per-research lock, limits, endings
  manager_agent.py   the manager: instructions, live status, tools, pause rule
  tools.py           plan_research, search_web, write_report, ask_user: gates, counters, structured statuses
  hooks.py           run hooks (turn and token counts, tool lock) and the pause_or_finish rule
  planner_agent.py   the lab's planner, extended: refined question, scope, topics, plan changes
  search_agent.py    the lab's search agent, on Anthropic web search; sources only from result blocks
  writer_agent.py    the lab's writer: a Hebrew report; citations checked against the stored sources
  contracts.py       Pydantic contracts: plan, search results, clarification request, answer, report
  state.py           per-research state: clarifications, plan versions and approval, findings, sources, counters
  mock_search.py     labelled fake search results and injected failures
  config.py          settings, limits and cost estimate
  logging_utils.py   tool log (JSONL) and state snapshots
  views.py, styles.py  how the UI shows the state
scripts/             acceptance runner, CLI runner, evidence export
tests/               offline tests
docs/                explanation document and acceptance results
runs/                evidence (real runs and acceptance runs)
references/          the course lab and app this project builds on
```

## Notes

- **No email.** The lab's email agent was not ported; the report is shown in the UI. The assignment makes sending
  optional.
- **State lives in memory, per server run**, as the assignment allows. The logs and snapshots on disk are for
  evidence; a research is not restored after a server restart.
- **Cost (Claude Haiku 5.5):**
  - Prices: $0.10 per million input tokens, $0.50 per million output tokens, and $0.01 per web search request.
  - The two real runs cost about $0.15 and $0.12; a mock-search research costs about $0.02–0.04.
  - The counters panel shows the tokens and the web search requests of each research.
