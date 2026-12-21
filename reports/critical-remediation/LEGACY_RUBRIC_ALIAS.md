# Legacy rubric compatibility: 2021 Paper 2 Q3.1.1

The ten candidate variants use the historical rubric key `description`
instead of `desc` with exactly the same meaning. The shared variant assessor
now makes a read-time copy that preserves the criterion, mark count, accepted
forms and final flag; no candidate or approved pool bytes are changed.
Missing or contradictory criteria still fail. No alternative criterion is
invented. This is format compatibility, not approval of a marking blueprint.

Local verification: 19 tests passed in test_variant_rubric_legacy_alias.py,
test_variant_assessment_delivery.py and test_contextual_misconception_evidence.py.
All ten actual rubrics correctly grade the two explicitly separated accepted
steps with 2/2; unsupported responses earn no full method or diagnosis.
All 4,550 linked variant entries passed the compatibility reader.

Full deterministic synthetic re-audit of all 163 linked pools:
- Authorized: 90 pools, 2,680 variants, 16,440 scenarios, zero failures,
  identical audit evidence to the preceding revision.
- Candidate: 73 pools, 1,870 variants, 8,050 scenarios, 417 failures
  (previously 447; original 633). Eliminated all 40 previous evaluation
  exceptions. The affected pool passes 10 correct-final and 20 unsupported
  scenarios. Ten original single-line demonstrations remain unassessable
  under the existing rubric; no alternate demonstrations or misconception
  fixtures are supplied. It remains unapproved.
- Exact audit output for the other 162 pools was unchanged.
- 1,166 protected fixture outputs compared against original local baseline,
  no differences (1,097 marking, 31 answer matching, 38 diagnosis).

Per-pool target evidence and aggregate counts: legacy_rubric_reaudit.json.
No signatures, production deployment, content release or real learner
effectiveness claim; GitHub full regression is still required.
