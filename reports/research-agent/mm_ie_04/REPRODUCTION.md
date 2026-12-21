# Reproduction record

Python 3.12.16, NumPy 2.3.5.

Two complete executions with 500 repetitions per design/effect cell produced byte-identical aggregate JSON and all six raw JSONL files. SHA-256 verification also matched each cell's recorded digest.

Aggregate SHA-256: `4760723530bc07ac2a89bc73601ebcbc9ff5a53279209498fcf12fa7af55ca0c`

| Cell | Raw SHA-256 |
|---|---|
| balanced12_0.jsonl | `1070b04f0b25b321219b15d17ca24dc4c77c1f2ad25d9dc9cc5c28fbfa654874` |
| balanced12_1.jsonl | `4a11818aac28226435ac0487143b54ed021ed29664ecd0bbc919841a5da775bd` |
| unequal4_0.jsonl | `3a1a0829d9b2a8e85ba8440b56de1eb324966ec63b52161cb104f0e08e10ae8f` |
| unequal4_1.jsonl | `33a1e99e1d5090fc204ad7142fe7377a9e0b166fe478ecd8860abd8dcd21c43f` |
| large32_0.jsonl | `d4e5883aaaaba8ed098ca641fc2ffd7f702013b8722c06f6f79524ea11b40fff` |
| large32_1.jsonl | `06b6d212db6a8370b3450582aeeb5b596e5cb7d83a6bed5e42d48e181923da51` |

## Combined selected research tests

Executed using PYTHONPATH=.:../pytest-deps OPENBLAS_NUM_THREADS=1 OMP_NUM_THREADS=1 in the selected source checkout, with the B1-R2 accepted learner_store.py blob. Command arguments:

```bash
python -m pytest -q tests/test_hierarchical_regression.py tests/test_research_predictors.py tests/test_regression_evidence.py tests/test_regression_multivariable.py tests/test_operational_predictors.py tests/test_learner_predictor_source.py experiments/statistics-agent/sirv_03b_mp01/test_study.py experiments/statistics-agent/sirv_03b_joint01/test_audit.py experiments/statistics-agent/sirv_03b_cal01/test_calibration.py experiments/statistics-agent/sirv_03b_robust01/test_robust_study.py experiments/research-agent/mm_ie_01/test_evidence.py experiments/research-agent/mm_ie_02/test_mm_ie_calibration.py experiments/research-agent/mm_ie_03/test_mm_ie_randomization.py experiments/research-agent/mm_ie_03b/test_mm_ie_dr.py experiments/research-agent/mm_ie_04/test_mm_ie_measurement.py
```

113 passed, 1 warning. Full product regression remains a separate GitHub gate. No production authorization.
