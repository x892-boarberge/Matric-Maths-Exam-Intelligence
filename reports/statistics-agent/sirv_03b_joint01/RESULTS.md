# SIRV-03B-JOINT01 — joint missingness and historical membership audit

**Synthetic research result, independent review pending.** 2026-12-20. Parent 6bf7174b154a9f88c609570be36ede4f97f85a2a. No mathematical marking, tutor code, data, schemas, original tests or estimator modified. Research paths only. No real learner data, claim of actual missingness rates, population inference or production authorization.

## Reproduction and evidence

A source snapshot was fetched from the pinned GitHub tree; 32 existing source, test, prior experiment and governance files matched their Git blob SHAs (zero differences). Not a complete checkout. Linux Python 3.12.16, NumPy 2.3.5, SciPy 1.17.0, pytest 9.2.0. Ambient pytest plugin produces one deprecation warning. The existing research workflow on parent commit 6bf7174b154a9f88c609570be36ede4f97f85a2a (run 50664630277) confirmed successful Windows installation/pip check, original focused suite and original benchmark steps; its full regression and baseline jobs were still running at inspection. That workflow does not explicitly collect new experiments in the additive research directory.

Commands from repository root (local scratch pytest dependency also on PYTHONPATH):

```bash
PYTHONPATH=. python experiments/statistics-agent/sirv_03b_joint01/fixture.py --output joint_audit_results.json
OPENBLAS_NUM_THREADS=1 OMP_NUM_THREADS=1 python -m pytest -q tests/test_hierarchical_regression.py tests/test_research_predictors.py tests/test_regression_evidence.py tests/test_regression_multivariable.py tests/test_operational_predictors.py tests/test_learner_predictor_source.py experiments/statistics-agent/sirv_03b_mp01/test_study.py experiments/statistics-agent/sirv_03b_joint01/test_audit.py
```

Result: **32 passed, 1 warning in 11.00s**. Composition: original research 10, previous multi-predictor 8, new joint audit 14. Intermediate run of 29 passed (11 new tests before three additional malformed/mixed-origin checks); final 32 is the relevant result. The new checks independently test joint accounting, historical transfer at midnight across offset representations, invalid dates/paths, origin/availability/provenance ambiguity, observed-zero semantics, latest NULL, cutoff exclusion, source mismatch, synthetic-only database rejection, and non-mutating audits including malformed values. No full product regression or protected fixture comparison was executed locally.

JSON evidence: joint_audit_results.json. Both fresh SQLite inputs were read-only and byte-identical before/after; the SHA-256 digests are in the evidence. SQLite files were generated in temporary folders and discarded. No real identifiers or paths exported.

## 1. Denominator waterfall — deliberately adverse historical fixture

| Stage | Count | Definition |
|---|---:|---|
| Assessment rows | 21 | Includes two rows for one duplicate learner |
| Unique learner IDs | 20 | Candidate unit, rather than treating duplicated rows as independent |
| Duplicate identity excluded | 1 | Two rows, one identity |
| Ineligible assessment excluded | 1 | Assisted |
| Eligible unique learners | 18 | Denominator for each independent marginal and joint pattern |
| Complete numerical values | 12 | Outcome and both predictors observed, including true zero |
| Complete + temporally unique membership | 8 | One active valid province/district/school/classroom path at cutoff |
| Complete + proposed synthetic provenance attestation | 4 | Matching same-origin, available-before-cutoff interval/path/source |

These fixtures were constructed to exercise bad cases: 4/18 is emphatically NOT MethodMarker's real data coverage. Path-complete and attested-complete are nested among numerically complete cases. All 15 distinct joint patterns sum to 18; every marginal sums to 18. Complete numerical data do not automatically justify a classroom-level analysis.

## 2. Missingness and eligibility are independent dimensions

| Dimension | Observed (including zero) | Missing | Invalid/ambiguous |
|---|---:|---:|---:|
| Assessment outcome | 16 | 2 | 0 |
| Prior predictor | 13 | 4 | 1 ambiguous latest |
| Practice predictor | 17 | 1 | 0 |

One eligible learner has a missing outcome, both predictors absent and no membership at all. The audit preserves that joint pattern instead of counting only the first applicable exclusion. The new controlled comparison uses four existing-export synthetic learners: historical extraction excludes two missing-outcome rows before inspecting their membership/predictors; the audit separately identifies two missing prior predictors, one missing practice predictor and one missing membership. The old reason categories are valid sequential exclusions, but insufficient as joint missingness diagnostics.

A numerical zero is not missing. All three outcome/predictor values of the dedicated zero fixture remain observed_zero. A newer NULL is not replaced by an older observed value. Same-instant or later predictors do not enter the model's pre-outcome evidence; duplicate latest timestamps trigger ambiguity instead of arbitrary selection.

Direct v1 JSON export: seven rows, six unique IDs, four eligible, two numerically complete and with supplied paths, zero historically attested. A supplied path is not proof of historical membership.

## 3. Historical memberships: temporal validity versus evidence provenance

Among 18 eligible synthetic learners:
- 13 have exactly one valid temporal path;
- two have no recorded membership; two have memberships but none active at the outcome instant;
- one has overlapping memberships.

Of the 13 temporally unique matches, nine have a matching and timely synthetic source attestation. Four fail distinct provenance checks: same-origin attestation missing, late attestation, mismatched path, ambiguous attestation. Nine attested paths is a marginal count (regardless of numerical missingness); only four records have both complete numerical data and attestation.

The legacy research_membership schema has no origin or source ID. Temporal uniqueness is not source authentication. The independent audit accepts an explicitly supplied synthetic attestation sidecar, compares normalized interval boundaries and exact hierarchy, and requires origin, source ID and availability strictly before cutoff. It does not claim to authenticate the underlying registry. No migration proposed as already approved; production attestation requires trustworthy data capture, origin-scoped identity, source verification, and review of the intended time-availability policy. Real retrospective descriptive research might legitimately use later verified historical records under a distinct protocol; this study intentionally uses a strict prospective policy.

## 4. Next research gate

- Validate a genuinely versioned origin-scoped membership design and evidence provenance in a separate approved synthetic study. Do not alter historical or live stores on this result.
- Pre-register larger uncertainty calibration and adversarial outcome/predictor missingness mechanisms, with precision goals, identifiability and failed-fit accounting; joint pattern audit is descriptive, not correction for selection bias.
- Test sampling frame/enrollment denominator (unrecorded learners invisible to these export-level counts), authentic record capture and consent/approval only with explicit owner authorization and suitable data.
- Existing source cannot recover SQLite integer/bool provenance after column affinity converts values; ensure input contracts before storage, validate types and ranges at collection. This prototype marks malformed numeric text invalid, distinguishes explicit 0 and NULL, but does NOT certify external attestations, record coverage, real learner identity, or validity of the underlying score.
- Current scope is one assessment and one synthetic origin; it refuses mixed assessment/predictor origin files, uses aggregate outputs, and does not model repeated assessments or cross-year institutional migration beyond temporal membership tests. No real-world prevalence claim, causal estimate, deployment or merge authorization.

Review owner should decide whether a joint audit is adopted as a research prerequisite; core code remains unchanged.
