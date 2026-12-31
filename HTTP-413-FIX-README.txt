AgentFlow AI — HTTP 413 / 429 update

Apply to the original AgentFlow-AI project. Stop Uvicorn with Ctrl+C.
Extract this ZIP, copy its app and tests folders into your existing
AgentFlow-AI root, and select Replace existing files. Do NOT delete your
existing app folder. Your .env, installed packages, data folder, users,
saved research tasks, and frontend are not included and remain unchanged.
If you have modified these files yourself, back them up first.

No new dependency or API key is needed.

After copying, start the project:
.\.venv\Scripts\python.exe -m uvicorn app.main:app --reload

Refresh the browser and run your research goal again as a new task.
Optional tests:
.\.venv\Scripts\python.exe -m unittest discover -s tests -v

What changed:
- Compact JSON research context with a conservative UTF-8 byte budget.
- Preserve source IDs, original full source metadata in the DB, and valid JSON.
- Shorter per-agent completion budgets and low GPT-OSS reasoning effort.
- On HTTP 413, reduce context and output budget up to twice.
- On HTTP 429, honor short Retry-After delays with bounded retries.
- Publish retry status in the activity panel.
- Reports are more concise; some evidence text is shortened before model calls.
- Exact account quotas vary. For persistent 413/429, check Groq account limits.
