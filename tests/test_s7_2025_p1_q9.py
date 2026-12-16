from __future__ import annotations

import json
import tempfile
import warnings
from pathlib import Path

from src.tutor.diagnosis import diagnose
from src.tutor.learner_store import open_store
from src.tutor.question_loader import load_year_questions
from src.tutor.step_grader import load_steps
from src.tutor.teaching_objectives import find_for
from src.tutor.whole_paper_quality_gate import ROOT, _run_cli_objective_smokes, _run_exact_variant_scenarios, _validate_variant_package


SUBS=("9.1","9.2","9.3","9.4")
MIDS={
    "9.1":"M_2025_P1_Q9_1_OMITS_STATIONARY_CONDITION",
    "9.2":"M_2025_P1_Q9_2_REVERSES_CONCAVITY_INTERVAL",
    "9.3":"M_2025_P1_Q9_3_INCLUDES_ENDPOINTS",
    "9.4":"M_2025_P1_Q9_4_EQUATES_FUNCTION_TO_TANGENT_LINE",
}


def test_q9_original_answers_and_official_mark_totals():
    problems={problem.problem_id:problem for problem in load_year_questions(2025,paper="P1")}
    expected={
        "2025_P1_Q9.1":"x=1/3 or x=5; E(5;-36)",
        "2025_P1_Q9.2":"x < 8/3",
        "2025_P1_Q9.3":"-1 < x < 2 or 8/3 < x < 7",
        "2025_P1_Q9.4":"14 < t < 634/27",
    }
    assert {qid:problems[qid].expected_answer for qid in expected}==expected
    assert (ROOT/"data/processed/diagrams/pages/2025_P1_p09.png").is_file()
    assert (ROOT/"data/raw/memos/2025_nov_p1_memo_maths.pdf").is_file()
    marks=load_steps(ROOT/"data/processed/memo_step_marks/memo_step_marks_2025_P1.csv")
    # The 3-mark Q9.2 task has two OR method groups, each worth 3 marks.
    # Its question total is the maximum route total, not the sum of both routes.
    def route_mark_totals(qid):
        routes={}
        for row in marks[qid]:
            routes.setdefault(row["method_group"],0)
            routes[row["method_group"]]+=row["marks"]
        return routes
    assert [max(route_mark_totals(qid).values()) for qid in expected]==[4,3,4,6]
    assert route_mark_totals("2025_P1_Q9.2")=={"A":3,"B":3}
    playbook=json.loads((ROOT/"data/processed/tutor/playbooks/2025_P1_Q9.json").read_text(encoding="utf-8"))["subquestions"]
    assert all(playbook[sub]["teaching_objective_ids"] for sub in SUBS)


def test_q9_supported_errors_and_correct_controls():
    problems={problem.problem_id:problem for problem in load_year_questions(2025,paper="P1")}
    supported={
        "9.1":["f'(x)=3x^2-16x+5","x=1/3 or x=5","E x=5"],
        "9.2":["f''(x)=6x-16<0","Answer x>8/3"],
        "9.3":["x-intercepts -1, 2, 7; inflection x=8/3","-1<=x<=2 or 8/3<=x<=7"],
        "9.4":["line is y=-11x+t","I set f(x)=-11x+t to find tangencies"],
    }
    correct={
        "9.1":["f'(x)=3x^2-16x+5","Set f'(x)=0","x=1/3 or x=5","E(5;-36)"],
        "9.2":["f''(x)=6x-16","6x-16<0","x<8/3"],
        "9.3":["x-intercepts -1,2,7","f''=0 at x=8/3","-1<x<2 or 8/3<x<7"],
        "9.4":["f'(x)=-11","x=4 or x=4/3","t=14","t=634/27","14<t<634/27"],
    }
    for sub in SUBS:
        problem=problems[f"2025_P1_Q{sub}"]
        result=diagnose(problem.skill_id,";".join(supported[sub]),problem.expected_answer,prompt=problem.prompt,question_id=problem.problem_id,learner_lines=supported[sub])
        assert result.misconception_id==MIDS[sub],(sub,result)
        assert find_for(MIDS[sub],question_id=problem.problem_id)
        result=diagnose(problem.skill_id,";".join(correct[sub]),problem.expected_answer,prompt=problem.prompt,question_id=problem.problem_id,learner_lines=correct[sub])
        assert result.misconception_id is None,(sub,result)
        assert diagnose(problem.skill_id,"wrong final only",problem.expected_answer,prompt=problem.prompt,question_id=problem.problem_id,learner_lines=["wrong final only"]).misconception_id is None


def test_all_linked_q9_variants_are_exact_and_independently_validated():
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
            assert item["source_question_id"]=="2025_P1_Q9" and item["source_subquestion"]==sub
            assert item["skill_id"]==problem.skill_id
            result=_validate_variant_package(item,year=2025,paper="P1",subquestion=sub,path_year=2025,path_paper="P1",problem=problem)
            assert result["identity_status"]=="YEAR_SCOPED_BY_FILENAME"
            assert result["mathematics"]["status"]=="VALIDATED",(sub,item["variant_id"],result["mathematics"])
            assert result["tutor_answer_comparator_status"]=="PASS"
            assert result["demonstration_status"]=="VALIDATED",(sub,item["variant_id"],result["demonstration_reason"])
            assert result["marking_status"]=="VALIDATED"
    assert len(set_ids)==30


def test_q9_variant_tutoring_and_followups_use_synthetic_evidence():
    with tempfile.TemporaryDirectory(prefix="methodmarker-s7-2025-q9-") as temp:
        store=open_store(Path(temp)/"synthetic.sqlite")
        try:
            with warnings.catch_warnings(record=True) as caught:
                warnings.simplefilter("always",SyntaxWarning)
                report=_run_exact_variant_scenarios(2025,"P1",store,only_subquestions=set(SUBS))
            assert not [item for item in caught if issubclass(item.category,SyntaxWarning)]
            assert report["failure_count"]==0,report["failures"][:8]
            assert report["scenario_count"]==750
            for sub in SUBS:
                row=report["per_question"][f"2025_P1_Q{sub}"]
                assert row["correct_answers_accepted"]==30
                assert row["valid_alternatives_accepted"]==30
                assert row["supported_misconceptions_recognized"]>=30
                assert row["unsupported_work_not_misdiagnosed"]>=60
                assert row["variant_teaching_delivered_and_linked"]>=30
                assert row["variant_teaching_probes_correct"]>=30
            attempts=store.conn.execute("SELECT attempt_id FROM attempt").fetchall()
            assert len(attempts)==750
            assert all(store.get_attempt_provenance(row[0])=="synthetic" for row in attempts)
        finally:store.close()


def test_actual_cli_q9_teaching_probe_and_variant_retry():
    targets={f"2025_P1_Q{sub}" for sub in SUBS}
    report=_run_cli_objective_smokes([2025],"P1",only_question_ids=targets)
    cases={row["question_id"]:row for row in report["cases"]}
    assert set(cases)==targets
    assert all(row["status"]=="PASS" for row in cases.values()),cases
    assert all(row["attempt_link_matches"] and row["version_hash_present"] and row["probe_correct"] for row in cases.values())
    assert all(row["retry_status"]=="PASS" and row["variant_attempt_provenance"]==["synthetic"] for row in cases.values())
