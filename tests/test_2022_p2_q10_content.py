from __future__ import annotations

import hashlib
import json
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
MARKS = {"10.1": 4, "10.2": 5, "10.3": 4}


def read_json(path: Path) -> dict:
    return json.loads(path.read_text(encoding="utf-8"))


def digest(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest().upper()


def test_q10_source_pages_hashes_marks_and_objective_links():
    assert digest(EXAM) == EXAM_SHA
    assert digest(MEMO) == MEMO_SHA
    assert digest(DIAGNOSTIC) == DIAGNOSTIC_SHA

    template = read_json(TUTOR / "question_templates/template_2022_P2_Q10.json")
    playbook = read_json(TUTOR / "playbooks/2022_P2_Q10.json")
    assert template["content_status"] == template["source"]["content_status"] == "draft_formative_only"
    assert playbook["content_status"] == "draft_formative_only"
    assert playbook["independent_review_status"] == "pending"
    assert "not been performed" in playbook["mathematical_verification"]
    assert template["source"]["exam_printed_pages"] == playbook["source"]["exam_printed_pages"] == [13]
    assert template["source"]["memo_printed_pages"] == playbook["source"]["memo_printed_pages"] == [23, 24]
    assert template["source"]["exam_sha256"] == playbook["source"]["exam_sha256"] == EXAM_SHA
    assert template["source"]["memo_sha256"] == playbook["source"]["memo_sha256"] == MEMO_SHA

    by_number = {item["n"]: item for item in template["subquestions"]}
    assert set(by_number) == set(MARKS) == set(playbook["subquestions"])
    assert sum(item["marks"] for item in by_number.values()) == 13
    assert sum(item["marks"] for item in playbook["subquestions"].values()) == 13
    for number, marks in MARKS.items():
        template_item = by_number[number]
        item = playbook["subquestions"][number]
        assert item["question_id"] == f"2022_P2_Q{number}"
        assert item["marks"] == template_item["marks"] == marks
        assert item["skill_id"] == template_item["skill_id"]
        assert len(item["memo_marks"]) == marks
        assert item["teaching_objective_ids"] == template_item["teaching_objective_ids"]
        for objective_id in item["teaching_objective_ids"]:
            objective = read_json(TUTOR / "teaching_objectives" / f"{objective_id.removesuffix('_V1')}.json")
            assert objective["objective_id"] == objective_id
            assert objective["question_id"] == item["question_id"]
            assert objective["skill_id"] == item["skill_id"]
            assert objective["trigger_misconception"] is None
            assert objective["source"]["exam_sha256"] == EXAM_SHA
            assert objective["source"]["memo_sha256"] == MEMO_SHA
            assert objective["lesson"]["probe"]["expected"]


def test_q10_3_uses_official_triangle_correspondence_and_rejects_wrong_ratio():
    template = read_json(TUTOR / "question_templates/template_2022_P2_Q10.json")
    playbook = read_json(TUTOR / "playbooks/2022_P2_Q10.json")
    q103_template = next(item for item in template["subquestions"] if item["n"] == "10.3")
    q103 = playbook["subquestions"]["10.3"]

    assert q103_template["steps"][0]["s"] == "AS/AC = SD/CR"
    assert q103["expected"] == "AC x SD=AR x CT"
    assert "AS/AC=SD/CR" in q103["demonstration"]
    assert "AS/AR=SD/CR" not in q103["demonstration"]
    assert q103["source_visual_verification"]["printed_page"] == 24
    assert "visibly gives AS/AC=SD/CR" in q103["source_visual_verification"]["verified_detail"]

    # A consistent correspondence satisfies the official ratio; the old ratio does not.
    assert Fraction(6, 10) == Fraction(9, 15)
    assert Fraction(6, 12) != Fraction(9, 15)
    assert 10 * 9 == 12 * Fraction(15, 2)
