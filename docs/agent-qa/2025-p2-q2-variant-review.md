# Independent QA Review: 2025 Mathematics P2 Question 2 Variants

**Review status:** Completed; read-only source and mathematics review.  
**Purpose:** Independently review the five official subquestions and all 50 selected variants against the original examination and authentic DBE memorandum.  
**Current state:** Source-linked mathematical content reviewed. Q2.1.3 graph delivery is blocked. Variant pools remain inactive.  
**Data scope:** Examination content and synthetic parameter variants only; no learner records were accessed.  
**Activation:** This review does not activate marking, teaching, or formal assessment.

## Verified sources and pages

- Q2 examination source: `data/raw/exams/2025_nov_p2_exam_maths.pdf` in the Q2 worktree; SHA-256 `C2328B6C16333A0185DB91DA36A8CA9E36530E02A0F43844D4955B82C56B031A`. Q2 is on printed page 4. I inspected the source page image `data/processed/ocr/pages/2025_nov_p2_exam_maths/page_04.png` in the main worktree; it shows the original cumulative-frequency table, all five subquestions, and the eight basketball scores.
- Authentic English Mathematics P2 November 2025 DBE memo: `data/raw/memos/2025_nov_p2_memo_maths_official_dbe.pdf` in the main worktree; SHA-256 `3EF079AF681B149DFFE25FB72393401F8370B3F0952B1AF3F4026920F01B6A4C`. It identifies itself as Mathematics P2, November 2025. Q2.1 is on printed page 4 and Q2.2 on printed page 5. The same source is [available from DBE](https://www.education.gov.za/LinkClick.aspx?fileticket=0Hh6qly8lfU%3D&forcedownload=true&mid=14845&portalid=0&tabid=5742).
- The Q2 worktree file `data/raw/memos/2025_nov_p2_memo_maths.pdf` is a misidentified P1 file, SHA-256 `48F257790CA4400CB9FBA5BBAAF9955DEEB1DFF268F72DA80E8E339CD8E95684`. Its associated OCR identifies `MATHEMATICS P1`. It was not used as marking authority; the playbook records it as preserved and not used.

The official source totals 12 marks: Q2.1.1 = 1, Q2.1.2 = 2, Q2.1.3 = 3, Q2.1.4 = 1, Q2.2 = 5. The memo rows in the new pools sum to those totals.

## Decisions by subquestion and variant

Each range below is the ten stable IDs with the corresponding `2025_P2_Q2.<subquestion>_SET_01` through `_SET_10` suffix.

| Subquestion / variants | Independent decision | Reason and limitation |
|---|---|---|
| 2.1.1, `2025_P2_Q2.1.1_SET_01`–`SET_10` | **Mathematical content pass; eligible for formative content** | Each total is the final cumulative frequency. All 50 interval endpoints in this pool use the source symbol `≤`. The template skill is `stats.cumulative`, while the new pool/objective uses `stats.cumulative.total`; resolve before runtime wiring. |
| 2.1.2, `2025_P2_Q2.1.2_SET_01`–`SET_10` | **Mathematical content pass; eligible for formative content** | Each count is `CF(80) − CF(40)`, matching “more than 40 and up to 80.” The template uses `stats.cumulative`, while the new pool/objective uses `stats.frequency.count`; resolve before runtime wiring. Summing the two intervening class frequencies is mathematically equivalent, but the official memo explicitly ticks the cumulative difference and answer; alternate-route mark treatment should remain unasserted unless separately adjudicated. |
| 2.1.3, `2025_P2_Q2.1.3_SET_01`–`SET_10` | **Numerical content pass; graph/rendering readiness blocked** | All derived frequencies, bins, axes and suggested y-axis maxima are internally consistent. No existing per-variant rendering path consumes these parameters (details below). The variants are not ready for a learner-facing graph task or graph marking until that path is independently verified. |
| 2.1.4, `2025_P2_Q2.1.4_SET_01`–`SET_10` | **Mathematical content pass; eligible for formative content** | Each associated histogram has a positive grouped-midpoint skew measure and a visible right tail. The accepted response “skewed to the right” / “positively skewed” matches the memo. The midpoint statistic is a grouped approximation, not a claim about unobserved raw times. |
| 2.2, `2025_P2_Q2.2_SET_01`–`SET_10` | **Mathematical content pass after wording correction; eligible for formative content** | The learner prompts now list eight observations with commas and “and,” and each list matches its numeric array. All recomputed answers, SDs, intervals and outside counts agree. The source template skill `stats.std_dev` differs from the pool/objective skill `stats.mean.parameter`; resolve before runtime wiring. |

**Formative clearance:** 40 variants (all of 2.1.1, 2.1.2, 2.1.4 and 2.2) are mathematically cleared for isolated formative content, subject to the skill-ID integration dependencies above. The ten 2.1.3 variants pass their numerical content review but are blocked for the intended graph activity. **No variant is cleared as an active formal assessment item.** All source pool records still state `inactive_pending_QA` / `awaiting_independent_math_QA` as applicable; this review does not edit those statuses.

## Independent computations

The original table gives cumulative counts `16, 40, 59, 67, 70` at `0 < t ≤ 20, 40, 60, 80, 100`. The memo gives Q2.1.1 = 70; Q2.1.2 = `67 − 40 = 27`; histogram frequencies `16, 24, 19, 8, 3`; and right/positive skew. For each synthetic set, I independently used consecutive differences for the class frequencies, `CF(80) − CF(40)` for Q2.1.2, and class midpoints 10, 30, 50, 70, 90 for a grouped-skew cross-check.

| Set | Cumulative frequencies → derived class frequencies | Q2.1.2 count | Grouped-midpoint skew |
|---|---|---:|---:|
| 01 | 18, 43, 61, 69, 73 → 18, 25, 18, 8, 4 | 26 | +0.575 |
| 02 | 15, 37, 57, 66, 70 → 15, 22, 20, 9, 4 | 29 | +0.415 |
| 03 | 20, 48, 66, 74, 77 → 20, 28, 18, 8, 3 | 26 | +0.617 |
| 04 | 17, 44, 65, 74, 78 → 17, 27, 21, 9, 4 | 30 | +0.505 |
| 05 | 19, 45, 63, 70, 73 → 19, 26, 18, 7, 3 | 25 | +0.615 |
| 06 | 14, 37, 57, 67, 72 → 14, 23, 20, 10, 5 | 30 | +0.402 |
| 07 | 21, 51, 71, 80, 84 → 21, 30, 20, 9, 4 | 29 | +0.604 |
| 08 | 16, 42, 64, 74, 78 → 16, 26, 22, 10, 4 | 32 | +0.430 |
| 09 | 18, 47, 69, 77, 80 → 18, 29, 22, 8, 3 | 30 | +0.526 |
| 10 | 20, 47, 68, 78, 82 → 20, 27, 21, 10, 4 | 31 | +0.501 |

For official Q2.2, the eight listed scores sum to 98. Since all nine players average 12, the total is 108 and the missing score is 10. The squared deviations of all nine scores from 12 sum to 246; population SD is `√(246/9) = 5.22812…`, rounded to 5.23. The interval is `(6.77, 17.23)` and the outside scores are 2, 19 and 20: 3 players. The playbook correctly distinguishes population SD from sample SD.

| Variant | Known sum | Missing score | Sum of squared deviations | Population SD | Interval | Outside count |
|---|---:|---:|---:|---:|---|---:|
| SET_01 | 98 | 10 | 84 | 3.06 | (8.94, 15.06) | 3 |
| SET_02 | 104 | 4 | 164 | 4.27 | (7.73, 16.27) | 3 |
| SET_03 | 103 | 5 | 104 | 3.40 | (8.60, 15.40) | 3 |
| SET_04 | 92 | 16 | 60 | 2.58 | (9.42, 14.58) | 4 |
| SET_05 | 90 | 18 | 304 | 5.81 | (6.19, 17.81) | 4 |
| SET_06 | 98 | 10 | 12 | 1.15 | (10.85, 13.15) | 2 |
| SET_07 | 94 | 14 | 124 | 3.71 | (8.29, 15.71) | 3 |
| SET_08 | 98 | 10 | 132 | 3.83 | (8.17, 15.83) | 3 |
| SET_09 | 98 | 10 | 228 | 5.03 | (6.97, 17.03) | 2 |
| SET_10 | 96 | 12 | 208 | 4.81 | (7.19, 16.81) | 4 |

## Identity, marking, and visual review

- All 50 variant IDs are unique and have the expected 2025 P2 Q2 source identity, subquestion, exam printed page 4 and correct memo page (4 for Q2.1; 5 for Q2.2). The four Q2.1 pools share matching set IDs for their related subquestions.
- The official anchor cumulative vector `[16, 40, 59, 67, 70]` is absent from the ten selected Q2.1 sets. The official Q2.2 known-score vector `[11, 14, 19, 20, 8, 10, 2, 14]` is absent from its ten selected variants.
- I verified the corrected learner-facing interval strings contain the exact source `≤` symbol at all 200 endpoints across the four Q2.1 pools. I verified all ten corrected Q2.2 prompt lists match their `known_scores` arrays; none uses plus signs to join observations.
- Q2.1.3 variants carry five class frequencies, boundaries `[0, 20, 40, 60, 80, 100]`, a `Time, t (in minutes)` horizontal axis, a `Number of people` vertical axis, touching-bar metadata, and y-axis maxima that contain the highest bar. The official memo uses `Number of people` and requires touching bars.
- **No verified variant histogram rendering path exists.** `src/tutor/drill.py` uses the anchor template’s diagram specification for an anchor, and for a non-anchor variant looks up a skill reference. `data/processed/tutor/skill_diagram_index.json` points `stats.histogram` to the missing `data/processed/diagrams/pages/2025_P2_p04.png`. The existing `data/processed/diagrams/2025_p2_verify/2025_P2_Q2.png` is an anchor chart, not the ten variant charts. `scripts/render_diagrams.py` puts `2.1.3` under `NOT_REQUIRED`. No code found consumes the variant-specific histogram parameters. Thus do not reuse the anchor chart as a variant chart or award graph marks from unparsed drawing data.
- The template also points to the absent `data/processed/diagrams/pages/2025_P2_p04.png` and calls its y-axis `Frequency`; the official memo labels it `Number of people`. The new playbook and variant specs use `Number of people`. This stale template reference is another integration dependency, not evidence against the verified source page.
- The fingerprint records the observed structure of this one question. Its features match the source page, but a single source question does not establish a general examiner tendency or predictive fingerprint.

## Verification, limitations, and integration contract

Independent QA checks were read-only source-hash/page verification, direct source comparison, and independent recomputation/cross-checking of all 50 variant IDs, answers, marks, source pages and numeric fields. Result: **50/50 unique IDs; zero independent arithmetic, mark-total, source-page or prompt-array mismatches after the reported text corrections.** I did not run or certify the author’s tests. The parent reported five focused Q2 tests passing; that is recorded as author test evidence, not independent mathematics QA.

Exact reviewed files:

- Q2 worktree: `data/raw/exams/2025_nov_p2_exam_maths.pdf`; `data/raw/memos/2025_nov_p2_memo_maths.pdf` (misidentified; not used); `data/processed/tutor/question_templates/template_2025_P2_Q2.json`; `data/processed/tutor/playbooks/2025_P2_Q2.json`.
- Q2 worktree variant pools: `data/processed/tutor/variant_pools/2025_P2_Q2.1.1_pool.json`, `2025_P2_Q2.1.2_pool.json`, `2025_P2_Q2.1.3_pool.json`, `2025_P2_Q2.1.4_pool.json`, `2025_P2_Q2.2_pool.json`.
- Q2 worktree teaching objectives: `data/processed/tutor/teaching_objectives/TO_2025_P2_Q2_2_1_1_CUMULATIVE_TOTAL.json`, `TO_2025_P2_Q2_2_1_2_CUMULATIVE_DIFFERENCE.json`, `TO_2025_P2_Q2_2_1_3_HISTOGRAM_FROM_CUMULATIVE.json`, `TO_2025_P2_Q2_2_1_4_RIGHT_SKEW.json`, `TO_2025_P2_Q2_2_2_MISSING_SCORE_POPULATION_SD.json`.
- Q2 worktree visual/implementation references: `data/processed/diagrams/2025_p2_verify/2025_P2_Q2.png`, `data/processed/tutor/skill_diagram_index.json`, `scripts/render_diagrams.py`, `src/tutor/drill.py`. The referenced `data/processed/diagrams/pages/2025_P2_p04.png` was checked and is absent.
- Q2 worktree: `tests/test_s7_2025_p2_q2.py` was inspected as author evidence but not run or treated as independent QA.
- Main worktree: `data/raw/memos/2025_nov_p2_memo_maths_official_dbe.pdf`; `data/processed/ocr/pages/2025_nov_p2_exam_maths/page_04.png`.

**Risks/dependencies:** Resolve the documented template/pool skill-ID differences before integration. Add and independently verify a renderer that consumes each Q2.1.3 variant’s own parameters, not the anchor chart. Do not activate any formal marking or mastery assessment based on these variants. Preserve the memo candidate quarantine and all source hashes.

**Proposed integration contract:** Each selected item should retain stable variant and source-question IDs, source hashes/page IDs, objective/playbook IDs, per-variant mark rows and explicit inactive/formative status. For Q2.1.3, a graph path must render from that variant’s cumulative counts and verify all five derived heights, boundaries, axes and no-gap geometry before accepting marks; it must never silently substitute the official anchor histogram. The integrator must normalize or explicitly map the three skill mismatches before runtime use. Any alternate Q2.1.2 method should remain uncertain for official mark treatment until adjudicated.
