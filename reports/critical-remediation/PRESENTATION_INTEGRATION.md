# MM-PI-02 / MM-PI-03: first two presentation predicates
Implementation parent: 6323cd9483bb4c61e85d50a0dce7e27220aa138d.

## Original catalogue reconciliation
| ID | Original trigger (verbatim) | Applicability and required evidence | Feedback | Match |
|---|---|---|---|---|
| PR_PROB_014 | P > 1 given | Prompt asks for probability or probability skill and explicit probability label; final numeric fraction, decimal or percentage must be > 1. No inference from unrelated numbers. Negative probability is outside this particular trigger. Ambiguous comma/unsupported notation abstains. | Check that your probability is never greater than 1. | Match for supported typed inputs; not assessable outside supported notation/context. |
| PR_FIN_009 | money not rounded to two decimals | Actual memo establishes a money answer or prompt explicitly requires currency to two decimals. Final typed monetary amount has other than two decimal digits. Presence of R alone does not prove precision. | Round money to two decimals and write R or the currency symbol. | Match for supported typed inputs. Currency-symbol advice is part of original catalogue, but missing currency alone is not the rounding trigger. |

## Evidence
- Original catalogue contains 210 identifiers; original missing explicit predicates remain 194. This change repairs two existing rule identities, not catalogue coverage.
- 52 focused tests passed locally: 18 original pure-predicate tests, 13 integration cases, and 21 existing engine/variant cases.
- Three-state results persisted as advisory evidence in Tanaka action and CLI attempt; actual validated variant prompt/memo used; same numerical/step grade; deduplicated presentation advice.
- All 1,166 protected outputs byte-identical against original snapshot (1,097 marking, 31 answer-matching, 38 diagnosis).
- Local command: `PYTHONPATH=.:../../pytest-deps USE_LLM_FALLBACK=false MATRICMATH_LLM_OFF=1 python -m pytest -q tests/test_presentation_evidence.py tests/test_tanaka_presentation_integration.py tests/test_tutor_engine.py tests/test_variant_assessment_delivery.py`
- Two checks are wired in these Tanaka paths. Other 208 catalogue identities not assessed by this new operational path; legacy predicates are not equivalent to validated production coverage. No claim of all 210 operational.
- Experimental Drill has not been retired; no change to pool authorization or production branch.
