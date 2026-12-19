# Protected marking and diagnosis source audit

Scope: all tracked paths, including src/**, scripts/**, tests/**, exam/content assets, configuration, packaging and workflows. Inspect all modifications to existing files, not just names containing mark or diagnos. Added modules are separately enumerated. Endpoint comparison is not a runtime or intermediate-commit proof.

## 533ca18eb1842b0fa2090a1eff4499706891fd4d ... 918dd3c3782223a03afeef3d8cc711a65e1472bb
Commits: 93; changed paths returned: 75.

- added: .github/workflows/moap-matched.yml
- added: .github/workflows/moap-named-tests.yml
- added: .github/workflows/moap-phase-b.yml
- added: .github/workflows/moap.yml
- added: .github/workflows/sirv-03b.yml
- added: deploy/moap-superset/README.md
- added: deploy/moap-superset/superset_config.py
- added: docs/research-governance/MOAP-01.md
- added: docs/research-governance/MOAP-ACCEPTANCE.md
- added: docs/research-governance/MOAP-DASHBOARDS.md
- added: docs/research-governance/OPERATIONAL_EXTRACTION.md
- added: docs/research-governance/SIRV-03B.md
- added: docs/research-governance/moap-report.qmd
- modified: pyproject.toml
- added: requirements-analytics.txt
- added: requirements-moap-education.txt
- added: requirements-moap-research.txt
- modified: requirements.txt
- added: results/moap_matched_phase_a_2026-12-19.json
- added: results/moap_matched_phase_a_2026-12-19_attempt.json
- added: results/moap_phase_a_50478301872.log
- added: results/moap_phase_a_integrity.md
- added: results/moap_phase_a_note.md
- added: results/moap_phase_a_tests.log
- added: results/moap_phase_b.json
- added: results/moap_phase_b_50480281822.log
- added: results/moap_phase_b_blob_integrity.md
- added: results/moap_phase_b_integrity.md
- added: results/moap_phase_b_note.md
- added: results/moap_phase_b_paired.md
- added: results/moap_phase_b_tests.log
- added: results/phase_b_named_50480841400.log
- added: results/phase_b_named_50480841400.xml
- added: results/phase_c_research_50480841313.log
- added: scripts/benchmark_hierarchical_regression.py
- added: scripts/render_moap_report.py
- added: scripts/run_moap_export.py
- added: scripts/run_moap_matched.py
- added: scripts/run_moap_phase_b.py
- added: src/tutor/analytics_projection.py
- added: src/tutor/hierarchical_regression.py
- added: src/tutor/historical_regression_export.py
- added: src/tutor/knowledge_baseline.py
- added: src/tutor/learner_predictor_source.py
- added: src/tutor/moap_bayesian.py
- added: src/tutor/moap_calibration.py
- added: src/tutor/moap_comparison.py
- added: src/tutor/moap_dashboard.py
- added: src/tutor/moap_dkt.py
- added: src/tutor/moap_export_reader.py
- added: src/tutor/moap_history.py
- added: src/tutor/moap_interchange.py
- added: src/tutor/moap_irt.py
- added: src/tutor/moap_irt_report.py
- added: src/tutor/moap_matched.py
- added: src/tutor/moap_pipeline.py
- added: src/tutor/moap_tracking.py
- added: src/tutor/operational_predictors.py
- added: src/tutor/regression_evidence.py
- added: src/tutor/regression_export.py
- added: src/tutor/research_predictors.py
- added: tests/test_analytics_projection.py
- added: tests/test_hierarchical_regression.py
- added: tests/test_knowledge_baseline.py
- added: tests/test_learner_predictor_source.py
- added: tests/test_moap_calibration.py
- added: tests/test_moap_calibration_partition.py
- added: tests/test_moap_export_reader.py
- added: tests/test_moap_history.py
- added: tests/test_moap_matched.py
- added: tests/test_moap_statsmodels_reference.py
- added: tests/test_operational_predictors.py
- added: tests/test_regression_evidence.py
- added: tests/test_regression_multivariable.py
- added: tests/test_research_predictors.py

Existing-file patches:

### pyproject.toml
```diff
@@ -12,6 +12,7 @@ dependencies = [
     "pandas>=2.0",
     "matplotlib>=3.8",
     "scipy>=1.11",
+    "statsmodels>=0.14,<0.15",
     "scikit-learn>=1.4",
     "pdfplumber>=0.11",
     "pytest>=8.0",
```

### requirements.txt
```diff
@@ -7,3 +7,4 @@ pdfplumber>=0.11
 pytest>=8.0
 sympy>=1.12
 cryptography>=43
+statsmodels>=0.14,<0.15
```

## 757308ad6d97fa704c613ef2b964df07e172ae25 ... 918dd3c3782223a03afeef3d8cc711a65e1472bb
Commits: 19; changed paths returned: 19.

- added: .github/workflows/moap-named-tests.yml
- added: .github/workflows/moap-phase-b.yml
- modified: .github/workflows/sirv-03b.yml
- modified: docs/research-governance/MOAP-ACCEPTANCE.md
- modified: requirements-analytics.txt
- added: results/moap_phase_a_integrity.md
- added: results/moap_phase_b.json
- added: results/moap_phase_b_50480281822.log
- added: results/moap_phase_b_blob_integrity.md
- added: results/moap_phase_b_integrity.md
- added: results/moap_phase_b_note.md
- added: results/moap_phase_b_paired.md
- added: results/moap_phase_b_tests.log
- added: results/phase_b_named_50480841400.log
- added: results/phase_b_named_50480841400.xml
- added: results/phase_c_research_50480841313.log
- added: scripts/run_moap_phase_b.py
- modified: src/tutor/moap_matched.py
- added: tests/test_moap_calibration_partition.py

Existing-file patches:

### .github/workflows/sirv-03b.yml
```diff
@@ -16,8 +16,10 @@ jobs:
       - uses: actions/setup-python@v5
         with:
           python-version: '3.11'
-      - run: python -m pip install -e .
-      - run: python -m pip install 'PyMuPDF>=1.24,<2'
+      - run: Copy-Item requirements-analytics.txt analytics-ci.txt
+      - run: python -m pip install -e . -r analytics-ci.txt statsmodels==0.14.6 PyMuPDF==1.28.2
+      - run: python -m pip check
+      - run: python -m pip freeze --all
       - name: Restore official exam page assets
         run: python scripts/restore_exam_page_assets.py --years 2024 2025
       - run: python -m pip check
@@ -45,8 +47,15 @@ jobs:
       - uses: actions/setup-python@v5
         with:
           python-version: '3.11'
-      - run: python -m pip install -e . 'statsmodels>=0.14,<0.15'
-      - run: python -m pip install 'PyMuPDF>=1.24,<2'
+      - uses: actions/checkout@v4
+        with:
+          ref: ${{ github.sha }}
+          path: ci-requirements
+      - run: Copy-Item ci-requirements/requirements-analytics.txt analytics-ci.txt
+      - run: Remove-Item -Recurse -Force ci-requirements
+      - run: python -m pip install -e . -r analytics-ci.txt statsmodels==0.14.6 PyMuPDF==1.28.2
+      - run: python -m pip check
+      - run: python -m pip freeze --all
       - name: Restore official exam page assets
         run: python scripts/restore_exam_page_assets.py --years 2024 2025
       - name: Baseline regression suite
```

### docs/research-governance/MOAP-ACCEPTANCE.md
```diff
@@ -6,3 +6,21 @@ All gates are mandatory; this document does not certify passage.
 - Protected regression: all existing failures resolved, no new failures, mathematical marking and diagnosis unchanged.
 - Scientific validation: convergence, calibration, missingness, sensitivity, provenance and independent review. Synthetic evidence does not authorize population claims.
 - Production merge requires explicit acceptance after evidence review.
+
+## Phase C interim register — 2026-12-19
+
+| Gate | Status | Evidence |
+|---|---|---|
+| Matched synthetic benchmark | Pass (pipeline only) | results/moap_phase_b.json; results/moap_phase_b_paired.md |
+| Artifact integrity | Closed | results/moap_phase_b_blob_integrity.md; Git blob identity supersedes requested field diff |
+| Dependency environments | Not assessed in full | Phase B pinned install; hash locks, license/security review outstanding |
+| Dashboard | Not assessed | No deployment authorized |
+| Protected regression overall | Fail | Existing debt; original criterion unchanged |
+| Pre-existing unresolved failures | Fail | Run 50270159873: baseline and research each 10 failures, 26 xfailed; predates Phase B |
+| New failures introduced by Phase B | Not assessed | Compare exact failure IDs and dependency versions from jobs 155762350503 and 155762350722, run 50480841313; isolate Phase B range if differences appear |
+| Marking unchanged | Not assessed | Audit changed paths and transitive marking dependencies against pinned baseline 533ca18eb1842b0fa2090a1eff4499706891fd4d; inspect protected fixture test outcomes; unchanged source alone does not establish unchanged behavior if dependencies differ |
+| Diagnosis unchanged | Not assessed | Same commit-range audit and protected diagnosis fixture outcomes |
+| Scientific validation | Not assessed in full | Synthetic results only |
+| Production merge | Fail (not authorized) | Explicit acceptance required |
+
+Named test evidence pending run 50480841400. Governance decision required: fix carried-in failures, explicitly amend gate, or explicitly authorize documented exception. No amendment or exception is granted by this register. Recommend fixing failures; no production merge.
```

### requirements-analytics.txt
```diff
@@ -1,2 +1,12 @@
-duckdb>=1.2,<2
-pandera[pandas]>=0.24,<0.30
+duckdb==1.5.6
+pandera[pandas]==0.29.0
+annotated-types==0.8.0
+mypy-extensions==1.2.0
+pydantic==2.14.4
+pydantic-core==2.50.5
+typeguard==4.7.0
+typing-inspection==0.4.5
+typing_extensions==4.16.0
+typing_inspect==0.9.0
+numpy==2.4.6
+pandas==3.1.2
```

### src/tutor/moap_matched.py
```diff
@@ -30,12 +30,30 @@ def partitions(events, cutoff):
         raise ValueError("Both classes required")
     return train,test,len(future)
 
-def benchmark(events, cutoff, *, epochs=10, seed=42, max_cells=1000000):
+def calibration_partitions(events, cutoff, test_start):
+    train, calibration, _ = partitions(events, cutoff)
+    cutoff, test_start = pd.Timestamp(cutoff), pd.Timestamp(test_start)
+    if test_start.tzinfo is None or test_start <= cutoff:
+        raise ValueError("Invalid calibration boundary")
+    calibration = calibration[calibration.timestamp < test_start]
+    # Remove calibration responses before computing any test history.
+    times = pd.to_datetime(events.timestamp, utc=True)
+    frozen = events[(times < cutoff) | (times >= test_start)]
+    _, test, future_n = partitions(frozen, cutoff)
+    if calibration.correct.nunique() != 2:
+        raise ValueError("Both calibration classes required")
+    return train, calibration, test, future_n
+
+def benchmark(events, cutoff, *, test_start=None, epochs=10, seed=42, max_cells=1000000):
     import torch
     from pykt.models.dkt import DKT
     from EduCDM import EMIRT
     from EduCDM.IRT.irt import irt3pl
-    train,test,future_n=partitions(events,cutoff)
+    calibration=None
+    if test_start is None:
+        train,test,future_n=partitions(events,cutoff)
+    else:
+        train,calibration,test,future_n=calibration_partitions(events,cutoff,test_start)
     users={v:i for i,v in enumerate(sorted(train.learner_id.unique()))}
     items={v:i for i,v in enumerate(sorted(train.item_id.unique()))}
     skills={v:i for i,v in enumerate(sorted(train.skill_id.unique()))}
@@ -76,10 +94,13 @@ def benchmark(events, cutoff, *, epochs=10, seed=42, max_cells=1000000):
             q,y=sequences[row.learner_id]
             dp.append(float(dkt(q[None,:],y[None,:])[0,-1,skills[row.skill_id]]))
     predictions={"constant":np.full(len(test),train.correct.mean()),"logistic":logistic.predict_proba(test[FEATURES])[:,1],"dkt":dp,"irt":[ip[users[r.learner_id],items[r.item_id]] for r in test.itertuples()]}
+    if calibration is not None:
+        calibrator=LogisticRegression(max_iter=1000).fit(logistic.decision_function(calibration[FEATURES]).reshape(-1,1),calibration.correct)
+        predictions["calibrated_logistic"]=calibrator.predict_proba(logistic.decision_function(test[FEATURES]).reshape(-1,1))[:,1]
     metrics={}
     for name,p in predictions.items():
         p=np.asarray(p)
         if not np.isfinite(p).all() or ((p<0)|(p>1)).any():
             raise ValueError("Invalid probabilities: "+name)
-        metrics[name]={"brier":float(brier_score_loss(test.correct,p)),"log_loss":float(log_loss(test.correct,p,labels=[0,1]))}
-    return {"origin":"synthetic","train_n":len(train),"test_n":len(test),"excluded_future_n":future_n-len(test),"seed":seed,"models":metrics,"population_claim_authorized":False,"mastery_decision_authorized":False}
+        metrics[name]={"test_n":len(test),"excluded_n":future_n-len(test),"brier":float(brier_score_loss(test.correct,p)),"log_loss":float(log_loss(test.correct,p,labels=[0,1]))}
+    return {"origin":"synthetic","train_n":len(train),"calibration_n":0 if calibration is None else len(calibration),"test_n":len(test),"excluded_future_n":future_n-len(test),"seed":seed,"models":metrics,"population_claim_authorized":False,"mastery_decision_authorized":False}
```

Finding: no existing marking, diagnosis, CLI, content or protected fixture source file changed at either endpoint. Packaging changes and new research modules remain potential indirect influences; runtime equivalence is NOT assessed. Phase B range starts at the last Phase A evidence commit. Compare shared protected fixture IDs and outcomes in corrected run 50481466655, with dependency inventories; distinguish added research tests. No claim of unchanged behavior until that comparison. Existing failures remain unresolved.

Unchanged means research-tip equals baseline, not never-touched.

Statsmodels scan at 918dd3c: no direct references in math_grader, step_grader, answer_matcher, diagnosis, llm_diagnoser, mastery_policy, tutor_engine, dbe_diagnostic_evidence, diagnosis_battery_algebra, diagnosis_battery_other, diagnosis_battery_trig, write _diagnosis or step_schemes; not observed in these direct call-path modules, but full transitive/dynamic call-path absence is not established; fixture comparison remains load-bearing.

Repository-wide search for statsmodels under src returned zero indexed results, but direct pinned-ref inspection of src/tutor/historical_research_store.py returned: ["    Optional statsmodels dependency. No fixed-effect causal claims. Reject","    import statsmodels.formula.api as smf","    from statsmodels.tools.sm_exceptions import ConvergenceWarning"]. Therefore indexed search is not reliable as a branch-wide grep; no claim of zero static references across src. The literal tracked filename is `src/tutor/write _diagnosis.py` (space before underscore), confirmed by the pinned Git tree; it is not `writer_diagnosis.py`. Preserve the actual path in the audit.

## Completed checkout-based scan
Run 50482652695, job 155767870489, success; raw log results/phase_c_job_155767870489.log (commit a7d75b33de224c2c083781fa17aec09c59a7596b). Exact checkout 918dd3c3782223a03afeef3d8cc711a65e1472bb.

Full statsmodels reference list:
```
src/tutor/historical_research_store.py:49:    Optional statsmodels dependency. No fixed-effect causal claims. Reject
src/tutor/historical_research_store.py:54:    import statsmodels.formula.api as smf
src/tutor/historical_research_store.py:84:    from statsmodels.tools.sm_exceptions import ConvergenceWarning
src/tutor/research_inference.py:4:from statsmodels.genmod.bayes_mixed_glm import BinomialBayesMixedGLM
```

Static verdict: not reachable from protected modules (historical_research_store and research_inference absent from all 13 traversals). reml_calibration imports historical_research_store but is not reached. No parse errors. Dynamic imports and implicit package initialization are not fully modeled.

The tracked filename `src/tutor/write _diagnosis.py` contains a space and cannot be imported using ordinary dotted import syntax. Literal grep in src/scripts/tests found only inventory_data.ipynb:38228 listing the filename, not a loader. No static path from other protected roots; no loading mechanism identified, not referenced in scanned executable sources by literal name. Dynamic constructed paths cannot be excluded.

```
PARSE ERRORS []
ROOT math_grader REACHABLE MODULES ['src.tutor.math_grader']
ROOT step_grader REACHABLE MODULES ['src.tutor.question_loader', 'src.tutor.schemas', 'src.tutor.step_grader']
ROOT answer_matcher REACHABLE MODULES ['src.tutor.answer_matcher']
ROOT diagnosis REACHABLE MODULES ['src.tutor.answer_matcher', 'src.tutor.diagnosis', 'src.tutor.llm_diagnoser', 'src.tutor.math_grader', 'src.tutor.schemas']
ROOT llm_diagnoser REACHABLE MODULES ['src.tutor.llm_diagnoser']
ROOT mastery_policy REACHABLE MODULES ['src.tutor.mastery_policy']
ROOT tutor_engine REACHABLE MODULES ['src.tutor.analogue_generators', 'src.tutor.analogue_library', 'src.tutor.answer_matcher', 'src.tutor.diagnosis', 'src.tutor.disengagement', 'src.tutor.event_log', 'src.tutor.hint_policy', 'src.tutor.intervention_selector', 'src.tutor.llm_config', 'src.tutor.llm_diagnoser', 'src.tutor.llm_gate', 'src.tutor.llm_phraser', 'src.tutor.math_grader', 'src.tutor.meta_library', 'src.tutor.meta_prompt', 'src.tutor.meta_renderer', 'src.tutor.misconception_hints', 'src.tutor.n08_loader', 'src.tutor.salt_check', 'src.tutor.schemas', 'src.tutor.tutor_engine']
ROOT dbe_diagnostic_evidence REACHABLE MODULES ['src.tutor.dbe_diagnostic_evidence']
ROOT diagnosis_battery_algebra REACHABLE MODULES ['src.tutor.diagnosis_battery_algebra']
ROOT diagnosis_battery_other REACHABLE MODULES ['src.tutor.diagnosis_battery_other']
ROOT diagnosis_battery_trig REACHABLE MODULES ['src.tutor.diagnosis_battery_trig']
ROOT write _diagnosis REACHABLE MODULES ['src.tutor.write _diagnosis']
ROOT step_schemes REACHABLE MODULES ['src.tutor.step_schemes']
```

`write _diagnosis.py` has no identified loading mechanism and is likely inactive in the protected runtime path; not removed pending authorization.
