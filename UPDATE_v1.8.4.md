# AuditPilot v1.8.4 — phone submission and PDF recovery

Apply this patch over v1.8.3 (which requires all earlier patches). Close AuditPilot first, merge the AuditPilot folder, and replace the named files. Start with START_AUDITPILOT.cmd. A standalone EXE must be rebuilt from the patched source; this is not an EXE installer.

## Phone-number submission

- Phone inputs within OTP-themed containers are classified independently of actual OTP fields. Telephone input, mobile/phone labels, and autocomplete hints are recognized.
- Entering the number uses real keyboard events and blur validation. The controller waits for the correct enabled control (Send/Generate/Get/Request OTP, Next, Continue, Proceed, or an unambiguous Submit/Verify control).
- A single user-assisted submission is made; no automatic retry of an ambiguous, rejected or auto-submitted request. The existing code-entry/verification flow is retained. The dashboard keeps the typed phone number if submission fails, clears it on the OTP step, and the Continue action also submits the number in the identity step.
- A failed command pipe releases the pending state. Credentials are not recorded in dashboard events or reports.

## PDF

- The existing failed-only PDF renderer is tried first. A separate standard-library-only renderer is attempted if the primary renderer fails or times out, within the existing 90-second combined subprocess budget. The fallback uses simple text formatting and standard fonts (unsupported characters appear as Unicode escapes); saved UTF-8 results remain intact.
- Both paths publish a complete PDF atomically. Failed report creation does not require rerunning testing. Results and journal are merged by check ID; a missing or corrupt results.json can be recovered from the journal. Journal-only output indicates partial coverage.
- Retry PDF appears only when reporting failed and testing has stopped. Successful output shows only Download report.pdf. The existing RECOVER_REPORT.cmd can recover an older run folder even after restarting the application.
- A failed recovery stores report-error.txt when writable. A successful fallback records report-recovery.txt. If the folder is not writable or the PDF is locked by another program, close the PDF/unlock the folder and retry.

## Validation

- 8 phone/OTP tests passed (controlled Chromium DOM fixtures and command pipe failure).
- 6 non-integration authentication tests passed (includes the pipe test counted above).
- 23 report, recovery, webserver, document upload and failed-only tests passed.
- Fallback PDF was parsed and rendered successfully; JS syntax was checked.
- The exact error text from the user's Windows installation was not supplied, so the exact cause there is not established. No real OTP SMS, live Invest Kadapa application, Windows EXE or production backend was tested. The patch retains safe request restrictions and all 103 fixed checkpoints.
