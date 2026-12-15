# AuditPilot 1.0 — Windows x64

AuditPilot is a local automated QA and basic security assessment application. This is an initial working release with explicit coverage limits, not the entire enterprise roadmap or a penetration-test certification.

## Run on Windows

1. Open `AuditPilot.exe`. No separate Python, Node.js, Java, browser or testing-framework installation is required.
2. First launch extracts the bundled application under `%LOCALAPPDATA%\AuditPilot`. Allow several minutes and at least 4 GB of free disk space. Keep the EXE in any convenient folder.
3. Enter a running HTTP/HTTPS URL, a source project folder, or both. Local development URLs such as `http://localhost:4200` work when that server is running on your Windows computer.
4. Click **Start automated assessment**. The application selects applicable checks automatically.
5. When login is detected, enter your username/mobile, then OTP/password in the app, or finish login in the visible browser. Click **Continue after login** when the dashboard is visible. Credentials and sessions are not saved to reports.
6. PDF and Word reports are generated automatically. Open the PDF, Word report or run folder using the buttons at the bottom.

Roman Telugu: URL enter chesi **Start automated assessment** click cheyyi. Login screen vaste username/mobile, OTP enter cheyyi. Browser lo dashboard visible ayyaka **Continue after login** click cheyyi. Test categories select cheyyalsina avasaram ledhu. Report lo **Blocked** items ni kuda review cheyyi.

## Implemented

- Bounded, read-only source inventory; framework and route candidates; source validation-boundary plans.
- Pinned dependency extraction for npm lockfiles, requirements, Composer, Poetry, Cargo, Go and Pub lockfiles.
- Public OSV advisory queries using package names and versions only.
- Built-in source security rules, Python Bandit analysis, Gitleaks secret scanning.
- Chromium navigation, automatic login detection and user-assisted OTP authentication.
- Eight desktop-browser viewport sizes; discovered CSS breakpoint boundary probes; masked-input screenshots.
- Menu expansion checks, declared HTML constraint checks, asset failures and browser exceptions.
- API/network traffic inventory, observed timing and supported inline OpenAPI response validation.
- axe-core automated accessibility checks and private ZAP passive scanning.
- Read-only SQLite quick integrity and foreign-key checks on project snapshots.
- Bundled compact Qwen2.5-Coder 0.5B Q4 local analysis model and llama.cpp CPU runtime.
- Evidence-based statuses, journals, partial report recovery, SQLite run history, PDF/DOCX/JSON output.

## Important coverage limits

- This release does NOT implement active SQLi/XSS exploitation, upload attacks, automated transactional CRUD, isolated fixture provisioning, load/stress generation, cross-role account provisioning, remote MySQL/PostgreSQL/MongoDB inspection, native Android/iOS execution, or Firefox/WebKit runners. These appear as **Blocked**, not as passes. See `FEATURE_MATRIX.md`.
- The browser exploration budget is 12 visited pages and ten minutes, with bounded file, model and scanner budgets. Infinite pagination, unlinked features and every screen dimension cannot be exhausted. Remaining discovered URLs are reported.
- POST, PUT, PATCH and DELETE requests are blocked outside user-assisted login. Some dashboards use POST for reads; affected modules may remain incomplete. Read-only URL naming cannot prove absence of side effects.
- Browser resizing is not real-device certification. Source pattern matches are review items, not confirmed vulnerabilities. A 200 response is not proof of correct business output.
- Expected behavior comes from observed invariants, HTML attributes, supported inline contracts and explicit source constraints. The implementation itself is not an independent business oracle.
- Inline OpenAPI response schema checks do not resolve `$ref` or fetch external references. API endpoints that were not exercised are not considered validated. Schemathesis/Hypothesis/Pytest are bundled foundations; unrestricted API fuzzing is intentionally not scheduled.
- The small bundled local model is an analysis assistant. Its suggestions and possible causes are marked unverified and are not counted as executed tests. A larger compatible **single-file** GGUF model may be placed in `%LOCALAPPDATA%\AuditPilot\models`; the largest file takes priority. Models need adequate RAM and compatible llama.cpp support. No cloud AI or paid API key is used.
- A target URL cannot expose its server CPU/memory or all database state. Resource samples refer to AuditPilot and its local child processes. No memory leak is confirmed from a single sample.
- Source code is inspected, not installed or executed. A source-only project must already have an appropriate application runtime before browser testing can happen.

## Privacy and safety

Assess only applications you own or are authorized to test. Default scanning is observational, with no active scanner/spider and no load. No source code is uploaded to an AI provider. OSV queries send dependency names, versions and ecosystems to the public advisory API. Offline or failed advisory queries are explicitly blocked.

Screenshots mask form inputs but can contain displayed personal data, business records or images. Review evidence before sharing. Raw API response bodies and authentication storage are not persisted. Scanner private working state is removed after a normal run. Sudden OS termination can leave private scanner files inside the run directory; treat all run directories as sensitive and remove unwanted files before sharing.

Logs and results live in `%LOCALAPPDATA%\AuditPilot\runs`. After a crash, open the app and choose **Recover journal**, selecting a run folder. Results include UTC timestamps, tool versions, limitations and checksums for evidence images. Journals do not automatically resume live authentication or execute interrupted transactions.

## Platform and validation

Target: Windows x64, with Windows 11 as the preferred baseline. The EXE was cross-built in a Linux environment. Core engine, controlled-site integration, report generation and Qt rendering were verified there. Native Windows execution, bundled Java/ZAP behavior and Windows browser/model startup require acceptance testing on a Windows machine. An unsigned build may trigger Windows reputation checks; no signing certificate is included. Do not disable Windows security globally.

## Source and rebuild

Application source is MIT-licensed. Third-party components retain their licenses. The source archive includes the build scripts, tests, feature matrix and this guide. The Windows release embeds a complete payload using a small Go launcher; the user does not need Go installed. Rebuilding requires development tooling and build assets, not needed for normal use.

The packager selects the newest available downloaded wheel for each distribution. `BUILD_MANIFEST.json` records exact wheel versions/hashes. Browser, scanner and model assets are pinned by the supplied build receipts. Read `THIRD_PARTY_NOTICES.md` before redistributing or modifying bundled components.
