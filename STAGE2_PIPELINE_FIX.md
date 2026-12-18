# AuditPilot Stage 2.3 — Testing pipeline and execution counters

## Root cause
- `app/navigation.py` publishes 35 as a coarse milestone when each page opens. `app/webserver.py` stores the maximum reported milestone. It is not a completed-test-case percentage; events that do not supply a new milestone leave that value unchanged.
- `web/workspace.js` displayed only the last seven log entries, and marked all but the last as done. Repeated viewport events replaced prior visible activity, regardless of actual check results.

## Changes
- Removed the overall progress bar and percentage from the dashboard and shared Live testing view. Kept the legacy backend milestone field for existing consumers and worker completion/recovery checks; it is not rendered as test progress.
- Show observed pages checked/discovered, completed viewport checks, captured API responses, and the existing completed/blocked/skipped check totals. Discovered page counts can increase during a run; these are not a fixed scope estimate.
- Display one persistent card per testing area (pages/modules, authentication, screen sizes, functional, UI/UX, API, performance, accessibility, security, AI, reporting, other audit activity), with actual pass/fail/review/blocked/skipped counts. A result recorded is not proof that the whole area has finished. Areas without evidence explicitly show no results; blocked-only checks are not presented as successfully executed.
- Store latest progress event per phase independently of the rolling 250-entry activity log, and reconstruct phase history for restored saved runs. Keep the full recent activity log available in its existing view.
- Display active viewport detail only while the screen-size phase is current. Preserve the existing V11 styling and controls, login flow, reporting and previous Stage 2.1/2.2 fixes. No changes to testing engine scheduling, Excel report generator, permissions or AI configuration in this patch.

## Installation
Stop AuditPilot. Back up the project, then extract this ZIP into the project root and replace the matching files. This is a cumulative patch for an existing Stage 2 project, including Stage 2.1 and Stage 2.2. Preserve `.env`, `.venv` and saved reports. Restart with:

```powershell
.\.venv\Scripts\python.exe run.py serve --port 8899
```

Open http://127.0.0.1:8899 and press Ctrl+F5. Start a new run.

## Validation
- `PYTHONPATH=app python -m pytest -q tests/test_stage2_pipeline_update.py tests/test_stage2_workspace.py tests/test_dashboard_reset.py --disable-warnings`: 8 passed.
- `AUDITPILOT_TEST_CHROMIUM=/usr/bin/chromium AUDITPILOT_TEST_SINGLE_PROCESS=1 python tests/stage2_pipeline_ui_fixture.py`: passed controlled browser checks, including 250 repetitive screen-size logs, per-area counts, no global percentage, active phase changes, theme switch, start, pause, OTP UI, live-browser command, Excel endpoint and 390px mobile overflow check.
- Node syntax checks for app.js and workspace.js, Python compilation for webserver.py and SCSS build passed.
- The browser test uses simulated API responses solely as a test fixture. Live ReachMyStore and the user's Windows installation were not exercised. This is a presentation and phase-history correction; it does not establish full test coverage or guarantee execution of every testing category.
