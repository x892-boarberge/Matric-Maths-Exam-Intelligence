# MM-IE-02: confidence-interval calibration for intervention effectiveness

**Status: draft synthetic research only.** 2026-12-20 SAST. Parent 400bfcec12d660eef6e2d53b54d0fa79b2a03b86. No real learner data, operational intervention ranking, mastery-policy changes, national inference, or production authorization. Independently review findings before use.

## Executed design

Protocol: [pre-execution specification](../../../experiments/research-agent/mm_ie_02/PROTOCOL.md). 5 school-size designs × 2 simulated effect regimes × 1,000 independent seed trials = **10,000 independent synthetic trials** (4.5 million generated learner episodes), repeated under 4 paired observation scenarios = **40,000 scenario analyses**, 5 candidate methods = **200,000 interval attempts**. Paired scenarios and competing methods are not independent trials. Same binary outcome concept as MM-IE-01; directly generated potential outcomes, not actual question or intervention records. Individual random allocation balanced within schools, not school-level randomized assignment. School effects, strategy effects, missingness and sizes deliberately fabricated. Nominal 95% intervals calibrated against known finite-cohort ATE, not a national or future-school population effect. Equal-school method assessed against equal-school truth separately. A sharp null means every learner's potential outcomes under A and B coincide. Alternative means varying effects by school and size; rejection under this alternative is not power at a fixed treatment effect. Use the scenario-specific results, not a pooled universal coverage claim.

## Findings

Coverage below includes nonestimable intervals as not covered. Ranges across 10 design × effect cells, each at 1,000 trials; screen = 93–97% conditional coverage and ≥99% availability (predeclared descriptive screen, not approval). Coverage Monte Carlo SE near 95% ≈0.69 percentage points at 1,000 estimable trials.

| Method | Complete coverage | MCAR coverage | MAR coverage | MNAR coverage | Screen clears, complete/MCAR/MAR/MNAR |
|---|---:|---:|---:|---:|---:|
| Observed pooled Wald | 94.8–98.7% | 94.7–98.0% | 94.4–98.0% | 7.0–85.3% | 5/8/8/0 of 10 each |
| Observed school sandwich t | 86.9–99.5% | 86.3–98.8% | 86.7–98.8% | 7.6–87.2% | 6/7/6/0 |
| Learner-weighted Neyman z, known or working response p | 93.6–97.6% | 93.9–96.9% | 92.7–96.1% | 11.2–85.5% | 9/10/9/0 |
| Same estimator, school t critical | 94.3–100.0% | 94.5–99.8% | 95.4–99.8% | 12.7–99.0% | 1/4/3/0 |
| Equal-school observed t (different target) | 94.2–98.8% | 84.3–96.9% | 70.5–95.5% | 4.0–67.4% | 5/2/2/0 |

### 1. Losing learners selectively can dominate statistical precision

In the many40 sharp null (40 blocks, 1,216 learners per trial), actual causal effect exactly **0**. MNAR participation A 67.8%, B 40.1%.

| Method | Complete false-positive rate | MCAR false-positive rate | MAR false-positive rate | MNAR false-positive rate | MNAR bias (pp) |
|---|---:|---:|---:|---:|---:|
| Observed pooled Wald | 3.1% | 4.7% | 4.0% | **92.6%** | +13.32 |
| Observed school sandwich t | 6.2% | 6.4% | 6.1% | 92.4% | +13.32 |
| Learner-weighted Neyman z | 6.4% | 6.1% | 5.6% | **87.3%** | -10.61 |
| Learner-weighted Neyman t | 5.7% | 5.5% | 4.6% | 86.5% | -10.61 |

No correctly specified MNAR estimator was attempted: inverse probability weighting deliberately uses the MAR working model. Its bias reverses direction in this stress case. A larger cohort and narrower CI do not establish correctness under an incorrect response model. Results pertain to this deliberately strong data-generating mechanism only. All 40,000 missingness bounds contain the complete realized assignment contrast, a construction check (not coverage of finite ATE). For many40 sharp null MNAR mean width is 92.03 pp; show the uncertainty rather than interpret the observed effect as reliable.

### 2. Institutional imbalance matters even with complete follow-up

Dominant6 sharp null: six schools with 8/10/12/16/20/180 learners; one school holds 73.2% of cohort. Complete coverage for school sandwich t **86.9%**, false-positive rate 13.1%; Wald coverage 96.4%, block-weighted normal interval 95.1%. Blanket use of school t correction is not sufficient. Conversely, few4 complete sharp null weighted Neyman t coverage 99.5%, average width 53.3 pp, versus normal 93.9%, width 32.8 pp. Reporting only coverage can hide excessive width and loss of decision power.

### 3. Learner-weighted and equal-school effects answer different questions

In dominant6 heterogeneous alternative, mean finite learner-weighted ATE **22.10 pp** versus mean equal-school ATE **7.81 pp**, because the simulator explicitly associates school size and treatment effect. In unequal12 these are 14.10 vs 7.50 pp. These are injected synthetic distributions, not observed institutional effects. School weighting must match the research question; one should not use a learner-average effect to characterize a typical school. Also: many40 sharp-null equal-school method had only 754/1,000 estimable MAR intervals (93.5% conditional coverage vs 70.5% overall); MNAR only 86/1,000. Suppressing nonestimable attempts would mislead.

### 4. The candidate that most often clears the screen is not a universal solution

Weighted Neyman z passes 28/30 complete+MCAR+MAR design/effect cells; fails every MNAR cell. Even MAR performance assumes the exact response probability with a pretreatment institutional covariate known in the simulator. Real estimated models, measurement error and violations of positivity remain untested. None of the tested methods warrants automatic production endorsement. The extreme MNAR example and different estimands motivate an explicit evidence/uncertainty gate, not a wider interval alone.

## Verification

- 12 new tests passed (balanced random assignment, sharp null, manual variance arithmetic, equal-school contrast, missing denominator, invalid probability/design rejection, deterministic record hashes).
- Combined focused research suite **79/79 passed** (67 existing + 12 new), one third-party pytest deprecation warning. Full product regression not executed. Parent CI MOAP workflow succeeded, SIRV-03B workflow in progress at inspection. Product regression gate not cleared.
- 104 existing snapshot blobs matched pinned parent tree exactly; four previous local uncommitted raw simulation JSON reports were excluded (not used). No source or original test edits.
- Two complete runs: 10/10 cell summary JSONs byte-identical; manifest identical excluding elapsed time; all 10 raw per-cell JSONL digests independently verified from local output. Committed manifest, per-cell summaries, raw record sentinels, executable code, tests, stdout. Raw JSONL itself not committed (size); reconstruct on demand as below.
- Statistical methods draw on stratified experiment estimator/variance aggregation outlined in the protocol; selection/cluster variants are stress-tested candidate procedures, not guarantees from a citation.

From repository root (NumPy, SciPy, pytest installed):
```bash
PYTHONPATH=. OPENBLAS_NUM_THREADS=1 OMP_NUM_THREADS=1 python experiments/research-agent/mm_ie_02/mm_ie_calibration.py --output /tmp/mm-ie-02-results --raw-dir /tmp/mm-ie-02-raw
PYTHONPATH=. python -m pytest -q experiments/research-agent/mm_ie_02/test_mm_ie_calibration.py
```
Use new output directories. Match each cell summary SHA-256 at identical software versions and raw JSONL hashes to [manifest](results/manifest.json); exact raw seed-level outcome generation is deterministic. Code outputs per-scenario counts (A/B measured and successful), estimates and intervals for each trial, both truths and missingness bounds. Raw internal participant records are not necessary; no personal data collected.

## Next research work

1. Predeclare sharp-null permutation test under complete/assignment-invariant missingness and contrast against CI rejection. Distinguish conditional design-based inference from a population-of-schools question.
2. Calibrate estimated response propensities, losses under weak positivity, doubly robust candidates, and sensitivity analysis with plausible outcome-dependent loss (including pattern-mixture tipping points). Missingness bounds do not equal effect CI.
3. Power and minimum cohort planning for realistic effects separately from this deliberately heterogeneous alternative. Consider allocation at pupil/classroom level, teaching spillover, genuine content/assistance verification, clustered observation and outcome measurement errors.
4. After independent review, specify proposed statistical evidence-gate labels (credible under declared assumptions / fragile / insufficient / not assessable) and real-study ethics, consent, privacy and operational evidence export. No real study or deployment approval inferred from this research.

