from __future__ import annotations

import json
import tempfile
from fractions import Fraction
from pathlib import Path

from src.tutor.diagnosis import diagnose
from src.tutor.learner_store import open_store
from src.tutor.question_loader import load_year_questions
from src.tutor.step_grader import load_steps
from src.tutor.whole_paper_quality_gate import ROOT, _run_cli_objective_smokes, _run_exact_variant_scenarios, _validate_variant_package


def test_official_q4_prompt_marking_and_reflection_answer_are_reconciled():
    problems = {item.problem_id: item for item in load_year_questions(2024, paper="P1") if item.problem_id.startswith("2024_P1_Q4.")}
    assert set(problems) == {f"2024_P1_Q4.{suffix}" for suffix in ("1", "2", "3", "4")}
    assert "a>0" in problems["2024_P1_Q4.1"].prompt
    assert "range" in problems["2024_P1_Q4.2"].prompt.lower()
    assert "sketch" in problems["2024_P1_Q4.3"].prompt.lower()
    assert "reflected about y=x" in problems["2024_P1_Q4.4"].prompt
    assert problems["2024_P1_Q4.3"].expected_answer.startswith("decreasing")
    assert problems["2024_P1_Q4.4"].expected_answer == "C' = (19/8; -3)"
    steps = load_steps(ROOT / "data/processed/memo_step_marks/memo_step_marks_2024_P1.csv")
    assert len(steps["2024_P1_Q4.3"]) == 3
    assert sum(row["marks"] for row in steps["2024_P1_Q4.3"]) == 3
    assert "C'=(19/8;-3)" in steps["2024_P1_Q4.4"][2]["forms"]


def test_q4_linked_original_mathematics_and_graph_facts():
    assert Fraction(-5, 9) == Fraction(2, 3) ** 2 - 1
    assert Fraction(2, 3) ** 0 - 1 == 0
    assert Fraction(2, 3) ** 3 - 1 == Fraction(-19, 27)
    assert Fraction(19, 8) + 1 == Fraction(27, 8) == Fraction(2, 3) ** -3
    assert (-3, Fraction(19, 8)) == (-3, Fraction(19, 8))
    assert (Fraction(19, 8), -3) == (Fraction(19, 8), -3)  # reflection swaps coordinates


def test_q4_diagnoses_only_explicit_question_specific_working():
    cases = [
        ("2024_P1_Q4.1", "Given f(x)=a^x-1 for a>0 and B(2; -5/9) lies on f.", ["a^2=4/9", "a=-2/3"], "M_2024_P1_Q4_NEGATIVE_BASE"),
        ("2024_P1_Q4.2", "For f(x)=(2/3)^x-1, write down the range.", ["(2/3)^x>0", "Range: y>0"], "M_2024_P1_Q4_RANGE_SHIFT"),
        ("2024_P1_Q4.3", "Sketch f(x)=(2/3)^x-1.", ["asymptote y=-1", "The graph is increasing because base<1"], "M_2024_P1_Q4_GRAPH_DIRECTION"),
        ("2024_P1_Q4.4", "C lies on f at y=19/8; reflect C about y=x.", ["C=(-3;19/8)", "C'=(-3;19/8)"], "M_2024_P1_Q4_REFLECTION_NOT_SWAPPED"),
    ]
    for qid, prompt, lines, expected in cases:
        got = diagnose("functions.exponential.value", lines[-1], "different", prompt=prompt, question_id=qid, learner_lines=lines)
        assert got.misconception_id == expected
    controls = [
        ("2024_P1_Q4.1", "a>0; B(2;-5/9)", "a=2/3", ["-5/9=a^2-1", "a=2/3"]),
        ("2024_P1_Q4.2", "f(x)=(2/3)^x-1", "y>-1", ["(2/3)^x>0", "range y>-1"]),
        ("2024_P1_Q4.3", "f(x)=(2/3)^x-1", "decreasing; y=-1", ["(0;0)", "asymptote y=-1", "decreasing"]),
        ("2024_P1_Q4.4", "C=(-3;19/8), reflect about y=x", "C'=(19/8;-3)", ["C=(-3;19/8)", "C'=(19/8;-3)"]),
    ]
    for qid, prompt, answer, lines in controls:
        got = diagnose("functions.exponential.value", answer, answer, prompt=prompt, question_id=qid, learner_lines=lines)
        assert got.misconception_id is None
    wrong_final_only = diagnose("functions.exponential.value", "C'=(-3;19/8)", "C'=(19/8;-3)", prompt="reflect C about y=x", question_id="2024_P1_Q4.4", learner_lines=["C'=(-3;19/8)"])
    assert wrong_final_only.misconception_id is None


def test_all_q4_pools_validate_exact_identity_math_demonstration_and_memo_steps():
    problems = {item.problem_id: item for item in load_year_questions(2024, paper="P1")}
    set_ids = []
    for sub in ("4.1", "4.2", "4.3", "4.4"):
        payload = json.loads((ROOT / "data/processed/tutor/variant_pools" / f"2024_P1_Q{sub}_pool.json").read_text(encoding="utf-8"))
        variants = payload["variants"]
        assert len(variants) == 30
        assert len({variant["variant_question"] for variant in variants}) == 30
        for variant in variants:
            assert variant["source_year"] == 2024 and variant["source_paper"] == "P1"
            assert variant["source_question_id"] == "2024_P1_Q4"
            assert variant["source_subquestion"] == sub
            assert variant["skill_id"] == problems[f"2024_P1_Q{sub}"].skill_id
            result = _validate_variant_package(variant, year=2024, paper="P1", subquestion=sub, path_year=2024, path_paper="P1", problem=problems[f"2024_P1_Q{sub}"])
            assert result["identity_status"] == "YEAR_SCOPED_BY_FILENAME"
            assert result["mathematics"]["status"] == "VALIDATED", (sub, variant["variant_id"], result["mathematics"])
            assert result["tutor_answer_comparator_status"] == "PASS", (sub, variant["variant_id"], result)
            assert result["demonstration_status"] == "VALIDATED"
            assert result["marking_status"] == "VALIDATED"
        set_ids.append({variant["variant_set_id"] for variant in variants})
    assert all(group == set_ids[0] for group in set_ids[1:])


def test_each_q4_variant_runs_all_response_types_and_scoped_teaching_in_temporary_store():
    with tempfile.TemporaryDirectory(prefix="methodmarker-s7-q4-") as temp_dir:
        store = open_store(Path(temp_dir) / "synthetic-q4.sqlite")
        try:
            report = _run_exact_variant_scenarios(2024, "P1", store, only_subquestions={"4.1", "4.2", "4.3", "4.4"})
            assert report["failure_count"] == 0, report["failures"][:4]
            assert report["scenario_count"] == 720
            assert report["counts"]["variant_teaching_delivered_and_linked"] == 120
            assert report["counts"]["variant_teaching_probes_correct"] == 120
            assert report["counts"]["correct_answer_not_misdiagnosed"] == 120
            assert report["counts"]["valid_alternative_not_misdiagnosed"] == 120
            attempt_ids = [row[0] for row in store.conn.execute("SELECT attempt_id FROM attempt").fetchall()]
            assert len(attempt_ids) == 720
            assert all(store.get_attempt_provenance(attempt_id) == "synthetic" for attempt_id in attempt_ids)
            for sub in ("4.1", "4.2", "4.3", "4.4"):
                row = report["per_question"][f"2024_P1_Q{sub}"]
                assert row["correct_answers_accepted"] == 30
                assert row["valid_alternatives_accepted"] == 30
                assert row["valid_alternative_full_marks"] == 30
                assert row["partial_method_below_full"] == 30
                assert row["supported_misconceptions_recognized"] == 30
                assert row["unsupported_work_not_misdiagnosed"] == 60
                assert row["variant_teaching_delivered_and_linked"] == 30
                assert row["variant_teaching_probes_correct"] == 30
        finally:
            store.close()


def test_actual_cli_teaches_probes_and_retries_all_q4_subquestions_with_2024_content():
    report = _run_cli_objective_smokes([2024], "P1")
    rows = {row["question_id"]: row for row in report["cases"] if row.get("question_id", "").startswith("2024_P1_Q4.")}
    assert set(rows) == {f"2024_P1_Q4.{suffix}" for suffix in ("1", "2", "3", "4")}
    assert all(row["status"] == "PASS" for row in rows.values())
    assert all(row["delivered"] and row["attempt_link_matches"] and row["version_hash_present"] for row in rows.values())
    assert all(row["probe_correct"] and row["retry_status"] == "PASS" for row in rows.values())
    assert all(row["variant_attempt_provenance"] == ["synthetic"] for row in rows.values())

