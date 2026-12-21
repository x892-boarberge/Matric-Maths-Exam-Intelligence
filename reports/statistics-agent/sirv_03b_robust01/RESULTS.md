# SIRV-03B-ROBUST01 — uncertainty correction and outcome-selection sensitivity

**Synthetic REPRODUCED_ANALYSIS, independent review pending.** 2026-12-20. Parent 33af471e910b59a1fc260e9587eba3ad3e02b15f. No authentic learner, school or provincial estimates, causal claims, approved model-policy changes or production authorization.

## Design and execution

Protocol: experiments/statistics-agent/sirv_03b_robust01/PROTOCOL.md written locally before starting the new study (not an externally registered protocol). Fresh data seeds, not selected based on the previous run. 200 distinct complete-data simulation draws; 300 primary REML fits (sparse fixed/random paired) plus 1,700 full estimator province-deletion refits. 100 additional independently generated unequal-institution datasets, each with three paired participation mechanisms and a finite complete-data OLS reference. Total 300 independent generated datasets across both parts, not 2,000 independent datasets. Every statistical attempt retained. All 300 primary and all 1,700 requested refits returned conditional_reml_fit. Selection methods and sensitivity available for all 300 selected cases. All data synthetic. Reported practice coefficient sign is injected for testing, not a real practice effect.

39 existing source, test, prior experiment and governance files matched the exact Git tree blob SHAs. Partial snapshot only. Python 3.12.16, NumPy 2.3.5, SciPy 1.17.0, pytest 9.2.0, Linux, seven workers, BLAS threads one. Elapsed 163.65 s for complete study. Eight new standalone tests: 8 passed, 1 warning in 4.68s. Combined research suite **47 passed, 1 warning in 14.47s** (original 10, MP01 8, JOINT01 14, CAL01 7, ROBUST01 8). The existing ambient anyio plugin raises the single deprecation warning. Prior CAL01 workflow 50666541017 had completed Windows installation/pip check, original focused suite and benchmark; full regression still running at inspection. Existing workflow does not explicitly collect additive experiment tests. No full product suite, protected fixture comparison or Windows rerun of this new study locally.

Commands from repository root (local scratch pytest path additionally used):

~~~bash
PYTHONPATH=. OPENBLAS_NUM_THREADS=1 OMP_NUM_THREADS=1 MKL_NUM_THREADS=1 python experiments/statistics-agent/sirv_03b_robust01/robust_study.py --workers 7 --output robust_results.json
OPENBLAS_NUM_THREADS=1 OMP_NUM_THREADS=1 python -m pytest -q tests/test_hierarchical_regression.py tests/test_research_predictors.py tests/test_regression_evidence.py tests/test_regression_multivariable.py tests/test_operational_predictors.py tests/test_learner_predictor_source.py experiments/statistics-agent/sirv_03b_mp01/test_study.py experiments/statistics-agent/sirv_03b_joint01/test_audit.py experiments/statistics-agent/sirv_03b_cal01/test_calibration.py experiments/statistics-agent/sirv_03b_robust01/test_robust_study.py
~~~

## A — uncertainty correction on complete observations

Each scenario/method uses 100 datasets. Normal is current fitted-variance reference. Province-t retains fitted SE and changes critical value to t(G−1). Province jackknife-t recomputes entire REML fit after omitting one province; centers on full-sample estimate with jackknife SE and t(G−1). These are candidate heuristics, not established exact small-sample pivots. All three used the same full-estimator point estimates; width and coverage, not bias reduction, distinguish them.

| Scenario | Method | Prior hits | Practice hits | Classroom-context hits | All three marginal intervals hit | Paired mean width ratio prior / practice / context (vs normal) |
|---|---|---:|---:|---:|---:|---|
| unequal_fixed | normal | 94/100 | 93/100 | 89/100 | 79/100 | 1.00 / 1.00 / 1.00 |
| unequal_fixed | province_t | 96/100 | 95/100 | 97/100 | 88/100 | 1.18 / 1.18 / 1.18 |
| unequal_fixed | province_jackknife_t | 95/100 | 89/100 | 95/100 | 81/100 | 1.12 / 1.11 / 1.25 |
| sparse_fixed | normal | 90/100 | 93/100 | 96/100 | 80/100 | 1.00 / 1.00 / 1.00 |
| sparse_fixed | province_t | 100/100 | 99/100 | 100/100 | 99/100 | 1.62 / 1.62 / 1.62 |
| sparse_fixed | province_jackknife_t | 92/100 | 94/100 | 98/100 | 84/100 | 1.42 / 1.45 / 1.69 |
| sparse_random | normal | 90/100 | 93/100 | 96/100 | 80/100 | 1.00 / 1.00 / 1.00 |
| sparse_random | province_t | 100/100 | 99/100 | 99/100 | 98/100 | 1.62 / 1.62 / 1.62 |
| sparse_random | province_jackknife_t | 92/100 | 94/100 | 98/100 | 84/100 | 1.41 / 1.45 / 1.70 |

**Pre-specified minimum-90 screening:** normal 2/9 supported, 7/9 inconclusive; province-t 8/9 supported, 1/9 inconclusive; jackknife-t 2/9 supported, 7/9 inconclusive. No cell showed Wilson upper bound below 90 in this particular complete-data study. Wilson bands quantify Monte Carlo error; not coefficient intervals, and no multiplicity-adjusted proof. Conditional and unconditional rates coincide because all methods available.

| Scenario | Method | Coefficient | Hits | Wilson 95% MC band | Mean width | Net hits vs normal |
|---|---|---|---:|---|---:|---:|
| unequal_fixed | normal | prior | 94 | 87.5%–97.2% | 0.220 | +0 |
| unequal_fixed | normal | practice | 93 | 86.3%–96.6% | 0.220 | +0 |
| unequal_fixed | normal | classroom_context | 89 | 81.4%–93.7% | 0.614 | +0 |
| unequal_fixed | province_t | prior | 96 | 90.2%–98.4% | 0.259 | +2 |
| unequal_fixed | province_t | practice | 95 | 88.8%–97.8% | 0.259 | +2 |
| unequal_fixed | province_t | classroom_context | 97 | 91.5%–99.0% | 0.723 | +8 |
| unequal_fixed | province_jackknife_t | prior | 95 | 88.8%–97.8% | 0.247 | +1 |
| unequal_fixed | province_jackknife_t | practice | 89 | 81.4%–93.7% | 0.244 | -4 |
| unequal_fixed | province_jackknife_t | classroom_context | 95 | 88.8%–97.8% | 0.772 | +6 |
| sparse_fixed | normal | prior | 90 | 82.6%–94.5% | 0.524 | +0 |
| sparse_fixed | normal | practice | 93 | 86.3%–96.6% | 0.525 | +0 |
| sparse_fixed | normal | classroom_context | 96 | 90.2%–98.4% | 1.663 | +0 |
| sparse_fixed | province_t | prior | 100 | 96.3%–100.0% | 0.851 | +10 |
| sparse_fixed | province_t | practice | 99 | 94.6%–99.8% | 0.852 | +6 |
| sparse_fixed | province_t | classroom_context | 100 | 96.3%–100.0% | 2.700 | +4 |
| sparse_fixed | province_jackknife_t | prior | 92 | 85.0%–95.9% | 0.735 | +2 |
| sparse_fixed | province_jackknife_t | practice | 94 | 87.5%–97.2% | 0.764 | +1 |
| sparse_fixed | province_jackknife_t | classroom_context | 98 | 93.0%–99.4% | 2.732 | +2 |
| sparse_random | normal | prior | 90 | 82.6%–94.5% | 0.524 | +0 |
| sparse_random | normal | practice | 93 | 86.3%–96.6% | 0.525 | +0 |
| sparse_random | normal | classroom_context | 96 | 90.2%–98.4% | 1.648 | +0 |
| sparse_random | province_t | prior | 100 | 96.3%–100.0% | 0.851 | +10 |
| sparse_random | province_t | practice | 99 | 94.6%–99.8% | 0.852 | +6 |
| sparse_random | province_t | classroom_context | 99 | 94.6%–99.8% | 2.677 | +3 |
| sparse_random | province_jackknife_t | prior | 92 | 85.0%–95.9% | 0.734 | +2 |
| sparse_random | province_jackknife_t | practice | 94 | 87.5%–97.2% | 0.762 | +1 |
| sparse_random | province_jackknife_t | classroom_context | 98 | 93.0%–99.4% | 2.741 | +2 |

Important tradeoffs: under unequal sizes the classroom-context normal interval hit 89/100; province-t 97/100 with mean width 0.723 vs 0.614 (+18%); full jackknife-t 95/100 with width 0.772 (+25%). Unequal practice jackknife dropped from 93 to 89 hits, so computation-heavy refitting was not uniformly superior. Four-province sparse t intervals were ~62% wider and hit 99–100/100, evidence of conservatism in that DGP, not ideal nominal-95 calibration. Jackknife was much wider for classroom context, but generally less conservative than t for learner predictors; with very few independent clusters jackknife estimates are themselves noisy. Primary boundaries: unequal fixed 19/100, sparse fixed 29/100, sparse random 57/100; delete boundaries 175/900, 133/400, 265/400. Keep boundaries in denominators. Do not interpret as real absence of variation. Joint hits are three marginal intervals, not a calibrated simultaneous confidence region.

## B — participation selection: distinct marginal OLS experiment

Same 100 unequal-size datasets with complete outcomes and MCAR/MAR/MNAR observation masks. OLS included province fixed indicators, prior, practice and classroom context. IPW uses a separate weighted OLS objective, not weighted hierarchical REML. All approaches in this correctly specified mean model estimate association slopes, not causal effects. No clustered inference/interval claim for weighted OLS.

| Mechanism | Observed / enrolled | Mean estimated-IPW weight ESS | Maximum estimated weight | Estimated clipped probabilities (across enrollments) |
|---|---:|---:|---:|---:|
| MCAR | 51,583/79,181 (65.1%) | 512.0 | 2.65 | 12 |
| MAR | 48,074/79,181 (60.7%) | 336.0 | 33.33 | 1819 |
| MNAR | 48,853/79,181 (61.7%) | 404.3 | 33.33 | 211 |

Kish ESS quantifies weights, not independent learner/classroom/school count. A clipped probability .03 yields max weight 33.33. Lower ESS indicates a variance cost from uneven weights.

| Mechanism | Estimator | Coefficient | Bias vs injected truth | RMSE vs truth | Paired bias vs complete-data estimate | Paired RMSE |
|---|---|---|---:|---:|---:|---:|
| MCAR | reference | prior | -0.0004 | 0.0738 | +0.0000 | 0.0000 |
| MCAR | reference | practice | -0.0033 | 0.0664 | +0.0000 | 0.0000 |
| MCAR | reference | classroom_context | +0.0088 | 0.2453 | +0.0000 | 0.0000 |
| MCAR | naive | prior | -0.0001 | 0.1059 | +0.0003 | 0.0609 |
| MCAR | naive | practice | -0.0017 | 0.0864 | +0.0017 | 0.0559 |
| MCAR | naive | classroom_context | -0.0002 | 0.2543 | -0.0090 | 0.0602 |
| MCAR | estimated_IPW | prior | +0.0022 | 0.1060 | +0.0027 | 0.0614 |
| MCAR | estimated_IPW | practice | -0.0024 | 0.0868 | +0.0009 | 0.0560 |
| MCAR | estimated_IPW | classroom_context | -0.0008 | 0.2535 | -0.0096 | 0.0604 |
| MCAR | oracle_IPW | prior | -0.0001 | 0.1059 | +0.0003 | 0.0609 |
| MCAR | oracle_IPW | practice | -0.0017 | 0.0864 | +0.0017 | 0.0559 |
| MCAR | oracle_IPW | classroom_context | -0.0002 | 0.2543 | -0.0090 | 0.0602 |
| MAR | reference | prior | -0.0004 | 0.0738 | +0.0000 | 0.0000 |
| MAR | reference | practice | -0.0033 | 0.0664 | +0.0000 | 0.0000 |
| MAR | reference | classroom_context | +0.0088 | 0.2453 | +0.0000 | 0.0000 |
| MAR | naive | prior | -0.0079 | 0.1111 | -0.0074 | 0.0871 |
| MAR | naive | practice | -0.0042 | 0.0946 | -0.0008 | 0.0618 |
| MAR | naive | classroom_context | +0.0045 | 0.2569 | -0.0043 | 0.0896 |
| MAR | estimated_IPW | prior | -0.0111 | 0.1306 | -0.0106 | 0.1157 |
| MAR | estimated_IPW | practice | -0.0109 | 0.1100 | -0.0076 | 0.0863 |
| MAR | estimated_IPW | classroom_context | +0.0158 | 0.2917 | +0.0070 | 0.1162 |
| MAR | oracle_IPW | prior | -0.0060 | 0.1364 | -0.0055 | 0.1202 |
| MAR | oracle_IPW | practice | -0.0110 | 0.1086 | -0.0076 | 0.0842 |
| MAR | oracle_IPW | classroom_context | +0.0164 | 0.2807 | +0.0076 | 0.1071 |
| MNAR | reference | prior | -0.0004 | 0.0738 | +0.0000 | 0.0000 |
| MNAR | reference | practice | -0.0033 | 0.0664 | +0.0000 | 0.0000 |
| MNAR | reference | classroom_context | +0.0088 | 0.2453 | +0.0000 | 0.0000 |
| MNAR | naive | prior | -0.0769 | 0.1272 | -0.0765 | 0.1016 |
| MNAR | naive | practice | +0.1555 | 0.1761 | +0.1588 | 0.1728 |
| MNAR | naive | classroom_context | -0.0786 | 0.2431 | -0.0874 | 0.1286 |
| MNAR | estimated_IPW | prior | -0.0110 | 0.1285 | -0.0105 | 0.1002 |
| MNAR | estimated_IPW | practice | +0.1496 | 0.1795 | +0.1530 | 0.1769 |
| MNAR | estimated_IPW | classroom_context | -0.0772 | 0.2484 | -0.0860 | 0.1376 |
| MNAR | oracle_IPW | prior | -0.0067 | 0.1222 | -0.0062 | 0.0874 |
| MNAR | oracle_IPW | practice | +0.0263 | 0.1398 | +0.0297 | 0.1328 |
| MNAR | oracle_IPW | classroom_context | +0.0043 | 0.2697 | -0.0045 | 0.1163 |

Interpretation: MCAR constant true weights reproduce naive complete-case OLS (checked). MAR depends only on included observed covariates, so naive OLS is already close to injected truth; estimated IPW increased RMSE for all three coefficients rather than improving accuracy. For MNAR practice the naive bias was +0.1555, estimated covariate-IPW +0.1496, true design-probability oracle +0.0263. Corresponding RMSE 0.1761, 0.1795, 0.1398. Estimated IPW reduces bias on prior (−0.0769 to −0.0110) but does not remove practice selection bias, and worsens prior RMSE slightly. Knowing the genuine outcome-dependent design probabilities helps some coefficients in this simulation; such probabilities cannot generally be recovered without assumptions or auxiliary outcome data. Estimated covariate weights do not identify missing outcomes. No claim that oracle correction is deployable or universally improves RMSE.

## C — explicit missing-outcome sensitivity envelope

Prespecified analyst-chosen rectangle for missing conditional means: intercept shift ±3; prior, practice and context shifts each ±0.5. Exact linear OLS projection bounds verified against all 16 vertices, including preservation of complete-case estimate at delta=0. These ranges describe sensitivity under assumptions only, **not 95% confidence/identification intervals**. No stochastic imputation, no claims about plausible real learner score ranges.

| Mechanism | Coefficient | Full-data OLS estimate inside /100 | Injected truth inside /100 | Mean envelope width |
|---|---|---:|---:|---:|
| MCAR | prior | 100 | 98 | 0.472 |
| MCAR | practice | 100 | 97 | 0.463 |
| MCAR | classroom_context | 100 | 62 | 0.477 |
| MAR | prior | 100 | 100 | 1.678 |
| MAR | practice | 100 | 99 | 0.508 |
| MAR | classroom_context | 100 | 98 | 1.185 |
| MNAR | prior | 100 | 100 | 1.092 |
| MNAR | practice | 100 | 100 | 1.016 |
| MNAR | classroom_context | 100 | 82 | 0.746 |

Even broad sensitivity bounds containing all finite sample references do not ensure the injected truth is contained: MCAR classroom context 62/100; MNAR classroom context 82/100. This is because the envelope addresses missing-outcome assumptions, not sample-to-population statistical uncertainty. Need distinguish both components clearly. Do not call these hit rates confidence coverage.

## D — research decision

1. Do not adopt a universal t or jackknife correction yet. The simple t candidate improves minimum-coverage screening in complete Gaussian simulated settings but can be excessively conservative for sparse provinces. Compare on fresh designs (small sample, many provinces/districts, random slopes, predictor measurement error, heteroskedastic residuals), with substantially larger repetition counts in prioritized cells. Consider rigorously validated degrees-of-freedom/cluster methods and appropriately designed parametric bootstrap (requires separate protocol). No post-hoc method/threshold changes.
2. Do not use automatic IPW to claim missingness correction. Record positivity, weight concentration, denominator, observed participation covariates, mechanism uncertainty, sensitivity envelopes separately from sampling uncertainty. Actual deployment requires secure, permissioned source/provenance and enrollment frame. None available here. MNAR cannot be resolved from these observed records alone.
3. Next operational research design: integrate a research-only reporting layer that refuses unjustified interval and efficacy claims; independently review student-level assessment eligibility, intervention exposure, delayed transfer/retention and suitable comparison group before genuine learner outcomes. No public deployment or real-world efficacy claims here.

## Raw evidence

robust_summary.json contains all aggregate data, status denominators, reproducibility metadata, raw group manifest and original full result hash. Seven compressed JSON artifacts preserve every per-fit/selection record including all 1,700 deletion statuses. Uncertainty unequal group split in two 50-record parts for transfer; each compressed and decompressed digest verified. Exact reconstructed full raw JSON SHA-256 2c0662a0d6552e7f3da51cf5dfbad1deba606612b2a974c87694cc980f2debaa. Reconstruct by removing raw_groups and full_result_sha256 from summary, append uncertainty_runs then selection_runs dictionaries in manifest order; decompress each entry (concatenate part lists in manifest order); serialize json.dumps(report,indent=2,allow_nan=False)+newline UTF-8. Byte-for-byte reconstruction verified. No original research or production code changed.
