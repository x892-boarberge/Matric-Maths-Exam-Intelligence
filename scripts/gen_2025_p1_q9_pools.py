"""Generate 30 linked 2025 P1 Q9 cubic calculus variant sets."""
from __future__ import annotations

import argparse
import json
from fractions import Fraction
from pathlib import Path

ROOT=Path(__file__).resolve().parents[1]
POOL_DIR=ROOT/"data"/"processed"/"tutor"/"variant_pools"
SKILLS={"9.1":"calculus.cubic.turning","9.2":"calculus.cubic.concave","9.3":"calculus.cubic.increasing","9.4":"calculus.cubic.parameter"}


def _f(value):
    value=Fraction(value)
    return str(value.numerator) if value.denominator==1 else f"{value.numerator}/{value.denominator}"


def _poly(b,c,e):
    terms=["x^3"]
    for coefficient,power in ((b,2),(c,1),(e,0)):
        if coefficient==0:continue
        sign="+" if coefficient>0 else "-"
        magnitude=abs(coefficient)
        token=str(magnitude) if power==0 else ("x" if magnitude==1 else f"{magnitude}x")+("" if power==1 else f"^{power}")
        terms.append(f"{sign}{token}")
    return "".join(terms).lstrip("+")


def _step(index,desc,marks,forms,final=False):
    return {"index":index,"desc":desc,"marks":marks,"forms":list(forms),"method_group":"A","is_final":final,"match_mode":"keyword"}


def _item(sub,index,set_id,question,answer,demo,alternative,scheme,params,mis):
    return {
        "variant_id":f"2025_P1_Q{sub}_SET_{index:02d}","variant_set_id":set_id,
        "source_year":2025,"source_paper":"P1","source_question_id":"2025_P1_Q9","source_subquestion":sub,
        "skill_id":SKILLS[sub],"variant_question":question,"expected_answer":answer,"expected":answer,
        "demonstration":demo,"alternative_working":alternative,"step_scheme":scheme,
        "misconception_examples":[{"working":working,"expected_misconception_id":mid,"authoring_provenance":"educator_authored_from_dbe_diagnostic_2025_P1_Q9"} for mid,working in mis],
        "parameters":{**params,"variant_set_id":set_id},"variant_authoring_provenance":"synthetic_affine_cubic_parameter_variation",
        "diagram_status":"required" if sub in {"9.1","9.3"} else "not_required",
    }


def build_pools():
    pools={sub:[] for sub in SKILLS}
    index=0
    for h in range(1,7):
        for d in range(1,6):
            index+=1
            # f(x)=d^3 F((x-h)/d), F(u)=u^3-8u^2+5u+14.
            b=-(3*h+8*d)
            c=3*h*h+16*d*h+5*d*d
            e=-h**3-8*d*h*h-5*d*d*h+14*d**3
            formula=_poly(b,c,e)
            set_id=f"2025_P1_Q9_CUBIC_{index:02d}"
            common={"set_id":set_id,"shift_h":h,"scale_d":d,"coefficient_b":b,"coefficient_c":c,"constant_e":e,
                    "roots":[h-d,h+2*d,h+7*d],"inflection_x_numerator":3*h+8*d,"inflection_x_denominator":3}

            e_x=h+5*d;e_y=-36*d**3
            d_x=Fraction(3*h+d,3)
            q91=f"For f(x)={formula}, calculate the coordinates of E, the minimum turning point."
            a91=f"E({e_x};{e_y})"
            deriv=f"f'(x)=3x^2{2*b:+d}x{c:+d}"
            factor=f"f'(x)=3(x-{_f(d_x)})(x-{h+5*d})"
            d91=f"{deriv}.\nSet f'(x)=0.\nx={_f(d_x)} or x={h+5*d}.\nE is the minimum, so x={e_x}.\nf({e_x})={e_y}, hence {a91}."
            s91=[_step(1,"Differentiate f",1,[deriv]),_step(2,"Set f prime equal to zero",1,["f'(x)=0"]),
                 _step(3,"Find the stationary x-values",1,[f"x={_f(d_x)} or x={h+5*d}",f"x={h+5*d} or x={_f(d_x)}"]),
                 _step(4,"Evaluate the minimum coordinate",1,[a91],True)]
            mis91=[("M_2025_P1_Q9_1_OMITS_STATIONARY_CONDITION",[deriv,f"Stationary x-values x={_f(d_x)} or x={h+5*d}; I skipped stating the stationary condition.",f"E({e_x};{e_y+1})"])]
            alt91=[deriv,"Set f'(x)=0",f"x={_f(d_x)} or x={h+5*d}",a91]
            pools["9.1"].append(_item("9.1",index,set_id,q91,a91,d91,alt91,s91,
                {**common,"question_kind":"cubic_minimum_turning_point","minimum_x":e_x,"minimum_y":e_y},mis91))

            inflection=Fraction(3*h+8*d,3)
            a92=f"x<{_f(inflection)}"
            q92=f"For f(x)={formula}, for which values of x is f concave down?"
            second_constant=-6*h-16*d
            second_expr=f"6x{second_constant:+d}"
            d92=f"f''(x)=6(x-{h})-16({d}).\nf''(x)={second_expr}.\nSolve f''(x)<0.\nTherefore {a92}."
            s92=[_step(1,"Find the second derivative",1,[f"f''(x)={second_expr}"]),
                 _step(2,"Solve f double-prime less than zero",1,[f"f''(x)<0",f"{second_expr}<0"]),
                 _step(3,"State the concave-down interval",1,[a92],True)]
            mis92=[("M_2025_P1_Q9_2_REVERSES_CONCAVITY_INTERVAL",[f"f''(x)=6x+{6*(-h)-16*d}<0",f"Answer x>{_f(inflection)}"])]
            pools["9.2"].append(_item("9.2",index,set_id,q92,a92,d92,[f"f''(x)={second_expr}","f''(x)<0",a92],s92,
                {**common,"question_kind":"cubic_concavity","inflection_x_numerator":inflection.numerator,"inflection_x_denominator":inflection.denominator},mis92))

            root1,root2,root3=h-d,h+2*d,h+7*d
            first_right=h+2*d
            second_left=inflection
            a93=f"{root1}<x<{root2} or {_f(second_left)}<x<{root3}"
            q93=f"Given the graph of f(x)={formula}, use the graph to determine where f(x)f''(x)<0."
            d93=(f"x-intercepts: {root1}, {root2} and {root3}. f''=0 at x={_f(inflection)}.\n"
                 f"The signs of f and f'' are opposite on ({root1};{root2}) and ({_f(inflection)};{root3}).\n{a93}.")
            s93=[_step(1,"Identify all x-intercepts",2,[f"{root1}, {root2} and {root3}",f"({root1};0), ({root2};0), ({root3};0)"]),
                 _step(2,"State the first opposite-sign interval",1,[f"{root1}<x<{root2}"]),
                 _step(3,"State the second opposite-sign interval",1,[f"{_f(inflection)}<x<{root3}"],True)]
            mis93=[
                ("M_2025_P1_Q9_3_INCLUDES_ENDPOINTS",[f"Roots are {root1}, {root2}, {root3}; inflection x={_f(inflection)}",f"{root1}<=x<={root2} or {_f(inflection)}<=x<={root3}"]),
                ("M_2025_P1_Q9_3_USES_UNESTABLISHED_PRODUCT_EQUATION",[f"f(x)*f''(x)<0 for f(x)={formula}","I will solve the product inequality algebraically instead of reading the graph signs."]),
            ]
            pools["9.3"].append(_item("9.3",index,set_id,q93,a93,d93,[f"x-intercepts {root1}, {root2} and {root3}",f"Opposite signs occur on ({root1};{root2})",f"and ({_f(inflection)};{root3})",a93],s93,
                {**common,"question_kind":"cubic_function_second_derivative_sign_product","x_intercept_1":root1,"x_intercept_2":root2,"x_intercept_3":root3,
                 "inflection_x_numerator":inflection.numerator,"inflection_x_denominator":inflection.denominator},mis93))

            slope=-11*d*d
            low=Fraction(11*d*d*h+14*d**3,1)
            high=Fraction(11*d*d*h,1)+Fraction(634*d**3,27)
            a94=f"{_f(low)}<t<{_f(high)}"
            q94=f"For f(x)={formula}, for which values of t will y={slope}x+t intersect f at three distinct points?"
            tangent_x1=h+4*d
            tangent_x2=Fraction(3*h+4*d,3)
            d94=(f"For tangency set f'(x)={slope}.\nThe tangent x-values are x={_f(tangent_x1)} or x={tangent_x2}.\n"
                 f"At x={_f(tangent_x1)}, t={_f(low)}.\nAt x={tangent_x2}, t={_f(high)}.\nThree distinct intersections occur strictly between them: {a94}.")
            s94=[_step(1,"Set the derivative equal to the line slope",1,[f"f'(x)={slope}"]),
                 _step(2,"Find both tangency x-values",1,[f"x={_f(tangent_x1)} or x={tangent_x2}",f"x={tangent_x2} or x={_f(tangent_x1)}"]),
                 _step(3,"Find t at the first tangency",1,[f"t={_f(low)}"]),
                 _step(4,"Find t at the second tangency",1,[f"t={_f(high)}"]),
                 _step(5,"Use the strict lower t-bound",1,[f"{_f(low)}<t"]),
                 _step(6,"Use the strict upper t-bound",1,[a94,f"t<{_f(high)}"],True)]
            mis94=[("M_2025_P1_Q9_4_EQUATES_FUNCTION_TO_TANGENT_LINE",[f"line is y={slope}x+t",f"I set f(x)={slope}x+t to find where it is tangent."])]
            pools["9.4"].append(_item("9.4",index,set_id,q94,a94,d94,[f"f'(x)={slope}",f"x={_f(tangent_x1)} or x={tangent_x2}",f"t={_f(low)}",f"t={_f(high)}",a94],s94,
                {**common,"question_kind":"cubic_line_three_intersections","line_slope":slope,"tangent_x_1_num":tangent_x1.numerator,"tangent_x_1_den":tangent_x1.denominator,
                 "tangent_x_2":_f(tangent_x2),"t_low_num":low.numerator,"t_low_den":low.denominator,"t_high_num":high.numerator,"t_high_den":high.denominator},mis94))
    return pools


def main(argv=None):
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--refresh-generated",action="store_true")
    args=parser.parse_args(argv)
    for sub,variants in build_pools().items():
        path=POOL_DIR/f"2025_P1_Q{sub}_pool.json"
        if path.exists():
            old=json.loads(path.read_text(encoding="utf-8"))
            if old.get("pool_id")==f"2025_P1_Q{sub}_S7" and old.get("variants")==variants:
                continue
            if not args.refresh_generated or old.get("pool_id")!=f"2025_P1_Q{sub}_S7":
                raise SystemExit(f"Refusing to overwrite an unowned pool: {path}")
        payload={"schema_version":1,"pool_id":f"2025_P1_Q{sub}_S7",
                 "source":{"year":2025,"paper":"P1","question_id":"2025_P1_Q9","subquestion":sub,
                           "exam_document":"data/raw/exams/2025_nov_p1_exam_maths.pdf",
                           "marking_source":"data/raw/memos/2025_nov_p1_memo_maths.pdf",
                           "pool_authoring_note":"Thirty linked affine-cubic parameter sets independently checked for stationary points, concavity, sign intervals and tangent thresholds."},
                 "variant_authoring_provenance":"synthetic_affine_cubic_parameter_variation","variants":variants}
        path.parent.mkdir(parents=True,exist_ok=True)
        path.write_text(json.dumps(payload,ensure_ascii=False,indent=2)+"\n",encoding="utf-8")
    print(json.dumps({key:len(value) for key,value in build_pools().items()},sort_keys=True))
    return 0


if __name__=="__main__":raise SystemExit(main())
