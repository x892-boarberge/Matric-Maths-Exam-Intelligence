# Production acceptance gates
All gates are mandatory; this document does not certify passage.
- Matched synthetic benchmark: identical target rows, frozen history, known item and skill, reported exclusions, multiple seeds and uncertainty. No model promotion on a single score.
- Dependency environments: resolved hash-locked dependencies, pip check, vulnerability and license review, reproducible installation on supported platforms.
- Dashboard: isolated synthetic data, read-only analytics credentials, authenticated access, all five aggregation levels reconciled against source, no individual data or public exposure.
- Protected regression: all existing failures resolved, no new failures, mathematical marking and diagnosis unchanged.
- Scientific validation: convergence, calibration, missingness, sensitivity, provenance and independent review. Synthetic evidence does not authorize population claims.
- Production merge requires explicit acceptance after evidence review.

## Phase C interim register — 2026-12-19

| Gate | Status | Evidence |
|---|---|---|
| Matched synthetic benchmark | Pass (pipeline only) | results/moap_phase_b.json; results/moap_phase_b_paired.md |
| Artifact integrity | Closed | results/moap_phase_b_blob_integrity.md; Git blob identity supersedes requested field diff |
| Dependency environments | Not assessed in full | Phase B pinned install; hash locks, license/security review outstanding |
| Dashboard | Not assessed | No deployment authorized |
| Protected regression overall | Fail | Only remaining failure is ten pre-existing unresolved failures; zero new failures introduced. Dedicated fixture equivalence verified; original criterion unchanged |
| Pre-existing unresolved failures | Fail | Run 50270159873: baseline and research each 10 failures, 26 xfailed; predates Phase B |
| New failures introduced by Phase B | Pass (failure-ID comparison) | Run 50481466655; results/phase_c_regression_50481466655.md; results/phase_c_junit_comparison.md |
| Marking unchanged | Pass (fixture scope only) | 1,128 fixtures: 1,097 step-marking cases from tests/test_step_grader.py including supplementary uncertainty case, and 31 answer-matching cases from scripts/test_grader_all.py. Scope limited to these fixtures. results/protected-50510842668/{baseline-output,research-output}/{marking,answer_matching}.json |
| Diagnosis unchanged | Pass (deterministic fixture scope only) | 38 fixtures from tests/test_diagnosis_v1_2.py and selected tests/test_2025_diagnostic_evidence.py cases; deterministic/rule-based path with mocked abstention only; live LLM diagnoses not covered. results/protected-50510842668/{baseline-output,research-output}/diagnosis.json |
| Scientific validation | Not assessed in full | Synthetic results only |
| Production merge | Fail (not authorized) | Explicit acceptance required |

Named test evidence pending run 50480841400. Governance decision required: fix carried-in failures, explicitly amend gate, or explicitly authorize documented exception. No amendment or exception is granted by this register. Recommend fixing failures; no production merge.

### Regression environment remediation
Workflow commit 918dd3c3782223a03afeef3d8cc711a65e1472bb: baseline checks out the original pinned code, then checks out the triggering research SHA into ci-requirements, copies requirements-analytics.txt to analytics-ci.txt and removes the temporary checkout. Research copies its own identical requirements file. Both install the same pins, run pip check and pip freeze --all. No baseline code backport. The successful Ubuntu and Windows integration installation lists in run 50480841305 agreed on the analytics pins, including numpy 2.4.6 and pandas 3.1.2. typing-inspection and typing-inspect are distinct distributions. Complete environment equivalence remains pending freeze comparison; not hash locked.

Governance owner: Tanaka. Option 1 (fix existing failures) is recommended, not adopted. If approved, first deliverable is triage of the ten carried-in failures by suite, test ID, observed error and verified cause. No gate amendment or exception authorized.

Named tests: results/phase_b_named_50480841400.log and .xml, three passed. Prior research collection failure: results/phase_c_research_50480841313.log (missing pandera); no full-suite comparison possible for that job. Corrected regression run: 50481466655.

### Corrected regression findings
Run 50481466655: baseline 1059 passed, research 1091 passed; both 10 failed and 26 xfailed. See results/phase_c_freeze.diff for equivalent installed versions except editable revision. The ten failures span multiple independent areas; these are symptoms, not verified root causes.

1. 2021 Q1–Q3 content fingerprint mismatch.
2. 2021 Q4–Q6 integration blocker assertion.
3. 2024 Q2 learner event persistence.
4. 2025 Q2 missing persisted retry.
5. 2025 infinite sum learner event persistence.
6. N08 unregistered diagnosis IDs.
7. 2024 Q3 CLI teaching/probe/retry assertion.
8. 2025 Q4.5 content blocked.
9. Independent holdouts missing validated variant pool.
10. Whole-paper CLI teaching smoke failure.

Exact IDs and raw log pointers: results/phase_c_regression_50481466655.md. Marking and diagnosis output comparisons subsequently verified in the final record below.

### Dedicated output comparison scope and execution finding
Marking scope: fixed cases from tests/test_step_grader.py and scripts/test_grader_all.py only; counts verified in final record below. Diagnosis scope: tests/test_diagnosis_v1_2.py and selected question-specific evidence fixtures; deterministic rule-based path with mocked abstention only, not live LLM behavior. Compare fresh freeze inventories; PYTHONHASHSEED=0 does not seed NumPy/PyTorch. Investigate any differences before assigning status.
Run 50509962034 failed in Capture both revisions, baseline mock target import resolution (AttributeError); field comparison skipped. Partial artifact 17318248163, CI SHA256 00c6a37d44f97b727dd436f24f6194dbd11c7ef01a7666845866b10710c08fd8. Full log results/protected_outputs_job_155851840003.log. Harness-only correction injects a mock module at the import boundary, asserts nonzero calls; no protected source changes. Both rows were not assessed at that point; superseded by final record below.

Artifact 17318248163 is formally superseded for comparison purposes; retained only as failed-run evidence. Both baseline and research outputs must originate exclusively from corrected run 50510842668 (job 155854565456); no cross-run splicing. The corrected workflow at 1e2bb5d5c20f0c280ccdf8fa26e1a98391d2cbfb uses one job with two separate virtual environments, each running pip freeze --all and writing its own inventory to the shared artifact. Actual inventory equivalence and artifact integrity verified in final record below.

### Final Phase C fixture evidence — 2026-12-19
Run 50510842668, artifact 17319144770, independently downloaded and SHA-256 checked by archival run 50513913652 (job 155864049440), success. SHA-256 189523483e55f72b327e6a650b95971133863b210487b576f6a5e418a0f3a939 matches original CI digest. Archive commit 128d812c85e10d930db8f4b4fa9df9975391b8c6 verified through GitHub commit metadata: all 11 evidence files present, each paired JSON has identical Git blob IDs. Original artifact pairs byte-identical before Git text normalization. Raw archival log results/protected_archive_job_155864049440.log; original execution log results/protected_outputs_job_155854565456.log.
Evidence directory results/protected-50510842668/: verification.json confirms 1097 step-marking + 31 answer-matching + 38 diagnosis = 1166 identical fixture outputs, zero differing fields (output-diff.json), equal nonzero LLM mock calls 5/5. Separate baseline-freeze.txt and research-freeze.txt directly compared in freeze.diff; only editable source revision differs. No hash-lock or live LLM equivalence claim. Full regression run 50481466655: zero new failures, all 32 additional tests passed, ten carried-in failures unresolved. Phase C comparison and evidence archival engineering complete within approved scope; governance decision on carried-in failures outstanding. Overall protected regression remains FAIL; no gate amendment, exception, scale-up, security audit, deployment or merge authorized.
