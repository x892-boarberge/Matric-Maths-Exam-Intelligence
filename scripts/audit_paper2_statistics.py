"""Independent mathematical and native-control audit of 2024 P2 Q1.2–1.6.
No signature or release activation: a negative control is not a validated
misconception intervention, and passing this audit is not release approval.
"""
from decimal import Decimal, localcontext, ROUND_HALF_UP
from fractions import Fraction as F
from hashlib import sha256
import json
import os
from pathlib import Path
from types import SimpleNamespace
from src.tutor.variant_assessment import assess_variant
from src.tutor.variant_pool_identity import validate_variant_identity
from scripts.stage_ten_variant_selections import rank_diverse

ROOT=Path(__file__).resolve().parents[1]
POOL=ROOT/"data/processed/tutor/variant_pools"
OUT=ROOT/"reports/critical-remediation/paper2-candidates/statistics_audit.json"

def frac(value):
    return F(str(value))

def two(value):
    with localcontext() as ctx:
        ctx.prec=50
        d=Decimal(value.numerator)/Decimal(value.denominator) if isinstance(value,F) else Decimal(value)
        return format(d.quantize(Decimal("0.01"),rounding=ROUND_HALF_UP),".2f")

def mean(x):
    return sum(x)/len(x)

def ss(x,y):
    return sum((a-mean(x))*(b-mean(y)) for a,b in zip(x,y))

def mathematical_cases(item,q):
    p=item["parameters"]
    if q==2:
        x,y=([frac(v) for v in p[k]] for k in ("x_values","y_values"))
        with localcontext() as ctx:
            ctx.prec=50
            xy=ss(x,y); den=ss(x,x)*ss(y,y)
            r=(Decimal(xy.numerator)/Decimal(xy.denominator))/(Decimal(den.numerator)/Decimal(den.denominator)).sqrt()
            expected="r="+two(r)
        bad="r="+two(-r) if r else "r=1.00"
        alternative=["r="+two(r)]
    elif q==3:
        a,b,x=(frac(p[k]) for k in ("intercept","slope","x"))
        y=a+b*x
        expected="y_hat="+two(y)
        bad="y_hat="+two(y+10)
        alternative=[f"y_hat={two(a)} {'+' if b>=0 else '-'} {two(abs(b))}({x})",expected]
    elif q==4:
        vals=[frac(v) for v in p["y_values"]]
        expected="mean="+two(mean(vals))
        bad="mean="+two(mean(vals)+10)
        alternative=[f"mean={sum(vals)}/{len(vals)}",expected]
    elif q==5:
        vals=[frac(v) for v in p["observations"]]
        shifted=[frac(v) for v in p["shifted_observations"]]
        assert shifted==[v+frac(p["add_constant"]) for v in vals]
        assert ss(vals,vals)==ss(shifted,shifted)
        expected="The standard deviation is unchanged."
        bad="The standard deviation increases."
        alternative=["The standard deviation is unchanged."]
    else:
        x,y=([frac(v) for v in p[k]] for k in ("x_values","observed_y"))
        a,b=(frac(p[k]) for k in ("least_squares_intercept","least_squares_slope"))
        actual_b=ss(x,y)/ss(x,x)
        actual_a=mean(y)-actual_b*mean(x)
        if (a,b)!=(actual_a,actual_b):
            raise ValueError("stated line is not least-squares fit to provided data")
        targets=[a+b*v for v in x]
        gaps=[t-v for t,v in zip(targets,y)]
        i=gaps.index(max(gaps))
        if gaps[i]<=0 or gaps.count(gaps[i])!=1:
            raise ValueError("no unique positive shortfall")
        expected=f"increase={gaps[i]}"
        bad=f"increase={gaps[i]+10}"
        alternative=[f"Largest shortfall is at ({x[i]},{y[i]}); target y={targets[i]}.", expected]
    return expected,bad,alternative

def audit():
    pools=[]
    for q in range(2,7):
        qid=f"2024_P2_Q1.{q}"
        path=POOL/(qid+"_pool.json")
        raw=path.read_bytes()
        items=json.loads(raw.decode("utf-8-sig"))["variants"]
        good=0; passed=0; failures=[]
        for item in items:
            vid=item["variant_id"]
            skill=item["skill_id"]
            try:
                assert not validate_variant_identity(item,year=2024,paper="P2",subquestion=f"1.{q}",skill_id=skill)
                expected,bad,alt=mathematical_cases(item,q)
                if expected!=item["expected_answer"]:
                    raise ValueError(f"memo differs: independent result {expected}")
                good+=1
            except (AssertionError,ValueError,ArithmeticError,KeyError,TypeError) as e:
                failures.append({"id":vid,"scenario":"independent_math","detail":str(e)})
                continue
            problem=SimpleNamespace(problem_id=qid,skill_id=skill)
            for name,lines,correct in [
                ("demonstration",item["demonstration"].splitlines(),True),
                ("correct_form",alt,True),
                ("wrong_final",[bad],False),
                ("ambiguous",["Unsure."],False),
            ]:
                r=assess_variant(problem,item,lines)
                ok=(r.method_complete and not r.diagnosis.misconception_id) if correct else (
                    not r.may_return_to_anchor and not r.diagnosis.misconception_id)
                if ok:
                    passed+=1
                else:
                    failures.append({"id":vid,"scenario":name,"status":r.status,
                                     "marking":r.marking,"misconception":r.diagnosis.misconception_id})
        retained=[]
        digest=None
        if good==len(items) and not failures:
            by_id={v["variant_id"]:{qid:{**v,"misconception_examples":v.get("misconception_examples",[])}} for v in items}
            retained=rank_diverse(by_id)
            chosen=[next(v for v in items if v["variant_id"]==vid) for vid in retained]
            digest=sha256((json.dumps(chosen,sort_keys=True,ensure_ascii=False,separators=(",",":"))).encode()).hexdigest()
        pools.append({"retained":retained,"candidate_items_sha256":digest,"question_id":qid,"sha256":sha256(raw).hexdigest(),"items":len(items),
                      "independent_maths_passed":good,"native_controls_passed":passed,
                      "native_controls_attempted":4*good,"failures":failures,
                      "release_authorized":False,"explicit_misconception_positive_validated":False})
    return {"scope":"math and native correct/incorrect/ambiguous controls; not full misconception validation",
            "pools":pools,"production_authorized":False}

if __name__=="__main__":
    os.environ.update(MATRICMATH_LLM_OFF="1",USE_LLM_FALLBACK="false")
    report=audit()
    OUT.write_text(json.dumps(report,indent=2,ensure_ascii=False)+"\n",encoding="utf-8")
    for row in report["pools"]:
        print(row["question_id"],"math",row["independent_maths_passed"],"/",row["items"],
              "controls",row["native_controls_passed"],"/",row["native_controls_attempted"],
              "failed",len(row["failures"]))
    raise SystemExit(any(row["failures"] for row in report["pools"]))
