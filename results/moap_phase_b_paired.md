# Paired calibration addendum — pipeline verification, not inferential

| Seed | Brier difference | Log loss difference |
|---|---:|---:|
| 42 | -0.001420506 | -0.003439353 |
| 43 | -0.008307333 | -0.031046160 |
| 44 | -0.005470443 | -0.017880853 |
| 45 | -0.011611430 | -0.035020238 |
| 46 | -0.004331359 | -0.010530949 |
| 47 | 0.001780253 | -0.000665825 |
| 48 | -0.030981719 | -0.066815318 |
| 49 | -0.013558846 | -0.025866387 |
| 50 | 0.006222784 | 0.012058120 |
| 51 | -0.000179085 | 0.001038291 |

Paired differences: calibrated minus uncalibrated. Descriptive paired Student t intervals (df=9, critical value 2.262157), conditional on synthetic generator; not population inference.

Brier: mean -0.006785768, SD 0.010433432, 95% interval [-0.014249395, 0.000677858], negative differences 8/10.

Log loss: mean -0.017816867, SD 0.022945842, 95% interval [-0.034231332, -0.001402402], negative differences 8/10.
