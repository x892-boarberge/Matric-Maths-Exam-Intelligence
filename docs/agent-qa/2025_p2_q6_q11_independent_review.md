# Independent QA: 2025 Mathematics P2 Q6–Q11

**Purpose:** Independent source, mathematics, mark-allocation, identity, and readiness review of the drafted 2025 Paper 2 Questions 6–11.

**State:** Review complete. This is read-only QA; this report is the only new file. No content, source, template, playbook, objective, pool, test, registry, or ledger was edited.

**Disposition:** Keep all six question families draft/formative-only. I verified the anchor mathematics and question-level totals. Several step-mark maps diverge from the official memo tick rows, and one skill ID is inconsistent. These block independent/formal marking activation.

## Sources and provenance

The local PDFs byte-match the official DBE-hosted files:

| Source | Local path | SHA-256 | Official source |
|---|---|---|---|
| November 2025 Mathematics P2 English examination | data/raw/exams/2025_nov_p2_exam_maths.pdf | C2328B6C16333A0185DB91DA36A8CA9E36530E02A0F43844D4955B82C56B031A | [DBE English P2 paper](https://www.education.gov.za/Portals/0/CD/2025%20Nov%20QP/Non-Languages%20Nov%202025%20PDF/Mathematics/P2/Mathematics%20P2%20Nov%202025%20Eng.pdf?ver=2025-11-27-133620-000) |
| Authentic DBE P2 marking guidelines | data/raw/memos/2025_nov_p2_memo_maths_official_dbe.pdf | 3EF079AF681B149DFFE25FB72393401F8370B3F0952B1AF3F4026920F01B6A4C | [Official DBE P2 memo](https://www.education.gov.za/LinkClick.aspx?fileticket=0Hh6qly8lfU%3D&mid=14845&portalid=0&tabid=5742) |
| Misidentified memo excluded | data/raw/memos/2025_nov_p2_memo_maths.pdf | 48F257790CA4400CB9FBA5BBAAF9955DEEB1DFF268F72DA80E8E339CD8E95684 | Excluded; not the authentic P2 memo. |

I fetched both PDFs from DBE into memory and compared SHA-256 hashes; both matched the local files byte-for-byte. I inspected local rendered examination pages 7–14 at data/processed/ocr/pages/2025_nov_p2_exam_maths/page_07.png through page_14.png and compared memo content and tick rows against official printed pages 15–26.

| Question | Exam printed page(s) | Memo printed page(s) |
|---|---:|---:|
| Q6 | 7 | 15–16 |
| Q7 | 8 | 17 |
| Q8 | 9 | 18 |
| Q9 | 10–11 | 19–20 |
| Q10 | 12 | 21–22 |
| Q11 | 13–14 | 23–26 |

## Exact assets reviewed

**Templates (6):** data/processed/tutor/question_templates/template_2025_P2_Q6.json through template_2025_P2_Q11.json.

**Playbooks (6):** data/processed/tutor/playbooks/2025_P2_Q6.json through 2025_P2_Q11.json.

**Teaching objectives (25):**

- Q6: TO_2025_P2_Q6_6_1_TRIG_PROOF_V1.json; TO_2025_P2_Q6_6_2_AP_TRIG_V1.json.
- Q7: TO_2025_P2_Q7_7_1_PERIOD_V1.json; TO_2025_P2_Q7_7_2_TAN_GRAPH_V1.json; TO_2025_P2_Q7_7_3_LEFT_TRANSLATION_V1.json; TO_2025_P2_Q7_7_4_RANGE_V1.json; TO_2025_P2_Q7_7_5_TRIG_INEQUALITY_V1.json.
- Q8: TO_2025_P2_Q8_8_1_RECTANGLE_RATIO_V1.json; TO_2025_P2_Q8_8_2_RECTANGLE_DIAGONAL_V1.json; TO_2025_P2_Q8_8_3_SINE_RULE_BASE_V1.json; TO_2025_P2_Q8_8_4_COSINE_RULE_ANGLE_V1.json.
- Q9: TO_2025_P2_Q9_9_1_CENTRE_ANGLE_PROOF_V1.json; TO_2025_P2_Q9_9_2_1_CENTRE_ANGLE_CALC_V1.json; TO_2025_P2_Q9_9_2_2_TANGENT_TRIANGLE_ANGLE_V1.json.
- Q10: TO_2025_P2_Q10_10_1_SAME_SEGMENT_ANGLE_V1.json; TO_2025_P2_Q10_10_2_CYCLIC_PARALLELS_V1.json; TO_2025_P2_Q10_10_3_DIAMETER_CONVERSE_V1.json.
- Q11: TO_2025_P2_Q11_11_1_1_PARALLEL_RATIO_V1.json; TO_2025_P2_Q11_11_1_2_PARALLEL_RATIO_ALGEBRA_V1.json; TO_2025_P2_Q11_11_1_3_AREA_RATIO_V1.json; TO_2025_P2_Q11_11_2_1_PARALLEL_SEGMENT_RATIO_V1.json; TO_2025_P2_Q11_11_2_2_SIMILARITY_PRODUCT_V1.json; TO_2025_P2_Q11_11_2_3_TANGENT_CYCLIC_SIMILARITY_V1.json; TO_2025_P2_Q11_11_2_4_EQUAL_LENGTHS_FROM_SIMILARITY_V1.json; TO_2025_P2_Q11_11_2_5_SIMILARITY_CHAIN_V1.json.

The sorted path|file-hash manifest for the 25 objectives has SHA-256 8073A9958A77FA9DB26B6854E09142D72A7347B5E276FF1A8C10B564EEE4A342.

**Focused tests reviewed and run:** tests/test_s7_2025_p2_q6_q8_content.py and tests/test_s7_2025_p2_q9_q11_content.py. These were authored with the content and do not independently validate the mark-map findings below.

## Coverage and state

There are 25 official subquestions and 74 marks. Question counts and total mark sums match the DBE paper.

| Question | Subquestions | Marks | Math | Marking / readiness |
|---|---:|---:|---|---|
| Q6 | 2 | 13 | Verified | Q6.2 source note inaccurate; structured alternative routes unverified |
| Q7 | 5 | 10 | Verified | Q7.5 tick mapping differs; graph-stroke assessment unverified |
| Q8 | 4 | 10 | Verified | Totals and step methods reconcile |
| Q9 | 3 | 10 | Verified | Totals reconcile; one official alternative route unverified |
| Q10 | 3 | 8 | Verified | Q10.2 evidence allocation differs; alternative routes are prose-only |
| Q11 | 8 | 23 | Verified | Multiple per-step mark mappings need correction |

All playbooks specify draft_only_formative_practice_not_mastery_eligible and formal_mastery_eligible=false. Linked objectives are draft_pending_independent_QA. No non-anchor variants were authored in these batches. None is ready for independent-assessment activation.

## Independently checked mathematics

- **Q6.1:** Identity is valid on the common domain cos x≠0. The LHS method factors sin³x−cos³x and uses sin²x+cos²x=1. The memo also accepts an RHS-to-LHS proof.
- **Q6.2:** The AP condition factors to (2cos x+sin x)(cos x−sin x)=0, giving tan x=−2 or tan x=1. At tan x=1, all terms equal 1/2 and the common difference is zero, so that family is excluded. Answer: x=116.57°+180°k, k∈Z.
- **Q7.1–7.4:** Period 180°. For tan 2x−1, asymptotes are −135°, −45°, 45°, 135°; branches increase; x-intercepts are −67.5°, 22.5°, 112.5°; y-intercept (0,−1). A 45° left translation gives h(x)=cos(2(x+45°))=−sin 2x, range [−1,1].
- **Q7.5:** Undefined at 45° and 135°; solution is [0°,22.5°]∪[112.5°,135°).
- **Q8.1–8.4:** AB=18 cm, BC=36 cm, AC=18√5≈40.25 cm, KC=36sin(104°)/sin(52.6°)=43.970296…≈43.97 cm, AK=18√2 cm, and angle KAC≈80.6019°=80.60°. No diagram scale was used.
- **Q9.1–9.2:** Centre-angle proof is valid with the specified radii construction. O₂=64°; tangent-radius perpendicularity and triangle-angle sum give M=26°.
- **Q10.1–10.3:** R=55° in right triangle QVR; QTS=55° by same-segment. The primary route gives SPQ=125° and supplementary co-interior angles, hence PQ∥SR. Then QT⊥SR and PQ∥SR imply Q₁=90° and PT is a diameter.
- **Q11.1.1–11.1.3:** Source point order is B–D–F–C. FD/CF=GA/CG=2/3; BA/EA=11/4; area GCF/area GFDA=9/16.
- **Q11.2.1–11.2.5:** PR=PW·QR/QE; PQ²=RQ·QZ; △QSZ∼△QRS; PQ=QS; PW=QE·PZ/√(RQ·QZ). Triangle correspondences match the printed diagram.

## Mark-map findings

The question totals still reconcile. The following official tick allocations do not match the current template steps.

1. **Q6.2 source note — memo printed p.16; template Q6, subquestion 6.2; playbook Q6.** The final memo ticks are “both equations,” x=116.57°, and the full 116.57°+k·180° family (7 marks total). Its worked methods display tan x=1 and tan x=−2, but its marking ticks give only the valid final family. The draft correctly excludes tan x=1 based on the stem. However, template source_note and playbook source_notation_review claim the memo appears to say “OR x not equal to 45°+180°k”; the authentic memo contains no such statement. Its “OR” separates two solution methods. Correct the source description and explicitly bind final scoring to the nonzero-common-difference condition. Template step [4] currently bundles obtaining both equations with the exclusion.

2. **Q7.5 — memo printed p.17; template Q7, subquestion 7.5, steps [0..3].** Official ticks: (1) x=22.5°, (2) equivalent rearrangement (tan 2x−1)(cos 2x)≤0, (3) first interval, (4) second interval. The template awards [0] x=22.5°, [1] first interval, [2] second interval, [3] “Combine.” Total is 4, but it omits the official sign-analysis criterion and marks a non-listed combine step.

3. **Q10.2 — memo printed p.21; template Q10, subquestion 10.2, steps [0..2].** Official primary route: SPQ=125° with opposite-cyclic-angle reason receives separate S and R ticks (2); repeating given S1=R=55° receives no tick; final co-interior reason receives one R tick. The template gives one combined S/R mark for SPQ, one S mark for repeating the given, and one S/R mark for the final step. Total remains 3 but the evidence allocation is wrong. The official second route is prose in the playbook only, not a structured template route.

4. **Q11.2.1 — memo printed p.25; template Q11, subquestion 11.2.1.** Template skill_id is geometry.similarity, while playbook and objective use geometry.proportion. The memo’s two marks are separate S and R ticks for QE/QR=PW/PR with the proportionality reason; the template combines these as S/R and assigns a separate S mark to the rearranged result. Total is 2, but skill identity and evidence mapping diverge.

5. **Q11.1.1 — memo printed p.23; template Q11, subquestion 11.1.1, steps [0..1].** Official ticks: S for FD/CF=GA/CG and answer for 2/3. The template’s first step is S/R, potentially requiring a reason for a mark the memo awards as statement-only. Total is 2, but the first mark is stricter than the source.

6. **Q11.1.2 — memo printed p.23; template Q11, subquestion 11.1.2, steps [0..3].** Official four ticks: FD=4/3 x; S for BA/EA=BD/FD; substitution; answer. Template step [0] separately marks FD=2/3 CF (not a separately ticked Q11.1.2 item); [1] combines parametrization with FD=4/3 x; [2] uses S/R for the ratio statement and omits a separate substitution step. Total 4 still sums, but duplicate carry-forward credit replaces the source substitution criterion.

7. **Q11.1.3 — memo printed p.24; template Q11, subquestion 11.1.3, steps [0..3].** Official four ticks: GFDA=ΔCDA−ΔCGF; area formula for GCF; the full denominator difference ½AC·CD·sin C−½GC·CF·sin C; answer. Template step [2] only states area CDA, not the difference expression. Math and total 4 are correct, but that step does not mirror the third tick.

8. **Q11.2.3 — memo printed p.25; template Q11, subquestion 11.2.3, steps [0..2].** Official ticks: common angle S; tangent-chord relation S/R; final S OR R for third-angle/similarity conclusion. The angle correspondence is correct, but template step [2] only scores Z₁=∠QSR as S; it does not encode the final similarity statement with AAA as an alternative way to earn the last source tick.

9. **Q11.2.5 — memo printed p.26; template Q11, subquestion 11.2.5, steps [0..3].** Official four ticks: PR=QR·PZ/PQ; use of 11.2.1; PW=QE·PZ/PQ; PQ=√(RQ·QZ). The final requested expression follows from substitution but has no separate tick. Template step [1] combines use of 11.2.1 with the derived PW expression, and step [3] gives a mark to the final expression instead of one of the four listed evidence items. Total remains 4 but evidence differs.

### Structured alternative-route coverage

Playbooks document several official alternatives, but templates expose only one steps route for Q6.1 RHS-to-LHS proof, Q6.2 second factorisation, Q9.2.1 equal-radii/exterior-angle method, Q10.1 S₂/triangle SVT method, Q10.2 second parallel proof, and Q10.3 S₂/triangle SVT method. Prose valid_alternative_methods do not establish grader loading or scoring. I did not test or conclude that the grader rejects them. Before formal marking use, confirm a shared alternative-route contract with the actual grader.

## Tests and manual verification

Command run:

    .\.venv\Scripts\pytest.exe -q tests/test_s7_2025_p2_q6_q8_content.py tests/test_s7_2025_p2_q9_q11_content.py

Result: **12 passed in 0.43s**.

These author-authored tests cover their stated structural and arithmetic assertions, source hashes, draft status, question totals, selected calculations/endpoints, diagrams, and objective links. They do not assert the per-step tick mappings above, exercise grader alternative-route loading, or validate graph-stroke interpretation. No browser, CLI grader, or production marking path was exercised in this QA.

## Risks, dependencies, integration contract

- **Risk:** Current step-mark maps can under-award, over-award, or attach marks to the wrong evidence even though question totals match.
- **Risk:** Q11.2.1 skill mismatch can split objective lookup, diagnosis, and grading across topic keys.
- **Risk:** Q7.2 is a drawing task. Source graph features are verified, but stroke parsing/formal graph marking is not. Do not score unparsed strokes.
- **Dependency:** Content owner/integrator to apply bounded corrections to the listed template steps and Q6.2 source note, then request a fresh independent source/mark review.
- **Integration contract:** Keep canonical question ID, template/playbook/objective skill IDs identical; encode each official tick as a distinct evidence rule with exact S/R semantics; represent official alternatives as structured routes; retain source hashes and printed-page mappings; keep activation and mastery eligibility false pending independent review and owner authorization.
- **Current state:** No activation, no new variant pool, and no claim of independent-assessment readiness.
