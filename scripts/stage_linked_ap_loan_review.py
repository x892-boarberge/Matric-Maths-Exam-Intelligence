"""Founder-only linked AP and loan candidates, independently checked."""
from copy import deepcopy
from decimal import Decimal as D, localcontext, ROUND_CEILING, ROUND_HALF_UP
from fractions import Fraction
from math import gcd
from hashlib import sha256
import json
from pathlib import Path
from types import SimpleNamespace
from scripts.stage_examiner_gp_review import step, digest, POOL

ROOT=Path(__file__).resolve().parents[1]
PACKET=ROOT/"reports/critical-remediation/linked_ap_loan_review.json"
AP=("2025_P1_Q2.2.1","2025_P1_Q2.2.2")
LOAN=("2025_P1_Q7.3.1","2025_P1_Q7.3.2")
GRAPHS=tuple("2025_P1_Q"+sub for sub in ("5.1","5.2","5.3.1","5.3.2","5.4","5.5","5.6"))
DESIGNS=((2,42,8),(3,50,10),(4,55,11),(5,48,9),(2,65,12),(3,70,13),(4,75,16),(5,60,14),(3,85,17),(4,95,19))


def ap_item(source,qid,index,d,u,k):
    v=deepcopy(source)
    c=-1; a=d*k+c; last=d*u+c
    total=sum(d*j+c for j in range(k,u+1))
    ca,cb,cc=d,2*c-d,2*total-(u+1)*(d*u+2*c)
    g=gcd(gcd(abs(ca),abs(cb)),abs(cc));ca,cb,cc=ca//g,cb//g,cc//g
    quad=f"{ca}k^2 {cb:+d}k {cc:+d} = 0"
    assert ca*k*k+cb*k+cc==0 and Fraction(-cb,ca)-k<1
    sid=f"2025_P1_Q2_APEF_{index:02d}"
    v.update(variant_id=f"{qid}_APEF_{index:02d}",variant_set_id=sid,
             authoring_provenance="examiner_fingerprint_linked_ap_candidate")
    v["parameters"]=dict(common_difference=d,constant=c,k=k,upper_index=u,sum_start=k,sum_total=total,
                         first_term=a,last_term=last,difference=8*d,quadratic_a=ca,quadratic_b=cb,
                         quadratic_c=cc,quadratic_equation=quad,variant_set_id=sid)
    given=f"Given Σ_(p=k)^({u}) ({d}p - 1) = {total}."
    if qid==AP[0]:
        expected=str(8*d)
        work=[f"T_14 - T_6 = ({d*14} - 1) - ({d*6} - 1)",f"T_14 - T_6 = {8*d}"]
        alt=[f"T_14 - T_6 = {d} x (14-6)",work[1]]
        rubric=[step(1,"Subtract the specified terms",1,[work[0]]),step(2,"Give the difference",1,[expected],True),
                step(1,"Use the common difference",1,[alt[0]],group="B"),step(2,"Give the difference",1,[expected],True,"B")]
        error=[f"d = {d}",f"Therefore answer = {d}"]
        prompt=given+" Calculate T_14 - T_6."
        wrong=[str(8*d+1)]
    else:
        expected=f"k = {k}"
        n=f"n = {u+1} - k"; lastline=f"T_{u} = {last}"
        sub=f"{total} = ({u+1}-k)/2({d}k-1+{last})"
        work=[n,lastline,sub,quad,expected]
        # Alternative prefix sum method; unknown k is symbolic until solved.
        full=sum(d*j+c for j in range(1,u+1)); pre=full-total
        alt=[f"S_{u} = {full}",f"S_(k-1) = {full} - {total} = {pre}",
             f"{pre} = (k-1)/2[2({d-1})+({d})(k-2)]",quad,expected]
        rubric=[step(i+1,desc,1,[line],i==4) for i,(desc,line) in enumerate(zip(
            ["Count inclusive terms","Find last term","Substitute the sum formula","Form the quadratic","Select the valid index"],work))]
        rubric +=[step(i+1,desc,1,[line],i==4,"C") for i,(desc,line) in enumerate(zip(
            ["Find full sum","Subtract the specified sum","Substitute prefix formula","Form the quadratic","Select the valid index"],alt))]
        error=[f"n = {u} - k", "I did not include both endpoints."]
        prompt=given+" Calculate k."
        wrong=[f"k = {k+1}"]
        # Original third route is not carried over with historical constants.
        v.pop("additional_alternative_working",None)
    v.update(variant_question=prompt,expected=expected,expected_answer=expected,
             demonstration="\n".join(work),alternative_working=alt,step_scheme=rubric)
    v["misconception_examples"][0]["working"]=error
    return v,wrong


def loan_math(v):
    p=v["parameters"]
    with localcontext() as ctx:
        ctx.prec=65
        i=D(p["annual_rate_bps"])/D(120000)
        P,C,m=D(p["principal"]),D(p["payment"]),p["missed_months"]
        balance=P*(1+i)**m
        n=-(1-balance*i/C).ln()/(1+i).ln()
        full=int(n.to_integral_value(rounding=ROUND_CEILING))
        current=balance
        for _ in range(full-1):
            current=current*(1+i)-C
        final=(current*(1+i)).quantize(D(".01"),rounding=ROUND_HALF_UP)
        assert full==p["full_payments"] and full-1==p["full_payments_before_final"]
        assert m+full==p["total_months"] and final*100==p["final_payment_cents"]
        assert 0<final<=C


def controls(qid,v,wrong):
    from tutor.variant_assessment import assess_variant
    a=SimpleNamespace(problem_id=qid,skill_id=v["skill_id"])
    checks=[("worked",v["demonstration"].splitlines(),lambda r:r.method_complete),
            ("alternative",v["alternative_working"],lambda r:r.method_complete),
            ("wrong",wrong,lambda r:not r.may_return_to_anchor),
            ("ambiguous",["I am unsure."],lambda r:not r.may_return_to_anchor and not r.diagnosis.misconception_id)]
    for e in v["misconception_examples"]:
        checks.append((e["expected_misconception_id"],e["working"],lambda r,e=e:r.diagnosis.misconception_id==e["expected_misconception_id"] and not r.may_return_to_anchor))
    failures=[]
    for name,lines,check in checks:
        result=assess_variant(a,v,lines)
        if not check(result): failures.append([v["variant_id"],name,result.status,result.diagnosis.misconception_id])
    return len(checks),failures


def build():
    manifest=json.loads((ROOT/"reports/critical-remediation/ten_variant_selection_manifest.json").read_text())["selections"]
    rows={}
    from tutor.whole_paper_quality_gate import _validate_variant_package
    from tutor.question_loader import load_year_questions
    from tutor.linked_teaching import graph_spec
    anchors={x.problem_id:x for x in load_year_questions(2025,paper="P1")}
    for qid in AP+LOAN+GRAPHS:
        raw=(POOL/(qid+"_pool.json")).read_bytes()
        source=json.loads(raw)["variants"]
        if qid in AP:
            pairs=[ap_item(source[0],qid,j,*design) for j,design in enumerate(DESIGNS,1)]
        elif qid in LOAN:
            by_id={v["variant_id"]:v for v in source}
            pairs=[]
            # Keep the source Q7.3.1 selected set IDs in both parts.
            ids=manifest[LOAN[0]]["linked_set_ids"]
            by_set={v["variant_set_id"]:v for v in source}
            for sid in ids:
                v=by_set[sid];loan_math(v)
                wrong=[f"{v['parameters']['total_months']+1} months"] if qid==LOAN[0] else ["R0.01"]
                pairs.append((v,wrong))
        else:
            by_set={v["variant_set_id"]:v for v in source}
            pairs=[]
            for sid in manifest[GRAPHS[0]]["linked_set_ids"]:
                v=by_set[sid];assert graph_spec(qid,v)
                report=_validate_variant_package(v,year=2025,paper="P1",subquestion=qid.split("_Q")[1],
                    path_year=2025,path_paper="P1",problem=anchors[qid])
                assert report["mathematics"]["status"]=="VALIDATED" and report["demonstration_status"]=="VALIDATED"
                assert report["marking_status"]=="VALIDATED" and report["tutor_answer_comparator_status"]=="PASS"
                pairs.append((v,["99999"]))
        items=[]; failures=[]; attempted=0
        for v,wrong in pairs:
            count,bad=controls(qid,v,wrong);attempted+=count;failures+=bad;items.append(v)
        rows[qid]=dict(source_sha256=sha256(raw).hexdigest(),candidate_sha256=digest(items),
                       retained=[v["variant_id"] for v in items],linked=[v["variant_set_id"] for v in items],
                       independent_maths_passed=len(items),native_controls_attempted=attempted,
                       native_controls_passed=attempted-len(failures),failures=failures,
                       **({"items":items} if qid in AP else {}))
    return dict(status="UNSIGNED_REVIEW_ONLY",production_authorized=False,pools=rows)


if __name__=="__main__":
    packet=build()
    PACKET.write_text(json.dumps(packet,ensure_ascii=False,separators=(",",":"))+"\n",encoding="utf-8")
    for qid,r in packet["pools"].items():print(qid,r["native_controls_passed"],r["native_controls_attempted"],r["failures"])
