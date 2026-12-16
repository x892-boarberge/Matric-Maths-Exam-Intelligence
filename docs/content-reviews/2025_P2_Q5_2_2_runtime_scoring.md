# 2025 P2 Q5.2.2 runtime scoring note

## Source contract

| Source | Printed page | SHA-256 | Evidence |
|---|---:|---|---|
| November 2025 Mathematics P2 examination | 7 | `C2328B6C16333A0185DB91DA36A8CA9E36530E02A0F43844D4955B82C56B031A` | Q5.2.2 asks for the real domain on the stated interval. |
| Authentic DBE Mathematics P2 marking guidelines | 14 | `3EF079AF681B149DFFE25FB72393401F8370B3F0952B1AF3F4026920F01B6A4C` | `x in (180;360)` or `180 < x < 360`; each complete answer has two ticks (2 marks), with no displayed partial split. [Official PDF](https://www.education.gov.za/LinkClick.aspx?fileticket=0Hh6qly8lfU%3D&forcedownload=true&mid=14845&portalid=0&tabid=5742) |

## Runtime trace and cause

- `question_loader.subquestion_info("2025_P2_Q5.2.2")` loads the Q5 template identity and expected answer; its context link is `given_from: ["5.2.1"]`.
- The CLI answer gate calls `math_grader.grade`. After a `MATCH`, `drill._step_feedback` dispatches the canonical question ID to `step_grader.grade_steps`.
- The P2 memo CSV already has one final row for Q5.2.2, worth two marks, with the two ASCII forms above. The draft shifted pool is not dispatched by the official anchor path and remains inactive.
- Before this correction, the interval matcher only compared interval strings literally. It treated the equivalent strict inequality as uncertain; the generic partial-answer guard also counted the interval’s semicolon as two answer parts. The step normalizer did not map `∈` or `°` to the CSV’s ASCII forms, so the typeset answers did not earn step marks.
- The step matcher’s subset rule also awarded both marks to `x in (180;360) or x in (0;180)`: the expected interval tokens were contained in the contradictory longer answer.

## Bounded reusable correction

- `math_grader.m_interval` now compares simple bounded interval notation with equivalent chained inequalities using endpoint values and open/closed endpoint status. Explicit degree units are normalized. The multi-root partial-answer guard does not split a correctly matched interval at its endpoint separator.
- `step_grader._norm` remains unchanged for ordinary answers. A separate interval-only normalizer maps membership and degree symbols only after all accepted forms are recognized as one bounded interval and the row is a final exact-mode mark.
- In that bounded interval branch, `step_grader._line_matches` requires the entire normalized learner answer to equal one accepted form. This prevents token-subset over-awards when another interval claim is appended, without stripping degree symbols from ordinary angle marks.
- No mark rows, mark totals, thresholds, mastery policies, or Q5.2.2 pool states changed.

## Verification

Focused regression command:

```powershell
& 'C:\Users\Administrator\Desktop\Matric-Maths-Exam-Intelligence\.venv\Scripts\python.exe' -m pytest -q tests/test_2025_p2_q5_2_2_runtime_scoring.py tests/test_s7_2025_p2_q5.py tests/test_answer_matcher.py
```

Final combined result: **22 passed**. The runtime regression checks both official answer forms in ASCII and printed notation through both `math_grader.grade` and the CLI step-feedback dispatch, each earning 2/2. Five nearby incorrect or incomplete domains, including inclusive excluded endpoints and a one-sided interval, do not pass the answer gate and earn 0/2. The contradictory disjunction also does not pass and receives 0/2. A non-interval step-mark regression uses the existing P2 Q6.1 `p=30` row and confirms `p=30°` does not match its accepted form; general answer-grader behavior was left unchanged. The runtime test file alone passed **5 tests**.

The custom step-grader harness was rerun after this scoping change and returned **1,096 passed / 1 failed**. The sole failure is unrelated `2025_P1_Q1.1.5`: `load_steps()` merges 170 duplicate method-B rows for that ID from unrelated CSV files, making its loaded total 175 rather than the expected 5. No unrelated marking CSVs were changed.

## Gate

The ten Q5.2.2 variants remain `draft_only_pending_independent_math_QA`, formative-practice-only, and not mastery-eligible. This runtime compatibility check does not activate them or authorize formal assessment use.
