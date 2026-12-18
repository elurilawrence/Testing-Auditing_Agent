# AuditPilot — Stage 1: Testing engine stabilization

Base: `source18-12-2026.zip`. Existing UI, report generator, scope guard and authentication design retained. No Stage 2 theme migration or Stage 3 hybrid AI orchestration is included. A Pause/Resume button was added to the current dashboard for execution control only.

## Install the update (recommended)

1. Stop the existing AuditPilot server and testing run; back up your project folder.
2. Extract `AuditPilot_Stage1_Permission_Fix.zip` directly into the existing project root, preserving folder structure and replacing the listed files. Keep your own `.env`, `.venv` and existing saved results. The patch does not contain your API keys.
3. Start the project with its existing `START_AUDITPILOT.cmd` or from a Windows PowerShell opened at the project root:

```powershell
.\.venv\Scripts\python.exe run.py serve --port 8899
```

Open `http://127.0.0.1:8899`. If the project is in a new folder, use Python 3.12 x64, create `.venv` and install the existing requirements:

```powershell
py -3.12 -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r requirements.txt
.\.venv\Scripts\python.exe -m playwright install chromium
.\.venv\Scripts\python.exe run.py serve --port 8899
```

The full source archive retains the uploaded runtime dependencies, but excludes the original `.env` and Python bytecode caches. Copy your original `.env` privately to the new project folder (if needed). The included `.env.example` contains blank keys and conservative defaults. No installer/EXE was rebuilt. Original pinned package installation has not been tested in this environment.

## Identified failure paths and changes

- Previously, `BrowserAudit.recover_main_page` allowed only one replacement tab in the same context. A fully disconnected browser or closed context caused the run to mark an interruption and stop. Recovery now prefers a replacement tab, then supports up to two full isolated-browser restarts in the same worker. Pending pages and completed checks remain in memory; uncertain writes are never automatically replayed. Cookies/local storage are retained in memory only where Playwright storage state supports them. Authentication may need to be completed again; sessionStorage and other application-specific auth mechanisms are not guaranteed to be restored. Active permissions are revalidated on a new session.
- Several Playwright operations can await indefinitely without a native timeout. A whole-page deadline now caps navigation, reads, discovery and document work; existing short per-operation timeouts remain. The default page ceiling is 1,200 seconds, constrained by the existing overall scan budget (default 2,700 seconds). The independent worker supervisor enforces a shorter no-progress deadline for ordinary work. Live preview updates and browser startup/cleanup are bounded.
- The web server previously waited for worker stdout/exit without a watchdog. The worker now emits a heartbeat every five seconds. The web server detects missing heartbeats (90 s), ordinary no-progress stalls (420 s), reporting stalls (900 s), authentication/pause stalls (1,050 s), and a two-hour overall runtime ceiling. The supervisor stops only the worker process tree, then tries to recover partial PDF, Excel and diagnostics from saved evidence. Stop requests are bounded (45 s normally, 300 s while reporting). Time limits are engineering defaults, not predictions of run duration.
- Page-boundary pause/resume: a current page finishes safely before pausing. Pause has a 15-minute cap, after which partial results are saved. This does not pause an individual in-flight write, an authentication prompt, or a reporting operation.
- Check journals remain append-only; per-page execution checkpoints record completed/queued IDs and coverage. Unfinished cases are marked Blocked, not Passed. If the entire Python worker dies, partial reports are recovered; automatic cross-process resumption is intentionally not implemented because the durable ledger cannot prove that an interrupted write was not committed. Restart a new assessment manually after reviewing partial results. Browser restart inside a surviving worker does continue the queued pages.
- The existing AI provider fallback, network timeout, free-only policy, report generators, Excel styling and authorization controls are retained. Stage 1 does not turn the optional AI advisory into the unified agent; that is planned for Stage 3.

## Verification performed

Python compilation and JavaScript syntax checks passed. Targeted pytest command:

```powershell
.\.venv\Scripts\python.exe -m pytest -q tests/test_stage1_recovery.py tests/test_browser_lifecycle_update.py tests/test_navigation_stall_update.py tests/test_webserver.py tests/test_single_pass_update.py tests/test_cloud_ai.py tests/test_execution_excel_update.py tests/test_authentication.py tests/test_dashboard_ui.py tests/test_live_execution.py tests/test_fast_reporting.py
```

Final result here: **78 passed, 17 skipped** (37.25 seconds). The five new tests cover real Chromium close/relaunch with in-memory fixture content and mocked navigation origin, checkpoint deadline, pause/resume and cancel, mocked watchdog detection, and real partial PDF/XLSX generation from saved journals. The environment blocked HTTP(S) Chromium navigation (ERR_BLOCKED_BY_ADMINISTRATOR), and the project's managed Chromium fixture was unavailable. Full browser tests, live AI-provider requests, the user's Windows installation and their original target's exact failure were not verified. The code identifies plausible failure paths, not a confirmed diagnosis of the original run without its logs.

## Local acceptance test (Windows)

Use an authorized staging URL and disposable test records only. Start an ordinary assessment, confirm the login prompt works, and use View testing flow. After several pages complete, close the isolated Testing Chrome browser (not the dashboard). Verify that it reopens, requests sign-in if needed, and resumes remaining queued pages without replaying the interrupted case. Try Pause, Resume, then Stop & save results. Confirm both reports download and the Excel format is unchanged. Repeat with your existing optional AI setting enabled. If the issue recurs, share the run folder's `execution.jsonl`, `execution-checkpoint.json`, `worker-interrupted.json` (if present), `agent-diagnostics.json`, and redacted error logs. Do not share .env or credentials.

## Stage 1.1 permission handling
See `STAGE1_PERMISSION_UPDATE.md` for the later permission and cookie consent patch, validation and limitations.
