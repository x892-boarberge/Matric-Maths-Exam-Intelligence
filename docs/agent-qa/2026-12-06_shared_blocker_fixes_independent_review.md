# Independent QA — Shared Blocker Fixes (2026-12-06)

**Purpose:** Read-only, independent review of the shared Q1.2 coordinate parser change, the 2024 P1 Q3.3 ordinal repair, and the 2025 P1 Q7.3.2 full-precision route update. This is mathematical/source QA, not activation approval.

**Current state:** Q1.2 coordinate equivalence is mathematically bounded by exact coordinate-pair parsing. Q3.3's 60 malformed ordinal forms are corrected, with no semantic drift detected in the before/after comparison. The current Q7.3.2 pool matches an independent calculation for all 30 rows. A source arithmetic discrepancy remains in the official Q7.3.2 alternative route, so source/marking interpretation remains a blocker. No files other than this new report were written by this reviewer.

## Evidence and method

- Checked the local original DBE PDFs by SHA-256 and read the repository's extracted OCR/memorandum text at the cited question pages.
- Independently derived the Q1.2 ordered pairs.
- Compared all 30 Q3.3 active-pool variants with the preserved pre-ordinal-repair snapshot; independently checked each diameter equation using integer cross multiplication.
- Recomputed all 30 Q7.3.2 loan balances by direct monthly recurrence in PowerShell/.NET decimal arithmetic, then compared the one-month final payment with the pool answer. Independently checked the fractional present-value route in double precision; the largest absolute difference from the recurrence balance was `0.0000000313323767`, below the `0.000001` comparison tolerance.
- **Repository test suites were not run by this reviewer.** The configured Python-environment tool returned `unknown thread`; do not attribute the content authors' test results to this independent review.

## 1. 2024 P1 Q1.2 — fractional coordinate matching

**Source:** `data/raw/exams/2024_nov_p1_exam_maths.pdf`, Q1.2, printed page 3; SHA-256 `E001FE6DF14E38411C7080D21EF207324300ABD8A73AE911F0CC8D8CB8D793C4`. The local OCR extraction states `2x+y=3` and `y²+xy=2` at lines 83–87. The official memo, `data/raw/memos/2024_nov_p1_memo_maths.pdf`, SHA-256 `7D058FF75597DFAC729E5757121F64D307262FF158A9DFC46C1FB714F5C587D5`, printed page 3, gives `x=7/2 or x=1`, then `y=-4` and `y=1`, for five marks (extracted text lines 90–100).

Independent derivation:

```text
y = 3 - 2x
(3 - 2x)^2 + x(3 - 2x) = 2
2x^2 - 9x + 7 = 0 = (2x - 7)(x - 1)
(x,y) = (7/2,-4) or (1,1)
```

The changed `m_coordinate_pair` implementation in `src/tutor/math_grader.py` uses exact `Fraction` values for integer, decimal, slash-fraction and MathQuill `\frac`/`\dfrac` scalars; it requires a complete labelled-pair or tuple-pair input, compares the full pair multiset independent of pair order, and has no coordinate tolerance. That is appropriately bounded for the source answer. The new regression file covers fraction and decimal forms, tuple/labelled notation, reordered pairs, LaTeX fraction syntax, and a wrong-coordinate negative case. Further hardening cases worth retaining in the tests are a swapped x/y coordinate, an omitted or extra pair, a zero denominator, and a malformed fraction.

**Scope gate:** This patch edits `src/tutor/math_grader.py`, which is protected read-only in the current stream boundary. Mathematical review does not authorize that write. Treat implementation integration as blocked under that boundary, separately from any project-level owner authorization.

## 2. 2024 P1 Q3.3 — ordinal form repair

**Source:** `data/raw/exams/2024_nov_p1_exam_maths.pdf`, Question 3, printed page 4; same exam SHA as above. The source describes a nested-circle geometric pattern and asks which circle has the specified diameter (OCR lines 140–156; the fraction is poorly extracted). The original official memo resolves the target: starting radii are `6, 3, 3/2, …`; the target radius is half of `3/128`, i.e. `3/256`; it sets `3/256 = 6(1/2)^(n-1)`, obtains `1/512=(1/2)^(n-1)`, and gives `n=10` (memo extraction lines 227–240 and 269–270). This is the source anchor used to check the pattern, not a claim that every synthetic variation is an official examination item.

**Independent checks:** The active pool contains 30 variants. For every row, I verified the exact relation

```text
(target diameter numerator)/(target diameter denominator)
  = 2(initial radius) / 2^(target circle index - 1)
```

by integer cross multiplication, and the expected answer equals that circle index. Result: **30/30 exact geometric matches; 0 parameter/prompt mismatches; 0 answer mismatches**. Generator `_ordinal` handles 11th–13th and the other ordinal suffixes correctly for its range 5–34.

I compared the current pool with `reports/quality-gates/variant-pool-recovery/2024_P1_Q3.3_pool.pre-ordinal-repair.json` (pre-repair SHA-256 `4C5328A249B661BF04BBD5161ED93420B093B9E8E6221E770BD47DFA16E44AFB`). The snapshot contained **60 tab-corrupted ordinal forms** across 30 variants and two routes. The current pool contains zero such forms and 60 correct ordinal forms. Variant identities/order, questions, expected answers, demonstration text, alternatives, parameters, misconception examples, and all other step fields were unchanged in the comparison (**0 unintended differences**).

Current pool SHA-256: `42F4447653877ACFB6163F20A36FA1C2E498FF1982EB02CB13FE9519DB5A5C04`.

**Scope gate:** Both the active pool under `data/processed/tutor/variant_pools/` and its recovery snapshot under `reports/quality-gates/variant-pool-recovery/` are protected read-only locations in the current stream boundary. I did not modify them. The present comparison supports mathematical/ordinal correctness of the post-fix files but does not authorize their integration, activation, or use for formal marking.

## 3. 2025 P1 Q7.3.2 — full-precision final payment

**Source identity:** `data/raw/exams/2025_nov_p1_exam_maths.pdf`, SHA-256 `48F257790CA4400CB9FBA5BBAAF9955DEEB1DFF268F72DA80E8E339CD8E95684`; Q7 is printed page 8. The authentic memo is `data/raw/memos/2025_nov_p1_memo_maths.pdf`, SHA-256 `3CE14CA7F0866F4033906D5A569FF9E039859F020C69A5ADFBC66D5B18110E39`; Q7.3.2 is printed page 14. The exam states a R900,000 loan at 6.8% p.a. compounded monthly, the first three payments missed, then R10,000 monthly repayments; Q7.3.1 gives the 133-month period (exam OCR lines 242–251). Memo p.14 uses `n=129.419…`, the residual after 129 regular payments, and one additional month of interest, concluding **R4,197.21** (memo extraction lines 679–705).

For the official anchor parameters, independent direct recurrence gives:

- Balance after the three missed periods: `R915,386.863766666667`.
- Balance after 129 regular payments: `R4,173.559582437459`.
- After one further month at `i=0.068/12`: `R4,197.209753404605`, rounding to **R4,197.21**.
- Continuous payment period from the unrounded initial balance: `n=129.419033058851…`; the fractional remainder after 129 payments is `0.419033058851…`.

The generated/current route texts carry the same 12-decimal residual in routes A and B, apply the same final monthly-interest step, and retain the official final cent. On all **30/30** active Q7.3.2 rows, direct monthly recurrence reproduced `expected_answer`; current `balance_before_final_unrounded` matched the independently rounded-to-12-decimals residual; and route B's fractional-period PV residual matched the recurrence within the stated tolerance. Current pool SHA-256: `FEE102478859FAAD81A7792296BA849C48CD7D0DE5A4500EA291D28F610D4E6A`.

**Unresolved source arithmetic:** The memo's OR route prints `Balance after 129 months = R4 173,552`, then multiplies by `(1+0.068/12)` and states R4,197.21. Treating that printed intermediate as exact yields `R4,197.202128`, which rounds to **R4,197.20**. The more precise balance from the original inputs yields the official R4,197.21. The revised full-precision route is internally consistent and reproduces the official final answer, but the printed intermediate in the source memo remains inconsistent with that final answer when used literally. A source/marking authority must specify whether the route's displayed intermediate is understood as a rounded approximation to a full-precision value; the pool should remain blocked for official scoring/activation until that discrepancy is dispositioned.

The route tests cover 30-row route structure, score all four marks, compare generator/pool content, and recompute the results, but I did **not** execute them. The test file hash is `2E48A0DDE7B987CEEC3CACA865C929BD77CCDF525AD52D099F5BE69DA854441F`.

**Scope gate:** `data/processed/tutor/variant_pools/2025_P1_Q7.3.2_pool.json` is protected in this stream. QA findings do not authorize integration or activation.

## Verification results

| Check | Result |
|---|---|
| Source PDFs hashed | Verified local byte hashes listed above; source text page mappings checked against OCR/extractions |
| Q1.2 independent algebra | Exact source roots and ordered pairs reproduced |
| Q1.2 parser bounds | Exact pair comparison and full-input matching confirmed by source inspection; repo tests not run by this reviewer |
| Q3.3 ordinal before/after comparison | 60 corrupted forms -> 0; 60 corrected forms; 30 variants and no other semantic field differences |
| Q3.3 exact synthetic diameter equations | 30/30 correct by integer cross multiplication |
| Q7.3.2 direct recurrence | 30/30 final cent answers reproduced independently; route-B maximum absolute residual difference `3.13323767e-8` |
| Focused pytest suites | **Not run by this reviewer**; do not count author runs as independent QA evidence |

## Exact files reviewed

- `data/raw/exams/2024_nov_p1_exam_maths.pdf`
- `data/raw/memos/2024_nov_p1_memo_maths.pdf`
- `data/processed/ocr/text/2024_nov_p1_exam_maths_ocr.txt`
- `data/processed/extracted_text_v2/2024_nov_p1_memo_maths.txt`
- `src/tutor/math_grader.py`
- `tests/test_math_grader_coordinate_fractions.py`
- `scripts/gen_2024_p1_q3_pools.py`
- `tests/test_2024_p1_q3_ordinal_forms.py`
- `data/processed/tutor/variant_pools/2024_P1_Q3.3_pool.json`
- `reports/quality-gates/variant-pool-recovery/2024_P1_Q3.3_pool.pre-ordinal-repair.json`
- `data/raw/exams/2025_nov_p1_exam_maths.pdf`
- `data/raw/memos/2025_nov_p1_memo_maths.pdf`
- `data/processed/ocr/text/2025_nov_p1_exam_maths_ocr.txt`
- `data/processed/extracted_text_v2/2025_nov_p1_memo_maths.txt`
- `scripts/gen_2025_p1_q7_pools.py`
- `data/processed/tutor/variant_pools/2025_P1_Q7.3.2_pool.json`
- `tests/test_s7_2025_p1_q7_official_routes.py`

**New file created:** `docs/agent-qa/2026-12-06_shared_blocker_fixes_independent_review.md` only.
