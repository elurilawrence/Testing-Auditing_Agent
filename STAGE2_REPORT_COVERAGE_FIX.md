# AuditPilot Stage 2.4 — Report completeness and unchecked coverage

## Observed problem
The supplied workbook contains only the legacy `Functional Bugs` tracker, zero bug rows. The dashboard screenshot shows 2,511 recorded checks (1,797 passed, 161 failed, 553 combined review/blocked/skipped). The 92% is the pass rate among the 1,958 Passed/Failed checks, not overall coverage. The workbook deliberately filtered confirmed functional defects and therefore could not account for all recorded outcomes. The raw ReachMyStore check journal/results were not supplied; the individual 161 failures and 553 unresolved outcomes cannot be reconstructed from the workbook or screenshot.

## Changes
- Six outcome cards in Test reports; explicit review, blocked and skipped counters and filters. The donut uses the same denominator as its displayed pass rate. Overview failed count uses raw failed outcomes. Overall execution percentage remains removed.
- Searchable/paginated Unchecked details & coverage gaps inventory; this is separate from raw check totals, since inventories may overlap. Lists unverified document requirements, queued/inaccessible pages, incomplete viewport sweeps, fixed quality checks, workflow ledgers, declared but unlinked fixtures, planned scenarios, tool limitations and held requests when recorded. Individual viewport statuses/reasons are captured for new runs.
- Excel retains the first Functional Bugs sheet and its original native developer checkboxes; adds All checks, Failed checks, Unchecked and review, Coverage inventory, and Run summary. Checkboxes are developer-marked resolution, not retest results. Existing selections for unchanged bug rows survive regeneration. Cached legacy or stale Excel reports regenerate using saved results; no browser run.
- PDF retains functional bug table, adds all failed and unresolved raw checks with expected/actual/classification/next action/evidence and coverage gaps. Passed details are in Excel/CSV/JSON, not repeated in PDF. CSV exports all checks and JSON includes coverage gaps. Old PDF layout rebuilt via existing report preparation path.
- Agent exposes single-pass workflow ledger, uses the most severe recorded outcome if a workflow creates multiple cases, records per-viewport incomplete reasons and exposes declared fixtures that did not receive an execution ledger. Existing authorization, no-unsafe-write and session recovery rules remain. Recovered reports merge the saved check journal and available sidecars. No AI autonomous CRUD engine introduced; that remains stages 3/4.

## Install
Stop server; back up project. Extract update ZIP into the existing Stage 2 project, replacing files. ZIP includes cumulative Stage 2.1–2.3 patch files. Keep .env, .venv, data and old reports. Restart:

```powershell
.\.venv\Scripts\python.exe run.py serve --port 8899
```
Press Ctrl+F5; open Test history and restore the relevant run. Download Excel and PDF again. The Excel endpoint upgrades old exports automatically if saved run evidence exists. To regenerate the latest saved run explicitly, use:

```powershell
.\.venv\Scripts\python.exe app\excel_report.py --refresh-latest
.\.venv\Scripts\python.exe app\report_task.py --recover-latest
```
For a particular saved run, pass `--recover RUN_FOLDER` to `app\report_task.py`; the Excel `--recover RUN_FOLDER` command upgrades stale workbooks. Default data location is `%LOCALAPPDATA%\AuditPilot\runs`, unless `AUDITPILOT_DATA` is configured. The screenshot's run ID is `20261218_121805_152349`. If only the standalone old Excel remains, the missing check rows cannot be recovered from it.

## Validation
- 34 passed, 2 deselected (targeted pytest suite; see STAGE2_REPORT_VALIDATION.txt).
- Controlled Chromium UI fixture passed: six counters, blocked result filter, searchable/type-filterable coverage gaps, persistent pipeline, authentication controls, existing Stage 2 interface and 390px mobile overflow check.
- Python compilation and JS syntax checks passed. Actual ReachMyStore session, full Windows end-to-end run and exact original missing reasons not verified.
- An old result may have aggregate viewport counts but not per-size reasons. The update does not infer unavailable evidence or turn unverified work into passed results. Full coverage of unknown functionality cannot be established. The PDF and workbook can grow for large runs.
