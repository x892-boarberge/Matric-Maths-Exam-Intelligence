# Shared variant intelligence — tested, partial release acceptance

Implementation follows the preceding critical-delivery revision `12619b812ddb1c3ef8267291815a8df856af12f9`. No pool payload, official memo, marking scheme, historical approval record or trusted signature configuration was changed.

## Runtime defect and repair

Previously the automatic CLI variant path omitted prompt, exact question ID, full working and inline memo marks from diagnosis, diagnosed twice, saved a blank rule ID, and could silently suppress persistence failures. The optional five-item path merely displayed prompts and had an undefined subquestion variable. Both now call the same `assess_variant` implementation: exact source identity, variant prompt and canonical expected answer, learner working, inline memo grades and existing deterministic diagnosis. It records the actual rule, misconception, N08 intervention and variant identity before teaching. A demonstrated misconception receives its matching lesson and probe, linked to the actual variant attempt. A full-credit alternative is accepted, an answer-only match is not labelled full method/mastery, and an unsupported answer is not assigned a made-up cause. The research whole-paper harness also calls this shared assessment.

The runtime still requires verified pool authorization. Tests use real approved pools, except isolated synthetic authorization fixtures. No unapproved pool is routed to learners. The experimental Drill/keyboard HTTP server has not been replaced or certified by these CLI tests; Tanaka-only consolidation remains separate.

## Executed verification

- Combined N08, variant delivery/identity, scope, registry and audit contracts: 36 passed before the final trigonometry guard; 9 additional focused tests passed after that guard, including the existing explicit incomplete-general-solution test.
- Actual automatic CLI journey: wrong variant working → matching lesson/probe → full-credit variant retry, persisted and linked. Optional five-question practice: five distinct grade records with no duplicate misconception.
- Exact original protected fixtures: 1,166/1,166 byte-identical (1,097 marking, 31 answer matching, 38 diagnosis).
- Actual original-question CLI journeys with fully worked authorized variant input: 100 PASS, 8 CONTENT_BLOCKED, no other FAIL. The eight are the previously known hash-mismatched pools (including two intentionally blocked Q2 items).
- All 90 authorized pools: 2,680 variants, 16,440 scenarios, zero failures or fixture gaps. 3,040 supported examples detect their expected misconception, select an N08 registration and have matching teaching objectives. All 2,680 demonstrations and 2,680 alternatives earn full marks without false misconception labels; all 2,680 correct final-answer controls and 5,360 unsupported controls pass. These are authored synthetic fixtures, not all possible learner responses.
- Candidate pools: 73 pools/1,870 variants seen, of which 1,760 have provable exact item metadata. 8,050 scenarios, 633 audit failures, including 149 invalid negative controls (perturbations remained equivalent), 40 evaluation errors on malformed rubrics and genuine remaining diagnosis/marking gaps. 1,540 identity-proven candidate variants lack misconception fixtures; 120 lack inline rubrics, and 930 lack assessable alternative methods. Keep these pools blocked. All 300 supported candidate examples passed; this does not approve a candidate.
- The authorized positive examples cover 99 distinct misconception IDs, not all 280 registered IDs. The other 181 IDs lack a positive fixture in an authorized variant pool. The summary includes the explicit list; historical and future papers require systematic behavioural evidence and not simply ID registration.

## Newly discovered registration and scope gaps

The 30 existing positive variants of 2025 P1 Q7.1 all emitted `M_FIN_AMOUNT_ROLE_SWAP` but its dynamic detector assignment was omitted from the earlier 279-ID declared inventory. Added its existing DBE-linked N08 registration, tested all thirty error examples on the historical source and an unseen year, and added a portable lesson with independently calculated new numbers. The original question lesson remains unchanged. The assignment test now catches dynamic `mid` assignments as well as direct literal diagnosis outputs. Correctly assigned P/A roles no longer establish a reversal. A future annual compound-growth question can trigger the rule only with explicit growth prompt and written error evidence; this is not a universal generalization of all year-scoped rules.

The trig general-solution predicate no longer treats nonmathematical confusion as proof of missing a periodic term; explicit written `x=45` remains detectable.

The shared syntax contract now recognizes 33 letter-suffixed examination item IDs and one standalone question ID. None currently has a canonical pool file. Synthetic future-year tests prove no approval means no routing; a valid fixture ledger must match exact question, paper, skill and bytes. This is scope support, not pool approval.

## Release status

The exact-commit CI workflow now additionally runs a strict authorized variant audit and separately reports blocked candidate audit gaps, while retaining the full protected product regression and fixture comparison. The separate unsigned `pool_release_review_packet.json` contains exact measured candidate and source hashes for the eight changed pools. It is not an approval manifest. New versions require trusted independent review, owner approval, appropriate variant-count policy, and activation signatures/checkpoint. No approval was forged and no thirty-variant pool was reduced. Q7.2 and Q7.3.2 source constraints remain.

**Fail-07/09/10 and the production deployment gate remain open. The 210 presentation rules (including 194 outstanding predicate-coverage gaps) are separate; no presentation coverage is claimed by this variant work. No merge to master.**
