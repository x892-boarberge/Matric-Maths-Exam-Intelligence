# 2022 Mathematics P1 Q1–Q6 source/index reconciliation

**Date:** 2026-12-06  
**Owner:** Integrator working note  
**State:** Source discrepancy documented; shared indexes and scoring remain unchanged.

## Reconciled counts

The independently source-reviewed templates for Q1–Q6 contain **34 official leaf subquestions**. The shared `memo_answers_2022_P1.csv` has **28 rows** under those question numbers. A direct identifier comparison yields:

| Question | Source-confirmed subquestions | Index rows | Identity finding |
|---|---:|---:|---|
| Q1 | 7 | 7 | IDs match |
| Q2 | 4 | 4 | IDs match; Q2.1.3 is 3 official marks but its shared step rows total 4 |
| Q3 | 4 | 3 | Missing canonical ID `3.1`; Q3.2–Q3.4 answer/mark rows conflict with the source |
| Q4 | 10 | 6 | Missing `4.1.4` and `4.2.1`–`4.2.5`; index instead has noncanonical `4.1.4.1` and `4.1.4.2` |
| Q5 | 5 | 4 | Missing canonical ID `5.5` |
| Q6 | 4 | 4 | Index uses coarse IDs `6.3` and `6.4` where the source has `6.3.1` and `6.3.2` |
| **Total** | **34** | **28** | **10 canonical IDs absent, 4 noncanonical IDs present; net difference 6 rows** |

The direct mismatch list is therefore: missing `3.1`, `4.1.4`, `4.2.1`–`4.2.5`, `5.5`, `6.3.1`, and `6.3.2`; noncanonical index entries are `4.1.4.1`, `4.1.4.2`, `6.3`, and `6.4`. This does not assert that the rest of the 2022 P1 index, or any other paper index, is correct.

## Marking dependencies already identified

- Q1.2 has four official five-mark substitution methods, while the shared step-mark CSV represents only methods A and B.
- Q2.1.3 has a three-mark official allocation but four one-mark shared rows.
- Q3.2–Q3.4 have conflicting answer/mark rows.
- Q4–Q6 shared rows refer to unrelated content and cannot serve as marking authority.
- Q5.5's memo angle labels and per-step ticks still need visual inspection of the authentic memo page before a formal scoring map is proposed.

These issues mean all 34 authored Q1–Q6 items remain **not ready for operational marking**. Their content and mathematical review status is separate from scoring readiness. The shared answer index and step-mark CSV were not edited, and no grader or registry was changed.

## Source and review evidence

- Official exam PDF: `data/raw/exams/2022_nov_p1_exam_maths.pdf`, SHA-256 `4ACCF6359531A294ED93EFD23B6190FD857928CB86FA290543EFD4380C3551BC`.
- Authentic memorandum PDF: `data/raw/memos/2022_nov_p1_memo_maths.pdf`, SHA-256 `CEEF63FFDD41E709990DF8B81FCAFB4893745A5E7E9F2CA56516D4C72F70AE2A`.
- Index compared: `data/processed/memo_answers/memo_answers_2022_P1.csv`, SHA-256 `981F70A7CFDC8E86AD97EF4FF8EEDC845B5880A75AE84E303D3A02FBD42AB170`.
- Independent source/math review: `docs/agent-qa/2022_p1_q1_q3_independent_review.md`, `docs/agent-qa/2022_p1_q1_q3_independent_review_addendum_2026-12-06.md`, and `docs/agent-qa/2022_p1_q4_q6_independent_source_math_qa_2026-12-06.md`.
- The Q1–Q6 focused author suite was reported as **8 passed** after the Q1.2 route and Q1.4 prompt corrections. That result verifies the draft package tests, not the shared scoring maps.

## Safest next integration step

Prepare a source-matched replacement mapping as a separate review artifact, including canonical leaf IDs, marks capped at the printed subquestion allocation, and every official method route. Compare it against the original paper and memo with independent mathematics QA. Keep the current shared indexes untouched until that review is complete and the owner approves the exact mapping change.
