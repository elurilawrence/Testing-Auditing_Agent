# AuditPilot Stage 2 – V11 workspace integration

## Install on Windows

1. Stop AuditPilot. Back up your project and preserve your **existing `.env` and `.venv`**. Do not paste credentials into reports or chat. Rotate any provider credentials that have been exposed.
2. Extract the Stage 2 updated-files ZIP into the existing project root (the directory containing `run.py`). Replace matching files. The updated-files package is cumulative with Stage 1.1. Alternatively, extract the complete source into a clean folder and retain your local configuration and environment. Do not replace `.env` with `.env.example`.
3. Start with `START_AUDITPILOT.cmd` or `.\.venv\Scripts\python.exe run.py serve --port 8899` from the project root.
4. Visit http://127.0.0.1:8899/ and hard refresh (Ctrl+F5). Compiled CSS is included; no Sass or Node install is required for the UI.

## What changed

- Imported the original `AuditPilot_V11_Edge_Fix.html` glass layout and style cascade, including the V11 edge-fix rules, dark/light themes, responsive layout, icons, header/sidebar, live pipeline, report overview, table view, history and dialogs. Removed simulated execution, prototype-only wording and fabricated test records.
- Reused the existing `web/app.js` server contract and guided authentication code, with the new workspace controller in `web/workspace.js`. Retained username/password, phone/OTP, manual browser login, skip-login, pause/resume, stop/save and View testing flow. The actual testing Chrome window remains separate; the dashboard preview displays real progress/status rather than a streamed screenshot.
- All six scope tiles are shown as included. No separate AI/non-AI selector. The current existing engine has functional-first and comprehensive modes, not separate independent module toggles. The UI starts a comprehensive audit (`full_audit=true`) to include the displayed scopes; this can take longer than the old functional-first default. Coverage is reported from evidence, not promised for every scope.
- The Start Testing request enables the existing advisory path, which still obeys the local `.env` global enable flag, free-only allowlist, provider confirmation and budget. The UI explains that cloud receives only anonymized observations. Stage 3/4 autonomous AI planning and CRUD control are not implemented here. Existing active-operation authorization and host attestation are unchanged.
- Copy Text is sent as a real text document. Documents are parsed through the existing bounded upload endpoint. Multiple uploads are joined into a bounded combined requirements document, with original DOCX reference-case extraction preserved; standalone JSON fixtures are fenced for parsing. A single uploaded document retains the existing direct-file path. 16 MB per file, 64 MB per server session, maximum 20 documents, and existing parser/section limits apply. Legacy binary `.doc`/`.xls` must be converted to DOCX/XLSX before upload. Mixed documents may need consolidation into a structured workflow document when their requirements conflict; no new AI reasoning is introduced in this stage.
- Saved history reads actual saved runs and permits viewing/restoring and report downloads without restarting testing. Up to 100 recent runs are listed. Edit actions store separate browser-local review notes; actual evidence, verdicts and saved reports are not modified. These notes are not added to the existing Excel or PDF format.
- Detailed execution panels retain the fixed 28 quality checks, API responses, coverage, activity logs, execution classifications, evidence, baseline approval and existing PDF recovery. The original Excel generator and format are unchanged; the new Excel button uses the existing `/api/report/excel?run=...` endpoint.
- Stage 1 browser recovery, permission handling and watchdog remain in place. The backend changes here are limited to serving assets, history, combined requirements, and loading the separate live-view CSS. Loopback, CSRF and scoped report protections are retained. CSP allows embedded reference fonts only through `font-src 'self' data:`.

## Frontend structure

```
web/
  index.html          # V11 workspace markup, no inline styles or scripts
  app.js              # existing execution/API/auth/report bindings
  workspace.js        # V11 UI controller and actual data rendering
  style.css           # generated CSS
  live.html           # isolated actual live-progress page
  live.css            # generated progress-page CSS
  build_styles.py     # reproducible offline CSS-compatible SCSS build
  scss/
    main.scss         # ordered @use declarations
    _reference-base.scss
    _module-selection.scss
    _reference-v7.scss
    _reference-v8.scss
    _reference-v9-controls.scss
    _reference-v10-controls.scss
    _reference-v11-edge-fix.scss
    _integration.scss
    _live.scss
```

Rebuild after editing SCSS: `.\.venv\Scripts\python.exe web\build_styles.py` (or `python web/build_styles.py`). The reference rules are CSS-compatible SCSS, and the offline build preserves their cascade. If introducing Sass-only features, use a Sass compiler instead. The bundled V11 reference font notices remain in the HTML. No new runtime dependencies are required.

## Validation performed

- JS syntax, Python syntax, SCSS build, HTML unique IDs, static DOM references and no inline styles: passed.
- Targeted Stage 2 tests (asset endpoints, real run history/restore, two real parsed uploads, request scope, dashboard reset and multi-file drag/drop): 16 passed, 1 deselected.
- Targeted Stage 1/AI/permission/PDF/Excel non-integration regressions: 36 passed, 1 skipped, 5 deselected.
- Controlled real Chromium DOM fixture: passed theme switch, copied requirements upload/start contract, View testing flow, pause command, OTP request, actual-state result and report detail rendering, Excel endpoint and 390px viewport overflow check. Test uses fixture states/requests only and is not an end-to-end test against a target website. Run it optionally with `python tests/stage2_ui_fixture.py` and a configured managed browser.
- Original `app/excel_report.py` is byte-identical to Stage 1.1; Excel format tests passed.
- A larger regression invocation reached 100% with no failure markers but timed out before its final summary; it is not counted as a completed suite. Direct Chromium navigation to localhost is blocked by this environment (ERR_BLOCKED_BY_ADMINISTRATOR), and screenshot capture failed. Therefore no pixel-level comparison or live Windows end-to-end validation is claimed. The original reference styles are retained, with additions for real functional panels and honest statuses; visual identity should be verified on Windows.

## Acceptance on your system

- Overview: check both Night and Day themes and layout at your usual resolution.
- Upload a real DOCX or other supported testing document and add Copy Text; verify attachment names and successful parsing.
- Enter an authorized test URL and start. Confirm the actual isolated browser launches and the live preview/pipeline show real progress.
- Complete the login prompt, including OTP if required; verify execution continues. Use View testing flow to bring the actual testing browser forward.
- Pause/resume, close the browser mid-run to verify Stage 1.1 recovery, and test Stop & save results.
- Confirm the detailed results, 28 fixed checks, API logs, history, Excel and PDF downloads. Reopen a saved run through Test history.
- Confirm that your AI provider settings remain unchanged in your local `.env`. Stage 3 is the next implementation task after Stage 2 acceptance.
