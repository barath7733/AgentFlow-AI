# AgentFlow AI 2.0 — Local evidence edition

A portfolio-ready **local multi-agent orchestration prototype** with a cinematic, responsive research workspace. FastAPI serves a LangGraph state graph, SQLite stores account-specific research history, and ReportLab exports the source-backed brief.

**Important:** This edition has no external AI API, LLM calls, live search, or provider fallback. Its agents use deterministic local logic, a small set of original built-in study notes, and optional evidence pasted by you. Report structure is checked automatically; facts are not independently verified. The score is a structural rubric, not an AI confidence or accuracy score. Describe it honestly during interviews.

## Start on Windows (PowerShell)

1. Extract this complete ZIP into a **new folder**. Keep your previous version separate; do not copy an existing `.env`, database, or virtual environment into this folder.
2. Open the extracted `AgentFlow-AI` folder in Antigravity or your editor. Open PowerShell there.
3. Python 3.12 is recommended (the version used for these tests).

```powershell
py -3.12 -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r requirements.txt
.\.venv\Scripts\python.exe -m uvicorn app.main:app --reload
```

Open http://127.0.0.1:8000/ in your browser. Create a **new local account** with an email-shaped identifier and a password of at least eight characters. An actual email inbox is not needed; no emails are sent. Use a unique password. No API keys or .env edits are required. Installing Python packages needs internet access; after dependencies are available, the app runs locally.

If `py` is unavailable, check that Python 3.12 is installed and use `python -m venv .venv`. If port 8000 is busy, stop the old server (Ctrl+C) or use `--port 8001` and open the corresponding local address. If a previously loaded page shows the old style, refresh with Ctrl+F5.

## Portfolio demo

- Choose **Compare RAG and fine-tuning**, then Run workflow.
- Review the agent cards, timings, source count, activity events, and structural quality rubric.
- Click a numbered citation in the report to jump to its source note.
- Try **Explain photosynthesis** with an evidence excerpt: "Photosynthesis converts light energy into chemical energy." This shows how user-supplied evidence works.
- Try an unsupported topic without notes. The system retains a draft marked as needing evidence instead of inventing findings.
- Download the PDF and switch between dark and light mode.

The local graph executes very quickly. Some stages may complete between browser polling intervals; the activity log retains completed events and actual measured durations.

## Eight improvements

1. Safe Markdown rendering: headings, lists, tables, inline emphasis, clean copied text.
2. Error recovery: current report is saved after each writer stage, even if a later stage fails; restart marks interrupted tasks.
3. Critic: explicit weighted rubric, bounded revisions and an early stop when no relevant evidence exists.
4. Source manager: keyword relevance ranking, normalized text deduplication, numbered clickable references, source provenance.
5. Dashboard: actual local agent steps, reviews, elapsed time, per-stage durations, structural quality, event timeline.
6. PDF export: formatted report, source notes, review status, structural score, repeating page footer.
7. Offline testing: graph, review limits, recovery, private history and PDF tests. No model or search API keys.
8. UI: cinematic gradient hero, orbital CSS artwork, glass-toned surfaces, accessible focus indicators, dark/light themes, mobile layout and sidebar.

## Architecture

## System Architecture

```mermaid
flowchart TD
    A[User Interface] --> B[FastAPI Backend]
    B <--> D[(SQLite Database)]
    B --> C[LangGraph Orchestrator]
    C --> E[Planner Agent]
    E --> F[Researcher Agent]
    G[Local Evidence] --> F
    F --> H[Writer Agent]
    H --> I[Critic Agent]
    I --> J{Review Result}
    J -->|Passed| K[Final Report]
    J -->|Revise| H
    J -->|Limit reached or no evidence| M[Unapproved Draft]
    K --> L[PDF Export]
    M --> L
```
```

Researcher ranks local notes by overlapping meaningful keywords; notes are not guaranteed to be relevant or correct. Writer assembles the actual selected text. Critic checks required sections (25), evidence presence (25), citation coverage (25), citation integrity (15), and limitation disclosure (10). Missing evidence is not repeatedly rewritten. Unsupported topics need supplied evidence. Selected notes are stored in the current user's report; do not include sensitive information.

The tool does not generate arbitrary new factual answers and cannot evaluate semantic correctness. It is an offline engineering demonstration, not a deployed autonomous AI service.

## Test commands

```powershell
.\.venv\Scripts\python.exe -m unittest discover -s tests -v
node tests/report_format.test.js
```

Node.js is optional and only required for formatter tests. Tests use a temporary SQLite database and do not touch your research history.

CLI demo: `.\.venv\Scripts\python.exe -m app.demo "Compare RAG and fine-tuning"`.

## Configuration and privacy

All defaults work without configuration. Optional local settings are documented in `.env.example`. The new database is `data/agentflow-local.db`, separate from the previous edition. Local sessions reset on server restart if no persistent secret is configured. Do not expose the development server to the public internet. This prototype uses a single server process; do not run multiple worker processes against its in-memory job queue.

## Verification and limitations

Automated tests were run in a Linux/Python 3.12 environment. Windows and a full interactive visual browser test could not be verified here; the browser executable was unavailable. JavaScript syntax, formatter rendering logic, HTML control references, and API/PDF behavior were validated. No environment can guarantee zero future errors. This release includes no existing users, old data, secret keys, or virtual environments.
