# Pipeline verification, not inferential
Run 50480281822; seeds 42–51; 80 learners per seed; train 480, calibration 80, test 80, excluded test 240 per seed. Phase A vs Phase B not comparable (640 vs 480 training responses).

| Model | Brier mean ± SD | Log loss mean ± SD | Valid seeds |
|---|---|---|---|
| constant | 0.240734 ± 0.007132 | 0.674525 ± 0.014364 | 10/10 |
| logistic | 0.232598 ± 0.020469 | 0.661964 ± 0.045339 | 10/10 |
| dkt | 0.233531 ± 0.021749 | 0.662519 ± 0.047234 | 10/10 |
| irt | 0.239510 ± 0.023978 | 0.740905 ± 0.073044 | 10/10 |
| calibrated_logistic | 0.225812 ± 0.016852 | 0.644147 ± 0.036191 | 10/10 |

Within Phase B calibrated minus raw LR mean Brier -0.006786, log loss -0.017817. DataFrame equality leakage assertion; stop-on-seed-failure. JSON extracted from CI stdout; original artifact 17306434142. Quiet pytest output does not provide named passing tests; see archived log. No population inference.
