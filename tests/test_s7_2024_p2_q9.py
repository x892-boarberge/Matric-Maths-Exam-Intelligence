from __future__ import annotations

import csv
import json
from pathlib import Path

import pytest

from src.tutor.question_loader import load_year_questions
from src.tutor.step_grader import grade_steps_inline, load_steps

SUBS = ("9.1", "9.2")
OFFICIAL_MARKS = {"9.1": 2, "9.2": 4}
ROOT = Path(__file__).resolve().parents[1]

OBJECTIVES = {
    "9.1": "TO_2024_P2_Q9_9_1_CYCLIC_EXTERIOR_ANGLE_V1",
    "9.2": "TO_2024_P2_Q9_9_2_CYCLIC_PROOF_V1",
}


def _read(path):
    return json.loads(path.read_text(encoding="utf-8"))


def _pool(sub):
    return _read(ROOT / "data/processed/tutor/variant_pools" / f"2024_P2_Q{sub}_pool.json")


def _source_values(item):
    p = item["parameters"]
    a1, a2, c1 = p["A1_degrees"], p["A2_degrees"], p["C1_degrees"]
    b, d, c2, c3 = p["B_degrees"], p["D_degrees"], p["C2_degrees"], p["C3_degrees"]
    assert a1 == c1 - a2
    assert b == 2 * a1
    assert d == 180 - b
    assert c2 == 180 - a1 - d == a1
    assert c3 == 180 - a2 - b
    assert a1 + a2 + c2 + c3 == 180
    assert b + d == 180
    assert c1 + c2 + c3 == 180
    return p


def _validate_variant(item, sub):
    assert item["source_year"] == 2024
    assert item["source_paper"] == "P2"
    assert item["source_question_id"] == "2024_P2_Q9"
    assert item["source_subquestion"] == sub
    assert item["skill_id"] == "euclidean.cyclic_quad"


def test_q9_original_exam_and_memo_source_marks_and_provenance():
    playbook = _read(ROOT / "data/processed/tutor/playbooks/2024_P2_Q9.json")
    template = _read(ROOT / "data/processed/tutor/question_templates/template_2024_P2_Q9.json")
    assert (ROOT / "data/raw/exams/2024_nov_p2_exam_maths.pdf").is_file()
    assert (ROOT / "data/raw/memos/2024_nov_p2_memo_maths.pdf").is_file()
    assert playbook["source"]["exam_printed_page"] == 11
    assert playbook["source"]["memo_printed_page"] == 19
    assert playbook["source"]["source_page_visual"] == "data/processed/diagrams/pages/2024_P2_p11.png"
    assert playbook["total_marks"] == sum(OFFICIAL_MARKS.values()) == 6
    assert {item["n"]: item["marks"] for item in template["subquestions"]} == OFFICIAL_MARKS
    assert playbook["source_diagram_review"]["not_to_scale"] is True
    assert "do not infer a tangent" in playbook["source_diagram_review"]["measurement_policy"].lower()
    assert playbook["subquestions"]["9.1"]["expected"] == "A1=40 degrees"
    assert playbook["subquestions"]["9.2"]["expected"] == "AD=DC"
    assert len(playbook["subquestions"]["9.2"]["acceptable_alternative_methods"]) == 2
    for sub, marks in OFFICIAL_MARKS.items():
        item = playbook["subquestions"][sub]
        assert item["memo_marks_total"] == marks
        assert item["source_reference"]["exam_printed_page"] == 11
        assert item["source_reference"]["memo_printed_page"] == 19
        assert len(item["hint_ladder"]) == 3
        assert item["teaching_objective_ids"] == [OBJECTIVES[sub]]


def test_q9_exact_geometry_answers_and_official_proof_routes():
    playbook = _read(ROOT / "data/processed/tutor/playbooks/2024_P2_Q9.json")
    q91 = playbook["subquestions"]["9.1"]
    assert "C1=A1+A2" in q91["demonstration"]
    assert "86-46=40" in q91["demonstration"]
    q92 = playbook["subquestions"]["9.2"]
    assert "B=2A1=80" in q92["demonstration"]
    assert "D=180-80=100" in q92["demonstration"]
    assert "C2=180-40-100=40" in q92["demonstration"]
    assert q92["expected"] == "AD=DC"
    assert "exterior angle ACE" in q92["acceptable_alternative_methods"][0]
    assert "C3=180-46-80=54" in q92["acceptable_alternative_methods"][1]
    assert q92["common_error_evidence"]["diagnostic_row_lookup"]["subquestion_ref"] == "9.2"


def test_q91_pool_has_30_unique_source_grounded_variants():
    pool = _pool("9.1")
    assert pool["activation_status"] == "draft_only_pending_P2_completion_ledger_approval"
    assert len(pool["variants"]) == 30
    assert pool["variants"][0]["parameters"]["A1_degrees"] == 40
    assert pool["variants"][0]["parameters"]["A2_degrees"] == 46
    assert pool["variants"][0]["parameters"]["C1_degrees"] == 86
    seen = set()
    for item in pool["variants"]:
        _validate_variant(item, "9.1")
        values = _source_values(item)
        signature = (values["A1_degrees"], values["A2_degrees"], values["C1_degrees"])
        assert signature not in seen
        seen.add(signature)
        assert item["expected_answer"] == f"A1={values['A1_degrees']} degrees"
        assert "not a scale source" in item["diagram_status"]
        score = grade_steps_inline(item["step_scheme"], item["demonstration"].splitlines())
        assert score["awarded_marks"] == score["total_marks"] == 2, (item["variant_id"], score)


def test_q92_pool_contains_all_three_official_four_mark_methods():
    pool = _pool("9.2")
    assert pool["activation_status"] == "draft_only_pending_P2_completion_ledger_approval"
    assert len(pool["variants"]) == 30
    for item in pool["variants"]:
        _validate_variant(item, "9.2")
        values = _source_values(item)
        assert item["expected_answer"] == "AD=DC"
        assert set(item["official_memo_methods"]) == {"A", "B", "C"}
        assert [item["official_memo_methods"][key]["status"] for key in "ABC"] == [
            "official_memo_method", "official_memo_alternative_OR_OF", "official_memo_alternative_OR_OF"
        ]
        for group in "ABC":
            scheme = [step for step in item["step_scheme"] if step["method_group"] == group]
            lines = item["official_memo_methods"][group]["working"]
            score = grade_steps_inline(scheme, lines)
            assert score["awarded_marks"] == score["total_marks"] == 4, (item["variant_id"], group, score)
        assert values["A1_degrees"] == values["C2_degrees"]
        assert "not a scale source" in item["diagram_status"]


def test_dbe_error_rows_and_objectives_preserve_aggregate_hypothetical_status():
    playbook = _read(ROOT / "data/processed/tutor/playbooks/2024_P2_Q9.json")
    path = ROOT / "data/processed/diagnostics/diagnostic_errors_v9.csv"
    with path.open(newline="", encoding="utf-8-sig") as stream:
        reader = csv.DictReader(stream)
        assert {"year", "paper", "question_number", "subquestion_ref", "source_section", "source"}.issubset(reader.fieldnames)
        assert "row_id" not in reader.fieldnames and "page" not in reader.fieldnames
        rows = [row for row in reader if row["year"] == "2024" and row["paper"] == "P2" and row["question_number"] == "9" and row["source_section"] == "errors"]
    assert {row["subquestion_ref"] for row in rows} == {"9.1", "9.2"}
    for sub in SUBS:
        item = playbook["subquestions"][sub]
        objective = _read(ROOT / "data/processed/tutor/teaching_objectives" / f"{OBJECTIVES[sub][:-3]}.json")
        row = next(row for row in rows if row["subquestion_ref"] == sub)
        assert objective["question_id"] == f"2024_P2_Q{sub}"
        assert objective["skill_id"] == "euclidean.cyclic_quad"
        assert objective["trigger_misconception"] is None
        assert objective["dbe_source"]["page_reference_status"] == "not recorded in processed row"
        assert "hypothetical" in objective["authoring_note"].lower()
        evidence = item["common_error_evidence"]
        lookup = {key: row[key] for key in ("year", "paper", "question_number", "subquestion_ref", "source_section", "source")}
        assert evidence["diagnostic_row_lookup"] == lookup
        assert "no stable row id" in evidence["diagnostic_row_identity_status"].lower()
        assert evidence["example_status"].startswith("hypothetical")
        assert row["source"] == "DBE diagnostic"


def test_runtime_skill_and_pools_remain_explicitly_draft():
    problems = {item.problem_id: item for item in load_year_questions(2024, paper="P2")}
    for sub in SUBS:
        question = problems[f"2024_P2_Q{sub}"]
        assert question.skill_id == "euclidean.cyclic_quad"
        pool = _pool(sub)
        assert pool["activation_status"] == "draft_only_pending_P2_completion_ledger_approval"
        assert pool["source"]["official_marks"] == OFFICIAL_MARKS[sub]


def test_q92_shared_step_rows_have_four_marks():
    steps = load_steps()["2024_P2_Q9.2"]
    assert sum(step["marks"] for step in steps) == OFFICIAL_MARKS["9.2"]


@pytest.mark.xfail(strict=True, reason="Integrator-owned shared Q9.1 rows currently describe unrelated OMB=90 degrees/semicircle marking rather than A1=40 degrees.")
def test_shared_q91_step_rows_match_official_memo():
    steps = load_steps()["2024_P2_Q9.1"]
    assert any("A1=40" in step["memo_line"] for step in steps)
    assert not any("OMB=90" in step["memo_line"] for step in steps)
    assert sum(step["marks"] for step in steps) == OFFICIAL_MARKS["9.1"]


@pytest.mark.xfail(strict=True, reason="Integrator-owned Q9.2 shared rows use euclidean.circle while the runtime problem skill is euclidean.cyclic_quad.")
def test_shared_q92_step_skill_matches_runtime():
    steps = load_steps()["2024_P2_Q9.2"]
    assert {step["skill_id"] for step in steps} == {"euclidean.cyclic_quad"}