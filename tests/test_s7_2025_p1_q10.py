from __future__ import annotations

import json
import tempfile
from pathlib import Path

from src.tutor.diagnosis import diagnose
from src.tutor.learner_store import open_store
from src.tutor.question_loader import load_year_questions
from src.tutor.step_grader import load_steps
from src.tutor.teaching_objectives import find_for
from src.tutor.whole_paper_quality_gate import ROOT, _run_cli_objective_smokes, _run_exact_variant_scenarios, _validate_variant_package


SUBS=("10.1","10.2")
MIDS={
    "10.1":("M_2025_P1_Q10_1_OMITS_SECOND_SIDE","M_2025_P1_Q10_1_USES_CIRCUMFERENCE_AS_RADIUS"),
    "10.2":("M_2025_P1_Q10_2_SETS_VOLUME_TO_ZERO","M_2025_P1_Q10_2_KEEPS_ZERO_CRITICAL_POINT"),
}


def test_q10_original_formula_answers_and_mark_totals():
    problems={problem.problem_id:problem for problem in load_year_questions(2025,paper="P1")}
    assert problems["2025_P1_Q10.1"].expected_answer=="V = 25x^2/(4pi) - x^3/(4pi)"
    assert problems["2025_P1_Q10.2"].expected_answer=="x = 50/3"
    assert (ROOT/"data/processed/diagrams/pages/2025_P1_p10.png").is_file()
    marks=load_steps(ROOT/"data/processed/memo_step_marks/memo_step_marks_2025_P1.csv")
    assert [sum(row["marks"] for row in marks[f"2025_P1_Q{sub}"]) for sub in SUBS]==[3,3]
    playbook=json.loads((ROOT/"data/processed/tutor/playbooks/2025_P1_Q10.json").read_text(encoding="utf-8"))["subquestions"]
    assert all(playbook[sub]["teaching_objective_ids"] for sub in SUBS)
    assert playbook["10.1"]["memo_marks"]==["1 mark for h=25-x from 2x+2h=50","1 mark for r=x/(2*pi)","1 mark for substituting into cylinder volume and simplifying"]


def test_q10_visible_errors_and_correct_controls():
    problems={problem.problem_id:problem for problem in load_year_questions(2025,paper="P1")}
    supported={
        "10.1":[
            ("M_2025_P1_Q10_1_OMITS_SECOND_SIDE",["Perimeter=x+h=50","h=25-x"]),
            ("M_2025_P1_Q10_1_USES_CIRCUMFERENCE_AS_RADIUS",["x is the circumference","I use r=x directly in V=pi*r^2*h"]),
        ],
        "10.2":[
            ("M_2025_P1_Q10_2_SETS_VOLUME_TO_ZERO",["V(x)=0","I solve the volume equation for zero instead of differentiating"]),
            ("M_2025_P1_Q10_2_KEEPS_ZERO_CRITICAL_POINT",["V'(x)=0 gives x=0 or x=50/3","I select x=0 as the maximum volume"]),
        ],
    }
    correct={
        "10.1":["2x+2h=50","h=25-x","x=2*pi*r so r=x/(2*pi)","V=25x^2/(4*pi)-x^3/(4*pi)"],
        "10.2":["V'(x)=x(50-3x)/(4*pi)","x=0 or x=50/3","12.5<x<25 so select x=50/3"]
    }
    for sub in SUBS:
        problem=problems[f"2025_P1_Q{sub}"]
        for mid,lines in supported[sub]:
            result=diagnose(problem.skill_id,";".join(lines),problem.expected_answer,prompt=problem.prompt,question_id=problem.problem_id,learner_lines=lines)
            assert result.misconception_id==mid,(sub,mid,result)
            assert find_for(mid,question_id=problem.problem_id)
        result=diagnose(problem.skill_id,";".join(correct[sub]),problem.expected_answer,prompt=problem.prompt,question_id=problem.problem_id,learner_lines=correct[sub])
        assert result.misconception_id is None,(sub,result)
        assert diagnose(problem.skill_id,"wrong final only",problem.expected_answer,prompt=problem.prompt,question_id=problem.problem_id,learner_lines=["wrong final only"]).misconception_id is None


def test_q10_variant_pools_are_exact_and_symbolically_verified():
    problems={problem.problem_id:problem for problem in load_year_questions(2025,paper="P1")}
    set_ids=None
    for sub in SUBS:
        path=ROOT/"data/processed/tutor/variant_pools"/f"2025_P1_Q{sub}_pool.json"
        variants=json.loads(path.read_text(encoding="utf-8"))["variants"]
        assert len(variants)==30 and len({item["variant_question"] for item in variants})==30
        current={item["variant_set_id"] for item in variants}
        set_ids=current if set_ids is None else set_ids & current
        problem=problems[f"2025_P1_Q{sub}"]
        for item in variants:
            assert item["source_year"]==2025 and item["source_paper"]=="P1"
            assert item["source_question_id"]=="2025_P1_Q10" and item["source_subquestion"]==sub
            assert item["skill_id"]==problem.skill_id
            result=_validate_variant_package(item,year=2025,paper="P1",subquestion=sub,path_year=2025,path_paper="P1",problem=problem)
            assert result["identity_status"]=="YEAR_SCOPED_BY_FILENAME"
            assert result["mathematics"]["status"]=="VALIDATED",(sub,item["variant_id"],result["mathematics"])
            assert result["tutor_answer_comparator_status"]=="PASS"
            assert result["demonstration_status"]=="VALIDATED",(sub,item["variant_id"],result["demonstration_reason"])
            assert result["marking_status"]=="VALIDATED"
    assert len(set_ids)==30


def test_q10_variant_tutoring_teaches_and_records_synthetic_evidence():
    with tempfile.TemporaryDirectory(prefix="methodmarker-s7-2025-q10-") as temp:
        store=open_store(Path(temp)/"synthetic.sqlite")
        try:
            report=_run_exact_variant_scenarios(2025,"P1",store,only_subquestions=set(SUBS))
            assert report["failure_count"]==0,report["failures"][:8]
            assert report["scenario_count"]==420
            for sub in SUBS:
                row=report["per_question"][f"2025_P1_Q{sub}"]
                assert row["correct_answers_accepted"]==30
                assert row["valid_alternatives_accepted"]==30
                assert row["supported_misconceptions_recognized"]>=60
                assert row["unsupported_work_not_misdiagnosed"]>=60
                assert row["variant_teaching_delivered_and_linked"]>=30
                assert row["variant_teaching_probes_correct"]>=30
            attempts=store.conn.execute("SELECT attempt_id FROM attempt").fetchall()
            assert len(attempts)==420
            assert all(store.get_attempt_provenance(row[0])=="synthetic" for row in attempts)
        finally:store.close()


def test_actual_cli_q10_teaching_probe_and_variant_retry():
    targets={f"2025_P1_Q{sub}" for sub in SUBS}
    report=_run_cli_objective_smokes([2025],"P1",only_question_ids=targets)
    cases={row["question_id"]:row for row in report["cases"]}
    assert set(cases)==targets
    assert all(row["status"]=="PASS" for row in cases.values()),cases
    assert all(row["attempt_link_matches"] and row["version_hash_present"] and row["probe_correct"] for row in cases.values())
    assert all(row["retry_status"]=="PASS" and row["variant_attempt_provenance"]==["synthetic"] for row in cases.values())
