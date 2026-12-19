# MOAP-01 — Open-source acceleration screening
Date: 2026-12-19. Preliminary upstream GitHub metadata audit, not legal/security clearance.
Preserve existing diagnosis, marking, teaching, mastery, evidence and completed research. No merge while production gates fail.

| Upstream repository | GitHub licence metadata | Last push (UTC date) | Disposition |
|---|---|---|---|
| statsmodels/statsmodels | BSD-3-Clause | 2026-12-19 | First priority: existing dependency; independent nested REML reference |
| scipy/scipy | BSD-3-Clause | 2026-12-19 | Retain existing dependency |
| scikit-learn/scikit-learn | BSD-3-Clause | 2026-12-19 | Retain; predictive validation later |
| lme4/lme4 | NOASSERTION | 2026-12-15 | R reference candidate; licence review |
| pymc-devs/pymc | NOASSERTION | 2026-12-18 | Bayesian candidate; licence review |
| bambinos/bambi | MIT | 2026-12-18 | Bayesian candidate; dependency review |
| arviz-devs/arviz | Apache-2.0 | 2026-12-14 | Bayesian diagnostics candidate |
| pykt-team/pykt-toolkit | MIT | 2026-10-18 | Offline knowledge tracing benchmark |
| bigdata-ustc/EduCDM | Apache-2.0 | 2024-10-25 | Research-only; maintenance review |
| bigdata-ustc/EduKTM | Apache-2.0 | 2024-01-02 | Research-only; maintenance review |
| philchalmers/mirt | Unresolved | 2026-12-19 | Psychometric reference; licence review |
| openedx/edx-platform | Redirect unresolved | Unknown | Defer LMS replacement |
| moodle/moodle | GPL-3.0 | 2026-12-15 | Separate LMS integration only after licence review |
| apache/superset | Apache-2.0 | 2026-12-19 | Dashboard candidate; tenant isolation required |
| metabase/metabase | NOASSERTION | 2026-12-19 | Defer pending licence review |
| duckdb/duckdb | MIT | 2026-12-18 | Priority analytical read-model candidate |
| pola-rs/polars | MIT | 2026-12-18 | Defer until measured need |
| apache/arrow | Apache-2.0 | 2026-12-18 | Interchange candidate |
| postgres/postgres | NOASSERTION | 2026-12-18 | Production storage candidate; no immediate migration |
| mlflow/mlflow | Apache-2.0 | 2026-12-19 | Experiment tracking candidate |
| iterative/dvc | Redirect unresolved | Unknown | Defer |
| great-expectations/great_expectations | Redirect unresolved | Unknown | Defer |
| quarto-dev/quarto-cli | NOASSERTION | 2026-12-18 | Report generation candidate |
| jupyter/jupyter | BSD-3-Clause | 2026-11-20 | Offline research candidate |
| unionai-oss/pandera | MIT | 2026-12-17 | Data contract validation candidate |
| riiid/ednet | Unresolved | 2020-10-21 | Dataset terms review; no ingestion |

Source: live GitHub repository metadata via GET /repos/{owner}/{repo}. All resolved repositories reported archived=false. Push dates are activity signals, not proof of maintenance or quality. Licence metadata is not a review of actual licence texts, release artefacts or transitive dependencies. NOASSERTION is not permission to copy. ASSISTments, OULAD, PISA and TIMSS dataset terms remain unaudited.

## Adoption order
1. Use already declared statsmodels, SciPy and scikit-learn rather than adding duplicate implementations. Compare fixed/random province nested models on synthetic fixtures; retain streaming estimator until numerical and scale gates pass.
2. Evaluate DuckDB read-only analytical projections and Pandera validation on synthetic data; no replacement of authoritative learner store.
3. Evaluate knowledge tracing separately from deterministic mathematical diagnosis; never silently replace mastery decisions.
4. Evaluate Superset, MLflow and reproducible reports after access-control and data provenance gates.
5. Review exact release licences, notices, dependency lock, vulnerability scans, scientific references, Windows compatibility and performance before deployment. Prefer dependencies over copied source.
6. External datasets require independent terms, privacy and population-fit review. No authentic learner claims from simulations or external benchmarks.

## Existing acceptance baseline
Windows run 50270159873: research 1069 passed, 10 failed, 26 xfailed; baseline 1059 passed, 10 failed, 26 xfailed. Same ten failing IDs; focused research 10/10. No production approval. No new dependencies or upstream source copied by this screening.
