# AuditPilot 1.9.2 — remove the report subprocess timeout path

This source patch applies over AuditPilot 1.9.1 (the changed report modules are also compatible with 1.9.0). No dependency update, MySQL service or application retest is required.

## Apply

Stop the running AuditPilot server with Ctrl+C. Place AuditPilot_v1.9.2_PDF_Fix.zip in the existing project root, beside run.py, then run in PowerShell:

```powershell
Expand-Archive .\AuditPilot_v1.9.2_PDF_Fix.zip -DestinationPath . -Force
```

## Recover the latest saved report without retesting

```powershell
.\.venv\Scripts\python.exe app\report_task.py --recover-latest
```

The complete PDF path is printed in the terminal. RECOVER_LATEST_REPORT.cmd does the same by double-click. To recover a specific assessment use:

```powershell
.\.venv\Scripts\python.exe app\report_task.py --recover "C:\path\to\your\saved\run"
```

Windows assessments are normally stored under `%LOCALAPPDATA%\AuditPilot\runs`. The saved checks and test evidence are retained unchanged.

Restart the dashboard:

```powershell
.\.venv\Scripts\python.exe run.py serve --port 8899
```

## What was fixed

The old builder launched two PDF child processes within one shared 90-second budget. If both timed out, it produced the reported TimeoutError even though scan results were saved. The exact cause of child-process delay on the user's Windows PC was not observed directly.

The normal report and retry/recovery paths now write the issues PDF directly using standard-library code. There is no report subprocess, dependency import/layout-engine startup, shared fallback timer or hard 90-second cutoff. PDF pages are written and compressed one at a time rather than retaining an entire rendered document in memory. The legacy build_bounded function and timeout argument remain for existing callers; that argument no longer controls generation.

Output remains issues-only: module/endpoint, problem, reproduce steps, actual/expected result, severity and evidence references. Successful/blocked/review cases and solutions remain excluded. This is a lightweight text PDF with standard fonts, not a ReportLab/Word/chart export. Unsupported standard-font Unicode characters are shown as explicit escapes; original UTF-8 source records remain saved.

Only a complete PDF is atomically published. On write failure the previous PDF and saved checks are retained. Cleanup removes only this writer's temporary file, never another running writer's file. Successful generation clears the stale report-error.txt and stores timing/size diagnostics in report-status.json.

This removes the 90-second subprocess-timeout failure mechanism. It cannot guarantee success when Windows denies writes, the output PDF is locked, disk space is exhausted, or the input is unreadable. Those errors are reported accurately and are not mislabeled as renderer timeouts.

## Validation

- 153 non-browser regression tests passed.
- 19 final focused report/recovery tests passed, including two real Chromium UI checks.
- A 2,000-issue saved scan produced all 334 pages in 0.3581 seconds locally (248,130 bytes). Every issue was checked in extracted PDF text; the first/last rendered pages were visually inspected. This is a local benchmark, not a speed guarantee for other PCs.
- Generation succeeded with report subprocess creation blocked and optional ReportLab/Word/image imports blocked.
- Journal-only recovery succeeded in a fresh Python process with site-packages disabled.
- The dashboard recovered a simulated 90-second-timeout run and downloaded the resulting PDF without rerunning tests.
- Windows-specific testing remains pending on the user's PC.
