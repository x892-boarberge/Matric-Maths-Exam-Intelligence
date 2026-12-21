# MethodMarker LLM entitlement and non-LLM verification

Standard/free learners: configure existing low-cost OpenAI-compatible provider or DeepSeek, subject to actual provider availability and pricing. Paid subscribers: configure OpenAI separately. No provider pricing guarantee is made. Do not expose credentials to browser users or commit credentials. Server must establish subscription entitlement from authenticated billing data before calling `provider_scope("premium")`. Default scope is standard/free; client payload cannot itself be trusted as premium entitlement.

Environment variables (set secrets in deployment environment):
- MATRICMATH_LLM_FREE_URL, MATRICMATH_LLM_FREE_KEY, MATRICMATH_LLM_FREE_MODEL
- MATRICMATH_LLM_PREMIUM_URL, MATRICMATH_LLM_PREMIUM_KEY, MATRICMATH_LLM_PREMIUM_MODEL
- MATRICMATH_LLM_OFF=1 for research/non-LLM baseline
- USE_LLM_FALLBACK=false as second baseline diagnosis setting
- Tier TIMEOUT, optional; bounds 0.5 to 30 seconds.

Legacy MATRICMATH_LLM_URL/KEY/MODEL only applies to free/default scope. Missing premium configuration fails closed. All configured remote URLs require HTTPS; loopback HTTP for local models only. LLM suggestions must be allowlisted registered IDs with verbatim working evidence; even valid suggestions are unverified and cannot change mathematical marks, misconception attribution or mastery. Phrasing and conversation remain advisory. No network credentials or live production-provider test available in this environment.

FPE-001 verification:
1. Config check: set hard off, validate all tier configuration returns disabled.
2. Code path and outbound network check: test invokes deterministic diagnosis, phraser, conversational caller, classroom teacher, diagnostic API and cached meta response with network transport denied; asserts zero outbound transport calls and no diagnostic fallback call from deterministic decision. LLM cache is not consulted when disabled.
3. Prior to actual founder evaluation, run the test and repeat a network-denied smoke in the real deployed process. Configuration + mocked network denial verifies code, not real production network telemetry.
