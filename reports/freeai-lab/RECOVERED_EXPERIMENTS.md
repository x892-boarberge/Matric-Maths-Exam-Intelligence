# FreeAI Intelligence Laboratory — recovered historical research

Source: founder-supplied recovered research summary, 2026-12-21. This is not a
raw API log, independent re-evaluation, or new live experiment. No credential
is stored here. Missing raw outputs remain missing.

## Platform and candidate models

Endpoint: https://www.freeai.com/api/v1/chat/completions. Candidate IDs:
`cheaperinference/beam-contributor`, `cheaperinference/glyph-cluster`,
`cheaperinference/nemotron-3.5-lightning-free`. Earlier trials used PowerShell
and synthetic mathematics or histories. Reported cost: $0.00 for returned
responses, not a permanent pricing or availability guarantee.

| Requested | Returned in recovered summary | Seconds | Outcome |
|---|---|---:|---|
| Beam Contributor | Beam | 7.74 | Complete |
| Auto Coding | Nemotron | 25.81 | Complete |
| Auto Chat | Nemotron | 27.59 | Empty |
| Glyph Cluster | Glyph | 27.94 | Complete |
| Auto Reasoning | Nemotron | 29.55 | Complete |
| SubQ Savant | Nemotron | 34.18 | Garbled |
| Arrow 2.5 | Nemotron | 34.22 | Truncated |
| Nemotron | Nemotron | 35.18 | Complete |
| Flint V1.1 | Unidentified | 60.14 | Timeout |

9 attempted; 8 responses (88.89%); 5 educationally usable (55.56% of all
attempts); 3 identifiable underlying model labels. Distinct requested model
names did not establish distinct underlying responding models.

Single-problem provisional expert scores: Glyph 96/100, Auto Coding 92/100,
Beam 88/100, Auto Reasoning 86/100, Nemotron 81/100. These are recovered
judgments, not benchmark results or certifications.

## Mathematical fingerprint check

Original: (x² − 9)/(x − 3) = 6. General: (x² − a²)/(x − a) = 2a, x ≠ a.
After cancellation, the apparent solution x = a is forbidden, so there is
no solution. A variant must preserve this domain/outcome fingerprint, not
merely the surface form.

| Requested | Generated | Fingerprint preserved (reported) |
|---|---|---|
| Glyph | (x² − 25)/(x − 5) = 10 | Yes |
| Auto Coding | (x² − 16)/(x − 4) = 8 | Yes |
| Beam | (x² − 4)/(x − 2) = 5 | No |
| Nemotron | (x² − 16)/(x + 4) = 5 | No |
| Auto Reasoning | (x² − 4)/(x − 2) = x + 2 | No |
| SubQ | (x² − 16)/(x − 4) = 12 | No |

Native mathematics verification remains mandatory before any generated
variant is considered for the content registry.

## Inline learner-comment trials and cumulative comparisons

Both models were reported as recognizing correct work, questions and
misunderstandings, preserving independent learning, avoiding answer
disclosure and avoiding overdiagnosis. Beam was rated stronger at checking
understanding, Glyph at mathematical precision. In the inline-comment trial,
Beam: 9.77 s / 771 tokens; Glyph: 27.18 s / 2,120 tokens. Reported cost $0.00
for each. Across three completed comparative trials each: Beam mean 11.57 s
and 1,021 tokens, Glyph mean 30.97 s and 2,086 tokens. Ratio ~2.68 in elapsed
time, ~51% fewer tokens for Beam. Small preliminary sample only.

## Proposed research responsibilities (not production assignments)

Beam — responsive conversation and inline comments; Glyph — detailed
diagnostic hypotheses; Nemotron — alternative-reasoning comparator.
MethodMarker's native verifier, fingerprint engine, marking engine,
statistical inference and evidence/mastery infrastructure retain authority.
The external model may suggest but cannot confirm marks, diagnoses, pool
authorization, educational effectiveness or mastery.

Experiment 05 (unconventional mathematical solutions) and Experiment 07
(longitudinal learner intelligence) protocols were recovered but complete
response outputs were absent. Do not invent them. Experiment 07 is the next
research checkpoint; no repeat of the old model screening is necessary.

## Current provider documentation check (2026-12-21)

Official catalog and model-specific examples list all three exact candidate
IDs as free-access options. The provider may serve another model when a
candidate is unavailable. Model access, limits and terms can change.
Documentation notes that model providers receive prompt contents and that
some may train on them; these particular candidate pages also carry this
warning. For that reason, live experiments are restricted to **bundled
synthetic** examples. Production learner-data transmission is not approved.

References (retrieved public provider docs, not verified account access):
- https://www.freeai.com/models
- https://www.freeai.com/models/beam-contributor
- https://www.freeai.com/models/glyph-cluster
- https://www.freeai.com/models/nemotron-3-5-lightning-free
- https://www.freeai.com/docs
- https://www.freeai.com/privacy

The founder should revoke any previously exposed token. No token is required
to reproduce the offline test or plan. Never include a replacement token in
source code, prompts, reports, screenshots, or GitHub.
