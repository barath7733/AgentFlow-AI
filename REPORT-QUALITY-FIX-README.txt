AgentFlow AI — Report completeness and critic review update

This is cumulative: it includes the earlier HTTP 413 and 429 fixes.

Apply to your existing project:
1. Stop Uvicorn with Ctrl+C.
2. Extract this archive to a separate folder.
3. Copy the extracted app and tests folders into the EXISTING AgentFlow-AI folder.
   Select Replace files in destination; do not delete existing folders.
   Back up any files you have edited yourself.
4. Restart:
   .\.venv\Scripts\python.exe -m uvicorn app.main:app --reload
5. Refresh and run a new research goal.

No change to .env, API keys, user accounts, database, frontend, or installed packages.
Existing reports remain as they are.

What's new:
- Writer targets 230–300 words, balancing every explicitly requested topic.
- Full rewrite on feedback without sending a duplicate previous draft.
- Inline source IDs and explicit uncertainty; short headings and bullets, not tables.
- Critic receives complete draft and original goal; compact only supporting evidence.
- If a full review cannot fit, ask for a shorter complete draft instead of silently reviewing a fragment.
- Recognize common citation bracket formats and reject unavailable source IDs.
- Keep maximum three review rounds; no automatic approval.
- HTTP 413/429 recovery retained.

Tests:
.\.venv\Scripts\python.exe -m unittest discover -s tests -v

Live output quality and model/account-specific limits require a real API retest.
