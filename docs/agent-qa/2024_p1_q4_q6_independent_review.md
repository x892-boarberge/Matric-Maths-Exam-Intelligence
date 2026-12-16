# Independent QA — 2024 P1 Q4–Q6

**Review date:** 2026-12-06  
**Status:** Read-only source and mathematical review; no approval to activate marking or content changes.  
**Purpose:** Review the newly populated 2024 P1 Q4.3 row against the original exam and official memorandum; check source identity, marks, skill/objective/pool joins; sample Q5/Q6 content; and assess the Q6.4 answer-only marking contract.

## Current state

- **Q4.3:** The source interpretation, recomputed mathematics, three-mark allocation, question identity, skill ID, objective link, and pool provenance are consistent in the inspected files. The graph/drawing assessment path itself is **NOT_VERIFIED** by this review.
- **Q5.2:** The DBE memo explicitly allows answer only for 2/2, but the current step table contains a one-mark final row; an answer-only response appears under-awarded by one mark.
- **Q5.3:** The current first-step accepted form omits the `−2` in the official substitution equation, so the source-correct line does not match that step.
- **Q5.4:** The root, interval, endpoint inclusion/exclusion, and 3-mark distribution agree with the inspected memo.
- **Q6.4:** The DBE memo explicitly states answer only receives 0/5. The current CSV has an independently matchable one-mark final row in each route, confirming the reported design defect in the grader contract. The three route calculations are mathematically consistent. The template, playbook/objective, and step CSV use inconsistent skill IDs.

No source, content, test, shared ledger, or grader file was edited. This report is the only new file from this review.

## Source evidence and snapshot hashes

Local source hashes are SHA-256, calculated during this review. The memo source is the authentic DBE November 2024 Mathematics P1 marking guidelines. The official DBE source is [Mathematics P1/Wiskunde V1, November 2024 Marking Guidelines](https://www.education.gov.za/LinkClick.aspx?fileticket=D_T4clPBpkk%3D&forcedownload=true&mid=13724&portalid=0&tabid=5193#page=9).

| File | SHA-256 |
|---|---|
| `data/raw/exams/2024_nov_p1_exam_maths.pdf` | `E001FE6DF14E38411C7080D21EF207324300ABD8A73AE911F0CC8D8CB8D793C4` |
| `data/raw/memos/2024_nov_p1_memo_maths.pdf` | `7D058FF75597DFAC729E5757121F64D307262FF158A9DFC46C1FB714F5C587D5` |
| `data/processed/diagrams/pages/2024_P1_p04.png` | `96B3748792546C018453247116F946421A919DBFC146F8F97A5C8C397F272482` |
| `data/processed/diagrams/pages/2024_P1_p05.png` | `351373A9E401D7137DBE7D54D82BEA4CF9DD908B3A97CC9B341AC89EB602A0CC` |
| `data/processed/diagrams/pages/2024_P1_p06.png` | `782BDC311378CBC5C3F34D4EF54DDD733099FCCFC307AB6FFE848DB1213A41FD` |
| `data/processed/extracted_text_v2/2024_nov_p1_memo_maths.txt` | `1CA869497A137101902B82980505DF39CC5162218FECDCC11071AAE5186903B4` |
| `data/processed/tutor/question_templates/template_2024_P1_Q4.json` | `92BB851B0E89EBC24FE8BCC9F83F73E471DCF8526BF9780C51EE046D9918E9EE` |
| `data/processed/tutor/question_templates/template_2024_P1_Q5.json` | `A779E65A1C5D30BEB8204377F981F675BE11BE813961D0C5A1A237CCF2EA3FFB` |
| `data/processed/tutor/question_templates/template_2024_P1_Q6.json` | `B178C677FF8AF0535DE02ED633FA0357A2DD9CE3A7B5396F496F7CA491AF971B` |
| `data/processed/tutor/playbooks/2024_P1_Q4.json` | `851330528640F38F168DC31B4BD88EF119454575C5CF6324E50472D4A6F552EF` |
| `data/processed/tutor/playbooks/2024_P1_Q5.json` | `BFF59B151D213A1D76DFAB0CD75951C03BB717EC72CB0B56971A2A9C62A72710` |
| `data/processed/tutor/playbooks/2024_P1_Q6.json` | `019FF43B1999EDC8EAE24E921B25B29941C6AA836E6B8EFD978B27CCE5F67D59` |
| `data/processed/tutor/teaching_objectives/TO_2024_P1_Q4_3_BASE_DIRECTION.json` | `072FF181315D7A969F34BCE4182345C432BB5B929A85ADC4F560C68048BF9C2F` |
| `data/processed/tutor/variant_pools/2024_P1_Q4.3_pool.json` | `867E0A6EF1BA125730462B8CE6CE1B663B16A4AD2DFCF7F6C576FC8188A4DCBB` |
| `data/processed/memo_step_marks/memo_step_marks_2024_P1.csv` | `D5987058773BF5F763B030F63A0F542FC8FD11D0CA1F6FB0DE2A394C9B5747C8` |
| `src/tutor/step_grader.py` | `CAD4B6E76182CA8E4EC3D116B75C536EC7C9BAD62FA905E68B625477BC961EF0` |
| `tests/test_2024_p1_q4_template_reconciliation.py` | `E29D87F289B897EF31F2527B8ACEC33D2A0045F591C548F36AFDAFF20FA461F0` |
| `tests/test_s7_2024_p1_q5.py` | `5B03BA01BC36C05E977E004307A9231ED8C0E777C7209EBC976FBB19BFC22982` |
| `tests/test_s7_2024_p1_q6.py` | `3506DD66598AD20D871EF98FEA94E772C5A5DFF32AED2353600CCBD0409118A9` |

Printed source pages were checked directly from the local rendered exam images: exam pp.4–6. The corresponding memo entries are printed pp.7–9 for Q4–Q6; Q6.4 method alternatives continue on printed p.10.

## Q4.3 — source and independent mathematical review

### Source interpretation

The original exam, printed p.4, gives

`f(x)=a^x−1`, `a>0`, with `B(2;−5/9)` on `f`.

Q4.1 asks for `a` (2 marks); Q4.2 asks for the range (1 mark); Q4.3 requests a sketch with axis intercepts and asymptotes (3 marks). The official memorandum, printed p.7, gives `a=2/3`. For Q4.3 it awards one tick for `(0;0)`, one for the asymptote, and one for a decreasing shape.

### Independent recomputation

From `−5/9 = a²−1`, `a²=4/9`. Since the question states `a>0`, `a=2/3` (not `−2/3`). Then:

- `f(0)=(2/3)^0−1=0`, so the x- and y-intercepts coincide at `(0;0)`.
- For every real `x`, `(2/3)^x>0`, so `f(x)>−1`; as `x→+∞`, `f(x)→−1` from above. Thus the horizontal asymptote is `y=−1`.
- Since `0<2/3<1`, `(2/3)^x` and therefore `f(x)` are strictly decreasing. The curve remains above `y=−1` and has no other x-intercept: `(2/3)^x=1` only at `x=0`.

These claims match the official three marking ticks. The template row has 3 marks and `functions.exponential.sketch`; its `given_from`/prerequisite points to Q4.1’s exponential value. The Q4.3 playbook and `TO_2024_P1_Q4_3_BASE_DIRECTION` use question ID `2024_P1_Q4.3` and the same skill. The objective labels its proposed direction misconception as educator-authored/hypothetical rather than a DBE finding, which is appropriately cautious.

### Pool/link check

The Q4.3 pool has 30 variants, with 30 unique IDs and 30 unique question strings. All rows link to source `2024_P1_Q4`, subquestion `4.3`, and skill `functions.exponential.sketch`. I independently checked each row’s positive non-unit base, increasing/decreasing direction, y-intercept `1+vertical_shift`, and the 3-mark totals for its A and B rubric groups: **30 rows checked; 0 inconsistencies found**. This is a bounded parameter/link audit, not a substitute for testing the graph-rendering or marking interface.

### Readiness boundary

**Source/math/status:** consistent in reviewed files. **Assessment use:** NOT_VERIFIED. The playbook marks the diagram as required, but these inspected tests do not show that a learner’s constructed graph is assessed for all three official criteria. The step CSV has typed answer forms; it does not demonstrate evaluation of hand-drawn geometry. Keep Q4.3 formative or blocked from independent graph assessment until the live graph path is checked against intercept, asymptote, direction, and malformed-curve cases. Do not convert the educator-authored misconception into a source-evidenced misconception.

## Q5 sample — confirmed marking defects

The original exam, printed p.5, gives `f(x)=a/(x+p)+q`, domain `(-∞;1)∪(1;∞)`, y-intercept `(0;1)`, and symmetry line `g(x)=x−3`.

### Q5.2 answer-only discrepancy

The official memo, printed p.8, explicitly shows **“Answer only: 2/2”** for Q5.2. The current CSV contains only method group A with `y=1−3` worth 1 and final `y=−2` worth 1. Because `grade_steps` scores a matched final row without requiring a prior method row, the data representation can award only 1/2 for the answer-only line `y=−2`, contrary to the official note.

**Recommended bounded repair:** encode the explicit official answer-only route as a separate 2-mark accepted route for Q5.2, or otherwise represent its source-backed 2/2 rule. Add regression cases for `y=−2` alone (2/2), the displayed method (2/2), and a wrong answer. Do not weaken other answer-only gates globally.

### Q5.3 substitution-form defect

The memo, printed p.8, shows `1=a/(0−1)−2`, then `3=a/(−1)`, then `a=−3`. The CSV’s first mark is labelled “Substitute point” but its sole `memo_line` and `acceptable_forms` are `1=a/(0−1)`, omitting `−2`. This is not the official substitution and is inconsistent with `a=−3`; a source-correct first line will not match the current accepted form. The Q5.3 playbook’s worked solution and answer-book layout correctly include `−2`, so the content sources currently disagree.

**Recommended bounded repair:** replace/add the first-mark accepted form with the exact source equation `1=a/(0−1)−2`; retain the separate one-mark final answer. Add a regression asserting the correct line plus `a=−3` earns 2/2 and the truncated false equation is not accepted. The inspected `tests/test_s7_2024_p1_q5.py` checks the expected value and diagnosis but does not contain a Q5.3 marking assertion.

### Q5.4 sampled check

The current values `p=−1`, `q=−2`, `a=−3` give `f(x)=−3/(x−1)−2`. Solving `f(x)=0` gives `x=−1/2`; the pole `x=1` is excluded. A sign check gives `f(x)≥0` on `[−1/2;1)`. The current CSV awards 1 mark for the root and 2 for the interval, matching the official memo’s 1 + 2 structure and listed interval. No issue found in this sampled item.

## Q6 sample — math, identity, and Q6.4 marking contract

The original exam, printed p.6, gives `f(x)=−x²+4x+5`, intersection `C(3;8)`, line `g(x)`, and vertical segment `EH` with `E` on `f`, `H` on `g`.

### Q6.1–Q6.3 sampled mathematics

- The vertex is at `x=−b/(2a)=−4/(−2)=2`, and `f(2)=9`, so `B(2;9)`.
- The other root of `f(x)=0` beside `x=3` is `x=−1`; hence `A(−1;0)`. The line through `A` and `C(3;8)` has slope 2 and equation `g(x)=2x+2`.
- Where `f>g`, `EH=f−g=−x²+2x+3=−(x−1)²+4`. Its maximum is 4 at `x=1`.

These recomputations agree with the exam and the Q6 marking guideline, printed pp.9–10. No arithmetic defect found in these sampled answers.

### Q6.4 answer-only rule and current scoring path

The official memo, printed p.9, places the explicit note **“Answer only: 0/5”** in Q6.4’s route A working. It then assigns five method ticks (derivative of `k`; set `k′=2`; `x=1−m`; impose contact `k(1−m)=g(1−m)`; answer). Printed p.10 gives two further valid five-mark methods: set the discriminant to zero, or find the tangent point on `f` and translate. This is direct source evidence that `m=−2` alone earns zero, while the answer is worth a mark after route evidence.

Independent route A recomputation:

`k′(x)=−2x−2m+4=2` gives `x=1−m`. At that point `k(1−m)=f(1)=8`, while `g(1−m)=4−2m`; equal heights give `8=4−2m`, hence `m=−2`.

The current step CSV represents `m=−2` as a 1-mark `is_final=true` row in groups A, B, and C. In `src/tutor/step_grader.py`, `_grade_group` adds a matched final row independently; the route selection takes the best group rather than summing route groups. Therefore, a submission containing only `m=−2` can receive 1/5 from each route group and the best-route score remains 1/5. That behavior conflicts with the official 0/5 annotation. The inspected Q6 test covers complete/partial routes and combining routes, but does not test `m=−2` alone.

**Recommended bounded remediation proposal (not implemented):** retain the one-mark answer tick for a supported method, but make the final answer row conditional on route-specific preceding method evidence for Q6.4. Add a regression matrix: answer only → 0/5; each complete official route → 5/5; valid partial route with correct answer → only method ticks actually supported; unsupported/incorrect route with `m=−2` → no standalone answer mark; mixed routes → best valid route capped at 5. Any grader logic change must be independently reviewed and remain inactive until the owner’s required separate approval.

### Q6.4 skill-ID mismatch

The reviewed assets disagree on the canonical skill:

- `template_2024_P1_Q6.json`, Q6.4: `calculus.tangent`.
- `playbooks/2024_P1_Q6.json`, Q6.4: `functions.parabola.parameter`.
- `TO_2024_P1_Q6_4_TANGENCY_CONDITION.json`: `functions.parabola.parameter`.
- Q6.4 rows in `memo_step_marks_2024_P1.csv`: `functions.parabola`.

This may cause inconsistent filtering or linkage in diagnosis, reporting, and tests. The inspected test calls the diagnosis engine with `functions.parabola.parameter`; it does not assert that the loaded template’s skill ID matches the objective and rubric. The content/integration owner should select the project’s canonical ID or explicit alias relationship, reconcile all references in one reviewed change, and add a cross-asset contract test. No canonical ID is inferred by this QA review.

## Verification performed

1. Read and visually checked original exam pp.4–6 from the rendered page images; read the official memo’s extracted equations/ticks for printed pp.7–10. Recomputed Q4.3, Q5.3–Q5.4, and Q6.1–Q6.4 independently as shown above.
2. Ran an ad hoc, read-only PowerShell audit over all 30 Q4.3 variants: **30 checked, 30 unique IDs, 30 unique prompt strings, 0 parameter/identity/skill/mark-total inconsistencies**. The check did not test renderer output or grader behavior.
3. **Automated test suites personally run: none.** I attempted `configurePythonEnvironment` twice with the project `.venv` interpreter; the tool returned `Codex tool call for unknown thread` in this child session. I therefore did not run Python/pytest or claim any test pass. Existing test files were inspected but their historical or author-reported results are not independent evidence in this report.

## Files, risks, dependencies, and integration contract

**Files created by this QA review:** `docs/agent-qa/2024_p1_q4_q6_independent_review.md` only.

**Existing files whose review findings may need owner-directed changes:**

- Q4.3 readiness: `data/processed/tutor/question_templates/template_2024_P1_Q4.json`, `data/processed/tutor/playbooks/2024_P1_Q4.json`, `data/processed/tutor/teaching_objectives/TO_2024_P1_Q4_3_BASE_DIRECTION.json`, `data/processed/tutor/variant_pools/2024_P1_Q4.3_pool.json`, plus focused Q4.3 tests and graph-rendering/assessment tests.
- Q5 answer-only/substitution: `data/processed/memo_step_marks/memo_step_marks_2024_P1.csv`, focused Q5 tests; Q5.3 playbook should remain consistent with the official source equation.
- Q6.4 answer-only and skill contract: `data/processed/memo_step_marks/memo_step_marks_2024_P1.csv`, `src/tutor/step_grader.py` only if a generic explicit-dependency feature is approved, Q6.4 template/playbook/objective/rubric references, and `tests/test_s7_2024_p1_q6.py`.

**Risks/dependencies:** Graph construction and drawn-graph marking are not verified here. Answer-only rules differ by official item and cannot safely be inferred from the word “final”; retain explicit source-backed routes. The Q5.3 current match form can reward an incorrect equation while missing the official one. The Q6.4 1/5 result is a marking error relative to the memo, and the skill mismatch can disrupt diagnosis joins. Files are already dirty/shared; a content owner and integrator must coordinate edits without overwriting other work. A passing structural test will not replace source and mathematics QA.

**Proposed content-to-grader contract:** canonical year/paper/subquestion identity; one agreed skill ID or explicit governed alias; memo-derived mark total and route groups; question-specific, source-backed answer-only allowance; final answer marks conditional only where the memo’s route requires method; graph marks distinguish typed labels from interpreted drawing evidence. Keep every answer-only allowance and method dependency tied to the exact source version and an independent review record. No policy or activation approval is asserted by this report.
