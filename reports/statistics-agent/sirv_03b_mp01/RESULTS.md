# SIRV-03B-MP01 — exploratory synthetic validation results

**Status:** REPRODUCED_ANALYSIS / synthetic experimental result; review pending. No population, learner-efficacy, causal or deployment claims authorized. Date: 2026-12-20.

## Provenance and execution

Parent source: `458c9ffe1a28588ad99b893ba1246aac47399876` on research/sirv-03b. Protocol, study and independent tests are additive under experiments/statistics-agent/sirv_03b_mp01. Original model, data, tests, other branches and protected fixtures unchanged. Source snapshot assembled from exact branch files via GitHub; blob hashes compared against tree. Not a full checkout or Python 3.11 CI run.
The branch already contains a two-predictor recovery test (tests/test_regression_multivariable.py) and operational extraction tests (tests/test_operational_predictors.py and tests/test_learner_predictor_source.py), not reflected in the older six-test SIRV-03B release note. This study extends those tests to three predictors, including a classroom-level effect, repeated intervals, missingness and dense full-fit oracle checks.

Runtime: Python 3.12.16, NumPy 2.3.5, SciPy 1.17.0, pytest 9.2.0, Linux, BLAS/OMP single-threaded. The benchmark RSS code is Unix-specific (resource module); the experiments were not run on Windows. No clean editable package installation/pip check or full product regression was performed in this partial source snapshot. Existing warning is from the ambient anyio pytest plugin. A first expanded collection was blocked by missing snapshot imports; exact dependency files were retrieved, and the complete targeted test set then passed.

Commands from repo root (local scratch pytest dependency path was added to PYTHONPATH):

~~~bash
OPENBLAS_NUM_THREADS=1 OMP_NUM_THREADS=1 python -m pytest -q tests/test_hierarchical_regression.py tests/test_research_predictors.py tests/test_regression_evidence.py tests/test_regression_multivariable.py tests/test_operational_predictors.py tests/test_learner_predictor_source.py experiments/statistics-agent/sirv_03b_mp01/test_study.py
PYTHONPATH=. OPENBLAS_NUM_THREADS=1 OMP_NUM_THREADS=1 MKL_NUM_THREADS=1 python experiments/statistics-agent/sirv_03b_mp01/study.py --output simulation_results.json
PYTHONPATH=. OPENBLAS_NUM_THREADS=1 OMP_NUM_THREADS=1 MKL_NUM_THREADS=1 python experiments/statistics-agent/sirv_03b_mp01/study.py --benchmark --output benchmark_results.json
~~~

Original six-test baseline: 6 passed in 6.46s (one warning). Original 7290-row benchmark: slope 2.001437176774924 (true 2), interval [1.9783717722, 2.0245025814], no boundary. Runtime under Python tracemalloc: ingestion 2.268 s, fit 13.813 s, Python-traced peak 1,192,249 bytes. These timings are not comparable to untraced RSS execution.
New experiment tests: 8 passed in 5.04s. Expanded research suite with original 10 and new 8: **18 passed, 1 warning in 10.33s**. Dense full-fit coefficient, SE and likelihood agreement for both modes; exact/near-collinear and inadequate hierarchy rejection; scale and order invariance; synthetic reproducibility and failed-fit denominator accounting.

## Results — complete-data repeat fits

24 independent complete-data datasets; same draws fitted with fixed vs random province. Another 12 distinct datasets evaluated in four paired scenarios, giving 96 total fit attempts across 36 distinct DGP seeds, not 96 independent samples. All 96 fits returned conditional_reml_fit; boundary results retained.

| Mode | Coefficient | Truth | Mean estimate | Bias | RMSE | 95% hits | Mean interval width | Wilson 95% Monte Carlo interval for hit rate |
|---|---|---:|---:|---:|---:|---:|---:|---|
| fixed | prior | 2.00 | 2.0038 | +0.0038 | 0.0410 | 24/24 | 0.2552 | 86.2%–100.0% |
| fixed | practice | -1.25 | -1.2438 | +0.0062 | 0.0661 | 22/24 | 0.2551 | 74.2%–97.7% |
| fixed | context | 0.75 | 0.8008 | +0.0508 | 0.1642 | 23/24 | 0.6503 | 79.8%–99.3% |
| random | prior | 2.00 | 2.0036 | +0.0036 | 0.0409 | 24/24 | 0.2551 | 86.2%–100.0% |
| random | practice | -1.25 | -1.2436 | +0.0064 | 0.0663 | 22/24 | 0.2551 | 74.2%–97.7% |
| random | context | 0.75 | 0.8092 | +0.0592 | 0.1653 | 23/24 | 0.6449 | 79.8%–99.3% |

Complete-data boundary fits: fixed 7/24; random 11/24. A boundary means at least one fitted variance component below the implementation threshold, not proof that a real institutional level has no variability. Classroom-level context had larger RMSE and interval width than within-class learner predictors. Province modeled as random had more boundary fits in this small controlled design; this does not prove fixed province universally superior. A 24/24 hit rate still has Wilson Monte Carlo lower bound about 86%; these small runs cannot establish population interval calibration.

## Outcome missingness (12 paired datasets per scenario)

| Scenario | Included / generated | Zero-observed classrooms | Boundary fits | Paired mean slope difference prior | practice | context |
|---|---:|---:|---:|---:|---:|---:|
| complete | 7,294/7,294 (100.0%) | 0 | 1/12 | — | — | — |
| MCAR | 5,128/7,294 (70.3%) | 0 | 2/12 | +0.0090 | -0.0067 | -0.0351 |
| MAR | 5,020/7,294 (68.8%) | 1 | 1/12 | +0.0067 | -0.0015 | -0.0226 |
| MNAR | 4,665/7,294 (64.0%) | 30 | 2/12 | -0.0217 | +0.0132 | +0.0075 |

Mean outcome shift (unweighted mean of each synthetic dataset's observed-minus-generated mean): MCAR -0.034; MAR +0.404; MNAR +1.062. MNAR depends on outcome residual conditional on predictors, not raw outcome alone; it need not strongly bias slopes under this particular DGP, and little observed slope shift is not evidence that real MNAR is ignorable. The lost classrooms and outcome shift show why selection must be audited. Missing-predictor and joint predictor/outcome patterns were not tested in this experiment. No empirical student effect is implied.

## Larger process benchmark

9,720 synthetic learners; 243 classrooms; three predictors; fixed province mode; one independent synthetic draw.
Ingestion 0.345 s; fit 1.677 s; process peak RSS 87,715,840 bytes (83.65 MiB), includes interpreter/imports, generated arrays and allocations. Boundary: False. Simulation total elapsed 74.96s and peak RSS 83,234,816 bytes on this run. Single-machine measurements, completed while other scratch tests were running; no throughput or capacity guarantee.

| Coefficient | True | Fit | Plug-in 95% interval |
|---|---:|---:|---|
| prior | 2 | 1.999461 | [1.969113, 2.029808] |
| practice | -1.25 | -1.248336 | [-1.278337, -1.218335] |
| context | 0.75 | 0.752805 | [0.599274, 0.906336] |

## Research limitations / next gate

- No real learner data or causal/population claims; effects are purely injected numerical values, including the negative synthetic practice coefficient.
- Existing export code records exclusion categories in sequential order: regression_evidence.analyze_regression_export returns for missing predictors before checking missing outcome; extract_historical_predictors excludes missing outcome before extracting predictors. These counts are mutually sequential, not a joint missingness map. A complete denominator-preserving audit needs joint patterns, membership coverage by origin/time and separate evidence for truly observed zero versus missing history. Keep current source read-only pending review.
- The current historical membership table joins by learner ID with no explicit origin column; ambiguity is excluded when multiple memberships match, but source-origin attestation and origin separation need verification before real records are used. Existing learner attempt extraction correctly filters matching origin and strictly older timestamps in the tested synthetic contract. Do not generalise a synthetic schema test to production data.
- Stress-test missing institutional tiers, severe imbalance, measurement error, random slopes, stronger MNAR mechanisms (raw outcome and outcome-by-predictor interactions), precise interval calibration using many more independent seeds and proper variance-estimation uncertainty. Further research must be preregistered and independently reviewed; no estimator/threshold changes authorised by this slice.
- Re-run new experiment checks in a full installed checkout and inspect actual branch CI/full regression before any adoption. No protected fixture comparison claimed here. Linux RSS path only.

## Raw reproducibility artifacts

All 96 per-fit records, fit statuses, coefficients/intervals, variance estimates, selection counts and timings are in simulation_results.json.gz. The raw decompressed JSON SHA-256: `f736bdca9b82e36375710a0a028d8984822133a26a0c97d8dd3c1b5745308b6b`. simulation_summary.json includes metadata, scenario aggregates and paired differences; benchmark_results.json contains individual benchmark output. The study creates new output files exclusively, preserving earlier evidence.
