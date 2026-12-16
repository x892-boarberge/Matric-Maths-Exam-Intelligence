# Independent QA: 2023 Mathematics P1 Q1–Q3

**Date:** 2026-12-06  
**Worktree:** Matric-Maths-Exam-Intelligence-2023-p1-q1-5  
**Reviewer:** tanaka_qa  
**Scope:** Read-only source, mathematics, playbook/objective, variant, and linked-diagnostic QA for 2023 Mathematics Paper 1 Questions 1–3.

## Purpose and status

This review checked the original exam and authentic DBE memo against the authored assets. No existing source, question content, template, objective, playbook, variant pool, test, or other file was modified. One independent QA report is the only file created.

The worktree had 68 status entries at the start of the review. Existing changes were preserved.

### Evidence labels

- **SOURCE VERIFIED:** Printed question IDs, marks, anchor answers and memo methods below were checked against the raw 2023 P1 exam PDF and the source-derived memo text. Exam pages 3–4 were visually inspected; memo pages 2–7 were read in the extraction from the hashed authentic memo PDF.
- **IMPLEMENTED ASSET:** Question templates, playbooks, objectives and variant pools exist at the listed paths.
- **NOT VERIFIED:** Runtime grading, activation status, cross-loader behavior, formal assessment readiness, and test outcomes.
- **PROTOTYPE / PRACTICE ONLY:** Every generated pool entry states that its marking provenance is practice guidance and not an official memorandum allocation.

## Source identity and provenance

The original files and source-derived text used for this review:

| File | SHA-256 |
|---|---|
| data/raw/exams/2023_nov_p1_exam_maths.pdf | 26BD517B562F700638E15208B2E37D6B22FF19C46C7936BBBB1A554F3A0B61FB |
| data/raw/memos/2023_nov_p1_memo_maths.pdf | CBD193B1AD67B655864AF49BC630D6C260BFCA5142B4DB09B304DA5EFF0A5BAB |
| data/raw/diagnostic_reports/2023_maths_diagnostic_part1.pdf | 2B11230086D4C0CA3FFDA1347C58F99481B1E81D1AD912A7FF2F5F12AAC2472F |
| data/processed/diagnostics/diagnostic_errors_v9.csv | 68F069ED0DF3669FA8FBB6F6C6BA61DAA8A4EF35DCF159D570D3102FF19D34FA |
| data/processed/extracted_text/NSC_Mathematics_2023_Nov_P1_exam.txt | E3B0C44298FC1C149AFBF4C8996FB92427AE41E4649B934CA495991B7852B855 |
| data/processed/ocr/text/2023_nov_p1_exam_maths_ocr.txt | 2D089A4576F76D6BF3629851CC5B2B4C2CBA10D169F8EB774D4D67C39C71708C |
| data/processed/extracted_text_v2/2023_nov_p1_memo_maths.txt | B64397913A4D5ED69888E23C3EE38DDF68E655325EE222575B3411C895618969 |
| data/processed/ocr/pages/2023_nov_p1_exam_maths/page_03.png | 7CC0274F6E6083A861F046C2CA45FC6B0E754B0212994B5679D4D44FA2AB0543 |
| data/processed/ocr/pages/2023_nov_p1_exam_maths/page_04.png | 1912BABD82F5F041FDB14813679F76973D7D4C47D3C2020AECA2E1F5E3891ABD |

**Provenance blocker:** The playbooks’ exam source metadata points to data/processed/extracted_text/NSC_Mathematics_2023_Nov_P1_exam.txt, but that file is empty (its hash is SHA-256 of an empty file). The non-empty OCR source text is data/processed/ocr/text/2023_nov_p1_exam_maths_ocr.txt. The raw exam PDF path and hash are correct, but the linked read-only extraction path should be reconciled before relying on that machine-readable lineage.

The playbooks cite exam pages 3–4 and memo pages Q1: 2–4, Q2: 5–6, Q3: 7. The official printed IDs and mark brackets were checked against the exam source; the memo methods and allocations were checked against the memo extraction tied to the authentic memo hash above.

## Official questions, marks, and independent mathematics review

| Question | Official printed subquestions and marks | Mark total | Independently checked anchors |
|---|---|---:|---|
| Q1 | 1.1.1 (3), 1.1.2 (4), 1.1.3 (4), 1.1.4 (4), 1.2 (5), 1.3 (4) | 24 | Roots 3 and −4; quadratic roots approximately 1.79 and −1.12; surd solution x=4; inequality x<−1 or x>3; ordered pairs (−1,1/2) and (2,2); m=3, n=1, m+n=4. |
| Q2 | 2.1.1 (3), 2.1.2 (2), 2.1.3 (3), 2.2.1 (2), 2.2.2 (3), 2.2.3 (3) | 16 | T91=457; S91=21 112; n=103 for Tn=517; T5=111; Tn=6n²−9n+6; the sequence is increasing for n∈N. |
| Q3 | 3.1.1 (1), 3.1.2 (4), 3.2 (5) | 10 | Tn=3·2^(n−1); k=15; first term a=2. |

All 15 official IDs and the totals 24, 16 and 10 match the original exam and the playbooks. The answer/method content in the playbooks is mathematically correct for the official anchors:

- **Q1:** The memo accepts factorisation or the quadratic formula for 1.1.1; standard form, formula substitution and two rounded roots for 1.1.2; squaring, solving both candidates and rejecting x=0 for 1.1.3; critical values and the two exterior intervals for 1.1.4; both substitution orientations for 1.2; and factoring/comparing powers of distinct primes for 1.3.
- **Q2:** The AP-term, AP-sum and solve-for-n formula routes match the memo. The quadratic sequence methods match the memo, including the general-term alternative for 2.2.1 and the accepted first-difference equations for 2.2.2. The derivative and axis-of-symmetry routes for 2.2.3 are valid; the additional consecutive-term-difference route is mathematically valid but its marking credit is not separately verified.
- **Q3:** The geometric-term and sigma-to-GP-sum methods match the memo. The Q3.2 setup correctly translates “734 more than” as S22(AP)=S∞(GP)+734 and yields a=2.

The source-supported alternatives are properly bounded in the playbooks: methods not separately allocated by the memo are identified as mathematically valid with unverified marking credit. No alternative method is certified as a separate official rubric unless the memo explicitly lists it.

## Teaching objectives and diagnostic evidence

All **15 objective references** in the Q1–Q3 playbooks resolve to existing files, and their objective skill IDs match the linked playbook skill IDs.

Linked diagnostic claims were checked against the raw DBE diagnostic report page renders and the matching v9 diagnostic rows:

- Q1.1.2: report notes standard-form errors and using +6 rather than −6 for the constant in standard form.
- Q1.1.3: report notes incorrect factorisation after squaring and dividing by x, which can discard a candidate; the playbook correctly qualifies the claim because x=0 fails the original equation.
- Q1.1.4: report notes difficulty selecting intervals and using inequality notation.
- Q1.2: report notes sign changes while working with reciprocal terms.
- Q1.3: report notes failure to factor and attempts to combine exponents across addition.
- Q2.1 evidence is labelled topic-level, not as a distinct finding for each subquestion. Q2.2.3 has a direct increasing-sequence/axis-of-symmetry finding.
- Q3.1.1/.1.2 is a combined report row; the playbook correctly states that the simplification error affected Q3.1.2, not Q3.1.1. Q3.1.2 and Q3.2 also have direct report findings.

The Windows PDF/OCR process emitted pages 214–218 from the raw diagnostic report, including the Q1–Q3 analysis, then exited with access violation -1073741819. The captured source text was readable; no rendered pages or OCR outputs were written. That process exit is a tool limitation, not a test outcome.

## Variant pools: counts, provenance, and blockers

There are 15 linked pools with **30 unique IDs and 30 unique question strings each** (450 variants total). Every item has a worked_solution and verification object. Every item states: “Practice guidance only; not an official memorandum allocation for this generated item.” No pool item has an individual marks/mark_total field or an explicit source_question_id field. The family relationship is implicit in the pool filename and variant_id.

The pools are therefore formative-practice assets; this review does not certify their suitability for formal mastery or independent assessment. The mark allocations for original exam anchors must not be copied onto generated items without individual marking blueprints.

Material variant findings:

1. **Q3.2: all 30 worked explanations contain an invalid AP-sum step.** Example V01 writes S4(AP)=4/2[2a+3(1)]=n/2(a+5)=14 while a is still unknown, then says the equation yields a=2. The expression n/2(a+5) has already substituted the expected numerical last term 5 and cannot be used to solve for a; the valid symbolic sum is n/2[2a+(n−1)d]. The verification fields produce the expected numeric AP sum and answer, but do not validate the displayed derivation. The focused Q3 test likewise checks computed values, not the correctness of these worked-solution steps. Correct all 30 explanations before using them to teach.
2. **Q3 multiplication glyph corruption:** the playbook Q3.1.1 expected answer and the Q3.1.1/Q3.1.2 worked text contain U+8DEF, the character 路, in place of a multiplication sign. The Q3 focused test’s expected answer contains the same U+8DEF character, so it enshrines the corrupted string. The source/template answer is Tn=3·2^(n−1). The same U+8DEF corruption appears in Q1.3 playbook multiplication steps. This is embedded content, not merely console rendering; the playbook JSON character code is U+8DEF.
3. **Template-range/pool-domain disagreement:** Q1.1.1 template ranges for r1/r2 exclude the official source roots −4 and 3, and no pool item has that anchor root pair. Q1.1.3 template range a=[2,3,4], while the linked pool verification values span a=1 through 17. Q1.1.2’s template parameters are in the printed-question form, while the linked pool presents standard-form equations with a different coefficient parameterization. Clarify whether template ranges govern these pools; currently the generation contract cannot be verified.
4. **Variant marks/source mapping:** all pool entries are practice-only and contain no item-level mark map. Some variant prompts also change the visible step structure (for example, Q1.1.2 variants are already in standard form although the official four-mark item awards a standard-form mark). Do not apply the official anchor mark allocation to those variants.
5. **Notation quality:** several Q1.2 variants express negative coefficients as double-minus strings (for example x^2--9x+20=0 and (x--5)(x--4)=0). These may be algebraically interpretable but are poor learner-facing notation and need normalization before use.

The official anchors and their worked solutions remain mathematically sound; these findings concern generated pool items, notation, provenance, and formal assessment fitness.

## Lifecycle and activation status

The three templates expose only stem/subquestions/source. The three playbooks expose question IDs, sources, totals and subquestions, but none has content_status, independent_review_status or operational_grading_status fields. Pool items say practice only, but no package-level lifecycle gate was found in these assets. Therefore this review cannot certify that the package is currently draft-gated, inactive, or safe to use for formal assessment. Do not infer activation from passing structural tests.

## Focused tests

The separable existing tests are:

- tests/test_s7_2023_p1_q1.py
- tests/test_s7_2023_p1_q2.py
- tests/test_s7_2023_p1_q3.py

**Not run.** Per environment instructions, Python tests require successful environment configuration and interpreter discovery first. Both configurePythonEnvironment and getPythonExecutableCommand returned “Codex tool call for unknown thread 01a24990-6da9-77c1-9802-ecd1abafdbf1”. No direct python or pytest command was run. No author-reported pass count is treated as independent verification.

The focused tests, if run in a configured environment, cover answer/mark/page assertions, objective and pool counts, and numeric verifier calculations. They do not check the Q3.2 worked-solution derivation, U+8DEF output glyph, template-range/pool-domain consistency, or per-variant official marking.

## Exact reviewed files and SHA-256

### Source, extracted evidence, templates, playbooks, and tests

| File | SHA-256 |
|---|---|
| data/raw/exams/2023_nov_p1_exam_maths.pdf | 26BD517B562F700638E15208B2E37D6B22FF19C46C7936BBBB1A554F3A0B61FB |
| data/raw/memos/2023_nov_p1_memo_maths.pdf | CBD193B1AD67B655864AF49BC630D6C260BFCA5142B4DB09B304DA5EFF0A5BAB |
| data/raw/diagnostic_reports/2023_maths_diagnostic_part1.pdf | 2B11230086D4C0CA3FFDA1347C58F99481B1E81D1AD912A7FF2F5F12AAC2472F |
| data/processed/diagnostics/diagnostic_errors_v9.csv | 68F069ED0DF3669FA8FBB6F6C6BA61DAA8A4EF35DCF159D570D3102FF19D34FA |
| data/processed/extracted_text/NSC_Mathematics_2023_Nov_P1_exam.txt (empty) | E3B0C44298FC1C149AFBF4C8996FB92427AE41E4649B934CA495991B7852B855 |
| data/processed/ocr/text/2023_nov_p1_exam_maths_ocr.txt | 2D089A4576F76D6BF3629851CC5B2B4C2CBA10D169F8EB774D4D67C39C71708C |
| data/processed/extracted_text_v2/2023_nov_p1_memo_maths.txt | B64397913A4D5ED69888E23C3EE38DDF68E655325EE222575B3411C895618969 |
| data/processed/ocr/pages/2023_nov_p1_exam_maths/page_03.png | 7CC0274F6E6083A861F046C2CA45FC6B0E754B0212994B5679D4D44FA2AB0543 |
| data/processed/ocr/pages/2023_nov_p1_exam_maths/page_04.png | 1912BABD82F5F041FDB14813679F76973D7D4C47D3C2020AECA2E1F5E3891ABD |
| data/processed/tutor/question_templates/template_2023_P1_Q1.json | 5E8977396054D10341C6318F38D1B69051785F5B130B2EBD0B83E6DAA38760FB |
| data/processed/tutor/question_templates/template_2023_P1_Q2.json | E2BFB46FE7C94BE5A65B038EABC76CDFC504C13D4AC02EA1608213B3F48C8ED2 |
| data/processed/tutor/question_templates/template_2023_P1_Q3.json | 405652F98E0B469EDA37ED3A6A9C25173CF29A2EBC566F685531CC50B237CA54 |
| data/processed/tutor/playbooks/2023_P1_Q1.json | 08C9E11D274E88AC18D8853E0D91C43198CA3A25DE16191BE9648BFD7B22FB9D |
| data/processed/tutor/playbooks/2023_P1_Q2.json | B59FE016E3271BF552BA6B44F85FEB65BF3184E3663C0DF18A164283F446A3C0 |
| data/processed/tutor/playbooks/2023_P1_Q3.json | F19006653D00435AB94F9C42297418748FCB95D9B15910B55E4D6204DFD10A83 |
| tests/test_s7_2023_p1_q1.py | 9BEF43E630429BC71C45C5C80799EE431812FFB8877CCF90B608C120B136A5AF |
| tests/test_s7_2023_p1_q2.py | 2EC65F32C17D01B02D158E3B0FC4880850459335EBF8FAF88EF72AF219AE4E9B |
| tests/test_s7_2023_p1_q3.py | D0E6D43C1C17C1642DA279C694580B14B43A69BF6557E5810F77307951F92BB0 |

### Teaching objectives

| File | SHA-256 |
|---|---|
| data/processed/tutor/teaching_objectives/TO_2023_P1_Q1_1_1.json | FB462E9D274C4221A253A2DBE40EB83AA4DCA757CBD31CD9CBD810FC8E49C73C |
| data/processed/tutor/teaching_objectives/TO_2023_P1_Q1_1_2.json | 5398ABCCA6BE79FD65DB45C1A680FFC0422BA217BCE462415136889D32F919F9 |
| data/processed/tutor/teaching_objectives/TO_2023_P1_Q1_1_3.json | 70758BDF0372E764F40EC2E06B9B25780B86779E2528F7D9F8D1F8D92ED92862 |
| data/processed/tutor/teaching_objectives/TO_2023_P1_Q1_1_4.json | D66FD408B227CABEC58ADE76BB7EA653935EC0240DA12AB7CEB1636836527F7C |
| data/processed/tutor/teaching_objectives/TO_2023_P1_Q1_2.json | 260893641263ABE1CD1CF42D5F29B21217613D805D65144C8549A398C64C41EC |
| data/processed/tutor/teaching_objectives/TO_2023_P1_Q1_3.json | 866D59A14D424456B82B28BF930BFA713C4D406AA9F3E56D6CC8345F663CFC8E |
| data/processed/tutor/teaching_objectives/TO_2023_P1_Q2_2_1_1.json | FA95C4F395BFB60DD893AB6A5C7E0A1F35DFC721F1A6FDD20CCA11A041F6492B |
| data/processed/tutor/teaching_objectives/TO_2023_P1_Q2_2_1_2.json | FAA895A3C8666F01319E87B9DF2FE590260E81249CCB412A7F0DA204CAD7D167 |
| data/processed/tutor/teaching_objectives/TO_2023_P1_Q2_2_1_3.json | DFBB51157C0D5897C732CEB4488CD33EBF2CB9F2F513803A04D8217D2C1DB730 |
| data/processed/tutor/teaching_objectives/TO_2023_P1_Q2_2_2_1.json | ADB18EE9BD699E97641A81D5391E86F7187D3AA8F3AAC9976B3FAF432B60E1AB |
| data/processed/tutor/teaching_objectives/TO_2023_P1_Q2_2_2_2.json | B46F6D58493FF675E3564EA1810551915231EBC21F27A5452B88194B098F1FA0 |
| data/processed/tutor/teaching_objectives/TO_2023_P1_Q2_2_2_3.json | 4C66C807BA5C8BDC8F3D9169E11EBA051976E2CD2E74533715B532D5A34D2903 |
| data/processed/tutor/teaching_objectives/TO_2023_P1_Q3_3_1_1.json | 3E7CE17FFD8C1FB28FB99093C63FC66908A148753B34015BA8D2F0F9D811FA65 |
| data/processed/tutor/teaching_objectives/TO_2023_P1_Q3_3_1_2.json | 1A2794189AA9A2D720FA3D97734944E41DDFEAF737B6E81E9532094ED648BE2C |
| data/processed/tutor/teaching_objectives/TO_2023_P1_Q3_3_2.json | 5E57039130373437D739EEF7D54077C5B92EE27322081D3CA11C76B3D5432366 |

### Variant pools

| File | SHA-256 |
|---|---|
| data/processed/tutor/variant_pools/2023_1.1.1_pool.json | B4CAD8635BF69E0F35D881B36252BB3DD7CB4028C05C2EF72F21F0B77B0AD9CD |
| data/processed/tutor/variant_pools/2023_1.1.2_pool.json | D2C782E27E039363B7D3BAD80F1D09B08F066853385982A862C7A8E1AA329C72 |
| data/processed/tutor/variant_pools/2023_1.1.3_pool.json | 38A99C4A2FF6537745344F0C4956709BE2B666A1BE9C2BA1953EC289848FCF56 |
| data/processed/tutor/variant_pools/2023_1.1.4_pool.json | 61722E48E717A882BACB0CE07FB3241E914C23B20625078FD1425A44565B359C |
| data/processed/tutor/variant_pools/2023_1.2_pool.json | 7287EE2818085384077538760F4CE09792EAB22D206F8B948E4D09FFA0B6AF7B |
| data/processed/tutor/variant_pools/2023_1.3_pool.json | ADE7F33F695892D175D2BE53B00EA6D0A682733B51793902410551A3983C6D15 |
| data/processed/tutor/variant_pools/2023_2.1.1_pool.json | D26AF170A9337CF281A69B9CE1AE5D1789D20805643437CAC0BEE308FC329B20 |
| data/processed/tutor/variant_pools/2023_2.1.2_pool.json | D5D4D86D9172411F3348EDA1A7C4A42154F1B6361F8B2096DCD55201725A79A7 |
| data/processed/tutor/variant_pools/2023_2.1.3_pool.json | 8CF0D68DF63BA32F558DE3CF254B037F3F318D12517535833D11B3EC87AFC9D8 |
| data/processed/tutor/variant_pools/2023_2.2.1_pool.json | 88D67028975809934578E896BF30ADEC241B3E36140807FF387B4CAC94B10E33 |
| data/processed/tutor/variant_pools/2023_2.2.2_pool.json | 49C0580D7CC8310DC5ADDFA6E50CBDB90A73C423674655707FC436CA99025D49 |
| data/processed/tutor/variant_pools/2023_2.2.3_pool.json | CEA3995E153CF23F5B3954FEC076AAEBCEBCCD1F8534034B5058423F613AF766 |
| data/processed/tutor/variant_pools/2023_3.1.1_pool.json | 4CDCA1B84042768DCBDCBA3A206B855AED23652159CDB9930127CA0A6C2F0ECD |
| data/processed/tutor/variant_pools/2023_3.1.2_pool.json | E585ECCBACD5B69667F05945E2CFCDE342D2F6C0BA2A15FD7A16C9C786BA0661 |
| data/processed/tutor/variant_pools/2023_3.2_pool.json | BD9C197117FD4E15EC2E7DFBDC3CE76B49EF36F999C30B4CDE38BA54C3B81925 |

## Integration dependencies

- Keep all 450 generated variants formative practice only; they lack individual mark maps and explicit per-item source references.
- Correct the 30 Q3.2 worked derivations before teaching from those variants.
- Replace U+8DEF in Q1.3 and Q3 playbook math strings and update the Q3 test expectation to use a valid multiplication symbol/string.
- Reconcile the Q1.1.1 and Q1.1.3 template ranges with the linked pool parameter domains; document how variant IDs inherit the original-question relationship.
- Repair the empty source-extraction path in source_provenance.exam.read_only_extracted_text.
- Add an explicit content lifecycle status before asserting the Q1–Q3 package is inactive or approved.
- Focused tests remain unrun because environment setup/interpreter discovery failed. No runtime scoring, activation, or formal mastery assessment is certified.
