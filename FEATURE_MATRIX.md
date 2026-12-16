<<<<<<< HEAD
# AuditPilot 2.0.0 capabilities

| Area | Implemented scope | Remaining limit |
|---|---|---|
| Current Excel baseline | Exact 28 current rows, workbook hash, live evidence links | Row observation is not whole-requirement certification |
| Browser visibility | Minimized headed session, same-session View testing flow | OS can restrict window control; Windows validation pending |
| Login | Existing phone/OTP and username/password stages, rejection messages | No arbitrary account provisioning or automated guessing |
| Discovery | Same-site navigation, module controls, document page paths and endpoint inventory | Hidden routes/roles and infinite states cannot be guaranteed |
| Responsive | Common widths, accessible CSS breakpoints, stable overflow confirmation | No exhaustive real-device or infinite-size coverage |
| API | Observed responses, inline schemas, authorized generated reads, missing documented endpoints | Unknown request payloads and IDs are not guessed |
| Document REST CRUD | Explicit flat fixtures, owned IDs, persisted values, d_in=0 to retained d_in=1 verification | Exact disposable collection permission; API flag or optional read-only DB proof required |
| Browser CRUD | Actual input/blur, native/Material combobox bindings, create/read/update/soft delete, active-list checks | Standard resource forms only; custom RPC, wizards, unlabeled actions and nested payloads need adapters |
| Modal / print | Bounded X/footer/Escape recovery; print-call capture without native preview | Native printing and paper formatting are unverified |
| Data validation | Required-field empty-submit probes and persisted fixture equality | Native validation does not prove every server/business rule |
| Regression | Compare executed checks against comparable role/workflow baseline | Missing/unexecuted checks are not fixed; unknown role has no baseline |
| Local AI | Optional fixed-localhost Ollama or existing llama.cpp suggestions | AI does not execute code, choose unsafe writes or create passed/failed verdicts |
| Document prose | Decode text, DOCX case tables, modules/routes, honest traceability | No universal semantic execution of arbitrary business requirements |
| Security | Offline ZAP sanitized-header import plus existing source/dependency checks | ZAP bodies/cookies/credentials are not inspected; no request replay, unbounded exploitation, OTP flooding or production load |
| Reports | Unique issues, occurrences, full failed-case steps/inputs/API/record proof, layer classification, PDF/Word recovery | Source attribution remains Unclassified/API-Integration unless evidence establishes the source layer |
| Storage | Local journals/SQLite history; optional SELECT-only SQLite/MySQL target verification | Real MySQL credentials/table mappings must be provided locally; no SQL writes |

Optional scanners and model/runtime assets are downloaded by setup; this source ZIP does not contain those large binaries. Installed tools alone do not count as executed checks.
=======
# Implemented capabilities and explicit gaps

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


| Requirement | This release | Evidence / boundary |
|---|---|---|
| Browser dashboard / localhost serving | Implemented in source edition | `python run.py serve`; loopback session, CSRF protection, live results and PDF/Word downloads |
| No category or scenario selection | Implemented | Source + URL determine scan stages |
| Automatic stack identification | Partial | Manifest/source fingerprints with unknown fallback; not compiler-level identification |
| Source/module/route discovery | Implemented, bounded | Candidate routes are not proof of deployed endpoints |
| Dynamic test generation | Partial | HTML constraints and source-boundary plans; model suggestions are not executed |
| Arbitrary business logic validation | Blocked without independent requirements | Does not guess intended values |
| Login/OTP/password | Implemented with user input | Staged phone→OTP, combined/staged username→password, dynamic single/split OTP inputs, actual API/UI rejection messages; CAPTCHA/custom controls may need browser fallback |
| Recursive website/dashboard navigation | Implemented, bounded | Same-site links, supported JS menu/card buttons, nested menus and same-URL tabs; visited/remaining/blocked inventory |
| Automatic missing-page refresh and retry | Implemented | HTTP 404/410 or recognizable missing-page screen; one verified GET refresh per page/state, safe navigation replay, preserved evidence and explicit persistent failures |
| Module-by-module execution | Implemented | Live menu/link/tab navigation, inline screen-size sweep before leaving a module, per-module check counts; no scheduled refresh or second navigation pass |
| Dynamic result cards | Implemented | Live totals, clickable status/area filters; skipped counts remain visible |
| Responsive scans | Implemented | 8 widths, CSS pixel breakpoint neighbors, selected screenshots; desktop Chromium only |
| UI rendering/accessibility | Implemented | Geometry heuristics + axe rules; human review remains necessary |
| API monitoring | Implemented | Observed fetch/XHR, HTTP failures, status/timing; blocked endpoint/reason export |
| POST dashboard data reads | Constrained compatibility | Normal target-page requests with read endpoint/body classification; unknown/write calls blocked. Inferred intent is not a safety proof. |
| API contract assertions | Partial | Observed supported inline OpenAPI schemas; referenced schemas blocked |
| API fuzzing | Not executed | Schemathesis/Hypothesis foundations bundled; conservative runtime policy |
| Cross-role/IDOR | Blocked | Additional roles and test-owned fixtures not provisioned |
| Database inspection | Partial | Read-only local SQLite snapshots |
| Remote SQL/MongoDB | Not implemented | No credential harvesting or remote DB writes |
| CRUD | Blocked | No disposable fixture environment |
| Performance observations | Implemented | Navigation, API timings, local client resource samples |
| Load probe / stress / memory-leak proof | Bounded read probe only with staging eligibility; stress/leak proof unsupported | Two virtual users, at most 12 reads in 10 seconds; no production load or capacity claim |
| SQLi/XSS source indicators | Implemented | Review items with source line and classification |
| SQLi/XSS active confirmation | Not executed | Passive/static checks do not establish absence or exploitability |
| Passive security audit | Implemented | Headers, CORS observations, session-like flags, ZAP passive; site-wide header findings grouped with affected URLs |
| Hardcoded secrets | Implemented | Built-in rules + Gitleaks; values withheld |
| Dependency vulnerabilities | Implemented | Public OSV package/version matching; advisory freshness depends on online access |
| Upload security | Source review only | No uploaded attack files |
| Local AI | Implemented as advisory | Included compact 0.5B GGUF; not a reliable autonomous business oracle |
| PDF + Word | Implemented | Single normalized result model, chart and selected screenshots |
| Partial results | Implemented | Per-check journal, normal cancellation, manual journal recovery |
| Full scan resume | Not implemented | Recovery generates reports; live sessions are not restored |
| Windows standalone EXE | Build tooling included | This 1.2 delivery is source; the earlier EXE is not updated by this ZIP. Native Windows acceptance pending |
| Native mobile | Not implemented | Separate Appium/device phase |
| Complete isolation | Not provided | Separate processes do not sandbox arbitrary target code; project execution is disabled |

No 80%/100% coverage claim is made. Coverage must be measured against a known feature/requirement inventory, not the number of generated checks or their pass rate.


## 1.6 document workspace additions

| Capability | Actual support |
|---|---|
| Document ingestion | Bounded local text extraction, numbered/Markdown section indexing; explicit unsupported formats |
| Source ZIP upload | Safe private extraction, nested ZIP bounds; no uploaded code execution |
| Document reasoning | Section-to-observation keyword links; not semantic proof of arbitrary requirements |
| Source documentation | Lexical declarations with path/line references, file inventory, draft scenarios and explicit business/call-graph gaps |
| Task completion | Actual passed/failed observable checks marked executed; entire prose sections remain partial/not tested |
| Issue downloads | Live CSV/JSON, confirmed failures separated from potential issues; blocked items in gaps export |
| Handbook | PDF/Word/Markdown draft, test-cases CSV/JSON, traceability, source inventory; not a complete semantic handbook |
| Authentication browser | Bring actual tab to front; manual focus button, Windows best effort; no page refresh or normal-profile attachment |
| Desktop/EXE entry | Opens shared document browser workspace with native start/stop host; old Qt view available only through legacy environment flag. Windows acceptance pending. |


## 1.7 advanced adapters

See docs/ADVANCED_TESTING.md for each adapter's actual bounds and environment eligibility. Schemathesis executes generated read-only contract cases, Opengrep reads a bounded snapshot with five local rules, Retire/Gitleaks scan captured JavaScript, Lighthouse uses authenticated current-page snapshots, Pixelmatch needs approved baselines, Locust is a tiny staging read probe, and Katana/ffuf/Nuclei use a bounded private read bridge. All absent/ineligible tools remain explicit. The source ZIP includes no native scanner binaries or Node packages; setup downloads pinned managed components. DefectDojo is a local JSON import export, not a bundled server or automatic upload.


## 1.7.1 live-status corrections

Execution completion and pass/fail/review outcomes are separate. Document requirements no longer obscure the actual live-check rows. Browser availability/startup/worker failures are shown directly; visible managed Chrome can fall back to an installed Chrome executable with an isolated profile. A separate managed progress tab and global running-browser focus command are supported. Optional source scanners follow runtime browser work; a source-only run still does not open Chrome.
>>>>>>> origin/main
