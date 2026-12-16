# Independent QA Re-review: 2025 Mathematics P2 Q2 Skill-ID Reconciliation

**Review type:** Read-only, source-linked metadata and assessment-readiness re-review.  
**Current state:** The template, all five selected variant pools, and all five teaching objectives now agree on the primary `skill_id` for each official subquestion. The earlier three mismatches identified in the prior QA report are resolved in the current Q2 worktree. Variant pools remain inactive. This review does not authorize activation or replace the prior full mathematical review.

## Purpose and scope

I rechecked the current Q2 template, five pools (50 variants total), five teaching objectives, question/objective joins, source identity, and the residual graph/marking integration dependencies. No implementation, question content, pool, objective, test, source, or runtime file was changed. This report is the only new file.

Prior full source/mathematics report: [`2025-p2-q2-variant-review.md`](2025-p2-q2-variant-review.md). That report independently recomputed the selected variants. The present re-review is narrower and checks the now-updated skill mapping plus currently visible integration blockers.

## Source verification

- Original examination: `data/raw/exams/2025_nov_p2_exam_maths.pdf`, SHA-256 `C2328B6C16333A0185DB91DA36A8CA9E36530E02A0F43844D4955B82C56B031A`. Printed page 4 shows Question 2, subquestions 2.1.1–2.1.4 and 2.2, and the source data. The source page is also available as `data/processed/ocr/pages/2025_nov_p2_exam_maths/page_04.png` (SHA-256 `321F91B915D12CB436A879E72488B3C6F5EB8B6689F16FD4A49D567556CD7CFB`).
- Authentic Mathematics P2 November 2025 DBE memo: main-worktree file `../Matric-Maths-Exam-Intelligence/data/raw/memos/2025_nov_p2_memo_maths_official_dbe.pdf`, SHA-256 `3EF079AF681B149DFFE25FB72393401F8370B3F0952B1AF3F4026920F01B6A4C`. The [official DBE PDF](https://www.education.gov.za/LinkClick.aspx?fileticket=0Hh6qly8lfU%3D&forcedownload=true&mid=14845&portalid=0&tabid=5742) identifies itself as Mathematics P2, November 2025. Printed page 4 contains Q2.1 and its mark allocations; printed page 5 contains Q2.2 and its five-mark scheme.
- The Q2 worktree file `data/raw/memos/2025_nov_p2_memo_maths.pdf` is not the authority: SHA-256 `48F257790CA4400CB9FBA5BBAAF9955DEEB1DFF268F72DA80E8E339CD8E95684`; its processed page 4 image is visibly Mathematics P1, Question 3. Keep this memorandum quarantined. Do not use the same-named OCR folder’s page 4 as a P2 memo page.

The official question asks for the final total from a cumulative-frequency table (2.1.1), an interval count (2.1.2), a histogram (2.1.3), skewness (2.1.4), and the number of basketball scores outside one standard deviation of the mean (2.2). The memo gives 1, 2, 3, 1, and 5 marks respectively (12 total). The Q2 pools’ source records consistently cite the examination SHA, official memo URL and official memo SHA above, printed exam page 4, and the corresponding memo page (4 for Q2.1.x; 5 for Q2.2).

## Skill and identity reconciliation

| Official subquestion | Official task / marks | Template `skill_id` | All pool variant `skill_id`s | Objective `skill_id` | Canonical question ID / objective ID | Result |
|---|---|---|---|---|---|---|
| 2.1.1 | State total visitors / 1 | `stats.cumulative.total` | `stats.cumulative.total` | `stats.cumulative.total` | `2025_P2_Q2.1.1` / `TO_2025_P2_Q2_2_1_1_CUMULATIVE_TOTAL_V1` | Match |
| 2.1.2 | Count visitors with `40 < t ≤ 80` / 2 | `stats.frequency.count` | `stats.frequency.count` | `stats.frequency.count` | `2025_P2_Q2.1.2` / `TO_2025_P2_Q2_2_1_2_CUMULATIVE_DIFFERENCE_V1` | Match |
| 2.1.3 | Draw histogram / 3 | `stats.histogram` | `stats.histogram` | `stats.histogram` | `2025_P2_Q2.1.3` / `TO_2025_P2_Q2_2_1_3_HISTOGRAM_FROM_CUMULATIVE_V1` | Match; rendering blocked |
| 2.1.4 | Comment on skewness / 1 | `stats.skewness` | `stats.skewness` | `stats.skewness` | `2025_P2_Q2.1.4` / `TO_2025_P2_Q2_2_1_4_RIGHT_SKEW_V1` | Match |
| 2.2 | Count scores outside one SD / 5 | `stats.mean.parameter` | `stats.mean.parameter` | `stats.mean.parameter` | `2025_P2_Q2.2` / `TO_2025_P2_Q2_2_2_MISSING_SCORE_POPULATION_SD_V1` | Match; retain composite prerequisites |

The template stores `source.year=2025`, `source.paper=P2`, `source.qnum=2`, and each subquestion’s `n`; it does not store a separate canonical `question_id` or `teaching_objective_id` on each template subquestion. The pool-to-objective join is explicit and consistent: each pool variant has the correct `source_question_id=2025_P2_Q2`, the matching `source_subquestion`, `playbook_question_id=2025_P2_Q2.<subquestion>`, and the objective file’s exact `objective_id`. Each objective’s `question_id` is `2025_P2_Q2.<subquestion>`. This is a deterministic join in the current assets; a loader must derive canonical IDs from `source` plus `n` rather than expect an explicit template field.

For 2.2, `stats.mean.parameter` is the aligned primary label, while the template also declares `requires_skills` for `stats.mean.parameter`, `stats.std_dev`, and `stats.std_dev.interval`. Preserve that composite prerequisite mapping; the primary label alone should not be read as evidence that the five-mark item measures only mean calculation.

All five pools contain 10 variants each; all 50 variant IDs are unique. Every selected variant is marked `formal_assessment_status: inactive_pending_QA`. The earlier QA report’s 2.1.1, 2.1.2, and 2.2 template/pool/objective skill mismatches are therefore resolved in this version; there is no remaining skill-ID mismatch among the audited assets.

## Remaining assessment and rendering blockers

1. **Q2.1.3 variant graph rendering remains blocked.** The current template has `diagram: null` and explicitly states that a renderer using each variant’s frequency table is required. Each variant contains its own cumulative counts, class frequencies, boundaries, axes and suggested scale, but no checked learner-rendering path consumes those parameters. `src/tutor/drill.py` resolves skill references from `skill_diagram_index.json`; the `stats.histogram` entry points to `data/processed/diagrams/pages/2025_P2_p04.png`, which is absent. `scripts/render_diagrams.py` still lists `2.1.3` in `NOT_REQUIRED` and writes `diagram: not_required`, inconsistent with the official draw-a-histogram prompt. The image `data/processed/diagrams/2025_p2_verify/2025_P2_Q2.png` is a static answer-bearing anchor chart, not a set of variant charts; its vertical label is “Frequency” whereas the official memo labels it “Number of people.” Do not show or reuse it as the learner’s variant diagram during independent assessment.
2. **Use the per-variant marking blueprint, not the template’s generic step labels, for graph scoring.** The official memo awards a mark for two frequencies correct, a mark for all frequencies correct, and a mark for no gaps. The current template’s generic steps say “Correct frequencies,” “Correct class boundaries,” and “No gaps between bars.” Pool blueprint rows correctly encode the three memo criteria. Confirm runtime scoring consumes those per-variant rows; otherwise the template labels could misrepresent the mark evidence.
3. **Q2.1.2 alternative route remains unadjudicated.** The official memo explicitly gives `67 − 40` and its result for the two marks. Adding the two intervening class frequencies is mathematically equivalent, but this re-review found no official memo allocation for that alternative. Keep alternative-route formal marking unasserted until independently adjudicated.
4. **All 50 pools remain inactive.** This re-review only resolves metadata identity. It does not activate formative or formal assessment. The prior report’s distinction remains: graph variants are blocked for graph rendering; no selected variant has been independently certified as an active formal assessment item.
5. **Diagnostic provenance caution.** The 2.1.1 objective’s DBE diagnostic metadata refers to `subquestion_ref: 2.1.2;2.1.3` while its summary discusses the incorrect total `252` versus `70`. Preserve that as aggregate/ambiguous diagnostic-source context; do not present it as direct learner evidence or a fully aligned subquestion-specific misconception finding without checking the diagnostic report’s original row/page.

## Verification and tests

- Independently compared the source wording and marks on exam printed page 4 and official memo printed pages 4–5.
- Parsed the current template, all five pools, and all five objective JSON files. Result: **5/5 primary skill IDs agree across template/pool/objective; 5/5 objective references match; 5/5 canonical question joins match; 50/50 variant IDs unique; 10 variants per subquestion; 5/5 pool marks match template totals; all remain inactive.**
- `tests/test_s7_2025_p2_q2.py` exists (SHA-256 `5250FF8E5745FEEEB690591D8D346BBEAC0B7515BC09C40664FB46CF1F93FB46`). The parent reports **6 passed**. I did not rerun it in this read-only QA pass; that parent-reported result is recorded as author-test evidence, not independent source or mathematical QA.
- No visual runtime or browser rendering test was performed. Renderer readiness remains blocked as above.

## Exact current asset hashes

| Q2 asset | SHA-256 |
|---|---|
| `data/processed/tutor/question_templates/template_2025_P2_Q2.json` | `98EF3477AC6F8ED063608C70DFFE73BEB83F1CE6FDA1A5C87CFE323B07DA5F0B` |
| `data/processed/tutor/variant_pools/2025_P2_Q2.1.1_pool.json` | `2558596C2A032BF84AD9E6F8AF8EA5CFF756185607B49C032CBD1BC12AF4D7A6` |
| `data/processed/tutor/variant_pools/2025_P2_Q2.1.2_pool.json` | `4AC359634E2C4B7ADDD9F7809D2591F77FCEE9D02C9A63AC61C242FF545BE01E` |
| `data/processed/tutor/variant_pools/2025_P2_Q2.1.3_pool.json` | `32B2478A58BA844A2AC0484E9C6AE377D0159120070121D8713E312EB5003FE6` |
| `data/processed/tutor/variant_pools/2025_P2_Q2.1.4_pool.json` | `ED9CA4AFE20CC922833D395EE34F8224B986F0EE2730013F6E44CD99996FF7C0` |
| `data/processed/tutor/variant_pools/2025_P2_Q2.2_pool.json` | `857D876793AD85805DBA29E2F101D2540FD1E9E9E5A132416FBB7CBA02855F18` |
| `data/processed/tutor/teaching_objectives/TO_2025_P2_Q2_2_1_1_CUMULATIVE_TOTAL.json` | `33A041D2CB4B9A3E93C9E73BAAE1FEF7F423C7641B583B691DDB138F717F0D5D` |
| `data/processed/tutor/teaching_objectives/TO_2025_P2_Q2_2_1_2_CUMULATIVE_DIFFERENCE.json` | `B4DDD0F8132BFC051E4303ADF5FA96E7D361535D6FCD4848FCF8DBA24905740F` |
| `data/processed/tutor/teaching_objectives/TO_2025_P2_Q2_2_1_3_HISTOGRAM_FROM_CUMULATIVE.json` | `9BB5AE88042B19EC01872A40AD055481F5C63FCC49AFA12EF2D5EB13BADE213D` |
| `data/processed/tutor/teaching_objectives/TO_2025_P2_Q2_2_1_4_RIGHT_SKEW.json` | `30A66754E7E451A0500A046EA92B49E3F5D8839F6A174371A4434A2A0EF27257` |
| `data/processed/tutor/teaching_objectives/TO_2025_P2_Q2_2_2_MISSING_SCORE_POPULATION_SD.json` | `724A3797F6648B82094C7A24C67E362D6F0C2B36107314A6895C062FB64DC254` |

## Integration contract and disposition

- Preserve the current aligned mapping above and the existing question/objective IDs and exact hashes when reviewing or staging a batch.
- Runtime should use the canonical subquestion and objective references from the variant records and should validate them against the template’s source identity and `n` value.
- Keep all variants inactive until source, per-variant scoring, and applicable renderer gates are satisfied. A passing structural test is not a release decision.
- For Q2.1.3, do not score until a verified renderer/learner drawing path consumes the individual variant boundaries and heights, enforces adjacent bars, separates learner-produced work from answer-bearing imagery, and has independent graph assessment tests.
- Do not change the existing skill IDs again merely to address renderer or assessment blockers; resolve those blockers in their own scoped contracts.

## Exact files in this review

**Read:** current template; five Q2 pools; five Q2 teaching objectives; prior QA report; exam source and page image; official memo PDF; misidentified memo and its OCR page image; `src/tutor/drill.py`; `scripts/render_diagrams.py`; `data/processed/tutor/skill_diagram_index.json`; `tests/test_s7_2025_p2_q2.py`.  
**Created:** `docs/agent-qa/2025-p2-q2-skill-reconciliation-review.md`.  
**Modified:** none of the implementation, test, source, variant, objective, or production files.
