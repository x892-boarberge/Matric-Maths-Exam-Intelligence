"""Research-only model suggestions on bounded synthetic aggregate summaries.

Native estimators, evidence classifications, effect sizes, CIs and governance
decisions remain authoritative. This adapter can only suggest follow-up checks.
"""
import json
from . import llm_config
from .llm_transport import post as _post

CHECKS=frozenset({"CHECK_PARTICIPATION","CHECK_SELECTION_BIAS","RUN_MISSINGNESS_SENSITIVITY",
                  "CHECK_MEASUREMENT_ERROR","CHECK_SPILLOVER","CHECK_SCHOOL_WEIGHTING",
                  "CHECK_POWER","CHECK_RETENTION","REVIEW_EVIDENCE_CLASSIFICATION",
                  "PREREGISTER_HOLDOUT","CHECK_RANDOMIZATION"})
CLASSIFICATIONS=frozenset({"credible_under_stated_assumptions","fragile","insufficient","not_assessable"})
SCENARIOS=frozenset({"complete","random_missing","prior_dependent_missing","outcome_dependent_missing","other_synthetic"})


def suggest_checks(*, scenario, evidence_classification, n_schools, n_observed, n_eligible):
    """Read-only, restricted aggregate inputs. No learner rows or text."""
    if scenario not in SCENARIOS or evidence_classification not in CLASSIFICATIONS:
        raise ValueError("unknown synthetic research classification")
    counts=(n_schools,n_observed,n_eligible)
    if any(type(n) is not int or not 0 <= n <= 10_000_000 for n in counts) or n_observed>n_eligible:
        raise ValueError("invalid counts")
    if not llm_config.can_send("research"):
        return None
    summary={"synthetic":True,"scenario":scenario,"native_classification":evidence_classification,
             "n_schools":n_schools,"n_observed":n_observed,"n_eligible":n_eligible}
    payload={"model":llm_config.get_model("research"),"max_tokens":160,"temperature":0,
             "messages":[{"role":"system","content":
                          "Suggest up to three follow-up checks for this synthetic study. Do not infer effects, "
                          "modify the native evidence classification, compute effect sizes or make causal claims. "
                          "Return only JSON with key checks, an array from: "+", ".join(sorted(CHECKS))},
                         {"role":"user","content":json.dumps(summary)}]}
    try:
        reply=_post(llm_config.get_url(),llm_config.get_key(),payload,llm_config.get_timeout("research"),task="research")
        value=json.loads(reply["choices"][0]["message"]["content"])
        if not isinstance(value,dict) or set(value)!={"checks"} or not isinstance(value["checks"],list):
            return None
        checks=value["checks"]
        if not 1<=len(checks)<=3 or any(not isinstance(x,str) or x not in CHECKS for x in checks) or len(set(checks))!=len(checks):
            return None
        return {"checks":checks,"source":"llm_research_hypotheses","native_classification":evidence_classification,
                "requested_model":payload["model"],"returned_model":reply.get("model"),
                "effect_claim_authorized":False,"production_approved":False}
    except (ValueError,OSError,KeyError,TypeError,IndexError,AttributeError):
        return None
