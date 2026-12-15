# AuditPilot 1.9.4 — reliable PDF download and saved-report restoration

Cumulative patch for delivered AuditPilot source versions 1.9.0 through 1.9.3. Workflow prompt, direct streaming PDF generation and ZAP isolation fixes are retained. No dependency or database migration is required for this download update.

## Apply

Stop the current server with Ctrl+C. Put AuditPilot_v1.9.4_PDF_Download_Fix.zip inside the existing folder containing run.py, then run PowerShell:

```powershell
Expand-Archive .\AuditPilot_v1.9.4_PDF_Download_Fix.zip -DestinationPath . -Force
.\.venv\Scripts\python.exe run.py serve --port 8899
```

Open http://127.0.0.1:8899. Refresh the AuditPilot dashboard once with Ctrl+F5 so the updated JavaScript is loaded. This does not refresh the application being tested.

The newest saved assessment is restored automatically. Click Download report.pdf. If its file is missing or lacks PDF header/trailer markers, saved results are used to rebuild it. No test worker/browser/scanner is launched to recover the PDF. Existing RECOVER_LATEST_REPORT.cmd also remains available.

## Changes

- Replaced the silent direct-link click with authenticated preparation and verified PDF-response download. Errors are visible and persist across polling; JSON/HTML error pages are not saved as PDF files.
- Added a streamed application/pdf attachment endpoint with run-specific URLs and correct Content-Length. It does not read the entire PDF into server memory.
- Disk report readiness is checked independently of worker event file lists, including missed/overwritten readiness events and command-line recovery.
- The newest saved assessment is restored when the local server restarts. The restored run is labeled and no testing starts automatically.
- A stale local dashboard cookie/key can be refreshed once for the idempotent report request. Target login/OTP requests are not replayed.
- Unchanged large hidden tables are cached between polls to reduce UI re-render work while clicking download.
- Original loopback session, Host/Origin, CSRF, file-scope and run identifier checks remain. No caller-provided filesystem paths are accepted for reports.

## Validation

8 focused download tests passed: actual Chromium downloads, restart restoration, missing-file recovery, stale local session recovery, HTTP/storage error visibility, byte-for-byte output and request/path boundaries. The PDF was opened with pypdf and compared with the saved report.

165 non-browser regressions and 20 additional UI/login/document/PDF-recovery regressions passed. Windows-specific browser policies and the user's exact failing network request were not directly observed in this Linux environment. File-system permission errors and browser download policies remain possible, but are no longer silently treated as successful downloads.

The toast confirms that a download was requested, not that Windows finished saving it. Check Chrome Downloads (Ctrl+J) for the destination/status. The developer PDF still contains confirmed issues only; no passed test cases or remediation text are added.
