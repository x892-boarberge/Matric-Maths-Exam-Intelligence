# Contextual misconception evidence and signed-release preparation

## Changes

The generic N08 regex fallback was accepting topic words as evidence of a
specific error. Ten existing misconception IDs now require contextual evidence
in that fallback. The registry is preserved; the change is in diagnostic
attribution. The first five narrow predicates compare demonstrable reasoning
with question facts, not the date or paper ID:

| ID | Evidence implemented | Scope |
|---|---|---|
| M_BOXPLOT_RANGE_NOT_IQR | Explicitly takes full range as IQR, using ogive endpoints and inconsistent memo IQR | Partial; validated integer ogive examples |
| M_STAT_CUMULATIVE_AS_FREQ | Explicitly sums the listed cumulative counts, with last count equal to memo total | Partial; validated numeric cumulative table |
| M_STAT_MEDIAN_POSITION | Explicitly equates median position to median value in an ogive item where they differ | Partial; original catalogue's omission of position before stating value is not fully implemented |
| M_TRIG_REDUCTION_SIGN | Explicit incorrect symbolic sine/cosine reduction at 180 degrees | Partial, not a complete trig predicate |
| M_AGEO_BRACKETS_NEG | Explicitly subtracts a negative coordinate with the wrong operation/result | Partial, not every negative-bracket error |

Five other IDs now abstain from unsupported keyword-only attribution until
their explicit predicates are validated: M_STAT_SD_INTERVAL,
M_TRIG_AMPLITUDE_PERIOD, M_AGEO_CIRCLE_FORM, M_EUCL_SIMILARITY_ORDER,
M_TRIG_GENERAL_INCOMPLETE. This is a false-positive repair, not a claim of
complete diagnosis coverage. Existing scoped rules and positive evidence paths
remain independently assessable.

## Executed verification

Local deterministic regression (LLM hard off): 18 passing tests across
test_contextual_misconception_evidence.py, test_variant_assessment_delivery.py,
and test_exact_exam_item_scope.py. Tests exercise exact real candidate
contexts, a synthetic future question ID, unsupported numerical evidence,
and explicit trigonometry and analytical geometry counterexamples.

Re-ran full variant audit against all 163 linked pools. Active file bytes and
authorization status are unchanged.

| Audit | Prior failures | Current failures |
|---|---:|---:|
| Authorized 90 pools / 2,680 variants / 16,440 scenarios | 0 | 0 |
| Candidate 73 pools / 1,870 variants / 8,050 scenarios | 633 | 447 |

All 3,040 authorized positive misconception examples detected and registered
with intervention objective; all 2,680 standard and 2,680 alternative worked
routes assessed with no diagnosis; all 5,360 unsupported scenarios produced
no false diagnosis. Candidate failures reduced by 186 (29.4%); they remain
blocked, including 1,540 variants lacking explicit misconception fixtures,
149 invalid negative controls and 40 evaluation errors. Results are scenario-
based, not proof of universal rule or question-family coverage. Full
per-pool counts are in contextual_misconception_audit_summary.json.

Re-ran protected-output generation (Python hash seed 0); file comparison
against locally captured original baseline returned zero differences:
1,097 marking + 31 answer-matching + 38 diagnosis = 1,166 identical. This
is not a substitute for same-commit GitHub full regression.

## Authorization

Regenerated 98 exact ten-item staged candidates from the committed manifest
with matching SHA-256 for each payload, without modifying the active data
files. ten_variant_signature_packet.json prepares the eight existing integrity
blocks for formal review, including exact candidate hashes and official source
references. It is explicitly unsigned, not a release approval. All other
changed pool bytes also require their relevant release review. No key, trusted
pin, reviewer identity, or signature was fabricated. Do not delete or replace
active approved files until the new exact ten-item content is genuinely
approved. Do not change the ten-item policy.

No production merge, live LLM request, billing entitlement verification, or
real learner effectiveness claim. Full protected regression and candidate
gates remain required.
