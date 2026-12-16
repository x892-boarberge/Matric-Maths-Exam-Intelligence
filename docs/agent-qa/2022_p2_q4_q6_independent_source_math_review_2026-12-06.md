# Independent source and mathematics QA — 2022 November Mathematics P2 Q4–Q6

**Review date:** 2026-12-06  
**Reviewer:** tanaka_qa  
**Purpose:** Independently review the Q4–Q6 draft batch against the original DBE examination and authentic memorandum. Read-only review; no runtime grading or activation certification.

## Current state

- The original paper contains **21** official subquestions in Q4–Q6: Q4 has 6, Q5 has 9, and Q6 has 6. The current templates contain the same 21 rows. This is four more than the request’s “17 anchors” estimate; coverage should be reported as 21 source subquestions.
- Source anchors, mark totals, core methods, identifiers, skills, objective joins, and source hashes were checked. The inspected calculations agree with the official memo.
- The particular points raised in the assignment check out: Q4.2.2’s official tangent line is `y=−(4/3)x+22/3`; Q5.3 includes all three general-solution families, including `80.26°+180°k`; Q6.5 correctly retains the factor `1/2` and yields `p=±1/2`.
- Every question template is `draft_formative_only`; each playbook says independent review pending and operational grading not assessed. No runtime grading is certified.

## Source lineage

Local original source files:

- `data/raw/exams/2022_nov_p2_exam_maths.pdf` — SHA-256 `2AB6C4C7D1C8F202B20041BFCF46A1D5D390B8CA22D53EE80D75701EB851F000`.
- `data/raw/memos/2022_nov_p2_memo_maths.pdf` — SHA-256 `683ADC90ABBDAB1804B14FF1015819FA3A732B707663138FCFE6EDDEBCAB7549`.
- [Official DBE 2022 Mathematics P2 examination PDF](https://www.education.gov.za/LinkClick.aspx?fileticket=DqfP-i10rEE%3D&forcedownload=true&mid=10986&portalid=0&tabid=3294).
- [Official DBE 2022 Mathematics P2 marking guidelines PDF](https://www.education.gov.za/LinkClick.aspx?fileticket=var8F7VpOmU%3D&forcedownload=true&mid=10986&portalid=0&tabid=3294).

Exam references below use the printed pages. Q4 is on exam p6, Q5 on p7, and Q6 on p8. The matching memo sections are Q4 pp9–10, Q5 pp11–14, and Q6 p15.

The examination diagrams and wording were visually checked in:

- `data/processed/diagrams/pages/2022_P2_p06.png`
- `data/processed/diagrams/pages/2022_P2_p07.png`
- `data/processed/diagrams/pages/2022_P2_p08.png`

## Official count and mark totals

| Question | Official IDs | Count | Printed exam total | Draft row sum | Exam page | Memo pages |
|---|---|---:|---:|---:|---:|---:|
| Q4 | 4.1, 4.2.1, 4.2.2, 4.3, 4.4.1, 4.4.2 | 6 | 20 | 20 | 6 | 9–10 |
| Q5 | 5.1.1–5.1.3, 5.2, 5.3, 5.4.1–5.4.2, 5.5.1–5.5.2 | 9 | 30 | 30 | 7 | 11–14 |
| Q6 | 6.1, 6.2.1–6.2.2, 6.3, 6.4, 6.5 | 6 | 10 | 10 | 8 | 15 |
| **Total** | — | **21** | **60** | **60** | — | — |

## Independent mathematics and source review

### Question 4 — coordinate geometry and circle

Given `M(3,−5)` and `N(7,−2)`, the radius vector MN is `(4,3)`, so `MN=5` and its gradient is `3/4`.

| Subquestion | Marks | Independent result / memo method |
|---|---:|---|
| 4.1 | 2 | M is the midpoint of diameter PN, so `P=2M−N=(−1,−8)`. |
| 4.2.1 | 3 | Centre `(3,−5)`, `r²=4²+3²=25`; circle `(x−3)²+(y+5)²=25`. |
| 4.2.2 | 5 | Radius gradient `3/4`; tangent gradient is negative reciprocal `−4/3`. Through N: `−2=−(4/3)(7)+c`, so `c=22/3`; `KL: y=−(4/3)x+22/3`. This exactly matches the memo’s answer line and five marking stages. |
| 4.3 | 4 | For `y=−(4/3)x+k`, distance from `(3,−5)` to the line is `3|k+1|/5`. Secant requires distance `<5`, giving `−28/3<k<22/3`; strict endpoints are correct. |
| 4.4.1 | 2 | The source states `A(t;t)`. `AM²=(t−3)²+(t+5)²=2t²+4t+34`; radius `MB=5` is perpendicular to tangent AB, so `AB²=AM²−25=2t²+4t+9`; take the positive root. Current playbook uses the source coordinate `A(t;t)` and the correct result. |
| 4.4.2 | 4 | `2t²+4t+9=2(t+1)²+7`; minimum radicand is 7 at `t=−1`, hence minimum tangent length `√7`. The memo also accepts differentiation and the vertex method. |

### Question 5 — trigonometry

The source gives `√13 sin x+3=0` and `x∈(90°,270°)`. Thus `sin x=−3/√13`; the allowed quadrant is III, so `cos x=−2/√13` and `tan x=3/2`.

| Subquestion | Marks | Independent result / memo method |
|---|---:|---|
| 5.1.1 | 2 | `sin(360°+x)=sin x=−3/√13`. |
| 5.1.2 | 3 | In quadrant III, `tan x=(−3)/(−2)=3/2`. |
| 5.1.3 | 2 | `cos(180°+x)=−cos x=2/√13`. |
| 5.2 | 5 | Numerator `cos(90°+θ)=−sinθ`; denominator `sin(θ−180°)+3sin(−θ)=−4sinθ`; quotient `1/4` wherever the original expression is defined. The cancellation has the usual implicit restriction `sinθ≠0`. |
| 5.3 | 6 | Zero product gives `tan x=−1/2`, hence `x=153.43°+180°k`; and `sin 2x=1/3`, hence both `x=9.74°+180°k` **and** `x=80.26°+180°k`, `k∈ℤ`. All three families are present. The memo’s paired `153.43°`/`333.43°` with `360°k` form is equivalent for the tangent branch. |
| 5.4.1 | 4 | Product-to-difference expansion gives `cos(x+y)cos(x−y)=cos²x cos²y−sin²x sin²y=1−sin²x−sin²y`; valid proof and matching four-step memo method. |
| 5.4.2 | 3 | Applying 5.4.1 gives `cos60° cos30°=√3/4`. The memo also presents other valid routes. |
| 5.5.1 | 4 | `16sin x cos³x−8sin x cos x = 8sin x cos x(2cos²x−1)=4sin2x cos2x=2sin4x`; matches the two memo routes. |
| 5.5.2 | 1 | On `x∈[0°,90°]`, `4x` spans `[0°,360°]`; `2sin4x` is minimized at `4x=270°`, so `x=67.5°`. |

### Question 6 — trigonometric graphs and equations

From the printed definitions `f(x)=tan x`, `g(x)=2sin2x`:

| Subquestion | Marks | Independent result / memo method |
|---|---:|---|
| 6.1 | 1 | Period of `g` is `180°`. |
| 6.2.1 | 1 | At `x=60°`, both graphs give `k=√3`. |
| 6.2.2 | 1 | The second intersection shown is `B(−120°,√3)`; both function values agree there. |
| 6.3 | 2 | `2g(x)=4sin2x`; range is `[−4,4]`. The memo accepts answer only for this range. |
| 6.4 | 2 | Let `u=x+5°`. On `u∈[−85°,5°]`, `g(u)−f(u)≤0` for `u∈[−60°,0°]`; translating back gives `x∈[−65°,−5°]`, including endpoints. |
| 6.5 | 3 | `sin x cos x=p` becomes `sin2x=2p`. As x runs through `[−180°,180°]`, `sin2x` completes two periods. Exactly two roots occur only at its extrema, `2p=±1`, so `p=±1/2`. This preserves the half-scale correction; the memo’s equivalent `4p=±2` derivation is correct. |

## IDs, objective joins, hashes, and draft gates

The 21 source subquestions match 21 template rows, 21 playbook question IDs, and 21 unique teaching-objective joins. A read-only structural comparison found no ID, skill, or mark mismatches. Row sums are 20, 30, and 10, matching the printed exam totals.

All six package `exam_sha256` and `memo_sha256` fields match the current raw PDFs. Each template is `draft_formative_only`; each playbook says `independent_review_status: pending` and `operational_grading_status: not assessed; draft formative content only`. The templates do not contain a `question_marks_source_total` field; totals above were recomputed from source marks and rows.

Reviewed package hashes:

| File | SHA-256 |
|---|---|
| `data/processed/tutor/question_templates/template_2022_P2_Q4.json` | `CD9173BC83F7E2FDCF592A7D877CE6945B92CB23E915CF4A9C813405974A871E` |
| `data/processed/tutor/question_templates/template_2022_P2_Q5.json` | `23748839BCF5211D02D979591407039263ED1476726CB756101417E6A28288E6` |
| `data/processed/tutor/question_templates/template_2022_P2_Q6.json` | `7F407567F4F0CB885322D23005365CE9078307274231E769192F0F245CBE18D8` |
| `data/processed/tutor/playbooks/2022_P2_Q4.json` | `80905A8E9AB6ED407FA1E94F0D52DE42C5EB3259848F302AB330651A9D70C039` |
| `data/processed/tutor/playbooks/2022_P2_Q5.json` | `09448187EFADF830E9C042EA5314614D9BAE0BF0AD47118692DA23C8EC079F72` |
| `data/processed/tutor/playbooks/2022_P2_Q6.json` | `4FC8230D79DEAC682CF44499BF5723195D1708A1CD66775B9121F1E7201609CB` |

The linked objective files are all under `data/processed/tutor/teaching_objectives/`:

- `TO_2022_P2_Q4_1_MIDPOINT_ENDPOINT.json`
- `TO_2022_P2_Q4_2_1_CIRCLE_EQUATION.json`
- `TO_2022_P2_Q4_2_2_TANGENT_GRADIENT.json`
- `TO_2022_P2_Q4_3_SECANT_DISCRIMINANT.json`
- `TO_2022_P2_Q4_4_1_TANGENT_LENGTH.json`
- `TO_2022_P2_Q4_4_2_MINIMUM_LENGTH.json`
- `TO_2022_P2_Q5_1_1_SINE_PERIODICITY.json`
- `TO_2022_P2_Q5_1_2_TANGENT_QUADRANT.json`
- `TO_2022_P2_Q5_1_3_COSINE_REDUCTION.json`
- `TO_2022_P2_Q5_2_TRIG_IDENTITY_SIMPLIFY.json`
- `TO_2022_P2_Q5_3_GENERAL_TRIG_SOLUTION.json`
- `TO_2022_P2_Q5_4_1_COMPOUND_ANGLE_PROOF.json`
- `TO_2022_P2_Q5_4_2_IDENTITY_APPLICATION.json`
- `TO_2022_P2_Q5_5_1_DOUBLE_ANGLE_REWRITE.json`
- `TO_2022_P2_Q5_5_2_TRIG_MINIMUM_X.json`
- `TO_2022_P2_Q6_1_SINE_PERIOD.json`
- `TO_2022_P2_Q6_2_1_INTERSECTION_VALUE.json`
- `TO_2022_P2_Q6_2_2_INTERSECTION_POINT.json`
- `TO_2022_P2_Q6_3_RANGE_SCALING.json`
- `TO_2022_P2_Q6_4_SHIFTED_GRAPH_INEQUALITY.json`
- `TO_2022_P2_Q6_5_TRIG_ROOT_PARAMETER.json`

## Verification, risks, and dependencies

- Source review: raw exam pages 6–8, memo pages 9–15, and source page images listed above.
- Independent computation and structural join review only; **no tests were run**, as instructed.
- Runtime marking correctness, diagram rendering, and learner-facing behavior remain **NOT_VERIFIED**.
- No implementation, source content, or test files were changed by this QA task.

## Proposed integration contract

Keep Q4–Q6 formative-only until the existing independent review and runtime scoring gates complete. Preserve all 21 official subquestion identities and source mark totals. Retain the verified Q4.2.2 line, all three Q5.3 solution families, and Q6.5’s `p=±1/2` scaling result. Do not treat the author’s test results as independent mathematical QA or infer that draft approval establishes runtime readiness.
