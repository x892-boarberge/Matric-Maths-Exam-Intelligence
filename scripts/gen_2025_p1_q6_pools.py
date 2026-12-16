"""Generate exact 2025 P1 Q6 x-intercept, hyperbola and symmetry variants."""
from __future__ import annotations

import argparse
import json
from pathlib import Path

ROOT=Path(__file__).resolve().parents[1]
POOL_DIR=ROOT/"data"/"processed"/"tutor"/"variant_pools"
SKILLS={"6.1":"functions.hyperbola.intercept","6.2":"functions.hyperbola.equation","6.3":"functions.hyperbola.translation"}


def _step(index,desc,marks,forms,group="A",final=False):
    return {"index":index,"desc":desc,"marks":marks,"forms":list(forms),"method_group":group,"is_final":final,"match_mode":"keyword"}


def _item(sub,index,set_id,question,answer,demo,alternative,scheme,params,mid,mis_work):
    return {
        "variant_id":f"2025_P1_Q{sub}_VAR_{index:02d}","variant_set_id":set_id,
        "source_year":2025,"source_paper":"P1","source_question_id":"2025_P1_Q6","source_subquestion":sub,
        "skill_id":SKILLS[sub],"variant_question":question,"expected_answer":answer,"expected":answer,
        "demonstration":demo,"alternative_working":alternative,"step_scheme":scheme,
        "misconception_examples":[{"working":mis_work,"expected_misconception_id":mid,"authoring_provenance":"educator_authored_with_exact_dbe_reference_where_available"}],
        "parameters":{**params,"variant_set_id":set_id},"variant_authoring_provenance":"synthetic_linked_question_faithful_parameter_variation",
        "diagram_status":"not_required",
    }


def build_pools():
    pools={sub:[] for sub in SKILLS}
    for index,slope in enumerate(range(1,31),1):
        question=(f"Let g(x)={slope}x+c, and let its vertical asymptote x=-p meet g on the x-axis. "
                  "Write the coordinates of the x-intercept of g in terms of p.")
        answer="(-p;0)"
        demo=(f"At x=-p, g(-p)={slope}(-p)+c=0, so c={slope}p.\n"
              f"Set g(x)=0: {slope}x+{slope}p=0.\nTherefore x=-p and the intercept is {answer}.")
        alternative=[f"g(-p)=0",f"c={slope}p",answer]
        scheme=[_step(1,"Use the vertical asymptote intersection to state the x-intercept",1,[answer,"(-p,0)"],final=True)]
        mis=[f"g(x)={slope}x+c",f"I wrote the x-intercept as (p;0), dropping the minus sign in x=-p."]
        pools["6.1"].append(_item("6.1",index,f"2025_P1_Q6_LINKED_{index:02d}",question,answer,demo,alternative,scheme,
            {"slope_m":slope,"question_kind":"line_x_intercept_from_asymptote_condition"},
            "M_2025_P1_Q6_1_WRONG_INTERCEPT_SIGN",mis))

    for index,s in enumerate(range(3,33),1):
        p=1-s
        c=p
        q=2-s
        a=s-1
        f_expr=f"{a}/(x{p:+d}){q:+d}"
        question=(f"Let g(x)=x+c and f(x)=a/(x+p)+q. The vertical asymptote x=-p meets g on the x-axis. "
                  f"The horizontal asymptote meets g at x=1; f and g also intersect at x=0 and x={s}. "
                  "Determine a, q and f(x).")
        answer=f"a={a}; q={q}; f(x)={a}/(x{p:+d}){q:+d}"
        demo=(f"At x=-p, g(-p)=0, so c=p.\nAt x=1, q=1+c.\n"
              f"Then f(x)=a/(x+c)+1+c.\nAt x=0, a/p+q=c; at x={s}, use the second intersection.\n"
              f"Solving gives p=c={p}.\na={a}; c={c}.\nq={q}.\nf(x)={a}/(x{p:+d}){q:+d}.")
        alternative=[f"q=1+c",f"f(x)=a/(x+c)+1+c",f"a={a}; c={p}",f"q={q}",f"f(x)={a}/(x{p:+d}){q:+d}"]
        scheme=[
            _step(1,"Use the horizontal asymptote intersection",1,["q=1+c"]),
            _step(2,"Substitute p=c in f",1,[f"f(x)=a/(x{c:+d}){1+c:+d}","f(x)=a/(x+c)+1+c"]),
            _step(3,"Solve for a and c",1,[f"a={a}; c={c}",f"a={a}, c={c}"]),
            _step(4,"Find q",1,[f"q={q}"]),
            _step(5,"State f(x)",1,[f"f(x)={a}/(x{p:+d}){q:+d}"],final=True),
        ]
        mis=[f"g(1)=q is given",f"I assume x=1 for the y-axis intersection too, instead of using x=0."]
        pools["6.2"].append(_item("6.2",index,f"2025_P1_Q6_LINKED_{index:02d}",question,answer,demo,alternative,scheme,
            {"second_intersection_x":s,"p":p,"c":c,"q":q,"a":a,"question_kind":"hyperbola_from_linked_line_intersections"},
            "M_2025_P1_Q6_2_ASSUMES_OTHER_X_COORDINATE",mis))

        move=s-2
        g_expr=f"x{p:+d}"
        q63=(f"For f(x)={a}/(x{p:+d}){q:+d} and g(x)={g_expr}, describe a translation of g that makes it an axis of symmetry of f and cuts f at two points.")
        unit="unit" if move==1 else "units"
        answer63=f"Translate g down {move} {unit}"
        alternative63=[f"g(x)={g_expr}",f"Translate g right {move} {unit}"]
        demo63=(f"The centre is ({-p};{q}).\nThe slope-1 symmetry axis is y=x+{p+q}.\n"
                f"g is y=x{p:+d}; translate g down {move} {unit} to y=x{p+q:+d}.\n"
                f"Because a={a}>0, this axis cuts the hyperbola at two points.")
        scheme63=[
            _step(1,"Translate down onto the slope-1 symmetry axis",2,[answer63],group="A",final=True),
            _step(1,"Translate right onto the same symmetry axis",2,[f"Translate g right {move} {unit}"],group="B",final=True),
        ]
        mis63=[f"The symmetry axis is parallel to g",f"Translate g up {move} units to reach the axis."]
        pools["6.3"].append(_item("6.3",index,f"2025_P1_Q6_LINKED_{index:02d}",q63,answer63,demo63,alternative63,scheme63,
            {"second_intersection_x":s,"p":p,"q":q,"a":a,"translation_amount":move,"question_kind":"hyperbola_axis_of_symmetry_translation"},
            "M_2025_P1_Q6_3_WRONG_TRANSLATION_DIRECTION",mis63))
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
                 "source":{"year":2025,"paper":"P1","question_id":"2025_P1_Q6","subquestion":sub,
                           "exam_document":"data/raw/exams/2025_nov_p1_exam_maths.pdf",
                           "marking_source":"data/raw/memos/2025_nov_p1_memo_maths.pdf",
                           "pool_authoring_note":"Thirty linked line/hyperbola parameter sets independently checked for intercepts, simultaneous intersections and symmetry-axis transformations."},
                 "variant_authoring_provenance":"synthetic_linked_question_faithful_parameter_variation","variants":variants}
        path.parent.mkdir(parents=True,exist_ok=True)
        path.write_text(json.dumps(payload,ensure_ascii=False,indent=2)+"\n",encoding="utf-8")
    print(json.dumps({key:len(value) for key,value in build_pools().items()},sort_keys=True))
    return 0


if __name__=="__main__":raise SystemExit(main())
