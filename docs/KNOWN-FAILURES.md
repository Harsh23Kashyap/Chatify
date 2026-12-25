# Known failures

Two lists of things that fail without a defect behind them. Read this before
treating a red run as a branch problem, and before spending an evening
re-diagnosing one of these from scratch.

## Local runs without the documents extra

A local `python -m unittest discover -s tests` fails 29 tests in eight modules on
any tree, including unmodified main, when the machine does not have the packages
in `requirements.txt` installed. Every one of them is the same cause: `/api/pdf`
answers with an error object instead of a PDF, so the assertions that expect
`%PDF` fail.

| Module | Failing tests |
|---|---|
| test_answer_export | 17 |
| test_core | 3 (`test_bibtex_and_pdf`, and `test_flow` in both `Http` and `SettingsApi`) |
| test_rtl_pdf | 3 |
| test_pdf_source_keep | 2 |
| test_answer_status_note | 1 |
| test_crossref_export_provenance | 1 |
| test_pdf_answer_markdown | 1 |
| test_source_setup_and_wording | 1 |

The error text is `RuntimeError: PDF export needs the pdf extra: pip install
'chatify[documents]'`. CI installs `requirements.txt`, which includes pypdf,
fpdf2 and uharfbuzz, so these pass there. Run `pip install -r requirements.txt`
and they pass locally too; the count is a property of the machine, not the
branch.

## Browser cases that fail inside the CI runner and pass locally

Each of these has failed in a workflow run and passed when the same case ran
locally on the same commit. They are known to fail inside the runner while
passing locally, and are not branch failures. Durations are the suite's own
`seconds=` figure.

- `chat_continuity_uploads_browser.cjs` — CI: Add sources assertion at 1.6s to 1.9s, four separate runs (`51614067188`, `51618174204`, `51637541326`, and the shard 9 job of `51639053312`). Local: 8 of 8 runs pass, 2.3s to 3.0s. Fixed by #53, which waits for the uploaded row before asserting.
- `connection_indicator_lifecycle_motion_browser.cjs` — CI: failed at 24.4s (shard 3 of `51639053312`, head `70374aba`). Local on that head: pass at 49.8s and 49.2s.
- `chat_motion_criteria_audit_browser.cjs` — CI: `2 !== 0` at 1.8s (shard 6 of `51637547255`, head `95c3849b`) and again at 6.1s (head `efe67499`). Local on `95c3849b`: pass at 9.7s, 8.7s, 8.8s, and four concurrent runs pass at 15.7s to 16.8s; on main `5190aedf`: pass at 8.6s.
- `about_feature_states_browser.cjs` — CI: failed at 10.9s (head `efe67499`). Local: pass at 5.8s on main `5190aedf` and 5.8s on `efe67499` merged into it.
- `helper_editor_choice_keyboard_motion_browser.cjs` — CI: read a 0.16s transition duration where reduced motion requires 0s, at 13.5s and 13.6s. Local: pass in 12 of 13 runs at 26.9s to 28.6s. Fixed by #54, which waits for the duration to settle, and then by letting the case impose motion through the theme route instead of writing the root attribute itself.

If one of these fails on a head you care about, run it locally on that head
before treating it as a regression, and add a line here if it turns out to be
another environment-only failure.
