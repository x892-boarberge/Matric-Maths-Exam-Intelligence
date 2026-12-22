# V7 classroom interaction repair

Founder feedback: on 2025 P1 Q1.1.1 the typed notebook comment "my teacher said i should transporse it" returned generic equality advice despite the two correct roots being visible. The Q1.1.2 practice variant with -38x displayed a bare calculation list and a zero-product introduction instead of the quadratic-formula method.

## Changes

- Exact-question authored playbooks and teaching objectives feed the V7 teacher. A read-only inventory of the 200 indexed 2024/2025 question items found 182 original authored playbooks, including 30 older P2 skill labels reconciled with explicit question identity and skill-family compatibility. The 18 missing authored playbooks have bounded skill/rubric method cues, not fabricated DBE evidence. This is an inventory check, not complete pedagogical validation of all papers.
- The active item, including a variant, supplies its own mathematical values, demonstration and rubric. Qualitative playbook risks may transfer; historical numerical answers may not.
- The two screenshot quadratic forms have independent native teaching explanations: signed transposition, zero-product isolation where appropriate, coefficients, symbolic formula, discriminant, precision and common mistakes. Progressive walkthrough shows individual steps and retains the original answer-book demonstration. Actual rubric criteria and documented diagnostic evidence are separated from learner-specific observed errors.
- Both notebook comment entry points send the active line and supplied working. A native response arrives first, optional external-model advice runs separately without blocking the notebook. Per-line conversation is retained, stale responses ignored and comments preserved on request failure. The three teaching modes retain their identities.
- Task-specific necessary relevance checks for the reported quadratic cases withhold wrong or generic model responses; these are not a universal mathematics verifier. The synthetic live test counts actual model replies, not native fallback, and adds two probes for the founder's transposition and formula questions.
- Corrected an obsolete presentation catalogue test expectation (40 to the already implemented 70 supported rules, total catalogue 210). No additional presentation predicates implemented in this change.
- No marking algorithms, authorized variant data, signatures, production trust policy, or approved V7/keyboard reference files changed.

## Verification

Local command (source snapshot corresponding to the implementation plus these changes):

```bash
PYTHONPATH=.:src:../../pytest-deps python -m pytest -q tests/test_v7_application.py tests/test_founder_live_llm_acceptance.py tests/test_presentation_batch2_integration.py tests/test_llm_whole_app_integration.py --tb=short
```

Result: **70 passed, 1 third-party pytest deprecation warning in 44.50s**. Node syntax check on docs/v7/application.js passed. The browser journey for progressive teaching, delayed mock provider and continuing inline conversation is included but local browser launch was unavailable (Chromium binary absent). GitHub browser and critical-delivery workflows must verify the exact committed revision.

External LLM tests here use mocked transport. Live provider quality, availability and pricing are not verified. Run the ten synthetic founder preflight probes with a new key entered at the hidden terminal prompt; no real student data should be sent. Review actual responses and route results, not only pass counts.

## Governance

Founder-only candidate rehearsal. Previous protected regression was 4 failed, 1412 passed, 24 xfailed; the outdated catalogue count was one of those failures. No claim of remaining authorization gate clearance, overall product regression clearance, universal diagnostic accuracy or production readiness. No public merge or deployment authorized.
