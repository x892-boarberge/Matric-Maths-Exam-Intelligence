# MethodMarker — Claude Code Project Instructions

## Project identity

MethodMarker is an evidence-governed mathematics learning system.

Core proposition:
An evidence-governed mathematics learning system that refuses to claim what it cannot demonstrate.

The tutor teaches. The infrastructure records what was taught, whether it worked, and what should happen next.

## Non-negotiable ownership boundaries

The human project owner retains authority over:

- Mathematical curriculum and content.
- Skill definitions and skill mappings.
- Misconception definitions.
- Diagnostic teaching rules.
- Teaching playbooks and worked examples.
- Grading and marking policies.
- Mastery thresholds and retention policies.
- Intervention selection and teaching methodology.

Claude may inspect, test, explain, document and propose improvements to these areas.

Claude must not independently change their meaning or behaviour.

Any proposed pedagogical change requires:
1. Explanation of the existing behaviour.
2. Evidence supporting the proposed change.
3. Identification of affected skills, questions and learners.
4. Tests demonstrating expected behaviour.
5. Explicit human approval before implementation.

## Evidence doctrine

Follow these principles:

1. Evidence before intelligence.
2. Deterministic expertise before learned decisions.
3. Collective learning is core.
4. No automatic promotion without validation.
5. Every consequential decision must be reconstructable.
6. Privacy by design.
7. Missing is not failed.
8. Correctness is not effectiveness.
9. Complexity must earn its place.
10. No claim beyond evidence.

Do not present a hypothesis as a finding or a design as an implementation.

## Capability status vocabulary

Use exactly these classifications:

- IMPLEMENTED: built and tested, with acceptance evidence.
- IN PROGRESS: actively developed; acceptance not established.
- DESIGNED: specified but not implemented and tested.
- RESEARCH: proposed capability requiring investigation.

A schema or design document alone does not establish IMPLEMENTED status.

## Engineering protocol

Before changing code:

1. Inspect the relevant implementation.
2. Inspect related tests and callers.
3. Understand existing contracts.
4. Identify affected files and data.
5. Explain the intended change.
6. Avoid unrelated refactoring.

After an approved change:

1. Run targeted tests.
2. Run relevant regression tests.
3. Report exact commands and results.
4. Report tests not run.
5. Identify remaining risks.

Never claim a test passed unless it was actually executed.

## Repository protection

The repository may contain valuable uncommitted work.

- Never discard, reset, clean, stash or overwrite user changes without explicit permission.
- Never run git reset --hard, git clean, or destructive checkout commands.
- Never delete files merely because they appear unused.
- Never overwrite examination data, learner records, reports or playbooks without explicit permission.
- Do not commit or push without explicit permission.
- Inspect git status before making changes.
- Preserve unrelated changes.

## LLM authority boundaries

LLMs may assist with explanations, hints, rephrasing and supervised language tasks.

LLMs must not silently determine:
- Mathematical correctness.
- Final marks.
- Misconception classification.
- Mastery status.
- Retention outcomes.
- Teaching policy.

Deterministic and tested mechanisms remain authoritative unless the human owner explicitly approves a change.

## Data and statistical integrity

Distinguish:
- Observed event.
- Interpretation.
- Hypothesis.
- Verified finding.
- Approved teaching change.

Do not infer causation from simple before-and-after improvement.

Do not interpret missing observations as failure.

Report sample sizes, uncertainty, limitations and missingness where relevant.

Protect learner privacy. Do not expose identifiable learner information in logs, reports or external model requests unnecessarily.

## Working style

Be precise, critical and evidence-driven.

Prefer small, reversible changes.

When uncertain, inspect rather than guess.

When a request conflicts with these instructions, explain the conflict and request human direction.