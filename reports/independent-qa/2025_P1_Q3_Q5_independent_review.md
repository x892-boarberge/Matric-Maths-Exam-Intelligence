# Independent QA: 2025 P1 Questions 3-5

**Review date:** 2026-12-05  
**Purpose:** Independently review the current Q3-Q5 author corrections against the 2025 DBE Mathematics P1 exam and memorandum, with attention to Q4.6, Q5.3.1-Q5.3.2, Q4.1/Q4.3 sampling ranges, identifiers, marks, and focused tests.  
**Current state:** The anchor answers reviewed below are mathematically consistent with the official question and memo text. This is not a blanket content or assessment-readiness certification. One definite stale-content defect and several identity/marking-evidence gaps remain. This review did not promote the 30-item pools to independent-assessment or mastery status.

## Evidence and scope

The document register identifies data/raw/exams/2025_nov_p1_exam_maths.pdf and data/raw/memos/2025_nov_p1_memo_maths.pdf as official DBE documents in the canonical November corpus. I inspected the exam's printed pages 4-6 in the existing page renders and checked the memo's printed pages 7-10 in the text extraction associated with the official memo. The memo extraction retains the printed page headers and question sequence. I could not render the memo PDF pages in this review, so exact placement of printed ticks and finer method-mark interpretation are NOT_VERIFIED. The anchor answers and question mark totals are readable in the source text.

Evidence labels:

- SOURCE-VERIFIED: source identity and page/question linkage match the official registered document; exact page text was reviewed. For the exam, this includes visual review of the page renders. For the memo, tick placement is subject to the rendering limitation above.
- MATH-CHECKED: independently recomputed from the printed question's givens and/or graph, without relying on author-test results.
- NOT_VERIFIED: current evidence does not establish the claim, variant behavior, runtime linkage, or exact mark split.

### Official subquestion coverage and anchor findings

The printed question totals are Q3 = 10 marks, Q4 = 10 marks, and Q5 = 18 marks. Template subquestion identifiers and mark totals match the printed question structure and the memo-step CSV totals. These totals alone do not validate each step's marking rule.

| Canonical question ID | Official marks | Anchor result reviewed | Review status |
|---|---:|---|---|
| 2025_P1_Q3.1 | 2 | First differences 35, 33; second difference -2; continue 31, 29; T_5 = 164 m. | SOURCE-VERIFIED; MATH-CHECKED |
| 2025_P1_Q3.2 | 3 | 2a=-2, 3a+b=35, a+b+c=36; hence T_n=-n^2+38n-1. | SOURCE-VERIFIED; MATH-CHECKED |
| 2025_P1_Q3.3 | 3 | Downward quadratic has vertex at n=19; T_19=360 m. | SOURCE-VERIFIED; MATH-CHECKED |
| 2025_P1_Q3.4 | 2 | Setting T_n=104 gives (n-3)(n-35)=0; the second time is n=35 s. | SOURCE-VERIFIED; MATH-CHECKED; playbook defect below |
| 2025_P1_Q4.1 | 1 | t=log_(1/3)(3)=-1. | SOURCE-VERIFIED; MATH-CHECKED |
| 2025_P1_Q4.2 | 1 | A=(1;0). | SOURCE-VERIFIED; MATH-CHECKED |
| 2025_P1_Q4.3 | 2 | Swapping coordinates and converting back gives f-inverse(x)=(1/3)^x. | SOURCE-VERIFIED; MATH-CHECKED |
| 2025_P1_Q4.4 | 1 | Inverse horizontal asymptote is y=0. | SOURCE-VERIFIED; MATH-CHECKED |
| 2025_P1_Q4.5 | 3 | Inverse is decreasing exponential with horizontal asymptote y=0, y-intercept (0;1), and any other point on the curve. | SOURCE-VERIFIED; MATH-CHECKED at anchor level; pool scoring not independently re-run |
| 2025_P1_Q4.6 | 2 | h(x)=(1/3)^(x-5); x>4 implies exponent >-1; y-range is 0<y<3. | SOURCE-VERIFIED; MATH-CHECKED; detailed mark split NOT_VERIFIED |
| 2025_P1_Q5.1 | 1 | g is undefined at x=3, so domain is x in R, x != 3. | SOURCE-VERIFIED; MATH-CHECKED |
| 2025_P1_Q5.2 | 1 | Downward parabola with maximum 8; range y<=8, including the vertex. | SOURCE-VERIFIED; MATH-CHECKED |
| 2025_P1_Q5.3.1 | 2 | From the given graph, g(x)<=f(x) for 3<x<=5; exclude the pole, include equality at the intersection. | SOURCE-VERIFIED; MATH-CHECKED; detailed mark split NOT_VERIFIED |
| 2025_P1_Q5.3.2 | 2 | From the given graph, f(x)<6 for x<1 or x>5; strict endpoints are excluded. | SOURCE-VERIFIED; MATH-CHECKED; detailed mark split NOT_VERIFIED |
| 2025_P1_Q5.4 | 3 | f(x)=a(x-3)^2+8; use (5;6) to get a=-1/2; expand to -1/2 x^2+3x+7/2. | SOURCE-VERIFIED; MATH-CHECKED |
| 2025_P1_Q5.5 | 6 | M=(-1;0); solving g(x)=0 gives T=(7/2;0); MT=9/2. | SOURCE-VERIFIED; MATH-CHECKED |
| 2025_P1_Q5.6 | 3 | f'(x)=-x+3; at x=5, slope is -2; tangent through (5;6) is y=-2x+16. | SOURCE-VERIFIED; MATH-CHECKED |

## Findings requiring correction or qualification

### 1. Definite stale Q3.4 teaching copy

The Q3.4 demonstration and answer-book layout now correctly use 104 m and roots 3 and 35. But the same playbook retains the old example in hack, trap, and presentation at lines 106-108: T_n=30, roots 3 and 9, and "second time = 9 s." This conflicts with the official 2025 source and the corrected answer n=35 seconds. A learner could receive the wrong answer from those fields even though the demonstration is correct. Do not use the Q3.4 playbook as a completed teaching asset until all three stale strings are corrected.

### 2. Q4.1 and Q4.3 sampling ranges

The current Q4.1 denominator candidates are 2-7, and Q4.3 candidates are 2-31. Both exclude denominator 1, which would give logarithm base 1, and both retain denominator 3, the official anchor log_(1/3). For each integer b>1, 1/b is an admissible positive logarithm base below 1, so the inspected ranges are mathematically valid for the reciprocal-base family. Q4.1's 30-pool construction uses b=2...7 and powers 1...5, yielding positive points b^k and answer t=-k; this is mathematically coherent.

Limit: the current focused Q4 variant suite's SUBS includes 4.1, 4.2, 4.4, and 4.6, but not 4.3. The Q3-Q5 template test checks only that Q4.1/Q4.3 ranges are above 1 and contain 3. It does not exercise all Q4.3 pool variants through the runtime loader/scorer. The Q4.3 range itself is MATH-CHECKED; complete Q4.3 pool/runtime behavior is NOT_VERIFIED here.

### 3. Q4 pool identity and template consistency

The source question ID and source_subquestion fields in the Q4.1/Q4.6 pool entries are correct, but the generator at scripts/gen_2025_p1_q4_remaining_pools.py:18 produces duplicated parent fragments in variant IDs: for example Q4.1 uses 2025_P1_Q4.4.1_VAR_01 and Q4.6 uses 2025_P1_Q4.4.6_VAR_01. The same format affects its Q4.2 and Q4.4 pools. These IDs are not canonical subquestion identities and tests currently check source fields, not this ID format. They are a reconciliation risk for exposure records, lookup, and cross-file joins; correct through an explicit, collision-checked identity migration before using them as stable exposure IDs.

Q4.6 also retains ranges.base=[2,3,4] while its prompt has no {base} slot, its answer and steps are fixed to 1/3 and 0<y<3, and the template does not link a variant pool. Separately, the Q4.6 template's skill is functions.transformation, while its playbook, objective, and pool use functions.log.range. That may be a broad-versus-specific taxonomy choice rather than a mathematics error, but no reconciliation contract or test establishes which ID should govern runtime routing. Treat Q4.6's variable template fields and skill routing as NOT_VERIFIED until the anchor-versus-variant contract is explicit.

### 4. Objective ID references do not exactly match objective records

For 16 of the 17 Q3-Q5 playbook entries, teaching_objective_ids omits the _V1 suffix present in the matching objective record's objective_id. Q4.3 is the only exact match. Examples include Q4.6 (TO_2025_P1_Q4_6_Y_RANGE in the playbook versus TO_2025_P1_Q4_6_Y_RANGE_V1 in the objective file) and Q5.3.1 (...GRAPH_INTERVAL_ENDPOINTS versus ...GRAPH_INTERVAL_ENDPOINTS_V1). The inspected teaching_objectives.find_for runtime indexes by question ID and misconception ID rather than consuming this array, so this review does not conclude that runtime teaching currently fails. It does conclude the explicit playbook-to-objective references are not exact IDs, and the focused tests mostly assert that the arrays are non-empty. Either make references exact or document and test an explicit alias resolver before asserting these mappings are verified.

The template skill taxonomy is also broader than the playbook/pool taxonomy in multiple rows (for example Q4.1/Q4.3 use functions.log in the template and more specific skills in playbook/pool). Do not treat this as a defect by itself; record the intended parent/child skill resolution contract so templates, pools, diagnostic scopes, and evidence use compatible identities.

### 5. Two-mark totals are supported; finer step splits are not established by the memo text reviewed

The official source totals are 2 marks for Q4.6, Q5.3.1, and Q5.3.2, matching the templates and memo-step CSV totals. The playbooks/CSV currently allocate these as one mark for a method/critical value and one for a final interval. The memo text extraction shows the accepted answer forms and two marks, but does not make those particular working-versus-answer allocations explicit. For Q5.3.2, the memo extraction places checks beside both outside inequalities; the current split assigns the first mark to both critical values and the second to the combined final statement. The PDF tick placement was not visually rendered in this review. Therefore the 1+1 allocations are NOT_VERIFIED as official per-step rules; focused tests checking only summed marks cannot settle this. Keep official totals, and have an independent marker compare each individual scoring row against a rendered original memo page before formal assessment use.

## Focused-test review and reported outcomes

The focused tests provide useful structural and regression checks: subquestion IDs, anchor answer strings, mark totals against the existing memo-step CSV, selected diagnosis controls, and synthetic variant scenario assertions. They do not by themselves establish source correctness or independent mathematical review:

- tests/test_2025_p1_q3_q5_template_completeness.py asserts source metadata fields, expected subquestion sets, mark totals, valid denominator lower bounds, and anchor answer strings. It does not hash or inspect the official source pages and does not validate the Q4.6 parameter/skill contract or individual per-step mark allocation.
- Q3/Q4/Q5 pool tests call src.tutor.whole_paper_quality_gate._validate_variant_package, a project validator also used by the tests themselves. A VALIDATED result from that same code is not evidence of an independent reviewer, and these tests do not certify pools for independent assessment/mastery.
- tests/test_s7_2025_p1_q4_remaining.py validates Q4.1/Q4.2/Q4.4/Q4.6 pool packages; it does not include Q4.3. Its source-identity assertions do not enforce canonical variant_id format.
- The Q3 tests do not assert Q3.4's hack, trap, and presentation text, so the stale 30 m / 9 s material can pass while answer fields are correct.
- The Q3-Q5 template test checks objective-ID arrays for truthiness, not exact resolution against objective records. Existing Q4.5 test expects the bare, non-versioned ID, so it preserves rather than detects this discrepancy.

**Author-reported outcomes (not run by this reviewer):**

- tests/test_2025_p1_q3_q5_template_completeness.py: 2 passed.
- Combined Q3-Q5 suites: 24 passed, 1 failed in 459.79 seconds.
- Reported failure: test_q4_5_actual_cli_teaching_probe_and_variant_retry_are_linked. Current Q4.5 pool SHA-256 e88e911eaf781a7377be5db145fde055ae5d8532f687cd8c3e5a246bace13422 differs from the historical ledger's expected pool SHA-256 b34212ea66bf78bc25cdd61f03637edd6957e1c761d8bcedef379901ef2038a. This is an unresolved version/ledger reconciliation failure, not evidence against Q4.5 anchor mathematics. The historical report was not changed.

No tests were executed by this reviewer. No manual browser test, variant-pool activation, or production assessment use was performed or approved by this review.

## Verified and not-verified scope

**Verified at anchor level:** Official exam question identities and mark totals for Q3-Q5; mathematical answer/working for Q4.6 and Q5.3.1-Q5.3.2; validity of the Q4.1/Q4.3 positive reciprocal-base sampling ranges; the other anchor answers listed in the table.

**Not verified:** Every one of the 30 variants in each pool by a distinct independent reviewer; Q4.3 pool runtime/scoring; exact fine-grained allocation of the three two-mark answers; resolution of the 16 versioned objective-reference differences; Q4.6 template variation/routing; or integration/browser readiness. The pool files remain 30-item drafts in the current checkout. This report does not change their status.

## Dependencies and proposed integration contract

Before any readiness promotion:

1. Correct every stale Q3.4 copy and add a regression assertion for the corrected target value and both roots.
2. Reconcile Q4 variant IDs and objective IDs against canonical question/subquestion IDs; collision-check any rename and preserve historical references.
3. Decide whether Q4.6 is an exact source-anchor item or a parameterized family. Keep prompt, base, expected answer, marking, skill, and linked pool mutually consistent under that decision.
4. Render and independently inspect memo pages 8-9 for Q4.6/Q5.3.1/Q5.3.2; bind each scoring step and partial mark to exact printed source evidence. If the memo only supports whole-answer ticks, do not describe an inferred method split as official.
5. Add a Q4.3 variant runtime regression and exact ID/reference tests. Have a reviewer other than the pool author verify the exact variant set, answers, diagrams/requirements, marking, and source identity; keep all variants in their current non-promoted state until then.
6. Resolve the reported Q4.5 pool-versus-historical-ledger digest mismatch in a new reviewable evidence version; do not overwrite the historical ledger to make the comparison pass.

**Proposed integration contract:** Question identity is year_paper_question.subquestion; a variant record must carry that same source question and subquestion independently of its stable variant ID. A linked objective reference must resolve to the exact versioned objective record or through a documented alias map. An approved mark-step scheme must preserve the official question total and cite the source line/tick supporting each step. A pool may be used for practice only within its current authorized scope; this review grants no independent-assessment or mastery status.

## Exact files created by this review

Only this file was created: reports/independent-qa/2025_P1_Q3_Q5_independent_review.md. No question, memo, template, pool, objective, shared grading, test, ledger, or activation file was edited.

## SHA-256 evidence manifest

Hashes identify the exact source and reviewed file versions at review time. They are evidence fingerprints, not approvals. page_04.png-page_06.png are existing rendered exam-page derivatives; raw PDF hashes identify the canonical source documents.

    48f257790ca4400cb9fba5bbaaf9955deeb1dff268f72da80e8e339cd8e95684  data/raw/exams/2025_nov_p1_exam_maths.pdf
    3ce14ca7f0866f4033906d5a569ff9e039859f020c69a5adfbc66d5b18110e39  data/raw/memos/2025_nov_p1_memo_maths.pdf
    ebca186e7ef568f2c65f6fdfbeb5ebd1394d7e0de9dcfa2e5373c9c539bcff1c  data/metadata/exam_document_register.csv
    7227b6cac08ed8686d73b6788d51dd9b84af4d13525add8b0fa60a594c01e26b  data/processed/extracted_text/NSC_Mathematics_2025_Nov_P1_memo.txt
    2d20ded5d96e309fd219616eee11eec60b4a214f3d8ef9292f29edfac03a4ed8  data/processed/memo_step_marks/memo_step_marks_2025_P1.csv
    68f069ed0df3669fa8fbb6f6c6ba61daa8a4ef35dcf159d570d3102ff19d34fa  data/processed/diagnostics/diagnostic_errors_v9.csv
    b3c2515e65d0a5971bba3a8c95b5942ca4b1df58b188740b7e039bb5e6ac666b  data/processed/ocr/pages/2025_nov_p1_exam_maths/page_04.png
    b9f4ea80a213b466fe734ed2d42c0de3d60b906f36e2591ea7a7e75e57571231  data/processed/ocr/pages/2025_nov_p1_exam_maths/page_05.png
    eac94d48d0cffdaeb5a1f00850598a193f43a6a7563ceacf72d3e43337f9f804  data/processed/ocr/pages/2025_nov_p1_exam_maths/page_06.png
    bc2245bd96309f51cce762e78de5e55bd6eab535ca63637a265a1e40d024cb48  data/processed/tutor/question_templates/template_2025_P1_Q3.json
    b56e008ba9c07bedef49cca354a67541f4e086577afacfe913a74cfd6a3cc33d  data/processed/tutor/question_templates/template_2025_P1_Q4.json
    e2a0b924b7eb790f41d0abc61e4850154d5e03fdeddbb672a20fd81338535de0  data/processed/tutor/question_templates/template_2025_P1_Q5.json
    5415089ee07f2abe683b29f9c9867bb09653986fc80adb9773cb950d8a5546ea  data/processed/tutor/playbooks/2025_P1_Q3.json
    caf54fcfd51df36d81ef8a73c317632fed2e8840adf4facc61cf721a092e670c  data/processed/tutor/playbooks/2025_P1_Q4.json
    8578eb2fe7c793b0e4938813573f510ba2b02e4368e29eab04b97c079abe554a  data/processed/tutor/playbooks/2025_P1_Q5.json
    35180901c17b1f0ae9f90ba2ff556cc9548fb2a8320054a4252bd5872d889047  data/processed/tutor/teaching_objectives/TO_2025_P1_Q3_1_DIFFERENCES.json
    a5d01ffbdd984e4d19939ee5ee66b56c43a4bab802ec69b9f2530bcb648309a5  data/processed/tutor/teaching_objectives/TO_2025_P1_Q3_2_FIRST_DIFF_INDEX.json
    180e373e7567db660f904aa8788e18bf412c0d99330fcca1247a353d6a4f6eb1  data/processed/tutor/teaching_objectives/TO_2025_P1_Q3_3_DEPTH_AFTER_VERTEX.json
    094b7d6a99fefc21f5f202523ea12b45cca645578b78e0fdda92b8dca50cfae9  data/processed/tutor/teaching_objectives/TO_2025_P1_Q3_4_SECOND_TIME.json
    4559595de860f2d0e59ffad9db831d547e076cc35a7ebec9c07d4adaf2f4ee06  data/processed/tutor/teaching_objectives/TO_2025_P1_Q4_1_RECIPROCAL_LOG.json
    3db8d7edab994ba06c0344ef52a697e26d906164197af4c029ba5fa56fb8fe01  data/processed/tutor/teaching_objectives/TO_2025_P1_Q4_2_X_INTERCEPT.json
    0ec458eb7560afca134614115bb2891a17e5717bdc395463259c0710a1bcf679  data/processed/tutor/teaching_objectives/TO_2025_P1_Q4_3_INVERSE_BASE.json
    7ef35ba4b1026c73651efad6bfeea849271dd5f4c990dd489f3532bdc80d913a  data/processed/tutor/teaching_objectives/TO_2025_P1_Q4_4_INVERSE_ASYMPTOTE.json
    e1243277d2efebd1002cceaafb0d99186fd8724b9c006d2f093c523510f5bba2  data/processed/tutor/teaching_objectives/TO_2025_P1_Q4_5_INVERSE_GRAPH_SHAPE.json
    c269df35449486d3de48139ab553b85a614e2595d16d7672754501f289a70810  data/processed/tutor/teaching_objectives/TO_2025_P1_Q4_6_Y_RANGE.json
    eb31428a82aeb872a206917ef834d13977f4aea062bb37267f243f7c5c04ae67  data/processed/tutor/teaching_objectives/TO_2025_P1_Q5_1_DOMAIN_ASYMPTOTE.json
    e16526b7eee4c01be4bad7ec6635e0d7902f2f35478d717539c14a1b3a5f59d2  data/processed/tutor/teaching_objectives/TO_2025_P1_Q5_2_RANGE_INCLUDES_VERTEX.json
    3fc091a543a5e3e3e6be13da9030c6a71fe370cf3cc665536e7d49675b646dd5  data/processed/tutor/teaching_objectives/TO_2025_P1_Q5_3_1_GRAPH_INTERVAL_ENDPOINTS.json
    e882448007293d96448af0b4750f64c71ad7db8bc30a542a143d0119af84468d  data/processed/tutor/teaching_objectives/TO_2025_P1_Q5_3_2_DISJOINT_INTERVALS.json
    e12fb6849aa3d71ec777bca27e2923bc0460407c6c36919167e57600ff1eff52  data/processed/tutor/teaching_objectives/TO_2025_P1_Q5_4_VERTEX_SIGN.json
    88bd0391ec04054ba7ebae093f9aadfcd15b9b86dd9515bc3734b963953b9df3  data/processed/tutor/teaching_objectives/TO_2025_P1_Q5_5_INTERCEPT_SOURCE.json
    3dcb3507721e480fc5850095d3f174908771203ae9c7a5eb8321df5352f64030  data/processed/tutor/teaching_objectives/TO_2025_P1_Q5_6_TANGENT_GRADIENT.json
    2722e89b44de6afe7b5580aa0d1772cad350ac66e8fb019f3927d48663206c0a  data/processed/tutor/variant_pools/2025_P1_Q3.1_pool.json
    a1aea274c1d2a59f52651916ae14c9c207dab64c04b745f2553276c7fa7fa72c  data/processed/tutor/variant_pools/2025_P1_Q3.2_pool.json
    0fabd972667322cb06497b0363bd8efe1b0f0132b80d66b249d5e34e2585bf38  data/processed/tutor/variant_pools/2025_P1_Q3.3_pool.json
    8909974e39a7550f0e2bd75c3158d249ff0e568dbe293494c0ac79263e310c44  data/processed/tutor/variant_pools/2025_P1_Q3.4_pool.json
    766d054f20bfc851be2eb94fb0df280a4d8afff75feaabe2cecbc938f047d222  data/processed/tutor/variant_pools/2025_P1_Q4.1_pool.json
    d008766946f1a63cc4aae4d3867a705c070424c66fa40811091e9ffa22910a1c  data/processed/tutor/variant_pools/2025_P1_Q4.2_pool.json
    ac948860f1fc4fed4e8e8e56bd75bff5cfc558c33c682c57ec32588499563d88  data/processed/tutor/variant_pools/2025_P1_Q4.3_pool.json
    8fd2692c5c4fc414224f73bd82d81a7b0cc4949e437d63f4062dfacb5e325164  data/processed/tutor/variant_pools/2025_P1_Q4.4_pool.json
    e88e911eaf781a7377be5db145fde055ae5d8532f687cd8c3e5a246bace13422  data/processed/tutor/variant_pools/2025_P1_Q4.5_pool.json
    d16353059f94fce23680f84e08bc3165819f33d8e61c41c9e9866cac92ac7b89  data/processed/tutor/variant_pools/2025_P1_Q4.6_pool.json
    1ed4e21351a999ba873a2e64733b1795fd764c687ac4aa7c57857ad626c179a3  data/processed/tutor/variant_pools/2025_P1_Q5.1_pool.json
    c29d8a30345ba45574ea9e97dfe5031e5c257ae7457aba5915d848111c314699  data/processed/tutor/variant_pools/2025_P1_Q5.2_pool.json
    5e7c5ea5b374784b45c0890519c8db85f5deeb7613f6e75c615a116e4bd7bd1e  data/processed/tutor/variant_pools/2025_P1_Q5.3.1_pool.json
    27c20ffff279eefc9d0ce7d1f968e7ac134bc813f424272f73cf34b219283beb  data/processed/tutor/variant_pools/2025_P1_Q5.3.2_pool.json
    d09fb1b5447dbc5c4d8b1818e4ad907d5b599df258efd9b09e56372a934e04dd  data/processed/tutor/variant_pools/2025_P1_Q5.4_pool.json
    41f0387140c6d58dbf2fffbd4372be34a59a78611e6f0f4c5a93d694bb4e9a87  data/processed/tutor/variant_pools/2025_P1_Q5.5_pool.json
    c77e2f8ea34d2d63fae4fa68e2f6298d353b769007c135592cb3955573c1c254  data/processed/tutor/variant_pools/2025_P1_Q5.6_pool.json
    54a60e6814bc144841638b5f7669d6716e65fbc0960af965f16a7cdef03326fc  tests/test_2025_p1_q3_q5_template_completeness.py
    9415e7da6fe4581c76cbabb0b3ad560606a4a12fca095d383d2b908c363a6e21e  tests/test_2025_p1_q4_5_point_on_curve_marking.py
    fb30cced7b3bbd3d1508d24d5f02cc4c73443ec3d65231bdbe3a19258610642e  tests/test_2025_p1_q4_5_variant_scoring.py
    a564f58995a57c5208323adce97de0f448ee63a63f9372b509862f59f4c2af6e  tests/test_s7_2025_p1_q3.py
    f7bd105e391b711a3ba623dceb59e89e0cb6ec40b3e2853b8fbcfa15e41bfbdb  tests/test_s7_2025_p1_q4_5.py
    774caf86b41f0474b16ce2ca5d046de68ac68db1feae69c6d4ea393bb2cf5694  tests/test_s7_2025_p1_q4_remaining.py
    d9ab9464023c010bc0dbbfe8196168e53d2fcd829c9de5cdacf4ea97f3c11e40  tests/test_s7_2025_p1_q5.py
    143d2670f7f52eb1b2a20f1c69050cdd7086df2e6ea2270bc4fd4df64a7ffd72  scripts/gen_2025_p1_q4_remaining_pools.py
    0265ebec7a2128021c5e227b58b82c0d72bf6ffb37e4f2addaf17e7d80c30a4f  scripts/gen_2025_p1_q5_pools.py
    af1601d63a6c27d92200ab9059fdec7003839d4f55a8e0c7560eda810fdcba43  src/tutor/teaching_objectives.py
    7c37809839e85d58b3318ab6d40e727b7f60fdd3a768c6d760611ab841f07204  src/tutor/whole_paper_quality_gate.py
    5a04231636670449f3b6e16354f477041bb322a52a0c5f9bf5c0fcb96cb54816  reports/quality-gates/p1-completion-ledger.json

