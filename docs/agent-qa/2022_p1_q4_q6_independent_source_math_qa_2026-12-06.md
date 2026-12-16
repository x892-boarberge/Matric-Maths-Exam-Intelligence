# Independent QA: 2022 Mathematics Paper 1 Questions 4–6

**Review date:** 2026-12-06  
**Review type:** Read-only source and mathematical verification  
**Disposition:** Core answers, question identities and total marks verified. Keep the package draft/formative-only. One Q5.5 source-visual check and exact operational mark-map work remain open.

## Purpose and boundary

Independently compare the newly authored Q4–Q6 templates, playbooks and teaching objectives with the original November 2022 DBE Mathematics Paper 1 and its authentic marking guideline. Recompute the anchor answers, check the subquestion and mark totals, and review the deferred-payment correction in Q6.3.2. The shared `memo_step_marks_2022_P1.csv` was deliberately not used as source evidence because its Q4–Q6 identities are known to point at unrelated questions.

No content, source, grader, CSV, or test file was changed. This review does not authorize activation or operational marking.

## Source identity and inspected files

The protected source files were hash-checked:

| Source | Printed pages inspected | SHA-256 |
|---|---:|---|
| `data/raw/exams/2022_nov_p1_exam_maths.pdf` | 4–7 | `4ACCF6359531A294ED93EFD23B6190FD857928CB86FA290543EFD4380C3551BC` |
| `data/raw/memos/2022_nov_p1_memo_maths.pdf` | 10–15, extracted directly from the PDF with layout-preserving text extraction | `CEEF63FFDD41E709990DF8B81FCAFB4893745A5E7E9F2CA56516D4C72F70AE2A` |

The original examination page images `data/processed/diagrams/pages/2022_P1_p04.png` through `2022_P1_p07.png` were visually checked against the printed question text and displayed question totals. The memo pages were inspected from the exact hashed PDF text extraction; a rendered image of memo page 13 was not available in this review, so no visual-glyph verification is claimed for Q5.5's trigonometric route.

Authored assets reviewed:

- `data/processed/tutor/question_templates/template_2022_P1_Q4.json`
- `data/processed/tutor/question_templates/template_2022_P1_Q5.json`
- `data/processed/tutor/question_templates/template_2022_P1_Q6.json`
- `data/processed/tutor/playbooks/2022_P1_Q4.json`
- `data/processed/tutor/playbooks/2022_P1_Q5.json`
- `data/processed/tutor/playbooks/2022_P1_Q6.json`
- `data/processed/tutor/teaching_objectives/TO_2022_P1_Q4_1_1_ASYMPTOTES.json`
- `data/processed/tutor/teaching_objectives/TO_2022_P1_Q4_1_2_X_INTERCEPT.json`
- `data/processed/tutor/teaching_objectives/TO_2022_P1_Q4_1_3_HORIZONTAL_SHIFT.json`
- `data/processed/tutor/teaching_objectives/TO_2022_P1_Q4_1_4_AXIS_SYMMETRY.json`
- `data/processed/tutor/teaching_objectives/TO_2022_P1_Q4_1_5_RATIONAL_INEQUALITY.json`
- `data/processed/tutor/teaching_objectives/TO_2022_P1_Q4_2_1_Y_INTERCEPT.json`
- `data/processed/tutor/teaching_objectives/TO_2022_P1_Q4_2_2_VERTEX.json`
- `data/processed/tutor/teaching_objectives/TO_2022_P1_Q4_2_3_EXPONENTIAL_PARAMETERS.json`
- `data/processed/tutor/teaching_objectives/TO_2022_P1_Q4_2_4_EXPONENTIAL_RANGE.json`
- `data/processed/tutor/teaching_objectives/TO_2022_P1_Q4_2_5_STRICT_POSITIVITY.json`
- `data/processed/tutor/teaching_objectives/TO_2022_P1_Q5_1_Y_INTERCEPT.json`
- `data/processed/tutor/teaching_objectives/TO_2022_P1_Q5_2_INVERSE.json`
- `data/processed/tutor/teaching_objectives/TO_2022_P1_Q5_3_INTERSECTION.json`
- `data/processed/tutor/teaching_objectives/TO_2022_P1_Q5_4_DISTANCE.json`
- `data/processed/tutor/teaching_objectives/TO_2022_P1_Q5_5_TRIANGLE_AREA.json`
- `data/processed/tutor/teaching_objectives/TO_2022_P1_Q6_1_NOMINAL_RATE.json`
- `data/processed/tutor/teaching_objectives/TO_2022_P1_Q6_2_ORDINARY_ANNUITY.json`
- `data/processed/tutor/teaching_objectives/TO_2022_P1_Q6_3_1_LOAN_PRINCIPAL.json`
- `data/processed/tutor/teaching_objectives/TO_2022_P1_Q6_3_2_DEFERRED_REPAYMENT.json`

## Coverage and mark reconciliation

| Official question | Official subquestions present | Printed total | Sum of template marks | Result |
|---|---:|---:|---:|---|
| Q4 | 10 | 20 | 20 | Match |
| Q5 | 5 | 13 | 13 | Match |
| Q6 | 4 | 14 | 14 | Match |
| **Q4–Q6** | **19** | **47** | **47** | **Match** |

The 19 question-to-playbook objective references resolve to 19 objective files. A read-only consistency check found no missing objective, question-identity mismatch, skill-ID mismatch, or exam/memo source-hash mismatch.

## Independent answer and method checks

### Q4 — Functions (exam pp. 4–5; memo pp. 10–11)

- **4.1.1:** The hyperbola asymptote intersection is −p = 1 and q = 2, so **p = −1, q = 2**.
- **4.1.2:** Set (1/(x-1)+2=0): (x=1/2); the intercept is **(1/2, 0)**.
- **4.1.3:** (g(x)=h(x+3)), so (x+3=1/2); **x = −5/2**.
- **4.1.4:** (y=x+t) passes through (1,2); **t = 1**.
- **4.1.5:** The printed inequality is (-2 ≤ 1/(x-1)). Sign analysis of ((2x-1)/(x-1)≥0), excluding the pole, gives **(x≤1/2) or (x>1)**. The equality endpoint at 1/2 is included; 1 is excluded.
- **4.2.1:** (f(0)=-5), hence **the y-coordinate of C is −5** and the exponential asymptote parameter is q = −5.
- **4.2.2:** The vertex of (x^2-4x-5) is **D=(2,−9)**.
- **4.2.3:** Since D lies on (g(x)=a2^x+q), (-9=4a-5), giving **a=−1, q=−5**.
- **4.2.4:** With a<0 and horizontal asymptote y=−5, the range is **y<−5**.
- **4.2.5:** The minimum of f is −9. For (f(x)-k>0) for every x, **k<−9** (strict).

Each template mark value agrees with the printed subquestion allocation and the playbook answer/method statements agree with the memo's routes, including answer-only full marks where the memo states that rule.

### Q5 — Inverse functions and triangle area (exam p. 6; memo pp. 12–13)

- **5.1:** (g(0)=6), so **B has y-coordinate 6**.
- **5.2:** Swap x and y in (y=2x+6), then solve: **(g^{-1}(x)=x/2-3)**. The memo allows answer-only full marks.
- **5.3:** Equating g and its inverse gives **A=(−6,−6)**. The fixed-point route (x=y), followed by solving (x=2x+6), is also valid and is present in the memo.
- **5.4:** From A=(−6,−6), B=(0,6), **AB=√180=6√5≈13.42**.
- **5.5:** C=(6,0), so the exact triangle area is **54 square units**. Independent checks:
  - Base-height: (BC=6√2), midpoint of BC is (3,3), altitude from A is (9√2), so area (=54).
  - Split at D=(−3,0): DC=9 and the two perpendicular heights to the x-axis are each 6, giving (27+27=54).
  - Coordinate determinant/shoelace also gives 54; it is correctly described in the authored playbook as a mathematically valid teaching alternative, not an extracted official memo route.

**Trigonometric-route finding:** Direct text extraction from authentic memo p. 13 reads the route as \tan(∠BDC)=2, \tan(∠DCA)=1/2, ∠DAC≈36.86°, then (\tfrac12\sqrt{180}\sqrt{180}\sin(36.86^\circ)≈53.99), reported as 54 units². These relationships are mathematically consistent with the source coordinates: ∠BDC≈63.43°, ∠DCA≈26.57°, and the angle difference at A is ≈36.86°. However, the angle glyphs and diagram annotations on memo p. 13 were not visually checked here. Therefore the *mathematics is independently consistent*, but the precise printed angle-label transcription remains **NOT_VERIFIED visually**. Keep this route out of formal marking until an independent reviewer visually checks memo p. 13 and transcribes its per-step ticks. The playbook already carries the appropriate caution; preserve it.

The memo has three complete five-mark routes (base-height, trigonometric, and area-additivity). The authored playbook's explicit five-mark breakdown is for the base-height route; the other routes are stated separately. Do not infer an operational scoring blueprint for the trig route from its presence in `official_routes` alone.

### Q6 — Finance (exam p. 7; memo pp. 14–15)

- **6.1:** There are 8 quarterly periods and the quarterly rate is m/400. Solving (13,459=12,000(1+m/400)^8) gives **m≈5.7784%, i.e. 5.78% p.a.**
- **6.2:** Twelve deposits occur at month ends, January through December. With (i=0.075/12), the ordinary-annuity future value is **R12,421.2158≈R12,421.22**, below R13,000 by R578.78; the conclusion is **no**.
- **6.3.1:** The borrowed 85% of R250,000 is **R212,500**.
- **6.3.2:** The memo and printed wording support the correction. Month 0 is the grant; the first repayment is at month 6 and the term endpoint is month 72. The ordinary-annuity present value is one period before its first payment, at month 5. Thus the loan accrues for **five months**, not six:
  - (i=0.13/12).
  - (A=212,500(1+i)^5=R224,262.5254...), displayed as R224,262.53.
  - Payments at months 6 through 72 inclusive: **72-6+1=67 payments**.
  - (A=x[1-(1+i)^{-67}]/i), so (x=R4,724.9626...), displayed as **R4,724.96 per month**.

The five-month accumulation, 67-payment count and answer match the memo p. 14 route and the authored corrected solution. A six-month accumulation combined with the same 67-payment annuity gives about R4,776.15, so it is not an equivalent expression of the same valuation date. Preserve full precision in the calculation and round the reported instalment at the end.

## Findings and status

1. **SOURCE_VERIFIED:** Q4–Q6 identities, subquestion coverage and printed mark totals match the original examination. Exact PDF hashes are pinned above and repeated consistently in the templates, playbooks and objectives.
2. **MATHEMATICALLY_VERIFIED:** All 19 anchor results and the stated solution routes above recompute correctly. The Q6.3.2 five-month/67-payment correction is correct.
3. **NOT_VERIFIED:** Q5.5's exact trigonometric angle labels have not received visual source-page confirmation. Its equations and resulting area are mathematically consistent with the verified coordinates, but the source glyph reading and that route's per-step award mapping still require direct memo-page review.
4. **NOT ACTIVATION READY:** All three templates remain `draft_formative_only` with shared marking identity mismatch blocks. This review does not clear that blocker, validate the shared step-mark CSV, or activate assessment use.

## Verification and tests

- Recomputed answers independently from the exact examination/memo source and elementary algebra, coordinate geometry, trigonometry and annuity equations.
- Read-only objective-reference check: **19 links checked; 0 missing files; 0 identity, skill or source-hash mismatches**.
- Automated tests run by this QA reviewer: **none**. The parent integrator reports the combined author suite as 8 passed; that result is recorded as author testing only, was not rerun here, and is not independent QA evidence.

## Risks, dependencies and proposed integration contract

- **Risk:** A text extractor can lose or misplace angle symbols in memo p. 13. Do not convert the trig route into formal step marks without visual transcription and a second independent mathematics review.
- **Risk:** The CSV mapping is explicitly excluded because its identities are known to be mismatched. Any runtime marking must use canonical `2022_P1_Q4.*` / `Q5.*` / `Q6.*` identities and source-verified ticks, not row position or text similarity.
- **Dependency:** Render or open the authentic hashed memo page 13 and verify the Q5.5 angle labels and all five ticks for each alternative method. Confirm the five Q6.3.2 ticks directly against memo p. 14 before any operational scoring package is proposed.
- **Proposed integration contract:** Retain these assets as draft/formative. An eventual marking package should join by canonical question/subquestion ID, exact exam and memo hashes, explicit mark cap, and individually reviewed method/answer criteria. Each alternative solution must have a source-supported mark map or be labelled valid mathematical teaching only; no shared CSV fallback and no activation through a test-only flag.

**Review authored by:** Independent QA, read-only scope.  
**Review file:** `docs/agent-qa/2022_p1_q4_q6_independent_source_math_qa_2026-12-06.md`
