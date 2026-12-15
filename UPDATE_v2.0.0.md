# 2.0.0 changes

- Added standard browser form CRUD with actual field entry/blur, native/Material combobox binding, exact accessible buttons, synthetic unique data and one-shot resource/payload-bound write gates.
- Added automatic simple page/collection matching and source-grounded ui_crud workflow bindings. Preserved API-only fixtures; soft deletion is now the default. Explicit hard mode remains for applications whose documented isolated contract actually requires physical deletion.
- Added read-back ownership verification before updates/deletes; d_in=0 after create/update and retained d_in=1 after delete; active-list disappearance verification for browser workflows. Read-only SQLite/MySQL proof is optional. No SQL writes fake a CRUD pass.
- Added executed-cases.json, live workflow details, record IDs, exact synthetic fixture values, operation/API statuses, timestamps, role/viewport, full failed-step context, scope and screenshot references. Authentication secrets remain excluded.
- Added real required-field empty-submit probes with the write gate closed; these verify native client constraints only, without claiming backend/business validation.
- Added print-call suppression, bounded modal X/footer/Escape handling and masked failure screenshots. A successful close click that leaves its dialog visible is a UI defect; an automation timeout is a coverage gap.
- Added issue fingerprints, occurrence counts and preservation of distinct failed executions. Repeated overflow observations for the same candidate controls are grouped with each viewport retained. Arbitrary distinct failures are not merged merely because text looks similar.
- Added Frontend/API-Integration/Backend/Unclassified metadata; only established layers are assigned. HTTP errors alone do not prove a backend source-code fault.
- Added contextual console event logs with current action/module and candidate related request IDs. Expected rejection logs and arbitrary console strings are not promoted to confirmed defects.
- Added verified-check regression history, comparable-role/workflow matching, and regressed/existing/fixed metadata. Only actually executed comparable checks can be fixed. First/unknown-role runs have no comparable baseline.
- Optional local Ollama suggestions use a fixed loopback endpoint with proxy bypass and bounded response/timeout. They never control mutation gates, create verdicts or appear as confirmed PDF defects. Existing llama.cpp suggestions remain available.
- Updated Copy prompt's output schema for browser bindings and d_in verification. Kept the eight-section source analysis format and clipboard feedback.
- Retained existing username/password and phone-to-OTP login, optional View testing flow, responsive breakpoint sampling, accessible page/API discovery, 28 quality checks, optional security tools, streaming issue-only PDF, download/recovery and offline ZAP header import.

## Practical boundaries
Standard single-page REST forms are executable with unambiguous bindings and valid isolated fixtures. Custom RPC endpoints, nested payloads, complex tables/custom widgets, multi-step wizards, cross-origin writes and unknown business rules need adapters. Unsupported flows are explicitly blocked with recorded partial execution; they are not silently passed. This release does not introduce blind password/OTP retries against unknown real accounts, physical printing or production stress testing. The existing assisted authentication and rejection-message behavior is preserved.

Only read-only DB proof was implemented; the user's live MySQL was not accessed. Windows EXE rebuilding requires the documented packaging workflow and Windows acceptance validation. This ZIP is complete source, without downloaded browsers/scanners/models or an updated executable.
