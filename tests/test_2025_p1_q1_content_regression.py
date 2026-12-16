"""Source-alignment regressions for 2025 NSC Mathematics Paper 1, Question 1.

Original sources: data/raw/exams/2025_nov_p1_exam_maths.pdf and
 data/raw/memos/2025_nov_p1_memo_maths.pdf. The memo text extraction used for
mark-total cross-checks is data/processed/extracted_text_v2/2025_nov_p1_memo_maths.txt.
The exam OCR is used only for readable question fragments; the PDF remains authoritative.
"""
from __future__ import annotations

import json
import re
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
PLAYBOOK_PATH = ROOT / "data/processed/tutor/playbooks/2025_P1_Q1.json"
MEMO_TEXT_PATH = ROOT / "data/processed/extracted_text_v2/2025_nov_p1_memo_maths.txt"
EXAM_TEXT_PATH = ROOT / "data/processed/ocr/text/2025_nov_p1_exam_maths_ocr.txt"
EXAM_PDF_PATH = ROOT / "data/raw/exams/2025_nov_p1_exam_maths.pdf"
MEMO_PDF_PATH = ROOT / "data/raw/memos/2025_nov_p1_memo_maths.pdf"


def _playbook() -> dict:
    return json.loads(PLAYBOOK_PATH.read_text(encoding="utf-8"))


def _memo_question_block(memo_text: str, question: str, next_question: str) -> str:
    section = memo_text.split("QUESTION 1/VRAAG 1", 1)[1].split("QUESTION/VRAAG 2", 1)[0]
    start = section.index(question)
    end = section.index(next_question, start) if next_question != "QUESTION/VRAAG 2" else len(section)
    return section[start:end]


def _listed_mark_total(mark_descriptions: list[str]) -> int:
    return sum(int(amount) for description in mark_descriptions
               for amount in re.findall(r"\b(\d+)\s+marks?\b", description))


def test_q1_anchor_text_answers_and_worked_steps_are_aligned() -> None:
    playbook = _playbook()
    items = playbook["subquestions"]
    expected = {
        "1.1.1": "x=-5 or x=2",
        "1.1.2": "x=-0.26 or x=-1.54",
        "1.1.3": "x<0 or x>1/4",
        "1.1.4": "x=-1 or x=2",
        "1.1.5": "x=1/4",
        "1.2": "x=-1/2, y=-5/2 or x=3, y=1",
    }
    for subquestion, answer in expected.items():
        item = items[subquestion]
        assert item["question_id"] == "2025_P1_Q1." + subquestion.split(".", 1)[1]
        assert item["paper_reads"] == item["question_text"]
        assert item["expected"] == answer

    q111 = items["1.1.1"]
    assert q111["variant_question"].replace(" ", "") == q111["question_text"].replace(" ", "")
    assert "x + 5 = 0" in q111["demonstration"]
    assert "x - 2 = 0" in q111["demonstration"]
    assert "x = -5 or x = 2" in q111["demonstration"]
    assert "x = -5 or x = 2" in q111["presentation"]

    q112 = items["1.1.2"]
    assert "5x^2+9x+2=0" in q112["demonstration"]
    assert "(-9 +/- sqrt(41))/10" in q112["demonstration"]
    assert "x=-0.26 or x=-1.54" in q112["demonstration"]

    q113 = items["1.1.3"]
    assert q113["variant_question"].replace(" ", "") == q113["question_text"].replace(" ", "")
    assert "2x(4x-1)>0" in q113["demonstration"]
    assert "x<0 or x>1/4" in q113["demonstration"]

    q114 = items["1.1.4"]
    assert "2k^2-9k+4" in q114["demonstration"]
    assert "(2k-1)(k-4)" in q114["demonstration"]
    assert "x=-1" in q114["demonstration"] and "x=2" in q114["demonstration"]

    q115 = items["1.1.5"]
    assert "k>0" in q115["demonstration"]
    assert "k=-1" in q115["demonstration"] and "Reject k=-1" in q115["demonstration"]
    assert "x=1/4" in q115["demonstration"]


def test_q1_prompts_match_readable_fragments_of_official_exam_source() -> None:
    assert EXAM_PDF_PATH.is_file()
    exam_text = EXAM_TEXT_PATH.read_text(encoding="utf-8").lower()
    assert "(x+5)(x-2) =0" in exam_text
    assert "5x? +2=-9x" in exam_text  # superscript was not retained by OCR
    assert "8x? > 2x" in exam_text
    assert re.search(r"x\s+is\s*the\s+sum of 2 and y", exam_text)
    assert "6 more than the square of x" in exam_text


def test_playbook_mark_summaries_match_authentic_memo_totals() -> None:
    assert MEMO_PDF_PATH.is_file()
    memo_text = MEMO_TEXT_PATH.read_text(encoding="utf-8")
    items = _playbook()["subquestions"]
    official_totals = {
        "1.1.1": (2, "1.1.2"),
        "1.1.2": (4, "1.1.3"),
        "1.1.3": (4, "1.1.4"),
        "1.1.4": (4, "1.1.5"),
        "1.1.5": (5, "1.2"),
        "1.2": (6, "QUESTION/VRAAG 2"),
    }
    for subquestion, (marks, next_question) in official_totals.items():
        assert _listed_mark_total(items[subquestion]["memo_marks"]) == marks
        block = _memo_question_block(memo_text, subquestion, next_question)
        assert re.search(rf"\(\s*{marks}\s*\)", block), subquestion
    q115_block = _memo_question_block(memo_text, "1.1.5", "1.2")
    assert len(re.findall(r"\(\s*5\s*\)", q115_block)) >= 2  # both official methods are five marks


def test_playbook_objective_references_resolve_to_question_objectives() -> None:
    items = _playbook()["subquestions"]
    objective_ids = {
        json.loads(path.read_text(encoding="utf-8"))["objective_id"]
        for path in (ROOT / "data/processed/tutor/teaching_objectives").glob("TO_2025_P1_Q1_*.json")
    }
    for item in items.values():
        for objective_id in item["teaching_objective_ids"]:
            assert objective_id in objective_ids

def test_repaired_teaching_prompts_explain_supported_errors_without_false_rules() -> None:
    playbook = _playbook()
    assert "zero, one, or two distinct real roots" in playbook["foundation_text"]
    assert "instead of 'or'" in playbook["subquestions"]["1.1.3"]["fatal_error"]
    assert "Use x=y+2 to replace x" in playbook["subquestions"]["1.2"]["trap"]
    assert "do not add 2 to 5xy or to x^2" in playbook["subquestions"]["1.2"]["trap"]

    q114_objective = json.loads(
        (ROOT / "data/processed/tutor/teaching_objectives/TO_2025_P1_Q1_114_FACTORISATION.json")
        .read_text(encoding="utf-8")
    )
    work = q114_objective["lesson"]["example"]["work"]
    assert work[-2:] == ["3u^2-9u-u+3.", "(3u-1)(u-3)."]