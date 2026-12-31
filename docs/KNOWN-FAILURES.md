# Known failures

Browser cases that fail without a defect behind them. Read this before treating
a red run as a branch problem, and before spending an evening re-diagnosing one
of these from scratch.

Before you conclude anything from a local run, install `requirements.txt`: the
suite exercises PDF export, and a machine without those packages fails tests
that CI passes.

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
- `icon_title_inventory_browser.cjs` — CI: `locator.waitFor` timeout, failed at 50.7s (run `51606414026`, job `159507534915`, shard 4 of 12, head `00595b0a`). Local: pass at 22.0s on main `577418b9` and 22.0s on `00595b0a` merged into main.

- `connection_runtime_quiet_motion_browser.cjs` — CI: focus assertion `#base === document.activeElement` at 2.5s (shard 8 of run `52080049423`, head `a27d89af`). Local on that head: pass at 17.8s, all 12 width/motion combinations reporting `focusretained`.
- `start_failure_browser.cjs` — CI: "Retry asks the server again instead of re-showing the same state", `1 !== 2` at 1.5s (shard 6 of run `52080049423`, head `a27d89af`). Local on that head: failed once, then passed twice at 3.7s with `retryHits 2`; passes on main `79cb3c6a` at 3.8s. The case counts `/api/config` requests around a click-triggered reload, so it races its own assertion against the reload.
- `chat_gone_late_reply_browser.cjs` — CI: `locator.waitFor` timeout after 10s waiting for `/no longer on the server/i` at 14.2s (shard 8 of main's run `52087561170`, head `3f80420e`). Local on that head: pass at 6.2s.

- `appbuilder_browser.cjs` — CI: `locator.click` timeout after 30s on `.app-builder-open` at 40.6s, the locator resolved to the button and the click never landed (shard 7 of run `52098642892`, head `b4d470e`). Local on that head: pass at 14.4s across 320, 390 and 1280 wide.

If one of these fails on a head you care about, run it locally on that head
before treating it as a regression, and add a line here if it turns out to be
another environment-only failure.
