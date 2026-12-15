# AuditPilot 1.8.0 — Prastutam check chese points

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


| Area | Actual ga chese checks | Boundary |
|---|---|---|
| Pages & dashboard modules | Same-site links, supported JS navigation buttons, icon sidebar titles/tooltips, nested menus, cards, tabs, same-URL states; current module checks finish before the next | Discovered/accessible navigation; hidden modules anni guarantee kaadu. 250 pages/states, 45-minute browser budget, additional action/queue/depth limits |
| Login | Separate phone→OTP and username→password stages, fresh single/split OTP field discovery, API/UI rejection messages, guarded continuation; same testing context during the scan | AuditPilot testing browser ki separate session. Other Chrome windows login share avvadu. Different user roles automatic ga provision cheyyadu |
| Missing pages | HTTP 404/410, recognizable custom missing-page screens; one GET refresh per URL/scan, safe navigation replay, original evidence | Text detection heuristic. Persistent error ni success ga count cheyyadu. Form/login POST malli submit cheyyadu |
| Dashboard data loading | Recognizable Dashboard unavailable / Unable to load dashboard data screens; held-back API reasons | Page shell open avvadam data correct ga load ayinattu kaadu. Custom error wording konni miss avvachu |
| Responsive layout | 8 predefined viewport sizes, detected CSS pixel breakpoint neighbors, overflow, overlap, screenshots | Desktop Chromium resizing; all physical devices/browsers kaadu |
| Forms | Declared required/email/minimum/maximum rules on copied inputs; dropdown option presence, visible tables | Live form submit/CRUD run cheyyadu. Business rules/server validation complete ga prove cheyyadu |
| APIs | Normal page fetch/XHR responses, HTTP errors, JSON parsing, timing; supported inline OpenAPI response schemas | Request success business data correctness ki proof kaadu. Reference schemas/unexercised APIs incomplete ga report avuthayi |
| POST data reads | Target-page requests classified using API name, caller/API scope, body and content type; user-authenticated API origin support | Inferred read intent, server implementation proof kaadu. Unknown/write operations, file uploads held back; no generated POST probes |
| Images & runtime | Broken rendered images, failed resource requests, near-blank pages, console/JavaScript exceptions | Some UI geometry findings manual review ki velthayi |
| Accessibility | axe-supported automatic rules, missing accessible labels | Complete keyboard/screen-reader/manual accessibility audit kaadu |
| Basic security | HTTPS certificate observation, security headers, observed CORS/session-cookie configuration, installed ZAP passive rules; grouped repeated header findings | No active exploitation, role-isolation proof or full OWASP certification |
| Source checks — project folder isthe | Framework/routes/dependency inventory, source SQLi/XSS/security indicators, hardcoded-secret rules, Bandit/Gitleaks when available, OSV advisories | Source indicators/advisories exploitable vulnerability proof kaadu. OSV online access, external tool availability matter |
| Database — local SQLite file isthe | Read-only schema/integrity observations | Remote MySQL/MongoDB adapters, transactional CRUD run cheyyadu |
| Speed | Page navigation timings, API duration, local client CPU/memory observations | Production load/stress tests, backend profiling, memory-leak proof kaadu |
| Results & exports | Live cards/filters, page coverage, response/blocked API tables, screenshots, PDF, Word, JSON | Passed/failed/review/skipped/blocked visible ga untayi. No 80%/100% feature-coverage claim |

## Screenshot lo unna login/data issue

Version 1.2.1 lo login POST tappa migilina POST requests block ayyevi. Dashboard reads POST use chesthe data load aagipoye possibility undi. Version 1.3 nunchi normal page POST reads ki constrained classification add chesam; unknown/write calls remain blocked. This compatibility issue was reproduced and tested using a controlled login/dashboard fixture. Live Invest Kadapa root cause still needs the failed API method/URL/status or blocked-request reason; a screenshot alone does not identify that endpoint.

Updated version lo **API calls** tab open chesi HTTP 401/403/500 responses, **Not sent** rows and reasons inspect cheyyandi. Reports complete ayyaka **Blocked requests (JSON)** download available. Request bodies, cookies and authorization-header values ee export lo save avvavu.


Version 1.6 adds local document extraction/indexing, source ZIP inventory, related requirement observations, execution checkboxes, live issues CSV/JSON, evidence-based handbook drafts and source-derived test design exports. These documentation steps do not add active exploitation, mutating business workflows, load tests, universal OCR or full semantic source understanding. The testing browser is focused at authentication and on explicit Show testing browser without reload.


Version 1.7 adapter details and safety prerequisites: docs/ADVANCED_TESTING.md. Tool execution states and consolidated issue exports are live. Active generated API/discovery/exposure/load probes require both user authorization and an unexpired target-hosted isolated-test declaration. No write/delete, stress, full-role or full manual coverage claim is added.


Live status: Completed = actual check/observation ran, not necessarily passed. Result is separate. Document requested coverage stays separate from execution. The browser panel shows startup failures and the testing browser has an additional live-progress tab.
