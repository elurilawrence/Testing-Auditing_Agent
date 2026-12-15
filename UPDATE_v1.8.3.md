# AuditPilot 1.8.3 — Report completion and document upload fix

## Install
Close the current AuditPilot instance. Extract this update and merge its `AuditPilot` folder into the existing v1.8.2 project, replacing matching files. Keep all remaining source, dependencies, resources and existing run folders. Restart with `START_AUDITPILOT.cmd`. For an already compiled EXE, rebuild the EXE using the existing build procedure; this archive is not a new binary. The updated packaging script sets the release ID to 1.8.3.

## Recover the report from the audit that already ran
1. Close the old audit first, so it cannot continue writing to its run folder.
2. Open `%LOCALAPPDATA%\AuditPilot\runs` in File Explorer (or the configured `AUDITPILOT_DATA\runs` directory). Identify the correct run by its date/time and confirm it contains `results.json` or `checks.jsonl`.
3. Double-click `RECOVER_REPORT.cmd` in the updated project folder, paste the complete run folder path and press Enter. The recovered `AuditPilot_Report.pdf` will be saved to that same folder. No application retesting is required. Recovery labels the saved execution as partial because full completion cannot be assumed from an interrupted run.
4. If recovery reports a problem, retain the original run folder and share the error message; do not delete the journal. Do not recover while the original run is still active.

## Changes
- A single failed-only PDF is generated from a saved results snapshot in a separate process. The 90-second limit applies to the PDF generator, not total testing or disk/other finalization work. Timeout and renderer errors are surfaced explicitly; an incomplete temporary PDF is never published under the download name.
- The PDF link is shown immediately on successful generation, before remaining small structured exports or scanner cleanup. Long defect descriptions use page-splittable paragraphs rather than a single wide table.
- Automatic Word, chart and full handbook generation were removed from normal completion. Detailed raw checks, source/document analysis, all 103 fixed checkpoints, coverage and reference cases remain in saved records. Existing legacy export functions are retained for explicit use, but their outputs are not automatically created. The optional local AI commentary step is disabled by default because it does not determine verified failure verdicts; it can still be enabled by an explicit `include_ai_suggestions=True` engine configuration. No automated test verdict logic is removed.
- Added a drag-and-drop area for one testing document, sharing the existing file picker, parser and upload checks, including the 16 MB limit. Dragging during an audit or an upload is disabled; a dropped file outside the area cannot navigate away from the workspace.
- Added immediate report-failure status and offline recovery command. The legacy native GUI also handles the report-ready and report-failed events.

## Verification and limitations
The previous code demonstrably performed extra Word, handbook, chart, AI and export work in the completion path. This is a plausible cause of the reported delay; the actual Windows stall was not reproduced because no live run log or Windows machine was available. No claim is made that the user's 15-minute stall was definitively caused by one particular operation.

Non-browser regression run: 131 passed, 4 failed because optional packages `schemathesis` and `striprtf` are absent in this environment; 49 browser integration tests deselected. Report tests covered real PDF parsing with 60 failures and a 6,000-character field, simulated timeout, recoverable journal, early publication, and error propagation. Drag/drop handlers were tested with simulated JavaScript events in Node; live Windows/Chrome drag-and-drop and the user's target application remain unverified. No new Windows EXE was compiled.
