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
