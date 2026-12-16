# Independent QA: inactive 2022 P2 Q8/Q9 mark proposal

**Review date:** 2026-12-06  
**Purpose:** Read-only source, mark-total, dependency, and loader-isolation review of the inactive proposal.  
**State:** Proposal remains inactive. No scoring, source, template, test, or activation file was changed for this review.

## Source evidence

| Source | SHA-256 |
|---|---|
| `data/raw/exams/2022_nov_p2_exam_maths.pdf` | `2AB6C4C7D1C8F202B20041BFCF46A1D5D390B8CA22D53EE80D75701EB851F000` |
| `data/raw/memos/2022_nov_p2_memo_maths.pdf` | `683ADC90ABBDAB1804B14FF1015819FA3A732B707663138FCFE6EDDEBCAB7549` |

Official DBE memo references: [Q8 p.19](https://www.education.gov.za/LinkClick.aspx?fileticket=var8F7VpOmU%3D&forcedownload=true&mid=10986&portalid=0&tabid=3294#page=19), [Q8 p.20](https://www.education.gov.za/LinkClick.aspx?fileticket=var8F7VpOmU%3D&forcedownload=true&mid=10986&portalid=0&tabid=3294#page=20), [Q9 p.21](https://www.education.gov.za/LinkClick.aspx?fileticket=var8F7VpOmU%3D&forcedownload=true&mid=10986&portalid=0&tabid=3294#page=21), and [Q9 p.22](https://www.education.gov.za/LinkClick.aspx?fileticket=var8F7VpOmU%3D&forcedownload=true&mid=10986&portalid=0&tabid=3294#page=22). The proposal source hashes match the local exam and memo.

## Proposal route and mark audit

All declared route row totals match the official question totals:

| Question / route | Proposal groups | Sum | Official total | Review |
|---|---:|---:|---:|---|
| Q8.2.2 p.19 midpoint and inverse ratio | 2+2+1+1 | 6 | 6 | Matches p.19 ticks. `BG=2DE=6x-2`; `GH/BG=FC/BF=1/4`; solve to `x=3`. No `GH=FC` claim. |
| Q8.2.2 p.20 two proportions and similarity | 2+2+1+1 | 6 | 6 | Matches p.20 ticks. `BF/FC=BG/GH`, `AE/AG=DE/BG`, then `1/2=(3x-1)/(4x+4)` gives `x=3`. |
| Q9.1 SSS | 1+1+1+1+1 | 5 | 5 | Construction, side facts, SSS, and straight-line conclusion match p.21. |
| Q9.1 SAS | 1+1+1+1+1 | 5 | 5 | Construction, `AD=DB`, base angles and radii, SAS, and straight-line conclusion match p.21. |
| Q9.2.1 | 2+2+1 | 5 | 5 | Two right-angle statement/reason pairs and the cyclicity reason match p.22. |
| Q9.2.2 | 2+2 | 4 | 4 | `S=BTG` by corresponding angles, then `BTG=GOB` in the same segment, match p.22. |

The proposal top-level and per-row flags were inspected: `active=false`, `proposal_only=true`, `activation_authorized=false`, and `loader_ingest=false`. Every row has `active=false` and `proposal_only=true`; every route's row sum equals its official marks.

## Q8 dependency cleanup and isolation

The current `template_2022_P2_Q8.json` has Q8.2.1 `given_from=[]` and no skill prerequisites; Q8.2.2 has `given_from=[]` and only `geometry.midpoint` in `requires_skills`. This matches the exam: Q8.2 is a separate midpoint/proportion diagram, and Q8.2.2 derives its relations from the stated diagram and givens without requiring the Q8.1 circle-angle answers or a learner's Q8.2.1 response.

The active loader's `CSV_DIR` is `data/processed/memo_step_marks`; `load_steps` discovers `memo_step_marks_*.csv` only. The proposal is JSON under `reports/quality-gates/proposals/`, outside that directory. A source search found no proposal reference in `src/` or `scripts/`; the only code reference is the read-only content regression test. Therefore the current loader cannot ingest this proposal.

No active CSV or legacy step-grader fixture changed for this proposal. The current active CSV hash below matches the prior QA snapshot. `tests/test_step_grader.py` also retains its prior hash; its worktree modification predates the proposal. `src/tutor/step_grader.py` has a pre-existing worktree modification timestamped before the proposal and contains no proposal-path loader. The newly added `tests/test_2022_p2_q7_q9_content.py` reads the proposal to assert its inactive flags and group totals; it does not make the proposal executable.

## Residual blockers and limits

- The active `memo_step_marks_2022_P2_proofs.csv` remains the legacy incorrect scoring source: Q8.2.2 is 5 marks with a malformed equation; Q9.1.1 is the obsolete `O2=64` 2-mark route; Q9.2.1 and Q9.2.2 rows also do not match the official questions/marks. The proposal does not replace or repair these rows.
- The proposal is not safe to copy directly into a grader without reviewing `acceptable_forms` semantics. Some rows combine required facts with pipe-separated alternatives (for example the Q9.1 "other two pairs" row uses `OD=OD|AD=DB`; the Q9.2.1 reason row includes both a conclusion and reason form). If a future CSV loader treats those forms as OR alternatives, it could award a mark when only part of a conjunctive criterion is present. These rows need explicit conjunctive/alternative scoring review before any activation.
- Focused tests were not run. The repo-local `.venv/Scripts/python.exe` and `.venv/Scripts/pytest.exe` exist, but I did not configure or invoke Python. The new content-test file contains assertions; these are not reported here as test results.

## Reviewed file hashes

| File | SHA-256 |
|---|---|
| `reports/quality-gates/proposals/2022_P2_Q8_Q9_inactive_mark_rows.json` | `D2D1AE8A7290E72AE72C690B06EB275E8A6A3D9E74EA7C59EE1900BB7A8BC9AD` |
| `data/processed/tutor/question_templates/template_2022_P2_Q8.json` | `6BF7425CAEBF97462D3D4F8FE490CC9F6DBE93CF8A46E0C21A642CF92F852B9B` |
| `data/processed/tutor/question_templates/template_2022_P2_Q9.json` | `F5F599AFEAB287C6AC9D85091D26843234E72AE88957F2BE2D5F49F04CFA5B80` |
| `data/processed/tutor/playbooks/2022_P2_Q8.json` | `DFB1102E466E8B59AE9CD3D940B86AD31EAE51C1F35355C49573043FB714AA68` |
| `data/processed/tutor/playbooks/2022_P2_Q9.json` | `D548F19989F98A6A94B59AE2C200204E3842206159F773B7C82C2A7DB0E30D8E` |
| `data/processed/memo_step_marks/memo_step_marks_2022_P2_proofs.csv` | `AB1EAAD3E24682815D2B3D2105FAEFFBA68D991DF3CC94490771EA4AC0D039F1` |
| `src/tutor/step_grader.py` | `FF790E3D7634284B94E2A84AF79736CBE5F7B2191F1A4232B53E46D76D484BFD` |
| `tests/test_step_grader.py` | `FADBA343169A688627B1BCB97398FDE23B203060CC4FC618C846B073B3257BB8` |
| `tests/test_2022_p2_q7_q9_content.py` | `91CD50F726D882805823C5F75F28F03C6C942C5B66419A1B7173FD7850F5CE56` |

**Readiness:** The proposal's source-based mark totals and inactive flags pass this review. Keep it proposal-only. Operational assessment remains blocked on the legacy CSV mismatch and on reviewing conjunctive criteria before any future conversion.
