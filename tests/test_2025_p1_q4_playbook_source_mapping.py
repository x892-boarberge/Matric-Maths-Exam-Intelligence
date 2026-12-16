from __future__ import annotations

import csv
import json
from pathlib import Path


ROOT = Path(__file__).resolve().parents[1]


def test_2025_p1_q4_playbook_matches_official_source_and_keeps_answer_graph_out_of_assessment():
    playbook_path = ROOT / "data/processed/tutor/playbooks/2025_P1_Q4.json"
    playbook = json.loads(playbook_path.read_text(encoding="utf-8"))
    subquestions = playbook["subquestions"]

    # Provenance is pinned to the supplied DBE examination and marking guide.
    exam = ROOT / "data/raw/exams/2025_nov_p1_exam_maths.pdf"
    memo = ROOT / "data/raw/memos/2025_nov_p1_memo_maths.pdf"
    exam_page = ROOT / "data/processed/diagrams/pages/2025_P1_p05.png"
    assert exam.is_file() and memo.is_file() and exam_page.is_file()
    assert playbook["source_provenance"] == {
        "exam": {
            "document": "data/raw/exams/2025_nov_p1_exam_maths.pdf",
            "printed_page": 5,
        },
        "memorandum": {
            "document": "data/raw/memos/2025_nov_p1_memo_maths.pdf",
            "printed_page": 8,
        },
    }

    # Independently checked anchors: reciprocal-base logarithm, intercept,
    # inverse, inverse asymptote, graph features, and translated range.
    assert subquestions["4.1"]["expected_answer"] == "t = -1"
    assert "(1/3)^t=3" in subquestions["4.1"]["demonstration"]
    assert subquestions["4.2"]["expected_answer"] == "A(1;0)"
    assert subquestions["4.3"]["question_id"] == "2025_P1_Q4.3"
    assert subquestions["4.3"]["expected_answer"] == "y = (1/3)^x"
    assert "x = log_(1/3)(y)" in subquestions["4.3"]["demonstration"]
    assert "y = (1/3)^x" in subquestions["4.3"]["demonstration"]
    assert subquestions["4.4"]["expected_answer"] == "y = 0"
    assert "decreasing exponential" in subquestions["4.5"]["expected"]
    assert "y-intercept (0;1)" in subquestions["4.5"]["expected"]
    assert "(-1;3)" in subquestions["4.5"]["expected"]
    assert "no x-intercept" in subquestions["4.5"]["expected"]
    assert any("one other correct point on the inverse curve" in mark for mark in subquestions["4.5"]["memo_marks"])
    assert subquestions["4.6"]["expected_answer"] == "0 < y < 3"
    assert "h(x)=(1/3)^(x-5)" in subquestions["4.6"]["demonstration"]
    assert "0<h(x)<(1/3)^(-1)=3" in subquestions["4.6"]["demonstration"]

    # Q4 is 10 marks in the official memo: 1+1+2+1+3+2.
    official_marks = {}
    with (ROOT / "data/processed/memo_step_marks/memo_step_marks_2025_P1.csv").open(
        encoding="utf-8-sig", newline=""
    ) as source:
        for row in csv.DictReader(source):
            if row["question_id"].startswith("2025_P1_Q4."):
                official_marks.setdefault(row["question_id"], 0)
                official_marks[row["question_id"]] += int(row["marks"])
    assert official_marks == {
        "2025_P1_Q4.1": 1,
        "2025_P1_Q4.2": 1,
        "2025_P1_Q4.3": 2,
        "2025_P1_Q4.4": 1,
        "2025_P1_Q4.5": 3,
        "2025_P1_Q4.6": 2,
    }
    assert sum(len(item["memo_marks"]) for item in subquestions.values()) == 10

    # The independent assessment receives the original question page. The
    # completed inverse graph remains a gated worked-solution illustration.
    template = json.loads(
        (ROOT / "data/processed/tutor/question_templates/template_2025_P1_Q4.json").read_text(
            encoding="utf-8"
        )
    )
    assert template["diagram_image"] == "data/processed/diagrams/pages/2025_P1_p05.png"
    assert template["diagram_image"] != subquestions["4.5"]["diagram_reference"]
    assert "Answer-bearing worked-solution illustration" in subquestions["4.5"]["diagram_context"]
    assert "never show during independent assessment" in subquestions["4.5"]["diagram_context"]
