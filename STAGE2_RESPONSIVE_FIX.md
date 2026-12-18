# AuditPilot Stage 2.1 — Responsive execution fix

Apply this patch to the installed Stage 2 project (the V11 UI). Stop the server, extract this ZIP into the project root, replace the matching files, keep `.env`, `.venv` and saved runs, restart in PowerShell with `.\.venv\Scripts\python.exe run.py serve --port 8899`, then use Ctrl+F5 and start a new run.

## Why
The Stage 2 dashboard already requests a comprehensive audit, but the browser engine scheduled viewport sweeps after functional controls and document workflows. A slow workflow could prevent responsive checks from starting. A single 90-second deadline covered every width, and the generic page readiness wait could spend eight seconds per size on background activity alone. These are verified source weaknesses; no logs were supplied from the reported ReachMyStore run, so its exact cause remains unconfirmed.

## Changes
- Begin the responsive sweep before expensive functional controls, menu discovery and document workflows on each eligible discovered page/module.
- Apply and measure real Playwright viewport dimensions, including the eight default mobile/tablet/laptop/desktop sizes and up to four detected CSS breakpoints (width minus one, equal, plus one). Each viewport has its own bounded deadline (up to 30 seconds), with a short layout settling period instead of waiting for all background network requests to end.
- Capture a viewport-size screenshot when possible and record measured dimensions and layout checks. Screenshots are masked using the existing privacy safeguards. A screenshot failure is separately recorded as Blocked; it is not invented. New responsive screenshot names ending in `-viewport` use separate visual baseline identities, to avoid comparing viewport-only captures against older full-page screenshots. Older desktop screenshots and baselines are not replaced.
- Keep testing subsequent sizes after a recoverable per-size failure. Restore original viewport before functional controls. Existing same-origin safety checks and the conservative resize-triggered navigation/reload guard remain: if an app reloads on resize, subsequent sweeps may be blocked instead of repeatedly reloading or replaying operations. Page and global time limits/cancellation remain in effect.
- Show active measured/requested viewport progress and per-page completed/planned size counts. Preserve existing UI design, guided login, permission handling, Stage 1 recovery and Excel report generator.
- A failed basic page or menu probe no longer prevents trying independent safe link collection when the page is still available.

## Validation
`pytest -q tests/test_stage2_responsive_update.py tests/test_navigation.py tests/test_functional_first_tracker.py tests/test_pass_efficiency.py tests/test_module_flow.py tests/test_stage1_recovery.py tests/test_stage2_workspace.py -m 'not integration'`
21 passed, 8 deselected. A real headless Chromium in-memory fixture applied all eight defaults plus 599/600/601 px breakpoints, captured 11 correctly sized screenshots, detected intentional mobile overflow and restored desktop viewport. An independent simulated viewport failure verified later widths continue. Python and JavaScript syntax checks passed. Networked end-to-end browser tests were not run; the target website and Windows installation are not verified. Viewport emulation is not physical-device or full cross-browser testing.

If the application still appears idle, capture the dashboard's current phase/message and the last 30 lines of `execution.jsonl` from the current run folder (remove private URLs/credentials). On Windows the default run folder is `%LOCALAPPDATA%\AuditPilot\runs`, unless `AUDITPILOT_DATA` overrides it.
