# Independent source and mathematics QA — 2022 November Mathematics P2 Q1–Q3

**Review date:** 2026-12-06  
**Reviewer:** tanaka_qa  
**Purpose:** Independently review the completed 2022 P2 Q1–Q3 draft batch against the original DBE examination and authentic marking guidelines. This is a source/math review; it is not runtime scoring QA, activation approval, or an effectiveness finding.

## Current state

- **Q1:** 7/7 subquestions source-matched; answers and 12-mark total independently checked.
- **Q2:** 5/5 subquestions source-matched; answers and 8-mark total checked. Q2.5 contains a genuine source/mathematical conflict: the memo offers “shift right” and “become steeper” as alternatives, while the stipulated data transformation entails a rightward horizontal stretch with smaller local slopes. Keep both memo wordings recorded as accepted alternatives, but do not interpret them as a one-mark-each rubric. The official memo does not specify that split. Keep Q2.5 and this package draft-only pending resolution of the mark interpretation.
- **Q3:** 7/7 subquestions source-matched; answers and 20-mark total checked. The source-conflicting Q3.2 diagnostic clause about substituting C instead of A is preserved only as explicitly excluded source text; it is not used as a misconception trigger or diagnosis.
- All six reviewed templates/playbooks remain `draft_formative_only`. Formal marking, learner delivery, and activation were not tested or approved.

## Source lineage

Primary local source documents and hashes:

- `data/raw/exams/2022_nov_p2_exam_maths.pdf` — SHA-256 `2AB6C4C7D1C8F202B20041BFCF46A1D5D390B8CA22D53EE80D75701EB851F000`.
- `data/raw/memos/2022_nov_p2_memo_maths.pdf` — SHA-256 `683ADC90ABBDAB1804B14FF1015819FA3A732B707663138FCFE6EDDEBCAB7549`.
- [Official DBE 2022 Mathematics P2 examination PDF](https://www.education.gov.za/LinkClick.aspx?fileticket=DqfP-i10rEE%3D&forcedownload=true&mid=10986&portalid=0&tabid=3294).
- [Official DBE 2022 Mathematics P2 marking guidelines PDF](https://www.education.gov.za/LinkClick.aspx?fileticket=var8F7VpOmU%3D&forcedownload=true&mid=10986&portalid=0&tabid=3294).

Exam page references use printed page numbers. Q1 is on printed p3, Q2 on p4, and Q3 on p5. The matching memo sections are printed p3, p4, and pp5–8 respectively. The 2022 P2 paper declares 10 questions; this review covers Q1–Q3 only.

The source diagrams were visually checked in the supplied page images:

- `data/processed/diagrams/pages/2022_P2_p03.png` — Q1 scatter plot and popularity/votes table.
- `data/processed/diagrams/pages/2022_P2_p04.png` — Q2 ogive and Q2.5 wording.
- `data/processed/diagrams/pages/2022_P2_p05.png` — Q3 coordinates, parallel-line diagram, and printed parts.

## Coverage and mark totals

| Question | Official printed subquestions | Count | Exam/memo total | Draft total | Source pages |
|---|---|---:|---:|---:|---|
| Q1 | 1.1.1, 1.1.2, 1.2, 1.3, 1.4, 1.5.1, 1.5.2 | 7 | 12 | 12 | Exam p3; memo p3 |
| Q2 | 2.1–2.5 | 5 | 8 | 8 | Exam p4; memo p4 |
| Q3 | 3.1.1–3.1.4, 3.2, 3.3.1, 3.3.2 | 7 | 20 | 20 | Exam p5; memo pp5–8 |
| **Total reviewed** | — | **19** | **40** | **40** | — |

## Independently checked anchors and memorandum methods

### Question 1 — statistics and regression

The question’s table assigns popularity to `x` and votes to `y`; its separate IQ scatter plot is not the regression table. The content keeps those sources distinct.

| Subquestion | Marks | Independent result and method check |
|---|---:|---|
| 1.1.1 | 2 | Votes sum to 155; mean `155/10 = 15.5`. Memo shows the same calculation and Q1’s answer-only full-credit note. |
| 1.1.2 | 1 | Population SD of the ten vote values is `4.5880…`, rounded to `4.59`. The memo accepts the answer only. |
| 1.2 | 2 | Threshold is `15.5−4.59=10.91`. The two values below it are 9 and 10; `10−2=8` were invited. |
| 1.3 | 3 | From the table, least-squares intercept `a=1.770975…`, slope `b=0.224330…`; the memo reports `ŷ=1.77+0.22x`. |
| 1.4 | 2 | For `x=72`, rounded coefficients give `17.61≈18`; unrounded coefficients give `17.922769…≈18`. The memo explicitly prints both routes and awards 18 votes. |
| 1.5.1 | 1 | The source IQ-votes plot is widely scattered; the memo accepts low correlation/unrealistic prediction. The playbook refers to the IQ plot rather than the popularity table. |
| 1.5.2 | 1 | Correlation of popularity and votes is `r=0.983696…`, reported as `0.98`; very strong positive correlation supports the reliability comment. |

### Question 2 — ogive

| Subquestion | Marks | Independent result and method check |
|---|---:|---|
| 2.1 | 1 | Final cumulative frequency is 60 employees. |
| 2.2 | 1 | The steepest interval is `20 < x ≤ 25`, the modal class. |
| 2.3 | 2 | At 22.5%, the ogive gives cumulative frequency 34; `60−34=26` employees spent more. |
| 2.4 | 2 | `R2,400 = 7%` of salary, so salary is `2,400/(7/100)=R34,285.71`. |
| 2.5 | 2 | The memo states “shift to the right / become steeper” and gives two answer ticks, but no separate criterion allocation. See the source-conflict review below. |

#### Q2.5 — preserve source wording; do not invent a 1+1 split

The examination says salaries and monthly litres remain constant while fuel price rises from R21.43 to R22.79 per litre. For each employee, the percentage spent on fuel is multiplied by

`22.79/21.43 = 1.063462…`.

Thus the x-coordinates of the observations scale to the right while cumulative frequencies stay fixed: this is a rightward horizontal stretch. Under a common horizontal factor greater than one, the local graph slopes at corresponding points are divided by that factor; the curve does not become steeper as a consequence of this model. The memo’s “become steeper” alternative conflicts with the stated transformation.

The draft appropriately records both memo wordings and explains the mathematical conflict. However, the template represents “moves the ogive right” and “memo also prints ‘will become steeper’” as two separate `S` rows. The memo shows `✓✓ answer (2)` without defining those as one mark per wording. Treat the two phrasings as alternative whole-answer formulations, not independent mark items. Keep the package draft-only until the mark interpretation is resolved; do not silently change the official memo or promote the contested wording as mathematically established.

### Question 3 — analytical geometry

The source gives `A(4,2)`, `B(6,−4)`, `C(−2,−3)`, `5x−6y=8` for AC, `T` as midpoint of CB, and `CD ∥ BA`.

| Subquestion | Marks | Independent result and method check |
|---|---:|---|
| 3.1.1 | 2 | `m_AB=(−4−2)/(6−4)=−3`. |
| 3.1.2 | 2 | For a negative slope, the inclination is obtuse: `180°−arctan(3)=108.434948…°≈108.43°`. |
| 3.1.3 | 2 | `T=((−2+6)/2,(−3−4)/2)=(2,−7/2)`. |
| 3.1.4 | 2 | Setting `x=0` in `5x−6y=8` gives `S=(0,−4/3)`. |
| 3.2 | 3 | Parallelism gives `m_CD=−3`; using `C(−2,−3)` yields `−3=6+c`, `c=−9`, so `y=−3x−9`. The memo uses C. |
| 3.3.1 | 4 | `θ=arctan(5/6)=39.805571…°`; `α=108.434948…°`. Full-precision difference is `68.629377…°≈68.63°`; the memo first rounds to `108.43°` and `39.81°`, then reports `108.43−39.81=68.62°`. The draft records `68.62°` as the official answer and `68.63°` as a source-rounding discrepancy, not as an accepted official alternative. |
| 3.3.2 | 5 | `P=(−3,0)`, `F=(8/5,0)`, `S=(0,−4/3)`. Memo’s main route gives `Area(PFC)=½(4.6)(3)=6.9` and `Area(OFS)=½(1.6)(4/3)=1.0666…`; difference is `35/6=5.8333…≈5.83` square units. The playbook also records the source’s alternative area routes. |

#### Q3.2 — source-conflicting diagnostic clause excluded

The DBE question asks for line CD; it explicitly states that C is on the geometry and that CD is parallel to BA. The official memo obtains the line using `m_CD=m_AB` and substitutes `C(−2,−3)`. Therefore the diagnostic clause “substituted coordinates of C instead of coordinates of A” conflicts with the question and memo and is not a valid error claim for this item.

The current Q3.2 playbook and objective retain the original diagnostic wording only as source-provenance text, with an explicit `excluded_source_clause`/source-conflict note. The objective has `trigger_misconception: null`; the learner-facing diagnosis contract excludes that clause and retains only the parallel-versus-perpendicular observation. This is the appropriate boundary. Do not remove the excluded clause into a learner-facing misconception or use it for diagnosis.

## Package, identity, hash, and join checks

All six JSON packages parsed. Their source metadata matches the actual local raw PDF hashes above, and each reports `draft_formative_only`.

| Draft package | SHA-256 |
|---|---|
| `data/processed/tutor/question_templates/template_2022_P2_Q1.json` | `4E0235B338CAA8A53AD82B807C25C3B1CC3DCA0ABFFDB9D0B3222372E8F03BDF` |
| `data/processed/tutor/question_templates/template_2022_P2_Q2.json` | `3D873AB08C3D9F6DA412AD89EA2E291868D290A25C29C145032950E402D7230B` |
| `data/processed/tutor/question_templates/template_2022_P2_Q3.json` | `3C199E54E22D88DD026E18B1CB0EE7760F1A1A4AF1272AAA60014C7F1EE6E2A8` |
| `data/processed/tutor/playbooks/2022_P2_Q1.json` | `BA088F133A0518CCCAAE9AE433E01E98C696732299F361AE5823271E928542C7` |
| `data/processed/tutor/playbooks/2022_P2_Q2.json` | `7FB76F5B3AD4559880732701CCE8AB5DC8DEC81FA90A2598C6AAC3A8140E16DB` |
| `data/processed/tutor/playbooks/2022_P2_Q3.json` | `A65F017F681EB0E5C47C55400A73E564BC2A200B0FB524CA4E6D9FE2CADD9E0D` |

The 19 objective files linked by the playbooks are all under `data/processed/tutor/teaching_objectives/`:

- `TO_2022_P2_Q1_111_MEAN_VOTES.json`
- `TO_2022_P2_Q1_112_POPULATION_SD_VOTES.json`
- `TO_2022_P2_Q1_12_INVITATION_THRESHOLD.json`
- `TO_2022_P2_Q1_13_LEAST_SQUARES_LINE.json`
- `TO_2022_P2_Q1_14_REGRESSION_PREDICTION.json`
- `TO_2022_P2_Q1_151_IQ_SCATTER.json`
- `TO_2022_P2_Q1_152_CORRELATION_RELIABILITY.json`
- `TO_2022_P2_Q2_21_TOTAL_EMPLOYEES.json`
- `TO_2022_P2_Q2_22_MODAL_CLASS.json`
- `TO_2022_P2_Q2_23_CUMULATIVE_COMPLEMENT.json`
- `TO_2022_P2_Q2_24_SALARY_PERCENT.json`
- `TO_2022_P2_Q2_25_OGIVE_PRICE_SHIFT.json`
- `TO_2022_P2_Q3_311_GRADIENT.json`
- `TO_2022_P2_Q3_312_INCLINATION.json`
- `TO_2022_P2_Q3_313_MIDPOINT.json`
- `TO_2022_P2_Q3_314_Y_INTERCEPT.json`
- `TO_2022_P2_Q3_32_PARALLEL_LINE.json`
- `TO_2022_P2_Q3_331_ANGLE_RELATION.json`
- `TO_2022_P2_Q3_332_COMPOSITE_AREA.json`

A read-only Node structural comparison found **19/19** official subquestion IDs linked to the matching template row, playbook question ID, skill ID, marks, and objective identity/skill. Package totals recompute to 12, 8, and 20. This checks metadata and joins; it does not establish runtime scoring correctness.

## Verification record

- Independently recalculated all numerical anchors from the printed question data and geometry.
- Compared question wording, IDs, marks, diagram relationships, and memo methods with the original DBE source pages above.
- Verified the source-file SHA-256 metadata and all six package hashes; visually reviewed the three printed-page images listed above.
- JSON parse and static join checks: all six template/playbook packages parsed; **19/19** objective joins consistent.
- Tests: **none run**. The author’s reported three passing tests were not used as independent evidence.
- Files modified by this QA assignment: **only this report**.

## Risks, dependencies, and proposed integration contract

1. Preserve Q1–Q3 anchor mathematics, official IDs, source links, and verified mark totals.
2. Keep Q2.5 draft-only. Preserve “shift right” and “become steeper” as official memo alternatives in the source record, but do not score them as a 1+1 split without an explicit source allocation; the graph transformation supports rightward horizontal stretching, not steepening.
3. Preserve the Q3.2 diagnostic clause only as explicitly excluded provenance. It must remain absent from learner misconception triggers and diagnosis output.
4. Preserve the memo’s `68.62°` as the official Q3.3.1 answer. Keep the exact `68.63°` recomputation documented as a rounding discrepancy; do not claim it is officially accepted without separate source evidence.
5. Keep all assets formative-draft-only until the Q2.5 scoring ambiguity is source-resolved and independent runtime marking QA is completed.
