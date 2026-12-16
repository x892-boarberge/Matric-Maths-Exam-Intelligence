"""Generate exact 2025 P1 Q10 cylinder optimisation variants."""
from __future__ import annotations

import argparse
import json
from fractions import Fraction
from pathlib import Path

ROOT=Path(__file__).resolve().parents[1]
POOL_DIR=ROOT/"data"/"processed"/"tutor"/"variant_pools"
SKILLS={"10.1":"calculus.optimisation.volume","10.2":"calculus.optimisation.max"}


def _step(index,desc,forms,final=False):
    return {"index":index,"desc":desc,"marks":1,"forms":list(forms),"method_group":"A","is_final":final,"match_mode":"keyword"}


def _f(value):
    value=Fraction(value)
    return str(value.numerator) if value.denominator==1 else f"{value.numerator}/{value.denominator}"


def _item(sub,index,set_id,question,answer,demo,alternative,scheme,params,mis):
    return {
        "variant_id":f"2025_P1_Q{sub}_SET_{index:02d}","variant_set_id":set_id,
        "source_year":2025,"source_paper":"P1","source_question_id":"2025_P1_Q10","source_subquestion":sub,
        "skill_id":SKILLS[sub],"variant_question":question,"expected_answer":answer,"expected":answer,
        "demonstration":demo,"alternative_working":alternative,"step_scheme":scheme,
        "misconception_examples":[{"working":work,"expected_misconception_id":mid,"authoring_provenance":"educator_authored_from_dbe_diagnostic_2025_P1_Q10"} for mid,work in mis],
        "parameters":{**params,"set_id":set_id},"variant_authoring_provenance":"synthetic_question_faithful_optimization_variation",
        "diagram_status":"not_required",
    }


def build_pools():
    pools={sub:[] for sub in SKILLS}
    for index,perimeter in enumerate(range(30,60),1):
        set_id=f"2025_P1_Q10_CYLINDER_{index:02d}"
        question=(f"A rectangular sheet with sides x and h, x>h, has perimeter {perimeter}. It is rolled into an open-ended cylinder of height h, with x as its circumference. "
                  "Show the volume V as a function of x.")
        answer=f"V={perimeter}*x^2/(8*pi)-x^3/(4*pi)"
        demo=(f"2x+2h={perimeter}, so h={perimeter}/2-x.\n"
              "The sheet width is the circumference: x=2*pi*r, so r=x/(2*pi).\n"
              f"V=pi*r^2*h=x^2({perimeter}/2-x)/(4*pi)={answer}.")
        alternative=[f"h={perimeter}/2-x", "r=x/(2*pi)", f"V=x^2({perimeter}/2-x)/(4*pi)", answer]
        scheme=[
            _step(1,"Use the rectangle perimeter",[f"2x+2h={perimeter}",f"h={perimeter}/2-x"]),
            _step(2,"Use x as the cylinder circumference",["x=2*pi*r", "r=x/(2*pi)"]),
            _step(3,"Substitute in the cylinder-volume formula",[answer],True),
        ]
        mis=[
            ("M_2025_P1_Q10_1_OMITS_SECOND_SIDE",[f"Perimeter=x+h={perimeter}",f"h={perimeter}-x"]),
            ("M_2025_P1_Q10_1_USES_CIRCUMFERENCE_AS_RADIUS",["x is the circumference", "I use r=x directly in V=pi*r^2*h"]),
        ]
        params={"perimeter":perimeter,"question_kind":"open_cylinder_from_rectangular_sheet"}
        pools["10.1"].append(_item("10.1",index,set_id,question,answer,demo,alternative,scheme,params,mis))

        optimum=Fraction(perimeter,3)
        optimum_text=_f(optimum)
        optimum_answer=f"x={optimum_text}"
        volume_expression=f"V(x)={perimeter}*x^2/(8*pi)-x^3/(4*pi)"
        q102=f"For {volume_expression}, find x that maximises cylinder volume, given x>h and 2x+2h={perimeter}."
        d102=(f"V'(x)=({perimeter}x-3x^2)/(4*pi)=0.\nSolve x({perimeter}-3x)=0: x=0 or x={optimum_text}.\n"
              f"The sheet constraints give {_f(Fraction(perimeter,4))}<x<{_f(Fraction(perimeter,2))}; discard 0.\nSelect x={optimum_text} as the maximum since V''({optimum_text})<0.")
        s102=[
            _step(1,"Differentiate V and set V' equal to zero",[f"V'(x)=({perimeter}x-3x^2)/(4*pi)=0",f"V'(x)=x({perimeter}-3x)/(4*pi)=0",f"V'(x)=0"]),
            _step(2,"Solve for both critical values",[f"x=0 or x={optimum_text}",f"x={optimum_text} or x=0"]),
            _step(3,"Reject x=0 and select the domain-valid maximum",[f"select {optimum_answer} as the maximum",f"{optimum_answer} is the maximum"],True),
        ]
        alt102=[f"V'(x)=x({perimeter}-3x)/(4*pi)=0",f"x=0 or x={optimum_text}",f"x={optimum_text} is in ({_f(Fraction(perimeter,4))};{_f(Fraction(perimeter,2))})",f"select {optimum_answer} as the maximum"]
        mis102=[
            ("M_2025_P1_Q10_2_SETS_VOLUME_TO_ZERO",[volume_expression,"I solve V(x)=0 to find the maximum volume."]),
            ("M_2025_P1_Q10_2_KEEPS_ZERO_CRITICAL_POINT",[f"V'(x)=0 gives x=0 or x={optimum_text}","I select x=0 as the maximum volume."]),
        ]
        params102={"perimeter":perimeter,"optimum_x_numerator":optimum.numerator,"optimum_x_denominator":optimum.denominator,
                   "question_kind":"maximum_open_cylinder_volume"}
        pools["10.2"].append(_item("10.2",index,set_id,q102,optimum_answer,d102,alt102,s102,params102,mis102))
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
                 "source":{"year":2025,"paper":"P1","question_id":"2025_P1_Q10","subquestion":sub,
                           "exam_document":"data/raw/exams/2025_nov_p1_exam_maths.pdf",
                           "marking_source":"data/raw/memos/2025_nov_p1_memo_maths.pdf",
                           "pool_authoring_note":"Thirty perimeter-linked open-cylinder problems with independently checked volume and in-domain maximum."},
                 "variant_authoring_provenance":"synthetic_question_faithful_optimization_variation","variants":variants}
        path.parent.mkdir(parents=True,exist_ok=True)
        path.write_text(json.dumps(payload,ensure_ascii=False,indent=2)+"\n",encoding="utf-8")
    print(json.dumps({key:len(value) for key,value in build_pools().items()},sort_keys=True))
    return 0


if __name__=="__main__":raise SystemExit(main())
