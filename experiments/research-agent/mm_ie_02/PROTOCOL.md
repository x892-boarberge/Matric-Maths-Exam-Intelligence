# MM-IE-02 — calibration of inference for delayed intervention retention

Pre-execution specification, 2026-12-20 SAST; parent 400bfcec12d660eef6e2d53b54d0fa79b2a03b86. Draft research-only synthetic experiment. No real learner data or changes to production mastery, marking, delivery, or deployment. Owner approved research objectives, not empirical claims or operational adoption.

## Target and design

Primary estimand: finite-cohort **learner-weighted** average treatment effect (ATE) of hypothetical strategy B versus A on binary independent day-30–37 retention. Same conceptual endpoint as MM-IE-01, but generated verified binary outcomes directly, not learner event logs or actual assessment. Within every simulated school exactly half of learners are independently randomized to each arm by permutation, conditional on fixed eligible cohort. Schools are blocks, not randomized treatment units. Different estimand: equal-school mean effect (display only). No national/generalizable causal effect, actual teaching strategy ranking, or comparison to no intervention.

Five school-size designs (even sizes, at least 4 learners per arm):
- balanced12: 12 × 20, institutional intercept SD 0.8, slope SD 0, no size-effect association;
- few4: 8,12,24,60; SDs 1.2 and 0.6;
- unequal12: 8,10,12,14,16,20,28,36,44,56,80,120; SDs 1.2 and 0.5;
- dominant6: 8,10,12,16,20,180; SDs 1.2 and 0.8;
- many40: [8,16,24,40,64] repeated 8 times; SDs 1.2 and 0.6.
Last four: log school size, centered at equal-school mean, multiplies treatment log-odds shift by 0.55 (additive shift on logit scale). This is synthetic institutional heterogeneity, not observed SA distributions.

1000 independent cohorts per design × sharp-null/heterogeneous-alternative = 10,000 independent trials. Seeds 2026140000 + design_index*10000 + regime_index*2000 + replicate (0–999). Standard-normal learner prior, school intercept and school treatment shift independent; shared uniform for binary potentials. A logit = -0.8 + 0.55*prior + school intercept; B logit adds zero (sharp null, identical potentials) or 0.40 + school shift + size association. All trials have complete outcomes and three paired masks from independent RNG draws:
* complete: all observed.
* MCAR: 0.70 observed probability.
* MAR: clip(logistic(0.8+0.7*prior+0.45*standardized school intercept), .08,.97), pretreatment covariates known in simulation. Standardized school intercept divides by model SD. In this experiment known institutional propensity input is an oracle pretreatment covariate, not a real estimated quantity.
* MNAR: clip(logistic(0.4+1.5*actual success−1.4*assigned B + 0.45*standardized school intercept), .08,.97). Assigned-arm dependent and outcome-dependent.

## Methods (predeclared, unbounded intervals)
Five named methods:
1. observed_wald: observed-only pooled success risk difference with sample arm variances / observed n, normal 1.96.
2. observed_school_t: same pooled difference, school aggregate influence score g = sum within school [B*(y-rateB)/obsB − A*(y-rateA)/obsA] over observed; variance G/(G−1) * sum(g²), t critical G−1. Simple cluster sandwich candidate, not CR2 or a claim of exact validity. All assigned schools counted as blocks; <2 observed in either pooled arm or zero variance: nonestimable.
3. weighted_neyman_z: known-probability HT transformed outcome z=R*y/p, with zero for unobserved; complete assigned membership preserved. For each school, arm mean difference; variance bound s_B²/m_B+s_A²/m_A, squared learner weights summed; normal 1.96.
4. weighted_neyman_t: same point/variance, t G−1 (heuristic). With complete data these are conventional block-weighted Neyman variance bound candidates; with correctly specified independent response probability the pseudo-outcome sample variances also capture independent response noise in expectation. Under MNAR, both **deliberately use the MAR working p**, not actual outcome-dependent oracles. No assumption this solves MNAR. Known p in MCAR/MAR is an idealized benchmark, not estimated IPW validation.
5. observed_school_equal_t: intentionally different estimand (equal-school contrast); each school observed rates, equal mean with sample SD across schools / sqrt(G), t G−1. Not eligible for learner-weighted calibration, evaluate against known equal-school ATE only; mark nonestimable whenever any school has no observations in either arm.

Variance zero => nonestimable, preserve all attempted denominator. Not clipped intervals; report probability outside [-1,1] separately. Compute empirical coverage of finite truth including nonestimable as no coverage and among estimable, average point bias, RMSE, width and rejection of zero (sharp null false-positive rate; heterogeneous-alternative rejection rate, not power at a fixed effect). Monte Carlo binomial SE at 95% with 1000 reps ~0.69 pp; report MCSE computed from actual rate. Nominal coverage reference 95%; operational screening: conditional coverage 93–97% and at least 99% estimated is a descriptive screen, not approval criterion; no selection after inspecting results. Missingness worst/best binary bounds on realized complete assigned contrast (not causal CI) and whether it contains complete realized contrast. Report observation rates by arm, actual finite ATE by both targets, signed effect distribution and realized cohort sizes. No confidence interval for national generalization. No real causal claim.

No randomization/permutation test in this slice: sharp-null testing via CI rejection evaluated; exact/permutation inference, estimated propensity, sensitivity and real-study power/design next. Method justification baseline: Imai, *Stratified Randomized Experiments* (2019), https://imai.fas.harvard.edu/teaching/files/stratified_experiments.pdf (block estimator/variance aggregation); Athey & Imbens, *The Econometrics of Randomized Experiments*, https://www.povertyactionlab.org/sites/default/files/athey_imbens_2016.pdf (randomization distribution). Extensions in this experiment are explicitly candidates calibrated empirically, not cited guarantees.

## Evidence and reproducibility
Pre-specified seeds, versions, per-design machine-readable summaries, raw per-trial record SHA-256, first two full trial sentinels, tests and exact rerun. Raw records regenerated with the command and byte-hash check, not all raw records committed because of size. No post-hoc parameter tuning; any observed inadequacy reported. Combined prior focused research tests rerun; this is not the protected full product gate.
