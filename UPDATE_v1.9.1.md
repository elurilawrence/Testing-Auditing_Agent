# AuditPilot 1.9.1 — workflow prompt update

This patch applies over the delivered AuditPilot 1.9.0 source project. It contains changed files only, not an EXE, dependencies or a standalone source project.

## Apply and start

1. Stop the AuditPilot local server with Ctrl+C.
2. Place AuditPilot_v1.9.1_Prompt_Update.zip inside the existing project root (the folder containing run.py).
3. In that folder's PowerShell terminal run:

```powershell
Expand-Archive -Path .\AuditPilot_v1.9.1_Prompt_Update.zip -DestinationPath . -Force
.\.venv\Scripts\python.exe run.py serve --port 8899
```

Open http://127.0.0.1:8899. No dependency changes or database migration are required.

## Use

Click Copy prompt. Paste those instructions into an AI together with your application source. Request the generated Application_Workflow.md file. Upload that file into AuditPilot and start testing with the target URL.

The prompt now requests eight source-grounded sections and one compatible execution JSON block. It excludes generic QA theory, invented data, credentials and remediation. Copying still shows Prompt copied to clipboard. Uploading a document no longer replaces the clipboard prompt with the uploaded document text; the upload remains the actual assessment input.

This changes prompt generation and copying, not the execution engine's supported scope. Prose-only arbitrary UI CRUD is not made executable by a prompt change. Supported REST fixtures still require exact data and a declared disposable test environment. Existing login, optional browser viewing, the 28-row workbook and issue-only reports remain in place.

Validation: 53 focused tests passed, covering actual Chromium clipboard copying before/after upload, confirmation toast, prompt endpoint compatibility, document parsing/upload, HTTP boundaries, issue-only views/reports and REST fixture regressions. JavaScript and changed Python syntax checks passed. Windows-specific GUI behavior was not tested by this prompt update.
