# AuditPilot Stage 2.2 — Guided login submit fix

## Install
Stop the running AuditPilot server. Extract the ZIP into the existing Stage 2 project root (the folder containing `run.py`), replacing matching files. Preserve `.env`, `.venv` and saved reports. Restart with `\.venv\Scripts\python.exe run.py serve --port 8899` (in PowerShell use `.\.venv\Scripts\python.exe run.py serve --port 8899`). Start a fresh assessment. The archive also includes the previous Stage 2.1 responsive update.

## Changes
- `app/auth_controls.py` (new): common field-scoped resolver for native buttons, input buttons, role buttons and identifiable custom clickable controls. Prefers associated form or dialog, recognizes stage-specific labels, checks visibility/enabled state, excludes unrelated navigation/destructive actions and refuses equally ranked candidates. Returns the specific DOM element to prevent a rerender from changing the selected target.
- `app/authentication.py`: phone, OTP and password submissions use the common resolver; handles blur validation and briefly waits for controls to enable; tracks observed submissions and stops before clicking when the application already auto-submitted or changed stages. Only one click is attempted. Uses real Playwright click/keyboard events; does not force-click, bypass validation or generate OTPs. Unrelated background session polls no longer count as submission; an explicit signed-in marker can allow continuation despite unrelated background requests. No changes to the request safety policy, AI providers, theme or reports.
- `tests/test_stage2_auth_submit_update.py`: nine controlled regression cases covering custom controls, delayed enable, ambiguity, automatic verification, password submit, and session polling.
- Previous Stage 2.1 responsive patch files included unchanged.

## Validation
- New authentication regression suite: 9 passed (real Chromium DOM fixtures plus request tracking test).
- Existing phone submission suite with system Chromium: 8 passed.
- Existing authentication/phone/core non-integration suite: 24 passed, 23 deselected (integration excluded in that command). One test overlaps the phone submission suite, so these counts should not be summed as unique tests.
- Python syntax validation passed.

## Known limitations
The exact website DOM and API sequence from the reported live session were not supplied, so its root cause and production outcome are not verified. These fixtures test representative controls without using real phone numbers or contacting real OTP services. Custom controls inside iframes or shadow DOM, unlabelled icon controls, CAPTCHA, controls requiring additional mandatory fields, and ambiguous forms may still require manual browser intervention. No automatic OTP resend is attempted. If a target still fails, capture the actual submit element HTML (Inspect > Copy outerHTML, excluding any private values) and the sanitized dashboard/Network error. Do not send API keys, passwords or OTP values.
