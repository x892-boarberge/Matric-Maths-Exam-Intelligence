# Addendum — 2022 P1 Q1.2 and Q1.4 draft corrections

**Review date:** 2026-12-06  
**Reviewer:** tanaka_qa  
**Purpose:** Read-only independent re-review of the two changes made after the original report at `docs/agent-qa/2022_p1_q1_q3_independent_review.md`.

## Sources and reviewed files

The source remains the official November 2022 DBE Mathematics P1 examination and marking guidelines:

- Local exam: `data/raw/exams/2022_nov_p1_exam_maths.pdf`, SHA-256 `4ACCF6359531A294ED93EFD23B6190FD857928CB86FA290543EFD4380C3551BC`, printed exam page 3.
- Local memorandum: `data/raw/memos/2022_nov_p1_memo_maths.pdf`, SHA-256 `CEEF63FFDD41E709990DF8B81FCAFB4893745A5E7E9F2CA56516D4C72F70AE2A`, printed memo pages 3–6.
- [Official DBE examination PDF](https://www.education.gov.za/Portals/0/CD/2022NovExams/Non-Languages%20Nov%202022%20PDF/Mathematics/Mathematics%20P1%20Nov%202022%20Eng.pdf?ver=2023-02-02-114231-000).
- [Official DBE marking-guidelines PDF](https://www.education.gov.za/LinkClick.aspx?fileticket=gytAGGPYSc8%3D&mid=12681&portalid=0&tabid=4682).

Only these two changed draft files were re-read:

- `data/processed/tutor/question_templates/template_2022_P1_Q1.json` — current SHA-256 `E2C9726E6DCA0D040CF488741E57AC5C73E116C4EA95B9FD1442DBEA83180F1C`.
- `data/processed/tutor/playbooks/2022_P1_Q1.json` — current SHA-256 `61F001CDF44641D0D96FEB0BBB2D950D5C11F707DAF027D300816F81FC4B7C77`.

## Findings

### Q1.2 — expanded official routes

The playbook now shows Methods C and D in full and explicitly establishes the nonzero denominator needed for each division. I independently checked the chains against the source memorandum:

- **C:** `xy=4` implies `y≠0` and `x=4/y`. Substitution gives `8/y−y=2`, hence `y²+2y−8=0`; `y=−4` or `2`, with `x=−1` or `2` respectively.
- **D:** `xy=4` implies `x≠0` and `y=4/x`. Substitution gives `2x−4/x=2`, hence `x²−x−2=0`; `x=2` or `−1`, with `y=2` or `−4` respectively.

The ordered pairs remain `(2,2)` and `(-1,-4)`. The official memo presents all four substitution methods as alternatives worth five marks each; the expanded narrative and current mark totals agree. **Source/mathematical re-review: PASS.**

Small clarity note: Method D says multiplying by `x` “obtain[s]” `x²−x−2=0`; the immediate product is `2x²−2x−4=0`, followed by division by 2. This is a correct implied simplification, not a wrong result. Showing the division explicitly would make the worked path fully stepwise.

### Q1.4 — printed radical restored

The learner prompt now reads `3^(y+1)/32 = sqrt(96^x)`, matching the printed examination. The worked steps convert the radical to prime-base powers, then derive `−5=5x/2` and `y+1=x/2`, giving `x=−2`, `y=−2`. Substitution into the printed equation gives `1/96` on both sides. The four-mark total and answer remain consistent with the memorandum. **Source/mathematical re-review: PASS.**

## Current status, test results, and boundaries

- The Q1.2 and Q1.4 authoring corrections reviewed here are mathematically and source consistent.
- The Q1.2 loader/integration limitation recorded in the original report remains **NOT_VERIFIED/BLOCKED**; this re-review does not inspect the CSV mapping or runtime grader.
- Draft readiness and formal marking activation remain unverified. No policy or scoring change is recommended by this addendum.
- Automated tests: **not run**, as instructed. No runtime or activation check was performed.
- Files modified by this QA follow-up: **only this dated addendum**.

## Proposed integration contract

Retain the printed radical prompt and the verified four-route narrative. If polishing Method D, make the divide-by-2 step explicit. Keep Q1.2 formal scoring blocked until its shared loader mapping is reconciled against the official memorandum and independently reviewed at runtime.
