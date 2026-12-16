from __future__ import annotations

import csv
from pathlib import Path

from src.tutor import teaching_objectives
from src.tutor.teaching_objectives import find_for


ROOT = Path(__file__).resolve().parents[1]


def test_q1_playbook_identifies_the_original_exam_and_memo_pages():
    import json

    playbook = json.loads(
        (ROOT / "data/processed/tutor/playbooks/2024_P1_Q1.json").read_text(
            encoding="utf-8"
        )
    )
    assert playbook["source"] == {
        "year": 2024,
        "paper": "P1",
        "paper_file": "data/raw/exams/2024_nov_p1_exam_maths.pdf",
        "paper_page": 3,
        "memo_file": "data/raw/memos/2024_nov_p1_memo_maths.pdf",
        "memo_pages": [2, 3],
    }


def _diagnostic_row(subquestion: str) -> dict[str, str]:
    with (ROOT / "data/processed/diagnostics/diagnostic_errors_v9.csv").open(
        newline="", encoding="utf-8-sig"
    ) as source:
        rows = csv.DictReader(source)
        return next(
            row
            for row in rows
            if row["year"] == "2024"
            and row["paper"] == "P1"
            and row["question_number"] == "3"
            and row["subquestion_ref"] == subquestion
            and row["source_section"] == "errors"
        )


def test_q3_teaching_provenance_matches_exact_dbe_findings():
    teaching_objectives._CACHE = None

    area_row = _diagnostic_row("3.2")
    diameter_row = _diagnostic_row("3.3")
    area = find_for("M_2024_P1_Q3_AREA_RATIO", question_id="2024_P1_Q3.2")
    diameter = find_for("M_2024_P1_Q3_DIAMETER_RADIUS", question_id="2024_P1_Q3.3")
    hypothetical = find_for("M_2024_P1_Q3_RADIUS_INDEX", question_id="2024_P1_Q3.1")

    assert area is not None and diameter is not None and hypothetical is not None
    for objective, row, subquestion, error_class in (
        (area, area_row, "3.2", "general"),
        (diameter, diameter_row, "3.3", "procedural"),
    ):
        source = objective["dbe_source"]
        assert objective["authoring_provenance"] == "educator_authored_from_dbe_diagnostic"
        assert source["source_dataset"] == "data/processed/diagnostics/diagnostic_errors_v9.csv"
        assert source["year"] == 2024 and source["paper"] == "P1"
        assert source["question_number"] == "3"
        assert source["subquestion_ref"] == subquestion
        assert source["source_section"] == row["source_section"] == "errors"
        assert source["error_class"] == row["error_class"] == error_class
        assert source["documented_error_summary"]

    assert "area" in area_row["error_text"].lower()
    assert "1 4" in area_row["error_text"] or "1/4" in area_row["error_text"]
    assert "diameter" in diameter_row["error_text"].lower()
    assert hypothetical["dbe_source"] is None
    assert hypothetical["authoring_provenance"] == "educator_authored_hypothetical"
