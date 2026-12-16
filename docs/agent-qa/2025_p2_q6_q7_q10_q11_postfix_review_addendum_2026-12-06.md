# Post-Fix QA Addendum — 2025 P2 Q6 and Q11.2.1

**Date:** 2026-12-06  
**Purpose:** Record two read-only follow-ups to `2025_p2_q6_q7_q10_q11_postfix_review.md`.

## 1. Q11.2.1 prerequisite and skill join

The template now has `requires_skills: []` and `given_from: []`. The CLI checks these fields and returns before showing its cross-section prior-skill prompt when both are empty; this avoids asking for unrelated earlier area-ratio work. The canonical skill remains `geometry.proportion` in all three linked assets:

- Template subquestion `2025_P2_Q11.2.1`.
- Playbook subquestion `2025_P2_Q11.2.1`.
- Objective `TO_2025_P2_Q11_11_2_1_PARALLEL_SEGMENT_RATIO_V1`.

## 2. Q6.2 source wording and page identity

Visual inspection of `data/processed/ocr/pages/2025_nov_p2_exam_maths/page_07.png` confirms the printed source page states: **“The constant difference of the arithmetic sequence is NOT zero.”** The visible page header reads **Mathematics/P2 — 7 — DBE/November 2025**.

The derivative was checked against the source PDF identity. Local `data/raw/exams/2025_nov_p2_exam_maths.pdf` and the official DBE English Paper 2 download have the same SHA-256:

`C2328B6C16333A0185DB91DA36A8CA9E36530E02A0F43844D4955B82C56B031A`

The local authentic DBE memorandum `data/raw/memos/2025_nov_p2_memo_maths_official_dbe.pdf` has SHA-256:

`3EF079AF681B149DFFE25FB72393401F8370B3F0952B1AF3F4026920F01B6A4C`

Official sources: [DBE 2025 November exam papers](https://www.education.gov.za/Curriculum/NationalSeniorCertificate%28NSC%29Examinations/2025NovemberExamPapers.aspx), [English Mathematics P2 paper](https://www.education.gov.za/LinkClick.aspx?fileticket=8t-92qfBEV0%3d&forcedownload=true&mid=14845&portalid=0&tabid=5742), and [Mathematics P2 marking guidelines](https://www.education.gov.za/LinkClick.aspx?fileticket=0Hh6qly8lfU%3D&forcedownload=true&mid=14845&portalid=0&tabid=5742).

## Verification and changes

- Read-only inspection only; no content assets or grading code were edited.
- Tests run: **none**.
- New file created: `docs/agent-qa/2025_p2_q6_q7_q10_q11_postfix_review_addendum_2026-12-06.md`.
