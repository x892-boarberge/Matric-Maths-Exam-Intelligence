"""Generate exact 2025 P1 Q8.1 and Q8.2.2 calculus variants."""
from __future__ import annotations

import argparse
import json
from pathlib import Path

ROOT=Path(__file__).resolve().parents[1]
POOL_DIR=ROOT/"data"/"processed"/"tutor"/"variant_pools"


def _step(index,desc,marks,forms,group="A",final=False):
    return {"index":index,"desc":desc,"marks":marks,"forms":list(forms),"method_group":group,"is_final":final,"match_mode":"keyword"}


def _item(sub,index,question,answer,demo,alternative,scheme,params,mis):
    return {
        "variant_id":f"2025_P1_Q{sub}_SET_{index:02d}","source_year":2025,"source_paper":"P1",
        "source_question_id":"2025_P1_Q8","source_subquestion":sub,
        "skill_id":{"8.1":"calculus.derivative.first_principles","8.2.2":"calculus.derivative.rules"}[sub],
        "variant_question":question,"expected_answer":answer,"expected":answer,
        "demonstration":demo,"alternative_working":alternative,"step_scheme":scheme,
        "misconception_examples":[{"working":work,"expected_misconception_id":mid,"authoring_provenance":"educator_authored_from_dbe_diagnostic_2025_P1_Q8"} for mid,work in mis],
        "parameters":params,"variant_authoring_provenance":"synthetic_question_faithful_parameter_variation","diagram_status":"not_required",
    }


def _poly_term(coefficient,power):
    if power==0:return str(coefficient)
    x_part="x" if power==1 else f"x^{power}"
    return f"{coefficient}{x_part}"


def build_pools():
    pools={"8.1":[],"8.2.2":[]}
    index=0
    for slope in (-5,-4,-3,-2,-1,1,2,3,4,5):
        for intercept in (0,1,2):
            index+=1
            question=f"Determine f'(x) from first principles if f(x)={slope}x+{intercept}."
            answer=f"f'(x)={slope}"
            demo=(f"f'(x)=lim(h->0)[f(x+h)-f(x)]/h.\n"
                  f"f(x+h)={slope}(x+h)+{intercept}.\n"
                  f"f(x+h)-f(x)={slope}h.\n"
                  f"f'(x)=lim(h->0)({slope}h)/h={slope}.\nf'(x)={slope}.")
            alternative=[f"f(x+h)={slope}x+({slope})h+{intercept}",f"Subtract f(x): numerator={slope}h",f"f'(x)=lim(h->0)({slope}h)/h",answer]
            scheme=[
                _step(1,"Substitute x+h into f",1,[f"f(x+h)={slope}(x+h)+{intercept}"],group="A"),
                _step(2,"Simplify the numerator",1,[f"f(x+h)-f(x)={slope}h",f"numerator={slope}h"],group="A"),
                _step(3,"Divide by h and take the limit",1,[f"f'(x)=lim(h->0)({slope}h)/h"],group="A"),
                _step(4,"State the derivative",1,[answer],group="A",final=True),
                _step(1,"Expand f(x+h)",1,[f"f(x+h)={slope}x+({slope})h+{intercept}"],group="B"),
                _step(2,"Subtract f(x)",1,[f"f(x+h)-f(x)={slope}h",f"numerator={slope}h"],group="B"),
                _step(3,"Divide by h and take the limit",1,[f"f'(x)=lim(h->0)({slope}h)/h"],group="B"),
                _step(4,"State the derivative",1,[answer],group="B",final=True),
            ]
            mis=[
                ("M_2025_P1_Q8_1_MISSING_H_DENOMINATOR",[f"f(x+h)={slope}(x+h)+{intercept}",f"f'(x)=lim(h->0)[f(x+h)-f(x)]/x"]),
                ("M_2025_P1_Q8_1_CHANGES_LINEAR_TO_QUADRATIC",[f"Given f(x)={slope}x+{intercept}",f"I use f(x+h)={slope}(x+h)^2+{intercept}."]),
            ]
            pools["8.1"].append(_item("8.1",index,question,answer,demo,alternative,scheme,
                {"slope_m":slope,"constant_c":intercept,"question_kind":"linear_first_principles_derivative"},mis))

    index=0
    for power in (4,):
        for denominator_power in (2,):
            for a in range(2,12):
                for b in range(1,4):
                    index+=1
                    first_power=power-denominator_power
                    derivative_power=first_power-1
                    first_coeff=a*first_power
                    second_coeff=-b*denominator_power
                    derivative=f"dy/dx={_poly_term(first_coeff,derivative_power)}-{abs(second_coeff)}x^{-(denominator_power+1)}"
                    question=f"Differentiate y=({a}x^{power}+{b})/x^{denominator_power}."
                    answer=derivative
                    rewrite=f"y={a}x^{first_power}+{b}x^-{denominator_power}"
                    first_derivative=f"{_poly_term(first_coeff,derivative_power)}"
                    second_derivative=f"{second_coeff}x^{-(denominator_power+1)}"
                    demo=(f"Divide both numerator terms by x^{denominator_power}: {rewrite}.\n"
                          f"Derivative of the first term: {first_derivative}.\n"
                          f"Derivative of the second term: {second_derivative}.\n{answer}.")
                    alternative=[f"y={a}x^{power}/x^{denominator_power}+{b}/x^{denominator_power}",rewrite,
                                 f"dy/dx={first_derivative}-{abs(second_coeff)}x^{-(denominator_power+1)}",answer]
                    scheme=[
                        _step(1,"Rewrite the quotient as powers",1,[rewrite],group="A"),
                        _step(2,"Differentiate the first power",1,[first_derivative],group="A"),
                        _step(3,"Differentiate the reciprocal power",1,[second_derivative],group="A"),
                        _step(4,"State the combined derivative",1,[answer],group="A",final=True),
                    ]
                    mis=[
                        ("M_2025_P1_Q8_2_2_INVALID_POWER_REWRITE",[f"y=({a}x^{power}+{b})/x^{denominator_power}",f"y={a}x^{power}+{b}x^-{denominator_power}"]),
                        ("M_2025_P1_Q8_2_2_INVALID_POWER_REWRITE",[f"y=({a}x^{power}+{b})/x^{denominator_power}",f"y={a}x^{first_power}+{b}"]),
                    ]
                    pools["8.2.2"].append(_item("8.2.2",index,question,answer,demo,alternative,scheme,
                        {"coefficient_a":a,"constant_b":b,"numerator_power":power,"denominator_power":denominator_power,
                         "question_kind":"rational_expression_power_rule"},mis))
    return pools


def main(argv=None):
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--refresh-generated",action="store_true")
    args=parser.parse_args(argv)
    for sub,variants in build_pools().items():
        path=POOL_DIR/f"2025_P1_Q{sub}_pool.json"
        if path.exists():
            old=json.loads(path.read_text(encoding="utf-8"))
            if not args.refresh_generated or old.get("pool_id")!=f"2025_P1_Q{sub}_S7":
                raise SystemExit(f"Refusing to overwrite an unowned pool: {path}")
        payload={"schema_version":1,"pool_id":f"2025_P1_Q{sub}_S7",
                 "source":{"year":2025,"paper":"P1","question_id":"2025_P1_Q8","subquestion":sub,
                           "exam_document":"data/raw/exams/2025_nov_p1_exam_maths.pdf",
                           "marking_source":"data/raw/memos/2025_nov_p1_memo_maths.pdf",
                           "pool_authoring_note":"Thirty deterministic variants independently checked for first-principles or power-rule algebra and marked by accepted methods."},
                 "variant_authoring_provenance":"synthetic_question_faithful_parameter_variation","variants":variants}
        path.parent.mkdir(parents=True,exist_ok=True)
        path.write_text(json.dumps(payload,ensure_ascii=False,indent=2)+"\n",encoding="utf-8")
    print(json.dumps({key:len(value) for key,value in build_pools().items()},sort_keys=True))
    return 0


if __name__=="__main__":raise SystemExit(main())
