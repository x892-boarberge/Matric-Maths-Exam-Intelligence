# MM-IE-01 — Independent transfer and retention, first synthetic intervention study

**Status:** draft evidence, synthetic only; independent review and separate owner authorization required before operational use. Parent: `9584573cf549d183b6a9671ecd398f16ba4fbc3e`. Date: 2026-12-20 SAST. No actual learner data, no Tanaka changes, no production authorization.

## What the repository already does and what remains to establish

Source-level audit against the pinned parent (not a live end-to-end or security assessment):

| Source | Existing capability | Research gap |
|---|---|---|
| `src/tutor/intervention_store.py:78`, `:278`, `:366` | Delivery-linked attempts, intervention version/source, recorded post-teaching outcomes and summaries | Existing outcome labels alone do not certify independent unseen assessment, an assigned strategy/comparator, or a fixed learner-level denominator. Confirm learner-to-delivery linkage in future operational evidence export; do not infer from caller-supplied identifiers. |
| `src/tutor/retention_scheduler.py:63`, `:104`, `:160` | Durable scheduling/evidence, distinct pending/passed/failed/missing/dismissed outcomes | A scheduled or completed retention task is not sufficient evidence of novel, unaided transfer; study window is assignment-anchored, not mastery-anchored. |
| `src/tutor/mastery_policy.py:13–22` | Provisional spaced mastery and 30-day retention thresholds | These thresholds are not changed or validated by this single binary endpoint. |
| `src/tutor/research_outcomes.py:24` | Paired change including missing followup | Paired changes are descriptive, not randomized effectiveness estimates. |

The proposed synthetic contract independently classifies immediate retry, structural transfer and delayed retention. It rejects repeated content aliases, assisted/unverified outcomes, incompatible learner/skill/target linkage, and ambiguous stages. Missing and invalid records retain their assigned denominator, pending windows suppress contrasts, and no best-retry selection is allowed. A mathematically verified pass **and** absence of the target misconception are required for success. Actual delivered strategy/version and allocation are separate. Synthetic evidence flags attest fabricated facts only; they are not proof of real item equivalence, no assistance, or delivery authenticity.

## Executed study and results

Pre-run specification: [PROTOCOL.md](../../../experiments/research-agent/mm_ie_01/PROTOCOL.md). Two deterministic full executions yielded exactly equal outputs except elapsed wall time. 100 independent trials of 12 classrooms × 20 learners (24,000 synthetic learner episodes per scenario; paired complete/MCAR/MAR/MNAR, 400 analyses, **not** 96,000 independent learners). Equal assigned arms within each classroom. Fictional active strategies A and B have known injected potential outcomes; no actual method, learner or DBE item is being tested. One warning in combined tests about a third-party pytest API deprecation.

Mean effect and errors in percentage points; positive = B minus A.

| Endpoint | Observation scenario | Finite true ATE | Full assigned contrast | Observed-only contrast | Paired change vs full assigned | RMSE vs true ATE | Missingness-bound width |
|---|---|---:|---:|---:|---:|---:|---:|
| Immediate (descriptive) | All | 17.84 | 18.27 | 18.27 | 0.00 | 5.79 | 0.00 |
| Transfer | Complete | 11.65 | 11.75 | 11.75 | 0.00 | 5.59 | 0.00 |
| Transfer | MCAR | 11.65 | 11.75 | 11.12 | -0.63 | 7.65 | 59.30 |
| Transfer | MAR | 11.65 | 11.75 | 11.03 | -0.72 | 7.15 | 64.62 |
| Transfer | MNAR | 11.65 | 11.75 | 20.92 | +9.17 | 12.03 | 82.23 |
| **Retention (primary)** | Complete | 6.73 | 6.52 | 6.52 | 0.00 | 6.13 | 0.00 |
| Retention | MCAR | 6.73 | 6.52 | 6.87 | +0.35 | 7.22 | 59.73 |
| Retention | MAR | 6.73 | 6.52 | 5.81 | -0.71 | 7.62 | 65.90 |
| Retention | MNAR | 6.73 | 6.52 | 18.32 | +11.80 | 15.04 | 89.57 |

MNAR retention measurement: A 69.0%, B 41.4%; observed success among those measured: A 43.7%, B 62.1% (pooled rates, not mean trial contrasts). Randomized allocation does not protect observed-only comparisons from differential, success-dependent followup. The bound included the full realized assigned contrast in 100/100 replicates in each scenario at each endpoint, as required by its arithmetic construction. This is **not** CI coverage of the causal effect, and even complete observation is subject to allocation uncertainty. Wide bounds encode uncertainty about missing outcomes, not a probability statement. The different immediate/transfer/retention effects were injected by design, so their ordering is not an empirical discovery about teaching or memorisation. No absolute effect versus no intervention was evaluated (both arms are active). Joint endpoint trial summaries are archived but not a confirmatory estimand.

## Verification and reproducibility

20 new evidence tests passed. 67/67 combined research tests passed (47 existing + 20 new); an initial combined collection failed because the generic `study` module name collided with a previous experiment, corrected by distinct module names. See `test_output.txt`. The local source/test snapshot is a subset, not a full clone; 81 existing source, test, configuration, governance and report file blobs matched the pinned tree exactly. Three previous local raw simulation reports were not committed files at that path; excluded and not used by this experiment. Full product regression not run; prior protected product gate is not cleared. Research CI on parent was in progress on inspection.

From repo root with NumPy/SciPy and pytest installed:
```bash
PYTHONPATH=. OPENBLAS_NUM_THREADS=1 OMP_NUM_THREADS=1 python experiments/research-agent/mm_ie_01/mm_ie_study.py --output /tmp/mm_ie_01_results.json
PYTHONPATH=. python -m pytest -q experiments/research-agent/mm_ie_01/test_evidence.py
```
Use a new output filename (exclusive create protects prior results). `summary.json` preserves software versions, cohort summary, seeds through the run records, and manifest. Sixteen gzip partitions preserve all 400 trial-level records. Check each SHA-256 in the manifest, decompress and concatenate the four ordered arrays per scenario, remove manifest and raw_report_sha256 from summary, append restored arrays as `runs`, serialize with Python `json.dumps(data, indent=2, allow_nan=False)+"\\n"`; local reconstruction verified the original full JSON SHA-256 `e8f9e9961ba74023c7dd2ccfe41dba47cf4a294c00fa982410d29c3bc22e894d`. Generated synthetic episode-level evidence can be reproduced from the seed; no real data retained.

## Next research milestones (not yet validated)

1. Cluster-aware confidence intervals and randomization-based inference for binary retention, unequal school/class sizes and differential heterogeneity; test coverage, bias, power and false positive rates with predeclared null and non-null cases. Prior coefficient calibration is not automatically transferable to this new outcome.
2. Intervention evidence design including actual content equivalence, unaided exposure verification, valid target-error opportunities, contrasting novel question families, versioned strategies, missingness reasons and attrition sensitivity; quantify measurement reliability/misclassification. Distinguish memorisation, transfer and retention without relying on mere correctness.
3. Develop a real-study proposal including ethical consent, privacy minimization, educational fairness/active comparator, adequate sample size, eligibility, allocation, followup feasibility, clustering and independent review. Do not collect actual learner data or alter live recommendations on the basis of this simulation.
4. Only after reviewed real-world results and explicit approval: consider policy, feedback or strategy changes. No strategy ranking or school ranking is warranted now. All engineering workstreams and production merge decisions remain independent.
