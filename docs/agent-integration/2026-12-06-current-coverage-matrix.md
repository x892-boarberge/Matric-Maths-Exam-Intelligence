# MethodMarker examination coverage — 2026-12-06 checkpoint

**Purpose:** Current, source-limited coverage matrix and workload delta for 2014–2025. This checkpoint does not approve content or certify every indexed row against every original examination paper.

## Counting rule and source-certification limit

The exact official leaf-subquestion total across all 24 papers is **not yet source-certified**. A read-only source audit is comparing each original examination PDF with its memo-answer CSV. Current source-confirmed or provisional findings: 2014 P1 has 52 printed leaf IDs matching 52 CSV rows; 2014 P2 has 57 printed leaf IDs versus 50 candidate rows (Q8–Q10 labels are mismatched and CSV Q11 is phantom); 2022 P2 has 54 official leaf subquestions versus 52 index rows. Other papers are still under review. The paper PDFs and authentic memoranda remain the authority.

The candidate indexes total **1,181 rows**: 876 for 2014–2022, 104 for 2023, 99 for 2024, and 102 for 2025. The 2025 P2 Q1–Q5 index contains **28** unique rows (the 5 December inventory's 29-row draft count included one duplicate/extra candidate); Q6–Q11 contains 25 source-indexed subquestions, for 53 total P2 candidate rows. Independent 2022 P1 source reviews confirm 34 official subquestions in Q1–Q6, while the index has only 28 rows there. Direct comparison identifies 10 missing canonical IDs and 4 noncanonical index IDs, a net six-row undercount. Adding the currently identified 2014 P2 (+7) and 2022 P2 (+2) differences gives an **interim adjusted candidate sum of 1,196**, assuming all other indexed rows are valid and unique. It is not a proven lower bound or corpus-wide certified denominator; the remaining 22 paper indexes are still being reconciled.

## Year and paper matrix

“Packages” counts authored content candidates in the 5 December inventory plus the 25 completed 2025 P2 Q6–Q11 packages. Detached drafts are counted as authored, not integrated. “Independent review” reports only question scopes documented in the cited QA records; it does not imply marking or assessment readiness.

| Year | Paper | Indexed candidate rows | Authored package candidates | Documented independent review scope | V7 catalogue | Current blockers |
|---:|:---:|---:|---:|---|---:|---|
| 2014 | P1 | 52 | 0 | 0 documented | 0 | No question packages or source-to-mark QA package found. |
| 2014 | P2 | 50 | 0 | 0 documented | 0 | No question packages or source-to-mark QA package found. |
| 2015 | P1 | 51 | 0 | 0 documented | 0 | No question packages or source-to-mark QA package found. |
| 2015 | P2 | 45 | 0 | 0 documented | 0 | No question packages or source-to-mark QA package found. |
| 2016 | P1 | 51 | 0 | 0 documented | 0 | No question packages; `template_2016_P1_Q8.json` is invalid JSON in the baseline inventory. |
| 2016 | P2 | 52 | 0 | 0 documented | 0 | No question packages or source-to-mark QA package found. |
| 2017 | P1 | 42 | 0 | 0 documented | 0 | No question packages or source-to-mark QA package found. |
| 2017 | P2 | 40 | 0 | 0 documented | 0 | No question packages or source-to-mark QA package found. |
| 2018 | P1 | 47 | 0 | 0 documented | 0 | No question packages or source-to-mark QA package found. |
| 2018 | P2 | 58 | 0 | 0 documented | 0 | No question packages or source-to-mark QA package found. |
| 2019 | P1 | 46 | 0 | 0 documented | 0 | No question packages or source-to-mark QA package found. |
| 2019 | P2 | 40 | 0 | 0 documented | 0 | No question packages or source-to-mark QA package found. |
| 2020 | P1 | 47 | 0 | 0 documented | 0 | No question packages or source-to-mark QA package found. |
| 2020 | P2 | 51 | 0 | 0 documented | 0 | No question packages or source-to-mark QA package found. |
| 2021 | P1 | 50 | 0 | 0 documented | 0 | No question packages or source-to-mark QA package found. |
| 2021 | P2 | 49 | 0 | 0 documented | 0 | No question packages or source-to-mark QA package found. |
| 2022 | P1 | 53 index candidates | 43 authored: Q1–Q6 and Q7–Q9 | 43 source/math-reviewed | 0 | Q1–Q6: 10 official IDs absent and 4 noncanonical IDs present (exact list in the reconciliation note); all 34 remain blocked from operational grading by shared rows. Q1.2's loaded-coordinate matcher and method B correction now have source-grounded regressions. Q5.5 memo angle labels/ticks still need visual inspection. Q7–Q9 tests pass; independent QA confirms Q8's 17 marks and treats memo-labeled Q9.2 only as an alternative route to the single Q9.1 exam item. The Q1.2 S7 ledger metadata still cites the wrong memo row and lacks pinned PDF hashes. |
| 2022 | P2 | 52 index rows; 54 official subquestions currently reconciled | 54 authored in Q1–Q10 (150 marks) | 40 in Q1–Q6 source/math-reviewed; Q7–Q10 independent QA pending | 0 | All assets are draft/formative-only; no runtime grading or browser integration. Q2.5 preserves both official memo phrasings without an invented 1+1 split; step scoring remains unresolved. Q3.2 excludes a diagnostic claim contradicted by the source question/memo; Q3.3.1 preserves the memo's 68.62° staged-rounding answer beside the exact-angle 68.63° discrepancy. Q10.3's source-conflicting triangle ratio was corrected to AS/AC=SD/CR and needs independent QA. |
| 2023 | P1 | 51 | 51 detached candidates | 0 completed full-family reviews documented | 1 | Four question-range drafts remain detached; only the preserved Q1.1.1 slice is in the local catalogue. |
| 2023 | P2 | 53 | 53 detached candidates | Targeted findings only; no complete review count | 0 | Drafts remain detached; Q1–Q5 and Q6–Q10 handoffs report loader, source, marking and diagram dependencies. |
| 2024 | P1 | 49 | 49 | Q1 and Q3: 10 subquestions had source/math and mark-total review; Q3.2/Q3.3 each had 30 variants checked. | 0 | Q1.2 now matches the exact loaded official coordinate string, and method B's two incorrect shared steps were corrected to the memo; six focused matcher/loader tests pass, with independent source re-review complete. Q3 CLI remains blocked by the exact-year pool registry. Q4–Q6 QA identified Q5/Q6 source-mark and skill-ID defects. |
| 2024 | P2 | 50 | 50 | No full-paper count certified | 0 | Q9.1 shared rows describe OMB=90° rather than A1=40°; Q9.2 rows use `euclidean.circle` instead of the runtime skill. The source-backed bounded S/R proposal is recorded separately; both shared rows remain unchanged. |
| 2025 | P1 | 49 | 49 | Q3–Q5: 17 anchor subquestions; Q7: 4 subquestions. Mark-map and pool-readiness caveats remain. | 1 | Q4.5 historical pool digest mismatch; Q7.3.2 official memo's displayed intermediate conflicts by one cent with its final answer; old ledger parsing and trusted registry configuration block activation. |
| 2025 | P2 | 53 index rows (28 Q1–Q5 + 25 Q6–Q11), including Q2 assets now copied into main | 53 candidate packages in main | 31 targeted subquestions reviewed: five Q2 skills, Q5.2.2, and Q6–Q11 mathematics. Q2's 50 variants have independent source/math review; Q6/Q7/Q10/Q11 post-fix independent mark-map review is complete. | 0 | Q5.2.2's two official interval forms now score 2/2, while five invalid/contradictory forms score 0/2; scoped runtime fix passes 24 focused tests. Its pool remains draft/formative-only. The 10 histogram variants remain inactive pending validated rendering; the other 40 Q2 variants are formative content only pending runtime readiness. Q10.2's second route remains prose-only; no Paper 2 family is browser-integrated. |

## Readiness totals at this checkpoint

- **Indexed candidate rows:** 1,181. The 2022 P1 Q1–Q6 correction adds six net missing rows; current source findings add seven for 2014 P2 and two for 2022 P2, producing an **interim adjusted candidate sum of 1,196** only if all other candidate rows are valid and unique. Exact official totals for the 24 papers remain under audit.
- **Authored package candidates:** 402. This includes detached 2023 drafts, 2025 P2 Q1–Q11 candidate packages, 43 authored 2022 P1 Q1–Q9 subquestions, and 54 authored 2022 P2 Q1–Q10 subquestions. Authorship does not mean independent review or formal assessment readiness.
- **Provisional remaining authoring gap:** 794 (1,196 interim adjusted candidate sum − 402 package candidates), assuming all other candidate rows are valid and unique. Seven calendar days remain from 6–12 December inclusive: **794 ÷ 7 = 113.4**, or **114 per day rounded up**. This planning rate will change as the 24-paper source audit finishes; QA and integration are additional work.
- **Documented question-level mathematics/source review scopes:** 145 subquestions across 2022 P1 Q1–Q9 (43), 2022 P2 Q1–Q6 (40), 2024 P1 Q1/Q3 (10), 2025 P1 Q3–Q5/Q7 (21), and targeted 2025 P2 Q2/Q5/Q6–Q11 (31). Q2.5 and Q3.3.1 retain explicit marking/rounding caveats; this count does not imply every step mark or runtime route is verified.
- **Independently checked variants:** 170 arithmetic/identity checks across 2024 P1 Q3.2/Q3.3 (60), 2025 P1 Q7.2/Q7.3.2 (60), and 2025 P2 Q2 (50). The Q7.2 active pool is now ten items; the 20 surplus IDs remain in a hash-matched recovery copy. Q7.3.2 retains its memorandum rounding note; the 10 Q2 histogram variants remain inactive pending graph rendering/scoring. These checks do not create formal assessment eligibility.
- **V7 catalogue entries:** 2 source-verified question identities (2023 P1 Q1.1.1 and 2025 P1 Q1.1.1). **Newly browser-integrated this milestone: 0.** Five 2025 P2 Q2 question packages and 50 variants were copied into the main content tree; none were added to the V7 catalogue.
- **Versioned activation-ready families:** 0. The content registry currently has no trusted public keys, trusted source hashes, or trusted registry head; the historical P1 completion ledger also remains invalid JSON. No key or approval gate was bypassed.
- **Blocked content:** a corpus-wide distinct blocked-subquestion count is not certified because current blockers mix question, route, pool and registry scopes. The explicit 2022 P1 Q1–Q6 marking block is 34 subquestions; other named blockers are listed by identity in the table and linked evidence rather than added into a misleading aggregate.
- **Variant consolidation:** 40 surplus IDs have been removed from active pools: 20 from 2025 P1 Q1.1.1 (30 → 10), and 20 from 2025 P1 Q7.2 (30 → 10). Both full pools remain recoverable; Q7.2 has a SHA-256-pinned selection manifest and recovery copy. No unreviewed pool was trimmed.

## Topic progress

| Year / paper | Topic family | Authored or reviewed scope | State |
|---|---|---|---|
| 2022 P1 | Algebra, sequences, functions, finance and calculus | Q1–Q6: 34; Q7–Q9: 9 additional official parts (37 marks), covering derivatives, curve/tangent analysis and minimum distance. | Independent source/math review covers all 43. Shared answer/step-mark indexes block operational grading for Q1–Q6. Q5.5 memo angle labels need visual checking. The Q9 memo's “9.2” is an alternative route, not a second exam item. |
| 2022 P2 | Statistics, analytical geometry, trigonometry, geometry and probability | Q1–Q10: 54 official subquestions, 150 marks, with templates, playbooks and objectives in the main content tree. | Q1–Q6: 40 source/math-reviewed, with Q2.5 mark mapping unresolved and Q3.3.1 68.62°/68.63° rounding note. Q7–Q10: 14 authored and test-passing; independent QA pending. Q10.3's ratio correction is source-backed but not activated. No browser integration or assessment-ready family. |
| 2024 P1 | Algebra and sequences/GP | Q1 (7 subquestions) and Q3 (3 subquestions); Q3 has two 30-item variant pools independently checked. | Q1.2 loaded-answer matching and both five-mark methods now pass focused tests and independent source re-review. The Q1.2 S7 ledger row still has incorrect memo-row metadata and no pinned source hashes. Q3 registry/CLI gate remains. |
| 2025 P1 | Algebra | Q1 (6 subquestions) and Q2 (5 subquestions) have authored packages. | No newly authored content this milestone; package-level independent QA remains incomplete. |
| 2025 P1 | Sequences and series | Q3 (4 subquestions). | Anchor math reviewed; stale Q3.4 strings were corrected earlier; exact runtime/variant readiness remains gated. |
| 2025 P1 | Functions, logarithms and calculus | Q4 (6) and Q5 (7). | Anchor math checked; objective/variant IDs, fine mark splits and Q4.5 digest require reconciliation. |
| 2025 P1 | Finance | Q7 (4 subquestions); Q7.2 now has 10 active variants (20 removed to recovery); Q7.3.2 retains 30. | Nine focused Q7 tests pass after consolidation. The generator now uses the memo's two official four-mark Q7.2 routes and respects the reviewed ten-ID manifest; the Q7.3.2 full-precision routes pass. The memo's displayed Q7.3.2 intermediate still differs from the final cent answer, so formal marking stays gated. |
| 2025 P2 | Trigonometry and geometry | Q6–Q11 (25 subquestions) authored with worked solutions, objectives and playbooks. | 22 focused tests pass; post-fix source/mark-map review is complete; no new variants were activated. |
| 2025 P2 | Statistics / histogram | Q2 includes five subquestions and 50 variants, independently reviewed and now present in the main content tree. | Five skill IDs match across template/pools/objectives; 40 variants pass math review for formative content; 10 histogram variants remain inactive pending variant-specific rendering and graph scoring. |

## Required source-certification work

For all 24 paper/year pairs, reconcile every printed leaf-question ID and subpart with the original examination and authentic memorandum, then update the candidate index under a separate reviewed correction. Do not overwrite this checkpoint or the 5 December historical inventory. The misidentified 2025 P2 memo remains quarantined; its byte-matching authentic DBE memo is the sole authority. The similarly named processed P2 memo OCR/page-render folder is stale P1 output and was not used as source evidence.

## Evidence references

- Historical source-index baseline: `docs/agent-integration/coverage-2014-2025.md`.
- 2022 P1 Q1–Q3 independent review: `docs/agent-qa/2022_p1_q1_q3_independent_review.md`.
- 2022 P1 Q4–Q6 independent review: `docs/agent-qa/2022_p1_q4_q6_independent_source_math_qa_2026-12-06.md`.
- 2022 P1 Q7–Q9 independent review: `docs/agent-qa/2022_p1_q7_q9_independent_source_math_review_2026-12-06.md`.
- 2022 P1 Q1–Q6 source/index reconciliation: `docs/agent-integration/2026-12-06-2022-p1-q1-q6-index-reconciliation.md`.
- 2022 P2 Q1–Q3 author test: `tests/test_2022_p2_q1_q3_content.py` (3 passed; independent QA pending).
- 2022 P2 Q1–Q3 independent review: `docs/agent-qa/2022_p2_q1_q3_independent_source_math_review_2026-12-06.md`; Q2.5 mark-contract re-review: `docs/agent-qa/2022_p2_q2_5_mark_contract_re_review_2026-12-06.md`.
- 2022 P2 Q4–Q6 independent source/math QA: `docs/agent-qa/2022_p2_q4_q6_independent_source_math_review_2026-12-06.md` (21 subquestions, 60 marks); author regression: `tests/test_2022_p2_q4_q6_content.py` (3 passed).
- 2022 P2 Q7–Q9 author regression: `tests/test_2022_p2_q7_q9_content.py` (3 passed; independent QA pending); Q10 ratio correction regression: `tests/test_2022_p2_q10_content.py` (2 passed; independent QA pending).
- 2025 P1 Q7.2 ten-variant active selection: `data/processed/tutor/variant_pools/2025_P1_Q7.2_selection_manifest.json`; full 30-item recovery: `reports/quality-gates/variant-pool-recovery/2025_P1_Q7.2_pool.pre-ten-variant_2026-12-06.json`.
- 2024 P1 Q1.2 loader correction and independent source re-review: `docs/agent-integration/2026-12-06-2024-p1-q1-2-loader-correction.md`.
- 2024 P1 Q1–Q3 review: `docs/agent-qa/2024_p1_q1_q3_independent_review_20261206.md`.
- Shared Q1.2, Q3.3 and Q7.3.2 follow-up: `docs/agent-qa/2026-12-06_shared_blocker_fixes_independent_review.md`.
- 2025 P1 Q3–Q5 review: `reports/independent-qa/2025_P1_Q3_Q5_independent_review.md`.
- 2025 P1 Q7 follow-up: `reports/quality-gates/2025_P1_Q7_full_precision_followup_2026-12-06.md`.
- 2025 P2 Q6–Q11 initial review: `docs/agent-qa/2025_p2_q6_q11_independent_review.md`; post-fix independent review and addendum: `docs/agent-qa/2025_p2_q6_q7_q10_q11_postfix_review.md` and `docs/agent-qa/2025_p2_q6_q7_q10_q11_postfix_review_addendum_2026-12-06.md`.
- 2025 P2 Q2 independent variant/math and skill reconciliation reviews: `docs/agent-qa/2025-p2-q2-variant-review.md` and `docs/agent-qa/2025-p2-q2-skill-reconciliation-review.md`.
- 2025 P2 Q5.2.2 bounded runtime-scoring correction and regression: `docs/content-reviews/2025_P2_Q5_2_2_runtime_scoring.md` (independently reviewed before selective integration; 24 focused tests pass; variants remain draft/formative-only).
- 2025 P1 Q7.2 ten-variant selection and recovery manifest: `data/processed/tutor/variant_pools/2025_P1_Q7.2_selection_manifest.json`.
- 2024 P2 statement/reason source review and bounded non-activating proposal: `docs/agent-integration/2026-12-06-2024-p2-statement-reason-proposal.md`.
- V7 manual test and defect register: `reports/website-builder/v7-defect-register.md` in the vNext worktree.
- 2024 P1 grouped owner-review bundle (content review only; not activation): `reports/quality-gates/owner-review-bundles/2026-12-06-2024-P1-Q1-Q3-content-review.json`.
- 2025 P2 post-fix source/mark QA: `docs/agent-qa/2025_p2_q6_q7_q10_q11_postfix_review.md`.

This is a dated checkpoint. Update it when shared-index corrections, visual source checks, and any later batches finish; do not replace the historical 5 December report.
