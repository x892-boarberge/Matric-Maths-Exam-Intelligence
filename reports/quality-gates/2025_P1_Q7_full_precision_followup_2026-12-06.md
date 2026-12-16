# 2025 P1 Q7 full-precision follow-up — 2026-12-06

## Scope

Resolve the shared loan-rounding defect in the Q7.3.2 generator and its 30-item draft pool. This is a source/math follow-up, not approval or activation.

## Source identity

| Source | SHA-256 | Source scope |
|---|---|---|
| `data/raw/exams/2025_nov_p1_exam_maths.pdf` | `48F257790CA4400CB9FAB5BBAAF9955DEEB1DFF268F72DA80E8E339CD8E95684` | Q7, printed p.8 |
| `data/raw/memos/2025_nov_p1_memo_maths.pdf` | `3CE14CA7F0866F4033906D5A569FF9E039859F020C69A5ADFBC66D5B18110E39` | Q7.2, p.13; Q7.3.1, p.13; Q7.3.2, p.14 |

The playbook and pool generator pin these source hashes. The historical P1 completion ledger remains malformed JSON; Q7.2/Q7.3.2 also fail the old digest comparison. No historical ledger or source PDF was edited.

## Bounded implementation

- `scripts/gen_2025_p1_q7_pools.py` now computes continuous payment counts from both the rounded displayed balance and full-precision balance, checks the resulting payment count is unchanged, and uses full precision for the Q7.3.2 residual.
- Both Q7.3.2 method routes carry the same full-precision residual and state that cents rounding occurs at the final payment. The `--subquestion 7.3.2` option limits regeneration to that one owned pool.
- Corrected a generator variable-name failure that prevented `build_pools()` from completing.
- The pre-correction pool remains recoverable at `reports/quality-gates/variant-pool-recovery/2025_P1_Q7.3.2_pool.pre-rounding-reconciliation.json` (SHA-256 `4041750D480A7C74096AEBB00B4024A1955426EE18B526E6A187972F01348E82`).

## Independent calculation and unresolved source discrepancy

For the official anchor (R900,000 at 6.8% nominal, monthly compounding, three missed payments, R10,000 monthly repayments), direct monthly recurrence gives:

- Balance after the three missed months: R915,386.863766666667.
- Balance after 129 regular repayments: R4,173.559582437459.
- After one further month: R4,197.209753404605, which rounds to **R4,197.21**.
- The exact full-precision continuous payment term is `n = 129.419033058851…`.

The DBE memo prints an intermediate residual of **R4,173.552** and then gives R4,197.21. Treating that printed intermediate as exact gives R4,197.202128, which rounds to R4,197.20. The discrepancy is in the official memo's displayed intermediate relative to its final cent answer. Full precision from the original inputs supports the official final answer, but an authorized marking interpretation is still required before this route is claimed as source-exact.

Independent QA recomputed all 30 current Q7.3.2 pool answers with direct recurrence and checked route B against the independently derived fractional period. The current pool is mathematically consistent, but remains draft and blocked for official scoring/activation until the memo discrepancy is dispositioned.

## Verification

Command:

```powershell
.\.venv\Scripts\pytest.exe -q tests\test_s7_2025_p1_q7.py tests\test_s7_2025_p1_q7_official_routes.py
```

Result: **9 passed in 70.85s**. This covers the authored route and variant checks; independent QA was performed separately and is documented in `docs/agent-qa/2026-12-06_shared_blocker_fixes_independent_review.md`.

## Current file fingerprints

| File | SHA-256 |
|---|---|
| `scripts/gen_2025_p1_q7_pools.py` | `DB562C5BA43DBB700653545EF160F5ED6997F4D8B461759914D7330CE9571CAD` |
| `data/processed/tutor/variant_pools/2025_P1_Q7.3.2_pool.json` | `FEE102478859FAAD81A7792296BA849C48CD7D0DE5A4500EA291D28F610D4E6A` |
| `data/processed/tutor/playbooks/2025_P1_Q7.json` | `BAF127B2CE816DA3B77906B9995C913CD79AA897FA51F1963E796408DCA1514E` |
| `tests/test_s7_2025_p1_q7_official_routes.py` | `501CB357094A5BD3BA8C7DCDC45529C5F59AAB5F271742F413D5B3B0DAA221B2` |

## Readiness

Q7.2 and Q7.3.2 remain draft/formative-only. No active marking policy, mastery threshold, answer-release gate, production learner store, activation key, or historical evidence was changed. The Q7.3.2 official memo arithmetic discrepancy and historical hash/registry configuration remain blockers.
