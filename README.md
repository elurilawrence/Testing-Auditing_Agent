# AuditPilot 1.8.0 — VS Code source edition

## 1.8.0 — Permanent Excel quality baseline

Every URL/source assessment now includes **all 103 original Quality_Checks.xlsx checkpoints**. They remain visible even if an unrelated testing document is uploaded, Chrome is unavailable, or a run is stopped. No test-category selection is required. The original workbook and its SHA-256-linked catalog are bundled in `resources/`.

- **Fixed quality checks** tab: exact original wording, original QC number and worksheet cell, execution state, result, reason, bounded scope, observation count and linked actual check IDs. Search/filter works independently of the general results table.
- **Live testing Chrome**: the separate progress tab shows all 103 checkpoints and progress; audited application pages receive no dashboard widgets or periodic refresh. Existing module exploration, sign-in/OTP stages and explicit browser diagnostics remain.
- **Actual safe probes**: observed API status/JSON code-field exposure, document security/frame headers and CORS observations, console logging, visible Aadhaar masking/email candidates, timezone, loading indicators, favicon declaration, form metadata, export/cart controls, image size/dimensions, grid controls, alignment and SRI declarations. Existing responsive/navigation/performance/source/dependency findings link to specific baseline requirements. Source-pattern matches remain review observations, never proof of business correctness.
- **Downloads**: `quality-checks.csv`, `quality-checks.json`, all 103 rows in the main PDF/Word reports, and the existing issue exports. Partial/cancelled/failed runs preserve the checklist with missing prerequisites. Recovery merges the quality journal and blocks any unrun rows.

**Status meaning:** Completed = a scoped observation ran. Passed/Failed/Needs Review = that observation's outcome. A review observation does not prove the whole original requirement. Blocked = required access/contract/fixture/adapter is unavailable. Not applicable = no matching feature in the observed sample, or no native artifact/device execution; it never certifies hidden modules. All 103 remain visible.

**Scope limits:** no generic URL tool can establish accounting formulas, cart database separation, Razorpay callbacks, 23:00 mail delivery, cross-role access, app-store/device behavior or full OTP lifecycle without contracts and approved fixtures. No destructive action, live transaction, message delivery, credential guessing, OTP replay/flooding or production load test is introduced. Native mobile execution remains unsupported. Questionable original rules (block Inspect/right-click, replace every GET with POST, redirect every API failure to a 404) are retained as policy-review requirements; they are not applied to target code.

The image policy follows the supplied workbook literally at **5000 bytes (decimal 5 KB)** and reports known size evidence separately from unknown/cache/CDN sizes. This is a company quality policy, not a universal web performance requirement. Image quality and every-image preview still require review. Visible email detection is a review item, since public contact addresses may be intentional. Aadhaar detection is a bounded label/12-digit heuristic, not identity verification; screenshot masks are best effort and other displayed data may remain.

Implementation details and the checkpoint catalog are in `docs/FIXED_QUALITY_CHECKS.md`.


One source ZIP, a browser dashboard served on localhost, and an optional desktop UI. Large runtimes and model weights are downloaded by the setup command rather than bundled in this ZIP. No separate Node/npm installation is needed: advanced setup installs a managed runtime. Basic browser/source checks remain usable without optional scanner components.

## Windows prerequisites

- Python **3.12 x64** installed from https://www.python.org/downloads/windows/ . Verify using `py -3.12 --version`.
- VS Code. The Python extension is optional for terminal commands, useful for F5 debugging.
- Internet for first-time dependencies/components; allow about 4 GB free disk space.

## First-time setup in VS Code

1. Extract this ZIP.
2. In VS Code choose **File → Open Folder** and open the inner **AuditPilot** folder containing `run.py` and `requirements.txt`.
3. Open **Terminal → New Terminal**, using Windows PowerShell.
4. Run these commands from that folder:

```powershell
py -3.12 -m venv .venv
.\.venv\Scripts\python.exe -m pip install --upgrade pip
.\.venv\Scripts\python.exe -m pip install -r requirements.txt
.\.venv\Scripts\python.exe setup_tools.py
.\.venv\Scripts\python.exe setup_advanced.py
.\.venv\Scripts\python.exe run.py serve --port 8899
```

Open **http://127.0.0.1:8899** or **http://localhost:8899**. Keep the terminal running. Ctrl+C stops the local server and asks the current worker to save available results. The virtual environment is invoked directly, so PowerShell activation/execution-policy changes are unnecessary.

## Every later start

```powershell
.\.venv\Scripts\python.exe run.py serve --port 8899
```

Or double-click `START_AUDITPILOT.cmd`. To use another port:

```powershell
.\.venv\Scripts\python.exe run.py serve --port 8766
```

Then open the matching localhost URL.

## Optional desktop app

```powershell
.\.venv\Scripts\python.exe -m pip install -r requirements-desktop.txt
.\.venv\Scripts\python.exe run.py desktop
```

This opens a native window; it does not use a web-server port. The browser and desktop interfaces share the same testing engine and reports.

## Use the testing dashboard

Enter the **running application URL**, a full source folder path on this PC, or both, then click **Start automated assessment**. No category/scenario selection is required. For login-protected targets, provide username/mobile and OTP/password when prompted, or complete login in the visible testing browser, then click **Continue after login**.

The source input accepts a full local path such as `D:\Projects\MyApp`, or a bounded source ZIP upload. Credentials are cleared after submission and excluded from reports. Results appear live; click a row to inspect its details. PDF and Word download buttons appear after report generation.

**Updating an existing installation:** stop the old server with Ctrl+C, then copy this ZIP's inner `AuditPilot` contents into your existing project folder, replacing matching files. Keep your existing `.venv`, `tools`, `browsers`, `models` and `.downloads` folders; merge folders rather than deleting them. Dependencies changed in 1.7. Run pip install -r requirements.txt and setup_advanced.py, then start the server again and refresh the browser. The default port is now **8899**, avoiding the earlier conflict with the newspaper agent on 8765.

## Current browser dashboard features

**Version 1.5 — step-aware sign-in and real rejection messages:** phone login requests OTP before enabling the code stage. Newly rendered single/split numeric OTP fields are discovered again and receive keyboard events; auto-verifying widgets are not submitted twice. Replacing an OTP clears all old digits first. Username/password forms wait for both values, including username-then-password screens, and do not submit after username alone when a password field is already present. The dashboard changes labels/buttons for the current step. Verify/Sign in or Continue with a typed value sends that value before checking the outcome; Continue without a new value only checks browser completion and does not repeat rejected credentials.

API JSON/plain-text failures, HTTP-200 logical failures, and recognized visible error messages are forwarded to the sign-in panel with entered values masked. Generic invalid-credentials messages are not guessed into username/password diagnoses. Login success waits for an available destination, not merely an empty form. Rejected user input is recorded as an informational authentication attempt rather than an application defect. There is no automatic credential retry or OTP resend. Unknown/custom controls may still require the visible-browser fallback.

**Version 1.4 — finish each module without repeated dashboard reloads:** live menu/link controls are used for navigation. Shared menu/tab steps are reused rather than reopening the base URL before each action. Icon-only controls use titles/tooltips/route labels; profile/fullscreen utility controls are excluded from module exploration. Each module receives its page, field, runtime, accessibility, observed API and screen-size checks before moving on. Viewport checks run on the current page; there is no second visit pass. Page data requests get a bounded settling wait. The page table shows check counts and screen-size completion, and check/report rows carry a module name.

There is no scheduled target-page refresh. A detected missing-page screen can use one explicit GET retry per URL for the entire scan. If the target application itself reloads on viewport changes, further size sweeps are held back and disclosed while other module checks continue. A new destination can still need a normal document navigation if no usable in-page route control is available.

**Version 1.3 — dashboard data compatibility:** the former blanket POST block prevented many dashboards from loading after login. Ordinary fetch/XHR POST reads are now classified using the endpoint, caller/API scope, content type and body. Clear read operations (for example getDashboard or dashboard/summary) can run; known write instructions, unknown endpoints, uploads and untrusted external hosts remain blocked. A separate API origin can be learned from an observed successful user-assisted authentication response. This is inferred intent, not proof of server-side behavior; allowed-read classification is logged separately from test passes. No additional test POSTs are synthesized.

The testing browser has its own session: signing in elsewhere in Chrome does not sign it in. API 401/403 responses and blocked requests now have clearer messages. The API tab and blocked-requests.json identify requests held back by AuditPilot. Visible Dashboard unavailable screens are reported as incomplete data coverage and do not count as a successfully checked module. Other reachable modules continue.

**Version 1.2.1 — automatic missing-page retry:** a detected HTTP 404/410 document or a recognizable custom page-not-found screen triggers one refresh per URL for the whole scan. AuditPilot then retries the requested navigation and runs its normal checks if content is available. Same-URL menu/tab steps are replayed after refresh. The original error observation is retained, along with screenshots; a retry is not proof that routing is permanently fixed. Persistent error screens are listed as failed (confirmed HTTP status) or not tested/requiring review (screen-text detection). Other queued pages continue. API/image 404 responses do not refresh a healthy page. Only a verified GET document is refreshed; POST login/form submissions are never resubmitted. Retry honors cancellation, scope, and the scan time limit.

- The five result cards update while tests run. Click **All checks**, **Passed**, **Failed**, **Check manually**, or **Not tested** to filter results. Skipped items remain included in All checks and have their own result filter.
- Result areas show checks beyond responsiveness: pages/menus, forms/fields, APIs, accessibility, security and speed, plus source/database checks when files are supplied. These are result filters; no manual test selection is needed.
- **Pages & modules** lists discovered navigation and its status/reason. The crawler follows same-site links, supported JavaScript navigation buttons/cards, nested menus and tabs, including content states that keep the same URL. It retains the signed-in browser context.
- Page loading, navigation, fields, visible tables, images, errors, APIs and accessibility are checked before the screen-size sweep. Screen-size checks run immediately in that module before navigation continues, with separate completion counts.
- **API calls** lists actual fetch/XHR backend responses, HTTP status and duration. Static assets are excluded from the API count. Available inline OpenAPI schemas are validated; status 200 alone does not validate business rules.
- Repeated site-wide security-header alerts are grouped; affected URLs remain in `security-details.json`. Informational scanner notices are skipped rather than labeled defects. PDF/Word reports use the same simpler labels and include page coverage. JSON exports preserve original check IDs and statuses.

AuditPilot's server and the application being tested are separate processes. For a localhost target, run that project's own backend/frontend server separately. AuditPilot does not infer and execute arbitrary project startup commands or install target dependencies. A source-only scan can run without a target server, with runtime checks marked Blocked.

## What setup downloads

`setup_tools.py` installs matching Chrome for Testing, ZAP with passive add-ons, a private Windows Java runtime, Gitleaks, llama.cpp CPU runtime, and a compact Qwen2.5-Coder 0.5B Q4 model. Known release hashes are checked. Downloads are cached in `.downloads`; retrying reuses completed assets. No administrator Java/browser installation is needed.

If a component fails to download, the setup command names it and exits with an error. Re-run setup after fixing network/disk access. You may still start the dashboard; missing components appear as Blocked rather than passes. Do not treat an incomplete setup as a complete audit. Source processing and model inference are local; dependency package names/versions can be queried against OSV's public advisory service.

## Implemented checks and limits

- Bounded source/framework/route discovery; pinned dependency advisory matching; source patterns, Bandit and Gitleaks.
- Browser errors/assets/API traffic, supported inline OpenAPI response checks, HTML-constraint checks, linked pages and supported menu/card/tab navigation.
- Desktop Chromium viewport/breakpoint screenshots, axe accessibility, passive ZAP audit, transport/session observations.
- Read-only project SQLite checks, client resource samples and local AI suggestions.
- PDF/Word reports, logs, evidence and partial-result journals.

This remains a **bounded testing product**, with the enterprise roadmap partly implemented. Native mobile, load/stress generation, active exploitation, transactional CRUD, cross-role fixture provisioning, remote database adapters and autonomous proof of unknown business logic remain unsupported. Source patterns and model suggestions need review. Unknown POST operations remain blocked; supported ordinary page reads are inferred from request metadata, not guaranteed safe by name alone. Exploration is capped at **250 unique pages/states and 45 minutes**, with additional queue/action/depth bounds to avoid infinite sites. Remaining discovered items are listed explicitly. Hidden/unlinked routes, inaccessible roles, custom controls without recognizable navigation semantics, and workflows requiring live writes may remain undiscovered or untested. A page marked Checked means its available safe checks ran; it is not a full business-workflow pass. See `FEATURE_MATRIX.md` for exact coverage.

The localhost dashboard is restricted to loopback, validates Host/Origin, uses a local HttpOnly session and anti-CSRF request key, and does not enable CORS. Do not expose it using a public tunnel. Screenshots can contain displayed personal/business data despite masking form inputs; review output before sharing.

## Tests and debugging

Choose the `.venv` interpreter in VS Code, then use **Run and Debug → AuditPilot: Serve browser dashboard**. Terminal run commands do not require the debugger extension.

```powershell
.\.venv\Scripts\python.exe -m pytest tests -q
```

Browser fixture tests use the managed browser when available; they are skipped if it has not been installed. `AUDITPILOT_TEST_CHROMIUM` can select a test-only executable. Linux verification in a restricted environment used a headless-shell with explicit single-process arguments; the Windows UI does not use those arguments. Source/web server tests and report generation were verified on Linux. Native Windows end-to-end execution still requires acceptance testing.

Reports are saved under `%LOCALAPPDATA%\AuditPilot\runs` on Windows, as well as offered for download by the local dashboard. The earlier EXE instructions are retained under `docs/EXE_GUIDE.md` for reference; this ZIP contains source, not the old multipart EXE.

## Version 1.6 — document workspace

The main browser workspace now follows the URL → Upload document → Copy prompt → Start testing flow. Your supplied `Testing_Prompt.md` is included in `resources/` as the default prompt. Copy prompt copies the selected document's extracted text (or that default) and shows a success message only after a successful clipboard operation.

- **Documents:** UTF-8/UTF-16 text, Markdown, CSV, JSON, YAML, XML, HTML, RTF, text PDFs, DOCX, XLSX, PPTX and ODT/ODS/ODP. Documents are decoded locally without running macros, scripts or external links. Images/scanned PDFs need OCR; locked PDFs and legacy DOC files require conversion. Unsupported input is rejected with a reason. Arbitrary document semantics are not universally understood.
- **Project input:** keep using a full project folder path, or upload a source ZIP. ZIPs use private temporary extraction with path/link checks, case-collision checks and shared nested-archive limits. Uploaded projects are never executed or modified. Source analysis remains bounded lexical inspection; declaration patterns do not establish a full cross-file call graph, business logic or complete workflow semantics.
- **Document checklist:** document sections are indexed and related checks are linked. Related evidence is a discovery aid, not proof that all prose requirements are fulfilled. Actual passed/failed observable checks receive a checked box. Reviews, skipped and blocked tests do not. A failed test can be checked as executed and still remain failed.
- **Issues:** the Issues tab lists confirmed check failures separately from potential issues. CSV and JSON downloads are available during a run; missing access/unsupported capabilities are exported as testing gaps after the run.
- **Handbook:** after a run, download a Word/PDF/Markdown evidence-based documentation draft, source inventory, source-derived test design candidates and traceability CSV. Planned cases have a blank Actual Result and `Not Executed` status. Lexical candidates require review; the handbook is not a substitute for full semantic/business analysis. Section-level coverage gaps remain visible.
- **Authentication:** the actual testing browser tab is brought to the front when login is detected. Use **Show testing browser** to focus it again. This does not reload the page or submit credentials. Windows may restrict foreground focus; select the managed testing Chrome window in the taskbar in that case. No other Chrome profile/session is attached.

Limits: 16 MB per uploaded file, 64 MB uploads per local-server session; 25-second decoder timeout; 1 million extracted text characters; text PDFs up to 300 pages; 500 document sections/500 bullet requirements per section (2,000 characters per item); unstructured documents over 200 lines need numbered headings or splitting; source ZIPs up to 5,000 entries/100 MB expanded across nested ZIPs with two nested levels. Source inspection retains its 512 KB/file, 60 MB read and 15,000 supported-file limits, plus a 20,000-entry inventory limit. Excluded dependency/generated directory subtrees are recorded as exclusions rather than counted as individually reviewed files. Remaining gaps are explicit. Temporary uploads are cleared when the server closes normally; run exports remain in the run folder.

The updated interface is the **browser workspace** (`run.py serve`). The desktop entry point and future EXE builds open this same workspace, with a small native service window for reopening/stopping it. The desktop host uses an OS-assigned loopback port to avoid conflicting applications. Legacy Qt controls are retained only behind `AUDITPILOT_LEGACY_QT=1`. This source update does not replace an already distributed EXE. Windows browser focus, native desktop behavior and target-specific authenticated acceptance still need verification on your Windows computer.


## Version 1.7: connected tool adapters

See [docs/ADVANCED_TESTING.md](docs/ADVANCED_TESTING.md) for exact implementation scope, installation, the target declaration format, visual baseline approval and all limits. The Tools tab reports actual execution/blocked states. Schemathesis now generates real bounded GET/HEAD API cases only with owner-authorized isolated-environment eligibility; Opengrep uses five local rules; Retire/Gitleaks inspect captured same-origin JavaScript; Lighthouse snapshots the current tab without refreshing; Pixelmatch compares approved references; Locust runs a tiny authorized read-load probe; Katana/ffuf/Nuclei use a private read bridge. These additions do not imply complete manual/business testing or full CVE coverage.

Updated Python versions are locked together for Windows x64/Python 3.12. PDF/Word reports include tool coverage and probe limitations, and security findings have a local DefectDojo Generic Findings Import export. No results are automatically uploaded. Third-party automatic update/cloud controls and the corrected startup contact are documented in docs/SCANNER_EGRESS_REVIEW.md.


## 1.7.1: live execution and visible browser startup

The **Live checks** view lists recorded actual checks first. Execution completion and test outcome are distinct: Passed/Failed/Needs Review observations display Completed, while Blocked/Skipped remain unexecuted. Broad document requirements are shown separately in an expandable coverage section; related evidence does not establish complete section fulfillment. Generated handbook design candidates still correctly remain Not Executed.

The browser panel exposes startup/preparation/open/failure status directly, including missing browser and worker-import diagnostics. Runtime scans use visible testing Chrome by default, locating managed Chromium, the Playwright cache or installed Google Chrome in that order (an explicit AUDITPILOT_CHROMIUM override takes precedence). An isolated temporary profile is always used. Source-only runs do not launch a browser and explain why. Use `python -m playwright install chromium` if no browser is available. Advanced setup now provisions it if needed.

The managed browser has separate application and **AuditPilot — Live testing** tabs. The progress page is isolated from the application's DOM and is not crawled/audited. Its counters/current module/results update while browser work runs. **Show testing Chrome** works throughout that browser stage. Optional static scanners now follow browser work so they cannot delay initial browser launch; bounded source inventory and optional passive-proxy preparation still happen first. The browser/session closes after its stage; source checks and report generation can continue in the main localhost dashboard. No extra page refresh is introduced. Windows-specific launch/foreground behavior needs local acceptance.
