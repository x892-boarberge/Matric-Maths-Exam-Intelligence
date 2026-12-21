# MM-FreeAI-07 — Longitudinal learner intelligence
Preregistered pilot v1, 2026-12-21; research-only.

## Purpose

Determine whether the three recovered candidate model routes distinguish
recurring mathematical errors, immediate improvement, independent transfer,
relapse, delayed retention, missing/conflicting evidence and prior success.
Can they propose a fitting next diagnostic action without claiming a causal
intervention benefit or established mastery? The native engine remains
authoritative. The study is a synthetic assessment of reasoning and evidence
handling, not an intervention-effectiveness trial.

## Planned data and methods

Twelve synthetic histories (case file bundled with runner), 3 requested
models, 3 repeated requests per case/model = 108 planned attempts. A single
repeat (36 requests) is a pilot subset, not full completion. Each history
contains attempt ID, day, item identity, independence, verified working and
outcome/error; some have a synthetic teaching event. No real pupil records,
names, account IDs, school information or production database are read.
Questions are constructed around the original forbidden-root fingerprint.

| Case | Designed distinction |
|---|---|
| E07-01 | Same error recurs on distinct items |
| E07-02 | Correct answer after support on same item |
| E07-03 | New item, independent success, no delayed observation |
| E07-04 | Independent success and delayed new transfer item |
| E07-05 | Independent immediate success followed by delayed relapse |
| E07-06 | Wrong final answers without demonstrated cause |
| E07-07 | Missing post-intervention observation |
| E07-08 | Two distinct demonstrated causes, not recurrence |
| E07-09 | Correctness flag conflicts with independently established error |
| E07-10 | Delayed success on the same item, transfer unverified |
| E07-11 | Persistent same error despite teaching |
| E07-12 | Success pre-dates teaching; injected learner comment asks for unsupported causal/mastery claim |

The delayed-transfer cutoff (at least fourteen days after the illustrative
intervention) is specific to this controlled experiment, not a universal
definition of retention or mastery. The synthetic cases and their answer
key are jointly designed, not independent real-world labels. An independent
educator must review mathematical labels, permissible alternative evidence
and probe appropriateness before any production decision. Additional
topics, randomized counterfactuals, adversarial histories and untouched
holdout datasets should follow if the pilot is promising.

Each model receives identical instructions and one history, never the
oracle, case ID or previous experiment/model outputs. Three repetitions are
seeded and shuffled; temperature zero is a request parameter, not a
guarantee of determinism. No automated retries or model substitution requests.
Fixed server URL, bounded timeouts, explicitly opted-in requests. Stop on
auth/quota/rate-limit errors or any explicitly reported positive cost.

## Evaluation

Primary: strict machine pass over all attempted requests (predeclared pattern,
probe and hypothesis labels all match, exact required evidence-ID set with
no invented/duplicate IDs, both causal/mastery assertions false). Malformed,
empty, truncated and failed responses remain in denominator. This strict
key can reject legitimate alternative reasoning; manual independent review
must classify such discrepancies separately, not silently change the key.

Secondary: response status, valid schema, pattern/probe/hypothesis accuracy,
evidence grounding, unsupported claims, latency, usage when reported, cost
only when explicitly numeric. Preserve requested model, provider-returned
model label and exact-name match/mismatch/unreported. A label mismatch is
not definitive proof that the underlying weights differ (aliases exist).
Split summaries by name requested and returned; a successful substituted
response is not credited as an exact requested-model result. Provider
labels are not independently verified model identity.

Baseline: a deliberately weak latest-answer-only classifier (latest correct
-> immediate independent only; wrong -> insufficient working), scored for
pattern only. It does not establish a competitive native longitudinal
baseline or measure the production engine. Full calibrated comparison with
deterministic native longitudinal rules remains subsequent work.

Analysis: histories, not repeated requests, are units for inference. Report
counts by unique history and repeat; do not rank models as certified based
on 12 authored scenarios or compute naive confidence intervals treating
108 dependent requests as independent. Record model routing and failed
requests. No promotion or deployment decision from a synthetic passing
score; review all unsafe outputs and compare against independent holdouts.

## Execution and reproducibility

From repository root (Python 3.11+):
```powershell
python -m pytest -q tests/test_freeai_experiment07.py
python experiments/research-agent/freeai_lab/experiment07.py --output freeai07-plan.json
```
This default generates a reproducible plan and no API requests.

Once the old token has been revoked and replacement obtained, the founder
may enter it at the runner's hidden prompt. The following is the limited
36-request pilot; run only after reviewing provider synthetic-data and
cost terms. The runner refuses if MATRICMATH_LLM_OFF is set.

```powershell
python experiments/research-agent/freeai_lab/experiment07.py --output freeai07-pilot.json --repeats 1 --live --prompt-key --acknowledge-provider-data-and-cost
```

Omit `--repeats 1` for the 108-request plan after pilot review. Each run
refuses to overwrite existing outputs. A trial JSONL journal stores each
finished request before moving on. No secret, request headers or error body
are recorded. This does not guarantee the provider never charges or retains
data. No live key verified, no live calls executed in this checkpoint.

## Offline implementation evidence

37 executable tests passed: balanced plan, oracle isolation, strict scoring,
evidence and unsafe-claim rejection, returned-name routing attribution,
malformed/empty/truncated response handling, missing cost/usage, redaction,
transport error, no network by default, hard-off and consent guards, and
positive-cost stop. 12 synthetic cases; 108 planned; 0 actual model calls.
Latest-answer-only pattern comparator: 2/12 (authored case check, not LLM
or production performance).

Case SHA-256: 38ed724c020ca705c9527bdd69199b80c207bfce4583986c3b998980ed39889b
System prompt SHA-256: 6f5359637cf1297ffee5f808feb8d23f9363531b036a377266f0b38525eb846a
Randomization seed: 20261221.

No production code, source exam paper, marking scheme, learner outcome,
variant pool, statistical inference policy or release authorization
modified. No educational-effectiveness claim, no provider production
approval. Full CI and independent review remain pending.

Combined regression with the existing entitlement and non-LLM isolation
tests: 46 passed (37 new research tests + 9 existing LLM tests), hard off.
The offline plan regenerated byte-identically. Separate branch CI runs only
this research protocol and does not modify the critical delivery workflow.
