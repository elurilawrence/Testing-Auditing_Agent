<<<<<<< HEAD
# Current quality baseline

Only the 28 requirements from Quality Check Report.xlsx are active. Older 103-row rules are removed. These requirements are not automatic passes: execution prerequisites and observed evidence determine each result. UI CRUD and uploaded workflow fixtures add independent tests.

| ID | Requirement | Source |
| --- | --- | --- |
| QCR-001 | 404 Error every page api is not respondiing redirec to 404 page | Quality Check Report!B2 |
| QCR-002 | Directory listing (.html) to be displayed | Quality Check Report!B3 |
| QCR-003 | Proper server side validation mechanism that is intended to protect the server. | Quality Check Report!B4 |
| QCR-004 | login into same account at the same time from different browsers. | Quality Check Report!B5 |
| QCR-005 | Port misconfiguration (Application is being hosted on HTTP and HTTPS)(.ht access) | Quality Check Report!B6 |
| QCR-006 | Sensitive Information Disclosure (Mask Aadhaar numbers and display only last 4 digits.) | Quality Check Report!B7 |
| QCR-007 | OTP Bypass (logged into the application with wrong OTP.) | Quality Check Report!B8 |
| QCR-008 | Unrestricted File Upload check | Quality Check Report!B9 |
| QCR-009 | Unauthenticated user to access the pages (proper permission to access application/website/dashboard) | Quality Check Report!B10 |
| QCR-010 | Razor Pay Call-backs | Quality Check Report!B11 |
| QCR-011 | Quality Check (Node Alerts, APIs Check, HTTP Error Handling, in Local Storage, Network & Console Remove the OTP) | Quality Check Report!B12 |
| QCR-012 | Node errors and Http errors and API checks | Quality Check Report!B13 |
| QCR-013 | Image Size Must Be Fixed Mention Size (With Good Quality Display) | Quality Check Report!B14 |
| QCR-014 | Display Proper alert messages in some conditions | Quality Check Report!B15 |
| QCR-015 | Improve the response time while adding and updating the Profile and Description Allow the special characters and single quotes | Quality Check Report!B16 |
| QCR-016 | All the CRM Based Dashboards must have mobile Responsive | Quality Check Report!B17 |
| QCR-017 | SQL Injection    Broken Access Control      Formula Injection    Insecure Communication | Quality Check Report!B18 |
| QCR-018 | Cross Origin Resource Sharing (CORS) Misconfiguration | Quality Check Report!B19 |
| QCR-019 | OTP Bypass OTP Bruteforce   OTP Reuse   OTP Flooding | Quality Check Report!B20 |
| QCR-020 | Sensitive Information Disclosure | Quality Check Report!B21 |
| QCR-021 | Using Components of known Vulnerabilities | Quality Check Report!B22 |
| QCR-022 | Captcha   &   JWT  Tokens | Quality Check Report!B23 |
| QCR-023 | security Headers     &  File Content | Quality Check Report!B24 |
| QCR-024 | Server side bypass | Quality Check Report!B25 |
| QCR-025 | Improper Error Handling Otp expires | Quality Check Report!B26 |
| QCR-026 | Sub Resource Integrity (SRI) check not implemented | Quality Check Report!B27 |
| QCR-027 | Click jacking Attack | Quality Check Report!B28 |
| QCR-028 | Server side validation Every passing data | Quality Check Report!B29 |
=======
# Permanent Quality_Checks.xlsx baseline

Version 1.8.0. The workbook is data, never code. All 103 original rows are loaded before the engine starts. Document text cannot disable or replace them. Original row numbers have gaps (51–54 and 69); semantically repeated rows remain separate requirements and can share evidence IDs.

## Execution and persistence

`app/quality.py` owns canonical rows and aggregates explicit observation/evidence links. `resources/quality-dom.js` only reads bounded visible DOM/style/resource metadata; it does not submit forms, clear caches, modify storage, add DOM attributes or click unsafe controls. `Run.add` links supported actual observations via explicit categories/rules; document prose matching cannot mark fixed requirements complete. The worst recorded observation wins (Failed > Needs Review > Passed) within a checkpoint. Passed is always limited to the written sampled invariant. Cancellation and runtime failure finalize missing requirements with reasons before exports.

The initial baseline and append-only quality journal support crash recovery. JSON/CSV retain all rows; formula-like exported CSV text is neutralized. PDF/Word contain all baseline requirements, including gaps, reasons and evidence IDs. The default local UI and optional desktop UI consume the same events. The managed Chrome live tab shares the audit context but uses a separate page.

## Bounds and privacy

DOM inventory: first 5000 elements, 150 fields/text cells, 100 visible images and 200 external references per page sample. Large documents/images mark the probe scope limit. A fixed page sample runs once per discovered module's desktop analysis; existing viewport probes cover other screen sizes. The source indicator scanner retains up to three matching observations per requirement. Up to 600 additional raw quality checks are journaled; aggregation still counts further observations, stores up to 20 samples and 60 linked IDs per requirement, and records evidence-limit metadata. No claim of all-page or all-code coverage is made.

API bodies are used transiently; code-like values are withheld. OpenAPI example documents are excluded from OTP leak checks. Console messages associated with the suite are counted without storing raw contents. Form inputs plus up to 60 sampled visible email/Aadhaar candidate elements are masked with Playwright screenshot masks. No values, storage names or storage values are exported by the fixed DOM probe. This is not a guarantee that every displayed personal/business value is masked. Existing source/document processors and user-controlled labels may contain application data; review exports before sharing.

## Deferred requirements

Unsupported requirements have checkpoint-specific prerequisites. A URL cannot supply business oracles, native devices, multi-role accounts, server scheduler/delivery records or database schemas. Active sandbox adapters elsewhere retain their existing authorization and egress restrictions. The baseline never enables mutation, payment, SMS, email, brute-force or device tests by itself. Security observations are not exploitation claims. Company-specific policies (attribution, 5 KB images, alignment) are distinct from general vulnerability claims.

## Original catalog

| ID | Original checkpoint | Source cell | Evidence prerequisite if unavailable |
|---|---|---|---|
| QC-001 | remove consoles every where | Quality Check Points!B2 | Requires accessible source/dependency evidence; bounded source inspection does not establish complete semantic correctness. |
| QC-002 | excel download display properly | Quality Check Points!B3 | Requires accessible application pages/controls. Available safe page observations run automatically; missing access remains explicit. |
| QC-003 | Directory listing (.html) to be displayed | Quality Check Points!B4 | Original wording requires a product/security policy decision. Record observations and review; do not enforce browser-inspection blocking, blanket HTTP-method replacement or universal error redirects. |
| QC-004 | Remove inspect right click | Quality Check Points!B5 | Original wording requires a product/security policy decision. Record observations and review; do not enforce browser-inspection blocking, blanket HTTP-method replacement or universal error redirects. |
| QC-005 | Proper server side validation mechanism that is intended to protect the server. | Quality Check Points!B6 | Requires server/contract/role/validation fixtures for full verification. Passive/static evidence can be attached; no exploitation, OTP brute force/flooding, write/delete or upload attack is performed. |
| QC-006 | login into same account at the same time from different browsers. | Quality Check Points!B7 | Requires two approved test sessions and the intended concurrent-session policy; other personal Chrome sessions are never imported. |
| QC-007 | Port misconfiguration (Application is being hosted on HTTP and HTTPS)(.ht access) | Quality Check Points!B8 | Requires accessible application pages/controls. Available safe page observations run automatically; missing access remains explicit. |
| QC-008 | Sensitive Information Disclosure (Mask Aadhaar numbers and display only last 4 digits.) | Quality Check Points!B9 | Requires accessible application pages/controls. Available safe page observations run automatically; missing access remains explicit. |
| QC-009 | OTP Bypass  (logged into the application with wrong OTP.) | Quality Check Points!B10 | Requires an isolated OTP bypass fixture and server-side verification evidence; no guessed codes or bypass payloads are sent. |
| QC-010 | Unrestricted File Upload check | Quality Check Points!B11 | Requires server/contract/role/validation fixtures for full verification. Passive/static evidence can be attached; no exploitation, OTP brute force/flooding, write/delete or upload attack is performed. |
| QC-011 | Unauthenticated user to access the pages (proper permission to access application/website/dashboard) | Quality Check Points!B12 | Requires approved anonymous and signed-in role fixtures with expected access rules; observing a login page is not an authorization test. |
| QC-012 | Dynamic Cart | Quality Check Points!B13 | Requires application-specific expected behavior, approved fixtures and/or server/integration logs. Safe observations will be attached when available; no live transactions, message delivery or schedule execution is triggered. |
| QC-013 | Automate Mail @ 11 PM Every day | Quality Check Points!B14 | Requires scheduler configuration, IST timezone, delivery sandbox and 23:00 execution logs; no daily job or email is created by this auditor. |
| QC-014 | IST Time Zone | Quality Check Points!B15 | Requires accessible application pages/controls. Available safe page observations run automatically; missing access remains explicit. |
| QC-015 | Razor Pay Call-backs | Quality Check Points!B16 | Requires Razorpay sandbox callbacks, signature verification expectations and payment test records; no payment or webhook is triggered. |
| QC-016 | Cart Should be stored in separate table | Quality Check Points!B17 | Requires the cart database schema and approved test records; a cart label cannot prove separate-table storage. |
| QC-017 | Cart count should be updated when action is done | Quality Check Points!B18 | Requires expected cart counts and approved add/remove fixtures; live carts are not modified. |
| QC-018 | Cart Count Issues | Quality Check Points!B19 | Requires cart-count fixtures across refresh/login/device workflows; UI visibility alone does not establish correctness. |
| QC-019 | Account Calculations | Quality Check Points!B20 | Requires approved accounting formulas, rounding/currency rules and known expected results; calculations are not guessed. |
| QC-020 | Remember Me | Quality Check Points!B21 | Requires the intended remember-me lifetime plus isolated login/restart fixtures; persistence is not enabled automatically. |
| QC-021 | Structure Auditing | Quality Check Points!B22 | Requires accessible source/dependency evidence; bounded source inspection does not establish complete semantic correctness. |
| QC-022 | Remove unnecessery code | Quality Check Points!B23 | Requires accessible source/dependency evidence; bounded source inspection does not establish complete semantic correctness. |
| QC-023 | Quality Check (Node Alerts, APIs Check, HTTP Error Handling, in Local Storage, Network & Console Remove the OTP) | Quality Check Points!B24 | Requires accessible application pages/controls. Available safe page observations run automatically; missing access remains explicit. |
| QC-024 | Page Speed Tools | Quality Check Points!B25 | Requires accessible application pages/controls. Available safe page observations run automatically; missing access remains explicit. |
| QC-025 | Flow Auditing | Quality Check Points!B26 | Requires accessible application pages/controls. Available safe page observations run automatically; missing access remains explicit. |
| QC-026 | Code Auditing | Quality Check Points!B27 | Requires accessible source/dependency evidence; bounded source inspection does not establish complete semantic correctness. |
| QC-027 | When data is added from dashboard, please check whether the data is displaying in both website, app and dashboard | Quality Check Points!B28 | Requires approved create fixtures and access to the website, dashboard and app with shared expected records; no record is created. |
| QC-028 | Sort By Option Proper Functionality | Quality Check Points!B29 | Requires accessible application pages/controls. Available safe page observations run automatically; missing access remains explicit. |
| QC-029 | Play Store with SSL Issue | Quality Check Points!B30 | Requires a native app artifact/device, release metadata and approved mobile test environment; a website URL alone cannot verify this. |
| QC-030 | Page Navigations in App and Website | Quality Check Points!B31 | Requires accessible application pages/controls. Available safe page observations run automatically; missing access remains explicit. |
| QC-031 | Node errors and Http errors and API checks | Quality Check Points!B32 | Requires accessible application pages/controls. Available safe page observations run automatically; missing access remains explicit. |
| QC-032 | Loading Issues | Quality Check Points!B33 | Requires accessible application pages/controls. Available safe page observations run automatically; missing access remains explicit. |
| QC-033 | Image Size Must Be Fixed and Must Be Below 5KB (With Good Quality Display) | Quality Check Points!B34 | Requires accessible application pages/controls. Available safe page observations run automatically; missing access remains explicit. |
| QC-034 | Excel, PDF & Print must be with proper names | Quality Check Points!B35 | Requires accessible application pages/controls. Available safe page observations run automatically; missing access remains explicit. |
| QC-035 | Global Search / Refresh / Loading / pagination / Sort by option with proper Functionality | Quality Check Points!B36 | Requires accessible application pages/controls. Available safe page observations run automatically; missing access remains explicit. |
| QC-036 | Display Proper alert messages in some conditions | Quality Check Points!B37 | Requires accessible application pages/controls. Available safe page observations run automatically; missing access remains explicit. |
| QC-037 | After Editing of Any Data to Be Displayed Without Reloading/Refresh | Quality Check Points!B38 | Requires a sandbox edit workflow and expected reactive updates; live records are not edited or resubmitted. |
| QC-038 | OTP Login Submit Button / Otp is generating many times / Auto Login | Quality Check Points!B39 | Requires the phone-request-code-submit stages and duplicate-request fixtures. User-assisted sign-in observations can be attached; no repeated send or guessed OTP is generated. |
| QC-039 | Designed & Developed by Amaravathi | Quality Check Points!B40 | Requires accessible application pages/controls. Available safe page observations run automatically; missing access remains explicit. |
| QC-040 | SMS Alert and Notification Alerts must be used in every condition | Quality Check Points!B41 | Requires a notification event matrix and SMS/push sandbox delivery receipts; no notification is sent. |
| QC-041 | Cache Removal | Quality Check Points!B42 | Requires approved cache/expiry policy and stale-data fixtures across application versions; application caches are not cleared automatically. |
| QC-042 | While we download excel of the data serial no should be displayed | Quality Check Points!B43 | Requires application-specific expected behavior, approved fixtures and/or server/integration logs. Safe observations will be attached when available; no live transactions, message delivery or schedule execution is triggered. |
| QC-043 | While Logout Alert Must Be Displayed (Do You Want to Logout?) | Quality Check Points!B44 | Requires an isolated logout workflow and expected confirmation message; the active audit session is not logged out. |
| QC-044 | SSL Redirect | Quality Check Points!B45 | Requires accessible application pages/controls. Available safe page observations run automatically; missing access remains explicit. |
| QC-045 | Spelling Mistakes and Validations | Quality Check Points!B46 | Requires accessible application pages/controls. Available safe page observations run automatically; missing access remains explicit. |
| QC-046 | Responsive view in Ionic App and Website | Quality Check Points!B47 | Requires accessible application pages/controls. Available safe page observations run automatically; missing access remains explicit. |
| QC-047 | Proper Validations & All Fields Allow special char (Except Address) | Quality Check Points!B48 | Original wording requires a product/security policy decision. Record observations and review; do not enforce browser-inspection blocking, blanket HTTP-method replacement or universal error redirects. |
| QC-048 | Proper Alignment Text Should Be Left Alignment | Quality Check Points!B49 | Requires accessible application pages/controls. Available safe page observations run automatically; missing access remains explicit. |
| QC-049 | Numbers & Icons Must Be in Center Alignment | Quality Check Points!B50 | Requires accessible application pages/controls. Available safe page observations run automatically; missing access remains explicit. |
| QC-050 | Domain name and Project name should be same | Quality Check Points!B51 | Requires the canonical project/application identity and approved domain aliases; domain wording alone cannot prove a naming defect. |
| QC-055 | Mobile App Force Update | Quality Check Points!B52 | Requires a native app artifact/device, release metadata and approved mobile test environment; a website URL alone cannot verify this. |
| QC-056 | compress image size | Quality Check Points!B53 | Requires accessible application pages/controls. Available safe page observations run automatically; missing access remains explicit. |
| QC-057 | Image Size Must Be  Size also Mention | Quality Check Points!B54 | Requires accessible application pages/controls. Available safe page observations run automatically; missing access remains explicit. |
| QC-058 | Every Image Pop up Option | Quality Check Points!B55 | Requires application-specific expected behavior, approved fixtures and/or server/integration logs. Safe observations will be attached when available; no live transactions, message delivery or schedule execution is triggered. |
| QC-059 | Delete Button Clicking Alert Message | Quality Check Points!B56 | Requires an approved delete-confirmation fixture; no delete action is clicked. |
| QC-060 | Every Dashboard Super Admin Log Option | Quality Check Points!B57 | Requires an approved super-admin role and expected module/audit-log access matrix; privileges are not escalated. |
| QC-061 | In Dashboard Every Module Name Add Related Icon | Quality Check Points!B58 | Requires accessible application pages/controls. Available safe page observations run automatically; missing access remains explicit. |
| QC-062 | Messages Received  Text Whatsapp and Mail | Quality Check Points!B59 | Requires WhatsApp/email sandbox templates and delivery receipts; no message is sent. |
| QC-063 | In all the mobile Apps every profile updating image crop option should be available to the End users | Quality Check Points!B60 | Requires a native app artifact/device, release metadata and approved mobile test environment; a website URL alone cannot verify this. |
| QC-064 | Mandatory status bar plugins in every mobile app Plugin EX: Battery Percentage Time | Quality Check Points!B61 | Requires a native app artifact/device, release metadata and approved mobile test environment; a website URL alone cannot verify this. |
| QC-065 | Mobile app 4g mobiles uploading images successfully when it comes to 5g mobiles should not uploading every developer should remember this point. | Quality Check Points!B62 | Requires a native app artifact/device, release metadata and approved mobile test environment; a website URL alone cannot verify this. |
| QC-066 | Improve the response time while adding and updating the Profile and Description  Allow the special characters and single quotes | Quality Check Points!B63 | Requires approved profile-write fixtures and latency targets with single-quote/special-character expected values; profile updates are not submitted. |
| QC-067 | Mention the Description Length ex:Number of words | Quality Check Points!B64 | Requires accessible application pages/controls. Available safe page observations run automatically; missing access remains explicit. |
| QC-068 | Websites and Dashboards Fav Icon Add Compulosary | Quality Check Points!B65 | Requires accessible application pages/controls. Available safe page observations run automatically; missing access remains explicit. |
| QC-070 | All  the CRM Based  Dashboards  must have mobile Responsive | Quality Check Points!B66 | Requires accessible application pages/controls. Available safe page observations run automatically; missing access remains explicit. |
| QC-071 | SQL Injection | Quality Check Points!B67 | Requires parameterized-query/data-flow evidence or an isolated injection fixture. Existing static/passive scanner findings may be linked; no SQL attack is generated. |
| QC-072 | Broken Access Control | Quality Check Points!B68 | Requires at least two approved roles and an expected object/route permission matrix; no ID enumeration or privilege bypass is attempted. |
| QC-073 | Insecure Communication | Quality Check Points!B69 | Requires accessible application pages/controls. Available safe page observations run automatically; missing access remains explicit. |
| QC-074 | Aadhaar is Not Encrypted in Transit | Quality Check Points!B70 | Requires an approved sensitive-data transport fixture and intended encryption boundary; no Aadhaar payload is transmitted. |
| QC-075 | Client side bypass   Improper server side validation | Quality Check Points!B71 | Requires an isolated server-validation fixture; browser validation metadata does not prove server enforcement. |
| QC-076 | Cross Origin Resource Sharing (CORS) Misconfiguration | Quality Check Points!B72 | Requires accessible application pages/controls. Available safe page observations run automatically; missing access remains explicit. |
| QC-077 | Formula Injection | Quality Check Points!B73 | Requires server/contract/role/validation fixtures for full verification. Passive/static evidence can be attached; no exploitation, OTP brute force/flooding, write/delete or upload attack is performed. |
| QC-078 | Insufficient Anti-Automation | Quality Check Points!B74 | Requires an agreed anti-automation policy and isolated request-budget fixture; no guessing/flooding attack is generated. |
| QC-079 | OTP Bypass | Quality Check Points!B75 | Requires isolated OTP verification fixtures/server evidence; observing a rejected user-entered code does not prove all bypasses are absent. |
| QC-080 | Sensitive Information Disclosure | Quality Check Points!B76 | Requires accessible application pages/controls. Available safe page observations run automatically; missing access remains explicit. |
| QC-081 | Improper OTP Implementation | Quality Check Points!B77 | Requires request, delivery, verification, expiry and revocation fixtures; no automated OTP generation or guessing is performed. |
| QC-082 | Using Components of known Vulnerabilities | Quality Check Points!B78 | Requires accessible source/dependency evidence; bounded source inspection does not establish complete semantic correctness. |
| QC-083 | OTP Bruteforce | Quality Check Points!B79 | Requires rate-limit/lockout configuration and isolated attempt-limit fixtures; no OTP brute-force is performed. |
| QC-084 | OTP Reuse | Quality Check Points!B80 | Requires single-use-code server evidence or an isolated replay fixture; no successful code is resubmitted. |
| QC-085 | OTP Flooding | Quality Check Points!B81 | Requires resend cooldown/rate-limit configuration and isolated delivery fixtures; no SMS flooding is performed. |
| QC-086 | Captcha | Quality Check Points!B82 | Requires accessible application pages/controls. Available safe page observations run automatically; missing access remains explicit. |
| QC-087 | AutoComplete | Quality Check Points!B83 | Requires accessible application pages/controls. Available safe page observations run automatically; missing access remains explicit. |
| QC-088 | Tokens | Quality Check Points!B84 | Requires token expiry, rotation, revocation and role fixtures. Storage-key/cookie observations alone do not prove lifecycle correctness. |
| QC-089 | Pdf Double Dots (any file or image ) | Quality Check Points!B85 | Requires an upload sandbox with extension-policy fixtures; no double-extension payload is uploaded. |
| QC-090 | File Content | Quality Check Points!B86 | Requires an upload sandbox with MIME/content-signature expectations and fixtures; no malicious file content is uploaded. |
| QC-091 | security Headers | Quality Check Points!B87 | Requires accessible application pages/controls. Available safe page observations run automatically; missing access remains explicit. |
| QC-092 | Two requests not accepeted | Quality Check Points!B88 | Requires idempotency/concurrency contracts and approved transactional fixtures; duplicate write requests are not generated. |
| QC-093 | File Access | Quality Check Points!B89 | Requires approved file ownership/access fixtures and expected permissions; no protected-file enumeration is attempted. |
| QC-094 | Server side bypass | Quality Check Points!B90 | Requires an isolated server-side bypass fixture and explicit expected validation/access rules; no bypass exploit is attempted. |
| QC-095 | Otp expires | Quality Check Points!B91 | Requires server expiry configuration and isolated timed-code fixtures; user-observed expiry errors can be linked without generating/replaying codes. |
| QC-096 | Improper Error Handling | Quality Check Points!B92 | Requires accessible application pages/controls. Available safe page observations run automatically; missing access remains explicit. |
| QC-097 | Sub Resource Integrity (SRI) check not implemented | Quality Check Points!B93 | Requires accessible application pages/controls. Available safe page observations run automatically; missing access remains explicit. |
| QC-098 | Security headers are not Implemented | Quality Check Points!B94 | Requires accessible application pages/controls. Available safe page observations run automatically; missing access remains explicit. |
| QC-099 | Port misconfiguration | Quality Check Points!B95 | Requires accessible application pages/controls. Available safe page observations run automatically; missing access remains explicit. |
| QC-100 | Last Login Time not Implemented | Quality Check Points!B96 | Requires approved user/session fixtures and server login-history evidence; local browser time cannot prove last-login accuracy. |
| QC-101 | Email addresses disclosed | Quality Check Points!B97 | Requires accessible application pages/controls. Available safe page observations run automatically; missing access remains explicit. |
| QC-102 | Clickjacking Attack | Quality Check Points!B98 | Requires accessible application pages/controls. Available safe page observations run automatically; missing access remains explicit. |
| QC-103 | Server side validation Every passing data | Quality Check Points!B99 | Requires server-side request schemas and negative-test fixtures for every parameter; client required/readonly flags are not a substitute. |
| QC-104 | dropDown Validations | Quality Check Points!B100 | Requires accessible application pages/controls. Available safe page observations run automatically; missing access remains explicit. |
| QC-105 | Read Only Data  Validations | Quality Check Points!B101 | Requires accessible application pages/controls. Available safe page observations run automatically; missing access remains explicit. |
| QC-106 | Unwanted Data and Api Remove | Quality Check Points!B102 | Requires semantic call-graph/API-usage review with business context; no supposedly unused data or endpoint is deleted. |
| QC-107 | Get Calls all change to Post Calls | Quality Check Points!B103 | HTTP methods must follow the operation contract. GET is appropriate for safe reads; wholesale GET-to-POST replacement is not a valid automatic rule. |
| QC-108 | 404 Error every page api is not respondiing redirec to 404 page | Quality Check Points!B104 | Requires an agreed route/API error contract. API failures do not universally require a page redirect, and API 404 differs from a missing UI route. |
>>>>>>> origin/main
