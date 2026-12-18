# Stage 1.1 — Temporary browser permissions and cookie consent

Apply the cumulative `AuditPilot_Stage1_Permission_Fix.zip` to the original or Stage 1 project root, replacing files. Keep your `.env`, `.venv` and existing run data. Restart the server and start a new assessment (an existing browser context cannot be upgraded in place).

## Changes
- Native Chromium permission prompts are not HTML dialogs. Instead of desktop mouse clicks, Playwright grants geolocation, microphone and camera only to the selected target origin (scheme, host and port), in the isolated test context. The grants are reinstalled on full browser recovery and discarded when the context closes. This is a session-level equivalent of **Allow this time**, not a literal click on Chrome's prompt. No global permission auto-accept is enabled.
- Synthetic geolocation is fixed at latitude 0, longitude 0 (accuracy 100 m). Chromium uses fake media devices, not the workstation's physical camera/microphone. A location-dependent business flow may need an appropriate test-location fixture in a future update. Browser/OS policy, insecure HTTP origins and app-specific permission policies can still deny access.
- Recognized cookie consent banners are handled before page readiness, during guided authentication, and at Playwright action boundaries when a late banner appears. The agent prefers a temporary option, then essential-only or rejection of optional cookies, then an explicit accept option if necessary. Recovery uses bounded attempts and actionability checks. Same-origin frames are checked at readiness; third-party frames, arbitrary confirmations, CAPTCHA, unfamiliar consent interfaces and native third-party-cookie prompts are not blindly accepted. Existing request/write guards remain unchanged, so consent endpoints classified as unapproved writes can still be blocked.
- Permission setup and consent interactions are recorded in execution logs; cookie disappearance is checked before logging a pass. This does not assert that the site's consent persistence or permission-denial UX has been tested.

## Validation (Linux)
Python compileall passed. Targeted regression command:

```
python -m pytest -q tests/test_permission_handling.py tests/test_stage1_recovery.py tests/test_browser_lifecycle_update.py tests/test_navigation_stall_update.py tests/test_authentication.py tests/test_execution_excel_update.py
```

Result: 28 passed, 15 skipped. The scope test checks exact origin grant arguments and fake input configuration. Real Chromium in-memory DOM tests verify temporary choice priority, essential-only preference, late banner overlay removal, and avoiding unrelated confirmations/out-of-scope consent (origin matching simulated only for in-memory DOM). Full browser restart and regression tests passed. A native HTTPS fixture covering permission query, actual synthetic location/media API calls and external-origin isolation was skipped due to ERR_BLOCKED_BY_ADMINISTRATOR; other managed-browser integrations were skipped. No live target, Windows installation, or physical devices were tested.

## Local acceptance
Use an authorized staging site over HTTPS (or supported localhost). Start a new scan, open View testing flow, verify location/media requests proceed without a prompt, then verify cookie banners choose the temporary option when offered. Confirm sign-in and testing continue. Close the isolated browser midway to confirm the grants are reapplied on recovery. Check execution.jsonl and report output if a prompt remains; share a screenshot and redacted log, not secrets. Native consent UI and custom dialogs are distinct; unknown prompts are not automatically approved.
