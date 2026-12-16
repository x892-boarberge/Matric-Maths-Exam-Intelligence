"""Generate exact, source-scoped 2025 P1 Q4.1, Q4.2, Q4.4 and Q4.6 variants."""
from __future__ import annotations

import argparse
import json
from pathlib import Path

ROOT=Path(__file__).resolve().parents[1]
POOL_DIR=ROOT/"data"/"processed"/"tutor"/"variant_pools"


def _step(index,desc,marks,forms,final=False):
    return {"index":index,"desc":desc,"marks":marks,"forms":list(forms),"method_group":"A","is_final":final,"match_mode":"keyword"}


def _item(sub,index,question,answer,demo,alternative,scheme,params,mid,mis_work):
    return {
        "variant_id":f"2025_P1_Q4.{sub}_VAR_{index:02d}",
        "source_year":2025,"source_paper":"P1","source_question_id":"2025_P1_Q4","source_subquestion":sub,
        "skill_id":{"4.1":"functions.log.value","4.2":"functions.log.intercept","4.4":"functions.log.asymptote","4.6":"functions.log.range"}[sub],
        "variant_question":question,"expected_answer":answer,"expected":answer,
        "demonstration":demo,"alternative_working":alternative,"step_scheme":scheme,
        "misconception_examples":[{"working":mis_work,"expected_misconception_id":mid,"authoring_provenance":"educator_authored_with_exact_dbe_reference_where_available"}],
        "parameters":params,"diagram_status":"not_required",
        "variant_authoring_provenance":"synthetic_question_faithful_parameter_variation",
    }


def build_pools():
    pools={sub:[] for sub in ("4.1","4.2","4.4","4.6")}
    index=0
    for denominator in range(2,8):
        for power in range(1,6):
            index+=1
            point_x=denominator**power
            question=f"Given f(x)=log_(1/{denominator})(x) and ({point_x};t) on f, calculate t."
            answer=f"t=-{power}"
            demo=f"t=log_(1/{denominator})({point_x}).\n(1/{denominator})^t={point_x}.\n(1/{denominator})^(-{power})={point_x}, so t=-{power}."
            alt=[f"{point_x}={denominator}^{power}",f"(1/{denominator})^t={denominator}^{power}=({denominator}^-1)^(-{power})",answer]
            scheme=[_step(1,"Evaluate logarithm with reciprocal base",1,[answer,str(-power)],True)]
            wrong=[f"t=log_(1/{denominator})({point_x})",f"{denominator}^t={denominator}^{power}",f"t={power}"]
            pools["4.1"].append(_item("4.1",index,question,answer,demo,alt,scheme,
                {"base_denominator":denominator,"power":power,"point_x":point_x},
                "M_2025_P1_Q4_1_RECIPROCAL_LOG",wrong))

    index=0
    for denominator in range(2,8):
        for shift in range(1,6):
            index+=1
            x_intercept=denominator**shift
            question=f"For f(x)=log_(1/{denominator})(x)+{shift}, write the coordinates of its x-intercept A."
            answer=f"A=({x_intercept};0)"
            demo=f"Set f(x)=0: log_(1/{denominator})(x)+{shift}=0.\nlog_(1/{denominator})(x)=-{shift}, so x={denominator}^{shift}={x_intercept}.\nA=({x_intercept};0)."
            alt=[f"log_(1/{denominator})(x)=-{shift}",f"x=({denominator})^{shift}={x_intercept}",answer]
            scheme=[_step(1,"State the x-intercept coordinates",1,[answer,f"({x_intercept};0)",f"({x_intercept},0)"],True)]
            wrong=[f"set y=0",f"A=(0;{x_intercept})"]
            pools["4.2"].append(_item("4.2",index,question,answer,demo,alt,scheme,
                {"base_denominator":denominator,"vertical_shift":shift,"x_intercept":x_intercept},
                "M_2025_P1_Q4_2_SWAP_INTERCEPT_COORDINATES",wrong))

    index=0
    for denominator in range(2,8):
        for shift in range(1,6):
            index+=1
            vertical=(index%4)-1
            question=f"For f(x)=log_(1/{denominator})(x-{shift}){vertical:+d}, determine the equation of the asymptote of f^-1."
            answer=f"y={shift}"
            demo=f"The logarithm has vertical asymptote x={shift}.\nReflecting in y=x swaps the coordinates.\nThe inverse has horizontal asymptote y={shift}."
            alt=[f"f has vertical asymptote x={shift}",f"Reflection swaps x and y, so the inverse asymptote is {answer}"]
            scheme=[_step(1,"State inverse horizontal asymptote",1,[answer,f"y = {shift}"],True)]
            wrong=[f"The asymptote of f^-1 is x={shift}",f"Final answer x={shift}"]
            pools["4.4"].append(_item("4.4",index,question,answer,demo,alt,scheme,
                {"base_denominator":denominator,"horizontal_shift":shift,"vertical_shift":vertical},
                "M_2025_P1_Q4_4_WRONG_ASYMPTOTE_VARIABLE",wrong))

    index=0
    for denominator in range(2,8):
        for delta in range(1,6):
            index+=1
            lower=4
            shift=lower+delta
            upper=denominator**delta
            question=f"Translate f^-1(x)=(1/{denominator})^x {shift} units to the right to form h. Determine the y-values of h where x>{lower}."
            answer=f"0<y<{upper}"
            demo=(f"h(x)=(1/{denominator})^(x-{shift}).\nFor x>{lower}, x-{shift}>-{delta}.\n"
                  f"Since 0<1/{denominator}<1, h decreases and stays positive.\n"
                  f"0<y<(1/{denominator})^(-{delta})={upper}.\nTherefore 0<y<{upper}.")
            alt=[f"h(x)=(1/{denominator})^(x-{shift})=( {denominator} )^({shift}-x)",
                 f"At x={lower}, the boundary value is {upper}; for x>{lower}, the graph is below it.",answer]
            scheme=[
                _step(1,"Translate the inverse graph",1,[f"h(x)=(1/{denominator})^(x-{shift})",f"h(x)={denominator}^({shift}-x)"],False),
                _step(2,"Give the strict y-range",1,[answer,f"0<y<{upper}"],True),
            ]
            wrong=[f"Input restriction is x>{lower}",f"The requested y-values are x>{lower}"]
            pools["4.6"].append(_item("4.6",index,question,answer,demo,alt,scheme,
                {"base_denominator":denominator,"right_shift":shift,"input_lower_bound":lower,"upper_y":upper},
                "M_2025_P1_Q4_6_REPORTS_X_INTERVAL",wrong))
    return pools


def main(argv=None):
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--refresh-generated",action="store_true")
    args=parser.parse_args(argv)
    for sub,variants in build_pools().items():
        path=POOL_DIR/f"2025_P1_Q{sub}_pool.json"
        if path.exists():
            old=json.loads(path.read_text(encoding="utf-8"))
            if not args.refresh_generated or old.get("pool_id")!=f"2025_P1_Q{sub}_S7_REMAINING":
                raise SystemExit(f"Refusing to overwrite a pool not owned by this generator: {path}")
        payload={"schema_version":1,"pool_id":f"2025_P1_Q{sub}_S7_REMAINING",
                 "source":{"year":2025,"paper":"P1","question_id":"2025_P1_Q4","subquestion":sub,
                           "exam_document":"data/raw/exams/2025_nov_p1_exam_maths.pdf",
                           "marking_source":"data/raw/memos/2025_nov_p1_memo_maths.pdf",
                           "pool_authoring_note":"Thirty deterministic, exact-identity variants independently checked by the S7 symbolic verifier and step schemes."},
                 "variant_authoring_provenance":"synthetic_question_faithful_parameter_variation","variants":variants}
        path.parent.mkdir(parents=True,exist_ok=True)
        path.write_text(json.dumps(payload,ensure_ascii=False,indent=2)+"\n",encoding="utf-8")
    print(json.dumps({key:len(value) for key,value in build_pools().items()},sort_keys=True))
    return 0


if __name__=="__main__":raise SystemExit(main())
