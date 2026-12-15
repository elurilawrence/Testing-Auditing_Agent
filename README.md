# AuditPilot 2.0.0 — source update

URL + workflow document → discover pages/modules/APIs → run applicable checks → inspect issues → download report.pdf.

## Run in Windows PowerShell / VS Code

Use Python 3.12 x64. Extract this ZIP into a new folder, open that folder in VS Code, and run:

```powershell
py -3.12 -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r requirements.txt
.\.venv\Scripts\python.exe -m playwright install chromium
.\.venv\Scripts\python.exe run.py serve --port 8899
```

Open http://127.0.0.1:8899. Port 8765 is deliberately not used because another local application may be using it. Keep the application's own frontend/backend running separately. To start again, only the last command is needed. START_AUDITPILOT.cmd also starts the local server after installation.

Optional scanners can be downloaded with `python setup_advanced.py` using the virtual environment. Missing scanners are recorded as blocked, never as executed passes. This ZIP contains source, not a newly built Windows EXE or bundled Python/Chrome/scanner binaries.

## PDF downloading (2.0.0)

The download action now prepares a specific saved assessment, verifies the response is a PDF, and requests a browser download through a Blob. Missing/incomplete files can be regenerated from saved checks without running tests again. HTTP/storage failures stay visible instead of becoming silent links or JSON files named .pdf. The notification says download requested; it does not claim the operating system finished saving a file.

The dashboard discovers the newest saved assessment on server startup, including reports recovered through the CLI. Disk readiness overrides stale worker event file lists. Report URLs use a run identifier so starting another run does not silently change an already selected download. Current session/cookie/CSRF/origin checks remain; only a failed idempotent report request can refresh its local session once. Login and OTP commands are never automatically retried.

After applying an update, restart the server and open/refresh the AuditPilot dashboard once (Ctrl+F5) to load the new download code. No target-page refresh or retest is required. Unchanged hidden results tables are no longer rebuilt on every polling tick.

## ZAP isolation (1.9.3)

Chrome connects directly to the application. Its isolated browser process uses --no-proxy-server; other Chrome windows and Windows settings are not modified. ZAP is started only after browsing and imports a bounded, sanitized same-origin response-header HAR with sendRequests=false in Safe mode. It does not replay login/OTP/CRUD traffic. Response bodies, cookies, Authorization, custom headers and request data are excluded. This is header-only passive coverage; body/cookie/credential checks are not covered by ZAP in this mode. Missing add-ons, startup/API failures and exhausted budgets are scanner coverage gaps, not confirmed application defects. Built-in browser/security checks and saved PDF output remain available.

Existing installations may need the official Import/Export (exim) add-on that earlier slim installers omitted:

```powershell
.\.venv\Scripts\python.exe setup_tools.py --zap-passive-import
```

This installs just the importer from the pinned verified ZAP archive and reuses the download cache. No application requests are made. If unavailable, ZAP remains blocked with the reason visible; the browser continues directly.

## Workflow document prompt (1.9.1)

Copy prompt now always copies the source-analysis instructions for generating Application_Workflow.md, including after a document upload. Paste the prompt into an AI with your application source files, generate the Markdown workflow document, then upload that result into AuditPilot. A successful copy still shows the clipboard confirmation. Uploaded documents remain the actual assessment inputs; they no longer replace the clipboard instructions.

The prompt requests eight short sections: overview, authentication, navigation, module workflows, API inventory, CRUD map, one supported execution JSON block, and missing prerequisites. It requires source-grounded facts and compatible fixtures without secrets or invented IDs. It does not extend the execution engine beyond the supported REST fixture adapter.

## What changed

- The earlier 103-check workbook and its mappings are removed. Only the user's current **28-row Quality Check Report.xlsx** is active. Its exact original wording and row references are retained; its SHA-256 is verified. There is no old 5 KB image-size rule, company attribution, alignment, cart, timezone, favicon or native-release checklist requirement.
- The testing browser starts as a separate headed session with its window minimized where supported. **View testing flow** restores the same window/session. No browser relaunch, session copy, automatic credential guessing, or periodic page refresh was added. Username/password and phone → request OTP → verify OTP controls retain their existing behaviour and rejection messages. Platforms that deny window control may leave the testing window visible; the taskbar remains available.
- The dashboard opens on **Issues**, with the results filter set to Failed. Raw outcomes and coverage remain inspectable for debugging. The developer report contains only confirmed issues. No successful cases, skipped/blocked/review rows, remediation text or solution sections appear in PDF/Word, including legacy export entry points and recovery PDF.
- Same-page/state duplicates collapse when their title and actual result are identical. Different affected selectors/messages/endpoints remain distinct.
- Stable document-level horizontal overflow is a failure after three matching settled samples; ambiguous overlap and intentional scroll-container observations remain review items.
- Documents contribute explicit page paths and API operations. Discovered traffic can be linked to this inventory; declared missing endpoints and server failures appear as issues. Unseen safe GET/HEAD endpoints can run only with the existing isolated active-test permission. Unknown payloads, identities and route parameters are never guessed.
- A document REST fixture adapter now performs create → read-back → update → read-back → delete → verify missing. PATCH and PUT are supported for updates. Exact fixtures, a unique run marker and an explicitly declared disposable test collection are required. It uses the same browser context's cookies and the observed target authorization header in memory. It never deletes a record until read-back establishes the unique marker and submitted fixture fields. Unknown ownership, expired permission, redirects, cancellations and timeouts stop writes; ambiguous writes are not retried.

## Document support and honest limits

TXT, Markdown, text PDF, DOCX, XLSX, PPTX, ODT/ODS/ODP, HTML, XML, CSV, JSON, YAML and RTF are decoded by the existing bounded parser. Image-only documents need OCR before upload; legacy DOC needs conversion. DOCX structured test tables preserve case IDs, steps and expected results.

Text extraction is not universal business understanding. A prose instruction such as “enter valid project data” does not provide valid foreign keys, mandatory business values, expected database changes, role accounts or exact UI actions. Such reference cases remain explicitly **Blocked** without an exact executable binding. They are never marked complete by matching keywords or by merely visiting a module. This version does not automatically execute every arbitrary UI/transaction workflow from the supplied Invest Kadapa handbook. The new CRUD adapter executes the explicit REST fixture subset described below; custom Node RPC endpoints, multi-screen UI CRUD, uploads, payments, DB transactions and cross-role provisioning still require application adapters/data.

There is no claim to find every hidden endpoint, test infinite screen sizes or replace all manual QA. The current crawler is bounded to 250 page/states and 45 minutes, with common widths and accessible CSS breakpoint samples. Untested areas remain in internal coverage and do not appear as application defects in the developer PDF.

## Executable document fixtures

`examples/document-rest-workflow.md` is a readable workflow document with a JSON fixture block. JSON is treated as data, not executable code. No test-category selection is needed: supported fixtures in the uploaded document are automatically scheduled. `examples/target-declaration.json` describes the target-hosted permission file. The target owner must put a current declaration at `/.well-known/auditpilot.json`, set the actual origin/expiry and declare exact disposable collection paths. The existing active-environment authorization checkbox must also be enabled.

Documents alone cannot authorize production writes. Read-only browsing and login continue when fixture prerequisites are absent. The current quality workbook's OTP flooding, brute force, Razorpay callbacks and attack-related rows are not a license to run destructive or unbounded tests. Absent role/payment/OTP fixtures stay unverified; passive evidence does not establish a passed security audit.

## Reports and troubleshooting

Use the single **Download report.pdf** button. Issues include module/endpoint, problem, steps, expected/actual result, severity and evidence references. No solutions are added. With zero confirmed issues the report states that none were recorded in the exercised scope, without claiming bug-free software.

Results and append-only journals are stored in `%LOCALAPPDATA%\AuditPilot\runs`. Normal PDF generation now uses a direct, streaming standard-library writer. It does not launch a report subprocess or use a hard 90-second timer. It writes one page at a time and atomically publishes only a completed PDF. **Retry PDF**, RECOVER_REPORT.cmd or RECOVER_LATEST_REPORT.cmd can rebuild the PDF without retesting. `python app/report_task.py --recover-latest` rebuilds the newest saved assessment. Disk/permission/input failures remain real errors; they are never mislabeled as a renderer timeout. The standard PDF fonts escape unsupported Unicode characters explicitly; the original UTF-8 results are retained. Missing browsers and startup errors are shown in the browser/status panel, not disguised as application defects.

Existing SQLite history remains; no MySQL service is required for this update. PDF rendering does not wait for optional AI commentary or Word/handbook generation.

## Validation

```powershell
.\.venv\Scripts\python.exe -m pytest tests -q
```

Validation details and platform limits are in VALIDATION.json. Windows foreground/minimize behaviour still needs verification on the user's PC; controlled browser tests run in Linux Chromium. No live production target was mutated during development.

## Browser CRUD and detailed issue reports (2.0.0)
Read UPDATE_START_HERE.md and UPDATE_v2.0.0.md. A standard form workflow example is in examples/browser-soft-delete-workflow.md. Use Copy prompt to generate source-grounded bindings; upload the resulting workflow. Browser data-entry workflows now record actual field entry, submitted operations, record IDs, read-back values and d_in checks. The Live checks tab shows full execution. The PDF includes unique confirmed issues with complete failed-case steps; successes remain internal, and solutions are omitted.

Direct MySQL verification is optional. Install requirements-db.txt, copy examples/database.private.example.json to auditpilot-db.private.json, configure an isolated SELECT-only database account and exact table allowlist, then set AUDITPILOT_DB_CONFIG to that local file's full path before starting. This adapter never writes SQL. Keep credentials out of uploaded docs and Git.

For comparable regression runs set AUDITPILOT_TEST_ROLE to the actual role used for testing; changing the role or workflow specification creates a new baseline. No role is guessed. Ollama is optional: start your own local Ollama runtime/model, then set AUDITPILOT_OLLAMA_MODEL to the installed model name. It generates bounded local suggestions only; it does not control writes, invent expected results, or mark tests passed. Missing AI never blocks deterministic checks or PDF generation.
