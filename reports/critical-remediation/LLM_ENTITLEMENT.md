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

## Preferred configuration
The founder prefers DeepSeek for the standard/free-to-learner tier and OpenAI for paid subscriptions. DeepSeek API usage is not free: its official published pricing bills input/output tokens, so a paid API must not be silently enabled without a spending budget. Keep the standard provider configurable to reuse existing free-tier credentials where available. Example (configure secrets separately):
```
MATRICMATH_LLM_FREE_URL=https://api.deepseek.com/chat/completions
MATRICMATH_LLM_FREE_MODEL=deepseek-flash
MATRICMATH_LLM_PREMIUM_URL=https://api.openai.com/v1/chat/completions
MATRICMATH_LLM_PREMIUM_MODEL=gpt-4o-mini
```
The standard provider-specific payload disables DeepSeek's default thinking mode for bounded advisory replies. A different configured provider receives the existing compatible request without this option. No live keys, subscription/billing integration or provider-quality verification were available here.
Official references checked 2026-12-21: https://api-docs.deepseek.com/quick_start/pricing/ and https://api-docs.deepseek.com/guides/thinking_mode/.
