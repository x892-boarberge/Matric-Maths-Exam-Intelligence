from __future__ import annotations

import csv
import json
from fractions import Fraction
from math import gcd

import pytest

from scripts.cli_tutor import _load_variant_pool_for_problem
from src.tutor.diagnosis import diagnose
from src.tutor.question_loader import load_year_questions
from src.tutor.step_grader import grade_steps_inline, load_steps
from src.tutor.variant_pool_identity import validate_variant_identity
from src.tutor.whole_paper_quality_gate import ROOT


SUBS = ("5.1.1", "5.1.2", "5.1.3", "5.2")
SKILLS = {
    "5.1.1": "trig.reduction.cos",
    "5.1.2": "trig.double_angle",
    "5.1.3": "trig.compound.sin",
    "5.2": "trig.identity.simplify",
}
OFFICIAL_MARKS = {"5.1.1": 2, "5.1.2": 2, "5.1.3": 4, "5.2": 4}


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
            and row["question_number"] == "5"
            and row["subquestion_ref"] == sub
            and row["source_section"] == "errors"
        )


def _symbolic_answer(multiplier):
    value = Fraction(-multiplier, 4)
    numerator = value.numerator
    denominator = value.denominator
    if abs(numerator) == 1:
        return "-p" if denominator == 1 else f"-p/{denominator}"
    if denominator == 1:
        return f"{numerator}p"
    return f"{numerator}p/{denominator}"


def test_q5_source_marks_and_accessible_quadrant_support():
    playbook = _read(ROOT / "data/processed/tutor/playbooks/2024_P2_Q5.json")
    template = _read(ROOT / "data/processed/tutor/question_templates/template_2024_P2_Q5.json")
    assert (ROOT / "data/raw/exams/2024_nov_p2_exam_maths.pdf").is_file()
    assert (ROOT / "data/raw/memos/2024_nov_p2_memo_maths.pdf").is_file()
    assert playbook["source"]["exam_printed_page"] == 7
    assert playbook["source"]["memo_printed_pages"] == {"5.1.1-5.1.3": 12, "5.2": 13}
    assert playbook["source"]["general_diagram_instruction"]["printed_page"] == 2
    assert playbook["total_marks"] == sum(OFFICIAL_MARKS.values()) == 12
    assert {item["n"]: item["marks"] for item in template["subquestions"]} == OFFICIAL_MARKS
    assert playbook["diagram"]["source_image"] == "data/processed/diagrams/pages/2024_P2_p07.png"
    assert "counter-clockwise" in playbook["diagram"]["accessible_description"].lower()
    assert "third quadrant" in playbook["diagram"]["accessible_description"].lower()
    assert "not necessarily drawn to scale" in playbook["diagram"]["not_to_scale_instruction"].lower()
    assert "drafts pending p2 completion-ledger approval" in playbook["integration_status"].lower()
    assert set(playbook["subquestions"]) == set(SUBS)
    assert playbook["subquestions"]["5.1.3"]["geometric_construction"]["construction_guard"].startswith("The sketch is schematic")
    for sub in SUBS:
        item = playbook["subquestions"][sub]
        assert item["question_id"] == f"2024_P2_Q{sub}"
        assert item["skill_id"] == SKILLS[sub]
        assert item["memo_marks_total"] == OFFICIAL_MARKS[sub]
        assert len(item["hint_ladder"]) == 3
        assert item["teaching_objective_ids"]
        assert "See alternate" not in json.dumps(item)
    assert len(playbook["subquestions"]["5.1.2"]["acceptable_alternative_methods"]) == 2
    assert "expansion route" in playbook["subquestions"]["5.2"]["official_method"].lower()


def test_all_90_linked_pythagorean_variants_are_exact_and_mathematically_verified():
    pools = {sub: _pool(sub) for sub in ("5.1.1", "5.1.2", "5.1.3")}
    shared_pairs = None
    shared_ids = None
    for sub, pool in pools.items():
        assert pool["pool_id"] == f"2024_P2_Q{sub}_S7"
        assert pool["activation_status"] == "draft_only_pending_P2_completion_ledger_approval"
        assert pool["source"]["exam_printed_page"] == 7
        assert len(pool["variants"]) == 30
        pairs = [(v["parameters"]["triangle_a"], v["parameters"]["triangle_b"], v["parameters"]["hypotenuse"]) for v in pool["variants"]]
        set_ids = [v["variant_set_id"] for v in pool["variants"]]
        if shared_pairs is None:
            shared_pairs, shared_ids = pairs, set_ids
        assert pairs == shared_pairs
        assert set_ids == shared_ids
        assert len(set(pairs)) == len(set_ids) == 30
        assert pairs[0] == (3, 4, 5)
        for index, (item, (a, b, c)) in enumerate(zip(pool["variants"], pairs), 1):
            params = item["parameters"]
            assert item["source_year"] == 2024 and item["source_paper"] == "P2"
            assert item["source_question_id"] == "2024_P2_Q5"
            assert item["source_subquestion"] == sub
            assert item["skill_id"] == SKILLS[sub]
            assert validate_variant_identity(
                item, year=2024, paper="P2", subquestion=sub, skill_id=SKILLS[sub]
            ) is None
            assert item["variant_set_id"] == f"2024_P2_Q5_TRIG_LINKED_{index:02d}"
            assert params["point_P"] == [-a, -b]
            assert "in the diagram" not in item["variant_question"].lower()
            assert f"P(-{a};-{b})" in item["variant_question"]
            assert "positive x-axis" in item["variant_question"]
            assert a < b and gcd(a, b) == 1
            assert a * a + b * b == c * c
            if sub == "5.1.1":
                assert item["expected_answer"] == f"cos A=-{a}/{c}"
                assert Fraction(-a, c) == Fraction(item["expected_answer"].split("=")[1])
            elif sub == "5.1.2":
                answer = Fraction(item["expected_answer"].split("=")[1])
                assert answer == Fraction(a * a - b * b, c * c)
            else:
                answer = Fraction(item["expected_answer"].split("=")[1])
                assert answer == Fraction(3 * b + 4 * a, 5 * c)
                assert "90 degrees" in item["variant_question"]
            assert len(item["step_scheme"]) >= OFFICIAL_MARKS[sub]


def test_q52_symbolic_variants_preserve_the_source_identity_and_marks():
    pool = _pool("5.2")
    assert pool["activation_status"] == "draft_only_pending_P2_completion_ledger_approval"
    assert len(pool["variants"]) == 30
    assert [item["parameters"]["multiplier"] for item in pool["variants"]] == list(range(1, 31))
    assert pool["variants"][0]["expected_answer"] == "-p/4"
    assert len({item["variant_question"] for item in pool["variants"]}) == 30
    for index, item in enumerate(pool["variants"], 1):
        multiplier = item["parameters"]["multiplier"]
        assert item["variant_set_id"] == f"2024_P2_Q5_SYMBOLIC_{index:02d}"
        assert item["source_subquestion"] == "5.2"
        assert item["skill_id"] == SKILLS["5.2"]
        assert validate_variant_identity(
            item, year=2024, paper="P2", subquestion="5.2", skill_id=SKILLS["5.2"]
        ) is None
        assert item["expected_answer"] == _symbolic_answer(multiplier)
        assert len(item["step_scheme"]) == 8
        assert {step["method_group"] for step in item["step_scheme"]} == {"A", "B"}


def test_official_methods_and_pool_demonstrations_receive_declared_marks():
    for sub in SUBS:
        pool = _pool(sub)
        for item in pool["variants"]:
            result = grade_steps_inline(item["step_scheme"], item["demonstration"].splitlines())
            assert result["awarded_marks"] == result["total_marks"] == OFFICIAL_MARKS[sub]
            assert "See alternate" not in json.dumps(item)
            if item.get("alternative_working"):
                alternative = grade_steps_inline(item["step_scheme"], item["alternative_working"])
                assert alternative["awarded_marks"] == alternative["total_marks"] == OFFICIAL_MARKS[sub]
            if item.get("additional_alternative_working"):
                alternative = grade_steps_inline(item["step_scheme"], item["additional_alternative_working"])
                assert alternative["awarded_marks"] == alternative["total_marks"] == OFFICIAL_MARKS[sub]


def test_dbe_rows_and_objectives_preserve_evidence_without_active_triggers():
    playbook = _read(ROOT / "data/processed/tutor/playbooks/2024_P2_Q5.json")
    expected_terms = {
        "5.1.1": "r =",
        "5.1.2": "cos 2a",
        "5.1.3": "quadrant",
        "5.2": "multiply the numerator and denominator by 2",
    }
    for sub in SUBS:
        item = playbook["subquestions"][sub]
        objective_id = item["teaching_objective_ids"][0]
        objective_path = objective_id.removesuffix("_V1") + ".json"
        objective = _read(ROOT / "data/processed/tutor/teaching_objectives" / objective_path)
        row = _diagnostic_row(sub)
        assert objective["question_id"] == f"2024_P2_Q{sub}"
        assert objective["skill_id"] == SKILLS[sub]
        assert objective["trigger_misconception"] is None
        assert objective["dbe_source"]["source_dataset"] == "data/processed/diagnostics/diagnostic_errors_v9.csv"
        assert objective["dbe_source"]["page_reference_status"] == "not recorded in processed row"
        assert "hypothetical" in objective["authoring_note"].lower()
        assert row["source"] == "DBE diagnostic" and row["source_section"] == "errors"
        assert expected_terms[sub] in row["error_text"].lower()


def test_q513_quadrant_probe_uses_sine_sign_and_interval_together():
    objective = _read(
        ROOT / "data/processed/tutor/teaching_objectives/TO_2024_P2_Q5_5_1_3_QUADRANT_COMPOUND.json"
    )
    probe = objective["lesson"]["probe"]
    assert "sin C=5/13" in probe["problem"]
    assert "90°<C<360°" in probe["problem"]
    assert probe["expected"] == "Quadrant II; cos C is negative."


def test_supported_double_angle_diagnosis_and_correct_control():
    error = diagnose(
        "trig.double_angle",
        "cos 2A=2cos A",
        "cos 2A=-7/25",
        prompt="Determine cos 2A using a double-angle identity.",
        question_id="2024_P2_Q5.1.2",
        learner_lines=["cos 2A=2cos A"],
    )
    assert error.misconception_id == "M_DOUBLE_ANGLE_LINEAR"
    correct = diagnose(
        "trig.double_angle",
        "cos 2A=2cos^2 A-1=-7/25",
        "cos 2A=-7/25",
        prompt="Determine cos 2A using a double-angle identity.",
        question_id="2024_P2_Q5.1.2",
        learner_lines=["cos 2A=2cos^2 A-1", "cos 2A=-7/25"],
    )
    assert correct.misconception_id is None


def test_cli_keeps_q5_variant_pools_hidden_until_ledger_approval():
    problems = {item.problem_id: item for item in load_year_questions(2024, paper="P2")}
    for sub in SUBS:
        question = problems[f"2024_P2_Q{sub}"]
        assert question.skill_id == SKILLS[sub]
    question = problems["2024_P2_Q5.1.1"]
    assert _load_variant_pool_for_problem(question, "5.1.1") == []


@pytest.mark.xfail(strict=True, reason="Integrator-owned shared step CSV has 3 marks for official two-mark Q5.1.2.")
def test_shared_q512_step_mark_total_matches_official_total():
    steps = load_steps(question_id="2024_P2_Q5.1.2")["2024_P2_Q5.1.2"]
    assert sum(step["marks"] for step in steps) == OFFICIAL_MARKS["5.1.2"]


@pytest.mark.xfail(strict=True, reason="Integrator-owned answer CSV totals Q5.2 as 8; official exam/memo assigns 4.")
def test_shared_q52_answer_mark_total_matches_official_total():
    answer_csv = ROOT / "data/processed/memo_answers/memo_answers_2024_P2.csv"
    with answer_csv.open(encoding="utf-8-sig", newline="") as stream:
        row = next(
            row for row in csv.DictReader(stream)
            if row["question_number"] == "5" and row["subquestion"] == "5.2"
        )
    assert int(row["marks"]) == OFFICIAL_MARKS["5.2"]


@pytest.mark.xfail(strict=True, reason="Integrator-owned aggregate gives Q5.2 8 marks; official exam/memo assigns 4.")
def test_shared_aggregate_q52_mark_total_matches_official_total():
    aggregate = _read(ROOT / "data/processed/tutor/templates/templates_2024_P2.json")
    q52 = next(
        subquestion
        for question in aggregate
        for subquestion in question.get("subquestions", [])
        if subquestion.get("n") == "5.2"
    )
    assert q52["marks"] == OFFICIAL_MARKS["5.2"]
