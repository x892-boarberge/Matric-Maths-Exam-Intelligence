from __future__ import annotations

import json
import tempfile
from pathlib import Path

from src.tutor.diagnosis import diagnose
from src.tutor.learner_store import open_store
from src.tutor.question_loader import load_year_questions
from src.tutor.step_grader import grade_steps, load_steps
from src.tutor.teaching_objectives import find_for
from src.tutor.whole_paper_quality_gate import ROOT, _run_cli_objective_smokes, _run_exact_variant_scenarios, _validate_variant_package


def test_q4_5_original_memo_marking_and_reference_diagram_are_present():
    problem=next(p for p in load_year_questions(2025,paper="P1") if p.problem_id=="2025_P1_Q4.5")
    assert "Draw the graph" in problem.prompt
    assert "no x-intercept" in problem.expected_answer
    steps=load_steps(ROOT/"data/processed/memo_step_marks/memo_step_marks_2025_P1.csv")[problem.problem_id]
    assert sum(step["marks"] for step in steps)==3
    marked=grade_steps(problem.problem_id,["decreasing exponential; horizontal asymptote y=0","y-intercept (0;1)","point (-1;3)"])
    assert marked["total_marks"]==3 and marked["awarded_marks"]==3
    assert (ROOT/"data/raw/exams/2025_nov_p1_exam_maths.pdf").is_file()
    assert (ROOT/"data/raw/memos/2025_nov_p1_memo_maths.pdf").is_file()
    assert (ROOT/"data/processed/diagrams/pages/2025_P1_p05.png").is_file()
    assert (ROOT/"data/processed/tutor/question_diagrams/2025_P1_Q4_5_inverse.png").is_file()
    entry=json.loads((ROOT/"data/processed/tutor/playbooks/2025_P1_Q4.json").read_text(encoding="utf-8"))["subquestions"]["4.5"]
    assert entry["diagram_status"]=="required"
    assert entry["teaching_objective_ids"]==["TO_2025_P1_Q4_5_INVERSE_GRAPH_SHAPE_V1"]


def test_q4_5_shape_diagnosis_uses_visible_points_and_preserves_correct_graphs():
    problem=next(p for p in load_year_questions(2025,paper="P1") if p.problem_id=="2025_P1_Q4.5")
    wrong=["points (0;1) and (-1;3)","the inverse curve increases to the right"]
    result=diagnose(problem.skill_id,";".join(wrong),problem.expected_answer,prompt=problem.prompt,question_id=problem.problem_id,learner_lines=wrong)
    assert result.misconception_id=="M_2025_P1_Q4_5_GRAPH_SHAPE"
    correct=["y=(1/3)^x","decreasing exponential","(0;1), (-1;3)","asymptote y=0; no x-intercept"]
    result=diagnose(problem.skill_id,";".join(correct),problem.expected_answer,prompt=problem.prompt,question_id=problem.problem_id,learner_lines=correct)
    assert result.misconception_id is None
    uncertain=diagnose(problem.skill_id,"wrong final only",problem.expected_answer,prompt=problem.prompt,question_id=problem.problem_id,learner_lines=["wrong final only"])
    assert uncertain.misconception_id is None
    objective=find_for("M_2025_P1_Q4_5_GRAPH_SHAPE",question_id=problem.problem_id)
    assert objective and objective["dbe_source"]["subquestion_ref"]=="4.5"


def test_all_q4_5_variant_packages_have_math_graph_and_marking_validation():
    problem=next(p for p in load_year_questions(2025,paper="P1") if p.problem_id=="2025_P1_Q4.5")
    payload=json.loads((ROOT/"data/processed/tutor/variant_pools/2025_P1_Q4.5_pool.json").read_text(encoding="utf-8"))
    variants=payload["variants"]
    assert len(variants)==30 and len({v["variant_question"] for v in variants})==30
    for variant in variants:
        assert variant["source_year"]==2025 and variant["source_paper"]=="P1"
        assert variant["source_question_id"]=="2025_P1_Q4" and variant["source_subquestion"]=="4.5"
        assert variant["diagram_status"]=="required"
        result=_validate_variant_package(variant,year=2025,paper="P1",subquestion="4.5",path_year=2025,path_paper="P1",problem=problem)
        assert result["identity_status"]=="YEAR_SCOPED_BY_FILENAME"
        assert result["mathematics"]["status"]=="VALIDATED",(variant["variant_id"],result["mathematics"])
        assert result["tutor_answer_comparator_status"]=="PASS"
        assert result["demonstration_status"]=="VALIDATED"
        assert result["marking_status"]=="VALIDATED"


def test_q4_5_variants_deliver_teaching_and_followup_with_synthetic_attempts():
    with tempfile.TemporaryDirectory(prefix="methodmarker-s7-q4-5-") as temp:
        store=open_store(Path(temp)/"synthetic.sqlite")
        try:
            report=_run_exact_variant_scenarios(2025,"P1",store,only_subquestions={"4.5"})
            assert report["failure_count"]==0,report["failures"][:4]
            assert report["scenario_count"]==180
            row=report["per_question"]["2025_P1_Q4.5"]
            assert row["supported_misconceptions_recognized"]==30
            assert row["variant_teaching_delivered_and_linked"]==30
            assert row["variant_teaching_probes_correct"]==30
            attempts=store.conn.execute("SELECT attempt_id FROM attempt").fetchall()
            assert len(attempts)==180 and all(store.get_attempt_provenance(x[0])=="synthetic" for x in attempts)
        finally: store.close()


def test_q4_5_actual_cli_teaching_probe_and_variant_retry_are_linked():
    report=_run_cli_objective_smokes([2025],"P1",only_question_ids={"2025_P1_Q4.5"})
    assert len(report["cases"])==1
    row=report["cases"][0]
    assert row["question_id"]=="2025_P1_Q4.5" and row["status"]=="PASS",row
    assert row["attempt_link_matches"] and row["version_hash_present"] and row["probe_correct"]
    assert row["retry_status"]=="PASS" and row["variant_attempt_provenance"]==["synthetic"]
