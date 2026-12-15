# AuditPilot 1.9.3 — isolate ZAP from application traffic

This cumulative source patch applies over the delivered 1.9.0 / 1.9.1 / 1.9.2 source projects. It includes the workflow prompt update and direct streaming PDF fix. No application/database changes are performed by applying it.

## Apply and run

Stop the AuditPilot server with Ctrl+C. Put AuditPilot_v1.9.3_ZAP_Fix.zip inside the existing folder containing run.py and run PowerShell:

```powershell
Expand-Archive .\AuditPilot_v1.9.3_ZAP_Fix.zip -DestinationPath . -Force
.\.venv\Scripts\python.exe setup_tools.py --zap-passive-import
.\.venv\Scripts\python.exe run.py serve --port 8899
```

Open http://127.0.0.1:8899 and start a new assessment with the same target. Existing login/password/phone/OTP controls remain. A new assessment creates its own session as before. Other Chrome windows and Windows proxy settings are not modified.

The setup command installs only the official Import/Export (exim) add-on from the pinned, checksum-verified ZAP distribution. It reuses the download cache and does not send application requests. Earlier slim installers omitted exim. If Java/ZAP or the importer is unavailable, the tool is explicitly Blocked and direct browser testing continues. No missing tool is counted as a completed scan.

## Diagnosis and fix

The supplied stack shows ZAP waiting to acquire an HTTP connection. It does not by itself establish that the application's API is down. The old engine put the testing browser behind ZAP, allowing a scanner connection-pool delay to block normal navigation, login and API traffic.

Chrome now connects directly, with --no-proxy-server limited to its isolated process. ZAP is never passed as the browser proxy, including through the legacy BrowserAudit proxy argument. ZAP starts after browser testing and imports a bounded header-only HAR with sendRequests=false in Safe mode. OTP, login, create/update/delete requests are never replayed for passive analysis.

Scope is deliberately explicit: at most 300 same-origin records / 1 MiB of sanitized HTTP headers. No bodies, cookies, Authorization, request data, custom headers or cross-origin responses are imported. Query values and CSP nonces are masked. This ZAP mode does not cover body, cookie or credential vulnerabilities. Built-in browser/session/source checks remain separate; there is no claim of a full ZAP security assessment.

Local API calls bypass environment proxies and use a short per-call timeout under absolute stage budgets: startup/configuration up to 20 seconds and import/collection up to 10 seconds, followed by bounded shutdown. Startup/import/API/queue/capture-limit problems are scanner coverage gaps. They do not create confirmed application defects or block Chrome behind a three-minute proxy wait. Actual target network/authentication failures can still occur independently.

The sanitized temporary HAR is removed with the private scanner directory at shutdown. No requests are resent or retried as a scanner fallback. The streaming issues-only PDF fix remains in place; saved results can still be recovered using RECOVER_LATEST_REPORT.cmd without retesting. That does not retroactively verify application failures in an old proxy-affected run; use a fresh assessment for corrected browser/network observations.

## Validation and limits

- 160 non-browser regression tests passed before the final added targeted cases.
- 31 browser/authentication/phone/CRUD/PDF-recovery regressions passed.
- 15 final focused ZAP/setup tests passed, including a real browser with a deliberately dead legacy proxy, a stalled local scanner API, credential redaction, sendRequests=false, importer upgrade, cancellation and origin-scoped alert collection.
- Scanner startup failure still allowed a complete PDF to be generated after browser execution.
- The actual Windows Java/ZAP distribution was not launched in this Linux validation environment. HAR API behavior was tested with controlled local/stub APIs; runtime/add-on verification remains required on the user's PC.

Official references:
- https://hc.apache.org/httpcomponents-core-5.4.x/current/httpcore5/apidocs/org/apache/hc/core5/http/ConnectionRequestTimeoutException.html
- https://www.zaproxy.org/docs/desktop/addons/import-export/
