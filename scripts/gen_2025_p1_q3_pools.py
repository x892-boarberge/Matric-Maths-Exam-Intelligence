"""Generate 30 linked 2025 P1 Q3 torpedo-sequence variants."""
from __future__ import annotations

import argparse
import json
from pathlib import Path

ROOT=Path(__file__).resolve().parents[1]
POOL_DIR=ROOT/"data"/"processed"/"tutor"/"variant_pools"
SKILLS={"3.1":"sequences.quadratic.term","3.2":"sequences.quadratic.general","3.3":"sequences.quadratic.term","3.4":"sequences.quadratic.n"}


def _step(index,desc,marks,forms,group="A",final=False):
    return {"index":index,"desc":desc,"marks":marks,"forms":list(forms),"method_group":group,"is_final":final,"match_mode":"keyword"}


def _item(sub,index,set_id,question,answer,demo,alternative,scheme,params,mid,mis_work):
    return {
        "variant_id":f"2025_P1_Q{sub}_SET_{index:02d}","variant_set_id":set_id,
        "source_year":2025,"source_paper":"P1","source_question_id":"2025_P1_Q3",
        "source_subquestion":sub,"skill_id":SKILLS[sub],
        "variant_question":question,"expected_answer":answer,"expected":answer,
        "demonstration":demo,"alternative_working":alternative,"step_scheme":scheme,
        "misconception_examples":[{"working":mis_work,"expected_misconception_id":mid,
                                    "authoring_provenance":f"educator_authored_from_dbe_diagnostic_2025_P1_Q3_{sub}"}],
        "parameters":{**params,"variant_set_id":set_id},"diagram_status":"not_required",
        "variant_authoring_provenance":"synthetic_question_faithful_parameter_variation",
    }


def build_pools():
    pools={sub:[] for sub in SKILLS}
    for index in range(1,31):
        b=12+2*(index-1)
        c=-1
        t1=b-2; t2=2*b-5; t3=3*b-10; t4=4*b-17; t5=5*b-26
        d1=b-3;d2=b-5;d3=b-7;d4=b-9
        set_id=f"2025_P1_Q3_LINKED_{index:02d}"
        common={"linear_coefficient":b,"constant":c,"t1":t1,"t2":t2,"t3":t3,"t4":t4,"t5":t5,
                "first_difference_1":d1,"first_difference_2":d2,"first_difference_3":d3,"first_difference_4":d4,
                "vertex_time":b//2,"maximum_depth":b*b//4-1,"second_time_for_t3":b-3}

        q31=(f"At the ends of seconds 1, 2 and 3, the torpedo depths are {t1} m, {t2} m and {t3} m. "
             "Use the first-difference pattern to calculate the depth at the end of 5 seconds.")
        a31=f"T_5={t5}"
        d31=f"T_1={t1}, T_2={t2}, T_3={t3}.\nFirst differences: {d1}, {d2}; second difference=-2.\nContinue: {d3}, {d4}.\nT_4={t3}+{d3}={t4}; T_5={t4}+{d4}={t5}."
        s31=[
            _step(1,"Extend the first differences",1,[f"First differences: {d1}, {d2}",f"{d1}, {d2}, {d3}, {d4}"]),
            _step(2,"Calculate T5",1,[a31,str(t5)],final=True),
            _step(1,"Use the constant second difference to find the next two differences",1,[f"second difference=-2; next differences {d3}, {d4}"],group="B"),
            _step(2,"Add both differences to T3",1,[f"T_5={t3}+{d3}+{d4}={t5}",a31],group="B",final=True),
        ]
        pools["3.1"].append(_item("3.1",index,set_id,q31,a31,d31,
            [f"second difference=-2; next differences {d3}, {d4}",f"T_5={t3}+{d3}+{d4}={t5}",a31],s31,common,
            "M_2025_P1_Q3_1_DIFFERENCE_SIGN",
            [f"T_1={t1}, T_2={t2}, T_3={t3}",
             f"First differences: -{d1}, -{d2} (using T1-T2 and T2-T3)",
             f"Continue the reversed differences: T_5={t3}-{d3}-{d4}={t3-d3-d4}"]))

        q32=f"The torpedo depths are T1={t1}, T2={t2}, T3={t3}. Show that T_n=-n^2+{b}n-1."
        a32=f"T_n=-n^2+{b}n-1"
        d32=("Second difference=-2.\n2a=-2; a=-1.\n"
             f"T2-T1={d1}=3a+b.\n3(-1)+b={d1}; b={b}.\n"
             f"T1={t1}=a+b+c.\n-1+{b}+c={t1}; c=-1.\n{a32}.")
        s32=[
            _step(1,"Find a from the second difference",1,["2a=-2; a=-1"]),
            _step(2,"Use T2-T1=3a+b",1,[f"3(-1)+b={d1}; b={b}"]),
            _step(3,"Use T1=a+b+c and state the formula",1,[f"-1+{b}+c={t1}; c=-1",a32],final=True),
            _step(1,"Find a from the second difference",1,["2a=-2; a=-1"],group="B"),
            _step(2,"Use the first difference",1,[f"3(-1)+b={d1}; b={b}"],group="B"),
            _step(3,"Substitute T1 to find c",1,[f"-1+{b}+c={t1}; c=-1; {a32}"],group="B",final=True),
        ]
        pools["3.2"].append(_item("3.2",index,set_id,q32,a32,d32,
            ["2a=-2; a=-1",f"3(-1)+b={d1}; b={b}",f"T_n=-n^2+{b}n-1"],s32,common,
            "M_2025_P1_Q3_2_WRONG_FIRST_DIFFERENCE_INDEX",
            [f"second difference=-2; 2a=-2",f"2a+b={d1}"]))

        vertex=b//2;maximum=b*b//4-1
        a33=f"n={vertex}; maximum depth={maximum} m"
        q33=f"Given T_n=-n^2+{b}n-1, calculate the maximum depth reached."
        d33=f"The quadratic opens downward.\nn=-b/(2a)=-{b}/(2(-1))={vertex}.\nT_{vertex}=-({vertex})^2+{b}({vertex})-1={maximum} m.\nT_{vertex}={maximum} m.\n{a33}."
        s33=[
            _step(1,"Find the vertex time",1,[f"n={vertex}","n=-b/(2a)",f"n=-{b}/(2(-1))={vertex}"]),
            _step(2,"Substitute the time into Tn",1,[f"T_{vertex}={maximum}",f"maximum depth={maximum}"]),
            _step(3,"State the maximum depth with units",1,[a33],final=True),
            _step(1,"Differentiate Tn and set T'n=0",1,[f"-2n+{b}=0; n={vertex}"],group="B"),
            _step(2,"Substitute into Tn",1,[f"T_{vertex}={maximum}"],group="B"),
            _step(3,"State the maximum depth",1,[a33],group="B",final=True),
        ]
        pools["3.3"].append(_item("3.3",index,set_id,q33,a33,d33,
            [f"n={vertex}",f"maximum time is {vertex} seconds; depth={maximum} m",a33],s33,common,
            "M_2025_P1_Q3_3_STOPS_AT_TIME",
            [f"n={vertex}",f"maximum time is {vertex} seconds"]))

        second=b-3
        a34=f"n={second} seconds"
        q34=f"Given T_n=-n^2+{b}n-1, find when the depth T3={t3} m occurs for the second time."
        d34=f"Set T_n={t3}: -n^2+{b}n-1={t3}.\n(n-3)(n-{second})=0, so n=3 or n={second}.\nThe first time is n=3, so the second time is n={second} seconds."
        s34=[
            _step(1,"Solve Tn=T3 for both times",1,[f"n=3 or n={second}"]),
            _step(2,"Select the second time",1,[f"second time is n={second}",f"n={second} is the second time",f"later root is n={second}"],final=True),
            _step(1,"Use symmetry about the vertex",1,[f"vertex n={vertex}; reflected time n={second}"],group="B"),
            _step(2,"State the second time",1,[f"second time is n={second}",f"n={second} is the second time",f"later root is n={second}"],group="B",final=True),
        ]
        pools["3.4"].append(_item("3.4",index,set_id,q34,a34,d34,
            [f"n=3 or n={second}",f"The second time is n={second} seconds."],s34,common,
            "M_2025_P1_Q3_4_BOTH_ROOTS_NOT_SECOND",
            [f"n=3 or n={second}",f"both are the answers"]))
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
                raise SystemExit(f"Refusing to overwrite a pool not owned by this S7 generator: {path}")
        payload={"schema_version":1,"pool_id":f"2025_P1_Q{sub}_S7",
                 "source":{"year":2025,"paper":"P1","question_id":"2025_P1_Q3","subquestion":sub,
                           "exam_document":"data/raw/exams/2025_nov_p1_exam_maths.pdf",
                           "marking_source":"data/raw/memos/2025_nov_p1_memo_maths.pdf",
                           "pool_authoring_note":"Thirty linked quadratic torpedo-depth patterns with independently recomputed terms, vertices and second-time roots."},
                 "variant_authoring_provenance":"synthetic_question_faithful_parameter_variation","variants":variants}
        path.parent.mkdir(parents=True,exist_ok=True)
        path.write_text(json.dumps(payload,ensure_ascii=False,indent=2)+"\n",encoding="utf-8")
    print(json.dumps({k:len(v) for k,v in build_pools().items()},sort_keys=True))
    return 0


if __name__=="__main__":raise SystemExit(main())
