from __future__ import annotations

import csv
import json
from fractions import Fraction
from pathlib import Path

import pytest

from src.tutor.diagnosis import diagnose
from src.tutor.question_loader import load_year_questions
from src.tutor.step_grader import load_steps

ROOT = Path(__file__).resolve().parents[1]
SUBS = ("11.1", "11.2", "11.3", "11.4")
OFFICIAL_MARKS = {"11.1": 6, "11.2": 4, "11.3": 4, "11.4": 6}
SKILLS = {"11.1": "euclidean.tangent_chord", "11.2": "euclidean.prop_theorem", "11.3": "euclidean.similarity", "11.4": "euclidean.prop_theorem"}


def _read(path):
    return json.loads(path.read_text(encoding="utf-8"))


def _playbook():
    return _read(ROOT / "data/processed/tutor/playbooks/2024_P2_Q11.json")


def _pool(sub):
    pool_part = sub.rsplit(".", 1)[-1]
    return _read(ROOT / "data/processed/tutor/variant_pools" / f"2024_P2_Q11.{pool_part}_pool.json")


def _answer_rows():
    with (ROOT / "data/processed/memo_answers/memo_answers_2024_P2.csv").open(newline="", encoding="utf-8-sig") as stream:
        return list(csv.DictReader(stream))


def _diagnostic_row(sub):
    with (ROOT / "data/processed/diagnostics/diagnostic_errors_v9.csv").open(newline="", encoding="utf-8-sig") as stream:
        rows = csv.DictReader(stream)
        return next(row for row in rows if row["year"] == "2024" and row["paper"] == "P2"
                    and row["question_number"] == "11" and row["subquestion_ref"] == sub
                    and row["source_section"] == "errors")


def test_q11_source_page_incidence_and_official_marks():
    book = _playbook()
    visual = ROOT / "data/processed/diagrams/verify/template_2024_P2_Q11.png"
    exam = ROOT / "data/processed/extracted_text/NSC_Mathematics_2024_Nov_P2_exam.txt"
    memo = ROOT / "data/processed/extracted_text/NSC_Mathematics_2024_Nov_P2_memo.txt"
    assert visual.is_file()
    assert visual.read_bytes().startswith(bytes([137, 80, 78, 71, 13, 10, 26, 10]))
    assert "11.1" in book["source_question_text"] and "11.4" in book["source_question_text"]
    assert "QUESTION/VRAAG 11" in memo.read_text(encoding="utf-8")
    assert book["source"]["exam_printed_page"] == 13
    assert book["source"]["memo_printed_pages"] == [23, 24, 25]
    assert book["total_marks"] == sum(OFFICIAL_MARKS.values()) == 20
    assert book["subquestion_marks"] == OFFICIAL_MARKS
    assert {sq: book["subquestions"][sq]["marks"] for sq in SUBS} == OFFICIAL_MARKS
    assert len(book["visual_source_review"]["incidence_claims_confirmed"]) == 7
    assert "No numeric length or angle is inferred" in book["visual_source_review"]["scale_policy"]
    template = _read(ROOT / "data/processed/tutor/question_templates/template_2024_P2_Q11.json")
    assert {item["n"]: item["marks"] for item in template["subquestions"]} == OFFICIAL_MARKS


def test_q11_official_proofs_and_alternatives_are_recorded():
    book = _playbook()["subquestions"]
    q1, q2, q3, q4 = (book[sq] for sq in SUBS)
    assert len(q1["official_methods"]) == 2
    assert q1["official_methods"][0]["method_total_marks"] == 6
    assert q1["official_methods"][1]["method_total_marks"] == 6
    assert "EA=EC" in json.dumps(q1["official_methods"])
    assert all(label in q1["expected"] for label in ("CDA", "BCA", "FCG", "AFG"))
    assert q2["official_methods"][0]["method_total_marks"] == 4
    assert q2["official_methods"][1]["method_total_marks"] == 4
    assert q2["official_methods"][0]["mark_association_status"].startswith("NOT_VERIFIED")
    assert q2["official_methods"][1]["method_id"] == "B_AAA_similarity"
    assert "converse" in json.dumps(q2["demonstration"]).lower()
    assert q3["marks"] == 4 and "stand on chord AF" in q3["demonstration"][0]
    assert sum(step["marks"] for step in q3["official_methods"][0]["steps"]) == 4
    assert "not a common angle" in q3["conceptual_explanation"]
    assert "ACD~triangle FGC" in json.dumps(q4["official_methods"])
    assert "triangle FCD~triangle FAC" in json.dumps(q4["official_methods"])
    assert q4["marks"] == 6 and q4["demonstration"][-1].endswith("GF^2=BC*FC*AF/AD.")
    assert sum(step["marks"] for step in q4["official_methods"][0]["steps"]) == 6
    main_derivation = " ".join(q4["official_methods"][0]["similarity_angle_derivation"]).lower()
    for evidence in ("q11.1", "d1=c1", "c4=c1", "vertical-opposite", "q11.2", "dc||fg", "angle acd=angle fgc", "aa", "angle sums"):
        assert evidence in main_derivation
    alternative = " ".join(q4["official_methods"][1]["full_worked_derivation"]).lower()
    for evidence in ("tangent-chord theorem", "angle fdc=180-d1", "angle fca=180-c1", "triangle fcd~triangle fac", "cd/ac=fc/fa"):
        assert evidence in alternative



def test_q11_learner_facing_diagram_alt_text_covers_incidence_and_angles():
    book = _playbook()
    text = book["learner_facing_diagram_alt_text"].lower()
    for phrase in ("not to scale", "touches a larger circle internally at a", "common tangent at a", "e-b-c-f", "tangent to the smaller circle at c", "ac extended through c to g", "a-d-f are collinear", "af meets the smaller circle again at d", "segments ab, cd and gf"):
        assert phrase in text
    labels = book["visual_source_review"]["complete_angle_label_key"]
    expected = {"A1":"EAB", "A2":"BAC", "A3":"CAF", "B1":"EBA", "B2":"ABC", "C1":"BCA", "C2":"ACD", "C3":"DCF", "C4":"FCG", "D1":"CDA", "D2":"FDC", "F1":"AFC", "F2":"CFG"}
    assert labels == {key: f"angle {value}" for key, value in expected.items()}
    for label, angle in labels.items():
        assert f"{label}={expected[label]}".lower() in text

def test_q11_pools_have_30_unique_exact_skill_items_and_correct_answers():
    for sub in SUBS:
        pool = _pool(sub)
        assert pool["activation_status"] == "draft_only_pending_P2_completion_ledger_approval"
        assert pool["source_year"] == 2024
        assert pool["source_paper"] == "P2"
        assert pool["source_question_id"] == "2024_P2_Q11"
        assert pool["source_subquestion"] == sub
        assert pool["skill_id"] == SKILLS[sub]
        assert pool["official_marks"] == OFFICIAL_MARKS[sub]
        assert len(pool["variants"]) == 30
        ids = [item["variant_id"] for item in pool["variants"]]
        assert len(set(ids)) == 30
        for item in pool["variants"]:
            assert item["source_year"] == 2024
            assert item["source_paper"] == "P2"
            assert item["source_question_id"] == "2024_P2_Q11"
            assert item["source_subquestion"] == sub
            assert item["skill_id"] == SKILLS[sub]

    for item in _pool("1")["variants"]:
        x = item["parameters"]["x_degrees"]
        assert 0 < x < 45
        assert item["parameters"]["inner_circle_minor_central_angle_AC_degrees"] == 2 * x
        for name in ("CDA", "BCA", "FCG", "AFG"):
            assert name in item["expected_answer"]
            assert str(x) in item["expected_answer"]

    for item in _pool("2")["variants"]:
        p = item["parameters"]
        assert p["AF_cm"] > p["AD_cm"] > 0 and p["AC_cm"] > 0
        assert Fraction(p["AG_cm"], p["AC_cm"]) == Fraction(p["AF_cm"], p["AD_cm"])
        assert p["AG_cm"] * p["AD_cm"] == p["AC_cm"] * p["AF_cm"]

    for item in _pool("3")["variants"]:
        p = item["parameters"]
        assert p["angle_at_G_and_B_degrees"] > 0
        assert p["angle_at_F_and_C_degrees"] > 0
        assert p["remaining_angle_degrees"] == 180 - p["angle_at_G_and_B_degrees"] - p["angle_at_F_and_C_degrees"] > 0

    for item in _pool("4")["variants"]:
        p = item["parameters"]
        assert Fraction(p["GF"], p["BC"]) == Fraction(p["AF"], p["AC"])
        assert Fraction(p["AC"], p["GF"]) == Fraction(p["AD"], p["FC"])
        assert p["GF"] ** 2 == Fraction(p["BC"] * p["FC"] * p["AF"], p["AD"])
        assert item["expected_answer"].startswith(f"AC={p['AC']}, GF={p['GF']}")


def test_q11_diagnostic_provenance_stays_group_level_and_hypothetical():
    book = _playbook()
    with (ROOT / "data/processed/diagnostics/diagnostic_errors_v9.csv").open(newline="", encoding="utf-8-sig") as stream:
        reader = csv.DictReader(stream)
        assert {"year", "paper", "question_number", "subquestion_ref", "source_section", "source"}.issubset(reader.fieldnames)
        assert "row_id" not in reader.fieldnames and "page" not in reader.fieldnames
    for sub in SUBS:
        item = book["subquestions"][sub]
        objective_id = item["teaching_objective_ids"][0]
        objective = _read(ROOT / "data/processed/tutor/teaching_objectives" / f"{objective_id}.json")
        row = _diagnostic_row(sub)
        lookup = {key: row[key] for key in ("year", "paper", "question_number", "subquestion_ref", "source_section", "source")}
        assert item["common_error_evidence"]["diagnostic_row_lookup"] == lookup
        assert objective["dbe_source"]["subquestion_ref"] == sub
        assert objective["dbe_source"]["documented_error_summary"] == row["error_text"]
        assert item["common_error_evidence"]["documented_summary"] == row["error_text"]
        assert objective["dbe_source"]["page_reference_status"] == "not recorded in processed row"
        assert objective["trigger_misconception"] is None
        assert "qualitative group-level" in objective["authoring_note"]
        assert item["common_error_evidence"]["example_status"] == "hypothetical teaching example, not an observed individual response"


def test_q11_correct_control_response_is_not_diagnosed_as_an_error():
    result = diagnose("euclidean.tangent_chord", "D1=angle CDA=x", "D1=angle CDA=x", prompt="Name an angle proved in Q11.1.")
    assert result.misconception_id is None

def test_q11_runtime_skills_and_template_mapping_are_documented():
    problems = {q.problem_id: q for q in load_year_questions(2024, paper="P2")}
    playbook = _playbook()
    template = _read(ROOT / "data/processed/tutor/question_templates/template_2024_P2_Q11.json")
    template_skills = {item["n"]: item["skill_id"] for item in template["subquestions"]}
    differences = {item["subquestion"]: item for item in playbook["template_runtime_skill_differences"]}
    assert set(differences) == set(SUBS)
    for sub in SUBS:
        assert problems[f"2024_P2_Q{sub}"].skill_id == SKILLS[sub]
        assert playbook["subquestions"][sub]["skill_id"] == SKILLS[sub]
        assert differences[sub]["template_value"] == template_skills[sub]
        assert differences[sub]["runtime_skill_id"] == SKILLS[sub]


@pytest.mark.xfail(strict=True, reason="Integrator-owned Q11.1 answer row records 5 marks; official memo assigns 6.")
def test_shared_q111_answer_row_matches_official_total():
    row = next(row for row in _answer_rows() if row["year"] == "2024" and row["paper"] == "P2"
               and row["question_number"] == "11" and row["subquestion"] == "11.1")
    assert int(row["marks"]) == OFFICIAL_MARKS["11.1"]


@pytest.mark.xfail(strict=True, reason="Integrator-owned Q11.1 proof rows total 4; official memo assigns 6.")
def test_shared_q111_step_rows_match_official_total():
    assert sum(step["marks"] for step in load_steps()["2024_P2_Q11.1"]) == OFFICIAL_MARKS["11.1"]


@pytest.mark.xfail(strict=True, reason="Integrator-owned Q11.2 proof rows total 3; official memo assigns 4.")
def test_shared_q112_step_rows_match_official_total():
    assert sum(step["marks"] for step in load_steps()["2024_P2_Q11.2"]) == OFFICIAL_MARKS["11.2"]


def test_shared_q113_q114_marks_already_match_official_totals():
    answer_rows = {row["subquestion"]: int(row["marks"]) for row in _answer_rows()
                   if row["year"] == "2024" and row["paper"] == "P2" and row["question_number"] == "11"}
    steps = load_steps()
    for sub in ("11.3", "11.4"):
        assert answer_rows[sub] == OFFICIAL_MARKS[sub]
        assert sum(step["marks"] for step in steps[f"2024_P2_Q{sub}"]) == OFFICIAL_MARKS[sub]

