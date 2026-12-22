# Founder rehearsal and statistical research workspace

Research / local preview only. No production merge or public deployment authorized.

From the latest `research/mm-critical-delivery` checkout, using the project's installed virtual environment:

```powershell
python scripts/run_founder_preview.py
```

Open **http://127.0.0.1:8765/founder** if the browser does not open automatically. The launcher initializes a fresh **founder_test_offline.db** only if absent, uses the central migration contract, and refuses missing migration prerequisites rather than altering existing stores. Test submissions are persisted in the isolated database. The 10-item checklist is stored in the browser; export JSON after a rehearsal. Historical paper selection goes through exact unique question IDs (24 currently indexed papers; future papers discovered from the memo corpus); the original exam PDF is available for abbreviated prompts/diagrams. The preview shows recorded variant status, not permission. The founder may select a historical anchor or a retained, independently runtime-authorized formative variant. For an approved larger pool, the founder view exposes exactly the ten pre-audited retained IDs only if the current source SHA matches the selection manifest. If it cannot prove the selection, the variant list is empty. It never serves staged or unapproved pool bytes. Selection and submission both resolve current authorization. Variant work uses the native variant assessment, presentation and N08 diagnosis, and records a founder-only audit event in the isolated database, not a mastery-eligible attempt. This is not physical release activation or deletion of the other twenty variants.

## Baseline and optional provider rehearsal

Run the offline baseline first. It forces `MATRICMATH_LLM_OFF=1` and `USE_LLM_FALLBACK=false`. The local status endpoint reports the hard-off configuration. The behavioural test supplies dummy configured tokens and traps coaching/research transport, observing zero calls in baseline mode. The existing LLM-disabled suite also exercises the broader runtime. This is code/configuration evidence, not a live packet capture on the founder's PC.

Stop the baseline server (Ctrl+C), then, for synthetic inputs only:

```powershell
# Beam/Glyph/Nemotron per task, separate synthetic research key:
python scripts/run_founder_preview.py --llm --research-llm
# Optional premium OpenAI rehearsal (billed):
python scripts/run_founder_preview.py --llm --premium --accept-billed-provider
# Optional DeepSeek rehearsal (billed):
python scripts/run_founder_preview.py --llm --provider deepseek --accept-billed-provider
```

Tokens are prompted without echo and kept only in process environment. No real API calls were made in local verification; provider connectivity, charges, latency and response quality remain unverified. Use a replacement for any token previously exposed. No learner identifiers or actual learner work may be sent in this synthetic rehearsal. Separate SQLite stores and browser checklist keys distinguish baseline and provider modes. Server-side tier cannot be selected by a browser request. Same-origin loopback checks and session-ID validation protect against cross-origin posts and stale question submissions.

## Research evidence

Nine studies are indexed with pinned reports in the founder workspace: MM-IE-01, 02, 03A, 03B and 04A plus SIRV-03B MP01, JOINT01, CAL01 and ROBUST01. Original research source, tests, protocols, reports and raw result archive are incorporated byte-identically from `bcf9fe5e3be588b5d75dac529eed97a032963a90`. GitHub reported a merge conflict; the merged research tree retains all 144 additive research paths and preserves the implementation branch versions of protected source/test/line-ending files. The merge has both parents and is confined to the delivery research branch. The native classifications remain authoritative; the synthetic research assistant accepts only bounded aggregate counts/scenario/classification and returns optional predefined checks, never an effect estimate or approval.

- Reran selected original and additive research tests locally: **113 passed**, one third-party pytest deprecation warning.
- Founder/LLM/HTTP/secret-scan/FreeAI tests: **88 passed**, same warning, including an actual historical Q1.1.1 correct submission and persisted attempt, separate DB, exact question routing, stale-session rejection, original Q7.2 paper, hard-off no-transport and research gating. Real authorized Q3.2 variant misconception and valid alternative working pass with idempotent audit persistence; authorization loss rejects submission. **1,166 protected output fixtures identical** to the archived B1 baseline (31 answer matching, 1,097 marking, 38 diagnosis).
- Both embedded JavaScript files passed Node syntax checking. The launcher smoke test served the HTML and status through loopback HTTP from an isolated DB. Browser rendering and founder interaction are still to be tested by the founder.
- Dedicated CI research job now runs at the delivery commit rather than at a historical implementation revision. Product regression and protected variant authorization remain independent failing gates until cleared. No statistical method or efficacy claim has been approved for real learners.

A single founder rehearsal cannot establish independent inter-rater agreement, population calibration, intervention impact or mastery threshold validity. MM-IE-04B requires independently rated historical working examples before measurement-based effectiveness inference. Real learner evidence and privacy/billing/authentication review remain future work.

## Expanded V7 live verification and statistics candidates

From the new delivery revision, run:

```powershell
python scripts/run_founder_preview.py --v7 --review-candidates --llm --verify-llm
```

This prompts for a replacement FreeAI token without echo, performs ten fixed
synthetic probes (three teaching modes, inline notebook, exact quadratic transposition,
coefficient/formula follow-up, unconventional method,
registered misconception suggestion, learner-facing diagnosis, research
follow-up), and then opens V7. Add `--research-llm` if you want a separate
research token and ongoing synthetic research calls. Without that flag, the
FreeAI token is used for the one research preflight only, and this temporary
research configuration is removed before launch. A failed provider call falls
back to native behaviour; review route status and the necessary checks in
`results/founder-live-llm.json`. This ignored report contains synthetic
responses, not credentials. Read every response against its review criterion;
transport success and necessary checks are not live educational certification.
FreeAI availability and reported zero cost are not guaranteed.

The isolated candidate flag also permits exact, hash-checked ten-item subsets
of 2024 P2 Q1.2–1.6, in addition to the preceding Q1.1 and Q3.3 candidates.
All 150 original Q1.2–1.6 items were independently recalculated, and 600
native correct-form/wrong-answer/ambiguous controls passed. The new subsets
do not have complete explicit misconception-positive and intervention
validation, nor trusted signatures; they are founder synthetic rehearsal only.
