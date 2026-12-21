# Whole-application LLM integration — code gate verified locally

## Founder-approved route design

| Task | FreeAI standard tier | Premium | Authority |
|---|---|---|---|
| Conversation, classroom, inline learner questions, phrasing and meta | Beam Contributor | configured OpenAI model | Coaching only |
| Diagnostic hypothesis when native detector abstains | Glyph Cluster | configured OpenAI model | Unverified; no confirmed ID, marks or mastery |
| Unconventional or alternative method discussion | Nemotron 3.5 Lightning | configured OpenAI model | Native verification mandatory |
| Synthetic research follow-up checks | isolated research Glyph route | separate research configuration | Hypotheses/checks only |
| FreeAI MM-FreeAI-07 research | all three predeclared candidates | not required | Synthetic evaluation, no claims |

The provider choice is explicit: FreeAI for standard/free-to-learner service,
DeepSeek as an optional billed provider only after explicit cost opt-in,
OpenAI for premium. Never automatically fall back from premium to free or
from free to premium. Named endpoint overrides must match exactly; model IDs
for FreeAI are restricted to the three shortlisted candidates. Operational
FreeAI substitutes are rejected (native fallback) rather than silently
credited to the requested specialization. Research trials retain returned
labels, including substitutions, for evaluation. Model quality and live
provider identity have not been independently established.

## Where integrated

- Native tutor engine: derived-only phrasing and meta response, native
  mathematical hint preserved verbatim; model cannot replace memo marking.
- Unknown diagnosis: existing allowlisted, quoted-evidence advisory suggestion
  through Glyph; native error category stays UNKNOWN, no confirmed cause.
- CLI anchor and variant question channels: #, ?, /ask and natural questions;
  use validated native playbook first, then advisory model where allowed.
  Variant asks use variant prompt and working, never borrow anchor values as
  the answer. The event is conversation, not a scored attempt.
- Keyboard: explicit Ask Tanaka and Classroom buttons; separate local
  same-origin endpoints, no marks or learner attempts created by coaching.
  Multi-turn classroom is topic-aware and is labeled advisory. Server
  rejects client model/key/tier/identity/synthetic flags. Preview remains
  loopback-only; no authenticated multi-user service or billing backend yet.
- Conversation tools: read-only allowlist, two calls maximum, no record or
  learner-state tools passed to provider, no recursive LLM diagnosis.
- Research: FreeAI experiment bundle now present on integration branch;
  same guard transport handles live requests and retains substitution
  evidence; dry run matches preregistered plan byte for byte. A separate
  synthetic aggregate research adapter can suggest predefined follow-up
  checks but cannot change a native statistical classification or make
  effectiveness claims. No raw learner data is accepted by that adapter.
- All application network calls use a bounded common transport (no redirects,
  no retries, no provider error payload or secret printed); metadata logs
  requested and returned labels, status and latency. Hard-off applies to
  runtime and lab network paths, including cached meta responses. Per-tier
  process budget defaults to 200 calls; FreeAI positive reported cost or
  auth/quota/rate-limit errors block subsequent calls in that tier. A provider
  may still charge for an attempted call; configure actual provider/project
  spend limits before deployment. This is not a user-level billing system.

## Credentials / privacy

Initial scan of 2,709 accessible text files and final broader scan of 3,674 UTF-8 text files (936 binary/large files skipped) found zero matching high-entropy
credential patterns; relevant environment-variable presence check found no
credentials configured in the execution environment. This heuristic scan
cannot prove an unknown exact secret is absent, nor inspect all historical
commits, chats, archives, backups or remote systems. Removed the historical
debug script that printed a key prefix. No real credential was read, stored,
printed or submitted. An exposed token should still be rotated; local
redaction cannot invalidate it or erase earlier chat messages.

```powershell
# In the local repository (the OLD token is entered at a hidden prompt):
python scripts/check_llm_secrets.py --exact --redact
git diff --stat
# Founder-only synthetic rehearsal; replacement token prompted without echo.
python scripts/run_llm_preview.py --mode keyboard --provider freeai --accept-synthetic-only
# Separate synthetic CLI/research rehearsal, same session-only prompt:
python scripts/run_llm_preview.py --mode cli --provider freeai --accept-synthetic-only
python scripts/run_llm_preview.py --mode research --provider freeai --accept-synthetic-only
```

The launcher restores environment variables on exit and never writes the
token to an env file. In deployment use server secret storage, separate
MATRICMATH_LLM_FREE_KEY, MATRICMATH_LLM_PREMIUM_KEY and
MATRICMATH_LLM_RESEARCH_KEY, configure named providers/model policy using
.env.example as documentation. For free-tier DeepSeek explicitly permit a
billed provider only after owner budget approval. Do not use global
OPENAI_API_KEY as implicit premium fallback. The free tier may use a
dedicated FREEAI_API_KEY on its exact endpoint, never a custom URL.

Providers may retain or use prompts for training (see public provider
documentation in recovered lab report). Raw learner questions/history/
working are denied by default. A trusted server must classify input as
synthetic or establish approved learner-data scope **and** operator
approval of the selected tier's data flow after privacy/consent review.
Client requests cannot toggle this permission. Derived native phrasing/
meta sends no raw learner response, learner ID, prompt or individual
history. The current preview supports synthetic rehearsals only; it
cannot establish production consent or paid subscription entitlement.
OpenAI pricing, FreeAI availability, and privacy/serving terms require
operational review before enabling real learner traffic.

## Verification

- 105 passing local tests (existing entitlement/LLM isolation, whole-app
  routing, secret scan, research runner, meta renderer, tutor engine,
  HTTP/keyboard assessment and tools). New tests mock provider transport;
  no actual API key or request, no model quality score.
- Authorized variant audit: 90 pools, 2,680 variants, 16,440 scenarios,
  3,040 positive detections, 0 failures and no coverage gaps.
- 1,166 protected outputs identical: 1,097 marking, 31 answer matching,
  38 diagnosis. New keyboard inline script syntax checked using node.
- Reproduced 108-request FreeAI experiment offline plan byte-identically.
  0 requests attempted; live pilot remains outstanding.
- Same-commit GitHub critical-delivery workflow includes new focused
  integration and experiment tests. Do not treat mocked checks as evidence
  of real provider reliability, privacy approval, actual student benefit,
  model routing identity, production entitlement or spend controls.

**Integration code implemented and locally verified. Operational LLM gate
requires actual provider test using securely supplied credentials, privacy
approval for real learner data, billing/authenticated entitlement, and
current full regression. Existing candidate variant, content signature and
protected regression blockers are not waived. No master merge or deployment.**
