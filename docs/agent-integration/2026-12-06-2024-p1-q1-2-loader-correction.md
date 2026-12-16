# 2024 P1 Q1.2 loader and method-B correction

**Date:** 2026-12-06  
**State:** Source-corrected in the local shared grader; independent source re-review complete; not deployed.  
**Scope:** Exact answer parsing and the two official five-mark method groups. No mark cap, mastery rule, answer-release policy, or acceptance threshold changed.

## Source and independent review

The authentic exam asks learners to solve `2x + y = 3` and `y² + xy = 2` simultaneously. The DBE memo on printed page 3 gives two methods, each worth five marks. Method B explicitly rearranges to `x = (3 − y)/2`, then substitutes into `y² + xy = 2`, giving `y² + y(3 − y)/2 = 2`, `y² + 3y − 4 = 0`, `y = −4 or 1`, and the corresponding `x = 7/2 or 1`.

Source hashes:

- Exam PDF `data/raw/exams/2024_nov_p1_exam_maths.pdf`: `E001FE6DF14E38411C7080D21EF207324300ABD8A73AE911F0CC8D8CB8D793C4`.
- Authentic memo PDF `data/raw/memos/2024_nov_p1_memo_maths.pdf`: `7D058FF75597DFAC729E5757121F64D307262FF158A9DFC46C1FB714F5C587D5`.
- The independent QA re-review confirmed the source steps and five one-mark ticks for both A and B. It found that the old B1 `x=3-y` and B2 `y²+(3-y)²=2` rows were mathematically inconsistent with the memo.

## Changes

1. `m_coordinate_pair` now accepts source-loaded labelled pairs with a comma or whitespace between `x` and `y`, including `x = 7/2 y = -4 or x = 1 y = 1`. It still compares complete ordered pairs, permits pair-order changes, and rejects wrong, missing, extra, or zero-denominator coordinates.
2. The shared 2024 P1 step-mark CSV now uses the memo's correct B1 and B2 forms. It also accepts the memo-equivalent cleared-denominator form for B2.
3. The custom `tests/test_step_grader.py` B-route case now uses the source method.
4. `tests/test_2024_p1_q1_2_loaded_coordinate_answers.py` loads the actual question answer, checks fractional/decimal and reordered pairs, rejects unsupported pairs, verifies A and B each earn 5/5, and confirms combined A+B evidence remains capped at the best 5-mark method.

The exact pre-change CSV was preserved at `reports/quality-gates/variant-pool-recovery/memo_step_marks_2024_P1.pre-q1-2-method-b-correction.csv`, SHA-256 `D5987058773BF5F763B030F63A0F542FC8FD11D0CA1F6FB0DE2A394C9B5747C8`. The corrected CSV hash is `558F967149D14E72C08374605C204C7D6A68FA7063FD7E4671D034BA0716B19E`.

## Verification

- `pytest -q tests/test_math_grader_coordinate_fractions.py tests/test_2024_p1_q1_2_loaded_coordinate_answers.py`: **6 passed**.
- `pytest -q tests/test_s7_2024_p1_q1.py tests/test_2024_p1_q1_2_loaded_coordinate_answers.py`: **9 passed** in 160.53 seconds, including the isolated synthetic Q1 scenario tests.
- The custom `python tests/test_step_grader.py` corpus harness reports **1,066 passed, 31 failed** of 1,097 cases. Both 2024 P1 Q1.2 method A and method B cases pass. The 31 listed failures are other question IDs; this harness imports `step_grader` directly and does not invoke the changed coordinate matcher. The failures remain open and were not changed as part of this correction.
- Independent QA re-reviewed the source mapping and exact correction but did not run tests.

## Remaining evidence note

The existing Q1.2 ledger entry still cites the wrong memo-row label (`2024_P1_Q1.1.2 official algebra/proof method`) and has no pinned exam/memo PDF hashes. That historical metadata was left untouched. The step rubric awards x-root and y-root sets separately, matching the memo's separate ticks; the final-answer matcher enforces the ordered coordinate pairs.

No original paper, memorandum, historical ledger, or production database was modified. The local question grader remains subject to the repository's other test failures and existing activation/registry gates.
