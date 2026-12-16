"""Source-backed regression checks for 2025 P2 Q6-Q11 mark-map corrections."""
from __future__ import annotations

import json
from pathlib import Path


ROOT = Path(__file__).resolve().parents[1]
TEMPLATES = ROOT / "data" / "processed" / "tutor" / "question_templates"
QUESTION_TOTALS = {"6": 13, "7": 10, "8": 10, "9": 10, "10": 8, "11": 23}


def _template(question: str) -> dict:
    path = TEMPLATES / f"template_2025_P2_Q{question}.json"
    return json.loads(path.read_text(encoding="utf-8"))


def _subquestion(question: str, number: str) -> tuple[dict, dict]:
    template = _template(question)
    matches = [item for item in template["subquestions"] if item["n"] == number]
    assert len(matches) == 1, f"{question}.{number} identity must be unique"
    return template, matches[0]


def _marks(item: dict) -> list[str]:
    return [step["mark"] for step in item["steps"]]


def test_p2_q6_q11_question_ids_and_totals_are_stable():
    for question, expected_total in QUESTION_TOTALS.items():
        template = _template(question)
        assert template["source"] == {"year": 2025, "paper": "P2", "qnum": question}
        ids = [item["n"] for item in template["subquestions"]]
        assert len(ids) == len(set(ids)), f"Q{question} subquestion IDs must be unique"
        assert sum(int(item["marks"]) for item in template["subquestions"]) == expected_total


def test_q6_2_uses_all_seven_official_ticks_and_excludes_zero_difference_root():
    template, item = _subquestion("6", "6.2")
    assert item["marks"] == 7
    assert _marks(item) == ["S"] * 7
    assert item["steps"][4]["s"] == "tan x = -2 OR tan x = 1"
    assert "common difference is nonzero" in item["steps"][5]["s"]
    assert "tan(x)=1" in item["expected_fn"]
    assert "NOT zero" in item["source_note"]
    assert "printed p. 16" in item["source_note"]
    assert "separate derivation routes" in item["source_note"] or "alternative derivation routes" in item["source_note"]
    assert template["source"]["qnum"] == "6"


def test_q7_5_ticks_the_inequality_sign_analysis_and_two_intervals():
    template, item = _subquestion("7", "7.5")
    assert item["marks"] == 4
    assert _marks(item) == ["S"] * 4
    assert "x = 22.5 degrees" in item["steps"][0]["s"]
    assert "(tan 2x - 1)(cos 2x) <= 0" in item["steps"][1]["s"]
    assert "sign analysis" in item["steps"][1]["s"]
    assert "[0 degrees; 22.5 degrees]" in item["steps"][2]["s"]
    assert "[112.5 degrees; 135 degrees)" in item["steps"][3]["s"]
    assert all("Combine" not in step["s"] for step in item["steps"])
    assert template["source"]["qnum"] == "7"


def test_q10_2_marks_statement_reason_and_final_reason_without_marking_given():
    template, item = _subquestion("10", "10.2")
    assert item["marks"] == 3
    assert _marks(item) == ["S", "R", "R"]
    assert item["steps"][0]["s"] == "SPQ = 125 degrees"
    assert "opposite angles" in item["steps"][1]["r"]
    assert "given S1 = R = 55 degrees" in item["steps"][2]["s"]
    assert "co-interior angles" in item["steps"][2]["r"]
    assert "no mark for repeating the given" in item["source_note"]
    assert template["source"]["qnum"] == "10"


def test_q11_1_1_uses_statement_only_tick_then_answer():
    template, item = _subquestion("11", "11.1.1")
    assert item["marks"] == 2
    assert _marks(item) == ["S", "S"]
    assert item["steps"][0]["r"] is None
    assert "FD/CF = GA/CG" in item["steps"][0]["s"]
    assert "2/3" in item["steps"][1]["s"]
    assert template["source"]["qnum"] == "11"


def test_q11_1_2_has_separate_parametrization_ratio_substitution_and_answer_ticks():
    template, item = _subquestion("11", "11.1.2")
    assert item["marks"] == 4
    assert _marks(item) == ["S"] * 4
    assert item["steps"][0]["s"] == "FD = (4/3)x"
    assert item["steps"][1]["s"] == "BA/EA = BD/FD"
    assert "BF - FD" in item["steps"][2]["s"]
    assert item["steps"][2]["r"] == "substitution"
    assert "11/4" in item["steps"][3]["s"]
    assert template["source"]["qnum"] == "11"


def test_q11_1_3_uses_the_memo_denominator_difference_tick():
    template, item = _subquestion("11", "11.1.3")
    assert item["marks"] == 4
    assert _marks(item) == ["S"] * 4
    assert "Area(GFDA) = Area(ACD) - Area(GCF)" in item["steps"][0]["s"]
    assert "Area(GCF)" in item["steps"][1]["s"]
    denominator = item["steps"][2]["s"]
    assert "(1/2)(AC)(CD)sin C" in denominator
    assert "- (1/2)(GC)(CF)sin C" in denominator
    assert "9/16" in item["steps"][3]["s"]
    assert template["source"]["qnum"] == "11"


def test_q11_2_1_uses_geometry_proportion_and_separate_statement_reason_ticks():
    template, item = _subquestion("11", "11.2.1")
    assert item["marks"] == 2
    assert item["skill_id"] == "geometry.proportion"
    assert item["requires_skills"] == []
    assert _marks(item) == ["S", "R"]
    assert "QE/QR = PW/PR" in item["steps"][0]["s"]
    assert "PR = PW x QR / QE" in item["steps"][1]["s"]
    assert "PQ || WE" in item["steps"][1]["r"]
    assert template["source"]["qnum"] == "11"


def test_q11_2_3_encodes_similarity_as_the_official_s_or_r_tick():
    template, item = _subquestion("11", "11.2.3")
    assert item["marks"] == 3
    assert _marks(item) == ["S", "S/R", "S OR R"]
    assert "triangle QSZ is similar to triangle QRS" in item["steps"][2]["s"]
    assert "third angle" in item["steps"][2]["r"]
    assert "AAA" in item["steps"][2]["r"]
    assert template["source"]["qnum"] == "11"


def test_q11_2_5_allocates_the_four_ticks_before_the_final_requested_expression():
    template, item = _subquestion("11", "11.2.5")
    assert item["marks"] == 4
    assert _marks(item) == ["S"] * 4
    assert "PR = QR x PZ / PQ" in item["steps"][0]["s"]
    assert "11.2.1" in item["steps"][1]["r"]
    assert "PW = QE x PZ / PQ" in item["steps"][2]["s"]
    assert "PQ = sqrt(RQ x QZ)" in item["steps"][3]["s"]
    assert "PW = QE.PZ/sqrt(RQ.QZ)" in item["expected_fn"]
    assert "final expression has no separate official tick" in item["source_note"]
    assert template["source"]["qnum"] == "11"
