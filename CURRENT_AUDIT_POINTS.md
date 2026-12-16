<<<<<<< HEAD
# Current audit points — AuditPilot 1.9.3

Only the current 28-row Quality Check Report.xlsx is used. Earlier workbook checkpoints are removed. A row completion means an observation ran within its stated scope; it does not certify all aspects of that requirement. Unknown prerequisites remain blocked or review, and are excluded from the developer PDF.

1. 404 Error every page api is not respondiing redirec to 404 page
2. Directory listing (.html) to be displayed
3. Proper server side validation mechanism that is intended to protect the server.
4. login into same account at the same time from different browsers.
5. Port misconfiguration (Application is being hosted on HTTP and HTTPS)(.ht access)
6. Sensitive Information Disclosure (Mask Aadhaar numbers and display only last 4 digits.)
7. OTP Bypass (logged into the application with wrong OTP.)
8. Unrestricted File Upload check
9. Unauthenticated user to access the pages (proper permission to access application/website/dashboard)
10. Razor Pay Call-backs
11. Quality Check (Node Alerts, APIs Check, HTTP Error Handling, in Local Storage, Network & Console Remove the OTP)
12. Node errors and Http errors and API checks
13. Image Size Must Be Fixed Mention Size (With Good Quality Display)
14. Display Proper alert messages in some conditions
15. Improve the response time while adding and updating the Profile and Description Allow the special characters and single quotes
16. All the CRM Based Dashboards must have mobile Responsive
17. SQL Injection    Broken Access Control      Formula Injection    Insecure Communication
18. Cross Origin Resource Sharing (CORS) Misconfiguration
19. OTP Bypass OTP Bruteforce   OTP Reuse   OTP Flooding
20. Sensitive Information Disclosure
21. Using Components of known Vulnerabilities
22. Captcha   &   JWT  Tokens
23. security Headers     &  File Content
24. Server side bypass
25. Improper Error Handling Otp expires
26. Sub Resource Integrity (SRI) check not implemented
27. Click jacking Attack
28. Server side validation Every passing data

Additional runtime checks cover discovered navigation, accessibility, assets, declared validation, safe table interactions, captured API status/schema/timing, common viewport widths and accessible CSS breakpoints. Uploaded documents contribute explicit paths, endpoint inventory and supported REST and browser CRUD fixtures with d_in verification. Full arbitrary business workflows, direct DB mutations, production stress, OTP floods and payment effects are not automatically executed.

The browser is optional to view; use View testing flow. Existing login controls remain. Developer reports contain confirmed issues only, with no successful cases or solutions.

ZAP operates after browsing on a bounded sanitized-header HAR import with sendRequests=false. It is not the browser proxy. Body, cookie and credential analysis are not covered by this ZAP mode; missing importer/API failures are scanner gaps. The direct streaming PDF recovery from 1.9.2 is retained.

Version 2.0.0 also records complete executed workflow cases, contextual console observations, unique issue/occurrence counts, known layer attribution, modal/print recovery and comparable-run regression metadata. See FEATURE_MATRIX.md for exact support and limitations.
=======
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
>>>>>>> origin/main
