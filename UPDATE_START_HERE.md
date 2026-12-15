# AuditPilot 2.0.0 — browser CRUD and evidence-based issue reports

This ZIP is the complete VS Code source edition. It includes previous workflow-prompt, streaming-PDF, ZAP-isolation and download fixes. It does not contain a newly built Windows EXE. Do not replace the application's target source or database with this source folder.

## Update an existing AuditPilot folder
Stop the existing AuditPilot server with Ctrl+C. Copy the ZIP into the AuditPilot folder containing run.py:

```powershell
Expand-Archive .\AuditPilot_v2.0.0_Updated_Source.zip -DestinationPath . -Force
.\.venv\Scripts\python.exe run.py serve --port 8899
```

Open http://127.0.0.1:8899 and press Ctrl+F5 once on the AuditPilot dashboard to load the updated JavaScript. The application being tested is not periodically refreshed. Existing login/OTP controls and View testing flow are preserved. Use Copy prompt to generate an updated source-grounded workflow document, then upload it.

## First installation
Python 3.12 x64 must be installed for the source edition; the standalone EXE rebuild process is separate (BUILDING.md).

```powershell
py -3.12 -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r requirements.txt
.\.venv\Scripts\python.exe -m playwright install chromium
.\.venv\Scripts\python.exe run.py serve --port 8899
```

External scanner tools are optional and installed through the existing setup_tools.py/setup_advanced.py commands described in README.md. Missing tools remain explicit coverage gaps, not application defects.

## Enable actual CRUD
The existing active-environment checkbox and a current target-hosted `/.well-known/auditpilot.json` declaration with document-crud plus exact disposable collection paths are required. Update examples/target-declaration.json with your test origin, collection paths and expiry within 24 hours; serve it from the TARGET application. Do not enable this against production or unrelated collections.

Upload the generated workflow document with source-confirmed ui_crud bindings (see examples/browser-soft-delete-workflow.md). Native fields and Material/role comboboxes use exact names/labels. Standard REST resource paths are supported. When a uniquely discovered page slug matches an authorized collection, a simple native form can be bound automatically. Complex patterns, foreign keys, unlabeled controls, custom RPC paths, multi-page transactions and nested payloads need a dedicated adapter; the runner explains the missing binding. The document alone is not permission to mutate.

Create/read/update require d_in=0; delete requires retained d_in=1, then the owned row must disappear from the active list. The application performs all data writes through its own browser/API, never SQL inserts. Only a new run-owned record is updated/deleted. No automatic cleanup delete or write retry runs in soft-delete mode. A failed operation leaves the test record available for inspection.

### Optional read-only MySQL proof
If the API cannot expose deleted records or d_in, supply DB verification access. Do not put secrets in the workflow document.

```powershell
.\.venv\Scripts\python.exe -m pip install -r requirements-db.txt
Copy-Item .\examples\database.private.example.json .\auditpilot-db.private.json
code .\auditpilot-db.private.json
```

Set the actual isolated test DB, SELECT-only account and table allowlist. Add source-confirmed db_table/db_id_column to the corresponding workflow. Then start:

```powershell
$env:AUDITPILOT_DB_CONFIG=(Resolve-Path .\auditpilot-db.private.json).Path
$env:AUDITPILOT_TEST_ROLE="YOUR_ACTUAL_TEST_ROLE"
.\.venv\Scripts\python.exe run.py serve --port 8899
```

The agent's own saved results/regression history remain local; MySQL is optional and does not make PDF generation dependent on a server.

## Results
Live checks shows actual workflow inputs/actions, operation status, record ID and d_in proof. Issues shows unique confirmed issues and occurrence counts. Select a result for full test-case details. PDF/Word contain only confirmed issues, with every retained failed-case execution, expected/actual results, API method/path/status and evidence links; no standalone successful cases or suggested solutions. Successful setup steps inside a failed case are retained to explain the failure.

Print calls are intercepted to avoid the native preview trapping automation or sending physical print jobs. Full native printing/paper layout is explicitly unverified. Modal close controls use real clicks, bounded waits and footer/Escape recovery. An unclickable control alone is a coverage gap; a completed close click that leaves the dialog visible is a confirmed UI failure.

Regression comparison requires a previous comparable role/workflow/screen profile. Set the actual role as above; no role is guessed. Missing or unexecuted tests are never reported as fixed.

Optional Ollama: run a model you have already installed locally and set AUDITPILOT_OLLAMA_MODEL to its installed name before starting. It produces bounded suggestions, separate from deterministic test results and issue PDFs. It does not execute arbitrary generated code or infer passed business tests.

The existing 28-check Quality Check Report.xlsx baseline is retained; the obsolete 103-check workbook is not reintroduced. The user's actual Invest Kadapa instance, Windows desktop policies and MySQL database were not accessible for this release validation. Universal coverage, every possible viewport, arbitrary native apps, and all business behavior cannot be established from a URL/prose alone.
