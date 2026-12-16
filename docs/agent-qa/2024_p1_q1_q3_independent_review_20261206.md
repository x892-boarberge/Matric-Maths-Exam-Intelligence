# 2024 P1 Q1–Q3 Independent Content Review

**Review date:** 2026-12-06  
**Purpose:** Read-only independent review of the current 2024 Mathematics Paper 1 Q1–Q3 content, question identities, mark allocations, Q3.2/Q3.3 variant packages, and Q1.2 answer-form compatibility.  
**Current state:** No question content, grader, variant, source, test, recovery, or activation file was changed. No pool was activated or trimmed.

## Review basis and source identity

The official examination PDF in the repository is `data/raw/exams/2024_nov_p1_exam_maths.pdf` (SHA-256 `E001FE6DF14E38411C7080D21EF207324300ABD8A73AE911F0CC8D8CB8D793C4`). I visually inspected its rendered pages 3 and 4 in `data/processed/diagrams/pages/2024_P1_p03.png` and `2024_P1_p04.png`.

The repository's DBE November 2024 P1 marking-guidelines PDF is `data/raw/memos/2024_nov_p1_memo_maths.pdf` (SHA-256 `7D058FF75597DFAC729E5757121F64D307262FF158A9DFC46C1FB714F5C587D5`). Memo page references below are the printed pages and are corroborated by `data/processed/extracted_text_v2/2024_nov_p1_memo_maths.txt`. I did not independently validate these local PDFs against a separately downloaded DBE copy.

| Question | Official exam page | Memo pages | Official subquestions / marks |
|---|---:|---:|---:|
| Q1 | 3 | 2–3 | 7 / 27 |
| Q2 | 3 | 4 | 4 / 14 |
| Q3 | 4 | 5 | 3 / 10 |

## Independent mathematical and content findings

### Q1

The seven current template entries total 27 marks and match the paper: Q1.1.1 (2), Q1.1.2 (4), Q1.1.3 (4), Q1.1.4 (5), Q1.1.5 (4), Q1.2 (5), and Q1.3 (3). The official memo's per-method mark totals match those allocations.

Independent anchor checks:

- Q1.1.1: `x(x−3)=0` gives `x=0,3`.
- Q1.1.2: `2x²−4x+1=0` gives `(4±√8)/4`, hence `1.71` and `0.29` to two decimals.
- Q1.1.3: roots `−1,3`; the quadratic is positive outside them, so `x<−1` or `x>3`.
- Q1.1.4: with `u=2ˣ>0`, `u²−4u−32=0=(u−8)(u+4)`; `u=−4` is impossible, so `x=3`.
- Q1.1.5: squaring gives candidates `0,−6`; substitution in the original equation rejects `−6`, leaving `x=0`.
- Q1.2: substituting `y=3−2x` gives `2x²−9x+7=0`, so the solution set is `(x,y)=(7/2,−4)` and `(1,1)`. Both points satisfy both original equations.
- Q1.3: the product telescopes to `(n+1)/2`; for the stated integer domain `n≥2`, this is integral exactly for odd `n≥3`.

Template/playbook question keys, playbook question IDs, skill IDs, referenced teaching-objective identities, and current Q1 variant source-question/subquestion/skill metadata agree in the static cross-asset check. The seven Q1 pools each currently contain 30 variants. No Q1 pool was altered by this review.

**Q1.2 answer-form blocker (NOT_VERIFIED at runtime):** the canonical answer in `data/processed/memo_answers/memo_answers_2024_P1.csv` uses the fractional coordinate `x=7/2`. The active matcher list in `src/tutor/math_grader.py` includes `m_coordinate_pair` (lines 399–406), whose labelled-pair regex accepts integer/decimal tokens and requires the `x=...,y=...` form; it does not parse `7/2`. The numeric multi-root and fraction/decimal matchers explicitly decline labelled coordinate pairs. A second helper, `m_coordinate_pair_labelled` (line 840), is not included in `ALL_MATCHERS` (lines 586–599) and also does not parse fractions or sort pairs. The Q1 tests assert the loaded expected string and test step-based scenarios, but do not exercise answer-only `grade()` inputs using a fractional/decimal equivalent or swapped pair order (`tests/test_s7_2024_p1_q1.py`, lines 29–32 and 140–175). This is a concrete static compatibility gap; runtime results remain untested here. Keep the requested loader fix as a separate shared-grader change with regressions for both pairs, swapped pair order, fraction/decimal equivalence, and unsupported pairs.

### Q2

The four template entries total 14 marks and match the paper: Q2.1.1 (2), Q2.1.2 (4), Q2.2.1 (3), and Q2.2.2 (5). Memo mark totals align for each official method. Template and playbook subquestion IDs and skills agree. Q2 currently has no per-subquestion variant-pool files in the variant-pool directory; this review did not generate any.

Independent anchor checks:

- Q2.1.1: `S₂₀ = 20/2[2(7)+19(5)] = 1,090`.
- Q2.1.2: `Tₙ=5n+2`; the added terms are indices 21–75 and sum to `S₇₅−S₂₀=14,400−1,090=13,310`. The official alternate shifted index uses `k=1…55` and terms `5k+102`; `55/2(107+377)=13,310`.
- Q2.2.1: the 98th first difference is `2(98)−1=195`, so `T₉₈=9,632−195=9,437`.
- Q2.2.2: second difference `2` gives `a=1`; `3a+b=1` gives `b=−2`; `T₃=32` gives `c=29`. Thus `Tₙ=n²−2n+29`.

The reported `a_disp` repair is present in the template: its only value is the empty string, while the answer expression is `T_n = {a_disp}n^2 {b_terms} {c_terms}` (`template_2024_P1_Q2.json`, lines 110–128). The existing regression asserts the rendered expected answer is `T_n = n^2 - 2n + 29` (`tests/test_2024_p1_q2_content.py`, lines 32–55). This is statically coherent and removes the erroneous `1n^2`; the render test was not executed in this review.

### Q3

The three template entries total 10 marks and match the paper: Q3.1 (2), Q3.2 (4), and Q3.3 (4). Their source references point to exam page 4 and memo page 5. The template/playbook IDs and skills align. The original page-4 diagram is retained as the supplied examination diagram.

Independent anchor checks:

- Q3.1: each new radius is half the previous one. `r₁=6`, `r₂=3`, `r₃=1.5 cm`, a positive radius matching the memo.
- Q3.2: area ratio is `(1/2)²=1/4`; `S₁₀=36π(1−(1/4)¹⁰)/(1−1/4)=150.796…`, hence `150.80 cm²` to two decimals.
- Q3.3: target radius is `(3/128)/2=3/256`. Solving `6(1/2)^(n−1)=3/256` gives `(1/2)^(n−1)=1/512=(1/2)^9`, so `n=10`.

The current Q3.2 and Q3.3 pools each have 30 unique, stable variant IDs and 30 unique question prompts, all linked to `2024_P1_Q3` and their correct subquestion/skill. A separate PowerShell recomputation verified 30/30 Q3.2 answers against the finite geometric-sum formula and its simplified equivalent, and 30/30 Q3.3 diameter/index relationships. Each variant in each pool has method groups A and B with four marks per group. All tested radii and target diameters are positive. The stated pre-repair recovery files both exist:

- `reports/quality-gates/variant-pool-recovery/2024_P1_Q3.2_pool.pre-repair.json` (SHA-256 `712362B05ACB30133FB07AB2DE56505538475E5D5601368A4B948599DE2160E7`)
- `reports/quality-gates/variant-pool-recovery/2024_P1_Q3.3_pool.pre-repair.json` (SHA-256 `2E886DD57CA6A71D52FA6014D6CFEEE061BD2C0337764451900E5904E27219F1`)

The current pool hashes are `45459CBA5A408276C5E740F0706129611050C462CD8E8795E20BA1EF21648DB5` for Q3.2 and `4C5328A249B661BF04BBD5161ED93420B093B9E8E6221E770BD47DFA16E44AFB` for Q3.3. No variant was removed, reselected, or activated.

For a reproducible content snapshot, the Q1/Q2/Q3 template SHA-256 values are respectively `A85E39B409FEFDC30428C353D7EE6D23C60CAFF22F63197745006D86DA008B94`, `1C97D98FD4D7695BEEA3774526563527FC298CCC5ED35CD8BB720BDBFF91986C`, and `6BC887EA9C1A95D4DA0A3EE63CCB02DD27159593743A14585E80409A38376C65`. Corresponding playbook hashes are `A2605B9F877D697E8364E7C054F8681EABE1232E3683F1132C8B0650B73F7752`, `6A45FC3472F5B9A6DEE5F09A171AA6E93481CCE29FA80541BAF0F8FDC083C883`, and `E39EC5664A4266E5EE7131EB191289946AE81C03E4EC70370F30598626E134C8`. The Q1 memo-answer CSV is `20731070E2E2CE5FC0081FF69D017F079C238545C7C7CBF8EB40C3AC479BEE53`; the 2024 P1 step-mark CSV is `D5987058773BF5F763B030F63A0F542FC8FD11D0CA1F6FB0DE2A394C9B5747C8`.

**Q3.2 alternative-method scope:** the current pool has the official geometric-series route and a simplified closed-form route `(4πr²/3)(1−1/4^10)`. The latter is algebraically equivalent and totals four marks, but its per-step split is authored rather than separately specified in the DBE memo. I found no explicit sigma-notation (`Σ`/`sigma`) route in the current Q3.2 pool, playbook, or focused test. If “sigma alternative” means a specific explicit summation route, its implementation is **NOT_VERIFIED**; if it refers to the simplified finite geometric sum, that route is present.

**Q3.3 ordinal rendering defect:** the final-answer forms contain JSON text such as `The 5\th circle`. JSON decodes `\t` as a tab, yielding “The 5<TAB>h circle,” rather than “The 5th circle.” A static scan found this in both method groups for all 30 variants (60 malformed verbal forms, zero correct `…th circle` forms). The parallel `n=5` through `n=34` forms are intact, so the numeric answer route remains. Add a test for each ordinal rendering and remove control characters from the final-answer forms before using the prose alternative for marking.

## Verification performed

| Check | Result |
|---|---|
| Visual examination source review | Exam p.3 (Q1/Q2) and p.4 (Q3) inspected. |
| Static cross-asset audit | 14 Q1–Q3 subquestions; 0 mismatches in template/playbook IDs, skills, referenced objective scope, source mappings, or official method mark totals. |
| Independent anchor calculations | Q1, Q2, and Q3 values above recomputed directly from the printed prompts and memo methods. |
| Q3.2 pool arithmetic and blueprints | 30/30 answers; A/B method totals 4/4 marks for all 30. |
| Q3.3 pool arithmetic and blueprints | 30/30 answers; A/B method totals 4/4 marks for all 30; all 60 verbal ordinal forms contain a tab defect. |
| Recovery files | Both required pre-repair files present; hashes recorded above. |
| Python test suites | **Not run.** `configurePythonEnvironment` and `getPythonExecutableCommand` both returned `Codex tool call for unknown thread`; no Python/pytest command was executed. |
| Historical author suite | The 23-pass/1-fail result and registry-availability blocker are reported historical results only; not rerun or independently certified here. |

The independent static checks used PowerShell parsing, hashing, mark-sum reconciliation, and formula recomputation. They do not establish runtime scoring, loader behavior, activation eligibility, or end-to-end exam readiness.

## State, risks, dependencies, and integration contract

- **State:** content and question identities are coherent for the requested scope, but Q1.2 fraction-pair matching and Q3.3 verbal ordinal scoring need correction and runtime regression before assessment use. Q3.2 explicit sigma notation remains unresolved if it is a required method.
- **Risks:** existing tests and successful static recomputation do not show that the live answer matcher awards intended forms. The Q3.3 numeric form mitigates but does not remove the malformed verbal form. Alternate-method allocations are not all verbatim DBE splits.
- **Dependencies:** a working configured Python test environment; a bounded shared Q1.2 coordinate-pair grader correction plus tests; Q3.3 pool regeneration/correction with independent review; clarification of the intended Q3.2 “sigma alternative.” Preserve both pre-repair files.
- **Proposed integration contract:** retain canonical IDs `2024_P1_Qx.y`, official mark totals and the current skills; preserve Q3.2/Q3.3 variant IDs and source links when correcting only the malformed answer forms; validate every variant’s answer and four-mark method totals; do not activate or trim pools based on this report. Keep Q1.2 scoring fail-closed/NOT_VERIFIED for fractional or reordered pair forms until shared-matcher regressions pass.

## Exact file list

**Created by this QA review:**

- `docs/agent-qa/2024_p1_q1_q3_independent_review_20261206.md`

**Read-only evidence inspected:**

- `data/raw/exams/2024_nov_p1_exam_maths.pdf`
- `data/raw/memos/2024_nov_p1_memo_maths.pdf`
- `data/processed/diagrams/pages/2024_P1_p03.png`
- `data/processed/diagrams/pages/2024_P1_p04.png`
- `data/processed/extracted_text_v2/2024_nov_p1_memo_maths.txt`
- `data/processed/memo_answers/memo_answers_2024_P1.csv`
- `data/processed/memo_step_marks/memo_step_marks_2024_P1.csv`
- `data/processed/tutor/question_templates/template_2024_P1_Q1.json`
- `data/processed/tutor/question_templates/template_2024_P1_Q2.json`
- `data/processed/tutor/question_templates/template_2024_P1_Q3.json`
- `data/processed/tutor/playbooks/2024_P1_Q1.json`
- `data/processed/tutor/playbooks/2024_P1_Q2.json`
- `data/processed/tutor/playbooks/2024_P1_Q3.json`
- `data/processed/tutor/variant_pools/2024_P1_Q1.1.1_pool.json`
- `data/processed/tutor/variant_pools/2024_P1_Q1.1.2_pool.json`
- `data/processed/tutor/variant_pools/2024_P1_Q1.1.3_pool.json`
- `data/processed/tutor/variant_pools/2024_P1_Q1.1.4_pool.json`
- `data/processed/tutor/variant_pools/2024_P1_Q1.1.5_pool.json`
- `data/processed/tutor/variant_pools/2024_P1_Q1.2_pool.json`
- `data/processed/tutor/variant_pools/2024_P1_Q1.3_pool.json`
- `data/processed/tutor/variant_pools/2024_P1_Q3.1_pool.json`
- `data/processed/tutor/variant_pools/2024_P1_Q3.2_pool.json`
- `data/processed/tutor/variant_pools/2024_P1_Q3.3_pool.json`
- `reports/quality-gates/variant-pool-recovery/2024_P1_Q3.2_pool.pre-repair.json`
- `reports/quality-gates/variant-pool-recovery/2024_P1_Q3.3_pool.pre-repair.json`
- `data/processed/tutor/teaching_objectives/` entries referenced by these three playbooks
- `src/tutor/math_grader.py`
- `tests/test_s7_2024_p1_q1.py`
- `tests/test_s7_2024_p1_q3.py`
- `tests/test_2024_p1_q2_content.py`
- `tests/test_2024_p1_q1_q3_dbe_provenance.py`
