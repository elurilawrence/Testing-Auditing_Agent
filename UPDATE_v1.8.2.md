# AuditPilot v1.8.2 update

Merge this ZIP's AuditPilot folder into the existing v1.8.1 project and replace matching files. Run `START_AUDITPILOT.cmd` or `python run.py`. Existing v1.8.1 changes are required. No Windows EXE was built.

- Only one report download appears in the web dashboard after a completed run: Download report.pdf. The canonical failed-only PDF is used. Word, JSON, CSV, handbook, and evidence are still produced internally for diagnostics; the existing API remains compatible. Evidence links within individual results remain available.
- Live read-only interactions for clearly labeled single-table search, clear, native select filter, next/previous and explicit numeric sort controls. The original input and sort state are restored where possible. Confirmed numeric sort contradictions receive screenshots when capture succeeds. Ambiguous results remain Needs Review; requests held back by policy are not passes. Numeric order is checked only for plain numbers with explicit sort direction. Filters and pagination verify observed response, not full business semantics.
- More native field validation probes: required text, textarea, checkbox, empty-option select, email, URL, numeric range, pattern. These are detached browser controls, not server-side validation or form submission.
- Bounded sibling navigation recovery and related quality check evidence for QC-028 and QC-035. The 103 fixed checkpoints are preserved.
- No arbitrary CRUD submissions, database changes, role provisioning, or complete document-driven business workflow execution were implemented. Those require approved staging fixtures and exact expected results. Actual Invest Kadapa accuracy/coverage remains unmeasured.

## Validation

Three tests passed in the new functional fixture suite, including working and deliberately broken numeric sorting, real search/filter/pagination interactions and restoration, plus required field checks. These were in-memory Chromium fixtures, not a live target. Python and JS syntax checks passed. Dashboard browser integration could not navigate in the environment (ERR_BLOCKED_BY_ADMINISTRATOR). The broader non-integration suite initially had 123 passes and five failures: three missing schemathesis, one missing striprtf, and one report-file-list compatibility assertion. The file-list API compatibility was restored and targeted tests rerun. See test files and note that no live application or Windows EXE was verified.
