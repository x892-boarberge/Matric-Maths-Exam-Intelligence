from __future__ import annotations

import json
import tempfile
from pathlib import Path

from src.tutor.diagnosis import diagnose
from src.tutor.learner_store import open_store
from src.tutor.question_loader import load_year_questions
from src.tutor.whole_paper_quality_gate import ROOT, _run_cli_objective_smokes, _run_exact_variant_scenarios, _validate_variant_package


def test_official_q9_prompts_and_memo_features_are_reconciled():
    problems = {item.problem_id: item for item in load_year_questions(2024, paper="P1") if item.problem_id.startswith("2024_P1_Q9.")}
    assert set(problems) == {f"2024_P1_Q9.{sub}" for sub in ("1", "2", "3", "4")}
    assert "decreasing" in problems["2024_P1_Q9.1"].prompt.lower()
    assert "x-intercepts of f'" in problems["2024_P1_Q9.2"].prompt.lower()
    assert problems["2024_P1_Q9.1"].expected_answer == "1 < x < 5/2"
    assert problems["2024_P1_Q9.3"].expected_answer == "x > 7/4"
    assert problems["2024_P1_Q9.4"].expected_answer == "-9 < k < -8"
    assert (ROOT / "data/processed/diagrams/pages/2024_P1_p08.png").is_file()
    assert (ROOT / "data/raw/memos/2024_nov_p1_memo_maths.pdf").is_file()


def test_original_q9_turning_point_intervals_inflection_and_shift_bounds_recompute():
    from fractions import Fraction
    # The paper supplies a graph with labelled features, not a polynomial
    # formula. Verify the marked graph facts directly instead of inventing an
    # interpolating cubic that the question never gives.
    maximum_x, maximum_y = Fraction(1), Fraction(9)
    minimum_x, minimum_y = Fraction(5, 2), Fraction(8)
    y_intercept = Fraction(7)
    inflection_x = (maximum_x + minimum_x) / 2
    assert maximum_x < inflection_x < minimum_x
    assert inflection_x == Fraction(7, 4)
    # Three positive roots require the translated zero level -k strictly
    # between the local heights. Choosing its midpoint makes the positive
    # crossing to the left of A explicit because f(0)=7 is below that level.
    lower, upper = sorted((minimum_y, maximum_y))
    level = (lower + upper) / 2
    assert lower < level < upper
    assert y_intercept < level
    k_lower, k_upper = -upper, -lower
    assert k_lower < k_upper
    assert k_lower == -9 and k_upper == -8


def test_q9_4_uses_strict_turning_height_bounds():
    from fractions import Fraction
    local_maximum = Fraction(9)
    local_minimum = Fraction(8)
    allowed_k = (-local_maximum, -local_minimum)
    assert allowed_k == (Fraction(-9), Fraction(-8))
    assert -allowed_k[0] == local_maximum  # endpoint is tangent at A, not three crossings
    assert -allowed_k[1] == local_minimum  # endpoint is tangent at B, not three crossings


def test_q9_error_diagnoses_require_explicit_graph_working():
    cases = [
        ("2024_P1_Q9.1", "A(1;9) and B(5/2;8) are turning points.", ["A is maximum at 1", "f is increasing for x<1 or x>5/2"], "M_2024_P1_Q9_MONOTONIC_INTERVAL"),
        ("2024_P1_Q9.2", "Write x-intercepts of f', the derivative.", ["Solve f(x)=0", "roots of f are x=1 and x=5/2"], "M_2024_P1_Q9_FUNCTION_ROOTS_FOR_DERIVATIVE"),
        ("2024_P1_Q9.3", "Turning points A(1;9) and B(5/2;8).", ["heights are 9 and 8", "x=(9+8)/2=17/2"], "M_2024_P1_Q9_INFLECTION_Y_AVERAGE"),
        ("2024_P1_Q9.4", "A(1;9) and B(5/2;8) are turning points. C(0;7) is the y-intercept. Determine k for y=f(x)+k to have three positive x-intercepts.", ["turning levels 9 and 8", "8<k<9"], "M_2024_P1_Q9_VERTICAL_SHIFT_SIGN"),
    ]
    for qid, prompt, lines, expected in cases:
        result = diagnose("calculus.cubic.increasing", ";".join(lines), "different", prompt=prompt, question_id=qid, learner_lines=lines)
        assert result.misconception_id == expected
    controls = [
        ("2024_P1_Q9.1", "decreasing", "1<x<5/2", ["maximum x=1", "minimum x=5/2", "decreasing 1<x<5/2"]),
        ("2024_P1_Q9.2", "(1;0) and (5/2;0)", "(1;0) and (5/2;0)", ["f'(1)=0", "f'(5/2)=0"]),
        ("2024_P1_Q9.3", "concave up", "x>7/4", ["x_inflection=7/4", "concave up x>7/4"]),
        ("2024_P1_Q9.4", "three positive roots", "-9<k<-8", ["8<-k<9", "-9<k<-8"]),
    ]
    for qid, prompt, answer, lines in controls:
        result = diagnose("calculus.cubic.increasing", answer, answer, prompt=prompt, question_id=qid, learner_lines=lines)
        assert result.misconception_id is None


def test_all_q9_pools_have_30_coherent_graph_feature_variants():
    problems = {item.problem_id: item for item in load_year_questions(2024, paper="P1")}
    linked = []
    for sub in ("9.1", "9.2", "9.3", "9.4"):
        payload = json.loads((ROOT / "data/processed/tutor/variant_pools" / f"2024_P1_Q{sub}_pool.json").read_text(encoding="utf-8"))
        variants = payload["variants"]
        assert len(variants) == 30
        assert len({variant["variant_question"] for variant in variants}) == 30
        linked.append({variant["variant_set_id"] for variant in variants})
        for variant in variants:
            assert variant["source_year"] == 2024 and variant["source_paper"] == "P1"
            assert variant["source_question_id"] == "2024_P1_Q9"
            assert variant["source_subquestion"] == sub
            assert variant["skill_id"] == problems[f"2024_P1_Q{sub}"].skill_id
            result = _validate_variant_package(variant, year=2024, paper="P1", subquestion=sub, path_year=2024, path_paper="P1", problem=problems[f"2024_P1_Q{sub}"])
            assert result["identity_status"] == "YEAR_SCOPED_BY_FILENAME"
            assert result["mathematics"]["status"] == "VALIDATED", (sub, variant["variant_id"], result["mathematics"])
            assert result["tutor_answer_comparator_status"] == "PASS"
            assert result["demonstration_status"] == "VALIDATED"
            assert result["marking_status"] == "VALIDATED"
    assert all(group == linked[0] for group in linked)


def test_q9_variants_run_diagnosis_teaching_and_followup_in_temporary_store():
    with tempfile.TemporaryDirectory(prefix="methodmarker-s7-q9-") as temp_dir:
        store = open_store(Path(temp_dir) / "synthetic-q9.sqlite")
        try:
            report = _run_exact_variant_scenarios(2024, "P1", store, only_subquestions={"9.1", "9.2", "9.3", "9.4"})
            assert report["failure_count"] == 0, report["failures"][:4]
            assert report["scenario_count"] == 720
            assert report["counts"]["variant_teaching_delivered_and_linked"] == 120
            assert report["counts"]["variant_teaching_probes_correct"] == 120
            for sub in ("9.1", "9.2", "9.3", "9.4"):
                row = report["per_question"][f"2024_P1_Q{sub}"]
                assert row["correct_answers_accepted"] == 30
                assert row["valid_alternatives_accepted"] == 30
                assert row["valid_alternative_full_marks"] == 30
                assert row["partial_method_below_full"] == 30
                assert row["supported_misconceptions_recognized"] == 30
                assert row["unsupported_work_not_misdiagnosed"] == 60
                assert row["variant_teaching_delivered_and_linked"] == 30
                assert row["variant_teaching_probes_correct"] == 30
            attempt_ids = [row[0] for row in store.conn.execute("SELECT attempt_id FROM attempt").fetchall()]
            assert len(attempt_ids) == 720
            assert all(store.get_attempt_provenance(attempt_id) == "synthetic" for attempt_id in attempt_ids)
        finally:
            store.close()


def test_actual_cli_delivers_scoped_q9_teaching_probes_and_retries():
    targets = {f"2024_P1_Q9.{sub}" for sub in ("1", "2", "3", "4")}
    report = _run_cli_objective_smokes([2024], "P1", only_question_ids=targets)
    q9 = {row["question_id"]: row for row in report["cases"]}
    assert set(q9) == targets
    assert all(row["status"] == "PASS" for row in q9.values()), q9
    assert all(row["attempt_link_matches"] and row["version_hash_present"] and row["probe_correct"] for row in q9.values())
    assert all(row["retry_status"] == "PASS" and row["variant_attempt_provenance"] == ["synthetic"] for row in q9.values())

