# Second presentation batch; canonical exam assessment and keyboard migration
The first two catalogue-reconciled predicates passed end-to-end before adding this batch. Fourteen additional catalogue identities now have explicit three-state typed evidence, including three overlapping feedback families:
- PR_CHECK_004: exactly the PR_FIN_009 money-precision event, shared advice.
- PR_GEN_011 / PR_CALC_014 / PR_CHECK_009: scalar measurement memo plus bare numeric final; units present is not a missing-units event, and ambiguous working abstains.
- PR_FUNC_002: actual asymptote question and equation memo; bare scalar versus an explicit x/y equation.
- PR_TRIG_014: explicit angle memo with degrees and trig context; bare scalar versus unit-labelled response.
- PR_TRIG_008: explicitly requested period, scalar memo, interval instead of scalar.
- PR_PROB_013: actual probability context plus explicitly requested form, or reducible fraction; ambiguous multiple permitted forms abstain.
- PR_ALG_005: memo explicitly joins disjoint inequalities by 'or'; same terms joined by 'and' in working. No inference from other roots.
- PR_SEQ_002: explicitly requested general term with Tn memo label and unlabeled formula in n.
- PR_DBE_009: explicit exact/surd-form instruction with surd memo and decimal response.
- PR_ALG_013 / PR_AGEO_015: topic-specific simple integer-radicand surds with square factors, no decimal instruction.
- PR_FUNC_001: actual domain-and-range request with both labels in memo; both learner labels on one line vs separate lines.

Each rule has positive, negative and unassessable tests. Partial scope is intentional: undefined/ambiguous forms abstain rather than invent an error. Presentation feedback is advisory and never deducts marks. Fourteen IDs added to the new path, thirteen previously absent explicit identities (PR_GEN_011 was legacy). 210 total: 16 tested in the new Tanaka path, 13 legacy-only (need reconciliation), 181 missing explicit predicates. 194 identities are not yet assessed by Tanaka. Original catalogue text is retained in the adjacent inventory; classifications of missing evidence are preliminary, not a full DBE source-by-source behavioural reconciliation.

## Regression remediation
- Q9 incomplete derivative conditions (f''(x)<0) were being passed to symbolic expression parsing as string calls. Reject quotes in that symbolic-expression branch after stripping labels; the actual method rubric still assesses the line. Q9 test and specific guard passed.
- Synthetic teaching smoke resolved an approved temporary pool but then loaded a different directory for identity preparation. Reuse the hash-verified resolved file from the exact research or runtime location. Original synthetic S6 regression and associated variant delivery tests passed.
- Three remaining failures at the previous GitHub run are actual authorization/blocked-content failures; no expectation relaxed.
- All 1,166 protected fixture outputs remained byte-identical against archived B1 source (1,097 marking, 31 answer, 38 diagnosis). Local combined presentation, entitlement, selection, engine and variant checks: 87 passed before keyboard integration; keyboard, engine presentation and variant integration focused checks: 47 passed.

## Keyboard consolidation
The HTTP keyboard renderer now invokes canonical Tanaka exam assessment (the same function used by CLI anchors), including official marking, scoped diagnosis, presentation and immutable attempt recording; it no longer calls the experimental Drill grading decision or quadratic mark override. It retains keyboard LaTeX conversion, diagnostic-corpus context and intervention lookup as temporary read-only compatibility helpers, and uses strictly authorized pools for worked siblings. Unknown/no-method assessment is not recorded as demonstrated mastery. Exact historical question selection is supported by question_id at the local API. The server is loopback-only; it is not a production authenticated multi-user service.
Drill's older CLI and notebook experimental pathways have not been deleted: teaching delivery, all historic shortcuts, rich input modalities and backend entitlement still need parity verification. Keyboard assessment currently covers historical anchors; CLI variant assessments retain the separate exact-variant contract. Do not describe full retirement or public deployment as complete.
