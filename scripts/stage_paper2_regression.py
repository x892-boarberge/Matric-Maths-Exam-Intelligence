"""Independently verify, enrich and rank ten 2024 Paper 2 regression candidates.

No runtime activation or signature generation. Retain the original pool in
Git, use exact decimal/rational verification and actual learner-facing assessment.
"""
from __future__ import annotations

import argparse
from copy import deepcopy
from fractions import Fraction
from hashlib import sha256
import json
import os
from pathlib import Path
from types import SimpleNamespace

from scripts.stage_ten_variant_selections import rank_diverse
from src.tutor.statistical_work_evidence import coefficients, MID
from src.tutor.variant_assessment import assess_variant
from src.tutor.variant_pool_identity import validate_variant_identity
from src.tutor.intervention_selector import select_intervention_with_source
from src.tutor.teaching_objectives import find_for

ROOT=Path(__file__).resolve().parents[1]
QID="2024_P2_Q1.1"
SOURCE=ROOT/"data/processed/tutor/variant_pools"/f"{QID}_pool.json"
OUT=ROOT/"reports/critical-remediation/paper2-candidates"
SKILL="stats.regression.equation"

def verify_item(item):
    if validate_variant_identity(item,year=2024,paper="P2",subquestion="1.1",skill_id=SKILL):
        raise ValueError("invalid source identity")
    p=item["parameters"]
    x,y=([Fraction(str(t)) for t in p[key]] for key in ("x_values","y_values"))
    n=len(x)
    if n<3 or len(y)!=n:
        raise ValueError("invalid paired data")
    xbar,ybar=sum(x)/n,sum(y)/n
    ssx=sum((v-xbar)**2 for v in x)
    b=sum((u-xbar)*(v-ybar) for u,v in zip(x,y))/ssx
    a=ybar-b*xbar
    memo=coefficients(item["expected_answer"])
    if not memo or (a,b)!=tuple(map(Fraction,memo)) or a==b:
        raise ValueError("incorrect stored memo or degenerate coefficients")
    # Demonstration is checked against independently computed coefficients.
    expected=item["expected_answer"]
    a_text,b_text=f"{float(a):.2f}",f"{float(b):.2f}"
    sa,sb=f"{float(b):.2f}",f"{float(a):.2f}"
    wrong_equation=f"y_hat={sa} {'+' if a>=0 else '-'} {abs(float(a)):.2f}x"
    sxy=sum((u-xbar)*(v-ybar) for u,v in zip(x,y))
    alt=[f"mean x={xbar}",f"mean y={ybar}",
         f"b=Sxy/Sxx={sxy}/{ssx}={b_text}",f"b={b_text}",
         f"a=mean y-b(mean x)={ybar}-({b})({xbar})={a_text}",f"a={a_text}",expected]
    bad=[f"a={sa}",f"b={sb}",wrong_equation]
    item=deepcopy(item)
    item["alternative_working"]=alt
    item["misconception_examples"]=[{"expected_misconception_id":MID,"working":bad,
                                      "provenance":"synthetic coefficient interchange; independently verified"}]
    problem=SimpleNamespace(problem_id=QID,skill_id=SKILL)
    runs=[("demonstration",item["demonstration"].splitlines()),("alternative",alt),
          ("coefficient_swap",bad),("correct_final_only",[expected]),
          ("wrong_final_only",[wrong_equation]),("ambiguous",["I am not sure."])]
    for name,lines in runs:
        result=assess_variant(problem,item,lines)
        if name in {"demonstration","alternative"}:
            assert result.method_complete and not result.diagnosis.misconception_id, (item["variant_id"],name,result)
        elif name=="coefficient_swap":
            assert result.diagnosis.misconception_id==MID and result.marking["awarded_marks"]<result.marking["total_marks"], (item["variant_id"],name,result)
            selection,provenance=select_intervention_with_source(result.diagnosis)
            assert provenance=="csv" and selection.n08_intervention_id and find_for(MID,QID)
        elif name=="correct_final_only":
            assert result.answer_correct or result.method_complete, (item["variant_id"],name,result)
            assert not result.diagnosis.misconception_id
        else:
            assert not result.may_return_to_anchor and not result.diagnosis.misconception_id, (item["variant_id"],name,result)
    return item

def stage():
    raw=SOURCE.read_bytes()
    source=json.loads(raw.decode("utf-8-sig"))
    items=[verify_item(x) for x in source["variants"]]
    by_id={x["variant_id"]:{QID:x} for x in items}
    chosen=rank_diverse(by_id)
    approved_candidate={**source,"activation_status":"UNSIGNED_REVIEW_ONLY",
                        "variants":[by_id[i][QID] for i in chosen]}
    payload=(json.dumps(approved_candidate,indent=2,ensure_ascii=False)+"\n").encode()
    packet={"question_id":QID,"source_sha256":sha256(raw).hexdigest(),"candidate_sha256":sha256(payload).hexdigest(),
            "source_count":len(items),"candidate_count":len(chosen),"retained":chosen,
            "excluded":[x for x in sorted(by_id) if x not in chosen],
            "native_behavioral_scenarios":6*len(items),"candidate_behavioral_scenarios":6*len(chosen),
            "status":"UNSIGNED_REVIEW_ONLY","production_authorized":False}
    return payload,packet

if __name__=="__main__":
    os.environ["MATRICMATH_LLM_OFF"]="1"
    os.environ["USE_LLM_FALLBACK"]="false"
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--output",type=Path,default=OUT)
    args=parser.parse_args()
    payload,packet=stage()
    args.output.mkdir(parents=True,exist_ok=True)
    (args.output/f"{QID}_pool.json").write_bytes(payload)
    (args.output/"review_packet.json").write_text(json.dumps(packet,indent=2)+"\n",encoding="utf-8")
    print(json.dumps(packet,indent=2))
