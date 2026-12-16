from __future__ import annotations

import hashlib
import json
import math
from fractions import Fraction
from pathlib import Path


ROOT = Path(__file__).resolve().parents[1]
TUTOR = ROOT / "data/processed/tutor"
EXAM = ROOT / "data/raw/exams/2022_nov_p2_exam_maths.pdf"
MEMO = ROOT / "data/raw/memos/2022_nov_p2_memo_maths.pdf"
DIAGNOSTIC = ROOT / "data/raw/diagnostic_reports/2022_maths_diagnostic_part1.pdf"
EXAM_SHA = "2AB6C4C7D1C8F202B20041BFCF46A1D5D390B8CA22D53EE80D75701EB851F000"
MEMO_SHA = "683ADC90ABBDAB1804B14FF1015819FA3A732B707663138FCFE6EDDEBCAB7549"
DIAGNOSTIC_SHA = "1236F2BE498F82CB0FD1D2DD8056191EAF343CA20CB8071C6684690C7940E296"

EXPECTED = {
    "Q4": {
        "marks": 20,
        "exam_pages": [6],
        "memo_pages": [9, 10],
        "subquestions": {"4.1": 2, "4.2.1": 3, "4.2.2": 5, "4.3": 4, "4.4.1": 2, "4.4.2": 4},
    },
    "Q5": {
        "marks": 30,
        "exam_pages": [7],
        "memo_pages": [11, 12, 13, 14],
        "subquestions": {"5.1.1": 2, "5.1.2": 3, "5.1.3": 2, "5.2": 5, "5.3": 6, "5.4.1": 4, "5.4.2": 3, "5.5.1": 4, "5.5.2": 1},
    },
    "Q6": {
        "marks": 10,
        "exam_pages": [8],
        "memo_pages": [15],
        "subquestions": {"6.1": 1, "6.2.1": 1, "6.2.2": 1, "6.3": 2, "6.4": 2, "6.5": 3},
    },
}


def read_json(path: Path) -> dict:
    return json.loads(path.read_text(encoding="utf-8"))


def digest(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest().upper()


def load_assets(question: str):
    template = read_json(TUTOR / "question_templates" / f"template_2022_P2_{question}.json")
    playbook = read_json(TUTOR / "playbooks" / f"2022_P2_{question}.json")
    return template, playbook


def test_q4_q6_source_hashes_pages_marks_and_objective_links():
    assert digest(EXAM) == EXAM_SHA
    assert digest(MEMO) == MEMO_SHA
    assert digest(DIAGNOSTIC) == DIAGNOSTIC_SHA

    for question, expected in EXPECTED.items():
        template, playbook = load_assets(question)
        template_source = template["source"]
        source = playbook["source"]
        assert template["content_status"] == "draft_formative_only"
        assert template_source["content_status"] == "draft_formative_only"
        assert playbook["content_status"] == "draft_formative_only"
        assert playbook["independent_review_status"] == "pending"
        assert "not been performed" in playbook["mathematical_verification"]
        assert template_source["exam_sha256"] == source["exam_sha256"] == EXAM_SHA
        assert template_source["memo_sha256"] == source["memo_sha256"] == MEMO_SHA
        assert template_source["exam_printed_pages"] == source["exam_printed_pages"] == expected["exam_pages"]
        assert template_source["memo_printed_pages"] == source["memo_printed_pages"] == expected["memo_pages"]
        assert playbook["question_marks_source_total"] == expected["marks"]

        by_number = {item["n"]: item for item in template["subquestions"]}
        assert set(by_number) == set(expected["subquestions"]) == set(playbook["subquestions"])
        assert sum(item["marks"] for item in by_number.values()) == expected["marks"]
        assert sum(item["marks"] for item in playbook["subquestions"].values()) == expected["marks"]

        for number, marks in expected["subquestions"].items():
            template_item = by_number[number]
            item = playbook["subquestions"][number]
            assert item["question_id"] == f"2022_P2_Q{number}"
            assert item["marks"] == template_item["marks"] == marks
            assert item["skill_id"] == template_item["skill_id"]
            assert len(item["memo_marks"]) == marks
            assert len(template_item["steps"]) == marks
            assert item["teaching_objective_ids"] == template_item["teaching_objective_ids"]
            assert len(item["hint_ladder"]) == 3

            for objective_id in item["teaching_objective_ids"]:
                objective_path = TUTOR / "teaching_objectives" / f"{objective_id.removesuffix('_V1')}.json"
                objective = read_json(objective_path)
                assert objective["objective_id"] == objective_id
                assert objective["question_id"] == item["question_id"]
                assert objective["skill_id"] == item["skill_id"]
                assert objective["trigger_misconception"] is None
                assert objective["source"]["exam_sha256"] == EXAM_SHA
                assert objective["source"]["memo_sha256"] == MEMO_SHA
                assert objective["lesson"]["probe"]["expected"]
                assert objective["diagnostic_boundary"]


def test_q4_source_corrected_tangent_secant_and_minimum_are_consistent():
    template, playbook = load_assets("Q4")
    template_by_number = {item["n"]: item for item in template["subquestions"]}
    q42 = playbook["subquestions"]["4.2.2"]
    assert q42["expected"] == "y=(-4/3)x+22/3"
    assert template_by_number["4.2.2"]["expected_fn"] == "y = (-4/3)x + 22/3"
    tangent_slope = Fraction(-4, 3)
    intercept = Fraction(22, 3)
    assert tangent_slope * 7 + intercept == -2
    assert tangent_slope * Fraction(3, 4) == -1

    assert playbook["subquestions"]["4.2.1"]["expected"] == "(x-3)^2+(y+5)^2=25"
    assert playbook["subquestions"]["4.3"]["expected"] == "-28/3<k<22/3"
    lower, upper = Fraction(-28, 3), Fraction(22, 3)
    assert lower < Fraction(-1) < upper
    assert Fraction(2500, 1) - 36 * (lower + 1) ** 2 == 0
    assert Fraction(2500, 1) - 36 * (upper + 1) ** 2 == 0
    assert playbook["subquestions"]["4.4.2"]["expected"] == "sqrt(7)"
    assert 2 * (-1) ** 2 + 4 * (-1) + 9 == 7


def test_q5_and_q6_trigonometric_routes_and_source_notes_are_complete():
    _, q5 = load_assets("Q5")
    roots = q5["subquestions"]["5.3"]["expected"]
    assert "153.43 degrees+180 degrees k" in roots
    assert "9.74 degrees+180 degrees k" in roots
    assert "80.26 degrees+180 degrees k" in roots
    assert "visually checked" in q5["subquestions"]["5.3"]["official_memo_methods"][0]
    assert q5["subquestions"]["5.3"]["source_visual_verification"]["printed_page"] == 12
    assert q5["subquestions"]["5.4.2"]["memo_printed_pages"] == [12, 13]
    assert "shows two routes" in q5["subquestions"]["5.5.1"]["official_memo_methods"][0]
    assert q5["subquestions"]["5.5.2"]["expected"] == "x=67.5 degrees"

    assert math.isclose(math.tan(math.radians(153.43)), -0.5, abs_tol=0.001)
    for angle in (9.74, 80.26):
        assert math.isclose(math.sin(math.radians(2 * angle)), 1 / 3, abs_tol=0.001)
    assert math.isclose(math.cos(math.radians(60)) * math.cos(math.radians(30)), math.sqrt(3) / 4)

    _, q6 = load_assets("Q6")
    assert q6["subquestions"]["6.1"]["expected"] == "180 degrees"
    assert q6["subquestions"]["6.2.2"]["expected"] == "B(-120 degrees;sqrt(3))"
    assert q6["subquestions"]["6.3"]["expected"] == "y in [-4;4]"
    assert q6["subquestions"]["6.4"]["expected"] == "-65 degrees<=x<=-5 degrees"
    q65 = q6["subquestions"]["6.5"]
    assert q65["expected"] == "p=-1/2 or p=1/2"
    assert q65["answer_only_full_marks"] is True
    assert "2sin 2x=4p" in q65["demonstration"]
    assert "4p=+/-2" in q65["demonstration"]
    assert "ANSWER ONLY" in q6["source_interpretation_notes"][1]
