"""Construct and independently audit ten linked Q2.1 founder rehearsal sets.
Never changes release pools, signs, or grants production authorization.
"""
from copy import deepcopy
from fractions import Fraction
from hashlib import sha256
import json
from pathlib import Path
from types import SimpleNamespace

ROOT = Path(__file__).resolve().parents[1]
POOL = ROOT / "data/processed/tutor/variant_pools"
PACKET = ROOT / "reports/critical-remediation/examiner_gp_review.json"
SOURCES = tuple(f"2025_P1_Q2.1.{i}" for i in (1, 2, 3))
DESIGNS = [(2,m) for m in range(2,7)] + [(3,m) for m in range(2,5)] + [(4,m) for m in range(2,4)]


def digest(items):
    return sha256(json.dumps(items, sort_keys=True, ensure_ascii=False, separators=(",", ":")).encode()).hexdigest()


def step(index, desc, marks, forms, final=False, group="A"):
    return dict(index=index, desc=desc, marks=marks, forms=forms, method_group=group,
                is_final=final, match_mode="keyword")


def make_item(source, qid, i, b, m):
    a, second, third = b**m, -b**(m-1), b**(m-2)
    t, A, B, C = -third, a+third, -third-second, 2*third
    power = m-24
    term, alternate = f"T_25 = (1/{b})^{ -power}", f"T_25 = {b}^({power})"
    summ = Fraction(a*b,b+1)
    sum_text = f"S_inf = {summ}"
    series = f"{a} - {-second} + {third} + ..."
    sid = f"2025_P1_Q2_EF_{i:02d}"
    item = deepcopy(source)
    item.update(variant_id=f"{qid}_EF_{i:02d}",variant_set_id=sid,
                authoring_provenance="examiner_fingerprint_derived_synthetic_candidate")
    item["parameters"] = dict(m=m,t=t,offset_a=A,offset_b=B,offset_c=C,
        first_term=a,second_term=second,third_term=third,ratio_numerator=-1,
        ratio_denominator=b,term_index=25,expected_power=power,term_answer=term,
        sum_numerator=summ.numerator,sum_denominator=summ.denominator,sum_answer=sum_text,series_id=sid)
    n=int(qid[-1])
    ratio=f"(t - {B})/(t + {A}) = (t + {C})/(t - {B})"
    cross=f"(t - {B})^2 = (t + {A})(t + {C})"
    if n==1:
        expected=f"t = {t}"
        prompt=f"Given the infinite geometric series: (t + {A}) + (t - {B}) + (t + {C}) + ... . Show that t = {t}."
        correct=["T2/T1 = T3/T2",ratio,cross,expected]
        alternative=[ratio,cross,expected]
        rubric=[step(1,"Equate consecutive ratios",1,[correct[0],ratio]),step(2,"Cross multiply",1,[cross]),step(3,"Solve for t",1,[expected],True)]
        wrong=[f"t = {t-1}"]
        error=["T2 - T1 = T3 - T2","I equated the common differences."]
    elif n==2:
        expected=term
        prompt=f"For the infinite geometric series {series}, calculate T_25. Write your answer in the form b^x."
        first=f"a = {a}; r = -1/{b}"
        sub=f"T_25 = {a}(-1/{b})^24"
        altstep=f"T_25 = {b}^{m}*{b}^-24"
        correct=[first,"T_n = a r^(n-1)",sub,expected]
        alternative=[altstep, alternate]
        rubric=[step(1,"State a and r",1,[first]),step(2,"Substitute into T_n",1,[sub]),step(3,"Simplify into b^x form",1,[expected,alternate],True),
                step(1,"Substitute and use exponent laws",2,[altstep],group="B"),step(2,"Simplify the power",1,[expected,alternate],True,"B")]
        wrong=[f"T_25 = (1/{b})^{1-power}"]
        error=["T_n=a*r^(n-1)", f"T_25={a}(-1/{b})^25",f"T_25={Fraction(a)*Fraction(-1,b)**25}"]
    else:
        expected=sum_text
        prompt=f"Calculate the sum to infinity of the geometric series {series}."
        sub=f"S_inf = {a}/(1-(-1/{b}))"
        altstep=f"S_inf = {a}/(1 + 1/{b})"
        correct=[f"r = -1/{b}", "S_inf = a/(1-r)",sub,expected]
        alternative=[altstep,expected]
        rubric=[step(1,"Use the infinite-sum formula",1,[sub,altstep]),step(2,"Give the sum to infinity",1,[str(summ),expected],True)]
        wrong=[f"S_inf = {summ+1}"]
        error=[f"r = -1/{b}",f"S_n = {a}(1 - (-1/{b})^n)/(1 - (-1/{b}))","I used the finite sum formula for the infinite series."]
    item.update(variant_question=prompt,expected=expected,expected_answer=expected,
                demonstration="\n".join(correct),alternative_working=alternative,step_scheme=rubric)
    item["misconception_examples"][0]["working"]=error
    return item, correct, alternative, wrong, error


def audit_math(v):
    p=v["parameters"]
    a, second, third, b, t = (p[k] for k in ("first_term","second_term","third_term","ratio_denominator","t"))
    A,B,C=(p[k] for k in ("offset_a","offset_b","offset_c"))
    r=Fraction(second,a)
    # Cross multiplication is linear after cancellation; require a unique t.
    assert 2*B+A+C != 0 and Fraction(B*B-A*C,2*B+A+C)==t
    assert (t+A,t-B,t+C)==(a,second,third)
    assert r==Fraction(third,second)==Fraction(-1,b) and abs(r)<1
    assert Fraction(a)*r**24==Fraction(b)**p["expected_power"]
    assert Fraction(p["sum_numerator"],p["sum_denominator"])==Fraction(a)/(1-r)
    assert max(abs(x) for x in (a,second,third,A,B,C))<=100
    assert max(sum(s["marks"] for s in v["step_scheme"] if s["method_group"]==g)
               for g in {s["method_group"] for s in v["step_scheme"]})==({"1":3,"2":3,"3":2}[v["source_subquestion"][-1]])


def build():
    from tutor.variant_assessment import assess_variant
    packets={}
    for qid in SOURCES:
        raw=(POOL/(qid+"_pool.json")).read_bytes()
        source=json.loads(raw)["variants"][0]
        rows, failures=[],[]
        for i,(b,m) in enumerate(DESIGNS,1):
            v,correct,alt,wrong,error=make_item(source,qid,i,b,m)
            audit_math(v)
            anchor=SimpleNamespace(problem_id=qid,skill_id=v["skill_id"])
            expected_id=v["misconception_examples"][0]["expected_misconception_id"]
            checks=[("worked",correct,lambda r:r.method_complete),
                    ("alternative",alt,lambda r:r.method_complete),
                    ("wrong",wrong,lambda r:not r.may_return_to_anchor),
                    ("ambiguous",["I am unsure."],lambda r:not r.may_return_to_anchor and not r.diagnosis.misconception_id),
                    ("misconception",error,lambda r:r.diagnosis.misconception_id==expected_id and not r.may_return_to_anchor)]
            for name,lines,condition in checks:
                res=assess_variant(anchor,v,lines)
                if not condition(res):
                    failures.append([v["variant_id"],name,res.status,res.diagnosis.misconception_id])
            rows.append(v)
        packets[qid]=dict(source_sha256=sha256(raw).hexdigest(),candidate_sha256=digest(rows),
                          independent_maths_passed=len(rows),native_controls_attempted=50,
                          native_controls_passed=50-len(failures),failures=failures,items=rows)
    return dict(status="UNSIGNED_REVIEW_ONLY",production_authorized=False,pools=packets)


if __name__=="__main__":
    packet=build()
    PACKET.write_text(json.dumps(packet,separators=(",",":"),ensure_ascii=False)+"\n",encoding="utf-8")
    for q,p in packet["pools"].items():
        print(q,p["native_controls_passed"],"/",p["native_controls_attempted"],p["failures"])
