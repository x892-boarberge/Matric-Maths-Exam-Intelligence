"""Generate exact 2025 P1 Q4.5 inverse-exponential graph-feature variants."""
from __future__ import annotations

import argparse
import json
from pathlib import Path

ROOT=Path(__file__).resolve().parents[1]
POOL_DIR=ROOT/"data"/"processed"/"tutor"/"variant_pools"
SKILL="functions.log.sketch"


def _step(index,desc,marks,forms,group="A",final=False):
    return {"index":index,"desc":desc,"marks":marks,"forms":list(forms),"method_group":group,"is_final":final,"match_mode":"keyword"}


def build_pool(count=30):
    variants=[]
    for index in range(1,count+1):
        base=index+1
        set_id=f"2025_P1_Q4_5_GRAPH_{index:02d}"
        question=(f"For f(x)=log base 1/{base} of x, sketch f-inverse. "
                  "Indicate the intercepts, one other point and the asymptote.")
        answer=f"decreasing exponential; y=0; y-intercept (0;1); point (-1;{base}); no x-intercept"
        demo=(f"Swap x and y: x=log base 1/{base} of y.\n"
              f"Convert to exponential form: y=(1/{base})^x.\n"
              f"Y-intercept: (0;1).\nOther point: (-1;{base}).\n"
              "Horizontal asymptote: y=0; no x-intercept.\n"
              "The graph is a decreasing exponential. Since 0<1/base<1, it decreases as x increases and stays above y=0.")
        scheme=[
            _step(1,"Draw decreasing exponential with horizontal asymptote y=0",1,["decreasing exponential","horizontal asymptote y=0"]),
            _step(2,"Mark the y-intercept",1,["(0;1)","y-intercept (0;1)"]),
            _step(3,"Mark one other point",1,[f"(-1;{base})",f"point (-1;{base})"],final=True),
            _step(1,"Write the inverse exponential and its direction",1,[f"y=(1/{base})^x","decreasing exponential"],group="B"),
            _step(2,"Mark the key points",1,[f"(0;1) and (-1;{base})",f"y-intercept (0;1)"],group="B"),
            _step(3,"State the asymptote and no x-intercept",1,["y=0; no x-intercept","horizontal asymptote y=0"],group="B",final=True),
        ]
        variants.append({
            "variant_id":f"2025_P1_Q4.5_GRAPH_{index:02d}",
            "variant_set_id":set_id,
            "source_year":2025,"source_paper":"P1","source_question_id":"2025_P1_Q4",
            "source_subquestion":"4.5","skill_id":SKILL,
            "variant_question":question,"expected_answer":answer,"expected":answer,
            "demonstration":demo,
            "alternative_working":[f"y=(1/{base})^x","decreasing exponential",f"(0;1) and (-1;{base})","horizontal asymptote y=0; no x-intercept"],
            "step_scheme":scheme,
            "misconception_examples":[{
                "working":[f"points (0;1) and (-1;{base})","the inverse curve increases to the right"],
                "expected_misconception_id":"M_2025_P1_Q4_5_GRAPH_SHAPE",
                "authoring_provenance":"educator_hypothesis_from_documented_dbe_q4_5_shape_error",
            }],
            "parameters":{"base_denominator":base,"y_intercept":[0,1],"additional_point":[-1,base],"horizontal_asymptote":0,"inverse_is_decreasing":True,"variant_set_id":set_id},
            "diagram_status":"required",
            "diagram_spec":{"curve":f"y=(1/{base})^x","points":[[0,1],[-1,base]],"horizontal_asymptote":0,"x_intercepts":[]},
            "variant_authoring_provenance":"synthetic_question_faithful_parameter_variation",
        })
    return variants


def main(argv=None):
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--refresh-generated",action="store_true")
    args=parser.parse_args(argv)
    path=POOL_DIR/"2025_P1_Q4.5_pool.json"
    variants=build_pool()
    if path.exists():
        old=json.loads(path.read_text(encoding="utf-8"))
        if not args.refresh_generated or old.get("pool_id")!="2025_P1_Q4.5_S7":
            raise SystemExit(f"Refusing to overwrite a pool not owned by this S7 generator: {path}")
    payload={
        "schema_version":1,"pool_id":"2025_P1_Q4.5_S7",
        "source":{"year":2025,"paper":"P1","question_id":"2025_P1_Q4","subquestion":"4.5",
                  "exam_document":"data/raw/exams/2025_nov_p1_exam_maths.pdf",
                  "marking_source":"data/raw/memos/2025_nov_p1_memo_maths.pdf",
                  "pool_authoring_note":"Thirty inverse-log graph feature sets, checked against y=(1/base)^x."},
        "variant_authoring_provenance":"synthetic_question_faithful_parameter_variation",
        "variants":variants,
    }
    path.parent.mkdir(parents=True,exist_ok=True)
    path.write_text(json.dumps(payload,ensure_ascii=False,indent=2)+"\n",encoding="utf-8")
    print(json.dumps({"pool":path.name,"variants":len(variants)}))
    return 0


if __name__=="__main__":
    raise SystemExit(main())
