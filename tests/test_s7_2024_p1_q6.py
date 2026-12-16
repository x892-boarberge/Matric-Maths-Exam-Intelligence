from __future__ import annotations

import json
import tempfile
from fractions import Fraction
from pathlib import Path

from src.tutor.diagnosis import diagnose
from src.tutor.learner_store import open_store
from src.tutor.question_loader import load_year_questions
from src.tutor.whole_paper_quality_gate import ROOT, _run_cli_objective_smokes, _run_exact_variant_scenarios, _validate_variant_package
from src.tutor.step_grader import grade_steps, load_steps


def test_official_q6_source_memo_and_four_mark_vertical_distance_are_reconciled():
    problems = {item.problem_id: item for item in load_year_questions(2024, paper="P1") if item.problem_id.startswith("2024_P1_Q6.")}
    assert set(problems) == {f"2024_P1_Q6.{sub}" for sub in ("1", "2", "3", "4")}
    assert "turning point" in problems["2024_P1_Q6.1"].prompt.lower()
    assert "C(3;8)" in problems["2024_P1_Q6.2"].prompt
    assert "maximum length" in problems["2024_P1_Q6.3"].prompt.lower()
    assert "tangent" in problems["2024_P1_Q6.4"].prompt.lower()
    assert (ROOT / "data/processed/diagrams/pages/2024_P1_p06.png").is_file()
    assert (ROOT / "data/raw/memos/2024_nov_p1_memo_maths.pdf").is_file()
    steps = load_steps(ROOT / "data/processed/memo_step_marks/memo_step_marks_2024_P1.csv")
    totals = {}
    for step in steps["2024_P1_Q6.3"]:
        totals[step["method_group"]] = totals.get(step["method_group"], 0) + step["marks"]
    assert totals == {"A": 4, "B": 4}
    derivative_method = grade_steps("2024_P1_Q6.3", [
        "EH=-x^2+4x+5-(2x+2)", "EH=-x^2+2x+3", "x=1", "EH_max=4",
    ])
    vertex_method = grade_steps("2024_P1_Q6.3", [
        "EH=-x^2+4x+5-(2x+2)", "EH=-x^2+2x+3", "x=-b/(2a)=1", "EH_max=4",
    ])
    assert derivative_method["awarded_marks"] == derivative_method["total_marks"] == 4
    assert vertex_method["awarded_marks"] == vertex_method["total_marks"] == 4


def test_original_q6_geometry_optimisation_and_tangency_recompute():
    f = lambda x: -x*x + 4*x + 5
    g = lambda x: 2*x + 2
    assert f(2) == 9
    assert f(-1) == g(-1) == 0
    assert f(3) == g(3) == 8
    distance = lambda x: f(x) - g(x)
    assert distance(1) == 4
    assert Fraction((-1 - 3) ** 2, 4 * (-1 - 1)) == -2


def test_q6_4_documents_all_three_official_memo_routes_and_recomputes_each():
    playbook = json.loads((ROOT / "data/processed/tutor/playbooks/2024_P1_Q6.json").read_text(encoding="utf-8"))
    item = playbook["subquestions"]["6.4"]
    demonstration = item["demonstration"]
    assert "Official memo route A" in demonstration
    assert "Official memo route B" in demonstration
    assert "Official memo route C" in demonstration
    assert "Delta=(2m-2)^2-4(m^2-4m-3)=8m+16=0" in demonstration
    assert "f'(x)=-2x+4=2 gives x=1" in demonstration
    assert "The official memorandum allocates 5 marks to each alternative method." in demonstration

    # Route A: at m=-2 the contact coordinate is x=3 and both curves equal 8.
    m = -2
    tangent_x = 1 - m
    f = lambda x: -x * x + 4 * x + 5
    k = lambda x: f(x + m)
    g = lambda x: 2 * x + 2
    k_prime = lambda x: -2 * x - 2 * m + 4
    assert tangent_x == 3
    assert k_prime(tangent_x) == 2
    assert k(tangent_x) == g(tangent_x) == 8

    # Route B: the intersection quadratic has a repeated root exactly at m=-2.
    discriminant = lambda parameter: (2 * parameter - 2) ** 2 - 4 * (parameter**2 - 4 * parameter - 3)
    assert discriminant(m) == 0

    # Route C: f's tangent of gradient 2 is at (1,8); the translated point is (3,8).
    f_prime = lambda x: -2 * x + 4
    assert f_prime(1) == 2 and f(1) == 8
    assert g(3) == 8 and 3 + m == 1

    steps = load_steps(ROOT / "data/processed/memo_step_marks/memo_step_marks_2024_P1.csv")
    group_totals = {}
    for step in steps["2024_P1_Q6.4"]:
        group_totals[step["method_group"]] = group_totals.get(step["method_group"], 0) + step["marks"]
    assert group_totals == {"A": 5, "B": 5, "C": 5}

    route_a = ["k'(x)=-2x-2m+4", "k'(x)=2", "x=1-m", "k(1-m)=g(1-m)", "m=-2"]
    route_b = [
        "-x^2-2*m*x-m^2+4*x+4*m+5=2*x+2",
        "0=x^2+(2*m-2)*x+m^2-4*m-3",
        "Delta=(2*m-2)^2-4*(m^2-4*m-3)",
        "Delta=8*m+16=0",
        "m=-2",
    ]
    route_c = ["f'(x)=-2*x+4=2", "x=1", "y=8", "translate 2 units to the right", "m=-2"]
    for route in (route_a, route_b, route_c):
        result = grade_steps("2024_P1_Q6.4", route)
        assert result["total_marks"] == 5
        assert result["awarded_marks"] == 5

    # A line value plus the correct parameter is not evidence that the curve
    # and line meet at the candidate contact point.
    route_a_without_contact = grade_steps("2024_P1_Q6.4", [
        "k'(x)=-2x-2m+4", "k'(x)=2", "x=1-m", "g(1-m)=4-2m", "m=-2",
    ])
    assert route_a_without_contact["total_marks"] == 5
    assert route_a_without_contact["awarded_marks"] == 4

    # Route B awards source-supported method ticks, but an incorrect discriminant
    # result cannot receive the final answer mark or full marks.
    partial_b = grade_steps("2024_P1_Q6.4", route_b[:4])
    incorrect_b = grade_steps("2024_P1_Q6.4", [
        *route_b[:3], "Delta=8*m-16=0", "m=2",
    ])
    assert partial_b["total_marks"] == 5 and partial_b["awarded_marks"] == 4
    assert incorrect_b["total_marks"] == 5 and incorrect_b["awarded_marks"] < 5

    # The grader selects the best alternative method; evidence from all routes
    # together must never add their separate five-mark totals.
    combined = grade_steps("2024_P1_Q6.4", route_a + route_b + route_c)
    assert combined["total_marks"] == 5
    assert combined["awarded_marks"] == 5


def test_q6_diagnoses_require_explicit_mathematical_steps():
    cases = [
        ("2024_P1_Q6.1", "f(x)=-x^2+4x+5", ["a=-1,b=4", "x=b/(2a)=-2"], "M_2024_P1_Q6_VERTEX_SIGN"),
        ("2024_P1_Q6.2", "Line through A and C", ["A=(r;0); C=(3;y_C)", "m=(x_C-x_A)/(y_C-y_A)"], "M_2024_P1_Q6_SECANT_SLOPE_REVERSAL"),
        ("2024_P1_Q6.3", "Find EH with f above g", ["EH is a vertical length", "EH=g(x)-f(x)"], "M_2024_P1_Q6_VERTICAL_DISTANCE_ORDER"),
        ("2024_P1_Q6.4", "g tangent to k", ["k'(x)=g'(x)", "I solved for m from gradients only"], "M_2024_P1_Q6_TANGENCY_POINT_NOT_CHECKED"),
    ]
    for qid, prompt, lines, expected in cases:
        result = diagnose("functions.parabola.parameter", lines[-1], "different", prompt=prompt, question_id=qid, learner_lines=lines)
        assert result.misconception_id == expected
    controls = [
        ("2024_P1_Q6.1", "f(x)=-x^2+4x+5", "B=(2;9)", ["x=-b/(2a)=2", "y=f(2)=9"]),
        ("2024_P1_Q6.2", "Line through A and C", "y=2x+2", ["A=(-1;0)", "m=2", "y=2x+2"]),
        ("2024_P1_Q6.3", "Maximum EH", "EH_max=4", ["EH=f(x)-g(x)", "x=1", "EH=4"]),
        ("2024_P1_Q6.4", "Tangent condition", "m=-2", ["k'(x)=g'(x)", "k(x)=g(x)", "m=-2"]),
    ]
    for qid, prompt, answer, lines in controls:
        result = diagnose("functions.parabola.parameter", answer, answer, prompt=prompt, question_id=qid, learner_lines=lines)
        assert result.misconception_id is None


def test_all_q6_pools_have_30_exact_linked_variants_and_validated_mathematics_and_memos():
    problems = {item.problem_id: item for item in load_year_questions(2024, paper="P1")}
    linked = []
    for sub in ("6.1", "6.2", "6.3", "6.4"):
        payload = json.loads((ROOT / "data/processed/tutor/variant_pools" / f"2024_P1_Q{sub}_pool.json").read_text(encoding="utf-8"))
        variants = payload["variants"]
        assert len(variants) == 30
        assert len({variant["variant_question"] for variant in variants}) == 30
        linked.append({variant["variant_set_id"] for variant in variants})
        for variant in variants:
            assert variant["source_year"] == 2024 and variant["source_paper"] == "P1"
            assert variant["source_question_id"] == "2024_P1_Q6"
            assert variant["source_subquestion"] == sub
            assert variant["skill_id"] == problems[f"2024_P1_Q{sub}"].skill_id
            result = _validate_variant_package(variant, year=2024, paper="P1", subquestion=sub, path_year=2024, path_paper="P1", problem=problems[f"2024_P1_Q{sub}"])
            assert result["identity_status"] == "YEAR_SCOPED_BY_FILENAME"
            assert result["mathematics"]["status"] == "VALIDATED", (sub, variant["variant_id"], result["mathematics"])
            assert result["tutor_answer_comparator_status"] == "PASS"
            assert result["demonstration_status"] == "VALIDATED"
            assert result["marking_status"] == "VALIDATED"
    assert all(group == linked[0] for group in linked)


def test_every_q6_variant_uses_marking_diagnosis_teaching_probes_and_synthetic_attempts():
    with tempfile.TemporaryDirectory(prefix="methodmarker-s7-q6-") as temp_dir:
        store = open_store(Path(temp_dir) / "synthetic-q6.sqlite")
        try:
            report = _run_exact_variant_scenarios(2024, "P1", store, only_subquestions={"6.1", "6.2", "6.3", "6.4"})
            assert report["failure_count"] == 0, report["failures"][:4]
            assert report["scenario_count"] == 720
            assert report["counts"]["variant_teaching_delivered_and_linked"] == 120
            assert report["counts"]["variant_teaching_probes_correct"] == 120
            for sub in ("6.1", "6.2", "6.3", "6.4"):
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


def test_actual_cli_delivers_q6_teaching_probe_and_variant_retry():
    report = _run_cli_objective_smokes([2024], "P1")
    rows = {row["question_id"]: row for row in report["cases"] if row.get("question_id", "").startswith("2024_P1_Q6.")}
    assert set(rows) == {f"2024_P1_Q6.{sub}" for sub in ("1", "2", "3", "4")}
    assert all(row["status"] == "PASS" for row in rows.values())
    assert all(row["attempt_link_matches"] and row["version_hash_present"] and row["probe_correct"] for row in rows.values())
    assert all(row["retry_status"] == "PASS" and row["variant_attempt_provenance"] == ["synthetic"] for row in rows.values())

