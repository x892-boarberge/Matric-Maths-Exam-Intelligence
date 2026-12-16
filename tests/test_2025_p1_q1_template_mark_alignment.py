from __future__ import annotations

import csv
import json
from pathlib import Path


ROOT = Path(__file__).resolve().parents[1]
TEMPLATE = ROOT / "data/processed/tutor/question_templates/template_2025_P1_Q1.json"
MARK_ROWS = ROOT / "data/processed/memo_step_marks/memo_step_marks_2025_P1.csv"


def test_q1_template_marks_match_the_source_page_and_step_rows():
    template = json.loads(TEMPLATE.read_text(encoding="utf-8"))
    template_marks = {row["n"]: row["marks"] for row in template["subquestions"]}
    expected = {"1.1.1": 2, "1.1.2": 4, "1.1.3": 4, "1.2": 6}
    assert {key: template_marks[key] for key in expected} == expected

    totals_by_method: dict[str, dict[str, int]] = {}
    with MARK_ROWS.open(newline="", encoding="utf-8") as stream:
        for row in csv.DictReader(stream):
            question_id = row["question_id"]
            if not question_id.startswith("2025_P1_Q1."):
                continue
            subquestion = question_id.removeprefix("2025_P1_Q")
            method_group = row["method_group"]
            question_methods = totals_by_method.setdefault(subquestion, {})
            question_methods[method_group] = question_methods.get(method_group, 0) + int(row["marks"])
    official_totals = {
        subquestion: max(methods.values())
        for subquestion, methods in totals_by_method.items()
    }
    assert {key: official_totals[key] for key in expected} == expected
    whole_q1_total = sum(official_totals.values())
    assert whole_q1_total == 25

