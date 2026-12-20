# MM-PI-01 — committed prototype test evidence

Source commit: 3b67460399108c7c9e476db0aee289548414337b
Date: 2026-12-20

All four files were retrieved from GitHub by the exact source commit SHA into an isolated local directory and compared byte-for-byte with the supplied originals. This was not a full repository checkout or a CI run.

SHA-256:
- presentation_evidence.py: 2c794eb6f3b3abbe74c3591fa775215fc3c6e02b5ee3fa1d6f50d5045adc2562
- test_presentation_evidence.py: be13900d4ef7e17d4bf3010ef98a83d64a55c817451b37ac7091561454979591
- audit_presentation.py: 51d97d63a64ad38d65fcf65234bdb62ec3cdbc28c6ba8a82efc594d8ac926be6
- test_inventory.py: 9e72ee9351eb0b4554a6c03c107de329c4d1c7e1cfba2fb92865aa83c827ab35

Command (in isolated folder containing fetched commit files, pytest installed in separate scratch dependency path):
```
PYTHONPATH=../pytest-deps python -m pytest -q test_presentation_evidence.py
```

Exit 0. Output:
```
..................                                                       [100%]
=============================== warnings summary ===============================
../../../../opt/codex/runtimes/codex-primary-runtime/dependencies/python/lib/python3.12/site-packages/anyio/pytest_plugin.py:14
  /opt/codex/runtimes/codex-primary-runtime/dependencies/python/lib/python3.12/site-packages/anyio/pytest_plugin.py:14: PytestRemovedIn10Warning: _pytest.python.CallSpec2 has been renamed to CallSpec.
  The CallSpec2 alias will be removed in pytest 10.
  Update imports to use CallSpec instead.
  See https://docs.pytest.org/en/stable/deprecations.html#callspec2-renamed
    from _pytest.python import CallSpec2

-- Docs: https://docs.pytest.org/en/stable/how-to/capture-warnings.html
18 passed, 1 warning in 0.03s
Python 3.12.16
pytest 9.2.0
```

No full regression, correction of the partial catalogue match, or Tanaka integration was performed. Next: rerun from real branch checkout, reconcile precision/currency and context before integration, then end-to-end tests and protected fixture comparison. The 194 missing explicit presentation predicates remain 194.


## Static inventory replay
Fetched the original catalogue and presentation_matcher.py from the same exact source commit into an isolated snapshot with their repository-relative paths. Ran the committed inventory test and audit against that snapshot:
```
METHODMARKER_ROOT=../inventory_snapshot python -m unittest -v test_inventory
test_catalogue_preserved (test_inventory.InventoryTests.test_catalogue_preserved) ... ok
Ran 1 test in 0.018s
OK
{'count': 210, 'unique': 210, 'wired': 16, 'missing': 194, 'extra': 1}
['PR_SURD_NO_REJECT_LINE']
```
This is a static inventory replay, not proof that any rule fires in a learner session. No catalogue or matcher files modified.
