"""Source-grounded draft-content checks for 2025 P2 Questions 6–8."""

from __future__ import annotations

import json
import math
from pathlib import Path


ROOT = Path(__file__).resolve().parents[1]
EXAM_SHA256 = "C2328B6C16333A0185DB91DA36A8CA9E36530E02A0F43844D4955B82C56B031A"
OFFICIAL_MEMO_SHA256 = "3EF079AF681B149DFFE25FB72393401F8370B3F0952B1AF3F4026920F01B6A4C"
OFFICIAL_MEMO = "data/raw/memos/2025_nov_p2_memo_maths_official_dbe.pdf"
MISIDENTIFIED_MEMO = "data/raw/memos/2025_nov_p2_memo_maths.pdf"


def read_json(relative_path: str) -> dict:
    return json.loads((ROOT / relative_path).read_text(encoding="utf-8"))


def template(question: int) -> dict:
    return read_json(f"data/processed/tutor/question_templates/template_2025_P2_Q{question}.json")


def playbook(question: int) -> dict:
    return read_json(f"data/processed/tutor/playbooks/2025_P2_Q{question}.json")


def deg(value: float) -> float:
    return math.radians(value)


def test_question_templates_match_source_mark_totals_and_are_complete():
    expected = {6: (2, 13), 7: (5, 10), 8: (4, 10)}
    for qnum, (count, marks) in expected.items():
        q = template(qnum)
        assert q["source"] == {"year": 2025, "paper": "P2", "qnum": str(qnum)}
        assert len(q["subquestions"]) == count
        assert sum(item["marks"] for item in q["subquestions"]) == marks
        assert all(item.get("prompt_template") and item.get("expected_fn") for item in q["subquestions"])


def test_playbooks_and_objectives_are_source_linked_and_draft_only():
    objective_ids = set()
    for qnum in (6, 7, 8):
        book = playbook(qnum)
        assert book["activation_status"] == "draft_only_formative_practice_not_mastery_eligible"
        assert book["formal_mastery_eligible"] is False
        assert book["source"]["exam_sha256"] == EXAM_SHA256
        assert book["source"]["memo_sha256"] == OFFICIAL_MEMO_SHA256
        assert book["source"]["official_memo_document"] == OFFICIAL_MEMO
        assert book["source"]["excluded_misidentified_memo"] == MISIDENTIFIED_MEMO
        assert book["teaching_policy"]["missing_working"] == "missing evidence, not misconception"
        assert len(book["subquestions"]) == len(template(qnum)["subquestions"])
        for item in book["subquestions"]:
            assert item["question_id"].endswith(item["n"])
            objective_ids.add(item["teaching_objective_id"])
            assert item["marks"] > 0
            assert item["worked_solution"]
            assert item["hints"]
    for objective_id in objective_ids:
        objective = read_json(f"data/processed/tutor/teaching_objectives/{objective_id}.json")
        assert objective["objective_id"] == objective_id
        assert objective["source"]["exam_sha256"] == EXAM_SHA256
        assert objective["source"]["memo_sha256"] == OFFICIAL_MEMO_SHA256
        assert objective["authoring_status"] == "draft_pending_independent_QA"


def test_q6_2_ap_solution_keeps_only_the_nonzero_difference_family():
    x = 116.56505117707799
    a = math.sin(deg(x)) ** 2
    b = math.cos(deg(x)) ** 2
    c = 0.5 * math.sin(deg(2 * x))
    assert math.isclose(b - a, c - b, abs_tol=1e-12)
    assert not math.isclose(b - a, 0.0, abs_tol=1e-12)

    repeated = 45.0
    terms = (
        math.sin(deg(repeated)) ** 2,
        math.cos(deg(repeated)) ** 2,
        0.5 * math.sin(deg(2 * repeated)),
    )
    assert all(math.isclose(value, 0.5, abs_tol=1e-12) for value in terms)
    assert math.isclose(terms[1] - terms[0], 0.0, abs_tol=1e-12)

    q62 = next(item for item in template(6)["subquestions"] if item["n"] == "6.2")
    assert "116.57" in q62["expected_fn"]
    assert "tan(x)=1" in q62["expected_fn"]
    assert "notation" in q62["source_note"].lower()
    assert "formal scoring" in q62["source_note"].lower()


def test_q7_graph_uses_the_original_prompt_diagram_without_preplotting_g():
    q7 = template(7)
    source_page = ROOT / q7["diagram_image"]
    assert source_page.is_file()
    assert source_page.name == "page_08.png"
    assert "diagram_spec" not in q7
    graph = next(item for item in q7["subquestions"] if item["n"] == "7.2")
    for feature in ("-135", "-45", "45", "135", "-67.5", "22.5", "112.5", "(0,-1)"):
        assert feature in graph["expected_fn"]
    assert len(graph["steps"]) == 3


def test_q7_5_inequality_endpoints_and_tangent_domain_are_respected():
    def value(x: float) -> float | None:
        cosine = math.cos(deg(2 * x))
        if math.isclose(cosine, 0.0, abs_tol=1e-12):
            return None  # tan(2x) is undefined
        return (1 - math.tan(deg(2 * x))) * cosine

    assert value(0) > 0
    assert math.isclose(value(22.5), 0.0, abs_tol=1e-12)
    assert value(30) < 0
    assert math.isclose(value(112.5), 0.0, abs_tol=1e-12)
    assert value(120) > 0
    assert value(45) is None
    assert value(135) is None

    q75 = next(item for item in template(7)["subquestions"] if item["n"] == "7.5")
    assert "[112.5 degrees; 135 degrees)" in q75["expected_fn"]


def test_q8_calculations_match_the_source_givens_and_original_diagram_only():
    ab = math.sqrt(648 / 2)
    bc = 2 * ab
    ac = math.hypot(ab, bc)
    kc = 36 * math.sin(deg(104)) / math.sin(deg(52.6))
    ak = math.hypot(ab, ab)
    cosine = (ak**2 + ac**2 - kc**2) / (2 * ak * ac)
    angle = math.degrees(math.acos(cosine))

    assert math.isclose(ab, 18.0, abs_tol=1e-12)
    assert math.isclose(bc, 36.0, abs_tol=1e-12)
    assert math.isclose(ac, 18 * math.sqrt(5), abs_tol=1e-12)
    assert round(kc, 2) == 43.97
    assert math.isclose(ak, 18 * math.sqrt(2), abs_tol=1e-12)
    assert round(angle, 2) == 80.60

    q8 = template(8)
    assert (ROOT / q8["diagram_image"]).is_file()
    assert q8["diagram_image"].endswith("page_09.png")
    assert "diagram_spec" not in q8

