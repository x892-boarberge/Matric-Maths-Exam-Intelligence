# 2024 P2 statement/reason marking proposal

**Date:** 2026-12-06  
**State:** Source-grounded proposal only; active scorer and shared mark rows unchanged.  
**Approval:** No marking-rule activation requested or inferred.

## Source finding: Q9.1 has two distinct official marks

The source exam asks, on printed page 11, “Calculate, with a reason, A1” for a 2-mark subquestion. The figure labels and stated values give `A2 = 46°` and `C1 = 86°`. The authentic memo on printed page 19 gives `A1 = 40°`, identifies the exterior-angle theorem for a cyclic quadrilateral, and displays separate S and R ticks.

The supported mathematical chain is `C1 = A1 + A2`, hence `A1 = 86° − 46° = 40°`. The answer statement is worth one mark; the reason is a separate mark. Under the memo's general geometry key, reason credit requires a correct statement. A single written line can contain both pieces of evidence, so a line boundary must not itself prevent the two distinct marks.

The current shared rows for canonical ID `2024_P2_Q9.1` instead describe `OMB=90°` and an angle in a semicircle. They do not match the official Q9.1 content. Q9.2 rows also use `euclidean.circle` while the question template/runtime uses `euclidean.cyclic_quad`. The focused Q9 suite has strict expected-failure checks for both shared-map defects. Fixing line reuse alone would leave the wrong source identity and skill mapping in place.

## Bounded regression contract

| Case | Learner evidence | Expected result after source mapping is repaired |
|---|---|---|
| Combined statement and reason | One line: `A1 = 40° because the exterior angle of a cyclic quadrilateral equals the opposite interior angle A1 + A2` | 2/2: one statement mark and one reason mark |
| Separate statement and reason | Line 1: `A1 = 40°`; line 2: `C1 = A1 + A2` by the cyclic exterior-angle theorem | 2/2 |
| Source-supported alternative route | State the full opposite angle as `A1 + A2 = 86°`, then subtract `46°` | 2/2, with no extra credit for duplicate restatements |
| Incomplete justification | `A1 = 40°` only | 1/2 |
| Duplicate evidence | Repeat the same statement/reason on multiple lines | At most 2/2; each source mark can be awarded once |
| Incorrect theorem reference | `A1 = 40°` with a wrong theorem or invalid angle relation | 1/2 at most; correct value does not validate the reason |
| Correct final value through invalid reasoning | Final value `40°` reached by an unsupported or false relation | Statement mark only; no reason mark |
| Official alternative proof methods for Q9.2 | Each of the three memo's four-mark routes is supplied independently | 4/4 for a complete valid route; do not combine marks across routes |

This is a bounded contract: require explicit evidence for each criterion, permit one learner line to demonstrate more than one distinct criterion, cap each mark once, and preserve the memorandum's dependency of reason credit on a correct statement. It does not authorize global keyword loosening or infer a new theorem policy.

## Current implementation evidence and boundaries

- Official exam PDF: `data/raw/exams/2024_nov_p2_exam_maths.pdf`, SHA-256 `959FACFEE1BC34C11D828AB6451C110E077903527AA1B3121F9C4672B790ADAF`.
- Authentic memo PDF: `data/raw/memos/2024_nov_p2_memo_maths.pdf`, SHA-256 `AEBC7356C0B94A4DBB7EA1637A3DFED5654A610CBED30991D50097D6374DB831`.
- Current Q9 template: `data/processed/tutor/question_templates/template_2024_P2_Q9.json`, SHA-256 `0CECC3A79AB226C3119495EFAAAC496BFE1DFDA76183603EFC0E260611325F00`.
- Current Q9 playbook: `data/processed/tutor/playbooks/2024_P2_Q9.json`, SHA-256 `FDA01287F22D5BFA39D00369DA56B7CD5BF1E57A065A4F4E17BD0C1993D003B2`.
- Shared rows: `data/processed/memo_step_marks/memo_step_marks_2024_P2_proofs.csv`, SHA-256 `5DA4308335563BBC2ABCA89A0AA5E31D4C851F5839F9EEDC9EBD8AA4A79D8D15`.
- Existing focused test: `tests/test_s7_2024_p2_q9.py`, SHA-256 `9709E7E073976863E8A67564A885CBA88AC951826B03566D0463AB4A1CE3CA55`.

No active grader, source file, shared mapping, test, mastery policy, or answer-release gate was changed for this proposal. This integrator review is not independent mathematical QA. The proposal must receive an independent source/mathematics review before any shared-map or grader change is considered.
