from __future__ import annotations

import csv
import json
import math
from pathlib import Path

import pytest

from scripts.cli_tutor import _load_variant_pool_for_problem
from src.tutor.diagnosis import diagnose
from src.tutor.question_loader import load_year_questions
from src.tutor.step_grader import grade_steps_inline, load_steps
from src.tutor.variant_pool_identity import validate_variant_identity
from src.tutor.whole_paper_quality_gate import ROOT


SUBS = ("8.1", "8.2")
SKILLS = {"8.1": "trig.3d.length", "8.2": "trig.3d.length"}
OFFICIAL_MARKS = {"8.1": 2, "8.2": 7}
POOL_PENDING = "draft_only_pending_P2_completion_ledger_approval"


def _read(path: Path):
    return json.loads(path.read_text(encoding="utf-8"))


def _playbook():
    return _read(ROOT / "data/processed/tutor/playbooks/2024_P2_Q8.json")


def _pool(sub: str):
    return _read(ROOT / "data/processed/tutor/variant_pools" / f"2024_P2_Q{sub}_pool.json")


def _diagnostic_row(sub: str):
    with (ROOT / "data/processed/diagnostics/diagnostic_errors_v9.csv").open(
        newline="", encoding="utf-8-sig"
    ) as stream:
        return next(
            row for row in csv.DictReader(stream)
            if row["year"] == "2024"
            and row["paper"] == "P2"
            and row["question_number"] == "8"
            and row["subquestion_ref"] == sub
            and row["source_section"] == "errors"
        )


def _validate_variant(item, sub: str):
    assert item["source_year"] == 2024
    assert item["source_paper"] == "P2"
    assert item["source_question_id"] == "2024_P2_Q8"
    assert item["source_subquestion"] == sub
    assert item["skill_id"] == SKILLS[sub]
    assert validate_variant_identity(
        item, year=2024, paper="P2", subquestion=sub, skill_id=SKILLS[sub]
    ) is None


def _source_geometry():
    radians = math.pi / 180
    ac = 16 / math.tan(46.85 * radians)
    cos_c = math.cos(105.61 * radians)
    b = -2 * ac * cos_c
    c = ac * ac - 19**2
    discriminant = b * b - 4 * c
    bc = (-b + math.sqrt(discriminant)) / 2
    ec = bc / math.tan(58 * radians)
    return ac, bc, ec, 16 - ec


def _compiled_q8():
    compiled = _read(ROOT / "data/processed/tutor/templates/templates_2024_P2.json")
    return next(item for item in compiled if item.get("source", {}).get("question_number") == "8")


def test_q8_official_source_geometry_accessibility_and_marks():
    playbook = _playbook()
    exam = ROOT / "data/raw/exams/2024_nov_p2_exam_maths.pdf"
    memo = ROOT / "data/raw/memos/2024_nov_p2_memo_maths.pdf"
    source_image = ROOT / "data/processed/diagrams/2024_p2_verify/2024_P2_Q8.png"
    source_text = (ROOT / "data/processed/diagrams/pages/2024_nov_p2_exam_maths_p10.txt").read_text(encoding="utf-8")
    assert exam.is_file() and memo.is_file()
    assert source_image.is_file() and source_image.read_bytes().startswith(b"\x89PNG\r\n\x1a\n")
    assert "CD, is 16 m" in source_text and "19 m apart" in source_text
    assert "46,85" in source_text and "105,61" in source_text and "DEB=122" in source_text
    assert playbook["source"]["exam_printed_page"] == 10
    assert playbook["source"]["memo_printed_pages"] == [17, 18]
    assert playbook["source"]["source_page_visual"] == "data/processed/diagrams/2024_p2_verify/2024_P2_Q8.png"
    assert playbook["official_mark_totals"] == OFFICIAL_MARKS
    assert playbook["total_marks"] == sum(OFFICIAL_MARKS.values()) == 9

    description = playbook["accessible_diagram_description"].lower()
    assert "schematic perspective, not to scale" in description
    assert "do not infer" in description
    visual = playbook["source_visual_review"]
    assert visual["not_to_scale"] is True
    assert visual["no_unlabelled_measurements_inferred"] is True
    assert "does not say A, B and C are collinear" in " ".join(visual["incidence_and_construction"])
    assert "46.85" in playbook["source_question_text"] and "105.61" in playbook["source_question_text"]
    assert "DEB" in playbook["source_question_text"] and "122" in playbook["source_question_text"]
    assert "tan(58°)=opposite BC/adjacent EC" in playbook["subquestions"]["8.2"]["demonstration"][3]
    assert "EC=BC/tan(58°)" in playbook["subquestions"]["8.2"]["demonstration"][3]
    assert "not BC tan(58°)" in playbook["subquestions"]["8.2"]["conceptual_explanation"]

    ac, bc, ec, de = _source_geometry()
    assert math.isclose(ac, 14.9987461804, abs_tol=1e-8)
    assert math.isclose(bc, 8.3060913047, abs_tol=1e-8)
    assert math.isclose(ec, 5.1902218904, abs_tol=1e-8)
    assert math.isclose(de, 10.8097781096, abs_tol=1e-8)
    assert round(ac) == 15
    assert round(ec, 2) == 5.19
    assert round(de, 2) == 10.81

    paper_template = _read(ROOT / "data/processed/tutor/question_templates/template_2024_P2_Q8.json")
    assert {item["n"]: item["marks"] for item in paper_template["subquestions"]} == OFFICIAL_MARKS
    assert paper_template["subquestions"][0]["skill_id"] == "trig.3d"
    assert playbook["template_conflicts"][0]["fields"] == [
        "subquestions[].skill_id", "diagram_spec.points_2d", "diagram_spec.right_angles"
    ]
    resolved_mark_conflicts = playbook["template_conflicts"][1:]
    assert [item["status"] for item in resolved_mark_conflicts] == ["RESOLVED", "RESOLVED"]
    assert all("printed pages 17–18" in item["resolution_source"] for item in resolved_mark_conflicts)
    assert all("reports 6 marks" not in item["note"] for item in resolved_mark_conflicts)


def test_q8_primary_and_memo_supported_alternative_methods_are_documented():
    playbook = _playbook()
    q81 = playbook["subquestions"]["8.1"]
    q82 = playbook["subquestions"]["8.2"]
    assert q81["memo_marks_total"] == 2
    assert q81["memo_marks"] == [
        "1 mark: correct substitution into the tangent ratio, tan(∠DAC)=DC/AC.",
        "1 mark: AC=15 m."
    ]
    assert len(q81["hint_ladder"]) == 3
    assert q81["expected"] == "AC = 15 m"

    assert q82["memo_marks_total"] == 7
    assert len(q82["memo_marks"]) == 7
    assert len(q82["hint_ladder"]) == 3
    assert q82["expected"] == "DE = 10.81 m"
    assert "cosine rule" in q82["official_method"].lower()
    assert "sine-rule" in q82["acceptable_alternative_methods"][0]["method"].lower()
    assert q82["acceptable_alternative_methods"][0]["official_status"] == "The memo explicitly presents this as an OR method; total 7 marks."
    assert "EC=BC tan(32°)" in q82["acceptable_alternative_methods"][1]["method"]
    assert "intermediate precision ambiguity" in q82["rounding_note"].lower()
    assert "NOT_VERIFIED" in q82["rounding_note"]
    assert "hypothetical" in q81["common_error_evidence"]["example_status"]
    assert "hypothetical" in q82["common_error_evidence"]["example_status"]


def test_dbe_rows_are_composite_lookups_and_objectives_do_not_claim_active_triggers():
    playbook = _playbook()
    for sub in SUBS:
        row = _diagnostic_row(sub)
        evidence = playbook["subquestions"][sub]["common_error_evidence"]
        lookup = {
            key: row[key]
            for key in ("year", "paper", "question_number", "subquestion_ref", "source_section", "source")
        }
        assert evidence["diagnostic_row_lookup"] == lookup
        objective_id = playbook["subquestions"][sub]["teaching_objective_ids"][0]
        objective = _read(
            ROOT / "data/processed/tutor/teaching_objectives" / f"{objective_id}.json"
        )
        assert objective["question_id"] == f"2024_P2_Q{sub}"
        assert objective["skill_id"] == SKILLS[sub]
        assert objective["trigger_misconception"] is None
        assert objective["dbe_source"]["diagnostic_row_lookup"] == lookup
        assert objective["dbe_source"]["page_reference_status"] == "not recorded in processed row"
        assert "hypothetical" in objective["authoring_note"].lower()
        assert row["source"] == "DBE diagnostic"


def test_q81_exact_skill_pools_have_30_verified_variants():
    pool = _pool("8.1")
    assert pool["activation_status"] == POOL_PENDING
    assert pool["source"]["official_marks"] == 2
    assert len(pool["variants"]) == 30
    assert pool["variants"][0]["parameters"]["source_example"] is True
    assert len({item["variant_id"] for item in pool["variants"]}) == 30
    assert len({item["variant_set_id"] for item in pool["variants"]}) == 30
    for index, item in enumerate(pool["variants"], 1):
        _validate_variant(item, "8.1")
        params = item["parameters"]
        expected = params["height_numeric"] / math.tan(math.radians(params["angle_degrees"]))
        assert math.isclose(expected, params["expected_AC_numeric"], rel_tol=0, abs_tol=1e-10)
        assert len(item["step_scheme"]) == 2
        assert len(item["demonstration"]) == 2
        assert item["step_scheme"][0]["forms"] == [item["demonstration"][0]]
        assert item["step_scheme"][1]["forms"] == [item["demonstration"][1]]
        assert item["variant_set_id"] == params["variant_set_id"]
        assert item["source_subquestion"] == "8.1"
        assert "in the diagram" not in item["variant_question"].lower()
        if index > 1:
            assert params["angle_degrees"] in (30, 45, 60)
            assert "AC =" in item["expected_answer"]


def test_q82_composite_geometry_variants_recompute_from_all_30_input_sets():
    pool = _pool("8.2")
    assert pool["activation_status"] == POOL_PENDING
    assert pool["source"]["official_marks"] == 7
    assert len(pool["variants"]) == 30
    assert len({item["variant_id"] for item in pool["variants"]}) == 30
    assert len({item["variant_set_id"] for item in pool["variants"]}) == 30
    for index, item in enumerate(pool["variants"], 1):
        _validate_variant(item, "8.2")
        p = item["parameters"]
        assert p["scale_factor"] == index
        assert p["CD_m"] == 16 * index
        assert p["AB_m"] == 19 * index
        ac = p["CD_m"] / math.tan(math.radians(p["angle_DAC_degrees"]))
        b = -2 * ac * math.cos(math.radians(p["angle_BCA_degrees"]))
        c = ac * ac - p["AB_m"] ** 2
        bc = (-b + math.sqrt(b * b - 4 * c)) / 2
        ec = bc / math.tan(math.radians(p["angle_BEC_degrees"]))
        de = p["CD_m"] - ec
        assert math.isclose(p["AC_unrounded"], ac, rel_tol=0, abs_tol=1e-10)
        assert math.isclose(p["BC_unrounded"], bc, rel_tol=0, abs_tol=1e-10)
        assert math.isclose(p["EC_unrounded"], ec, rel_tol=0, abs_tol=1e-10)
        assert math.isclose(p["DE_unrounded"], de, rel_tol=0, abs_tol=1e-10)
        expected_answer = float(item["expected_answer"].replace("DE = ", "").replace(" m", ""))
        assert math.isclose(expected_answer, round(de, 2), rel_tol=0, abs_tol=1e-9)
        assert len(item["step_scheme"]) == 7
        assert len(item["demonstration"]) == 7
        assert all(scheme["forms"] == [line] for scheme, line in zip(item["step_scheme"], item["demonstration"]))
        assert item["variant_set_id"] == p["variant_set_id"]
        assert "in the diagram" not in item["variant_question"].lower()


def test_all_pool_demonstrations_receive_their_authored_official_marks():
    for sub in SUBS:
        for item in _pool(sub)["variants"]:
            score = grade_steps_inline(item["step_scheme"], item["demonstration"])
            assert score["awarded_marks"] == score["total_marks"] == OFFICIAL_MARKS[sub], (
                sub, item["variant_id"], score
            )


def test_shared_step_rows_match_official_q8_mark_totals():
    steps = load_steps()
    for sub in SUBS:
        qid = f"2024_P2_Q{sub}"
        assert qid in steps
        assert sum(row["marks"] for row in steps[qid]) == OFFICIAL_MARKS[sub]


def test_shared_q82_answer_csv_mark_total_matches_official_memo():
    path = ROOT / "data/processed/memo_answers/memo_answers_2024_P2.csv"
    with path.open(newline="", encoding="utf-8-sig") as stream:
        row = next(
            row for row in csv.DictReader(stream)
            if row["year"] == "2024" and row["paper"] == "P2"
            and row["question_number"] == "8" and row["subquestion"] == "8.2"
        )
    assert int(row["marks"]) == OFFICIAL_MARKS["8.2"]


def test_compiled_q8_marks_match_the_official_paper_and_memo():
    compiled = _compiled_q8()
    marks = {item["n"]: item["marks"] for item in compiled["subquestions"]}
    assert (marks, compiled["total_marks"]) == (OFFICIAL_MARKS, 9)


def test_current_wrong_ratio_diagnosis_is_supported_and_correct_ratio_has_no_trigger():
    wrong = diagnose(
        "trig.3d.length",
        "sin(46.85)=16/AC",
        "tan(46.85)=16/AC",
        prompt="In right triangle ACD, find AC from the elevation angle.",
        question_id="2024_P2_Q8.1",
        learner_lines=["sin(46.85)=16/AC"],
    )
    assert wrong.misconception_id == "M_3D_WRONG_RATIO"
    correct = diagnose(
        "trig.3d.length",
        "tan(46.85)=16/AC",
        "tan(46.85)=16/AC",
        prompt="In right triangle ACD, find AC from the elevation angle.",
        question_id="2024_P2_Q8.1",
        learner_lines=["tan(46.85)=16/AC"],
    )
    assert correct.misconception_id is None


def test_runtime_skills_match_and_cli_keeps_q8_pools_hidden_pending_ledger():
    problems = {item.problem_id: item for item in load_year_questions(2024, paper="P2")}
    for sub in SUBS:
        problem = problems[f"2024_P2_Q{sub}"]
        assert problem.skill_id == SKILLS[sub]
        assert _load_variant_pool_for_problem(problem, sub) == []

