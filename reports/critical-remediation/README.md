# Critical delivery remediation — partial acceptance only

Base: `6358b739d77ff7ca8cd4f919ad0c2de15e204e58` (B1). Registration implementation: `8cb39b59f7f55c12c267e20023710d5a644f80d2`. No change to master, source exam/memo content, old pool approvals, or mathematical marking.

## Executed local gates

- Exact B1 archive verified against its 4,549 tracked Git blobs (4,459 exact; 90 known checkout line-ending conversions).
- Original named failure set reproduced: 4 failed, 1 passed.
- After repair, same commands: 3 failed, 2 passed. The original N08 coverage failure passes. The three remaining tests fail at the existing pool-dependent delivery/authorization assertions; no expectation was removed or relaxed.
- N08 coverage/loader plus new registration contracts: 9 passed.
- New year discovery, byte authorization audit, and signed content registry contracts: 11 passed.
- After the targeted Q1.1.1 recovery checkout correction: 5 passed across the inventory and formative override contracts; isolated Git checkout proof matched the historical SHA-256 with core.autocrlf=true and false. The exact protected blob itself has not been changed.
- Protected fixture capture vs B1: 1,166/1,166 byte-identical (1,097 marking, 31 answer matching, 38 diagnosis).
- Eight revised pool candidates: 220 variants, 1,400 synthetic behavioural scenarios, zero reported failures. Repeated with the actual diagnosis LLM fallback configuration disabled; matching candidate hashes and zero failures again. These tests intentionally inspect candidates without approving them. See the hash-bound candidate evidence file. The outcome is not a real learner trial or independent signature.

### Commands

```sh
python -m pytest -q tests/test_n08_coverage.py tests/test_n08_loader.py tests/test_critical_misconception_registration.py
python -m pytest -q tests/test_delivery_readiness_audit.py tests/test_content_version_registry.py
python -m pytest -q tests/test_n08_coverage.py tests/test_s7_h_independent_holdouts.py::test_only_hash_bound_validated_exact_year_pools_route_and_known_blocks_fail_closed tests/test_s7_2024_p1_q3.py::test_q3_actual_cli_anchor_teaching_probe_and_variant_retry_use_2024_content tests/test_whole_paper_quality_gate.py::test_cli_teaching_smoke_runs_in_temp_store_and_checks_delivery_retry_and_probe
python -m scripts.audit_delivery_readiness --candidate-scenarios --output delivery-readiness.json
```

The new CI workflow checks the actual pushed SHA (not the earlier pinned implementation), runs dedicated authorization and the full product suite, separately compares all 1,166 protected outputs, and publishes test and inventory artifacts. Full acceptance requires the current workflow results; no claim of a full green regression is made here.

## Fail-06: registered rather than invented

100 reachable IDs were absent from N08. Each added row maps one exact existing lesson (concept, worked example, probe). The original 179 CSV rows were preserved; all 279 reachable IDs select a curated N08 record. Each of the 100 mappings includes the original question, exact objective, provenance and objective digest; 53 are DBE-informed and 47 educator-authored hypotheses, not new DBE claims. Evidence-specific diagnosis predicates have **not** been expanded or universally verified. Exact-question lessons remain exact-question lessons; future papers require behavioural evidence, not blind reuse of historical numbers. The 210 presentation-rule catalogue gap is separate and unchanged.

## Fail-07 / Fail-09 / Fail-10: authorization remains blocked

A further platform-specific Q1.1.1 recovery-file mismatch was reproduced: the active ten-variant pool already matched its formative manifest, while the recovery file matched the historical approval only with CRLF. The targeted checkout exception restores the originally approved bytes without rewriting a blob or approval. The prior ledger is historical, not an approval for different bytes. Several improved pools no longer match its fingerprints. The new content-version registry requires distinct trusted reviewer and approver signatures, approved source digests and a release checkpoint before activating a new version; these trust settings are empty in B1. The existing 2025 Q2.2.1 and Q2.2.2 blocks are intentional. A ten-variant formative release would also require explicit selection and independently verified approval of the selected bytes, with the other variants preserved in recovery. Do not manufacture reviewer signatures, rewrite historical hashes, relax the existing protected pool-size contract, or bypass authorization. Prior independent QA for Q3.3 and Q7.3.2 is in `docs/agent-qa/2026-12-06_shared_blocker_fixes_independent_review.md`; related Q5 checks are in the original blueprint regression module. The Q7.3.2 intermediate memo discrepancy needs an explicit marking interpretation while preserving the official final answer. Q7.2 retains both official routes, the existing CRLF exception and its pending release status.

New papers are automatically discovered by `audit_delivery_readiness`; this uses the same runtime authorization decision and reports missing or unapproved pools without treating normalized hashes as authorization. It is an inventory and research preflight, not a claim that every paper is source-certified or all past/future misconceptions are detected.

**Protected product gate remains FAIL. Production merge/deployment not authorized.**
