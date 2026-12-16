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
INACTIVE_MARK_PROPOSAL = ROOT / "reports/quality-gates/proposals/2022_P2_Q8_Q9_inactive_mark_rows.json"
EXAM_SHA = "2AB6C4C7D1C8F202B20041BFCF46A1D5D390B8CA22D53EE80D75701EB851F000"
MEMO_SHA = "683ADC90ABBDAB1804B14FF1015819FA3A732B707663138FCFE6EDDEBCAB7549"
DIAGNOSTIC_SHA = "1236F2BE498F82CB0FD1D2DD8056191EAF343CA20CB8071C6684690C7940E296"

EXPECTED = {
    "Q7": {
        "marks": 10,
        "exam_pages": [9],
        "memo_pages": [16, 17],
        "subquestions": {"7.1": 2, "7.2": 5, "7.3": 3},
    },
    "Q8": {
        "marks": 13,
        "exam_pages": [10, 11],
        "memo_pages": [18, 19, 20],
        "subquestions": {"8.1.1": 2, "8.1.2": 2, "8.1.3": 2, "8.2.1": 1, "8.2.2": 6},
    },
    "Q9": {
        "marks": 14,
        "exam_pages": [12],
        "memo_pages": [21, 22],
        "subquestions": {"9.1": 5, "9.2.1": 5, "9.2.2": 4},
    },
}


def read_json(path: Path) -> dict:
    return json.loads(path.read_text(encoding="utf-8"))


def digest(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest().upper()


def assets(question: str):
    template = read_json(TUTOR / "question_templates" / f"template_2022_P2_{question}.json")
    playbook = read_json(TUTOR / "playbooks" / f"2022_P2_{question}.json")
    return template, playbook


def test_q7_q9_source_coverage_marks_hashes_and_objective_links():
    assert digest(EXAM) == EXAM_SHA
    assert digest(MEMO) == MEMO_SHA
    assert digest(DIAGNOSTIC) == DIAGNOSTIC_SHA

    for question, expected in EXPECTED.items():
        template, playbook = assets(question)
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
            mark_groups = item.get("memo_mark_groups")
            if mark_groups:
                assert len(item["memo_marks"]) == len(mark_groups)
                assert sum(mark_groups) == marks
            else:
                assert len(item["memo_marks"]) == marks
            assert item["teaching_objective_ids"] == template_item["teaching_objective_ids"]
            assert len(item["hint_ladder"]) == 3
            assert item["dbe_diagnostic"]["source_dataset"] == "data/processed/diagnostics/diagnostic_errors_v9.csv"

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


def test_q7_three_dimensional_trigonometry_and_area_recompute():
    _, playbook = assets("Q7")
    assert playbook["subquestions"]["7.1"]["expected"] == "AD=3p"
    assert 5 + 2**2 == 3**2

    q72 = playbook["subquestions"]["7.2"]
    assert q72["expected"] == "CD=3p(sin x+cos x)/(sqrt(2)sin x)"
    angle_cad = 180 - 45 - 110
    assert angle_cad == 25
    lhs = math.sin(math.radians(135 - 110))
    rhs = (math.sqrt(2) / 2) * (math.sin(math.radians(110)) + math.cos(math.radians(110)))
    assert math.isclose(lhs, rhs, abs_tol=1e-12)

    p, x = 10, math.radians(110)
    ad = 3 * p
    cd = 3 * p * (math.sin(x) + math.cos(x)) / (math.sqrt(2) * math.sin(x))
    area = 0.5 * ad * cd * math.sin(math.radians(45))
    assert math.isclose(area, 143.1066972901, abs_tol=1e-8)
    assert round(area, 2) == 143.11


def test_q8_angles_proportions_and_q9_geometric_proofs_match_memo():
    _, q8 = assets("Q8")
    assert q8["subquestions"]["8.1.1"]["expected"] == "P=116 degrees"
    assert 180 - 64 == 116
    assert q8["subquestions"]["8.1.2"]["expected"] == "M1=26 degrees"
    assert 90 - 64 == 26
    assert q8["subquestions"]["8.1.3"]["expected"] == "O1=52 degrees"
    assert 2 * 26 == 52
    q821_methods = q8["subquestions"]["8.2.1"]["official_memo_methods"][0].lower()
    assert "midpoint theorem" in q821_methods
    assert "converse proportionality" in q821_methods
    assert "BF/FC=BG/GH" in q8["subquestions"]["8.2.2"]["demonstration"]
    x = Fraction(3)
    assert Fraction(6) * x - 2 == 4 * (x + 1)

    _, q9 = assets("Q9")
    proof91 = q9["subquestions"]["9.1"]
    assert proof91["expected"] == "OD perpendicular AB"
    assert "SSS" in proof91["official_memo_methods"][0]
    assert "SAS" in proof91["official_memo_methods"][0]
    assert "must not be assumed" in q9["source_interpretation_notes"][0]
    proof921 = q9["subquestions"]["9.2.1"]["demonstration"]
    assert "OTG=90 degrees" in proof921 and "OBG=90 degrees" in proof921
    assert "chord OG" in proof921 and "cyclic" in proof921
    proof922 = q9["subquestions"]["9.2.2"]
    assert proof922["expected"] == "angle GOB=angle PSB (the angle marked S)"
    assert "angle PSB=angle BTG" in proof922["demonstration"]
    assert "angle BTG=angle GOB" in proof922["demonstration"]
    assert proof922["source_visual_verification"]["printed_page"] == 22


def test_q8_2_2_q9_1_source_reconciliation_and_mark_contracts():
    q8_template = read_json(TUTOR / "question_templates" / "template_2022_P2_Q8.json")
    q8_playbook = read_json(TUTOR / "playbooks" / "2022_P2_Q8.json")
    q8_item = next(item for item in q8_template["subquestions"] if item["n"] == "8.2.2")
    q8_steps = [step["s"] for step in q8_item["steps"]]
    assert q8_item["marks"] == 6
    assert "BG = 2DE" in q8_steps
    assert "BG = 6x - 2" in q8_steps
    assert not any("GH = FC" in step for step in q8_steps)
    ratio_equation = next(step for step in q8_steps if "(6x-2)/(x+1) = 4" in step)
    assert "FC/BF = 1/4" in ratio_equation and "BF/FC = 4" in ratio_equation

    x = Fraction(3)
    assert Fraction(6) * x - 2 == 2 * (3 * x - 1)
    assert (Fraction(6) * x - 2) / (x + 1) == 4
    q8_proof = q8_playbook["subquestions"]["8.2.2"]
    assert q8_proof["marks"] == q8_item["marks"]
    assert q8_proof["memo_mark_groups"] == [2, 2, 1, 1]
    assert sum(q8_proof["memo_mark_groups"]) == q8_proof["marks"]
    assert len(q8_proof["memo_marks"]) == 4
    assert q8_proof["memo_printed_page"] == 19
    assert q8_proof["memo_printed_pages"] == [19, 20]
    accepted_routes = " ".join(q8_proof["official_memo_methods"])
    assert "BF/FC=BG/GH" in accepted_routes
    assert "FC/BF=GH/BG" in accepted_routes
    assert "AE/AG=DE/BG" in accepted_routes
    assert "AG/AE=BG/DE" in accepted_routes
    assert q8_item["marks"] == 6 and q8_template["source"]["memo_printed_pages"] == [18, 19, 20]

    q9_template = read_json(TUTOR / "question_templates" / "template_2022_P2_Q9.json")
    q9_playbook = read_json(TUTOR / "playbooks" / "2022_P2_Q9.json")
    q9_items = {item["n"]: item for item in q9_template["subquestions"]}
    assert "9.1" in q9_items and "9.1.1" not in q9_items
    assert q9_playbook["source_interpretation_notes"][0].startswith("For 9.1,")
    assert q9_template["source"]["exam_printed_pages"] == [12]
    assert q9_template["source"]["memo_printed_pages"] == [21, 22]
    assert q9_items["9.1"]["marks"] == 5
    assert len(q9_items["9.1"]["steps"]) == 5
    assert "OD is perpendicular to AB" in q9_items["9.1"]["steps"][-1]["s"]
    q9_proof = q9_playbook["subquestions"]["9.1"]
    assert q9_proof["question_id"] == "2022_P2_Q9.1"
    assert "SSS" in q9_proof["official_memo_methods"][0]
    assert "SAS" in q9_proof["official_memo_methods"][0]
    assert len(q9_proof["memo_marks"]) == q9_proof["marks"] == 5
    assert "given_from" not in q9_items["9.2.1"]
    assert q9_items["9.2.2"]["given_from"] == ["9.2.1"]


def test_q8_independent_dependencies_and_inactive_proposed_mark_rows():
    q8_template = read_json(TUTOR / "question_templates" / "template_2022_P2_Q8.json")
    q8_items = {item["n"]: item for item in q8_template["subquestions"]}
    q821 = q8_items["8.2.1"]
    q822 = q8_items["8.2.2"]

    # Exam p.11 asks for separate answers; neither it nor the p.19/p.20 memo routes require a prior Q8 leaf.
    assert "given_from" not in q821
    assert "given_from" not in q822
    assert "geometry.circle" not in q821.get("requires_skills", [])
    assert q822.get("requires_skills") == ["geometry.midpoint"]

    proposal = read_json(INACTIVE_MARK_PROPOSAL)
    assert proposal["active"] is False
    assert proposal["proposal_only"] is True
    assert proposal["activation_authorized"] is False
    assert proposal["loader_ingest"] is False
    assert proposal["sources"]["exam_sha256"] == EXAM_SHA
    assert proposal["sources"]["memo_sha256"] == MEMO_SHA
    dependency_review = proposal["q8_dependency_review"]
    assert "does not instruct the learner to use the answer to 8.2.1" in dependency_review["source_interpretation"]
    assert "both memo routes" in dependency_review["dependency_decision"]

    expected_marks = {
        "2022_P2_Q8.2.2": 6,
        "2022_P2_Q9.1": 5,
        "2022_P2_Q9.2.1": 5,
        "2022_P2_Q9.2.2": 4,
    }
    assert set(proposal["questions"]) == set(expected_marks)
    for question_id, expected_total in expected_marks.items():
        item = proposal["questions"][question_id]
        assert item["official_marks"] == expected_total
        assert item["exam_printed_pages"]
        assert item["memo_printed_pages"]
        for route in item["routes"]:
            assert route["route_status"] == "complete"
            assert route["unresolved_substeps"] == []
            assert sum(row["marks"] for row in route["rows"]) == expected_total
            assert all(row["active"] is False and row["proposal_only"] is True for row in route["rows"])
            assert {row["question_id"] for row in route["rows"]} == {question_id}
            assert all(row["source_page"] in item["memo_printed_pages"] for row in route["rows"])

    q822_proposal = proposal["questions"]["2022_P2_Q8.2.2"]
    assert [route["source_page"] for route in q822_proposal["routes"]] == [19, 20]
    assert q822_proposal["memo_mark_groups"] == [2, 2, 1, 1]
    for route in q822_proposal["routes"]:
        group_totals = {}
        for row in route["rows"]:
            group_totals[row["mark_group"]] = group_totals.get(row["mark_group"], 0) + row["marks"]
        assert list(group_totals.values()) == [2, 2, 1, 1]

    q91_proposal = proposal["questions"]["2022_P2_Q9.1"]
    assert q91_proposal["memo_method_label"].startswith("9.1.1 (nested method label")
    assert {route["method_group"] for route in q91_proposal["routes"]} == {"SSS", "SAS"}
    assert proposal["questions"]["2022_P2_Q9.2.1"]["routes"][0]["memo_mark_groups"] == [2, 2, 1]
    assert proposal["questions"]["2022_P2_Q9.2.2"]["routes"][0]["memo_mark_groups"] == [2, 2]
