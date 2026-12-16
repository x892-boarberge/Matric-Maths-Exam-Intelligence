from __future__ import annotations

import json
import tempfile
from fractions import Fraction
from pathlib import Path

from src.tutor.diagnosis import diagnose
from src.tutor.learner_store import open_store
from src.tutor.question_loader import load_year_questions
from src.tutor.step_grader import grade_steps
from src.tutor.whole_paper_quality_gate import ROOT, _run_cli_objective_smokes, _run_exact_variant_scenarios, _validate_variant_package


def test_original_q5_question_scheme_and_answers_match_the_local_paper():
    problems = {item.problem_id: item for item in load_year_questions(2024, paper="P1") if item.problem_id.startswith("2024_P1_Q5.")}
    assert set(problems) == {f"2024_P1_Q5.{sub}" for sub in ("1", "2", "3", "4", "5")}
    assert "domain" in problems["2024_P1_Q5.1"].prompt.lower()
    assert "line of symmetry g(x)=x-3" in problems["2024_P1_Q5.2"].prompt.lower()
    assert problems["2024_P1_Q5.3"].expected_answer == "a = -3"
    assert problems["2024_P1_Q5.4"].expected_answer == "-1/2 <= x < 1"
    assert "transformation" in problems["2024_P1_Q5.5"].prompt.lower()
    assert (ROOT / "data/processed/diagrams/pages/2024_P1_p05.png").is_file()
    assert (ROOT / "data/raw/memos/2024_nov_p1_memo_maths.pdf").is_file()


def test_original_q5_hyperbola_parameters_and_sign_interval_recompute():
    pole, p, q, a, y0 = 1, -1, -2, -3, 1
    assert -p == pole
    assert pole + (-3) == q  # centre (pole;q) lies on g(x)=x-3
    assert a / (0 - pole) + q == y0
    x_intercept = Fraction(pole) - Fraction(a, q)
    assert x_intercept == Fraction(-1, 2)
    assert x_intercept <= 0 < pole
    assert a / (Fraction(1, 2) - pole) + q > 0
    assert a / (pole + 1 - pole) + q < 0


def test_q5_diagnoses_require_explicit_work_and_preserve_valid_transforms():
    cases = [
        ("2024_P1_Q5.1", "The domain excludes x=1.", ["x=-p=1", "p=1"], "M_2024_P1_Q5_POLE_SIGN"),
        ("2024_P1_Q5.2", "Vertical asymptote x=1; g(x)=x-3.", ["g(0)=-3", "q=-3"], "M_2024_P1_Q5_CENTRE_ON_SYMMETRY_LINE"),
        ("2024_P1_Q5.3", "f(x)=a/(x-1)-2 with y-intercept (0;1).", ["1=a/(0+1)-2", "a=3"], "M_2024_P1_Q5_Y_INTERCEPT_SIGN"),
        ("2024_P1_Q5.4", "Solve f(x)>=0; pole x=1.", ["zero x=-1/2", "solution x in [-1/2;1]"], "M_2024_P1_Q5_POLE_INCLUDED"),
        ("2024_P1_Q5.5", "Preserve domain and range.", ["h(x)=-f(x)", "I reflected in x-axis with no vertical translation"], "M_2024_P1_Q5_TRANSFORM_RANGE_CHANGED"),
    ]
    for qid, prompt, lines, expected_mid in cases:
        result = diagnose("functions.hyperbola.parameter", lines[-1], "different", prompt=prompt, question_id=qid, learner_lines=lines)
        assert result.misconception_id == expected_mid
    controls = [
        ("2024_P1_Q5.1", "domain excludes x=1", "p=-1", ["-p=1", "p=-1"]),
        ("2024_P1_Q5.2", "x=1; g(x)=x-3", "y=-2", ["g(1)=-2", "q=-2"]),
        ("2024_P1_Q5.3", "f(x)=a/(x-1)-2", "a=-3", ["1=a/(0-1)-2", "a=-3"]),
        ("2024_P1_Q5.4", "f(x)>=0", "-1/2<=x<1", ["zero=-1/2", "x in [-1/2;1)"]),
        ("2024_P1_Q5.5", "preserve domain and range", "reflect about x=1", ["reflect about x=1"]),
    ]
    for qid, prompt, answer, lines in controls:
        result = diagnose("functions.hyperbola.parameter", answer, answer, prompt=prompt, question_id=qid, learner_lines=lines)
        assert result.misconception_id is None


def test_q5_4_official_open_pole_endpoint_is_required_for_full_marks():
    qid = "2024_P1_Q5.4"
    wrong = grade_steps(qid, ["x=-1/2", "x in [-1/2;1]"])
    correct = grade_steps(qid, ["x=-1/2", "x in [-1/2;1)"])
    assert wrong["total_marks"] == correct["total_marks"] == 3
    assert wrong["awarded_marks"] == 1
    assert correct["awarded_marks"] == 3
    f = lambda x: Fraction(-3, 1) / (x - 1) - 2
    assert f(Fraction(-1, 2)) == 0
    assert f(Fraction(0)) > 0 and f(Fraction(2)) < 0
    assert Fraction(1) - 1 == 0  # the included right endpoint is the pole


def test_every_q5_pool_is_30_exact_identity_math_and_marking_validated():
    problems = {item.problem_id: item for item in load_year_questions(2024, paper="P1")}
    link_sets = []
    for sub in ("5.1", "5.2", "5.3", "5.4", "5.5"):
        payload = json.loads((ROOT / "data/processed/tutor/variant_pools" / f"2024_P1_Q{sub}_pool.json").read_text(encoding="utf-8"))
        variants = payload["variants"]
        assert len(variants) == 30
        assert len({variant["variant_question"] for variant in variants}) == 30
        link_sets.append({variant["variant_set_id"] for variant in variants})
        for variant in variants:
            assert variant["source_year"] == 2024 and variant["source_paper"] == "P1"
            assert variant["source_question_id"] == "2024_P1_Q5"
            assert variant["source_subquestion"] == sub
            assert variant["skill_id"] == problems[f"2024_P1_Q{sub}"].skill_id
            package = _validate_variant_package(variant, year=2024, paper="P1", subquestion=sub, path_year=2024, path_paper="P1", problem=problems[f"2024_P1_Q{sub}"])
            assert package["identity_status"] == "YEAR_SCOPED_BY_FILENAME"
            assert package["mathematics"]["status"] == "VALIDATED", (sub, variant["variant_id"], package["mathematics"])
            assert package["tutor_answer_comparator_status"] == "PASS"
            assert package["demonstration_status"] == "VALIDATED"
            assert package["marking_status"] == "VALIDATED"
    assert all(group == link_sets[0] for group in link_sets[1:])


def test_every_q5_variant_runs_response_types_diagnosis_teaching_and_probe_in_temp_store():
    with tempfile.TemporaryDirectory(prefix="methodmarker-s7-q5-") as temp_dir:
        store = open_store(Path(temp_dir) / "synthetic-q5.sqlite")
        try:
            report = _run_exact_variant_scenarios(2024, "P1", store, only_subquestions={"5.1", "5.2", "5.3", "5.4", "5.5"})
            assert report["failure_count"] == 0, report["failures"][:4]
            assert report["scenario_count"] == 900
            assert report["counts"]["variant_teaching_delivered_and_linked"] == 150
            assert report["counts"]["variant_teaching_probes_correct"] == 150
            for sub in ("5.1", "5.2", "5.3", "5.4", "5.5"):
                row = report["per_question"][f"2024_P1_Q{sub}"]
                assert row["correct_answer_math_VALIDATED"] == 30
                assert row["correct_answers_accepted"] == 30
                assert row["valid_alternatives_accepted"] == 30
                assert row["valid_alternative_full_marks"] == 30
                assert row["partial_method_below_full"] == 30
                assert row["supported_misconceptions_recognized"] == 30
                assert row["unsupported_work_not_misdiagnosed"] == 60
                assert row["variant_teaching_delivered_and_linked"] == 30
                assert row["variant_teaching_probes_correct"] == 30
            attempt_ids = [row[0] for row in store.conn.execute("SELECT attempt_id FROM attempt").fetchall()]
            assert len(attempt_ids) == 900
            assert all(store.get_attempt_provenance(attempt_id) == "synthetic" for attempt_id in attempt_ids)
        finally:
            store.close()


def test_real_cli_routes_and_delivers_question_scoped_q5_teaching_and_retry():
    report = _run_cli_objective_smokes([2024], "P1")
    q5 = {row["question_id"]: row for row in report["cases"] if row.get("question_id", "").startswith("2024_P1_Q5.")}
    assert set(q5) == {f"2024_P1_Q5.{sub}" for sub in ("1", "2", "3", "4", "5")}
    assert all(row["status"] == "PASS" for row in q5.values())
    assert all(row["delivered"] and row["attempt_link_matches"] and row["version_hash_present"] for row in q5.values())
    assert all(row["probe_correct"] and row["retry_status"] == "PASS" for row in q5.values())
    assert all(row["variant_attempt_provenance"] == ["synthetic"] for row in q5.values())

