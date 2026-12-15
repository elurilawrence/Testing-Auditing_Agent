# AuditPilot 2.0.0 capabilities

| Area | Implemented scope | Remaining limit |
|---|---|---|
| Current Excel baseline | Exact 28 current rows, workbook hash, live evidence links | Row observation is not whole-requirement certification |
| Browser visibility | Minimized headed session, same-session View testing flow | OS can restrict window control; Windows validation pending |
| Login | Existing phone/OTP and username/password stages, rejection messages | No arbitrary account provisioning or automated guessing |
| Discovery | Same-site navigation, module controls, document page paths and endpoint inventory | Hidden routes/roles and infinite states cannot be guaranteed |
| Responsive | Common widths, accessible CSS breakpoints, stable overflow confirmation | No exhaustive real-device or infinite-size coverage |
| API | Observed responses, inline schemas, authorized generated reads, missing documented endpoints | Unknown request payloads and IDs are not guessed |
| Document REST CRUD | Explicit flat fixtures, owned IDs, persisted values, d_in=0 to retained d_in=1 verification | Exact disposable collection permission; API flag or optional read-only DB proof required |
| Browser CRUD | Actual input/blur, native/Material combobox bindings, create/read/update/soft delete, active-list checks | Standard resource forms only; custom RPC, wizards, unlabeled actions and nested payloads need adapters |
| Modal / print | Bounded X/footer/Escape recovery; print-call capture without native preview | Native printing and paper formatting are unverified |
| Data validation | Required-field empty-submit probes and persisted fixture equality | Native validation does not prove every server/business rule |
| Regression | Compare executed checks against comparable role/workflow baseline | Missing/unexecuted checks are not fixed; unknown role has no baseline |
| Local AI | Optional fixed-localhost Ollama or existing llama.cpp suggestions | AI does not execute code, choose unsafe writes or create passed/failed verdicts |
| Document prose | Decode text, DOCX case tables, modules/routes, honest traceability | No universal semantic execution of arbitrary business requirements |
| Security | Offline ZAP sanitized-header import plus existing source/dependency checks | ZAP bodies/cookies/credentials are not inspected; no request replay, unbounded exploitation, OTP flooding or production load |
| Reports | Unique issues, occurrences, full failed-case steps/inputs/API/record proof, layer classification, PDF/Word recovery | Source attribution remains Unclassified/API-Integration unless evidence establishes the source layer |
| Storage | Local journals/SQLite history; optional SELECT-only SQLite/MySQL target verification | Real MySQL credentials/table mappings must be provided locally; no SQL writes |

Optional scanners and model/runtime assets are downloaded by setup; this source ZIP does not contain those large binaries. Installed tools alone do not count as executed checks.
