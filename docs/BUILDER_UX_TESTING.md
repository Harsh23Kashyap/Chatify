# Builder usability test plan

Run this before rolling out optional agent mode. The goal is to learn whether a
first-time user can build, change, and reopen an app without being told where
the settings are. A green automated fixture run does not answer that question.

## First pass: 12 app builds

Pick six small, public or synthetic source sets (such as recipes, a product
manual, a travel FAQ, public research abstracts, event information, and a
team handbook made for the test). Pair each set with one AI-assisted and one
manual build. Keep source material and the success goal the same within a pair.
Alternate which build mode comes first. Recruit developers and non-developers
and include at least one narrow viewport session; do not claim user coverage
that the group did not actually test.

1. Give the tester a goal, not a click path: “Create a chat that answers from
   this document. Give it a name, save it, then reopen it.”
2. Ask them to adjust a setting of their choice and show where the change
   appeared. Observe before offering hints and record each hint separately.
3. Ask a supported question, a follow-up, and a question not covered by the
   source. Open a citation and check that it supports the answer. Do not grade
   live answer quality from a mock-provider run.
4. Record build mode, participant experience band, viewport, app revision,
   provider type, elapsed time, hints, outcome, and exact stuck step. Record
   timeouts and assisted completion separately from unassisted completion.
5. For a blocking finding, attach a synthetic reproduction and expected versus
   actual result. Keep provider keys, chat logs, and private source material
   out of the report. Retest the affected scenario after a fix.

Use the offline demo for manual setup and synthetic test fixtures for
automated checks. If testing the real AI-assisted builder, verify the selected
provider and its costs separately. Do not use production data or paid calls
without a deliberate test decision.

## Targeted browser checks

From the repo root, with the dependencies from the offline browser CI workflow,
use repeated selectors to run only the relevant fixture cases. Add `--list` to
preview the case list without launching Chrome:

```sh
python tests/ci/browser_suite.py \
  --case builder_brand_retry_e2e_browser.cjs \
  --case builder_review_provenance_browser.cjs \
  --case builder_saved_provider_recovery_browser.cjs \
  --case appearance_alignment_audit_browser.cjs \
  --case connector_geometry_browser.cjs \
  --case import_inventory_readable_browser.cjs
```

When comparing two revisions, keep the exact browser build, dependencies,
fixture inputs, and runner environment identical. To compare historical
revisions that predate repeated `--case`, run each case separately with the
existing single-case flag. Log each comparison independently; a case that
fails on both revisions is not evidence of a PR-only regression.
