# MM-PI-02 — initial prototype reconciliation (2026-12-20)

Base: 6358b739d77ff7ca8cd4f919ad0c2de15e204e58. The original four standalone input files are archived byte-for-byte in research/mm_presentation/prototype/. No runtime integration or new predicate coverage in this commit.

Catalogue: data/processed/tutor/presentation_rules_v1.csv (original rows retained).

| Rule | Original trigger | Original advice | Original rationale | Prototype assessment |
|---|---|---|---|---|
| PR_PROB_014 | P > 1 given | Check that your probability is never greater than 1. | Probability above 1 is impossible. | Match for supported scalar forms, conditional on verified probability context; partial for unsupported mathematical expressions and precision boundary cases. |
| PR_FIN_009 | money not rounded to two decimals | Round money to two decimals and write R or the currency symbol. | Money answers are always 2 decimals with currency. | Partial: recognizes two decimal digits but allows bare 12.34 as NOT_TRIGGERED, missing currency evidence; only optional R recognized. |

Both rows are high priority, source exam_convention. The existing catalogue describes the error, not authority to impose extra marks. Use the actual question/memo-specific precision and currency requirements and do not change mathematical marks. Avoid generic topic-only applicability. Unsupported work stays NOT_ASSESSABLE. For PR_PROB_014, exact comparison with 1 should avoid rounded percentage division; negative probability is outside this specific rule. For PR_FIN_009, reconcile currency requirement and decimal evidence before integration; check whether already covered by another rule and prevent duplicate learner-facing feedback.

Catalogue inventory stays 210 distinct identifiers, 16 in the explicit registry, 194 absent, one extra registry identifier. These prototypes improve two existing registrations, not missing coverage. Neither the new test nor the archive establishes end-to-end behavior. No new predicates until both are integrated into Tanaka and demonstrated with all three states on real question contexts; no Drill retirement, no production merge.
