# SIRV-03B-CAL01 — nominal 95% coefficient interval calibration

**Evidence:** synthetic REPRODUCED_ANALYSIS; independent review pending. 2026-12-20. Parent b8fc7209984a0625920dbb5f1e8151a501070d81. No real learner records, national or school estimates, actual intervention effects, approved uncertainty-policy changes or production authorization.

## Design and reproducibility

Pre-execution protocol: experiments/statistics-agent/sirv_03b_cal01/PROTOCOL.md. The existing estimator and uncertainty policy were not modified. Three independent seed blocks with 100 generated datasets each, seven paired scenario/model cells (700 fit attempts total; **300 distinct independent generated datasets**, not 700 independent datasets). True slopes prior=2, practice=-1.25, classroom_context=.75. The practice sign is injected solely for testing. School size and class size were independent of latent effects; outcome selection ranges from complete to random, observed-covariate dependent and outcome-dependent. Sparse high-clustering scenario also changes number of provinces; do not attribute its results to a single factor. Province mode compared on identical sparse realizations.

36 original files (source/tests/docs/prior experiment code) matched the pinned Git tree blobs with zero differences. Partial source snapshot rather than full installed repository checkout. Python 3.12.16, NumPy 2.3.5, SciPy 1.17.0, pytest 9.2.0, Linux; 7 worker processes, single-threaded BLAS. Elapsed time 59.48 seconds for the full study (not a production benchmark). Eight previous + fourteen joint + ten original research tests plus seven new calibration tests; final **39 passed, 1 warning in 14.43s**. New standalone tests: 7 passed, 1 warning in 2.30s. Existing anyio plugin deprecation warning. No full product suite, protected fixture comparison or Windows repeat of new study locally.

Commands from repository root (scratch pytest path used additionally):

~~~bash
PYTHONPATH=. OPENBLAS_NUM_THREADS=1 OMP_NUM_THREADS=1 MKL_NUM_THREADS=1 python experiments/statistics-agent/sirv_03b_cal01/calibration.py --workers 7 --output calibration_results.json
OPENBLAS_NUM_THREADS=1 OMP_NUM_THREADS=1 python -m pytest -q tests/test_hierarchical_regression.py tests/test_research_predictors.py tests/test_regression_evidence.py tests/test_regression_multivariable.py tests/test_operational_predictors.py tests/test_learner_predictor_source.py experiments/statistics-agent/sirv_03b_mp01/test_study.py experiments/statistics-agent/sirv_03b_joint01/test_audit.py experiments/statistics-agent/sirv_03b_cal01/test_calibration.py
~~~

## 1. Main result: coverage across 100 attempts per cell

All 700 fitted status conditional_reml_fit; known-variance GLS available for all 700. No missing fit denominators; conditional and unconditional coverage equal in this study. Boundaries were retained. Cell values below show fitted interval hit counts / 100; true-variance GLS comparison in parentheses. These are marginal coefficient intervals, not simultaneous coverage.

| Scenario | Prior | Practice | Classroom context | Boundary fits | All 3 fitted intervals hit |
|---|---:|---:|---:|---:|---:|
| balanced_complete | 94% (94%) | 97% (97%) | 92% (95%) | 11/100 | 84/100 |
| unequal_complete | 94% (95%) | 92% (92%) | 89% (92%) | 26/100 | 77/100 |
| unequal_MCAR | 96% (96%) | 89% (90%) | 87% (91%) | 26/100 | 75/100 |
| unequal_MAR | 96% (96%) | 92% (93%) | 92% (93%) | 29/100 | 82/100 |
| unequal_MNAR | 87% (90%) | 75% (76%) | 87% (95%) | 25/100 | 59/100 |
| sparse_high_fixed | 96% (96%) | 93% (92%) | 92% (96%) | 35/100 | 83/100 |
| sparse_high_random | 96% (96%) | 93% (92%) | 93% (97%) | 55/100 | 84/100 |

Pre-specified threshold screening (Wilson Monte Carlo 95% interval lower >= .90 supports minimum 90%; upper < .90 evidence below 90%; otherwise inconclusive): 5/21 cells support minimum, 1/21 below minimum, 15/21 inconclusive. Six cells have a Wilson band excluding nominal .95. No multiplicity correction: these are scenario-specific descriptive screens, not family-wise hypothesis tests. Even 97/100 is not proof of universal calibration. Global nominal 95% reliability is not established; failed MNAR cell is evidence against reliability for that scenario. No pooling of dependent coefficient/scenario cells.

| Scenario | Slope | Mean estimate | Bias | RMSE | Mean width | Empirical SD / mean SE | Coverage Wilson 95% | Minimum-90 screen |
|---|---|---:|---:|---:|---:|---:|---|---|
| balanced_complete | prior | 1.9877 | -0.0123 | 0.0678 | 0.2617 | 1.00 | 87.5%–97.2% | inconclusive_at_90 |
| balanced_complete | practice | -1.2489 | +0.0011 | 0.0646 | 0.2616 | 0.97 | 91.5%–99.0% | supports_at_least_90 |
| balanced_complete | classroom_context | 0.7719 | +0.0219 | 0.1815 | 0.6586 | 1.08 | 85.0%–95.9% | inconclusive_at_90 |
| unequal_complete | prior | 1.9931 | -0.0069 | 0.0598 | 0.2230 | 1.05 | 87.5%–97.2% | inconclusive_at_90 |
| unequal_complete | practice | -1.2513 | -0.0013 | 0.0617 | 0.2236 | 1.09 | 85.0%–95.9% | inconclusive_at_90 |
| unequal_complete | classroom_context | 0.7460 | -0.0040 | 0.1758 | 0.6214 | 1.11 | 81.4%–93.7% | inconclusive_at_90 |
| unequal_MCAR | prior | 1.9960 | -0.0040 | 0.0676 | 0.2833 | 0.94 | 90.2%–98.4% | supports_at_least_90 |
| unequal_MCAR | practice | -1.2552 | -0.0052 | 0.0775 | 0.2842 | 1.07 | 81.4%–93.7% | inconclusive_at_90 |
| unequal_MCAR | classroom_context | 0.7513 | +0.0013 | 0.1873 | 0.6492 | 1.14 | 79.0%–92.2% | inconclusive_at_90 |
| unequal_MAR | prior | 1.9920 | -0.0080 | 0.0824 | 0.3169 | 1.02 | 90.2%–98.4% | supports_at_least_90 |
| unequal_MAR | practice | -1.2548 | -0.0048 | 0.0806 | 0.2918 | 1.09 | 85.0%–95.9% | inconclusive_at_90 |
| unequal_MAR | classroom_context | 0.7438 | -0.0062 | 0.1799 | 0.6753 | 1.05 | 85.0%–95.9% | inconclusive_at_90 |
| unequal_MNAR | prior | 1.9437 | -0.0563 | 0.0977 | 0.2734 | 1.15 | 79.0%–92.2% | inconclusive_at_90 |
| unequal_MNAR | practice | -1.1563 | +0.0937 | 0.1220 | 0.2836 | 1.09 | 65.7%–82.5% | evidence_below_90 |
| unequal_MNAR | classroom_context | 0.6849 | -0.0651 | 0.1848 | 0.6175 | 1.10 | 79.0%–92.2% | inconclusive_at_90 |
| sparse_high_fixed | prior | 1.9980 | -0.0020 | 0.1414 | 0.5197 | 1.07 | 90.2%–98.4% | supports_at_least_90 |
| sparse_high_fixed | practice | -1.2606 | -0.0106 | 0.1402 | 0.5205 | 1.06 | 86.3%–96.6% | inconclusive_at_90 |
| sparse_high_fixed | classroom_context | 0.8463 | +0.0963 | 0.4604 | 1.6911 | 1.05 | 85.0%–95.9% | inconclusive_at_90 |
| sparse_high_random | prior | 1.9979 | -0.0021 | 0.1414 | 0.5196 | 1.07 | 90.2%–98.4% | supports_at_least_90 |
| sparse_high_random | practice | -1.2603 | -0.0103 | 0.1402 | 0.5204 | 1.06 | 86.3%–96.6% | inconclusive_at_90 |
| sparse_high_random | classroom_context | 0.8463 | +0.0963 | 0.4617 | 1.6764 | 1.06 | 86.3%–96.6% | inconclusive_at_90 |

## 2. Participation and institution size

| Scenario | Included / generated (paired counts, not unique across scenarios) | Participation | Generated school size range | Class size range | Lost schools | Lost classes | Mean observed-minus-generated outcome shift |
|---|---:|---:|---|---|---:|---:|---:|
| balanced_complete | 57,600/57,600 | 100.0% | 16–16 | 8–8 | 0 | 0 | +0.000 |
| unequal_complete | 78,269/78,269 | 100.0% | 3–60 | 3–20 | 0 | 0 | +0.000 |
| unequal_MCAR | 50,821/78,269 | 64.9% | 3–60 | 3–20 | 3 | 19 | -0.005 |
| unequal_MAR | 47,966/78,269 | 61.3% | 3–60 | 3–20 | 11 | 63 | +0.369 |
| unequal_MNAR | 49,206/78,269 | 62.9% | 3–60 | 3–20 | 26 | 99 | +1.211 |
| sparse_high_fixed | 12,739/12,739 | 100.0% | 6–10 | 3–5 | 0 | 0 | +0.000 |
| sparse_high_random | 12,739/12,739 | 100.0% | 6–10 | 3–5 | 0 | 0 | +0.000 |

The same unequal datasets under complete, MCAR, MAR and MNAR selection make paired contrasts possible. MNAR removed all outcomes in 26 school instances and 99 classroom instances (across 100 simulated datasets). Mean outcome shift +1.211, versus −0.005 MCAR and +0.369 MAR. These are simulated selection effects, not authentic missingness rates. Unrecorded enrollees still invisible in real export-level audits.

## 3. Distinguishing uncertainty from selection bias

- Under unequal complete data the classroom-level interval covered 89/100 (Wilson 81.4%–93.7%); known-variance comparator 92/100. Under MCAR its coverage fell to 87/100 (comparator 91/100). Mean practice and prior coefficients can be close to truth while the classroom coefficient intervals are less reliable. This is a motivation for a separate finite-institution interval study, not proof of a specific correction.
- Under unequal outcome-dependent participation (MNAR), practice covered **75/100**, Wilson [65.7%,82.5%], below the pre-specified 90% minimum. Mean estimated practice slope −1.1563 instead of −1.25 (bias +0.0937); known-variance GLS covered only 76/100. Paired complete comparison: practice coverage was 92/100; 22 draws hit only under complete data, five hit only under MNAR, 70 hit both, giving −17 hits and mean slope change +0.0949. The known-variance diagnostic is not an oracle for the misspecified selected distribution. Simply knowing true variances cannot fix the selection mechanism in this DGP.
- Sparse high clustering: 35 fixed vs 55 random boundary fits. Both modes recovered mean learner-level slopes fairly closely, but classroom-level interval width ≈1.69 vs 0.66 in the balanced complete scenario. Sparse designs differed simultaneously in replication, province count and variance; neither causal attribution to one factor nor universal fixed-vs-random superiority follows. Boundary fits do not establish that institutional variance is actually zero.
- Joint all-three hits are shown for descriptive comparison: these are separate 95% marginal intervals, not a simultaneous confidence region. The Wilson interval here is Monte Carlo uncertainty of an empirical hit rate, not a confidence interval for a learner or coefficient.

## 4. Decision and next gates

Do not certify the existing confidence intervals for unrestricted operational inference. Preserve deterministic model behavior. Owner may approve a follow-up synthetic study comparing small-sample t/cluster-aware/bootstrap alternatives to the existing plug-in intervals using fresh seeds, separately evaluating coverage, width and computation; do not tune and validate on the same seeds. For MNAR, pre-specify a selection/sensitivity framework, compare to complete DGP truth and report assumptions; bootstrap alone cannot identify an unobserved selection mechanism. Increase independent replicate counts (e.g. 1000 per prioritized cell provides much narrower Monte Carlo bounds than 100), include measured-vs-unmeasured covariates, random slopes, extreme tiny clusters, and independent verification. Real claims require documented sampling frame, genuine institutional and predictor provenance, appropriate approvals and real-world validation. This study deliberately models Gaussian outcomes, assumes predictors fully observed, excludes random slopes, and uses only controlled missing outcome mechanisms.

## 5. Raw evidence

calibration_summary.json includes scenario aggregates, fit and known-variance coverage, paired differences, source/runtime metadata, per-group compression and uncompressed hashes. Seven runs_*.json.gz files preserve all 700 individual statuses, coefficients, uncertainty, variance components, observed counts and durations. Full generated JSON SHA-256: 7c407db99b0c7312d7d7db360de525eb746b39070cb505b2fd9412082e2068a0. Reconstruction verified byte-for-byte: load summary JSON, remove raw_groups and original_full_result_sha256, append runs mapping in raw_groups iteration order with decompressed JSON lists, then encode json.dumps(report,indent=2,allow_nan=False) plus newline as UTF-8. Group manifest checks both compressed and decompressed SHA-256. No generated learner database or actual identity in artifacts.
