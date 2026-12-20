# MM-IE-03B — estimated participation models and draft candidate-screen validation

**Draft synthetic research only; not a product acceptance report.** 2026-12-20 SAST; parent 4a16e3d8f460374adfb09d6a65acc760b8dfc770. No actual learner data, real teaching strategy ranking, policy change, production integration or estimator approval. User review of MM-IE-03A is the basis for the pre-specified work. Full product regression required before any integration decision.

## Executed design

[Pre-execution protocol](../../../experiments/research-agent/mm_ie_03b/PROTOCOL.md) specifies 3 school configurations × 3 effect regimes × 200 independent trials = 1,800 independent synthetic cohorts, 6 paired scenarios = 10,800 scenario analyses. Balanced12, dominant6, many40 school sizes. Four AIPW model combinations × two critical values = eight, evaluated for two targets; three additional methods are point estimates only. Do not pool correlated scenarios or methods as independent trials. A and B fictional active teaching strategies, binary synthetic retention outcome, assigned half per school. Learner-weighted and equal-school finite ATEs remain distinct. Small shift evaluated against realized finite truth for qualification, not assigned regime name. Under spillover the no-exposure direct target is a reference only; no causal CI coverage computed.

Two-fold cross-fitting holds out entire schools to prevent outcome/response leakage. Rich and lean arm-specific response and outcome logistic models fitted on training schools with fixed ridge and convergence criteria. Known .5 allocation probability, estimated response probability floored at .05; complete scenario p=1. AIPW combines full-roster outcome predictions and weighted observed residual differences by block, with explicit target weights. Approximate residual-based Neyman-type variance is a candidate that treats fitted predictions as fixed; test empirical behavior, not claimed valid due to asymptotic theory. General double robustness is a consistency property under assumptions; estimated models, clipping, finite samples, institutional extrapolation, label error and interference can break practical performance. The predeclared DGP is not an observation of South African institutions or actual MethodMarker errors. Source in protocol: Bang & Robins (2005).

## Draft classification decision table (research only)

Order matters. First applicable reason is returned, and all assigned counts retained. Each target screened against realized finite effect ≤5 pp versus >5 pp when reporting simulated false/true candidate count. Thresholds are research choices, not approved minimum educational benefits.

| Condition | Label | Candidate flag |
|---|---|---|
| Target, randomization, measurement or no-interference prerequisite absent/unverified | Not assessable | False |
| Response assumption unknown, invalid interval or sensitivity range / missing overlap metrics | Not assessable | False |
| Known nonignorable observation | Fragile | False |
| >5% fitted assigned-arm response probabilities below .05 OR either ESS/assigned <.25 OR either measured count <20 | Fragile | False |
| Lower AIPW normal CI ≤5 pp | Insufficient | False |
| Lower CI >5 pp and hypothetical ±25 pp sensitivity lower ≤5 pp | Fragile | False |
| Both lower limits strictly >5 pp and all prerequisites/diagnostics passed | Insufficient pending independent review | True |

Credible under stated assumptions is not issued, even in the last row. Sensitivity range is a missing-outcome assumption contrast, not a causal CI. Synthetic verification flags are known from generator, not inferred from data. Demonstrating a draft rule's behavior is not independent validation; real classification thresholds must account for uncertainty and evidence quality. No operational labeling.

## Results

There were 1,021,200 generated learner episodes (paired scenarios reuse cohorts) and 21,600 target-by-scenario screening decisions. AIPW normal and t candidates: 86,400 attempts per target across four pairings and two critical values; paired and not independent. 200 cohorts per cell, empirical coverage SE around 1.54 pp at 95% if estimable. Ranges across nine design/regime cells, not population guarantees.

### Estimated response/outcome models help in some regimes, not uniformly

Sharp-null MAR, learner-weighted bias / RMSE in percentage points against known finite truth of zero:

| Method | Balanced12 | Dominant6 | Many40 |
|---|---:|---:|---:|
| Block observed only | +1.87 / 8.81 | +3.81 / 8.66 | +1.90 / 4.14 |
| Estimated IPW rich p | +1.29 / 12.26 | +9.40 / 150.77 | −0.17 / 3.57 |
| Outcome regression rich m | −0.33 / 9.44 | −0.40 / 36.64 | −0.14 / 3.53 |
| AIPW rich p, rich m | +0.05 / 10.79 | +8.88 / 163.66 | −0.23 / 3.20 |
| AIPW rich p, lean m | +0.50 / 11.71 | −2.94 / 97.84 | −0.48 / 3.41 |
| AIPW lean p, rich m | +0.27 / 12.51 | +5.80 / 30.97 | −0.14 / 3.36 |
| AIPW lean p, lean m | +4.30 / 14.64 | +4.71 / 27.48 | +2.63 / 4.83 |

Many40 results illustrate theoretical motivation under a sufficiently predictive scenario; no universal dominance. In Dominant6, big school held out means fitting on very different smaller institutions; institutional size covariate is extrapolated. Huge RMSE and out-of-range unbounded pseudo estimates/intervals are real outputs of research candidate, not percentages of learners (no post hoc clipping of effect estimates). Strong operational reason not to promote candidate. Note empirical realized latent outcome and estimator difference may reflect sample variation, nuisance fit errors, clipping and design. No claim either nuisance model known correct in practice.

Rich-rich AIPW nominal 95% empirical coverage of latent finite reference (ranges over cells; nonestimable counted as no coverage). Mismeasurement/MNAR values deliberately evaluate invalid or biased methods, **not valid significance claims**. Spillover not evaluated as coverage because direct reference is not identified by conventional individual contrast.

| Scenario | Learner z | Learner t | Equal-school z | Equal-school t |
|---|---:|---:|---:|---:|
| Complete | 93.5–97.5% | 94.0–100% | 94.0–96.0% | 95.0–99.0% |
| MAR | 47.5–98.0% | 60.5–99.0% | 76.5–97.5% | 84.5–99.0% |
| Weak positivity | 61.0–93.0% | 72.5–95.0% | 81.0–95.0% | 89.0–96.0% |
| MNAR | 28.5–84.5% | 30.5–89.5% | 53.0–84.5% | 53.5–89.5% |
| Differential measurement | 1.0–74.5% | 1.0–82.5% | 11.5–79.0% | 11.5–88.0% |

In dominant6 MAR null, learner AIPW normal covers only 51.0%, rejects zero 49.0%; t coverage 64.0%; average normal interval width 144.6 pp. A wider t critical value is insufficient. For many40 MAR null normal coverage 98.0% and mean width 13.5 pp. Differences across school structures are severe. No model automatically reliable.

### Measurement error is an educational danger distinct from participation

Many40 sharp-null generated true latent effect exactly 0 and mean measured potential contrast +16.72 pp because the experiment intentionally made scoring error differential. Rich-rich AIPW estimates +16.61 pp (−0.11 pp bias versus **measured** target); normal candidate would reject zero latent truth in **98.5%** of stress trials, coverage of latent truth 1.5%. The fit is not repairing measurement error: it estimates the distorted label. Screening refuses all measurement-error cases on injected prerequisite flag. Real evidence must establish scoring reliability independently; this fabricated error generator is not proof of MethodMarker marking error.

Many40 MNAR null: +9.36 pp apparent AIPW advantage, 40.5% normal coverage and 59.5% null rejection; cannot remedy an unobserved response mechanism by fitting a conditional MAR model. Weak positivity null mean 13.49% predicted p below floor; mean weighted ESS ratios ~20.05% A/15.56% B, even with 291.95/241.24 observed on average. Report both enrolled and effective sample size; do not confuse them.

### School weighting and interference

In dominant6 larger regime mean true learner-weighted effect **20.88 pp** versus equal-school **10.74 pp**. MAR AIPW rich-rich bias is +17.94 pp learner-weighted versus −1.07 pp equal-school, with equal-school normal coverage 76.5%; both inference targets still need independent calibration. The dominant school has 73.2% of learners, but only one sixth of school-average weight. No operational school ranking implied.

Spillover scenario: in dominant6 larger regime mean peer B exposure 52.29% among A and 47.71% among B due to blocked allocation. Conventional contrast does not identify a controlled zero-peer direct effect; report diagnostic points only, all spillover gates refuse. A new randomized saturation or interference-aware design is needed; this simple paired-peer stress does not estimate real peer effects.

### Candidate screen validation — fails perfection and has low selection yield

All 10,800 scenario analyses per target (including known violations); 21,600 separate decisions, not independent learners. Ground truth threshold ≤5 pp (small effect or worse) versus >5 pp; flags are not validated hypothesis tests. Candidate remains label **Insufficient** pending review.

| Classification/flag | Learner weighted | Equal school |
|---|---:|---:|
| Not assessable | 3,600 | 6,298 |
| Fragile | 4,323 | 1,905 |
| Insufficient | 2,877 | 2,597 |
| Credible | 0 | 0 |
| Candidate for independent review (subset of insufficient) | 404 | 186 |
| False candidate (realized truth ≤5 pp) | 5 | 13 |
| True candidate (realized truth >5 pp) | 399 | 173 |

Among **supported** complete/MAR/weak scenarios (5,400 attempts per target): learner 5/3,594 false qualification among truth ≤5 pp (0.139%); 399/1,806 true qualification among truth >5 pp (22.09%). Equal-school 13/3,591 (0.362%) and 173/1,809 (9.56%). Among flagged candidates themselves, 5/404 (1.24%) and 13/186 (6.99%) false; dependent paired trials, no inference from these pooled ratios. Complete/MAR supported cases alone: learner false 5/2,396 (0.21%), equal-school false 13/2,394 (0.54%). Among 1,800 complete cases each target, false candidates 4 and 10; even complete records do not guarantee appropriate qualification. MAR flags 29 and 12 candidates, respectively (one and three false). Weak positivity: four learner candidates (all true), no equal-school candidates. Both targets issue zero flags under known measurement/interference/MNAR violations. Equal-school method has substantial no-measurement-arm sensitivity refusal (522 MAR and 1,296 weak across 1,800 per scenario), which cannot be suppressed. Rule is intentionally conservative, with many genuine synthetic effects not flagged; do not interpret absence of candidate as no benefit. Most importantly, **false candidates exist**; thresholds are not ready for automatic credible labels. Retain rather than tune on this dataset. Future independent holdout calibration with fixed threshold, candidate success/false qualification plus uncertainty, and real verification needed.

## Verification and reproducibility

- 10 additional executable tests passed (penalized fit, held-out-school leakage, manual AIPW variance and missing data arithmetic, explicit weights, absent-school-arm sensitivity, overlap and gate boundaries, known interference/measurement refusals, deterministic raw hash and no spillover CI claim). Combined focused research suite **101/101 passed** (91 prior + 10) with one existing pytest-plugin deprecation warning.
- 164 existing local snapshot blobs match exact pinned parent, four previous raw simulation outputs excluded (uncommitted paths and not used). Research additive only.
- Two full independent executions: 9/9 cell summary files byte-identical; 9/9 original JSONL digests verified; manifests identical except elapsed wall-clock time. [Reproduction output](reproduction_output.txt), [test output](test_output.txt), [manifest](results/manifest.json). All trial-level records reproducible; large raw JSONL files not committed, checksums and two complete sentinels committed.
- Parent MOAP verification passed; parent SIRV baseline/focused jobs still in progress at inspection. Do not redundantly trigger active jobs. No full product regression run, no integration; protected gate remains blocked pending actual regression results/authorization.

From repository root:
```bash
PYTHONPATH=. OPENBLAS_NUM_THREADS=1 OMP_NUM_THREADS=1 python experiments/research-agent/mm_ie_03b/mm_ie_dr.py --output /tmp/mm-ie-03b-results --raw-dir /tmp/mm-ie-03b-raw
PYTHONPATH=. python -m pytest -q experiments/research-agent/mm_ie_03b/test_mm_ie_dr.py
```
Use fresh output directories; reproduce at pinned Python/NumPy/SciPy versions. Verify each cell and raw hash from manifest. Fixed seed generator creates fabricated data only.

## Decision and next work
Keep every tested estimator and all labels out of production. Next research work: more independent calibration cohorts and independently reviewed thresholds; explicitly bound or regularize extrapolation with predeclared alternatives, define overlap restrictions/changed estimands if needed rather than remove learners; effect-size inference incorporating nuisance uncertainty; corrected scoring measurement based on independently double-coded mathematical assessments; interference-aware randomized design rather than attempting to recover direct effects from conventional comparisons. Pre-specify real study and privacy/consent before collecting data. Do not equate actual school outcomes with synthetic assumptions. Full product regression and owner authorization before integration.
