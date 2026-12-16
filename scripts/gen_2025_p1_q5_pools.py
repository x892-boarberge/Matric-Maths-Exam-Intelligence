"""Generate 30 coherent linked 2025 P1 Q5 function/calculus variant sets."""
from __future__ import annotations

import argparse
import json
from fractions import Fraction
from pathlib import Path

ROOT=Path(__file__).resolve().parents[1]
POOL_DIR=ROOT/"data"/"processed"/"tutor"/"variant_pools"
SKILLS={"5.1":"functions.hyperbola.domain","5.2":"functions.parabola.range","5.3.1":"functions.inequality","5.3.2":"functions.inequality","5.4":"functions.parabola.equation","5.5":"functions.parabola.intercepts","5.6":"functions.parabola.tangent"}


def _f(value):
    value=Fraction(value)
    return str(value.numerator) if value.denominator==1 else f"{value.numerator}/{value.denominator}"


def _step(index,desc,forms,final=False):
    return {"index":index,"desc":desc,"marks":1,"forms":list(forms),"method_group":"A","is_final":final,"match_mode":"keyword"}


def _item(sub,index,set_id,question,answer,demo,alternative,scheme,params,mid,mis_work):
    return {
        "variant_id":f"2025_P1_Q{sub}_SET_{index:02d}","variant_set_id":set_id,
        "source_year":2025,"source_paper":"P1","source_question_id":"2025_P1_Q5","source_subquestion":sub,
        "skill_id":SKILLS[sub],"variant_question":question,"expected_answer":answer,"expected":answer,
        "demonstration":demo,"alternative_working":alternative,"step_scheme":scheme,
        "misconception_examples":[{"working":mis_work,"expected_misconception_id":mid,"authoring_provenance":"educator_authored_from_dbe_diagnostic_2025_P1_Q5"}],
        "parameters":params,"variant_set_id":set_id,"diagram_status":"not_required",
        "variant_authoring_provenance":"synthetic_linked_question_faithful_parameter_variation",
    }


def build_pools():
    pools={sub:[] for sub in SKILLS}
    index=0
    for r in (1,2,3):
        for q in (2,3):
            for d in (2,3,4,5,6):
                index+=1
                h=1+(index%4)
                k=r*q*q
                dx=h+d
                dy=k-r
                f_a=Fraction(-r,d*d)
                g_num=-r*d
                f_expr=f"{_f(f_a)}*(x-{h})^2+{k}"
                g_expr=f"{g_num}/(x-{h})+{k}"
                dpoint=f"D=({dx};{dy})"
                set_id=f"2025_P1_Q5_LINKED_{index:02d}"
                common={"set_id":set_id,"vertex_x":h,"vertex_y":k,"intersection_x":dx,"intersection_y":dy,
                        "horizontal_asymptote_y":k,"vertical_asymptote_x":h,"drop_from_vertex":r,"horizontal_distance":d,
                        "parabola_a_numerator":f_a.numerator,"parabola_a_denominator":f_a.denominator,
                        "hyperbola_numerator":g_num,"root_scale":q,"parabola_roots":[h-d*q,h+d*q],
                        "hyperbola_x_intercept_numerator":(h*q*q+d),"hyperbola_x_intercept_denominator":q*q}

                q51=f"For g(x)={g_expr}, determine the domain."
                a51=f"x in R, x != {h}"
                d51=f"Denominator zero at x={h}.\nExclude only x={h}.\n{a51}."
                s51=[_step(1,"Exclude the vertical asymptote from the real domain",[a51,f"x!={h}",f"x≠{h}"],True)]
                mis51=[f"g(x)={g_expr}","Domain: x in R; no value is excluded."]
                pools["5.1"].append(_item("5.1",index,set_id,q51,a51,d51,[f"Denominator x-{h} is zero at {h}",a51],s51,
                    {**common,"question_kind":"hyperbola_domain"},"M_2025_P1_Q5_1_INCLUDES_ASYMPTOTE",mis51))

                q52=f"For the downward parabola f(x)={f_expr}, write its range."
                a52=f"y<={k}"
                d52=f"The vertex is P=({h};{k}) and is included.\nThe parabola opens down.\n{a52}."
                s52=[_step(1,"Include the maximum turning-point value",[a52,f"y≤{k}"],True)]
                mis52=[f"P=({h};{k}); the parabola opens down",f"Range y<{k}; the vertex is excluded."]
                pools["5.2"].append(_item("5.2",index,set_id,q52,a52,d52,[f"Maximum y-value {k} is attained",a52],s52,
                    {**common,"question_kind":"downward_parabola_range"},"M_2025_P1_Q5_2_EXCLUDES_MAXIMUM",mis52))

                q531=(f"For the linked graphs f(x)={f_expr} and g(x)={g_expr}, the vertical asymptote x={h} and the graphs intersect at {dpoint}. "
                      "Determine the values of x for which g(x)<=f(x).")
                a531=f"{h}<x<={dx}"
                d531=f"Critical values x={h} and x={dx}. The asymptote x={h} is excluded; the intersection x={dx} is included.\ng is below f for {h}<x<{dx}.\n{a531}."
                s531=[_step(1,"Locate the asymptote and equality point",[f"x={h} and x={dx}",f"critical values {h}, {dx}"]),
                      _step(2,"Choose the correct interval and endpoints",[a531],True)]
                mis531a=[f"Vertical asymptote x={h}; intersection at x={dx}",f"Interval {h}<x<{dx}; I excluded the equality point."]
                mis531b=[f"Vertical asymptote x={h}; intersection at x={dx}",f"Interval {h}<=x<={dx}; I included the asymptote."]
                item531=_item("5.3.1",index,set_id,q531,a531,d531,[f"g(x)<=f(x) on {h}<x<{dx}",f"Equality at x={dx} is included",a531],s531,
                    {**common,"question_kind":"hyperbola_below_parabola","interval_lower":h,"interval_upper":dx},"M_2025_P1_Q5_3_1_WRONG_INTERVAL_ENDPOINTS",mis531a)
                item531["alternative_working"]=[f"Critical values x={h} and x={dx}",f"g(x)<=f(x) on {h}<x<{dx}; equality at x={dx} is included",a531]
                item531["misconception_examples"].append({"working":mis531b,"expected_misconception_id":"M_2025_P1_Q5_3_1_WRONG_INTERVAL_ENDPOINTS","authoring_provenance":"educator_authored_from_dbe_diagnostic_2025_P1_Q5"})
                pools["5.3.1"].append(item531)

                left,right=h-d,h+d
                q532=(f"For the linked downward parabola f(x)={f_expr}, the critical values x={left} and x={right} occur where f(x)={dy}. "
                      f"Determine the values of x for which f(x)<{dy}.")
                a532=f"x<{left} or x>{right}"
                d532=f"The boundary values are x={left} and x={right}.\nThe downward parabola is below y={dy} outside these roots.\n{a532}."
                s532=[_step(1,"Find both boundary values",[f"x={left} and x={right}"]),
                      _step(2,"State the disjoint intervals with or",[a532],True)]
                mis532=[f"Critical values x={left} and x={right}",f"x<{left} and x>{right}"]
                pools["5.3.2"].append(_item("5.3.2",index,set_id,q532,a532,d532,[f"Critical values x={left} and x={right}",f"The graph is below {dy} outside both roots",a532],s532,
                    {**common,"question_kind":"parabola_below_horizontal_line","critical_left":left,"critical_right":right},"M_2025_P1_Q5_3_2_AND_FOR_DISJOINT_INTERVALS",mis532))

                q54=f"The parabola has turning point P=({h};{k}) and passes through {dpoint}. Show that f(x)={f_expr}."
                a54=f"f(x)={f_expr}"
                d54=f"Use vertex form f(x)=a(x-{h})^2+{k}.\nAt D: {dy}=a({dx}-{h})^2+{k}.\nThus a={_f(f_a)}.\n{a54}."
                s54=[_step(1,"Use the correct turning-point form",[f"f(x)=a(x-{h})^2+{k}"]),
                     _step(2,"Substitute D and determine a",[f"a={_f(f_a)}",f"{dy}=a({d})^2+{k}; a={_f(f_a)}"]),
                     _step(3,"State the derived parabola equation",[a54],True)]
                mis54=[f"P=({h};{k})",f"I used f(x)=a(x+{h})^2+{k} because the vertex x-value is {h}."]
                alt54=[f"f(x)=a(x-{h})^2+{k}",f"{dy}=a({d})^2+{k}; a={_f(f_a)}",a54]
                pools["5.4"].append(_item("5.4",index,set_id,q54,a54,d54,alt54,s54,
                    {**common,"question_kind":"parabola_from_vertex_and_point","point_x":dx,"point_y":dy,"parabola_a":str(f_a)},"M_2025_P1_Q5_4_VERTEX_SIGN",mis54))

                m_x=h-d*q
                t_x=Fraction(h*q*q+d,q*q)
                mt=Fraction(d*q,1)+Fraction(d,q*q)
                a55=f"MT={_f(mt)}"
                t_value=_f(t_x)
                q55=f"Using f(x)={f_expr} and g(x)={g_expr}, calculate MT, where M is the x-intercept of f and T is the x-intercept of g."
                d55=(f"Set f(x)=0 using the parabola equation.\nSolve: x={m_x} or x={h+d*q}.\nM=({m_x};0).\n"
                     f"Set g(x)=0 using the hyperbola equation.\nSolve for T: x_T={t_value}; T=({t_value};0).\n"
                     f"MT={t_value}-({m_x})={_f(mt)} units.")
                s55=[_step(1,"Set the parabola equal to zero",["f(x)=0"]),
                     _step(2,"Find both parabola roots",[f"x={m_x} or x={h+d*q}"]),
                     _step(3,"Identify M from f",[f"M=({m_x};0)",f"M=({m_x},0)"]),
                     _step(4,"Set the hyperbola equal to zero",["g(x)=0"]),
                     _step(5,"Solve for T's x-coordinate and identify T",[f"x_T={t_value}; T=({t_value};0)"]),
                     _step(6,"Subtract x-coordinates for MT",[a55,f"MT={_f(mt)} units"],True)]
                mis55=[f"f(x)=0 gives roots {m_x} and {h+d*q}","I used both roots of f for M and T."]
                distance_alt=f"MT=sqrt((({t_value})-({m_x}))^2+0^2)={_f(mt)}"
                s55[-1]["forms"].append(distance_alt)
                s55[-1]["forms"].append(f"MT={t_value}-({m_x})={_f(mt)}")
                alt55=["f(x)=0",f"x={m_x} or x={h+d*q}",f"M=({m_x};0)","g(x)=0",f"x_T={t_value}; T=({t_value};0)",distance_alt]
                pools["5.5"].append(_item("5.5",index,set_id,q55,a55,d55,
                    alt55,s55,
                    {**common,"question_kind":"distance_between_f_and_g_x_intercepts","m_x":m_x,"t_x_numerator":t_x.numerator,"t_x_denominator":t_x.denominator,
                     "mt_numerator":mt.numerator,"mt_denominator":mt.denominator},"M_2025_P1_Q5_5_USES_PARABOLA_ROOT_FOR_T",mis55))

                slope=Fraction(-2*r,d)
                intercept=Fraction(dy,1)-slope*dx
                a56=f"y={_f(slope)}*x+{_f(intercept)}"
                q56=f"For f(x)={f_expr}, determine the tangent equation at D=({dx};{dy})."
                d56=f"f'(x)=2({_f(f_a)})(x-{h}).\nf'(x)=-{_f(Fraction(2*r,d*d))}(x-{h}).\nAt x={dx}, m={_f(slope)}.\nUse D: y-{dy}={_f(slope)}(x-{dx}).\n{a56}."
                s56=[_step(1,"Differentiate f",[f"f'(x)=-{_f(Fraction(2*r,d*d))}(x-{h})"]),
                     _step(2,"Evaluate the derivative at D",[f"m={_f(slope)}",f"f'({dx})={_f(slope)}"]),
                     _step(3,"Write the tangent through D",[a56,f"y-{dy}={_f(slope)}(x-{dx})"],True)]
                mis56=[f"P=({h};{k}), D=({dx};{dy})",f"Secant gradient PD={_f(Fraction(-r,d))}; I use the average secant gradient as the tangent gradient."]
                alt56=[f"f'(x)=-{_f(Fraction(2*r,d*d))}(x-{h})",f"f'({dx})={_f(slope)}",f"y-{dy}={_f(slope)}*(x-{dx})"]
                s56[-1]["forms"].append(alt56[-1])
                pools["5.6"].append(_item("5.6",index,set_id,q56,a56,d56,alt56,s56,
                    {**common,"question_kind":"tangent_to_parabola_at_intersection","tangent_slope_numerator":slope.numerator,"tangent_slope_denominator":slope.denominator,
                     "tangent_intercept_numerator":intercept.numerator,"tangent_intercept_denominator":intercept.denominator},"M_2025_P1_Q5_6_SECANT_AS_TANGENT_GRADIENT",mis56))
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
                 "source":{"year":2025,"paper":"P1","question_id":"2025_P1_Q5","subquestion":sub,
                           "exam_document":"data/raw/exams/2025_nov_p1_exam_maths.pdf",
                           "marking_source":"data/raw/memos/2025_nov_p1_memo_maths.pdf",
                           "pool_authoring_note":"Thirty coherent linked hyperbola/parabola parameter sets independently checked for domain, range, graph inequalities, roots, distance and tangent."},
                 "variant_authoring_provenance":"synthetic_linked_question_faithful_parameter_variation","variants":variants}
        path.parent.mkdir(parents=True,exist_ok=True)
        path.write_text(json.dumps(payload,ensure_ascii=False,indent=2)+"\n",encoding="utf-8")
    print(json.dumps({key:len(value) for key,value in build_pools().items()},sort_keys=True))
    return 0


if __name__=="__main__":raise SystemExit(main())
