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


MID="M_2025_P1_Q2_1_2_OFF_BY_ONE_EXPONENT"
QID="2025_P1_Q2.1.2"


def test_q2_1_2_original_answer_memo_and_question_content():
    problem=next(problem for problem in load_year_questions(2025,paper="P1") if problem.problem_id==QID)
    assert problem.expected_answer=="T_25 = (1/2)^21"
    assert (ROOT/"data/processed/diagrams/pages/2025_P1_p03.png").is_file()
    assert (ROOT/"data/raw/memos/2025_nov_p1_memo_maths.pdf").is_file()
    rows=load_steps(ROOT/"data/processed/memo_step_marks/memo_step_marks_2025_P1.csv")[QID]
    # The memo permits two alternative methods (A and B); they are alternatives,
    # so each method group is worth 3 marks rather than the groups being additive.
    method_totals={group:sum(row["marks"] for row in rows if row["method_group"]==group)
                   for group in {row["method_group"] for row in rows}}
    assert method_totals=={"A":3,"B":3}
    playbook=json.loads((ROOT/"data/processed/tutor/playbooks/2025_P1_Q2.json").read_text(encoding="utf-8"))["subquestions"]["2.1.2"]
    assert playbook["expected_answer"]=="T_25=(1/2)^21"
    assert "a=8" in playbook["demonstration"] and "r=-1/2" in playbook["demonstration"]
    assert "n-1" in playbook["demonstration"]
    assert playbook["teaching_objective_ids"]


def test_q2_1_2_detects_only_visible_off_by_one_power_work():
    problem=next(problem for problem in load_year_questions(2025,paper="P1") if problem.problem_id==QID)
    wrong=["T_n=a*r^(n-1)","T_25=8(-1/2)^25","T_25=-1/33554432"]
    result=diagnose(problem.skill_id,";".join(wrong),problem.expected_answer,prompt=problem.prompt,question_id=QID,learner_lines=wrong)
    assert result.misconception_id==MID
    assert find_for(MID,question_id=QID)
    correct=["a=8; r=-1/2","T_n=a*r^(n-1)","T_25=8(-1/2)^24","T_25=(1/2)^21"]
    result=diagnose(problem.skill_id,";".join(correct),problem.expected_answer,prompt=problem.prompt,question_id=QID,learner_lines=correct)
    assert result.misconception_id is None
    assert diagnose(problem.skill_id,"wrong final only",problem.expected_answer,prompt=problem.prompt,question_id=QID,learner_lines=["wrong final only"]).misconception_id is None


def test_q2_1_2_pool_is_exact_and_variants_are_math_marking_and_tutoring_checked():
    problem=next(problem for problem in load_year_questions(2025,paper="P1") if problem.problem_id==QID)
    path=ROOT/"data/processed/tutor/variant_pools/2025_P1_Q2.1.2_pool.json"
    variants=json.loads(path.read_text(encoding="utf-8"))["variants"]
    assert len(variants)==30 and len({item["variant_question"] for item in variants})==30
    for item in variants:
        assert item["source_year"]==2025 and item["source_paper"]=="P1"
        assert item["source_question_id"]=="2025_P1_Q2" and item["source_subquestion"]=="2.1.2"
        result=_validate_variant_package(item,year=2025,paper="P1",subquestion="2.1.2",path_year=2025,path_paper="P1",problem=problem)
        assert result["identity_status"]=="YEAR_SCOPED_BY_FILENAME"
        assert result["mathematics"]["status"]=="VALIDATED"
        assert result["demonstration_status"]=="VALIDATED"
        assert result["marking_status"]=="VALIDATED"
    with tempfile.TemporaryDirectory(prefix="methodmarker-s7-2025-q2-1-2-") as temp:
        store=open_store(Path(temp)/"synthetic.sqlite")
        try:
            report=_run_exact_variant_scenarios(2025,"P1",store,only_subquestions={"2.1.2"})
            assert report["failure_count"]==0,report["failures"][:5]
            assert report["scenario_count"]==180
            row=report["per_question"][QID]
            assert row["supported_misconceptions_recognized"]==30
            assert row["correct_answers_accepted"]==30
            assert row["valid_alternatives_accepted"]==30
            assert row["variant_teaching_delivered_and_linked"]>=30
            assert row["variant_teaching_probes_correct"]>=30
            attempts=store.conn.execute("SELECT attempt_id FROM attempt").fetchall()
            assert len(attempts)==180 and all(store.get_attempt_provenance(x[0])=="synthetic" for x in attempts)
        finally:store.close()


def test_q2_1_2_cli_delivers_question_scoped_teaching_and_retry():
    report=_run_cli_objective_smokes([2025],"P1",only_question_ids={QID})
    assert report["passed"]==1 and report["failed"]==0 and report["content_blocked"]==0,report
    case=report["cases"][0]
    assert case["actual_misconception_id"]==MID
    assert case["delivered"] and case["attempt_link_matches"] and case["version_hash_present"]
    assert case["probe_correct"] and case["retry_status"]=="PASS"
    assert case["variant_attempt_provenance"]==["synthetic"]
