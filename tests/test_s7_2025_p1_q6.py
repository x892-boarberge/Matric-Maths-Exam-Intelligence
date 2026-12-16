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


SUBS=("6.1","6.2","6.3")
MIDS={
    "6.1":"M_2025_P1_Q6_1_WRONG_INTERCEPT_SIGN",
    "6.2":"M_2025_P1_Q6_2_ASSUMES_OTHER_X_COORDINATE",
    "6.3":"M_2025_P1_Q6_3_WRONG_TRANSLATION_DIRECTION",
}


def _memo_total(rows):
    groups={}
    for row in rows:
        groups.setdefault(row["method_group"],0)
        groups[row["method_group"]]+=row["marks"]
    return max(groups.values(),default=0)


def test_q6_original_answers_mark_totals_and_alternative_transform_paths():
    problems={problem.problem_id:problem for problem in load_year_questions(2025,paper="P1")}
    expected={"2025_P1_Q6.1":"(-p; 0)","2025_P1_Q6.2":"a=2; q=-1; f(x)=2/(x-2)-1","2025_P1_Q6.3":"1 unit down"}
    assert {qid:problems[qid].expected_answer for qid in expected}==expected
    template=json.loads((ROOT/"data/processed/tutor/question_templates/template_2025_P1_Q6.json").read_text(encoding="utf-8"))
    template_marks={item["n"]:item["marks"] for item in template["subquestions"]}
    assert template_marks["6.3"]==2
    assert sum(template_marks.values())==8
    assert (ROOT/"data/processed/diagrams/pages/2025_P1_p07.png").is_file()
    marks=load_steps(ROOT/"data/processed/memo_step_marks/memo_step_marks_2025_P1.csv")
    assert [_memo_total(marks[qid]) for qid in expected]==[1,5,2]
    q63_groups={row["method_group"] for row in marks["2025_P1_Q6.3"]}
    assert q63_groups=={"A","B"}
    assert all(sum(row["marks"] for row in marks["2025_P1_Q6.3"] if row["method_group"]==group)==2 for group in q63_groups)


def test_q6_working_rules_and_no_guess_diagnoses():
    problems={problem.problem_id:problem for problem in load_year_questions(2025,paper="P1")}
    supported={
        "6.1":["vertical asymptote x=-p","x-intercept=(p;0)"],
        "6.2":["g(1)=q","I assume x=1 for the y-axis intersection too"],
        "6.3":["symmetry axis is parallel to g","translate g up 1 unit"],
    }
    correct={
        "6.1":["vertical asymptote x=-p","x-intercept=(-p;0)"],
        "6.2":["c=p; q=1+c","at x=0 use the y-axis intersection","at x=3 use the second intersection","a=2; q=-1; f(x)=2/(x-2)-1"],
        "6.3":["centre (2;-1), slope-1 symmetry axis y=x-3","translate g down 1 unit or right 1 unit"],
    }
    for sub in SUBS:
        problem=problems[f"2025_P1_Q{sub}"]
        result=diagnose(problem.skill_id,";".join(supported[sub]),problem.expected_answer,prompt=problem.prompt,question_id=problem.problem_id,learner_lines=supported[sub])
        assert result.misconception_id==MIDS[sub],(sub,result)
        assert find_for(MIDS[sub],question_id=problem.problem_id)
        result=diagnose(problem.skill_id,";".join(correct[sub]),problem.expected_answer,prompt=problem.prompt,question_id=problem.problem_id,learner_lines=correct[sub])
        assert result.misconception_id is None,(sub,result)
        assert diagnose(problem.skill_id,"wrong final only",problem.expected_answer,prompt=problem.prompt,question_id=problem.problem_id,learner_lines=["wrong final only"]).misconception_id is None


def test_q6_linked_pools_have_exact_identity_and_independent_math():
    problems={problem.problem_id:problem for problem in load_year_questions(2025,paper="P1")}
    set_ids=None
    for sub in SUBS:
        path=ROOT/"data/processed/tutor/variant_pools"/f"2025_P1_Q{sub}_pool.json"
        variants=json.loads(path.read_text(encoding="utf-8"))["variants"]
        assert len(variants)==30 and len({item["variant_question"] for item in variants})==30
        current={item["variant_set_id"] for item in variants}
        set_ids=current if set_ids is None else set_ids & current
        assert len(current)==30
        problem=problems[f"2025_P1_Q{sub}"]
        for item in variants:
            assert item["source_year"]==2025 and item["source_paper"]=="P1"
            assert item["source_question_id"]=="2025_P1_Q6" and item["source_subquestion"]==sub
            assert item["skill_id"]==problem.skill_id
            result=_validate_variant_package(item,year=2025,paper="P1",subquestion=sub,path_year=2025,path_paper="P1",problem=problem)
            assert result["identity_status"]=="YEAR_SCOPED_BY_FILENAME"
            assert result["mathematics"]["status"]=="VALIDATED",(sub,item["variant_id"],result["mathematics"])
            assert result["tutor_answer_comparator_status"]=="PASS"
            assert result["demonstration_status"]=="VALIDATED",(sub,item["variant_id"],result["demonstration_reason"])
            assert result["marking_status"]=="VALIDATED"
    assert len(set_ids)==30


def test_q6_variant_tutoring_delivery_probes_and_synthetic_records():
    with tempfile.TemporaryDirectory(prefix="methodmarker-s7-2025-q6-") as temp:
        store=open_store(Path(temp)/"synthetic.sqlite")
        try:
            report=_run_exact_variant_scenarios(2025,"P1",store,only_subquestions=set(SUBS))
            assert report["failure_count"]==0,report["failures"][:8]
            assert report["scenario_count"]==540
            for sub in SUBS:
                row=report["per_question"][f"2025_P1_Q{sub}"]
                assert row["correct_answers_accepted"]==30
                assert row["valid_alternatives_accepted"]==30
                assert row["supported_misconceptions_recognized"]==30
                assert row["unsupported_work_not_misdiagnosed"]>=60
                assert row["variant_teaching_delivered_and_linked"]>=30
                assert row["variant_teaching_probes_correct"]>=30
            attempts=store.conn.execute("SELECT attempt_id FROM attempt").fetchall()
            assert len(attempts)==540
            assert all(store.get_attempt_provenance(row[0])=="synthetic" for row in attempts)
        finally:store.close()


def test_actual_cli_q6_teaching_probe_and_variant_retry():
    targets={f"2025_P1_Q{sub}" for sub in SUBS}
    report=_run_cli_objective_smokes([2025],"P1",only_question_ids=targets)
    cases={row["question_id"]:row for row in report["cases"]}
    assert set(cases)==targets
    assert all(row["status"]=="PASS" for row in cases.values()),cases
    assert all(row["attempt_link_matches"] and row["version_hash_present"] and row["probe_correct"] for row in cases.values())
    assert all(row["retry_status"]=="PASS" and row["variant_attempt_provenance"]==["synthetic"] for row in cases.values())
