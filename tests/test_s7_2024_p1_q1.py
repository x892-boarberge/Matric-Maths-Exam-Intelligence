from __future__ import annotations

import json
import math
import tempfile
from pathlib import Path

from src.tutor.diagnosis import diagnose
from src.tutor.learner_store import open_store
from src.tutor.question_loader import load_year_questions
from src.tutor.step_grader import grade_steps, load_steps
from src.tutor.teaching_objectives import find_for
from src.tutor.whole_paper_quality_gate import (
    ROOT,
    _run_cli_objective_smokes,
    _run_exact_variant_scenarios,
    _validate_variant_package,
)


def test_q1_original_content_marking_and_diagnostic_provenance_are_explicit():
    problems = {p.problem_id: p for p in load_year_questions(2024, paper="P1")}
    expected = {
        "2024_P1_Q1.1.1": "x = 0 or x = 3",
        "2024_P1_Q1.1.2": "x = 1.71 or x = 0.29",
        "2024_P1_Q1.1.3": "x < -1 or x > 3",
        "2024_P1_Q1.1.4": "x = 3",
        "2024_P1_Q1.1.5": "x = 0",
        "2024_P1_Q1.2": "x = 7/2 y = -4 or x = 1 y = 1",
        "2024_P1_Q1.3": "n is odd for n > 2",
    }
    assert {qid: problems[qid].expected_answer for qid in expected} == expected
    assert (ROOT / "data/processed/diagrams/pages/2024_P1_p03.png").is_file()
    assert (ROOT / "data/raw/memos/2024_nov_p1_memo_maths.pdf").is_file()
    marks = load_steps(ROOT / "data/processed/memo_step_marks/memo_step_marks_2024_P1.csv")
    max_method_marks = [
        max(sum(row["marks"] for row in marks[qid] if row["method_group"] == group) for group in {row["method_group"] for row in marks[qid]})
        for qid in expected
    ]
    assert max_method_marks == [2, 4, 4, 5, 4, 5, 3]
    # A copied 2025 Q1.1.5 rubric exists in many historical CSVs; live grading
    # must load only the requested year and paper, not merge those duplicate rows.
    assert len(load_steps(question_id="2025_P1_Q1.1.5")["2025_P1_Q1.1.5"]) == 10
    assert grade_steps("2025_P1_Q1.1.5", [])["total_marks"] == 5
    assert grade_steps("2024_P1_Q1.1.5", [])["total_marks"] == 4
    objectives = {
        "1.1.1": ("M_2024_P1_Q1_111_MISSING_FACTOR_ROOT", None),
        "1.1.2": ("M_2024_P1_Q1_112_STANDARD_FORM_SIGN", "1.1.2"),
        "1.1.3": ("M_2024_P1_Q1_113_INEQUALITY_AS_EQUATION", "1.1.3"),
        "1.1.4": ("M_2024_P1_Q1_114_EXPONENT_LAW_OR_INVALID_ROOT", "1.1.4"),
        "1.1.5": ("M_2024_P1_Q1_115_EXTRANEOUS_SURD_ROOT", None),
        "1.2": ("M_2024_P1_Q1_2_OMIT_COORDINATE", None),
        "1.3": ("M_2024_P1_Q1_3_TELESCOPING_CONCLUSION", "1.3"),
    }
    for sub, (mid, documented_ref) in objectives.items():
        objective = find_for(mid, question_id=f"2024_P1_Q{sub}")
        assert objective and objective["question_id"] == f"2024_P1_Q{sub}"
        if documented_ref:
            source = objective["dbe_source"]
            assert source["source_dataset"] == "data/processed/diagnostics/diagnostic_errors_v9.csv"
            assert source["year"] == 2024 and source["paper"] == "P1"
            assert source["subquestion_ref"] == documented_ref
        else:
            assert objective["dbe_source"] is None
            assert objective["authoring_provenance"] == "educator_authored_hypothetical"


def test_original_q1_answers_recompute_without_using_tutor_grader():
    roots_112 = sorted(((4 + math.sqrt(8)) / 4, (4 - math.sqrt(8)) / 4), reverse=True)
    assert [round(root, 2) for root in roots_112] == [1.71, 0.29]
    assert (-1) ** 2 - 2 * (-1) - 3 == 0 and 3**2 - 2*3 - 3 == 0
    assert (0 * (0 - 3)) == 0 and 3 * (3 - 3) == 0
    assert 2**6 - 2**5 - 32 == 0 and 2**3 == 8
    assert math.sqrt(-2*0 + 4) - 0 == 2
    assert math.sqrt(-2*(-6) + 4) - (-6) != 2
    assert (2*1 + 1, 1**2 + 1*1) == (3, 2)
    assert (2*(7/2) - 4, (-4)**2 + (7/2)*(-4)) == (3, 2)
    product = (1 + 1/2) * (1 + 1/3) * (1 + 1/4) * (1 + 1/5)
    assert product == 3
def test_q1_supported_diagnoses_need_written_work_and_correct_methods_are_safe():
    problems = {p.problem_id: p for p in load_year_questions(2024, paper="P1")}
    supported = [
        ("1.1.1", ["x(x-3)=0", "x=3"], "M_2024_P1_Q1_111_MISSING_FACTOR_ROOT"),
        ("1.1.2", ["2x^2+1=4x", "2x^2+4x+1=0; a=2; b=4"], "M_2024_P1_Q1_112_STANDARD_FORM_SIGN"),
        ("1.1.3", ["critical values -1, 3", "-1<x<3"], "M_2024_P1_Q1_113_INEQUALITY_AS_EQUATION"),
        ("1.1.4", ["2^(2x)-2^x+2-32=0", "2^x=-4 and x=-2"], "M_2024_P1_Q1_114_EXPONENT_LAW_OR_INVALID_ROOT"),
        ("1.1.5", ["x^2+6x=0", "x=0 or x=-6"], "M_2024_P1_Q1_115_EXTRANEOUS_SURD_ROOT"),
        ("1.2", ["solve the quadratic", "x=1 or x=3.5; these are the solutions"], "M_2024_P1_Q1_2_OMIT_COORDINATE"),
        ("1.3", ["product=(n+1)/2", "n is even"], "M_2024_P1_Q1_3_TELESCOPING_CONCLUSION"),
    ]
    for sub, lines, expected_id in supported:
        problem = problems[f"2024_P1_Q{sub}"]
        result = diagnose(problem.skill_id, ";".join(lines), problem.expected_answer,
                          prompt=problem.prompt, question_id=problem.problem_id, learner_lines=lines)
        assert result.misconception_id == expected_id, (sub, result)
    controls = [
        ("1.1.1", ["x=0", "x=3"]),
        ("1.1.2", ["2x^2-4x+1=0", "b=-4", "x=1.71 or x=0.29"]),
        ("1.1.3", ["critical values -1 and 3", "x<-1 or x>3"]),
        ("1.1.4", ["u=2^x", "2^x=8; reject 2^x=-4", "x=3"]),
        ("1.1.5", ["x=-6 invalid", "x=0 valid"]),
        ("1.2", ["x=1, y=1", "x=3.5, y=-4"]),
        ("1.3", ["product=(n+1)/2", "n is odd and n>=3"]),
    ]
    for sub, lines in controls:
        problem = problems[f"2024_P1_Q{sub}"]
        result = diagnose(problem.skill_id, ";".join(lines), problem.expected_answer,
                          prompt=problem.prompt, question_id=problem.problem_id, learner_lines=lines)
        assert result.misconception_id is None, (sub, result)
    for sub, _, _ in supported:
        problem = problems[f"2024_P1_Q{sub}"]
        result = diagnose(problem.skill_id, "wrong final only", problem.expected_answer,
                          prompt=problem.prompt, question_id=problem.problem_id, learner_lines=["wrong final only"])
        assert result.misconception_id is None, (sub, result)


def test_all_q1_pools_have_30_exact_identity_math_and_marking_verified_variants():
    problems = {p.problem_id: p for p in load_year_questions(2024, paper="P1")}
    for sub in ("1.1.1", "1.1.2", "1.1.3", "1.1.4", "1.1.5", "1.2", "1.3"):
        payload = json.loads((ROOT / "data/processed/tutor/variant_pools" / f"2024_P1_Q{sub}_pool.json").read_text(encoding="utf-8"))
        variants = payload["variants"]
        assert len(variants) == 30
        assert len({v["variant_question"] for v in variants}) == 30
        for variant in variants:
            assert variant["source_year"] == 2024 and variant["source_paper"] == "P1"
            assert variant["source_question_id"] == "2024_P1_Q1"
            assert variant["source_subquestion"] == sub
            assert variant["skill_id"] == problems[f"2024_P1_Q{sub}"].skill_id
            result = _validate_variant_package(variant, year=2024, paper="P1", subquestion=sub,
                                               path_year=2024, path_paper="P1", problem=problems[f"2024_P1_Q{sub}"])
            assert result["identity_status"] == "YEAR_SCOPED_BY_FILENAME"
            assert result["mathematics"]["status"] == "VALIDATED", (sub, variant["variant_id"], result["mathematics"])
            assert result["tutor_answer_comparator_status"] == "PASS"
            assert result["demonstration_status"] == "VALIDATED"
            assert result["marking_status"] == "VALIDATED"


def test_each_q1_variant_runs_synthetic_diagnosis_teaching_and_followup():
    subs = {"1.1.1", "1.1.2", "1.1.3", "1.1.4", "1.1.5", "1.2", "1.3"}
    with tempfile.TemporaryDirectory(prefix="methodmarker-s7-q1-") as temp_dir:
        store = open_store(Path(temp_dir) / "synthetic.sqlite")
        try:
            report = _run_exact_variant_scenarios(2024, "P1", store, only_subquestions=subs)
            assert report["failure_count"] == 0, report["failures"][:5]
            assert report["scenario_count"] == 1260
            assert report["counts"]["variant_teaching_delivered_and_linked"] >= 210
            assert report["counts"]["variant_teaching_probes_correct"] >= 210
            for sub in subs:
                row = report["per_question"][f"2024_P1_Q{sub}"]
                assert row["correct_answers_accepted"] == 30
                assert row["valid_alternatives_accepted"] == 30
                assert row["valid_alternative_full_marks"] == 30
                assert row["partial_method_below_full"] == 30
                assert row["supported_misconceptions_recognized"] == 30
                assert row["unsupported_work_not_misdiagnosed"] >= 60
                assert row["variant_teaching_delivered_and_linked"] >= 30
                assert row["variant_teaching_probes_attempted"] >= 30
                assert row["variant_teaching_probes_correct"] >= 30
            attempts = store.conn.execute("SELECT attempt_id FROM attempt").fetchall()
            assert len(attempts) == 1260
            assert all(store.get_attempt_provenance(row[0]) == "synthetic" for row in attempts)
        finally:
            store.close()


def test_actual_cli_delivers_q1_specific_teaching_probe_and_retry():
    targets = {f"2024_P1_Q{sub}" for sub in ("1.1.1", "1.1.2", "1.1.3", "1.1.4", "1.1.5", "1.2", "1.3")}
    report = _run_cli_objective_smokes([2024], "P1", only_question_ids=targets)
    cases = {row["question_id"]: row for row in report["cases"] if row.get("question_id") in targets}
    assert set(cases) == targets
    assert all(row["status"] == "PASS" for row in cases.values()), cases
    assert all(row["attempt_link_matches"] and row["version_hash_present"] and row["probe_correct"] for row in cases.values())
    assert all(row["retry_status"] == "PASS" and row["variant_attempt_provenance"] == ["synthetic"] for row in cases.values())
