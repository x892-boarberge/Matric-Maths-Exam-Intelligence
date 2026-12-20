# B1 remediation acceptance — 2026-12-20

## Decision
B1 accepted against the specified remediation regression target, not production acceptance. B2 unblocked; B3/B4 on hold. Protected regression gate **FAIL**. Production merge **NOT AUTHORIZED**.

## Provenance
Implementation: efcd9c4ac5408c1ee9f0c983d48eaa4794974aa4. Trigger: 41855518ac55c86bd6c61f5e71b4908106833956. GitHub comparison shows only two workflow YAML files changed between these revisions; product and test source are identical. Focused run 50625298320 checked out the trigger revision; full regression and dedicated pool checks in run 50625298441 checked out the pinned implementation. Protected output run 50625298350 pins that implementation. These are source-equivalent, not identical checkout SHAs.

## Classification and remediation
Recorded audit classification at runtime: 89/1/8/123/0; eight Fail-09-class pools remain eight. CRLF exception inventory: 90 (89 prior plus Q7.2), per remediation audit. The original classification audit missed selection manifests: one examined, Q7.2 only; grep found generation/test references and no runtime source references. Q7.2 is dual-classified: Fail-09-class at runtime (unchanged), CRLF exception needed at test level. Scope run 50625298321 verified raw and CRLF SHA-256 equal the selection manifest (98A6CDF1112359ECC150454FBEBA22851E369A9425FB287F3E2F87E5CDDD4A1B); LF differs. B1-R1 adds only the narrow attribute exception with authoring/test authority comment.
B1-R2 restores open_store() to return LearnerStore(path), retains improved storage exception handling, adds explicit migrations at affected synthetic setup boundaries and reframes the initialization test around explicit migration/idempotency. The implementation diff shows three explicit setup sites (including a synthetic smoke helper), not six literal migration calls; six targeted failure resolutions include content fixes. Protective schema contracts remain passing.

## Evidence
- Focused: 82 passed in 11.99s, run 50625298320.
- Full regression: 4 failed, 1098 passed, 26 xfailed, 69 warnings, 1273.21s, run 50625298441, job 156211814191.
- Dedicated pool authorization is a separate step in that same run, not part of the 82: 22 passed, 1 failed (known Fail-09, 2024_P1_Q3.3). Step uses continue-on-error; green step status is not a passing test result.
- Fixtures: 1097 marking + 31 answer matching + 38 diagnosis = 1166 identical, zero differing fields, run 50625298350.
- Six resolved per original failure register: 01, 02, 03, 04, 05, 08.
- Four remain per original register: 06, 07, 09, 10. Actual failing node IDs:
  - tests/test_n08_coverage.py::test_no_unknown_misconception_ids
  - tests/test_s7_2024_p1_q3.py::test_q3_actual_cli_anchor_teaching_probe_and_variant_retry_use_2024_content
  - tests/test_s7_h_independent_holdouts.py::test_only_hash_bound_validated_exact_year_pools_route_and_known_blocks_fail_closed
  - tests/test_whole_paper_quality_gate.py::test_cli_teaching_smoke_runs_in_temp_store_and_checks_delivery_retry_and_probe
- Zero new failing node IDs relative to the ten failures in the reported baseline job 156211814465. That job reports 10 failed, 1059 passed, 26 xfailed and logs checkout of the trigger SHA; its different counts despite source equivalence are an unresolved baseline provenance/environment discrepancy. Do not treat it as a controlled same-environment comparison. Acceptance is limited to the explicitly pinned implementation's observed target counts and failure set.

## Governance
GOV-001A (123), GOV-001B (8), GOV-001C (Q7.1) remain open and separate. No authorization ledger changes or production merge.

## Parallel MM-FPE-001 preflight
Historical questions only; synthetic learner accounts. LLM integration remains on hold. Before evaluation, require both (1) effective running configuration showing LLM fallback disabled, with actual flag parsing verified, and (2) a code-path/transport guard that records and rejects any provider invocation, validated by a deliberate guard probe and deterministic smoke run. Preserve configuration evidence, guard probe result, and zero invocation count during evaluation. Do not claim verification until performed. FPE does not block B1.
