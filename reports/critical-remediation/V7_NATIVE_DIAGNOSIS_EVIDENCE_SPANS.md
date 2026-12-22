# V7 native evidence localization and notation repair — 2026-12-22

## Previous committed verification
Commit 4945fd97e699787cf4d633a18ba0b154db8ca634:
- Browser workflow 50885444565: 20 passed, actual backend/browser journeys.
- Critical workflow 50885444439: protected outputs and synthetic research PASS; full regression 3 failed / 1,311 passed / 26 xfailed, dedicated pool authorization 1 failed / 22 passed. The same three failed tests are Q3.3-dependent; the unapproved candidate audit remains a separate failure.

## Native evidence, not an invented first-error claim
When a canonical native assessment has already confirmed a rule and misconception, the new adapter can replay its existing explicit-work predicate on the actual submitted contiguous lines. It reports the smallest matching contiguous window (up to six lines) only when both rule ID and misconception ID reproduce in the same source question, prompt and expected-answer context. It does not assign new misconception IDs or change marks. Two or more supporting lines are shown as a range, not falsely attributed to one line. Existing year-specific rules remain scoped; this work does not claim universal coverage of the catalogue. Two inverse-work branches were extracted without changing their decision logic so both the native engine and evidence locator reuse one implementation.

## Actual browser-notation fault
A real V7 HTTP test for Q3.3 initially failed: the submitted MathQuill fraction became r_n=(3)/(128), whereas the validated CLI diagnosis expects r_n=3/128. The shared adapter now canonicalizes complete isolated integer-fraction assignments (including root alternatives) without reducing them or dropping grouping inside compound expressions. Compound powers preserve their original grouping (e.g. x^{n-1} becomes x^(n-1), not x^n-1). Tests preserve standalone fractions, signed numerators, zero denominators, adjacent factors and symbolic exponents. This is a bounded notation fix, not a general proof of MathQuill translation fidelity.

## Executed evidence
- 119 focused tests passed, including the initially failing actual HTTP fraction case; one additional multi-letter subscript control added and checked separately.
- 1,166 protected outputs identical: 1,097 marking, 31 answer matching, 38 diagnosis fixtures.
- Reproducible audit via `python -m scripts.audit_v7_diagnosis_spans --output span-audit.json` in the installed environment: 90 pools, 900 authorized founder-selected variants, 1,020 authored positive misconception fixtures; all native diagnoses confirmed and all 1,020 have exact quoted line or line-span evidence. Zero audit failures. See v7_diagnosis_span_audit.json. This is a positive-fixture audit, NOT a 100% diagnosis accuracy estimate on unseen learner work, and only Paper 1 variant evidence.
- New actual browser evidence-range test requires GitHub browser CI; no runnable local Chromium installation.

## Recovery finding: do not restore faulty historical content
Six of the eight blocked exact pool hashes can be reconstructed from the tracked recovery archives by restoring CRLF (Q3.3, Q5.3.1, Q5.4, Q5.5, Q7.2, Q7.3.2). For 2024 P1 Q3.3 the recovered historical SHA-256 exactly matches the ledger: 2e886dd57ca6a71d52fa6014d6cfeee061bd2c0337764451900e5904e27219f1. But the old SET_01 worked demonstration states (1/2)^(n-1) = 1/1 after converting target diameter 5/8 at initial radius 5; the revised working correctly obtains 1/16. Restoring the old file solely to pass regression would reintroduce a mathematical teaching error. No archived payload was activated, no hash gate bypassed, no signatures fabricated. The corrected ten-item release candidate requires the independent trusted reviewer and owner authorization already specified by the repository. Q2.2.1 and Q2.2.2 also remain blocked.

## Remaining
Generalize beyond the existing explicit-working predicates, validate Paper 2 and future papers, complete presentation predicate coverage, test live provider responses with synthetic founder inputs, independently assess graph/stylus interpretation, resolve signature-bound content release and rerun full protected regression. Production deployment not authorized.
