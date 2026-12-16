# Independent QA — 2022 November Mathematics P1 Q1–Q3

**Review date:** 2026-12-06  
**Reviewer:** tanaka_qa  
**Purpose:** Independently check the new 2022 P1 Q1–Q3 anchor content against the original DBE examination and authentic memorandum. This is a read-only mathematical/source review; it is not runtime marking QA, activation approval, or an educational-effectiveness claim.

## Current state

**Source finding:** The reviewed answers, question mark totals, and principal memorandum methods are consistent with the official DBE source. One non-mathematical transcription difference appears in Q1.4: the exam prints a square root, while the template displays the equivalent exponent form. The Q1.2 playbook identifies all four official routes, but its full worked demonstration expands only Methods A and B; C and D are summarized. Those two routes are mathematically valid and receive their own five-mark route in the memorandum.

**Content state:** Formative draft only. All 15 template/playbook/objective identity, skill, and mark joins checked in a read-only parse were consistent. No runtime, marking engine, CLI, or activation test was run, as instructed. Q1.2 runtime alternative loading is **NOT_VERIFIED**. Q3 shared-loader mapping remains **BLOCKED** pending separate reconciliation of its indexed rows. No source-index or memo-step CSV was used as source authority.

## Sources and provenance

Primary source documents:

- Local original examination: `data/raw/exams/2022_nov_p1_exam_maths.pdf` — SHA-256 `4ACCF6359531A294ED93EFD23B6190FD857928CB86FA290543EFD4380C3551BC`.
- Local original memorandum: `data/raw/memos/2022_nov_p1_memo_maths.pdf` — SHA-256 `CEEF63FFDD41E709990DF8B81FCAFB4893745A5E7E9F2CA56516D4C72F70AE2A`.
- [Official DBE November 2022 Mathematics P1 examination](https://www.education.gov.za/Portals/0/CD/2022NovExams/Non-Languages%20Nov%202022%20PDF/Mathematics/Mathematics%20P1%20Nov%202022%20Eng.pdf?ver=2023-02-02-114231-000).
- [Official DBE November 2022 Mathematics P1 marking guidelines](https://www.education.gov.za/LinkClick.aspx?fileticket=gytAGGPYSc8%3D&mid=12681&portalid=0&tabid=4682).

Exam page references below use the page numbers printed on the examination. Memorandum references use the page numbers printed on the official marking guidelines.

## Coverage and source totals

The exam instructions state that the paper contains 10 questions. This review covers Q1–Q3 only.

| Official question | Printed exam page | Official subquestions | Printed mark total | Recomputed draft mark total | Printed memo pages |
|---|---:|---:|---:|---:|---:|
| Q1 | 3 | 7 | 25 | 25 | 3–6 |
| Q2 | 3 | 4 | 14 | 14 | 7–8 |
| Q3 | 4 | 4 | 10 | 10 | 9 |
| **Reviewed total** | — | **15** | **49** | **49** | — |

The 15 reviewed subquestions are Q1.1.1–Q1.1.4, Q1.2–Q1.4; Q2.1.1–Q2.1.3 and Q2.2; and Q3.1–Q3.4. The subquestion counts and mark totals agree with the official source and the current draft assets.

## Mathematical and marking review

| Subquestion | Independent result | Source/memo review |
|---|---|---|
| Q1.1.1 | `x = 2` or `x = -2` | Both factors set to zero; 2 marks, one for each root. |
| Q1.1.2 | Roots `(3 ± √7)/2`, approximately `2.82` and `0.18` | Quadratic formula with both roots rounded to two decimal places; 3 marks. |
| Q1.1.3 | `x < -9` or `x > 10` | Standard form, factorisation/critical values, and positive outside intervals; strict endpoints excluded; 4 marks. |
| Q1.1.4 | `x = 9` or `x = 16` | Isolate the radical, square, solve, and check; the memo also accepts `t = √x`, `t ≥ 0`; 4 marks. |
| Q1.2 | `(x,y) = (2,2)` or `(-1,-4)` | Four distinct official substitution routes, each carrying 5 marks; details below. |
| Q1.3 | `5^n(2−5+25) = 22·5^n = 2(11·5^n)`, hence even | Exponent-law rewrite, common factor, and evenness explanation; 3 marks. |
| Q1.4 | `x = -2`, `y = -2` | Prime-base comparison produces each value; 4 marks. The answer satisfies the printed equation. |
| Q2.1.1 | `r = 2` | `14r^5 = 448`; memo awards 2 marks and notes answer-only full credit. |
| Q2.1.2 | 7 additional terms (13 total) | `S_6 = 882`; remaining sum `113792 = 896(2^m−1)`, so `m=7`. The memo also accepts the total-term route; 4 marks. |
| Q2.1.3 | `r = 1/2`, so `S∞ = 448/(1−1/2) = 896` | The memo allocates 1 mark for the ratio, 1 for substitution into the infinite-sum formula, and 1 for the result; 3 marks. The convergence condition is sound teaching support but is not a separate mark in the listed allocation. |
| Q2.2 | `(k+1)^2/6 = 121/6`, hence `k=10` | Both official AP-sum approaches lead to `k=10`; 5 marks. |
| Q3.1 | `T₂−T₁ = b+3 = 7`, so `b=4` | Memo also accepts `3a+b=7` with `a=1`; 2 marks. |
| Q3.2 | `T₆₀ = 60²+4(60)+9 = 3849` | 2 marks; the memo explicitly accepts answer only for full marks. |
| Q3.3 | First differences `7,9,11,…`; `T_p = 7+2(p−1)=2p+5` | The printed `T_p` denotes the first-difference sequence in this prompt; the memo explicitly accepts the formula alone; 3 marks. |
| Q3.4 | `2p+5=157` gives `p=76`; the pair is `T₇₆,T₇₇` | The memo accepts the direct `T_(n+1)−T_n` route too; 3 marks. |

### Q1.2: four official substitution routes

The official memo presents each route as an alternative worth 5 marks:

1. Isolate `y=2x−2`, substitute into `xy=4`, solve for `x`, then pair each root with `y`.
2. Isolate `x=y/2+1`, substitute into `xy=4`, solve for `y`, then pair each root with `x`.
3. Use `x=4/y` from the product equation in the linear equation, yielding `y²+2y−8=0`; recover both `x` values.
4. Use `y=4/x` from the product equation in the linear equation, yielding `x²−x−2=0`; recover both `y` values.

Both divisions are valid because `xy=4` rules out `x=0` and `y=0`. All routes yield the same two ordered pairs. The playbook names all four and records five one-mark stages per route. Its narrative demonstration works through A and B, while C and D are described rather than fully expanded. For a complete teachable asset, add their two short algebra chains and explicit nonzero-denominator justification. The template itself contains only one route. This is a documentation/completeness issue, not an answer or source-mark discrepancy.

### Q1.4: exact statement transcription

The official exam prints

`3^(y+1) / 32 = √(96^x)`.

The template writes the right side as `96^(x/2)`. Since `96^x` is positive for real `x`, the two expressions are mathematically equivalent, and the derived answer `x=y=-2` checks in the printed equation. Preserve the radical form in the learner-facing question text, or explicitly record the exponent form as an equivalent working transformation, so the authored prompt remains source-faithful.

## Draft asset consistency

Reviewed draft content and playbooks:

- `data/processed/tutor/question_templates/template_2022_P1_Q1.json` — SHA-256 `A479E51F8036DCFBCA4F349B1C25916670612DF9CB96E470ED9792C519EB8A5E`.
- `data/processed/tutor/question_templates/template_2022_P1_Q2.json` — SHA-256 `E73D162F70FED52D2DC20E7814E23F84B231FE495F2D2FFFFB0C25E5D6908E53`.
- `data/processed/tutor/question_templates/template_2022_P1_Q3.json` — SHA-256 `5B586B84A55FB3FB0CE62E465570F1BD5931EA1C27003B88A76CE84A81E8DBD7`.
- `data/processed/tutor/playbooks/2022_P1_Q1.json` — SHA-256 `283187846964999DF9A650444E65107E01B8F741064224DA62D629F70798AE8B`.
- `data/processed/tutor/playbooks/2022_P1_Q2.json` — SHA-256 `597C0C06F5912957EC1C2993CBE6BA705B449378A3640BEC040BC8D5DC2F28D4`.
- `data/processed/tutor/playbooks/2022_P1_Q3.json` — SHA-256 `ACF277E9862ACE2B4C0D1BC1C076E2DA42073CD82D2F89B2CFF07DA7D9FCFCE5`.

The 15 linked teaching-objective files are:

- `TO_2022_P1_Q1_111_ZERO_PRODUCT.json`
- `TO_2022_P1_Q1_112_FORMULA_ROUNDING.json`
- `TO_2022_P1_Q1_113_STRICT_INTERVALS.json`
- `TO_2022_P1_Q1_114_ISOLATE_SURD.json`
- `TO_2022_P1_Q1_2_SIMULTANEOUS_PAIRS.json`
- `TO_2022_P1_Q1_3_PARITY_PROOF.json`
- `TO_2022_P1_Q1_4_COMMON_BASES.json`
- `TO_2022_P1_Q2_211_GEOMETRIC_RATIO.json`
- `TO_2022_P1_Q2_112_ADDED_TERMS.json`
- `TO_2022_P1_Q2_113_CONVERGENCE.json`
- `TO_2022_P1_Q2_2_SIGMA_INDEX.json`
- `TO_2022_P1_Q3_1_QUADRATIC_DIFFERENCE.json`
- `TO_2022_P1_Q3_2_SIXTIETH_TERM.json`
- `TO_2022_P1_Q3_3_FIRST_DIFFERENCES.json`
- `TO_2022_P1_Q3_4_TARGET_DIFFERENCE.json`

All are under `data/processed/tutor/teaching_objectives/`. A read-only structural comparison found 15/15 subquestion identities, skills, mark totals, and objective joins consistent. This check does not validate runtime loading or scoring.

## Blockers, risks, and dependencies

- **Q1.2 alternative-answer runtime loading: NOT_VERIFIED.** The playbook’s integration note reports incomplete shared-loader coverage. This QA did not inspect the answer-index or memo-step CSVs and does not treat them as authoritative. Reconcile the loader against the four official memo routes, then obtain independent runtime marking QA before activation.
- **Q3 shared-loader mapping: BLOCKED.** The Q3 template itself labels the shared mapping blocked by conflicting exports. Keep it blocked until the indexed rows are independently reconciled against the official memo. This report makes no claim about those exports.
- **Q1.2 route documentation:** C/D should be expanded in the playbook to show the exact quadratic and ordered-pair recovery; no scoring change is recommended.
- **Q1.4 source display:** normalize the question prompt to the printed radical or identify the exponent form as a derived equivalent.
- **Formal marking and activation:** NOT_VERIFIED. Mathematical/source agreement and asset-join consistency are not evidence that a live grader scores partial work correctly. All assets remain `draft_formative_only`.

## Verification record

- Independently recomputed all 15 anchor results and checked each question’s printed mark total and methods against the original DBE exam/memo pages listed above.
- Read-only static join check: **15/15** template/playbook/objective question, skill, and mark links consistent.
- Automated tests: **not run** for this assignment. Runtime loading, partial-credit scoring, CLI behaviour, and activation were explicitly out of scope.
- Files modified by this QA assignment: **only this report**.

## Proposed integration contract

1. Preserve all verified source answers and official mark totals above.
2. Render Q1.4 exactly as printed; keep the exponent rewrite in worked steps.
3. Expand Q1.2 C/D demonstration text without changing official route marks.
4. Reconcile Q1.2 and Q3 shared-loader row mappings against the authentic memorandum before formal scoring. Keep Q3 blocked until that reconciliation is complete.
5. Require separate independent runtime marking review and the project’s existing authenticated activation process. This QA report does not authorize either.
