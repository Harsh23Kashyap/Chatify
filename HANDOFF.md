# Chatify Render release handoff

## Release status

GitHub `main` contains the builder and manual configuration improvements. Render reports **Deploy succeeded | Live** for application commit `f487dafcc71fff48264be873012f1de5425a06c4`. The public health endpoint returned HTTP 200. The served copies of `build.js`, `appbuilder.js`, `settings.js`, and `settingssimple.js` matched the application commit byte for byte. This handoff is a documentation-only follow-up on GitHub.

- [GitHub main](https://github.com/Harsh23Kashyap/Chatify/tree/main)
- [Deployed application commit](https://github.com/Harsh23Kashyap/Chatify/commit/f487dafcc71fff48264be873012f1de5425a06c4)
- [Render deployment receipt](https://dashboard.render.com/web/srv-dbc4h1on74is73fbtas0/deploys/dep-dcrovgvlk1mc73aqog3g)
- [Live Build with AI](https://chatify-demo-779c.onrender.com/chatify/build.html)
- [Live health endpoint](https://chatify-demo-779c.onrender.com/api/health)
- [Earlier review and redesign handoff](https://github.com/Harsh23Kashyap/Chatify/blob/4f1bfe30/HANDOFF.md)

## What shipped

- `5dbb1dad` adds searchable source selection, a keyboard shortcut to choose sources, same-tab draft resume, focused review retry, and explicit manual settings save states. It also keeps embedded previews and editor links in the current build after a previous launch becomes the default workspace.
- `b39f74bf` fixes a production-only failure found during this release. The public builder's **Edit this draft** action had been landing on the shared app's read-only settings notice. Guided draft links now load a dedicated editor shell which uses the existing visitor-owned draft APIs. Normal shared configuration still shows the read-only notice.
- `f487dafc` enables answer edits once the save handlers are registered. The answer status uses the settings controller's saved values and updates when the saving state changes.

## What passed on Render

| Browser | Size | Result |
| --- | --- | --- |
| Chrome 159 | 1280 × 844 | Full starter and manual settings flow passed |
| Chrome 159 with mobile emulation and touch | 390 × 844 | Full starter and manual settings flow passed |
| Playwright WebKit 26.0 | 1280 × 844 | Full starter and manual settings flow passed |
| Playwright WebKit 26.0 with mobile emulation and touch | 390 × 844 | Full starter and manual settings flow passed |
| Native macOS Safari 26.6 | Desktop | Created a starter, edited its title, verified it in guided review, launched the preview, opened workspace settings, discarded an edit, and saved an output limit of 1300 that persisted after reload |
| Native Safari on the iOS 26 iPhone 17 Pro simulator | iPhone | Builder landing page rendered. Interactive coverage was completed in mobile WebKit emulation. |

The four automated runs covered entering the description, searching, adding and removing a source, empty results, a single simulated HTTP 503 followed by recovery through the real review service, same-tab draft resume, manual title edit and guided round trip, save and launch through the real Render backend, opening the preview, and manual dirty state, discard, save, and reload persistence. They also checked horizontal overflow. All four automated test workspaces were stopped through the visitor-owned workspace API.

Native macOS Safari confirmed a second activation of Apply after the number field lost focus. The first accessibility-driven activation did not save. The mobile WebKit matrix moved focus out of the input and used a touch tap for Save. The macOS Safari test used its own isolated QA workspace.

## Local and CI verification

- 32 Python tests passed across the shared-gallery and visitor-build boundary suites. These include the hosted editor route and the shared read-only configuration guard.
- The full local hosted flow passed in mobile WebKit with the final settings changes using the mock gallery fixture. JavaScript syntax and Git whitespace checks passed.
- At the live verification checkpoint, the GitHub installer matrix had passed. The unit workflow and offline browser regression workflow had yet to report a terminal result. [Installer matrix](https://github.com/Harsh23Kashyap/Chatify/actions/runs/53132916327) · [Unit workflow](https://github.com/Harsh23Kashyap/Chatify/actions/runs/53132916247) · [Offline browser regression](https://github.com/Harsh23Kashyap/Chatify/actions/runs/53132916502)

## Remaining verification

- The live flow used **Create starter without AI**. The developer-facing flow beneath **Confirm sources and build** advertises multiple billable OpenAI calls per build. A separate approval was requested for one synthetic live build. This handoff records no paid build or live chat-provider result.
- The native iOS Safari landing page was verified by simulator screenshot. A native iOS interactive run and testing on a physical device remain open.
- A draft created before a deployment was observed to be unavailable after the deployment. Draft resume within the same deployed revision passed.

## Reproduce

Use a fresh browser profile or private session. Open the public landing page, then the builder. Enter a synthetic description, choose sources, and use **Create starter without AI**. On review, choose **Edit this draft**, change the app title, and keep edits to return to review. Confirm the new title, choose **Save and open preview**, and wait for **Preview ready**. From the launched workspace's configuration, open **Answers → Model and key**. Edit **Answer output limit**, confirm the unsaved state, discard it, then apply a different value and verify the value after reload. Use an isolated workspace and stop it after QA.

```bash
PYTHONWARNINGS=ignore python -m unittest tests.test_shared_gallery_boundary tests.test_visitor_build_boundary
node --check chatify/web/build.js
node --check chatify/web/appbuilder.js
node --check chatify/web/settings.js
node --check chatify/web/settingssimple.js
git diff --check
```

The primary files are `chatify/web/build.js` for guided setup, `chatify/web/guided-draft.html` and `chatify/web/appbuilder.js` for the draft editor, `chatify/web/settings.js` and `chatify/web/settingssimple.js` for manual answer settings, and `chatify/server.py` for the gallery route. Local `.claude/` and `AGENTS.md` were excluded from the release commits.
