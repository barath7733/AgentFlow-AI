# Release verification

Validated locally on Linux, Python 3.12:
- 15 Python tests covering state graph execution, insufficient evidence, user evidence, source deduplication, invalid citations, bounded review and revision recovery, PDF escaping, authenticated task lifecycle, CSRF, account isolation, request validation, partial draft preservation, stale-task recovery, and PDF export of unapproved drafts.
- Node formatter assertions covering headings, emphasis, rules, lists, tables, code, copy formatting, citation navigation controls, and escaping unsafe HTML.
- JavaScript syntax and static HTML ID checks.
- Two-page sample PDF generated and text extracted successfully.

Manual visual verification pending: the browser runtime's Chromium executable was unavailable. Windows installation not tested in this environment. This is a local prototype, not a production or live-research release.

## Quick manual check
1. Register and run the RAG example.
2. Open each tab; select a citation number; inspect the matching local note.
3. Verify score and agent durations, copy report, download PDF.
4. Toggle theme. Resize window and open/close mobile history.
5. Run a topic not present in the corpus, confirm an unapproved draft.
6. Paste relevant evidence and retry as a separate task.
7. Sign out and sign in; confirm account-specific history.
