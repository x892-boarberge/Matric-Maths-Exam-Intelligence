# Independent source-count audit and 2022 P2 Q7–Q10 review

**Date:** 2026-12-06  
**Reviewer:** tanaka_qa  
**Scope:** Read-only source-count audit of the 24 2014–2025 DBE November Mathematics examination PDFs, plus independent source and mathematics review of the 2022 P2 Q7–Q10 content batch.

## State and limits

- No examination content, templates, playbooks, objectives, tests, source PDFs, or other repository files were changed.
- No tests were run. The author-reported 17/17 suite result is not independent QA evidence.
- The 24 original local PDFs were identified and SHA-256 hashed. Printed “this paper consists of N questions” counts were read from the exam source pages.
- A Windows in-memory PDF render and OCR pass was used to independently read the printed subquestion labels on the source pages and compare them with unique subquestion rows in data/processed/memo_answers. This is a source-page check, not certification from the answer-index CSV.
- Where the source OCR merged, omitted, or misread labels, its count is reported as provisional. The OCR process emitted the captured output and then exited with access violation -1073741819; no output files were written. That process outcome lowers confidence for unresolved rows and is not a test result.
- “No-label page” below means the OCR found no question-number label on that page; it does not establish that the page was unreadable.

## Corpus counts

The table gives (a) the official number of top-level questions printed in the exam instructions, (b) the number of unique leaf-like labels detected directly on the raw exam PDF pages by OCR, and (c) the number of unique candidate IDs in the memo-answer index. The OCR count is not treated as an exact total when the source labels are ambiguous.

| Year | P1 printed questions | P1 source OCR / index rows | P2 printed questions | P2 source OCR / index rows | Count status |
|---|---:|---:|---:|---:|---|
| 2014 | 12 | 52 / 52 | 10 | 55 / 50 | P1 52 confirmed. P2 57 confirmed by printed-leaf enumeration; OCR missed two labels. |
| 2015 | 11 | 49 / 51 | 11 | 50 / 45 | P1 49 and P2 50 source-count confirmed; index discrepancies below. |
| 2016 | 12 | 48 / 51 | 10 | 53 / 52 | Provisional; OCR/index disagreements need page-level resolution. |
| 2017 | 11 | 41 / 42 | 11 | 52 / 40 | Provisional; merged OCR label and a substantial P2 index gap. |
| 2018 | 12 | 46 / 47 | 10 | 54 / 58 | Provisional; nested/multi-part labels differ between OCR and index. |
| 2019 | 11 | 47 / 46 | 10 | 42 / 40 | P1 47 source-count confirmed. P2 provisional; Q9 labels were not fully OCR-read. |
| 2020 | 11 | 48 raw* / 47 | 10 | 48 / 51 | Provisional; P1 raw OCR includes invalid merged 42.5; P2 index includes nonexistent Q11 rows. |
| 2021 | 12 | 48 / 50 | 11 | 49 raw* / 49 | Provisional; P1 Q11 is omitted from the index and OCR did not recover its leaves; P2 contains merged 43.2. |
| 2022 | 10 | 45 / 53 | 10 | 50 / 52 | Provisional; P1 index has phantom Q12; source/index label sets need reconciliation. |
| 2023 | 10 | 48 / 51 | 10 | 52 / 53 | Provisional; several labels were not resolved by OCR. |
| 2024 | 12 | 47 / 49 | 11 | 50 / 50 | P2 50 source-count confirmed. P1 provisional. |
| 2025 | 11 | 47 / 49 | 11 | 54 raw* / 53 | Provisional; P1 has two OCR misses; P2 OCR merged 11.12. |

* Raw OCR totals include malformed composite labels, so they are not proposed as official totals.

### Source-confirmed totals

- **2014 P1: 52.** The printed leaves were readable in the source; this agrees with the 52-row index.
- **2014 P2: 57.** Manual enumeration of the official printed leaves gives Q1 6, Q2 4, Q3 9, Q4 5, Q5 3, Q6 3, Q7 6, Q8 6, Q9 5, Q10 10: total 57. The source OCR detected 55 because two printed labels were missed.
- **2015 P1: 49.** The source prints Q5.6.1 and Q5.6.2 only; the candidate index also contains unverified Q5.6.3 and Q6.1.4 rows.
- **2015 P2: 50.**
- **2019 P1: 47.**
- **2024 P2: 50.**

All other totals in the table remain provisional pending resolution of OCR/source labels. Do not use the provisional OCR count or the candidate CSV count as an acceptance total.

### Index discrepancy and ambiguity register

- **2014 P2:** The exam has 10 questions, while the index includes phantom Q11. The source has six Q8 leaves, while the candidate rows do not match those labels; Q9 and Q10 also contain mismatched/missing printed IDs. This explains why the candidate count of 50 is not an official subquestion count.
- **2015 P1:** Candidate rows 5.6.3 and 6.1.4 were not recovered as printed labels; the source count is 49.
- **2015 P2:** Source OCR finds 50 leaves against 45 index rows. It detects omitted labels including Q1.2.2, Q3.4, Q5.2, Q8.1.1/.1.2 and Q10.2.3/.2.4; candidate 5.2.1 was not OCR-confirmed.
- **2016 P1:** The paper prints 12 questions. OCR found 48 labels; candidate-only IDs include 1.1.3, 2.4, and 12, so the exact total is unresolved.
- **2016 P2:** OCR finds 53 versus 52 index rows. Source-only labels include 3.8, 6.2–6.4, and 8.1.2; candidate IDs include aliases such as 8.1.2a/b that were not read as printed leaves.
- **2017 P1:** OCR read 22.2, likely a merged form of a nested Q2 label, and missed some candidate IDs; keep the total provisional.
- **2017 P2:** OCR finds 52 versus 40 index rows. The source prints Q4 and labels Q4.1 and nested Q4.1.x parts, while the index omits Q4. OCR 12.5 may be a merged Q2.5; that label needs visual reconciliation.
- **2018 P1/P2:** OCR and index IDs differ in both directions. P2 contains multiple candidate a/b/c aliases where source OCR reads a single grouped leaf; no exact count is certified.
- **2019 P1:** OCR confirms 47 and detects source labels 1.3 and 2.1.4; index-only 4.2 remains unverified.
- **2019 P2:** Source OCR detects 42 labels but does not recover Q9 leaves; PDF page 12 had no detected subquestion label. Exact total is unresolved.
- **2020 P1:** Raw OCR count 48 includes invalid 42.5; the paper has only 11 questions. Do not accept the raw OCR count without resolving the joined label.
- **2020 P2:** The paper has 10 questions, but the index includes Q11.1, Q11.2.1 and Q11.2.2, plus lettered aliases for grouped source leaves.
- **2021 P1:** The paper has 12 questions and source OCR sees the Q11 heading, but the index has no Q11 rows and OCR did not recover its leaf labels.
- **2021 P2:** OCR 43.2 is a merged label, likely a Q4 nested label; the raw total is not certified.
- **2022 P1:** The paper has 10 questions, but the index has phantom Q12 rows and multiple split aliases. The 45 OCR labels do not resolve the total.
- **2022 P2:** Source OCR finds 50 versus 52 index rows, with several IDs missed in both directions; provisional.
- **2023 P1/P2:** OCR did not resolve several index labels; P2 also merged labels like 1.5.2/5.2.2 as 1.52/5.22.
- **2024 P1:** OCR 2.12 may represent a nested Q2 label; candidate-only labels remain.
- **2025 P1:** OCR missed 4.2 and 11.2.
- **2025 P2:** OCR label 11.12 is likely a merged nested label; candidate 11.1.2 was not separately read. Source-only 3.7 also needs reconciliation.

Pages with no OCR-detected subquestion labels were 2014 P2 PDF pages 15, 16, 19 and 2019 P2 PDF page 12. These may be appended or non-question pages; their status is not inferred here.

### Raw exam PDF SHA-256

All paths are under data/raw/exams/.

| File | SHA-256 |
|---|---|
| 2014_nov_p1_exam_maths.pdf | 6FAA5E2F45E04E6D7C3B5B582486388F433379091026234EACE51A34570C2348 |
| 2014_nov_p2_exam_maths.pdf | AF2EBF5A0448B3FFEEBBE74846C15B74826093CA1861472C219806685F8A7D19 |
| 2015_nov_p1_exam_maths.pdf | FBBD154E27E1DA872799A4CA87897C9200700A871F49DBEA4D55973065F120D0 |
| 2015_nov_p2_exam_maths.pdf | 208AFA6AE679B6DABD0E7E2DA2B624A05BA6C81BB8584591E7062D862ECCF55E |
| 2016_nov_p1_exam_maths.pdf | 87C7E36E26E6FA4BB2C41C6391E9A4022E30C4AFD23ED76FF977947A6F30F86D |
| 2016_nov_p2_exam_maths.pdf | 5FA5C314FDB62DBE426DAF825072A48450353AC256267BB1D870D31F40B208E8 |
| 2017_nov_p1_exam_maths.pdf | 103A463AC6881741A1FEB6D495E55775D33EF07F7DD0D741EF61E7844FE53317 |
| 2017_nov_p2_exam_maths.pdf | 4B7A4F46EBEA2C619485AB2A67624483B1E7C08597D4B4C9089E8ED333A972F8 |
| 2018_nov_p1_exam_maths.pdf | C22E9A40A7EEA69368185FD2387B519C8564BB470B944489BCC02BE489306248 |
| 2018_nov_p2_exam_maths.pdf | A015C764F0D36E1114109A9D2F369A8F8DDAE0BE1D6EB6339C8D52534B4855F4 |
| 2019_nov_p1_exam_maths.pdf | DDE315DAF82C4A0D00BDA4DF88EACA289F83B464CD2D6D5160F3E1445CB8ED6D |
| 2019_nov_p2_exam_maths.pdf | 83DA7FEE7094EA58E724DA607932706CC0AF473EC3F2296469FE766F498A778D |
| 2020_nov_p1_exam_maths.pdf | DE2311911DB0D8A45EEA11A90057C1491C2148EB90B7CA16C01CFAA4E4405473 |
| 2020_nov_p2_exam_maths.pdf | 9B7EB45885C1F1571749F1E55DA2F40449A93A145D6EEE3D795D54EA6628CA9C |
| 2021_nov_p1_exam_maths.pdf | C8ED5E69B594C2FA82A2F2377BA449BDAB55FDB5CC2401BB02C35A7632B330E5 |
| 2021_nov_p2_exam_maths.pdf | 1054BD93001C333EBE55775F6E8D7F3F19FE2C989E84EA91EA301230C4795ACA |
| 2022_nov_p1_exam_maths.pdf | 4ACCF6359531A294ED93EFD23B6190FD857928CB86FA290543EFD4380C3551BC |
| 2022_nov_p2_exam_maths.pdf | 2AB6C4C7D1C8F202B20041BFCF46A1D5D390B8CA22D53EE80D75701EB851F000 |
| 2023_nov_p1_exam_maths.pdf | 26BD517B562F700638E15208B2E37D6B22FF19C46C7936BBBB1A554F3A0B61FB |
| 2023_nov_p2_exam_maths.pdf | 350B88F4E91277C2CDFBC3A256D63CD408944F8EB8189D4F95CB72F9ED4C6AA4 |
| 2024_nov_p1_exam_maths.pdf | E001FE6DF14E38411C7080D21EF207324300ABD8A73AE911F0CC8D8CB8D793C4 |
| 2024_nov_p2_exam_maths.pdf | 959FACFEE1BC34C11D828AB6451C110E077903527AA1B3121F9C4672B790ADAF |
| 2025_nov_p1_exam_maths.pdf | 48F257790CA4400CB9FBA5BBAAF9955DEEB1DFF268F72DA80E8E339CD8E95684 |
| 2025_nov_p2_exam_maths.pdf | C2328B6C16333A0185DB91DA36A8CA9E36530E02A0F43844D4955B82C56B031A |

## Independent 2022 P2 Q7–Q10 review

### Sources and page identity

- Official exam: data/raw/exams/2022_nov_p2_exam_maths.pdf, SHA-256 2AB6C4C7D1C8F202B20041BFCF46A1D5D390B8CA22D53EE80D75701EB851F000.
- Authentic memo: data/raw/memos/2022_nov_p2_memo_maths.pdf, SHA-256 683ADC90ABBDAB1804B14FF1015819FA3A732B707663138FCFE6EDDEBCAB7549.
- Exam/memo printed pages: Q7 p9 / pp16–17; Q8 pp10–11 / pp18–20; Q9 p12 / pp21–22; Q10 p13 / pp23–24.
- Page-number clarification: Q9.1 appears under parent 9.1 on printed memo p21 (PDF page 22); the memo’s 9.1.1 Construction is a method sublabel. Printed memo p22 (PDF page 23) contains Q9.2.1–Q9.2.2. The examination itself prints Q9.1, not Q9.1.1.

### Mathematics, methods, and marks

| Question | Official leaves and marks | Independent review |
|---|---|---|
| Q7 | 7.1 (2), 7.2 (5), 7.3 (3): **10** | AD=3p follows from AB=√5p, BD=2p, and perpendicularity. In triangle ADC, angle CAD=135°−x; sine rule and compound-angle expansion give CD=3p(sin x+cos x)/(√2 sin x). With p=10, x=110°, the included-angle area rule gives 143.11 m². |
| Q8 | 8.1.1 (2), 8.1.2 (2), 8.1.3 (2), 8.2.1 (1), 8.2.2 (6): **13** | P=116°, M1=26°, O1=52°, midpoint reason, and x=3 are correct. Q8.2.2 contains a false template step described below. |
| Q9 | 9.1 (5), 9.2.1 (5), 9.2.2 (4): **14** | The SSS and SAS proof routes establish OD perpendicular AB. For 9.2.1, OT perpendicular EF and OB perpendicular GB give equal right angles subtending OG, hence cyclicity. For 9.2.2, angle PSB=angle BTG=angle GOB, using PS parallel GF, collinearities, and cyclicity. |
| Q10 | 10.1 (4), 10.2 (5), 10.3 (4): **13** | The angle chase and triangle correspondence are valid. The corrected Q10.3 ratio is source-faithful: AS/AC=SD/CR, followed by AS/AR=CT/CR, yields AC×SD=AR×CT=AR×TC. |

Totals reconcile to the printed brackets: Q7 10, Q8 13, Q9 14, Q10 13. Q7–Q10 together have 50 marks.

### Focused Q8.2.2 source adjudication

The exam p11 visibly gives FC/BF=1/4, DE=3x−1, GH=x+1, and asks for x with reasons (6).

The visually checked memo p20 route awards **six marks as 2 + 2 + 1 + 1**:

1. BF/FC=BG/GH, with the proportionality theorem justified by FG parallel CH: statement and reason marks.
2. AE/AG=DE/BG, using triangle ADE similar to triangle ABG: statement and reason marks.
3. Form the equation using FC/BF=1/4, hence BF/FC=4, DE=3x−1, and GH=x+1.
4. Solve and state x=3.

The memo p19 route is equivalent: BG=2DE=6x−2, then GH/FC=BG/BF; with the given ratio this leads to x=3. The accepted relationship can therefore be written as BG/GH=BF/FC, BF/FC=BG/GH, or the equivalent inverse form GH/FC=BG/BF, provided the terms are paired consistently.

The current Q8.2.2 template step GH=FC (given) is false: the paper gives no such equality. The template also omits the explicit substitution BG=6x−2 before its displayed equation. Smallest source-faithful correction: replace GH=FC (given) with BG=6x−2 from BG=2DE and DE=3x−1; in the equation step explicitly invert FC/BF=1/4 to BF/FC=4, then form (6x−2)/(x+1)=4. Keep the six-mark total and formative-only gate.

### Focused Q9.1 source adjudication

The exam p12 labels the five-mark proof **9.1** and explicitly requires OD perpendicular AB. The memo’s printed p21 labels the parent 9.1 and uses 9.1.1 Construction as a nested working sublabel; it is not an examination subquestion. The five-mark demonstration must complete these steps:

1. Construct OA and OB.
2. In triangles ADO and BDO, use OA=OB (radii), OD=OD (common side), and AD=DB (given).
3. Conclude triangle ADO congruent to triangle BDO by SSS.
4. By corresponding parts, angle ADO=angle ODB; since A,D,B are collinear, these adjacent equal angles sum to 180°, so each is 90°.
5. Conclude OD perpendicular AB.

The memo’s alternative route uses AD=DB, OA=OB, and equal base angles of isosceles triangle AOB to establish congruence by SAS, then reaches the same straight-line/equal-adjacent-angle conclusion. The playbook includes both routes and the full conclusion. The template stops after SSS, so its working blueprint is incomplete. Before integration, use canonical ID 9.1 in the template, playbook, question mapping, and objective join; add the corresponding-angle and straight-line conclusion to the template steps. Remove the unrelated Q9.1.1 dependency from Q9.2.1/Q9.2.2 metadata, retaining Q9.2.1 as the relevant result for Q9.2.2.

### Objective joins, status, and hashes

The 11 Q7–Q9 objective references and 3 Q10 references each resolve to one objective file; the question-template and playbook IDs match. Q9.1’s joined ID is structurally resolvable but semantically misnumbered against the exam.

All four batches are draft_formative_only; independent_review_status is pending, and operational_grading_status says grading has not been assessed. No runtime marking claim is made.

Template/playbook SHA-256 pairs:

| Question | Template hash | Playbook hash |
|---|---|---|
| Q7 | F9767BD2E715BC645CBCB52AFA055CFAE41E8BCABCF347FCA210A40E030B283D | 8E0F54A58D0FAC724832B3B0FC2E1C5DF02DAB84AC6D88C63BB11FD00F7152FE |
| Q8 | 7F3CB009170C1387834165903F69305DD715BF02B05F37D2F424AE20641EC837 | C51E0F3AD32DB256978276BEB0C418A346425017FFE474D2667C47146765D119 |
| Q9 | 204C0828935C1CCC9904FC4C19492C16EEA41A17BCE88240328950BAE5FF4A3F | C07EE6451FD6AECFBB0F3DB6A5747916A2DF4603C3B71C71C0FD92C6BDA9BCE3 |
| Q10 | F9292C37A4110E33A86E92C19972E1A0AE51C2276A6E2638CA84B173C6637B40 | 869223DAB7F3B032CC6A1D0C241D90C34F2D11CABBCDFCA48E39AFD2005B3BF3 |

### Exact files reviewed

Sources and source-derived page locators:

- data/raw/exams/2022_nov_p2_exam_maths.pdf
- data/raw/memos/2022_nov_p2_memo_maths.pdf
- data/interim/extracted_text/2022/p2_exam.txt
- data/interim/extracted_text/2022/p2_memo.txt
- data/processed/diagrams/pages/2022_P2_p09.png
- data/processed/diagrams/pages/2022_P2_p10.png
- data/processed/diagrams/pages/2022_P2_p11.png
- data/processed/diagrams/pages/2022_P2_p12.png
- data/processed/diagrams/pages/2022_P2_p13.png

Question templates:

- data/processed/tutor/question_templates/template_2022_P2_Q7.json
- data/processed/tutor/question_templates/template_2022_P2_Q8.json
- data/processed/tutor/question_templates/template_2022_P2_Q9.json
- data/processed/tutor/question_templates/template_2022_P2_Q10.json

Playbooks:

- data/processed/tutor/playbooks/2022_P2_Q7.json
- data/processed/tutor/playbooks/2022_P2_Q8.json
- data/processed/tutor/playbooks/2022_P2_Q9.json
- data/processed/tutor/playbooks/2022_P2_Q10.json

Objective files:

- data/processed/tutor/teaching_objectives/TO_2022_P2_Q7_1_FLAGPOLE_LENGTH.json
- data/processed/tutor/teaching_objectives/TO_2022_P2_Q7_2_SINE_RULE_CABLE_LENGTH.json
- data/processed/tutor/teaching_objectives/TO_2022_P2_Q7_3_TRIANGLE_AREA.json
- data/processed/tutor/teaching_objectives/TO_2022_P2_Q8_1_1_CYCLIC_OPPOSITE_ANGLE.json
- data/processed/tutor/teaching_objectives/TO_2022_P2_Q8_1_2_DIAMETER_ANGLE.json
- data/processed/tutor/teaching_objectives/TO_2022_P2_Q8_1_3_CENTRE_ANGLE.json
- data/processed/tutor/teaching_objectives/TO_2022_P2_Q8_2_1_MIDPOINT_PARALLEL.json
- data/processed/tutor/teaching_objectives/TO_2022_P2_Q8_2_2_PARALLEL_PROPORTION.json
- data/processed/tutor/teaching_objectives/TO_2022_P2_Q9_1_1_CHORD_BISECTOR_PERPENDICULAR.json
- data/processed/tutor/teaching_objectives/TO_2022_P2_Q9_2_1_CYCLIC_PROOF.json
- data/processed/tutor/teaching_objectives/TO_2022_P2_Q9_2_2_CYCLIC_ANGLE_EQUALITY.json
- data/processed/tutor/teaching_objectives/TO_2022_P2_Q10_1_CYCLIC_ANGLE_EQUALITY.json
- data/processed/tutor/teaching_objectives/TO_2022_P2_Q10_2_TRIANGLE_SIMILARITY_SIDE_RATIO.json
- data/processed/tutor/teaching_objectives/TO_2022_P2_Q10_3_SIMILARITY_PROPORTION_COMBINE.json

## Integration contract and remaining dependencies

- Keep all reviewed Q7–Q10 content draft/formative-only; no grader activation is supported by this review.
- Correct the false Q8.2.2 template step and make the given ratio/reversal explicit without changing the six-mark source total.
- Reconcile Q9.1 to the printed exam ID, restore the final perpendicular conclusion in the template method, and remove the false prior-question dependencies.
- Preserve the verified Q10.3 ratio correction.
- Treat all provisional 2014–2025 count cells as unresolved until printed labels are individually reconciled; do not manufacture acceptance counts from the candidate index or OCR.
- No tests or runtime marking were performed.
