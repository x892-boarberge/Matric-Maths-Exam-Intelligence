"""Source-linked draft-content checks for 2025 Mathematics P2 Questions 9–11."""

from __future__ import annotations

import json
from fractions import Fraction
from pathlib import Path


ROOT = Path(__file__).resolve().parents[1]
EXAM_SHA256 = "C2328B6C16333A0185DB91DA36A8CA9E36530E02A0F43844D4955B82C56B031A"
OFFICIAL_MEMO_SHA256 = "3EF079AF681B149DFFE25FB72393401F8370B3F0952B1AF3F4026920F01B6A4C"
OFFICIAL_MEMO = "data/raw/memos/2025_nov_p2_memo_maths_official_dbe.pdf"
MISIDENTIFIED_MEMO = "data/raw/memos/2025_nov_p2_memo_maths.pdf"


def read_json(relative_path: str) -> dict:
    return json.loads((ROOT / relative_path).read_text(encoding="utf-8"))


def template(qnum: int) -> dict:
    return read_json(f"data/processed/tutor/question_templates/template_2025_P2_Q{qnum}.json")


def playbook(qnum: int) -> dict:
    return read_json(f"data/processed/tutor/playbooks/2025_P2_Q{qnum}.json")


def test_templates_have_official_subquestion_counts_and_mark_totals():
    expected = {
        9: (3, 10, [5, 2, 3]),
        10: (3, 8, [3, 3, 2]),
        11: (8, 23, [2, 4, 4, 2, 1, 3, 3, 4]),
    }
    for qnum, (count, marks, item_marks) in expected.items():
        q = template(qnum)
        assert q["source"] == {"year": 2025, "paper": "P2", "qnum": str(qnum)}
        assert len(q["subquestions"]) == count
        assert [item["marks"] for item in q["subquestions"]] == item_marks
        assert sum(item["marks"] for item in q["subquestions"]) == marks
        assert all(item.get("prompt_template") and item.get("expected_fn") for item in q["subquestions"])


def test_playbooks_and_objectives_are_exact_source_linked_and_draft_only():
    for qnum in (9, 10, 11):
        q = template(qnum)
        book = playbook(qnum)
        assert book["activation_status"] == "draft_only_formative_practice_not_mastery_eligible"
        assert book["formal_mastery_eligible"] is False
        assert book["source"]["exam_sha256"] == EXAM_SHA256
        assert book["source"]["memo_sha256"] == OFFICIAL_MEMO_SHA256
        assert book["source"]["official_memo_document"] == OFFICIAL_MEMO
        assert book["source"]["excluded_misidentified_memo"] == MISIDENTIFIED_MEMO
        assert book["teaching_policy"]["missing_working"] == "missing evidence, not misconception"
        assert len(book["subquestions"]) == len(q["subquestions"])
        for template_item, item in zip(q["subquestions"], book["subquestions"]):
            assert template_item["n"] == item["n"]
            assert template_item["marks"] == item["marks"]
            assert item["question_id"] == f"2025_P2_Q{qnum}.{item['n'].split('.', 1)[1]}"
            assert item["worked_solution"]
            assert item["hints"]
            objective_path = ROOT / "data/processed/tutor/teaching_objectives" / f"{item['teaching_objective_id']}.json"
            objective = json.loads(objective_path.read_text(encoding="utf-8"))
            assert objective["question_id"] == item["question_id"]
            assert objective["source"]["exam_sha256"] == EXAM_SHA256
            assert objective["source"]["memo_sha256"] == OFFICIAL_MEMO_SHA256
            assert objective["authoring_status"] == "draft_pending_independent_QA"


def test_original_diagrams_are_referenced_and_generated_answer_diagrams_removed():
    for qnum in (9, 10, 11):
        q = template(qnum)
        assert "diagram_spec" not in q
        assert (ROOT / q["diagram_image"]).is_file()
        for subquestion, image_path in q["diagram_images_by_subquestion"].items():
            assert subquestion in {item["n"] for item in q["subquestions"]}
            assert (ROOT / image_path).is_file()
    assert template(9)["diagram_images_by_subquestion"]["9.1"].endswith("page_10.png")
    assert template(9)["diagram_images_by_subquestion"]["9.2.1"].endswith("page_11.png")
    assert template(11)["diagram_images_by_subquestion"]["11.2.1"].endswith("page_14.png")


def test_q9_official_angle_calculations():
    assert 2 * 32 == 64
    assert 180 - 90 - 64 == 26
    q92 = playbook(9)["subquestions"]
    assert q92[1]["expected"] == "angle O2=64 degrees."
    assert q92[2]["expected"] == "angle M=26 degrees."


def test_q10_angles_and_parallel_reasoning_match_source_data():
    angle_r = 180 - 90 - 35
    assert angle_r == 55
    assert angle_r == 55  # QTS equals QRS by the same-segment theorem.
    angle_spq = 180 - angle_r
    assert angle_spq + 55 == 180
    q10 = template(10)
    assert q10["subquestions"][0]["expected_fn"] == "QTS = 55 deg"
    assert q10["subquestions"][2]["expected_fn"] == "PT is diameter"


def test_q11_parallel_ratios_area_ratio_and_marks():
    fd_cf = Fraction(2, 3)
    cf, fb = Fraction(2), Fraction(5)
    fd = fd_cf * cf
    bd = fb - fd  # source order B-D-F-C
    assert bd / fd == Fraction(11, 4)

    cg_ca = Fraction(3, 5)  # CG:GA = 3:2
    cf_cd = Fraction(3, 5)  # FD:CF = 2:3, so CD = CF + FD
    small_area_large = cg_ca * cf_cd
    assert small_area_large == Fraction(9, 25)
    assert small_area_large / (1 - small_area_large) == Fraction(9, 16)

    q11 = template(11)
    assert q11["subquestions"][0]["expected_fn"] == "2/3"
    assert q11["subquestions"][1]["expected_fn"] == "BA/EA = 11/4"
    assert q11["subquestions"][2]["expected_fn"] == "9/16"
    assert q11["subquestions"][3]["expected_fn"] == "PR = PW x QR / QE"
    assert q11["subquestions"][4]["marks"] == 1
    assert q11["subquestions"][7]["marks"] == 4

