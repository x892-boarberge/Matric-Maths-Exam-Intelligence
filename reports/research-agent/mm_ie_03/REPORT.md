# MM-IE-03A — exact sharp-null testing, missingness sensitivity and detectability

**Draft synthetic evidence, not a production acceptance report.** 2026-12-20 SAST. Parent 04f4c6214444250e00b559598923cafddd41edf8. User reviewed MM-IE-02 and requested explicit estimands, participation diagnostics and no production promotion. No actual learner data, operational integration, school ranking, or real intervention comparison. Full product regression is still required before any integration.

## Executed study

[Pre-execution protocol](../../../experiments/research-agent/mm_ie_03/PROTOCOL.md) specifies 5 school-size configurations × 7 injected probability shifts × 500 unique seed trials = **17,500 independent simulated cohorts**; **9,261,000 generated learner episodes**; 4 paired observation scenarios = **70,000 analyses** (not independent). Individually randomized within school; same hypothetical binary delayed-retention endpoint. Data generated, not actual mathematical responses. All effect shifts, sizes, outcome mechanisms and missingness mechanisms synthetic. Exact discrete distribution via convolution of block hypergeometric pmfs (verified against brute-force enumeration on small blocks); assignment-invariant observed-success score under sharp null only. Unobserved outcomes are zero contributions to the test statistic, **not scored as educational failures**. This test is not a weak-null test of zero average effect and provides neither a CI on ATE nor an effect direction. Even rejection of sharp null does not certify educational improvement.

## 1. Exact test still depends on defensible observation mechanism

500 sharp-null datasets per design. A and B potential outcomes identical for every learner. Rate of p ≤ .05:

| Design | Learners | Complete | MCAR | MAR | MNAR: deliberately **invalid** diagnostic |
|---|---:|---:|---:|---:|---:|
| 8 equal schools | 160 | 3.2% | 2.6% | 3.4% | 16.4% |
| 16 equal schools | 320 | 3.6% | 5.2% | 2.8% | 31.4% |
| 32 equal schools | 640 | 4.4% | 3.6% | 4.2% | 61.4% |
| 64 equal schools | 1,280 | 3.8% | 3.8% | 4.4% | **89.2%** |
| 6 unequal schools, one dominant | 246 | 5.0% | 3.0% | 4.2% | 25.0% |

Valid sharp-null rates 2.6–5.2% (finite Monte Carlo variation: about 1 pp SE near 5%). Not universal coverage or proof that a real observation mechanism is invariant. MNAR violates the preconditions; the research wrapper returns no valid p-value and the invalid diagnostic is explicitly isolated in machine-readable outputs. In 64-school MNAR null, A observation 67.7%, B 39.4%, observed-only mean advantage +12.53 pp despite injected zero effect. This is another simulated warning that exact randomization inference does not rescue assignment-dependent observation.

## 2. Participation diagnostics and sensitivity

Mandatory declaration of learner-weighted vs equal-school targets. Counts retain all assigned members; two-sided hypothetical missing-outcome risk shift ranges with separate arm deltas ±10 pp and ±25 pp, no claim that either bound is empirically plausible or that missingness assumptions can be established from observed outcomes. Equal-school sensitivity declines if any school arm has no measurements. Full worst/best binary bounds always available; all 70,000 scenario bounds for each estimand contain the respective **realized complete assigned contrast** by construction. Not CI coverage of finite ATE.

64-school sharp-null MNAR:
- ±10 pp sensitivity range excludes zero in **404/500 (80.8%)** trials and contains complete realized contrast in only 52/500. 
- ±25 pp range excludes zero in **3/500 (0.6%)**, contains complete realized contrast in 500/500. Mean width 46.44 pp.
- Full unknown-outcome bound mean width 92.88 pp. 
- The 10 pp participation-imbalance flag fires in all 500 of these extreme cases, but also in 26/500 random-missing 16-school null trials, and may miss genuine bias in other mechanisms. It is a diagnostic, not identification of MNAR.
- First pre-specified sentinel, seed 2026180000: apparent +16.28 pp; ±10 pp scenario range [+7.28,+25.28] pp; ±25 pp range [-6.22,+38.78] pp; full unknown-outcome range [-36.88,+53.13] pp. The symmetric tipping radius is 18.09 pp. This is a hypothetical risk contrast over missing outcomes, not a p-value or causal confidence interval. Under complete observation the full bound can exclude zero even when sharp null is true because observed assigned contrast varies by random allocation. Do not treat zero exclusion of a sensitivity range as a valid significance test.

## 3. Empirical power and minimum detectable effect grid

Smallest **tested** B−A probability shift with observed rejection ≥80% (parentheses: smallest tested shift with Wilson 95% Monte Carlo lower bound ≥80%). Units pp. A dash = none of tested shifts up to 20 pp reaches criterion. Null excluded; invalid MNAR excluded. Not interpolation or real-study sample-size recommendation.

| Design | Complete | MCAR | MAR |
|---|---:|---:|---:|
| 8 schools / 160 | — (—) | — (—) | — (—) |
| 16 schools / 320 | 15 (20) | — (—) | — (—) |
| 32 schools / 640 | 12 (12) | 15 (15) | 15 (20) |
| 64 schools / 1,280 | 9 (9) | 12 (12) | 12 (12) |
| dominant6 / 246 | 20 (20) | — (—) | — (—) |

For 1,280 synthetic learners and injected 9 pp shift: complete power 94.0% (Wilson MC interval 91.56–95.77%), MCAR 72.8% (68.74–76.52%), MAR 70.4% (66.26–74.23%). At 12 pp, respective rates 99.4%, 92.0%, 90.8%. This is a different generator from MM-IE-02 (constant additive probability shift, not heterogeneous slopes). Detectability depends on effect, sample, outcome process, follow-up, allocation and chosen statistic. No exact test for equal-school effect implemented; weighting-policy sensitivity is available for both estimands, comparison inference restricted explicitly to learner-weighted statistic.

## 4. Draft evidence classifications (not product-approved)

Preconditions validated in synthetic fixtures, not real evidence. The gate returns "not assessable" on unverifiable prerequisites/no valid denominator/invalid values; known assumption violation returns "fragile"; valid significant test with hypothetical sensitivity crossing zero is fragile; valid but inconclusive evidence, or sharp-null rejection with robust signed range but no approved average-effect method, is "insufficient". "Credible under stated assumptions" is reserved, never issued. 70,000 simulations: 22,657 fragile; 47,343 insufficient; 0 credible; 0 not assessable in the learner-weighted simulated roster (negative fixtures explicitly test refusals). All 17,500 MNAR scenarios marked fragile. The classifications do not prove identification, and numerical thresholds not validated for deployment. No learner-weighted Neyman interval promoted.

## Verification and repository boundary

- 12 new tests (brute-force p-value enumeration, invariance and estimand refusals, hand-calculated sensitivity, missing school arms, invalid inputs, conservative gate, MDE and deterministic raw hashes); 91/91 combined focused research tests passed, one existing pytest-plugin deprecation warning. Added stricter validation of noninteger counts and invalid gate values after first run; no change to valid simulated parameters or numeric methodology.
- 121 existing snapshot blobs match the pinned parent tree; four previous uncommitted raw simulation reports excluded, not used. No production source or original test changes.
- First two complete runs: 35/35 cell summaries byte-identical, manifests equal except elapsed duration; independently verified original 35 per-cell raw JSONL digests. The final guarded code rerun verification is recorded in `reproduction_output.txt`.
- No SIRV full product regression executed here. Parent MOAP CI passed; parent SIRV focused and baseline jobs in progress at inspection. Active CI not retriggered redundantly. Full product gate and engineering branches remain independent; no integration or master merge authorized.

From repository root with NumPy/SciPy/pytest:
```bash
PYTHONPATH=. OPENBLAS_NUM_THREADS=1 OMP_NUM_THREADS=1 python experiments/research-agent/mm_ie_03/mm_ie_randomization.py --output /tmp/mm-ie-03-results --raw-dir /tmp/mm-ie-03-raw
PYTHONPATH=. python -m pytest -q experiments/research-agent/mm_ie_03/test_mm_ie_randomization.py
```
Use new directories; [manifest](results/manifest.json) contains every seed-cell summary and raw JSONL digest, software versions, MDE grid. Summaries include first two complete trial sentinels, with computed tipping radii, each school/arm counts and both estimands. Large raw JSONL records omitted from commit; deterministic reproduction and hashes preserve auditability. No personal data.

## Remaining MM-IE-03B work
- Estimated response propensities, positivity, measurement errors and wider pattern-mixture/selection-model sensitivity (not just oracle MAR or fixed symmetric ranges), with independently reviewed average-effect inference and target-specific validity.
- Weak-null / directional average-effect comparisons, cluster-level allocation, interference/spillover, and school-weighted randomization testing. Do not treat sharp-null rejection as an effect-size measurement.
- Heterogeneous alternative power and sample design using defensibly chosen clinically/educationally meaningful differences, real feasibility, retention evidence quality, missingness and ethical consent. No real data collection authorized.
- Full product regression before any integration; independent statistical review and owner approval before adopting any estimator or evidence label.
