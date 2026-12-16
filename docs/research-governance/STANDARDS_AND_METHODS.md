# MethodMarker Research & Analysis Standard — v2 (proposal for adoption)

**Status:** Foundation approved for safe installation; **not** a claim that existing analyses are compliant or verified. Historical mathematics content and S7-H remain protected; scientists inspect and report without changing production tutor logic.

## Evidence hierarchy
1. **SOURCE_VERIFIED:** official exact question/memo and its question/session/page identity, corrected by a documented independent check; not a model guess.
2. **REPRODUCED_ANALYSIS:** same result recomputed from versioned input and code with declared denominator and reproducible configuration.
3. **HYPOTHESIS:** plausible explanatory claim not established causally (e.g., why a topic's outcomes are low).
4. **PREDICTION:** estimated future event or learner outcome, labelled with uncertainty, training cutoff and evaluated on held-out data.
5. **EXPERIMENTAL_RESULT:** intervention outcome from documented study design, measurement and appropriately assessed validity.
6. **NOT_VERIFIED / CONTESTED:** insufficient, conflicting, incomplete, ambiguous or low-quality evidence.

## Standards mapping (adapt appropriately)
| Application | External framework | Required internal practice | What the reference does NOT prove |
|---|---|---|---|
| Assessment design and mastery claims | AERA/APA/NCME *Standards for Educational and Psychological Testing* (2014) | Explicit intended use, construct map, valid items, scoring evidence, reliability/precision, fairness and consequences; distinguish drill success from mastery | That MethodMarker's mastery threshold or tests are already valid |
| DBE observational analysis | STROBE observational reporting guidelines (an adaptation from observational health research) | Observation unit (year/paper/question/subquestion), source coverage, missingness, bias, confounders, denominators and alternate explanations | Causal effect of instruction or nationally representative misconceptions |
| Examiner forecasting / mastery predictions | TRIPOD+AI (clinical prediction reporting, adapted), time-series model evaluation | Exact training cutoffs, temporal group holdout, simple baselines, drift/leakage, calibration, prediction interval, subgroup error, model card | That clinical-specific checklist is mandatory or automatically fits exam prediction |
| Real-world intervention research | US IES What Works Clearinghouse v5 guidance (and relevant randomised trial guidelines when applicable) | Comparator, pre-specified outcomes, eligibility, unit of assignment, attrition, intervention fidelity, bias, effect size and uncertainty | That uncontrolled before/after improvement establishes causality |
| Systematic literature synthesis | PRISMA 2020 when truly conducting a systematic review | Search protocol, inclusion/exclusion criteria, screening and exclusions, source tracking, synthesis limitations | That a small convenience selection is systematic |
| AI governance, child-facing apps | NIST AI RMF Govern/Map/Measure/Manage; UNESCO GenAI guidance; applicable South African law | Model risk register, human oversight, consent/legal basis analysis, privacy, incident response, bias checks, data minimisation and guardian-role controls | Legal certification, or that governance documents are sufficient safeguards |
| NSC content and scoring | Official DBE CAPS, examination guidelines and original question/memo | Curriculum scope, marks and exact notation linked to source; independent mathematical verification | That international guideline supersedes DBE assessment rules |

## Mandatory research-study card
- Identifier, research question, decision the result may inform and named reviewer.
- Study type, sampling frame, unit of analysis, denominator, question IDs and year/session/paper scope.
- Raw inputs and immutable version identifiers / hashes, provenance, exclusions, missingness and classification coverage.
- Hypotheses **and plausible alternatives**; method, data split, baseline, seed where relevant and analysis plan set before inspecting the holdout.
- Uncertainty matched to sampling design: clustered learner attempts must not be counted as independent binomial trials; Wilson intervals require an appropriate Bernoulli observation model; Bayesian models require prior/posterior sensitivity.
- Reporting of effect sizes, uncertainty, model diagnostics, heterogeneity and limitations; distinguish synthetic fixture performance from live learner outcomes.
- Reproducible script/test commands and independent review of the conclusions.
- Novel Finding Gate disposition and authorization status where applicable.

## Required checks by workstream
**Exam / fingerprint analyst:** verify source-to-question joins, question vs subquestion grain, contamination by exam numbering, OCR/math extraction misses, diagram-supplied vs requested-to-draw, verb aliases, fraction symbols, partial-mark coverage, inter-rater adjudication and version drift. Do not infer examiner intention from token concentration.

**Statistician:** locate and inspect existing Wilson/Bayesian code before designing additions; confirm trial-independence assumptions, small-n uncertainty, sensitivity to priors, cohort composition, repeated variants, unseen independent retry, false discovery controls across many patterns and calibrated predictions.

**Forecast agent:** freeze forecasting datasets and cutoff before evaluating future exams, evaluate on previously unseen paper/year groups, compare to CAPS/DBE-fixed constraints and historical-frequency baselines, report reliability diagrams or proper scoring rules where probabilities are generated. Never call an already-seen paper a prospective prediction.

**Intervention researcher:** pre-specify causal question and feasible design, compare to a credible counterfactual, record intervention fidelity, help received, transfer and delayed retention; do not equate same-item retry success with mastery or efficacy.

## Baseline MethodMarker issues worth auditing, not pre-judged as findings
- v1/v2 N07 priority version and sensitivity interpretation; N04 in-sample mappings; N05 coverage denominators; N06 narrative vs numeric error incidence; near-zero fraction extraction in fingerprint counts; duplicated case-insensitive examiner phrases; contamination by question-number tokens.
- S7-H current 16 PASS / 82 NOT_VERIFIED / 0 FAIL (as reported 2026-12-01), 81 alternative-method cases and 3 partial-mark cases; Q11.1.2 conditional-vs-joint probability interpretation flagged. **Protected content team**, not feature agents, owns closure.

## Reference links (reference dates verified 2026-12-01)
- AERA/APA/NCME: https://www.testingstandards.net/
- STROBE: https://equator-network.org/reporting-guidelines/strobe/
- TRIPOD+AI: https://equator-network.org/reporting-guidelines/tripod-statement/
- IES WWC Handbook: https://ies.ed.gov/ncee/wwc/Handbooks
- PRISMA 2020: https://www.prisma-statement.org/prisma-2020-checklist
- NIST AI RMF: https://www.nist.gov/itl/ai-risk-management-framework
- UNESCO: https://www.unesco.org/en/articles/guidance-generative-ai-education-and-research
- DBE Mathematics CAPS: https://www.education.gov.za/Curriculum/NCSGradesR12/CAPS/tabid/420/Default.aspx
