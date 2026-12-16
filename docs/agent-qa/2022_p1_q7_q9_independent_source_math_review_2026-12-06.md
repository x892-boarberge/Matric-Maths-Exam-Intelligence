# Independent source and mathematics QA: 2022 P1 Q7–Q9

**Date:** 2026-12-06  
**Scope:** Read-only review of authored templates, playbooks, teaching objectives and focused content test against the original November 2022 DBE Mathematics Paper 1 and authentic memorandum.  
**Status:** Source identities, subquestion coverage, totals, anchor answers and the Q9.2 memo alternative are verified. The content remains draft/formative-only and is not certified for runtime marking or activation.

## Purpose and boundaries

Check each Q7–Q9 item, expected answer, worked route, mark total and objective/source join against the official documents. Give special attention to whether the memorandum's Q9.2 label has been mistaken for another exam question, and whether the corrected Q8 marks and Q8.3.2 boundary answer match the printed sources.

This review did not modify content, source files, marking CSVs, graders or tests. The shared `memo_step_marks_2022_P1.csv` was not used. No tests were executed by QA; the focused test was inspected as code only.

## Source identity

| Authoritative source | Printed pages used | SHA-256 |
|---|---:|---|
| `data/raw/exams/2022_nov_p1_exam_maths.pdf` | 7–9 | `4ACCF6359531A294ED93EFD23B6190FD857928CB86FA290543EFD4380C3551BC` |
| `data/raw/memos/2022_nov_p1_memo_maths.pdf` | 15, 18–20 | `CEEF63FFDD41E709990DF8B81FCAFB4893745A5E7E9F2CA56516D4C72F70AE2A` |
| `data/raw/diagnostic_reports/2022_maths_diagnostic_part1.pdf` | Cited by the objectives; not used to certify mathematical answers | `1236F2BE498F82CB0FD1D2DD8056191EAF343CA20CB8071C6684690C7940E296` |

Exam pages 7–9 were visually reviewed from the page renders corresponding to the exact source PDF. Memo pages were read from direct layout-preserving extraction of the exact hashed PDF. No separate DBE diagnostic claims were evaluated for correctness in this mathematics review.

## Coverage and marks

| Exam item | Content subquestion IDs | Count | Printed marks | Template mark sum | Result |
|---|---|---:|---:|---:|---|
| Q7 | 7.1, 7.2, 7.3 | 3 | 12 | 12 | Match |
| Q8 | 8.1, 8.2.1, 8.2.2, 8.3.1, 8.3.2 | 5 | 17 | 17 | Match |
| Q9 | 9.1 (normalized content identity for the single Q9 item) | 1 | 8 | 8 | Match |
| **Total** |  | **9** | **37** | **37** | **Match** |

The objective links resolve **9/9** with no missing files, question-ID mismatches, skill mismatches, or exam/memo/diagnostic source-hash mismatches. Exam and memo page metadata is: Q7 exam p. 7 / memo p. 15; Q8 exam p. 8 / memo pp. 18–19; Q9 exam p. 9 / memo p. 20.

## Mathematical and marking review

### Q7 — Differentiation (exam p. 7; memo p. 15)

- **7.1, 5 marks:** For (f(x)=x^2+x), (f(x+h)-f(x)=2xh+h^2+h); divide by h and take (h\to0), giving **(f'(x)=2x+1)**. The authored demonstration and its first-principles progression are correct.
- **7.2, 3 marks:** Termwise differentiation gives **(f'(x)=10x^4-12x^3+8)**. The three term marks match the memo.
- **7.3, 4 marks:** (g'(x)=3ax^2+6x+b), (g''(x)=6ax+6). A minimum of (g') at (x=-1) implies (g''(-1)=0), so a=1; this makes the vertex of (g') a minimum. Then (g''(x)=6x+6>0) exactly when **x > -1**. The point's ordinate (-7) does not mean (g''(-1)=-7); the playbook correctly warns against that inference.

### Q8 — Derivative graph and cubic (exam p. 8; memo pp. 18–19)

The printed allocations are **8.1=6, 8.2.1=3, 8.2.2=5, 8.3.1=1, 8.3.2=2**, total 17. Both template and playbook allocations match those printed marks.

- **8.1:** The roots of (f'(x)=mx^2+nx+k) are (-1/3) and 1, and (f'(0)=1). Thus (f'(x)=m(x+1/3)(x-1)); the point (0,1) gives m=-3, and expansion gives n=2, k=1. The alternate system (k=1, m+n=-1, m-3n=-9) gives the same values. Both methods are mathematically correct and have six listed mark criteria in the authored asset.
- **8.2.1:** The turning-point x-coordinates are the zeros of the supplied (f'): (-1/3,1). Substitution in (f(x)=-x^3+x^2+x+2) gives (f(-1/3)=49/27) and (f(1)=3). Hence **((-1/3,49/27)) and ((1,3))**.
- **8.2.2:** (f(x)=(x-2)(-x^2-x-1)). The quadratic factor has discriminant (-3), so x=2 is the only real root. The y-intercept is (0,2); the turning points are those above; the negative leading coefficient means the curve rises to the left and falls to the right. These agree with the five requested graph marks.
- **8.3.1:** (f'(x)=-3x^2+2x+1) has symmetry axis (x=-2/(2\cdot-3)=1/3). Equal-height points on this symmetric parabola have tangents whose intersection lies on that axis, so **a=1/3**; this also matches the memo route (f''(a)=0).
- **8.3.2:** The vertex ordinate of (f') is (4/3). Writing (f'(x)=4/3-3(x-1/3)^2), contact points at an equal height are symmetric about (x=1/3); their tangent intersection has ordinate (b=4/3+3s^2\ge4/3). Below (4/3), no such pair of real tangent contacts exists. Thus the memo's strict condition **(b<4/3)** is correct. At (b=4/3), the contacts coalesce at the vertex; the strict inequality correctly excludes that boundary.

### Q9 — Minimum distance (exam p. 9; memo p. 20)

The exam presents one Q9 item worth 8 marks. The content asset normalizes that item as `9.1`, consistent with the memo's primary route.

Let A=(x,x²) be on (y=x²) and B=(10,2). Then

\[
d^2=(x-10)^2+(x^2-2)^2=x^4-3x^2-20x+104.
\]

Differentiating yields (4x^3-6x-20=0=(x-2)(4x^2+8x+10)). The quadratic factor has discriminant (-96), so x=2 is the only real stationary point. Since (d^2\to\infty) as (x\to\pm\infty), it is the global minimum. At x=2, (d^2=68), hence **(d=2\sqrt{17}\approx8.25)**. The primary eight one-mark criteria are consistent with this method.

**The memo's alternative route labeled “9.2” is not a second exam question.** It appears under Q9 in the marking guideline, and the exam has one Q9 item for eight marks. The playbook correctly stores the perpendicular-tangent solution as an eight-mark alternative route attached to the single Q9.1 content identity, explicitly says it is not a separate exam item, and does not create a 9.2 template or objective.

Independent check of that alternative: (m_{AB}=(x^2-2)/(x-10)), the tangent slope is (2x), and perpendicularity gives (2x=-(x-10)/(x^2-2)). This reduces to (2x^3-3x-10=0=(x-2)(2x^2+4x+5)); the quadratic discriminant is (-24), so the sole real solution is x=2. Substituting gives the same minimum distance. The route and its eight listed mark criteria are mathematically consistent with memo p. 20.

## Reviewed asset hashes

These hashes identify the exact authored files reviewed in this report.

| File | SHA-256 |
|---|---|
| `data/processed/tutor/question_templates/template_2022_P1_Q7.json` | `1A9A712F6E30BCF111F68A1C58FB5D2E852A3D7243565F6C331DF8A2E49825BB` |
| `data/processed/tutor/question_templates/template_2022_P1_Q8.json` | `048F164DFBA555A0F7A7734FF4DC94C2CEF6EF26F718EEA9776770BCC00A8132` |
| `data/processed/tutor/question_templates/template_2022_P1_Q9.json` | `6EDA02AD44EB923120531FBEC80FCE7F11D121E3EF7E71CA43008751BDC893CF` |
| `data/processed/tutor/playbooks/2022_P1_Q7.json` | `C25E21928D84249BDBE10664B8541B02C55DB05393359C2A0448F5C7D6C9A47C` |
| `data/processed/tutor/playbooks/2022_P1_Q8.json` | `B6A5C38CBAD5E9D2017F9D2997791DDBD60C71A96E91701A302A9D9335F20098` |
| `data/processed/tutor/playbooks/2022_P1_Q9.json` | `3591866AF8FF223AE34FEFA305A87A460A9D4330C7245AD90C1828AEFDBE3B39` |
| `tests/test_2022_p1_q7_q9_content.py` | `72CF6A3F5D81A56F701209CE9BC768C447E4192E227585ED59B84B2FD5BC64F9` |
| `data/processed/tutor/teaching_objectives/TO_2022_P1_Q7_1_FIRST_PRINCIPLES.json` | `8A17C024189C96BC93A6880117745A4780096591B33F595D6F881C7FFFD0F4B9` |
| `data/processed/tutor/teaching_objectives/TO_2022_P1_Q7_2_POWER_RULE.json` | `01755F075E111AA1E0EC1F7D41BB81DA5E1443A667D0F7143256F7EA69428993` |
| `data/processed/tutor/teaching_objectives/TO_2022_P1_Q7_3_GRADIENT_AND_CONCAVITY.json` | `02EDAE160FA687529851DBA12F1CD9B3798FB8D812A2123684C201EF3BF507C4` |
| `data/processed/tutor/teaching_objectives/TO_2022_P1_Q8_1_QUADRATIC_FROM_POINTS.json` | `1A4B377E29D38641BBD0047EEA0B61797E45880E4DF747A2340C95A0944B258B` |
| `data/processed/tutor/teaching_objectives/TO_2022_P1_Q8_2_1_TURNING_POINTS_FROM_F_DERIVATIVE.json` | `15A148ABF6035096A5A740A936ED4D4581D47AC4A88A265DE39116D560F6D4F3` |
| `data/processed/tutor/teaching_objectives/TO_2022_P1_Q8_2_2_CUBIC_SKETCH.json` | `DE9AA03F30778FBF08CDF9531F4AFF0508E9B7CB33C1B496F1FFE9CEAE63274F` |
| `data/processed/tutor/teaching_objectives/TO_2022_P1_Q8_3_1_AXIS_OF_SYMMETRY.json` | `7D52FD8D0B4BCA3AD2E8FEFB90E943A5682BC7D8D62458B63C7D4CB2503DDC4E` |
| `data/processed/tutor/teaching_objectives/TO_2022_P1_Q8_3_2_TANGENT_INTERSECTION_ORDINATE.json` | `229EE359A967E2F998412727A5B51E353D79B50D0835EC9B318926A28C991564` |
| `data/processed/tutor/teaching_objectives/TO_2022_P1_Q9_1_MINIMUM_DISTANCE_TO_PARABOLA.json` | `D7743D3DBB7557AC642F108998017CDEE211F63237340076692E1E18F04A3F69` |

## Focused test and readiness

The reviewed focused test, `tests/test_2022_p1_q7_q9_content.py`, contains five structural/provenance checks for subquestion coverage, mark totals, draft status, source/page hashes, objective links, Q8 answer/mark anchors, the single Q9 exam item, the Q9.2 alternative-route label, and raw source hashes. It does not exercise the runtime grader or establish mathematical readiness by passing alone. **QA did not run the test**; no author-test result is represented here.

All three templates and playbooks remain `draft_formative_only`; independent review is pending. No runtime grading, activation, or test-based assessment claim is made.

## Findings, risks and integration dependency

- **SOURCE_VERIFIED:** Q7–Q9 source identity, printed pages, subquestion identities and totals match the exact hashed originals.
- **MATHEMATICALLY_VERIFIED:** Q7 derivative results; Q8 coefficients, turning points, graph features, tangent-intersection abscissa and strict (b<4/3) threshold; Q9 global minimum and both memo routes recompute correctly.
- **Q9.2 handling is correct:** the route is a memorandum alternative under the single exam Q9 item, not an extra question, score or objective.
- **BLOCKER:** assets remain draft, and the playbooks have no affirmative operational-grading or independent-review clearance. Do not activate from this review or the structural test.
- **Integration contract:** preserve exact exam/memo hashes and canonical question IDs; keep each memo alternative attached to its exam item; score only after a separate source-aligned marking review and trusted activation gate. Never map memo row `9.2` into a fabricated exam subquestion.

**Only new file authored by this QA task:** `docs/agent-qa/2022_p1_q7_q9_independent_source_math_review_2026-12-06.md`.
