# Independent Post-Fix Source QA — 2025 P2 Q6, Q7, Q10 and Q11

**Review date:** 2026-12-06  
**Reviewer:** Independent read-only QA  
**Purpose:** Verify the listed draft template corrections against the authentic DBE 2025 November Mathematics P2 memorandum, check the Q11.2.1 skill join, and separate source/template correctness from runtime grader route loading.

## Current state

This review made no changes to source material, templates, playbooks, objectives, grading code, or tests. The four corresponding playbooks remain draft-only and not eligible for formal mastery. This report is the only file created by this review.

## Source lineage and inspection limits

- Local authentic memorandum: `data/raw/memos/2025_nov_p2_memo_maths_official_dbe.pdf`; SHA-256 `3EF079AF681B149DFFE25FB72393401F8370B3F0952B1AF3F4026920F01B6A4C` (matches the requested hash). I extracted the relevant printed pages directly from this raw PDF with Poppler `pdftotext -layout`; I did not use the processed OCR/page-image derivative.
- Local question paper: `data/raw/exams/2025_nov_p2_exam_maths.pdf`; SHA-256 `C2328B6C16333A0185DB91DA36A8CA9E36530E02A0F43844D4955B82C56B031A`.
- Official DBE 2025 exam listing: [2025 November Exam Papers](https://www.education.gov.za/Curriculum/NationalSeniorCertificate%28NSC%29Examinations/2025NovemberExamPapers.aspx). I resolved its English Paper 2 download and the official memorandum download. The official Paper 2 downloaded into a temporary directory had the exact same SHA-256 as the local question paper above, confirming file identity.
- Official paper scan pages 6–8 yielded no extractable text in `pdftotext`; I could verify its identity against the official DBE download, but could not independently read the scanned question wording in this pass. Therefore the Q6.2 “constant difference is NOT zero” wording is **NOT_VERIFIED by this reviewer**. The memo’s own seven-mark allocation is verified; the solution’s exclusion of the zero-difference branch is valid conditional on that source wording.
- Official memo PDF: [2025 DBE Mathematics P2 Marking Guidelines](https://www.education.gov.za/LinkClick.aspx?fileticket=0Hh6qly8lfU%3D&forcedownload=true&mid=14845&portalid=0&tabid=5742). Printed pages 2, 16–17, 21, and 23–26 were used. Page 2 defines `S` as a statement mark independent of a reason, `R` as a reason mark awarded only when its statement is correct, and `S/R` as one mark requiring both.

## Findings by correction

| Subquestion | Official marks | Independent source-to-template finding |
|---|---:|---|
| 2025 P2 Q6.2 | 7 | **Memo allocation confirmed; question-condition caveat.** Printed memo p.16 gives two OR-separated methods, each with seven ticks: common-difference equation, double-angle identity, standard form / route-specific algebra, factor(s), both factor equations, (x=116.57^\circ), and the general solution (116.57^\circ+180^\circ k). The draft has seven ordered scoring steps with one mark each. Its `tan x = -2 OR tan x = 1` line is equivalent to the memo’s two factor equations: dividing by `cos x` loses no roots because `cos x=0` makes neither factor zero. Excluding `tan x=1` is mathematically required only if the paper’s stated nonzero-common-difference condition is present; that question wording remains **NOT_VERIFIED** here. No extra mark is claimed for the exclusion. |
| 2025 P2 Q7.5 | 4 | **Confirmed.** Printed memo p.17 allocates one tick each for `x=22.5°`, the transformed inequality `(tan 2x−1)(cos 2x) ≤ 0`, the first interval, and the second interval. The draft has those four separate steps and the official total of 4. The stated solution `[0°,22.5°] ∪ [112.5°,135°)` has the correct included zero endpoints and excludes 135°, where `tan 2x` is undefined. |
| 2025 P2 Q10.2 | 3 | **Primary route confirmed.** Printed memo p.21 gives `SPQ=125°` with S and R (two separate marks), no mark for repeating the given `S1=R=55°`, and one R mark for the co-interior reason leading to `PQ ∥ SR`. The draft’s S, R, R steps and 3-mark total match those semantics. The second official route is described as a valid alternative in the Q10 playbook, but is not a structured route in the template; runtime acceptance of it is not established by this review. |
| 2025 P2 Q11.1.1 | 2 | **Confirmed.** Printed memo p.23: one S mark for the proportionality statement and one answer mark for `FD/CF=2/3`. The draft’s ratio statement and answer steps total 2. |
| 2025 P2 Q11.1.2 | 4 | **Confirmed.** Printed memo p.23 allocates marks to `(4/3)x`, the `BA/EA=BD/FD` statement, substitution, and `11/4`. The draft has those four milestones and a 4-mark total. |
| 2025 P2 Q11.1.3 | 4 | **Confirmed.** Printed memo p.24 ticks region subtraction, the area formula for triangle GCF, the area expression for GFDA, and the final ratio. The draft maps one step to each and totals 4. |
| 2025 P2 Q11.2.1 | 2 | **Mark map and primary skill join confirmed; related-skill caveat below.** Printed memo p.25 marks the ratio statement S and the proportionality reason R, then shows the rearranged requested result within the same 2-mark scheme. The draft assigns one S and one R and does not add a mark for the rearrangement. The `skill_id` is `geometry.proportion` consistently in template, Q11 playbook, and linked teaching objective `TO_2025_P2_Q11_11_2_1_PARALLEL_SEGMENT_RATIO_V1`. The template’s separate `requires_skills` list also includes `geometry.area_ratio`; its rationale is not documented in the playbook or objective. |
| 2025 P2 Q11.2.3 | 3 | **Confirmed.** Printed memo p.25 allocates S for the common-angle statement, one S/R mark for the tangent-chord statement-and-reason pair, and one S OR R mark for the third-angle/similarity step. The draft records those three mark conditions and totals 3. |
| 2025 P2 Q11.2.5 | 4 | **Confirmed.** Printed memo p.26 ticks `PR=QR·PZ/PQ`, the statement `PR=PW·QR/QE`, `PW=QE·PZ/PQ`, and `PQ=√(RQ·QZ)`. The draft has one mark for each. The requested final expression follows by substitution but has no separate official tick, as the draft’s source note states. |

The checked subset covers 33 marks: Q6.2 (7), Q7.5 (4), Q10.2 (3), and the six reviewed Q11 subquestions (19). This is a source-to-template mark-map check, not a whole-paper certification.

## Residual issues and dependencies

1. **Q6.2 condition:** exact question wording must be independently read from the source paper image before the branch exclusion can be certified against the question. The local paper is byte-identical to the official DBE download, but this review could not read its scanned page. Keep this claim `NOT_VERIFIED` until an independent visual source read is recorded.
2. **Q11.2.1 related skill:** `requires_skills` includes `geometry.area_ratio`, while the question, primary skill, linked objective, and playbook concern parallel-segment proportionality. Existing `question_loader.subquestion_info()` exposes `requires_skills`; `scripts/cli_tutor.py` treats it as a cross-section prior-skill context prompt (and may report missing prior work). This is not a hard assessment block, but it can solicit irrelevant learner history. The content owner should remove it or document the intended prerequisite before activation. No edit was made.
3. **Q10.2 alternative route:** the official second route is present in prose in the playbook, not as a structured template route. This review verifies the primary route only. Do not infer runtime grader support from the playbook text.
4. **Runtime and activation:** no grader route loader, active marking rule, registry, or activation gate was changed or tested here. Source-to-template correctness does not demonstrate runtime mark delivery.

## Verification and tests

- Source hashes: checked as above; the local and official English Paper 2 PDF hashes matched exactly.
- Manual source checks: raw official memo pages 16–17, 21, and 23–26; no processed OCR/page-image derivative used.
- Tests run by this reviewer: **none**. The coordinating agent reported a focused suite of 22 passing tests in 0.49 s; that result is not attributed to, or treated as, independent mathematical QA.
- Independent QA result: the specified mark totals and step mappings are verified except for the Q6.2 prompt-condition caveat. Q11.2.1’s primary skill join is consistent; its extra `geometry.area_ratio` prerequisite remains unresolved.

## Exact files reviewed and created

Reviewed:
- `data/processed/tutor/question_templates/template_2025_P2_Q6.json`
- `data/processed/tutor/question_templates/template_2025_P2_Q7.json`
- `data/processed/tutor/question_templates/template_2025_P2_Q10.json`
- `data/processed/tutor/question_templates/template_2025_P2_Q11.json`
- `data/processed/tutor/playbooks/2025_P2_Q6.json`
- `data/processed/tutor/playbooks/2025_P2_Q7.json`
- `data/processed/tutor/playbooks/2025_P2_Q10.json`
- `data/processed/tutor/playbooks/2025_P2_Q11.json`
- `data/processed/tutor/teaching_objectives/TO_2025_P2_Q11_11_2_1_PARALLEL_SEGMENT_RATIO_V1.json`
- `src/tutor/question_loader.py`, `src/tutor/analyst.py`, `scripts/cli_tutor.py` (read only, to trace `requires_skills` handling)
- The two raw local DBE PDFs identified in Source lineage.

Created:
- `docs/agent-qa/2025_p2_q6_q7_q10_q11_postfix_review.md` — this independent review only.

## Proposed integration contract

Keep these assets in draft status. Before activation, record an independent visual read of Q6.2’s question wording; resolve or justify Q11.2.1’s `geometry.area_ratio` cross-section prerequisite; and represent/verify Q10.2’s second official route in the marking contract if it must be scored by the grader. The grader owner should separately demonstrate that each official route reaches the intended mark count. This report itself does not authorize activation or alter any marking behavior.
