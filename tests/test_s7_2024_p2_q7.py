from __future__ import annotations

import csv
import json
import math
from fractions import Fraction

import pytest

from scripts.cli_tutor import _load_variant_pool_for_problem
from src.tutor.diagnosis import diagnose
from src.tutor.question_loader import load_year_questions
from src.tutor.step_grader import grade_steps_inline, load_steps
from src.tutor.variant_pool_identity import validate_variant_identity
from src.tutor.whole_paper_quality_gate import ROOT


SUBS = ("7.1", "7.2", "7.3.1", "7.3.2", "7.4")
SKILLS = {
    "7.1": "trig.graph.value",
    "7.2": "trig.graph.inequality",
    "7.3.1": "trig.graph.period",
    "7.3.2": "trig.graph.sketch",
    "7.4": "trig.equation.general",
}
OFFICIAL_MARKS = {"7.1": 1, "7.2": 2, "7.3.1": 1, "7.3.2": 3, "7.4": 4}


def _read(path):
    return json.loads(path.read_text(encoding="utf-8"))


def _pool(sub):
    return _read(ROOT / "data/processed/tutor/variant_pools" / f"2024_P2_Q{sub}_pool.json")


def _diagnostic_row(sub):
    with (ROOT / "data/processed/diagnostics/diagnostic_errors_v9.csv").open(
        newline="", encoding="utf-8-sig"
    ) as stream:
        rows = csv.DictReader(stream)
        return next(
            row for row in rows
            if row["year"] == "2024"
            and row["paper"] == "P2"
            and row["question_number"] == "7"
            and row["subquestion_ref"] == sub
            and row["source_section"] == "errors"
        )


def _validate_variant(item, sub):
    assert item["source_year"] == 2024
    assert item["source_paper"] == "P2"
    assert item["source_question_id"] == "2024_P2_Q7"
    assert item["source_subquestion"] == sub
    assert item["skill_id"] == SKILLS[sub]
    assert validate_variant_identity(
        item, year=2024, paper="P2", subquestion=sub, skill_id=SKILLS[sub]
    ) is None


def test_q7_official_source_graph_marks_and_exact_g_construction():
    playbook = _read(ROOT / "data/processed/tutor/playbooks/2024_P2_Q7.json")
    template = _read(ROOT / "data/processed/tutor/question_templates/template_2024_P2_Q7.json")
    source_image = ROOT / "data/processed/diagrams/verify/template_2024_P2_Q7.png"
    assert (ROOT / "data/raw/exams/2024_nov_p2_exam_maths.pdf").is_file()
    assert (ROOT / "data/raw/memos/2024_nov_p2_memo_maths.pdf").is_file()
    assert source_image.is_file()
    assert source_image.read_bytes().startswith(b"\x89PNG\r\n\x1a\n")
    assert playbook["source"]["exam_printed_page"] == 9
    assert playbook["source"]["memo_printed_page"] == 16
    assert playbook["source"]["source_page_visual"] == "data/processed/diagrams/verify/template_2024_P2_Q7.png"
    assert playbook["total_marks"] == sum(OFFICIAL_MARKS.values()) == 11
    assert {item["n"]: item["marks"] for item in template["subquestions"]} == OFFICIAL_MARKS
    assert "f(x)≤0" in playbook["source_question_text"]
    assert "2cos^3 x-sin x=0" in playbook["source_question_text"]
    review = playbook["graph_source_review"]
    assert review["f_graph"]["vertical_asymptotes"] == [-90, 90]
    assert review["f_graph"]["x_intercepts"] == [-180, 0, 180]
    assert review["g_graph"]["period_degrees"] == 180
    assert review["g_graph"]["range"] == "[0;2]"
    assert review["g_graph"]["visual_rendering_status"].startswith("NOT_VERIFIED")
    assert [item["x_degrees"] for item in review["g_graph"]["key_points"]] == [-180, -135, -90, -45, 0, 45, 90, 135, 180]
    assert [(item["x_degrees"], item["y"]) for item in review["g_graph"]["turning_points_inside_interval"]] == [(-90, 0), (0, 2), (90, 0)]
    assert playbook["subquestions"]["7.4"]["graph_intersection_check"]["f_graph_intersections_degrees"] == [-135, 45]
    assert playbook["subquestions"]["7.4"]["expected"] == "x=45°+180°k, k∈Z"
    for sub in SUBS:
        item = playbook["subquestions"][sub]
        assert item["question_id"] == f"2024_P2_Q{sub}"
        assert item["skill_id"] == SKILLS[sub]
        assert item["memo_marks_total"] == OFFICIAL_MARKS[sub]
        assert len(item["hint_ladder"]) == 3
        assert item["teaching_objective_ids"]


def test_q71_q72_tangent_pools_are_unique_and_interval_correct():
    pool71, pool72 = _pool("7.1"), _pool("7.2")
    assert pool71["activation_status"] == pool72["activation_status"] == "draft_only_pending_P2_completion_ledger_approval"
    assert len(pool71["variants"]) == len(pool72["variants"]) == 30
    for index, (item71, item72) in enumerate(zip(pool71["variants"], pool72["variants"])):
        shift = 3 * index
        _validate_variant(item71, "7.1")
        _validate_variant(item72, "7.2")
        assert item71["parameters"]["phase_shift_degrees"] == shift
        assert item72["parameters"]["phase_shift_degrees"] == shift
        assert item71["expected_answer"] == f"x={90 + shift} degrees"
        assert item72["expected_answer"] == f"x={shift - 180} degrees or {shift - 90} degrees<x<={shift} degrees"
        assert "in the diagram" not in item71["variant_question"].lower()
        assert "in the diagram" not in item72["variant_question"].lower()
        assert 0 <= 90 + shift <= 180
        # Test the shifted tan sign at a point inside the requested non-positive interval.
        x = shift - 45
        assert math.tan(math.radians(x - shift)) < 0


def test_q731_period_variants_match_cosine_frequency():
    pool = _pool("7.3.1")
    assert pool["activation_status"] == "draft_only_pending_P2_completion_ledger_approval"
    assert len(pool["variants"]) == 30
    assert pool["variants"][0]["parameters"]["frequency"] == 2
    periods = []
    for item in pool["variants"]:
        _validate_variant(item, "7.3.1")
        n = item["parameters"]["frequency"]
        period = Fraction(360, n)
        periods.append(period)
        assert Fraction(item["expected_answer"].replace("period=", "").replace(" degrees", "")) == period
        x = 23.0
        assert math.isclose(math.cos(math.radians(n * (x + 360 / n))) + 1, math.cos(math.radians(n * x)) + 1, abs_tol=1e-12)
    assert len(set(periods)) == 30


def test_q732_graph_variants_include_exact_intercepts_and_turning_coordinates():
    pool = _pool("7.3.2")
    assert pool["activation_status"] == "draft_only_pending_P2_completion_ledger_approval"
    assert pool["visual_rendering_status"].startswith("NOT_VERIFIED")
    assert len(pool["variants"]) == 30
    for index, item in enumerate(pool["variants"], 1):
        _validate_variant(item, "7.3.2")
        A = item["parameters"]["vertical_scale"]
        assert A == index
        table = item["parameters"]["key_point_table"]
        expected = [(-180, 2*A), (-135, A), (-90, 0), (-45, A), (0, 2*A), (45, A), (90, 0), (135, A), (180, 2*A)]
        assert [(point["x_degrees"], point["y_value"]) for point in table] == expected
        assert item["parameters"]["range"] == [0, 2*A]
        assert item["parameters"]["x_intercepts"] == [[-90, 0], [90, 0]]
        assert item["parameters"]["y_intercept"] == [0, 2*A]
        for x, y in expected:
            actual = A * (math.cos(math.radians(2*x)) + 1)
            assert math.isclose(actual, y, abs_tol=1e-12)


def test_q74_general_solution_family_preserves_both_source_intersections():
    pool = _pool("7.4")
    assert pool["activation_status"] == "draft_only_pending_P2_completion_ledger_approval"
    assert len(pool["variants"]) == 30
    assert pool["variants"][0]["parameters"]["angle_multiplier"] == 1
    for item in pool["variants"]:
        _validate_variant(item, "7.4")
        n = item["parameters"]["angle_multiplier"]
        assert item["parameters"]["graph_intersections_in_u"] == [-135, 45]
        assert item["expected_answer"] == ("x=45+180k degrees, k in Z" if n == 1 else f"x=(45+180k)/{n} degrees, k in Z")
        for k in (-2, -1, 0, 1, 2):
            x = (45 + 180*k) / n
            u = n * x
            assert math.isclose(2*math.cos(math.radians(u))**3 - math.sin(math.radians(u)), 0.0, abs_tol=1e-12)
        assert "cos u=0" in item["demonstration"]


def test_all_150_pool_demonstrations_receive_official_marks():
    for sub in SUBS:
        for item in _pool(sub)["variants"]:
            score = grade_steps_inline(item["step_scheme"], item["demonstration"].splitlines())
            assert score["awarded_marks"] == score["total_marks"] == OFFICIAL_MARKS[sub], (sub, item["variant_id"], score)
            if item.get("alternative_working"):
                score = grade_steps_inline(item["step_scheme"], item["alternative_working"])
                assert score["awarded_marks"] == score["total_marks"] == OFFICIAL_MARKS[sub], (sub, item["variant_id"], "alternative", score)


def test_dbe_rows_and_objectives_preserve_hypothetical_status():
    playbook = _read(ROOT / "data/processed/tutor/playbooks/2024_P2_Q7.json")
    diagnostic_path = ROOT / "data/processed/diagnostics/diagnostic_errors_v9.csv"
    with diagnostic_path.open(newline="", encoding="utf-8-sig") as stream:
        reader = csv.DictReader(stream)
        assert {"year", "paper", "question_number", "subquestion_ref", "source_section", "source"}.issubset(reader.fieldnames)
        assert "row_id" not in reader.fieldnames and "page" not in reader.fieldnames
    for sub in SUBS:
        item = playbook["subquestions"][sub]
        objective_id = item["teaching_objective_ids"][0]
        objective_path = objective_id.removesuffix("_V1") + ".json"
        objective = _read(ROOT / "data/processed/tutor/teaching_objectives" / objective_path)
        row = _diagnostic_row(sub)
        assert objective["question_id"] == f"2024_P2_Q{sub}"
        assert objective["skill_id"] == SKILLS[sub]
        assert objective["trigger_misconception"] is None
        assert objective["dbe_source"]["page_reference_status"] == "not recorded in processed row"
        assert "hypothetical" in objective["authoring_note"].lower()
        assert row["source"] == "DBE diagnostic" and row["source_section"] == "errors"
        evidence = item["common_error_evidence"]
        lookup = {key: row[key] for key in ("year", "paper", "question_number", "subquestion_ref", "source_section", "source")}
        assert evidence["diagnostic_row_lookup"] == lookup
        assert "no stable row id" in evidence["diagnostic_row_identity_status"].lower()
        assert "source_row_id" not in evidence


def test_q74_unverified_polynomial_route_is_not_presented_as_memo_alternative():
    playbook = _read(ROOT / "data/processed/tutor/playbooks/2024_P2_Q7.json")
    q74 = playbook["subquestions"]["7.4"]
    assert len(q74["acceptable_alternative_methods"]) == 1
    assert "factor" in q74["acceptable_alternative_methods"][0].lower()
    assert "t=tan x" not in json.dumps(q74["acceptable_alternative_methods"])
    enrichment = q74["mathematical_enrichment"][0]
    assert "t=tan x" in enrichment["method"]
    assert enrichment["verification_status"].startswith("NOT_VERIFIED")
    assert enrichment["scoring_status"] == "NOT_VERIFIED; no official marks assigned."


def test_current_general_solution_diagnosis_and_control():
    error = diagnose(
        "trig.equation.general",
        "x=45",
        "x=45+180k, k in Z",
        prompt="Determine the general solution using the graphs.",
        question_id="2024_P2_Q7.4",
        learner_lines=["x=45"],
    )
    assert error.misconception_id == "M_TRIG_GENERAL_INCOMPLETE"
    correct = diagnose(
        "trig.equation.general",
        "x=45+180k, k in Z",
        "x=45+180k, k in Z",
        prompt="Determine the general solution using the graphs.",
        question_id="2024_P2_Q7.4",
        learner_lines=["x=45+180k, k in Z"],
    )
    assert correct.misconception_id is None


def test_runtime_skills_match_and_cli_keeps_q7_pools_hidden_pending_ledger():
    problems = {item.problem_id: item for item in load_year_questions(2024, paper="P2")}
    for sub in SUBS:
        question = problems[f"2024_P2_Q{sub}"]
        assert question.skill_id == SKILLS[sub]
        assert _load_variant_pool_for_problem(question, sub) == []


@pytest.mark.xfail(strict=True, reason="Integrator-owned shared step rows are missing for Q7.3.2; official graph sketch is 3 marks.")
def test_shared_q732_step_rows_match_official_total():
    steps = load_steps(question_id="2024_P2_Q7.3.2")
    qid = "2024_P2_Q7.3.2"
    assert qid in steps
    assert sum(step["marks"] for step in steps[qid]) == OFFICIAL_MARKS["7.3.2"]


@pytest.mark.xfail(strict=True, reason="Integrator-owned shared step marks total 3 for Q7.4; official memo assigns 4.")
def test_shared_q74_step_total_matches_official_total():
    steps = load_steps(question_id="2024_P2_Q7.4")["2024_P2_Q7.4"]
    assert sum(step["marks"] for step in steps) == OFFICIAL_MARKS["7.4"]
