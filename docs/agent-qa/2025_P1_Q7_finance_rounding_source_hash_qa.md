# Independent QA — 2025 Mathematics P1 Q7 Finance Rounding and Source Identity

**Review date:** 6 December 2026  
**Purpose:** Independently check Q7 source identity, stored financial answers, the Q7.3.2 rounding routes, historical pool loading, and the current route-test coverage.  
**Scope:** Read-only review. No pool, source, ledger, registry, generator, grader, test, or ownership file was changed. No pool was activated.

## Current state

| Area | Finding | Status |
|---|---|---|
| Official source identity | The Q7 playbook’s source hashes match the local exam and memorandum PDFs byte-for-byte. The official DBE sources identify Q7 on exam p. 8 and memo pp. 13–14. | **VERIFIED** |
| Stored amount/payment arithmetic | Independently recalculated all 30 Q7.1, 30 Q7.2, 30 Q7.3.1, and 30 Q7.3.2 records. All stored results agree with full-precision computations and the pool’s selected precision rule. | **REPRODUCED** |
| Q7.3.2 displayed-balance route | If a solver treats the rounded balance after the three missed months as the exact numeric starting value, 16 of 30 Q7.3.2 variants differ from the stored full-precision final by 1–2 cents. This is a precision-contract issue, not a full-precision answer mismatch. | **SOURCE ROUNDING AMBIGUITY** |
| Mark allocation | The current memo-step CSV totals are Q7.1 2, Q7.2 4 per route, Q7.3.1 5, and Q7.3.2 4 per route. These match the official memo totals. | **STRUCTURE CHECKED; RUNTIME NOT VERIFIED** |
| Historical pool loader | The historical ledger contains the legacy Q7.1 filename and matching pool hash, but the entire ledger is malformed JSON. Q7.2 and Q7.3.2 current pool hashes also differ from their historical entries. No version registry is available to approve the changed pools. | **FAIL-CLOSED / BLOCKED** |
| Focused Python tests | Attempted `pytest -q tests/test_s7_2025_p1_q7.py tests/test_s7_2025_p1_q7_official_routes.py`; PowerShell reports that `pytest` is not recognized. Python-environment configuration also failed with `unknown thread`. | **NOT RUN** |

## Source and hash reconciliation

The local playbook `data/processed/tutor/playbooks/2025_P1_Q7.json` records these hashes and printed-page references:

| Source | Playbook SHA-256 | SHA-256 of local file | Result |
|---|---|---|---|
| `data/raw/exams/2025_nov_p1_exam_maths.pdf` | `48f257790ca4400cb9fab5bbaaf9955deeb1dff268f72da80e8e339cd8e95684` | `48f257790ca4400cb9fab5bbaaf9955deeb1dff268f72da80e8e339cd8e95684` | Match |
| `data/raw/memos/2025_nov_p1_memo_maths.pdf` | `3ce14ca7f0866f4033906d5a569ff9e039859f020c69a5adfbc66d5b18110e39` | `3ce14ca7f0866f4033906d5a569ff9e039859f020c69a5adfbc66d5b18110e39` | Match |

The playbook maps Q7.1–Q7.3.1 to printed memo p. 13 and Q7.3.2 to p. 14. The local exam OCR and memo extraction confirm the question wording and calculations. The official DBE [2025 examination listing](https://www.education.gov.za/Curriculum/NationalSeniorCertificate(NSC)Examinations/2025NovemberExamPapers.aspx) links the English P1 paper and Memo 1; see the [official memo PDF](https://www.education.gov.za/LinkClick.aspx?fileticket=lMX4KlIrUCs%3D&mid=14845&portalid=0&tabid=5742), printed pp. 13–14.

The hashes prove identity of the two local PDFs with the values recorded in the Q7 playbook. They do not themselves prove that each pool was reviewed against those sources. The four pool files record source paths/identities but no exam- or memo-PDF SHA-256 fields.

## Independent arithmetic

I used decimal arithmetic for integer-period powers and an independent closed-form/geometric-sum calculation, rather than importing the pool generator.

- **Q7.1, 30/30:** `P(1+r)^n`; all stored amounts match the cent-rounded calculation. The original source case gives `40,000(1.078)^5 = R58,230.94`, with 2 official marks.
- **Q7.2, 30/30:** summed the 24 beginning-of-quarter deposits as `x Σ(1+i)^k`, `k=1…24`. All stored amounts match. This equals both official memo forms: ordinary future value multiplied by `(1+i)`, or a 25-period future value less the initial deposit. The memo assigns 4 marks to either route.
- **Q7.3.1, 30/30:** recalculated the balance after three missed months, solved the present-value annuity relation, rounded the number of regular payments up, then added the three missed months. All stored elapsed-month answers match; the official source case is 133 completed months and 5 marks.
- **Q7.3.2, 30/30:** carried the original principal and rate at full precision through missed months, prior regular payments, and the extra month before the final payment. All stored final amounts match this calculation. The current route payload also represents the present-value-fraction route using `continuous_n_from_unrounded_balance`; the current test expresses an equivalent independent Decimal calculation.

The full-precision rule is the only rule I found that reproduces the official final answer for the original Q7.3.2 inputs. The source prints intermediate rounded values, so the implementation should make explicit that display rounding does not replace the full-precision internal balance.

## Q7.3.2 rounding finding

For the official source case:

```text
i = 0.068/12
balance after 3 missed periods, full precision = R915,386.863766666…
displayed balance = R915,386.86
n from full-precision balance = 129.419033058851…
n from displayed rounded balance = 129.419032274003…
```

Using the full-precision starting balance, after 129 regular payments the unrounded balance is `R4,173.559582…`; one further month of interest gives `R4,197.209753…`, which rounds to **R4,197.21**, the official answer.

Using the displayed `R915,386.86` as the exact starting balance gives `R4,173.551774…` before the final month and `R4,197.201901…` after it, which rounds to **R4,197.20**. The memo’s alternative route displays a `R4,173.552` residual and states `R4,197.21`; multiplying that printed residual by `1+0.068/12` also rounds to `R4,197.20`. Thus the printed intermediate balance does not reproduce the printed final answer if treated as exact. Carrying full precision from the original loan inputs does reproduce the official final answer.

For the current 30-item Q7.3.2 pool, the pool answer equals the full-precision result in every row. The difference shown below is `(rounded-start route) − (pool/full-precision result)`:

| Variant | Pool/full precision | Rounded-start route | Difference |
|---|---:|---:|---:|
| `2025_P1_Q7.3.2_SET_02` | R8,280.12 | R8,280.11 | −R0.01 |
| `2025_P1_Q7.3.2_SET_05` | R7,961.87 | R7,961.88 | +R0.01 |
| `2025_P1_Q7.3.2_SET_07` | R2,992.85 | R2,992.86 | +R0.01 |
| `2025_P1_Q7.3.2_SET_09` | R4,703.78 | R4,703.77 | −R0.01 |
| `2025_P1_Q7.3.2_SET_12` | R5,699.27 | R5,699.26 | −R0.01 |
| `2025_P1_Q7.3.2_SET_13` | R7,487.12 | R7,487.13 | +R0.01 |
| `2025_P1_Q7.3.2_SET_16` | R4,197.21 | R4,197.20 | −R0.01 |
| `2025_P1_Q7.3.2_SET_17` | R3,744.25 | R3,744.26 | +R0.01 |
| `2025_P1_Q7.3.2_SET_18` | R5,256.28 | R5,256.29 | +R0.01 |
| `2025_P1_Q7.3.2_SET_19` | R8,022.46 | R8,022.47 | +R0.01 |
| `2025_P1_Q7.3.2_SET_22` | R9,923.48 | R9,923.50 | +R0.02 |
| `2025_P1_Q7.3.2_SET_23` | R2,724.31 | R2,724.32 | +R0.01 |
| `2025_P1_Q7.3.2_SET_24` | R9,137.06 | R9,137.07 | +R0.01 |
| `2025_P1_Q7.3.2_SET_25` | R7,850.71 | R7,850.72 | +R0.01 |
| `2025_P1_Q7.3.2_SET_26` | R419.92 | R419.91 | −R0.01 |
| `2025_P1_Q7.3.2_SET_28` | R8,721.07 | R8,721.08 | +R0.01 |

The current edited Q7.3.2 pool’s displayed route payload uses a full-precision-equivalent method and is internally aligned with the pool final answers for the reviewed examples. The concern is reproducibility and source-rounding consistency, not that these 16 stored final answers fail the full-precision calculation.

## Marking and runtime readiness

The source memorandum assigns 2, 4, 5, and 4 marks to Q7.1, Q7.2, Q7.3.1, and Q7.3.2 respectively. For Q7.2 and Q7.3.2 it shows two OR/OF routes, each totaling the subquestion’s 4 marks. `memo_step_marks_2025_P1.csv` currently has those same totals (Q7.2 A/B = 4 each; Q7.3.2 A/B = 4 each).

`tests/test_s7_2025_p1_q7_official_routes.py` is designed to check all 30 Q7.2 and Q7.3.2 variants, score each route to 4/4, and recompute Q7.3.2 full-precision balances. It does not currently establish that the generator emits the route text it scores, or that literal displayed rounded intermediates follow the selected precision rule. The Q7.3.2 source route itself also requires the explicit full-precision interpretation above. Because the test suite could not be run here, runtime marking and test results remain **NOT_VERIFIED**.

## Pool identity, history, and loader conditions

The historical ledger contains a Q7.1 entry naming `2025_7.1_pool.json`, with stored pool digest `999abd447be4a721c1c1828bf7f85864ad0e5a69cce855649b4eb2d3b8604e00`; that digest matches the current legacy file. This is one of the year-prefixed legacy filenames that `variant_pool_identity.py` allows when the completion ledger names it exactly and the pool identity/validation checks pass. The Q7.1 legacy pool itself has no PDF hashes; the ledger binds the pool bytes, not the official source PDFs.

The ledger cannot currently be used: it fails JSON parsing near character 672,666. The text at that location includes an unterminated `end_behavior_from_source_arrows` string. `_verified_pool_path_from_legacy_record` catches the parse error and returns no pool. Therefore the Q7.1 digest match does not make it loadable.

The current Q7.3.1 pool digest also matches its historical ledger digest (`1f82d4e30b0f0bc5a5e5f58ddbf8610ee9617a30ce5726fea03de1f93bc74c7a`), but it is blocked by the same malformed ledger. Q7.2 does not match history (ledger `4dab77453b8790f7ad6284c6c573716b0e1a93bda8669262ddd3304249fe34e0`; current pool `b8cfda307594e67477409c70c52c5b24558832910f792a99c12856df3f273ed6`). Q7.3.2 also does not match (ledger `a8aa5a0bd99d305ab00c643c606728b6e24e30a55e6b8c85b9ef714c67e35304`; current pool `4041750d480a7c74096aebb00b4024a1955426ee18b526e6a187972f01348e82`). Even after a ledger repair, the changed Q7.2/Q7.3.2 files cannot pass historical pool-hash validation.

There is no `data/processed/tutor/content-version-events.jsonl`; the registry trust key map, trusted source-hash map, and trusted head are empty/unconfigured. Consequently the new signed-version path cannot activate any replacement pool. The Q7.1 entry also carries outstanding independent-method/holdout verification gaps in the ledger text; even after file recovery, that entry is not evidence of independent-assessment readiness.

## Generator/reproducibility finding

`scripts/gen_2025_p1_q7_pools.py` still uses `_money(balance_raw)` for the Q7.3.1 logarithm but uses unrounded `balance_raw` for Q7.3.2 final-payment computation. Its Q7.3.2 formula string substitutes the rounded missed-period balance, while `balance_text` is derived from the unrounded balance. For `SET_16`, the literal formula with `R915,386.86` gives an after-129 balance that rounds to `R4,173.55`, while the generator prints `R4,173.56` from its separate full-precision route. That is an internal worked-solution mismatch.

The current Q7.2/Q7.3.2 pools now contain `official_route_working` payloads and revised per-route blueprints; the generator does not emit `official_route_working`. Running it with `--refresh-generated` would therefore remove reviewed route data and restore the old inconsistent Q7.3.2 demonstration. Do not regenerate those pools until the generator is updated and independently reviewed. The Q7.3.1 pool is unchanged and its current byte hash matches the historical record.

## QA recommendation and proposed integration contract

1. Keep the official expected final answer `R4,197.21`; use full precision internally from the original loan principal/rate, and round currency only for display/final submission. The source’s printed intermediate figures should be flagged as rounded, not used as exact internal operands. If the owner instead requires intermediate-cent rounding, record the resulting one-cent disagreement and obtain an explicit content/marking decision before activation.
2. Reconcile the source route worked steps and generator so formula, displayed balance, and final answer all describe the same precision path. Add a regression for the canonical source case and all 30 Q7.3.2 variants that compares both route formulas numerically, checks displayed rounding separately, and includes the 16 variant IDs above.
3. Update generation reproducibly before refreshing route-edited pools. Preserve current and pre-edit copies under existing recovery ownership; no recovery copy should be treated as approval.
4. Restore a valid historical ledger only through its owning integration workflow. Preserve existing historical hashes; the edited Q7.2/Q7.3.2 pools need a separately approved, authenticated content-version record with exam/memo source hashes and independent QA. Do not use a passing test as authorization.
5. Do not activate any Q7 pool from this review. Q7.1/Q7.3.1 remain blocked by the invalid ledger; Q7.2/Q7.3.2 additionally require current approved version records and executed scoring checks.

**Dependencies:** Owner/integrator decision on the source rounding interpretation; math-content owner to align source route and generator; independent reviewer to recheck updated generator and routes; integration/security owner to restore ledger or create an authenticated new version after the required approval; runtime owner to execute focused Q7 tests.

## Exact files reviewed

- `data/raw/exams/2025_nov_p1_exam_maths.pdf`
- `data/raw/memos/2025_nov_p1_memo_maths.pdf`
- `data/processed/ocr/text/2025_nov_p1_exam_maths_ocr.txt`
- `data/processed/extracted_text_v2/2025_nov_p1_memo_maths.txt`
- `data/processed/tutor/playbooks/2025_P1_Q7.json`
- `data/processed/tutor/question_templates/template_2025_P1_Q7.json`
- `data/processed/tutor/variant_pools/2025_7.1_pool.json`
- `data/processed/tutor/variant_pools/2025_P1_Q7.2_pool.json`
- `data/processed/tutor/variant_pools/2025_P1_Q7.3.1_pool.json`
- `data/processed/tutor/variant_pools/2025_P1_Q7.3.2_pool.json`
- `scripts/gen_2025_p1_q7_pools.py`
- `src/tutor/variant_pool_identity.py`
- `src/tutor/content_version_registry.py`
- `reports/quality-gates/p1-completion-ledger.json`
- `data/processed/memo_step_marks/memo_step_marks_2025_P1.csv`
- `tests/test_s7_2025_p1_q7.py`
- `tests/test_s7_2025_p1_q7_official_routes.py`
- `docs/research-governance/STANDARDS_AND_METHODS.md`
- `docs/research-governance/NOVEL_FINDING_APPROVAL.md`

**New file created:** `docs/agent-qa/2025_P1_Q7_finance_rounding_source_hash_qa.md` only.

