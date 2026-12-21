# MM-IE-04A — Educational measurement reliability
21 December 2026 | Research only | Not approved for production

## Research question and execution

A learner's measured answer may be classified differently from their actual independent mathematical retention. Can a randomized intervention comparison still be trusted? We used the fixed [protocol](../../../experiments/research-agent/mm_ie_04/PROTOCOL.md), with 3,000 independently generated synthetic cohorts (500 per design/effect cell), two mathematical domains and seven paired measurement regimes (21,000 scenario-cohorts). School sizes were 288 learners across 12 balanced schools, 196 across four unequal schools (73.47% in the largest), and 1,280 across 32 schools. Each cohort has a defined finite learner-weighted latent effect, zero under the sharp null or approximately +8 percentage points under the alternative. This is not an evaluation of actual MethodMarker scoring accuracy, DBE content, schools, or learners.

## Main findings

The table reports 500 repetitions at 1,280 learners, true effect zero. Bias and widths in percentage points, coverage and false rejection in percent.

| Measurement regime / method | Bias | Mean 95% interval width | Coverage | Null rejection |
|---|---:|---:|---:|---:|
| Perfect / naive | +0.09 | 10.18 | 95.4% | 4.6% |
| Differential / naive | +15.07 | 10.38 | 0.0% | 100.0% |
| Differential / pooled audit 50 per class/cell | +20.13 | 14.31 | 0.0% | 100.0% |
| Differential / arm-domain audit 50 | −0.08 | 22.84 | 94.6% | 5.4% |
| Differential / same audit, uncertainty omitted | −0.08 | 14.08 | 76.8% | 23.2% |
| Differential / arm-domain audit 200 | −0.01 | 16.45 | 94.0% | 6.0% |
| Domain-specific / naive | +4.94 | 10.27 | 52.4% | 47.6% |
| Domain-specific / arm-domain audit 50 | +0.19 | 23.67 | 95.4% | 4.6% |
| Transport shift / arm-domain audit 50 | +5.68 | 18.39 | 79.4% | 20.6% |
| Transport shift / arm-domain audit 200 | +5.96 | 13.93 | 60.4% | 39.6% |

Transport-shift rows are diagnostic, not valid causal inference: the audit's accuracy rates do not apply to the evaluated assessment. Correcting with a more precise *wrong* audit can make false certainty worse. The differential/naive null rejection increases from 57.8% (unequal4) and 75.2% (balanced12) to 100% (large32). More learners cannot repair systematic assessment errors.

Across the 24 design/effect cells with perfect, homogeneous, differential or domain-specific complete measurement, arm-domain audit 50 returned all 12,000 intervals: coverage ranged 93.8–98.0%, maximum absolute cell mean bias 0.99 pp, two out-of-range corrected arm rates. Audit 200: coverage 93.8–98.0%, max absolute mean bias 0.67 pp, one out-of-range corrected arm rate. Omitting audit variance reduced the coverage range to 76.2–97.2%. These are exploratory simulation results, not formal calibrated acceptance gates. Approximate Monte Carlo SE near 95% is 1 pp per cell. At 50 or 200 known positives AND negatives per arm-domain, 400 or 1,600 independently labelled reference examples per cohort are assumed, not prescribed sample-size requirements. The oracle is a diagnostic benchmark using unrealistically known true error rates, not an implementable method.

In the weak-discrimination regime all 3,000 attempted intervals per audit-corrected method were refused (including the diagnostic version that omits audit variance). A low null rejection rate caused by refusing all estimates is not evidence of valid inference. In the large32 null abstention regime, arm A assessability averaged 84.89%, arm B 70.03%; observed-only contrast averaged +11.82 pp among 498/500 cohorts with all blocks assessable in both arms. Average worst/best bounds were −13.44 to +31.64 pp for the realized **measured** assigned contrast, not latent effect bounds or confidence intervals. No correction interval was issued in this regime. Abstention is not wrongness.

## Decision

Retain arm-domain correction including audit uncertainty as a research candidate only. No statistical method receives production approval or a credible effectiveness classification. An incorrect reference label, selection bias, spillover, response dependence, nonbinary marking, audit dependence, unseen domains and distribution shifts may require different models. Simulation assumes known error-free reference labels, independent audit draws and individual block randomization; it does not model repeated questions per learner, rater correlation, prevalence shifts within domain, longitudinal retention or a cluster-randomized trial. No learner-weighted finding generalizes automatically to a school-weighted target.

## MM-IE-04B: actual educational measurement audit preparation (not run)

Before claiming measurement reliability, build a historical-question-only assessment set. Preserve question, official memo/method alternatives, intended mathematical skill, misconception/presentation-rule applicability and evidence, expected marking and feedback. Include correct methods, valid alternate methods, common errors, ambiguous/insufficient workings, unrelated numbers and presentation errors. Repeated years must use the same mathematical evidence rules. Separate rubric labels for independent mastery, mathematical misconception, presentation, and unassessable evidence; presentation must not alter mathematical mark unless official memo rules require it. Do not treat the 210 presentation IDs or the 279 reachable misconception IDs as ground truth simply because a registry exists.

Freeze a held-out set before running Tanaka and record engine version, config, and exact LLM mode (for a non-LLM baseline, verify config and log/network/code path per FPE-001 before first evaluation). Hide intervention and system output from reference reviewers. Where independent reviewers are available, independently label and reconcile disagreements against the official memo; preserve unresolved/unknown, don't force agreement. Founder-only pilot can validate mechanics but cannot establish independent inter-rater reliability. Track counts by domain, question type, rule and engine mode; sensitivity/specificity among independently reference-labelled assessable positives/negatives; abstention/coverage separately; exact denominators, disagreement and confidence limits; audit transport across versions, arms and question types. No case-enriched PPV/NPV presented as population performance. Real learner retention requires independent delayed work, not only repeated or prompted practice. If real audit infrastructure is unavailable before launch, keep effectiveness claims research-only and gather evidence responsibly post-launch.

No changes to operational assessment, marking, fixture content, presentation catalogue, rule registration or LLM integration were made in this research study.

## Reproduction

Run from repository root with Python 3.12 and NumPy 2.3.5 (local versions):
```bash
python experiments/research-agent/mm_ie_04/mm_ie_measurement.py --output /tmp/results.json --raw-dir /tmp/mm_ie_04_raw
```
The committed results JSON contains all per-cell aggregate metrics and raw JSONL SHA-256 identifiers. Raw trials are regenerated with the fixed seeds; not committed. Twelve new executable behavioural tests passed; combined focused research suite 113 passed (one existing pytest deprecation warning, not a test failure). This is a verified selected-file research checkout, not complete product regression. CI for the new study commit must be checked separately. See TEST_OUTPUT.txt and reproduction record.
