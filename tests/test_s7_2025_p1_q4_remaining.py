from __future__ import annotations

import json
import tempfile
from pathlib import Path

from src.tutor.diagnosis import diagnose
from src.tutor.learner_store import open_store
from src.tutor.math_grader import grade
from src.tutor.question_loader import load_year_questions
from src.tutor.step_grader import grade_steps, load_steps
from src.tutor.teaching_objectives import find_for
from src.tutor.whole_paper_quality_gate import ROOT, _run_cli_objective_smokes, _run_exact_variant_scenarios, _validate_variant_package


SUBS=("4.1","4.2","4.4","4.6")
MIDS={
    "4.1":"M_2025_P1_Q4_1_RECIPROCAL_LOG",
    "4.2":"M_2025_P1_Q4_2_SWAP_INTERCEPT_COORDINATES",
    "4.4":"M_2025_P1_Q4_4_WRONG_ASYMPTOTE_VARIABLE",
    "4.6":"M_2025_P1_Q4_6_REPORTS_X_INTERVAL",
}


def test_q4_original_answers_schema_and_corrected_q46_contract():
    problems={problem.problem_id:problem for problem in load_year_questions(2025,paper="P1")}
    expected={
        "2025_P1_Q4.1":"t = -1",
        "2025_P1_Q4.2":"A(1;0)",
        "2025_P1_Q4.4":"y = 0",
        "2025_P1_Q4.6":"0 < y < 3",
    }
    assert {qid:problems[qid].expected_answer for qid in expected}==expected
    assert (ROOT/"data/processed/diagrams/pages/2025_P1_p05.png").is_file()
    assert (ROOT/"data/raw/memos/2025_nov_p1_memo_maths.pdf").is_file()
    marks=load_steps(ROOT/"data/processed/memo_step_marks/memo_step_marks_2025_P1.csv")
    assert [sum(row["marks"] for row in marks[qid]) for qid in expected]==[1,1,1,2]
    q46=json.loads((ROOT/"data/processed/tutor/playbooks/2025_P1_Q4.json").read_text(encoding="utf-8"))["subquestions"]["4.6"]
    assert q46["expected_answer"]=="0 < y < 3"
    assert "(1/3)^(x-5)" in q46["demonstration"]
    assert "3^(x-5)" not in q46["demonstration"]
    assert "0<h(x)<" in q46["demonstration"]
    assert q46["teaching_objective_ids"]


def test_q4_visible_error_rules_and_correct_controls():
    problems={problem.problem_id:problem for problem in load_year_questions(2025,paper="P1")}
    supported={
        "4.1":["t=log_(1/3)(3)","3^t=3","t=1"],
        "4.2":["set y=0","A=(0;1)"],
        "4.4":["The asymptote of f^-1 is x=0","final answer x=0"],
        "4.6":["The input restriction is x>4","The requested y-values are x>4"],
    }
    correct={
        "4.1":["t=log_(1/3)(3)","(1/3)^t=3","t=-1"],
        "4.2":["set y=0","A=(1;0)"],
        "4.4":["The original asymptote is x=0","The inverse asymptote is y=0"],
        "4.6":["h(x)=(1/3)^(x-5)","0<y<3"],
    }
    for sub in SUBS:
        problem=problems[f"2025_P1_Q{sub}"]
        result=diagnose(problem.skill_id,";".join(supported[sub]),problem.expected_answer,prompt=problem.prompt,question_id=problem.problem_id,learner_lines=supported[sub])
        assert result.misconception_id==MIDS[sub],(sub,result)
        assert find_for(MIDS[sub],question_id=problem.problem_id)
        result=diagnose(problem.skill_id,";".join(correct[sub]),problem.expected_answer,prompt=problem.prompt,question_id=problem.problem_id,learner_lines=correct[sub])
        assert result.misconception_id is None,(sub,result)
        assert diagnose(problem.skill_id,"wrong final only",problem.expected_answer,prompt=problem.prompt,question_id=problem.problem_id,learner_lines=["wrong final only"]).misconception_id is None


def test_inverse_asymptote_answer_keeps_the_coordinate_label_semantic():
    assert grade("x = 0", "y = 0").kind.value == "no_match"
    assert grade("Final answer x = 0", "y = 0").kind.value == "no_match"
    assert grade("y = 0", "y = 0").kind.value == "match"
    assert grade("Final answer y = 0", "y = 0").kind.value == "match"
    assert grade("0", "y = 0").kind.value == "match"


def test_all_remaining_q4_variants_are_exact_and_independently_verified():
    problems={problem.problem_id:problem for problem in load_year_questions(2025,paper="P1")}
    for sub in SUBS:
        path=ROOT/"data/processed/tutor/variant_pools"/f"2025_P1_Q{sub}_pool.json"
        payload=json.loads(path.read_text(encoding="utf-8"))
        assert len(payload["variants"])==30
        assert len({item["variant_question"] for item in payload["variants"]})==30
        problem=problems[f"2025_P1_Q{sub}"]
        for item in payload["variants"]:
            assert item["source_year"]==2025 and item["source_paper"]=="P1"
            assert item["source_question_id"]=="2025_P1_Q4" and item["source_subquestion"]==sub
            assert item["skill_id"]==problem.skill_id
            result=_validate_variant_package(item,year=2025,paper="P1",subquestion=sub,path_year=2025,path_paper="P1",problem=problem)
            assert result["identity_status"]=="YEAR_SCOPED_BY_FILENAME"
            assert result["mathematics"]["status"]=="VALIDATED",(sub,item["variant_id"],result["mathematics"])
            assert result["tutor_answer_comparator_status"]=="PASS"
            assert result["demonstration_status"]=="VALIDATED"
            assert result["marking_status"]=="VALIDATED"


def test_q4_variants_deliver_objectives_probes_and_synthetic_attempts():
    with tempfile.TemporaryDirectory(prefix="methodmarker-s7-2025-q4-") as temp:
        store=open_store(Path(temp)/"synthetic.sqlite")
        try:
            report=_run_exact_variant_scenarios(2025,"P1",store,only_subquestions=set(SUBS))
            assert report["failure_count"]==0,report["failures"][:5]
            assert report["scenario_count"]==720
            for sub in SUBS:
                row=report["per_question"][f"2025_P1_Q{sub}"]
                assert row["correct_answers_accepted"]==30
                assert row["valid_alternatives_accepted"]==30
                assert row["supported_misconceptions_recognized"]==30
                assert row["unsupported_work_not_misdiagnosed"]>=60
                assert row["variant_teaching_delivered_and_linked"]>=30
                assert row["variant_teaching_probes_correct"]>=30
            attempts=store.conn.execute("SELECT attempt_id FROM attempt").fetchall()
            assert len(attempts)==720
            assert all(store.get_attempt_provenance(row[0])=="synthetic" for row in attempts)
        finally:
            store.close()


def test_actual_cli_q4_teaching_probe_and_variant_retry():
    targets={f"2025_P1_Q{sub}" for sub in SUBS}
    report=_run_cli_objective_smokes([2025],"P1",only_question_ids=targets)
    cases={row["question_id"]:row for row in report["cases"]}
    assert set(cases)==targets
    assert all(row["status"]=="PASS" for row in cases.values()),cases
    assert all(row["attempt_link_matches"] and row["version_hash_present"] and row["probe_correct"] for row in cases.values())
    assert all(row["retry_status"]=="PASS" and row["variant_attempt_provenance"]==["synthetic"] for row in cases.values())
