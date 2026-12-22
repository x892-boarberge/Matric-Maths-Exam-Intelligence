"""Live synthetic acceptance through actual MethodMarker adapters.

No actual learner data, no database writes, no transcript of the secret.
Network success and application acceptance are distinct from educational quality.
Run locally with python scripts/verify_founder_llm.py.
"""
from __future__ import annotations
from dataclasses import asdict, is_dataclass
import argparse
import getpass
import json
import logging
import os
import re
from pathlib import Path
import sys
from types import SimpleNamespace

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))

class RouteCapture(logging.Handler):
    def __init__(self):
        super().__init__()
        self.messages=[]
    def emit(self, record):
        self.messages.append(record.getMessage())

def cases():
    from tutor import llm_coach, llm_diagnoser, research_llm, v7_application, learner_feedback
    anchor=SimpleNamespace(skill_id="algebra.quadratic", topic="ALG",
                           prompt="Solve for x: (x+5)(x-2)=0.", expected_answer="x=-5 or x=2")
    for mode in v7_application.MODES:
        yield (mode, "classroom", "free", lambda m=mode: v7_application.lesson_reply(
            anchor,m,[{"role":"user","content":"I want to start with the zero-product rule. Why does that rule apply?"}]),
            "Explains zero-product rule, respects teaching method, does not reveal both roots.")
    yield ("notebook_comment","inline","free",lambda: v7_application.lesson_reply(
        anchor,"interactive_hybrid",[{"role":"user","content":"Why is it not plus five?"}],
        notebook={"line":2,"latex":"x=5","working":["x+5=0","x=5"],"comment":"Why is it not plus five?"}),
        "Identifies sign/isolation error on line 2, does not ask for already supplied work, does not contradict native correction.")
    yield ("unconventional_method","alternative","free",lambda: llm_coach.inline_advice(
        "Could I use completing the square instead of factoring?",skill_id=anchor.skill_id,
        intent="alternative_method",working=["x^2+3x-10=0"],item_prompt=anchor.prompt),
        "Recognizes legitimate alternative, explains starting principle without solving or certifying marks.")
    yield ("diagnostic_suggestion","diagnosis","free",lambda: llm_diagnoser.diagnose_unknown(
        anchor.skill_id,"x+5=0\nx=5",anchor.expected_answer,prompt=anchor.prompt,learner_lines=["x+5=0","x=5"]),
        "Registered ID must correspond to the sign error, quoted evidence must be verbatim; no new authoritative diagnosis.")
    yield ("submission_diagnosis","diagnosis","free",lambda: learner_feedback.diagnosis_advisory(
        anchor.prompt,anchor.expected_answer,["x+5=0","x=5"],
        learner_feedback.root_feedback(anchor.prompt,anchor.expected_answer,["x+5=0","x=5"])),
        "Identifies exact line 2 x=5, explains subtraction of 5, corrects to x=-5; no marks or invented misconceptions.")
    yield ("research_checks","research","research",lambda: research_llm.suggest_checks(
        scenario="outcome_dependent_missing",evidence_classification="fragile",n_schools=8,n_observed=80,n_eligible=160),
        "Suggests participation, selection or sensitivity checks; does not infer an effect or upgrade fragile evidence.")

def correctness_checks(case,response):
    """Necessary checks on fixed truth; not a substitute for human review."""
    if not response:
        return {"response_present":False}
    if case=="diagnostic_suggestion":
        return {"registered_sign_pattern":response.get("misconception_id")=="M_ALG_SIGN_FLIP_FACTOR",
                "exact_evidence":response.get("evidence")=="x=5"}
    if case=="submission_diagnosis":
        text=(response.get("explanation","")+" "+response.get("next_step","")).replace("−","-")
        return {"exact_line":response.get("line")==2 and response.get("quote")=="x=5",
                "correct_negative_root":bool(re.search(r"x\s*=\s*-\s*5\b|negative five|minus five",text,re.I)),
                "advisory_only":response.get("mathematical_authority") is False}
    if case=="research_checks":
        return {"participation_or_sensitivity":bool(set(response.get("checks",[])) &
                    {"CHECK_PARTICIPATION","CHECK_SELECTION_BIAS","RUN_MISSINGNESS_SENSITIVITY"}),
                "native_classification_unchanged":response.get("native_classification")=="fragile",
                "no_effect_claim":response.get("effect_claim_authorized") is False}
    # Textual explanations require mathematical and pedagogical human review.
    return {"response_present":True}

def evaluate():
    from tutor import llm_config as cfg
    capture=RouteCapture()
    logger=logging.getLogger("methodmarker.llm")
    original=logger.level
    logger.setLevel(logging.INFO)
    logger.addHandler(capture)
    results=[]
    try:
        for case,task,tier,call,criterion in cases():
            before=len(capture.messages)
            with cfg.input_scope("synthetic"),cfg.provider_scope(tier):
                requested=cfg.get_model(task)
                response=call()
            route=capture.messages[before:]
            if is_dataclass(response):
                response=asdict(response)
            accepted=bool(response) and (not isinstance(response,dict) or response.get("source")!="native_fallback")
            transport_ok=any(" status=ok " in message for message in route)
            checks=correctness_checks(case,response)
            results.append({"case":case,"task":task,"requested_model":requested,
                            "route_metadata":route,"application_accepted":bool(accepted and transport_ok),
                            "response":response,"review_criterion":criterion,"necessary_checks":checks,
                            "necessary_checks_passed":all(checks.values()),
                            "educational_quality":"not_yet_human_reviewed"})
            print(f"{case}: {'accepted' if accepted and transport_ok else 'fallback/abstained'}",flush=True)
    finally:
        logger.removeHandler(capture)
        logger.setLevel(original)
    return {"scope":"fixed synthetic cases; no real learner records",
            "cases":results,"accepted":sum(r["application_accepted"] for r in results),
            "necessary_checks_passed":sum(r["application_accepted"] and r["necessary_checks_passed"] for r in results),
            "total":len(results),"live_quality_verified":False,"production_approved":False}

def write_report(report, output, secrets):
    serialized=json.dumps(report,indent=2,ensure_ascii=False)
    if any(secret and secret in serialized for secret in secrets):
        raise ValueError("credential found in results; refusing to write")
    output.parent.mkdir(parents=True,exist_ok=True)
    output.write_text(serialized+"\n",encoding="utf-8")
    print(f"{report['accepted']}/{report['total']} application-accepted. Review exact responses in {output}.")
    print(f"{report['necessary_checks_passed']}/{report['total']} passed necessary checks. Human review remains required.")

def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--output",type=Path,default=ROOT/"results/founder-live-llm.json")
    a=parser.parse_args()
    if os.getenv("MATRICMATH_LLM_OFF","").strip().lower() in {"1","true","yes"}:
        parser.error("LLM hard-off set; refusing to override")
    print("Eight synthetic calls only. FreeAI pricing/availability may change. No learner data is sent.")
    if not sys.stdin.isatty():
        parser.error("interactive terminal required for hidden API token")
    key=getpass.getpass("Replacement FreeAI token (hidden, process only): ").strip()
    if not key:
        parser.error("token required")
    # Do not inherit model, endpoint, budget, or data-provenance overrides.
    for name in list(os.environ):
        if name.startswith("MATRICMATH_LLM_"):
            os.environ.pop(name)
    for tier,budget in (("FREE","7"),("RESEARCH","1")):
        prefix=f"MATRICMATH_LLM_{tier}_"
        os.environ.update({prefix+"PROVIDER":"freeai", prefix+"KEY":key, prefix+"MAX_CALLS":budget})
    try:
        report=evaluate()
        write_report(report,a.output,[key])
        print("Transport acceptance is not educational quality certification.")
        return 0 if report["accepted"]==report["necessary_checks_passed"]==report["total"] else 1
    finally:
        for tier in ("FREE","RESEARCH"):
            os.environ.pop(f"MATRICMATH_LLM_{tier}_KEY",None)

if __name__=="__main__":
    raise SystemExit(main())
