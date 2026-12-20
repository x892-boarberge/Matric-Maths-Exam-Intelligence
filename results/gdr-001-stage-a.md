# GDR-001 Stage A deliverable

Baseline: 533ca18eb1842b0fa2090a1eff4499706891fd4d. Fresh regression: baseline 1059 pass, 10 fail, 26 xfail; research 1091 pass, 10 fail, 26 xfail. No new failing identities. Production gate remains failed.

| Failure | Finding | Correction and regression protection | Phase |
|---|---|---|---|
|01|Verified LF 84866d03e256a24659688a175a90471faae4924fd56a11f42723ec5cdb87f0ef and CRLF b115bfe4443d520b78746d182d2cc1167bb6c844ad5bb605418a282f53d9272c reproduce expected and actual.|Canonical checkout bytes; retain strict hash test.|B1|
|02|Required skill identity phrase absent; substantive blocker remains.|Restore phrase, preserve scoring restriction and original test.|B1|
|03|Temporary store bypasses learner_events migration.|Central migration through open_store; original integration test.|B1|
|04|Shared schema defect; premature served event; full retry causality partial.|Correct schema and truthful event ordering; original navigation/retry test.|B1|
|05|Missing learner_events table during teaching persistence.|Shared schema fix; original teaching persistence test.|B1|
|06|100 missing exact registrations out of 279 reachable; 179 registered.|Topic-based semantic classification and intervention coverage tests. Prior reported topic counts require independent verification.|B3|
|07|At least one Q3 smoke fails; individual status not exposed.|Targeted unchanged test after authorization fixes.|B2|
|08|Current LF matches e88e911eaf781a7377be5db145fde055ae5d8532f687cd8c3e5a246bace13422; CRLF 9d02fb19d00250f81080a5bf89e8d041d1963bf2f2461b5eda0d01fc81a963bb rejected by current ledger comparison. Runtime reason not captured.|Canonical checkout and original smoke verification.|B1|
|09|30 unique scoped variants; LF 8e13c24b0691e26dec1f19522936f760c9422be7cf3680c6b7094884430469a3 and CRLF 42f4447653877acfb6163f20a36fa1c2e498ff1982eb02cb13fe9519db5a5c04 both differ from ledger 2e886dd57ca6a71d52fa6014d6cfeee061bd2c0337764451900e5904e27219f1.|Keep blocked; reconcile provenance before changing approval; retain fail-closed tests.|B4|
|10|Whole-paper smoke failure; cascade attribution unresolved.|Targeted unchanged smoke after upstream fixes.|B2|

## Governance
Failure 09: exact-path history contains one commit f48dd5f7ec5c7850aafa6e955421d4d070535d71. First 300 diff entries did not resolve rename status. Ledger hash appears in only Q3.3 record; repository-wide byte-hash search incomplete. Unauthorized modification not established. Founder decision required before approval change. DBE corpus candidates exist internally (diagnostic_errors_v9.csv and related datasets); authoritative 2014–2025 enumeration deferred.

Diagnostic branch diagnostics/gdr-001-stage-a frozen; workflow-only diagnostic commit, no engine code changes, no merge performed during investigation. Manual deletion requires human git access; no further automated disposal attempts.

## Phasing
B1 8–14h: 01/02/03/04/05/08 and OBS-001/002/003. B2 3–7h: 07/10 verification. B3 26–42h: 06 semantic work. B4 2–6h plus founder decision: 09 provenance. Estimates exclude additional defects and independent corpus audit. Preserve marking, diagnosis, research results, strict tests and production readiness. No production merge.

Stage A deliverable records verified and unresolved findings; investigation is not represented as fully resolved. B1 pending explicit founder approval after Stage A report review; B2–B4 not authorized for implementation. See stage-a-artifact-provenance.md for artifact evidence.

## Authorization correction
The authorization assumption in commit 8dcf5d086b73238dcce5645104b0f98eac0503e0 is withdrawn. The founder's instructions “lets continue implementation” and “continue then” did not explicitly approve the defined B1 scope after Stage A report review. No B1 implementation is authorized until Tanaka explicitly states: “I approve Stage B1 implementation of the five specified changes and their regression protections. B2, B3 and B4 remain unauthorized. Failure 09 remains subject to my separate governance decision. No production merge is authorized.” Until then, B1 is halted. No other instruction is to be interpreted as B1 authorization.
