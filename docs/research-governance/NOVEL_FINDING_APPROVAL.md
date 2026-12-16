# Novel Finding Approval Gate — Project Owner Controlled

**Non-negotiable:** A new or uncertain pattern may be investigated and documented by Tanaka, but no agent may *accept*, publicly assert, operationalize, recommend to learners as fact, change a mark scheme, modify a tutoring policy, reweight priorities, or deploy a model on the basis of that pattern without the project owner's specific approval.

**This gate is intentionally stronger than a generic code review.** It also applies to scientifically important interpretations that contradict previous MethodMarker research even when not globally novel. A reviewer can say a claim is plausible without promoting it to verified.

## Workflow
1. **DETECT:** Record a finding and evidence as an internal observation, explicitly marked HYPOTHESIS/NOT_VERIFIED. Do not hide it; research is allowed.
2. **REPRODUCE:** Attempt independent calculation with exact source files, grain, versions, test code and denominator. Seek disconfirming cases; report multiple-testing and data leakage risks.
3. **COMPARE:** Search existing international literature and DBE data where useful. Novel-to-founder is not necessarily novel-to-science. Distinguish true discovery, known result, extraction artifact, and policy idea.
4. **PROPOSE:** Produce `NOVEL_FINDING_PROPOSAL.md` using the template, with an explicit action that would change and before/after examples. Flag provisional findings in dashboards but never treat them as verified.
5. **INDEPENDENT QA:** A different methodologist/QA agent critiques evidence. QA cannot approve implementation on behalf of the project owner.
6. **ASK OWNER:** Seek a recorded decision for this exact finding and implementation scope: REJECT / RESEARCH_MORE / APPROVE_ISOLATED_EXPERIMENT / APPROVE_PRODUCT_CHANGE. Silence, prior agent setup approval, or an agent's confidence do not count.
7. **IMPLEMENT ONLY IN SCOPE:** After authorization, code in an isolated worktree, run scientific and mathematical gates, and request a second explicit approval before any merge into protected content or production if the first approval was only to experiment.
8. **MONITOR:** Record actual consequences and a rollback plan; a previously authorized finding can be superseded by new evidence.

### Mandatory escalation examples
- A new fingerprint suggesting examiners prefer a certain number family => hypothesis, no generator design change without approval.
- A new misconception cluster => no automatic diagnosis label or child-facing lesson change.
- Bayesian posterior suggests a new mastery threshold => no policy/learner recommendation change.
- A report suggests a Probability topic is under-taught => do not claim causality.
- Source/memo conflict or ambiguous probability wording => content-team review; no silent answer overwrite.
- New security vulnerability => agents may preserve evidence and propose mitigation urgently; protecting live learners or active incidents requires established incident procedures, not unreviewed deployment.

## Ownership and limitations of the machine check
`tanaka_extensions/research_governance/quality_gate.py` provides an **offline advisory check** for basic finding/protocol metadata and a matching owner-approval registry. The registry lives outside specialist-owned paths. The checker is not cryptographic authorization: any unrestricted agent with filesystem write access could forge a JSON record. Actual enforcement requires isolated worktrees, protected paths, explicit chat approval, owner-controlled commits/PR review and release gates.

**The setup pack does not create any approval record or declare any novel finding accepted.**
