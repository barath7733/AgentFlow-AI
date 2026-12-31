AgentFlow AI — Clean formatted report update

This archive is cumulative: it contains the earlier HTTP 413/429 and report-quality fixes too.

How to apply:
1. Stop Uvicorn using Ctrl+C.
2. Extract this archive in a separate folder.
3. Copy its app, static and tests folders INTO your existing AgentFlow-AI project.
   Select Replace files in the destination. Do not delete your existing folders.
   If you customized any file, make a backup before replacing it.
4. Start:
   .\.venv\Scripts\python.exe -m uvicorn app.main:app --reload
5. Open the app, press Ctrl+F5 to reload static assets, and select a report in history.
   Existing saved reports will also use the new formatter; no new API call is required.

Your .env, API keys, users, database, requirements and virtual environment remain unchanged.

What changed:
- Safe Markdown display: headings, bold, italics, bullet points, numbered lists, tables, blockquotes and code.
- [S1], (s1), full-width citations and citation groups show as compact clickable numbered references.
- Numbered source list matches inline references. Missing references are visibly marked with a question mark.
- Copy outputs clean plain text, numbered references and source URLs.
- PDF export formats headings, lists, tables, emphasis and numeric references; built-in fonts may not cover every script.
- Earlier context size, retry and reporting quality fixes retained. No forced critic approval.

The formatter supports the common Markdown subset used in AgentFlow reports. Raw HTML is never interpreted
as HTML in the browser. Unsupported complex Markdown may still appear as literal text.
Tests:
  .\.venv\Scripts\python.exe -m unittest discover -s tests -v
  node tests/report_format.test.js  (optional; requires Node.js)
The updated formatter and PDF tests were run locally with sample data; browser-level visual and live provider
verification remain to be completed on your machine.
