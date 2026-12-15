# AuditPilot 1.7: adapters and safety contract

The app selects applicable adapters; users do not select individual test categories. Missing tools, schemas, approved image baselines or environment declarations remain Blocked/Not applicable. Installation is not evidence of execution; the Tools tab and exported tool-runs.json show what actually ran.

## Install/update on Windows

Keep existing .venv, browsers and tools. Merge the full source update, stop the old server, then run:

```powershell
.\.venv\Scripts\python.exe -m pip install -r requirements.txt
.\.venv\Scripts\python.exe setup_advanced.py
.\.venv\Scripts\python.exe run.py serve --port 8899
```

Fresh installations also run `setup_tools.py` for Chromium, axe, ZAP/Java, Gitleaks and optional local-model components. Advanced setup downloads hash-pinned Windows executables and a managed Node 24 runtime. It runs `npm ci --ignore-scripts` with the bundled package-lock.json. Users do not install Node/npm separately. Do not install packages from the uploaded project's package.json or execute its scripts.

Python pins: Schemathesis 4.35.3, Bandit 1.9.4, Hypothesis 6.173.2, ReportLab 5.1.3, Pillow 13.0.0 (required for the new ReportLab) and Locust 2.48.0. All Python transitive versions are locked from a Windows x64/CPython 3.12 binary-wheel resolution. A successful resolution is not a Windows runtime acceptance test.

## Observation versus authorized isolated testing

Default observation retains existing browser navigation, ordinary classified page reads, form-rule checks, axe, timings, source/Bandit/Opengrep, OSV, captured-JavaScript Retire/Gitleaks and current-page Lighthouse snapshots when their inputs/tools are available. Ordinary page POST read classification remains heuristic; no generated test POST/PUT/PATCH/DELETE is added.

Additional generated API, scanner discovery/exposure checks and the tiny load probe require BOTH:

1. The user authorizes bounded active checks for an isolated environment in the dashboard.
2. That exact target origin serves valid JSON at `/.well-known/auditpilot.json` with HTTP 200, no redirect, and an expiry within the next 24 hours.

Example declaration — use your actual origin and a newly generated UTC expiry:

```json
{
  "schema": 1,
  "environment": "isolated-testing",
  "origin": "http://localhost:4200",
  "expires": "REPLACE_WITH_UTC_ISO_TIMESTAMP_WITHIN_24_HOURS",
  "allow": ["generated-read-api", "bounded-load", "discovery", "nuclei-read-checks"]
}
```

The source upload cannot authorize these capabilities. The application never assumes isolation from localhost or a staging-looking hostname. The declaration is an owner assertion and the checkbox is user authorization; actual infrastructure isolation is not independently proven. An unavailable/invalid/expired declaration blocks active adapters while ordinary checks continue. Keep this endpoint off production; delete it when testing is over.

## Actual adapter scope

| Adapter | Implemented behavior | Boundaries |
|---|---|---|
| Schemathesis + Hypothesis | Real positive/negative API cases with pure response validators | OpenAPI/Swagger only; same-origin GET/HEAD; at most 3 schemas, 6 operation candidates, 24 actual requests, 2 requests/second, around 35 seconds plus final request; no external schema references or stateful/write workflows |
| Opengrep | Private source snapshot and five shipped rules | Selected JS/TS, PHP, Java and Python constructs; at most 500 files/20 MB total, 512 KB/file, one worker; no auto registry or uploaded rules/config |
| Bandit | Existing Python AST scanning with updated version | Supported Python syntax; static findings require data-flow review |
| OSV | Existing package/version advisory API | Requires supported resolved lockfiles and online OSV feed; package metadata leaves the machine; not an exploitability determination |
| Retire.js | Known-library matching on captured same-origin JS | Up to 10 files/4 MB total, 512 KB/file; source maps/CDN code/full bundler coverage not guaranteed; local advisory snapshot pinned at setup |
| Gitleaks | Source scan plus captured JS scan | Values withheld; no validation of live credentials; no full Git-history audit |
| Katana | Supplemental public crawling through private read bridge | Depth 2/20-second crawl; 60 upstream reads maximum; protected modules remain Playwright's responsibility |
| ffuf | 17 shipped candidate paths through private bridge | 2 requests/second, one worker, 20-second maximum; a candidate is not a confirmed hidden feature; soft-404 pages require browser verification |
| Nuclei | Three curated exposure/debug HTTP GET templates | Not the entire Nuclei/CVE catalog. No user templates, code/DAST protocols, OAST, redirects, update checks or cloud uploads; 60 reads maximum |
| Lighthouse | Snapshot of the current authenticated managed-browser tab | No page navigation or refresh; no navigation-performance score. Snapshot audit results need context |
| Pixelmatch | Captured screenshots versus explicitly approved page/state/viewport baselines | First run never auto-approves. Changed dimensions or >0.5% changed pixels need review; dynamic text/fonts/OS may cause legitimate differences; 16 million pixels/image |
| Locust | Two virtual read users, at most six requests each, 10 seconds | Same-origin read probe only, at most about 2 requests/second; not a stress test, production capacity estimate or agreed SLA test |

Schemathesis checks are explicitly limited to server-error, response-status/content-type/schema/header conformance. Default checks that can issue additional requests are not used. Browser cookies and observed same-origin Authorization values are passed to the API/load workers via stdin, never command arguments or result files. External scanner CLIs receive no target login credentials. All network scanner results are unverified observations until reviewed.

## Visual baseline workflow

Finish a run, review its captured screenshots, then open Tools and choose **Approve captured screenshots as visual baseline**. Approval applies to all snapshots from that completed run and is an explicit reference-image decision, not a business-test pass. Later runs compare only matching URL/navigation-state/viewport keys. Baselines stay under AuditPilot's local data folder, separate from uploaded source.

## Reports and issue grouping

Raw check journals remain complete. Compatible source findings with the same CWE and file/line are grouped with related check IDs and contributing tools. Same-title observations are grouped per category/module. No heuristic grouping promotes a potential source issue to a verified exploit.

Exports include ordinary PDF/Word reports, document handbook drafts, issues CSV/JSON, consolidated-findings.json, tool-runs.json, generated-api-tests.json, load-probe.json, lighthouse.json and visual-snapshots.json. DefectDojo **Generic Findings Import** JSON is produced locally for security observations; every item has `verified: false`. Nothing is automatically uploaded or sent to DefectDojo or other people.

## Deferred or excluded tools

Nmap is not redistributed because of its product redistribution/OEM licensing terms. testssl.sh's Bash-compatible environment is not bundled. Nikto/Wapiti, a second k6 load runner, full ZAP active/spider workflows, native-device testing, cross-role fixture provisioning, destructive CRUD and stress testing remain outside this release. Passive ZAP remains available. These exclusions are not passed tests.

See SCANNER_EGRESS_REVIEW.md for the discovered and corrected Katana startup updater contact, reviewed controls and the absence of an OS-level external-process network sandbox. Scanner/advisory rule sets are deliberately bounded; this release does not guarantee complete vulnerability or manual-test coverage.
