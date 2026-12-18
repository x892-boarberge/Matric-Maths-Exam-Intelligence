# SIRV-03B synthetic research release candidate

Verified source commit: b73eece9bb910edfc78d3c83d943986a1783880f.
GitHub Actions run 50234190292: six tests passed in 1.34 seconds; pip check clean.
7290 synthetic observations, 243 classrooms: ingestion 0.759 s, full fit 4.174 s,
Python-traced peak 1208442 bytes (not process RSS). True slope 2; estimated
2.001437, conditional normal interval [1.978372, 2.024503]. No boundary.

## Installation and verification
Use Python 3.11 in an isolated environment:
```
python -m pip install -e .
python -m pip check
python -m pytest -q tests/test_hierarchical_regression.py tests/test_research_predictors.py tests/test_regression_evidence.py
python -m scripts.benchmark_hierarchical_regression
```
Use export_synthetic_records from src.tutor.regression_export with a new
SQLite path and synthetic records conforming to tests/test_regression_evidence.py.
Use analyze_regression_export from src.tutor.regression_evidence with that path,
assessment identity, predictor names and origin="synthetic". Fixed province
effects are primary; random province effects are complementary.
Never use an operational learner database as an export destination.
Recovery: retain the original database, discard a failed synthetic export,
and recreate at a new path. Do not merge into production on this evidence alone.

## Acceptance limits
Synthetic export-to-fit pipeline and dependency installation verified.
Dense likelihood and coefficient oracle checks passed for both province modes.
Full optimization recovery demonstrated for fixed province with one predictor.
Outstanding: operational predictor extraction and historical membership validation,
multiple-predictor full-fit recovery, uncertainty calibration, large-scale
performance and process RSS, stronger identifiability and numerical stress tests,
complete missingness audit, versioned execution manifest, broader regression
verification. No population or causal claims authorized. Existing SIRV-01D
experiments not repeated. This is not unrestricted production certification.
