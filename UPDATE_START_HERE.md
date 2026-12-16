<<<<<<< HEAD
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
=======
# AuditPilot 1.8.0 — Update & start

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


## Already setup chesi unte

1. Old AuditPilot terminal lo **Ctrl+C** press cheyyandi.
2. ZIP extract chesi, inner `AuditPilot` folder lo files ni existing AuditPilot project loki copy/overwrite cheyyandi. Folders ni **merge** cheyyandi.
3. Existing `.venv`, `tools`, `browsers`, `models`, `.downloads` folders delete cheyyakandi. Installed components malli download cheyyalsina avasaram ledu. Ee update ki kotha dependencies levu. Existing v1.7.1 setup complete aithe server restart saripothundi; older setup aithe kinda install commands run cheyyandi.
4. VS Code lo existing project open chesi terminal lo run cheyyandi:

```powershell
.\.venv\Scripts\python.exe -m pip install -r requirements.txt
.\.venv\Scripts\python.exe setup_advanced.py
.\.venv\Scripts\python.exe run.py serve --port 8899
```

Browser lo **http://127.0.0.1:8899** open chesi refresh cheyyandi. 8765 lo newspaper agent unna ibbandi undadu. URL mee computer lo run ayye AuditPilot server ki sambandhinchindi; terminal close chesthe server stop avuthundi.

First-time setup aithe `README.md` lo commands follow avvandi.


## 1.7.1 — Chrome and completion status fix

- Live checks table lo actual executed checks first kanipisthayi. Passed/Failed/Needs Review observations ki **Completed** execution state; result separate column lo untundi. Blocked/Skipped ni false ga completed cheyyadu.
- Broad document sections actual test cases kaavu. Vaati remaining coverage separate expandable section lo untundi; matching observations valla section motham passed ani mark cheyyadu.
- URL scan ki visible testing Chrome open avuthundi. Managed Chromium dorakakapothe Playwright cache, tarvatha installed Google Chrome ni identify chesthundi. Normal Chrome profile/cookies use cheyyadu.
- Browser status panel lo Waiting/Preparing/Open/Failed reason direct ga untundi. Source-only run ki Chrome enduku open kaaledo explicit ga chepthundi. Worker startup errors kuda hide cheyyadu.
- Testing Chrome lo application tab tho paatu **AuditPilot — Live testing** tab untundi. Current module/activity, completed counts and real results live ga update avuthayi. Target website DOM lo audit widgets inject cheyyadu.
- Show testing Chrome button authentication daggara matrame kaakunda running browser stage lo kuda work avuthundi. Optional source scanners browser stage tarvatha run avuthayi; initial bounded source inventory mundu untundi. Installed passive ZAP startup ki up to 40 seconds pattavachu.
- Browser stage complete ayyaka managed browser/session close avuthundi. Source scans/reporting continue aithe main localhost dashboard lo progress kanipisthundi.
- **BROWSER_NOT_INSTALLED** vasthe:

```powershell
.\.venv\Scripts\python.exe -m playwright install chromium
```

**BROWSER_PATH_INVALID** vasthe configured AUDITPILOT_CHROMIUM path correct/remove cheyyali. Native Windows focus/launch still needs acceptance on your PC. No missing tool is reported as passed.

## 1.7 testing-tool update

- Schemathesis 4.35.3, Bandit 1.9.4, Hypothesis 6.173.2, ReportLab 5.1.3; compatibility kosam Pillow 13.0.0, Locust 2.48.0 add ayyayi.
- Schemathesis actual positive/negative GET/HEAD cases execute chesthundi; schema, authorized isolated target declaration kavali. Write/delete requests generate cheyyadu.
- Opengrep source rules, downloaded-JavaScript Retire/Gitleaks, Lighthouse current-tab snapshot, approved-baseline Pixelmatch, small Locust read probe, Katana/ffuf/Nuclei bounded adapters unnayi.
- Tools tab lo tool nijamga run ayyinda, Blocked aa, scope enti ani kanipisthundi. Automatic update/cloud controls hardened; scanner egress review docs lo undi.
- Active checkbox okkate isolation proof kaadu: target /.well-known/auditpilot.json valid, same-origin, next-24-hour expiry declaration kuda kavali. Source upload aa permission ivvadu.
- Full details/example declaration: docs/ADVANCED_TESTING.md. Live source/secret/API values export kaavu. Nuclei moodu curated exposure templates matrame; full CVE catalogue kaadu.
- Existing screenshots review chesi Tools lo baseline approve chesthe tarvatha comparisons run avuthayi. First run screenshot automatic ga correct design ani mark cheyyadu.
- CSV/JSON issues consolidate avuthayi; related checks preserve avuthayi. DefectDojo import JSON local export matrame, automatic upload kaadu.

## Kotha document workspace

- URL → Upload document → Copy prompt → Start testing UI.
- Uploaded document text clipboard ki copy ayyaka message vasthundi. Document select cheyyakapothe mee supplied Testing_Prompt.md default ga copy avuthundi.
- Document checklist lo related checks, remaining work untayi. Actual Passed/Failed test run ayithe matrame checked box. Section motham verified ani assume cheyyadu.
- Issues tab nunchi CSV/JSON download; run complete ayyaka Testing handbook PDF/Word, source inventory, planned test cases, traceability download cheyyachu.
- Desktop entry/future EXE build kuda ide browser workspace open chesthundi; small native window close chesthe server stop avuthundi. Existing compiled EXE automatic ga change avvadu.
- Source folder optional; source ZIP upload kuda support untundi. URL okkate isthe source/DB/business-logic gaps explicit ga untayi.
- Authentication vachinappudu testing Chrome tab foreground ki vasthundi; Show testing browser button tho malli focus cheyyachu. Windows restriction unte taskbar lo aa window select cheyyandi.
- TXT/MD, text PDF, DOCX, XLSX, PPTX, ODT/ODS/ODP, CSV/JSON/YAML/XML/HTML/RTF support. Prati binary format ni parse chesthundi ani guarantee kaadu: scans ki OCR, locked/legacy files ki conversion kavali. File limit 16 MB.
- Handbook source evidence-based draft; complete business semantics, destructive CRUD, active exploit/load testing automatic ga completed ani mark cheyyadu.

## Mundu fixes kuda unnayi

- **Phone → OTP separate steps:** Phone number submit ayyaka code inputs ready ayithe OTP entry enable avuthundi. Newly rendered single/split OTP boxes ni malli identify chesi code enter chesthundi.
- **Username → password flow:** Rendu fields unna screen lo username enter cheyyagane login click cheyyadu. Username/password rendu enter chesi Sign in cheyyandi. Username Next tarvatha password vachina flow kuda support untundi.
- **Continue:** OTP/password type chesi Continue click chesthe value target lo enter chesi submit chesthundi. New value lekunda Continue chesthe browser login status matrame check chesthundi; rejected values automatic ga malli submit cheyyadu.
- **Actual error message:** Incorrect OTP / User incorrect / Password incorrect / OTP expired laanti API/UI messages auth panel lo kanipisthayi. Generic Invalid credentials vasthe reason guess cheyyadu. Enter chesina values reports lo save avvavu.
- **No double-submit/resend:** Auto-verify OTP widgets ki malli Verify click cheyyadu. Wrong code replace chesthe old digits anni clear chesi new code type chesthundi. OTP automatic ga resend cheyyadu.

- **Repeated dashboard reload fix:** prati menu action mundu base URL malli open cheyyadu. Visible menu/link/tab controls tho navigation chesthundi.
- **Module complete chesi next:** current module lo applicable page/form/API/runtime/accessibility/screen-size checks complete chesi next module ki velthundi. Screen sizes kosam second visit pass undadu.
- **Icon sidebar:** title/tooltip/route labels tho icon-only menu items discover chesthundi. Profile/fullscreen toggles ni module ga test cheyyadu.
- **Visible completion:** Pages & modules table lo check count, screen-size status untayi; result rows lo module peru kanipisthundi.
- **No periodic refresh:** missing-page retry okasari per URL matrame. App resize valla reload ayithe repeated size sweeps stop chesi reason report chesthundi; migatha checks continue avuthayi.

- **Login tarvatha dashboard data:** mundu anni non-login POST calls block ayyevi. Ippudu page nunchi vachina getDashboard/getTopbarModules laanti clear read requests ni scope/body checks tho allow chesthundi. Unknown/write requests inka block avuthayi. Read-intent classification server behavior ki guarantee kaadu; report lo separate ga record avuthundi.
- **Separate login session:** vere Chrome tabs lo login ayina AuditPilot testing browser automatic ga login avvadu. Testing browser lo login complete cheyyandi.
- **API diagnosis:** API calls tab lo response status, 401/403 hint, Not sent reason kanipisthayi. blocked-requests.json export lo exact held-back endpoints untayi. Dashboard unavailable screen ki successful module coverage count ivvadu.

- **404 refresh & retry:** missing-page screen vasthe okasari automatic refresh avuthundi. Ade page/module ni malli open chesi checks run avuthayi. Refresh tarvatha kuda page dorakakapothe report lo issue/reason kanipisthundi; next queued page testing continue avuthundi. Same-URL tabs/menu steps malli replay avuthayi. Original error evidence alage untundi. Repeated refresh loop undadu; login/form POST malli submit avvadu.

- Five cards live counts chupisthayi. Card click chesthe related checks filter avuthayi.
- **Check manually** = observation ni developer verify cheyyali. **Not tested** = access/tool/safety limit valla test complete avvaledu. Ee rendu failed ani artham kaadu.
- **Pages & modules** lo found / checked / waiting / could not open pages, reason tho kanipisthayi.
- Website links, supported JS navigation buttons, Explore/View cards, nested menus, dashboard modules, same-URL tabs recursively follow avuthayi. Login session continue avuthundi.
- Page loading, navigation, form browser rules, dropdowns, visible tables, images, JavaScript errors, APIs, accessibility checks mundu run avuthayi. Ade module lo screen-size checks kuda run ayyaka next module ki velthundi.
- **API calls** lo backend requests, HTTP status, timing untayi. CSS/JS/images/static asset JSON API count loki ravu.
- Repeated security-header findings group avuthayi. PDF, Word, JSON exports lo coverage and simple wording untayi.

## Coverage gurinchi

250 unique pages/content states, 45-minute browser budget tho scan run avuthundi; queue/action/depth limits kuda untayi. Migilina discovered pages, incomplete screen-size checks report lo explicit ga untayi. Hidden/unlinked modules, vere roles ki matrame access unna features, custom navigation controls, live data change chese workflows anni automatically cover ayyayi ani cheppalem.

Status 200 vachindante API business data correct ani kaadu. Classify chesina ordinary page POST reads, user-assisted login allow avuthayi. Unknown/write POST, PUT/PATCH/DELETE block avuthayi. Konni custom API names inka classify cheyyalekapovachu; API tab lo reason untundi. Database/dependency/source checks ki source project access kavali. Load testing, destructive CRUD, active vulnerability exploitation, native mobile testing ee release lo run avvavu.

Idi updated **source ZIP**. Existing Windows EXE ni ee files automatic ga replace cheyyavu; Windows acceptance testing pending.
>>>>>>> origin/main
