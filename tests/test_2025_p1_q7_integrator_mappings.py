from __future__ import annotations

import json
from pathlib import Path

from src.tutor.question_loader import load_year_questions
from src.tutor.step_grader import grade_steps, load_steps
from src.tutor.template_jitter import jitter_template

ROOT = Path(__file__).resolve().parents[1]
TEMPLATE_PATH = ROOT / "data/processed/tutor/question_templates/template_2025_P1_Q7.json"
MEMO_PATH = ROOT / "data/processed/memo_step_marks/memo_step_marks_2025_P1.csv"


def test_q7_template_renders_all_source_parts_with_canonical_skills_and_marks():
    expected = {
        "2025_P1_Q7.1": ("finance.compound", "A = R58 230.94", 2),
        "2025_P1_Q7.2": ("finance.annuity.future", "F = R66 411.60", 4),
        "2025_P1_Q7.3.1": ("finance.loan.n", "n = 133 months", 5),
        "2025_P1_Q7.3.2": ("finance.loan.final", "Final payment = R4 197.21", 4),
    }
    loaded = {q.problem_id: q for q in load_year_questions(2025, paper="P1")}
    template = json.loads(TEMPLATE_PATH.read_text(encoding="utf-8"))
    rows = {row["n"]: row for row in template["subquestions"]}
    assert set(rows) == {"7.1", "7.2", "7.3.1", "7.3.2"}

    rendered = jitter_template(template, seed=20251205)
    rendered_rows = {row["n"]: row for row in rendered["subquestions"]}
    assert rendered["total_marks"] == 15
    for qid, (skill, answer, marks) in expected.items():
        sub = qid.removeprefix("2025_P1_Q")
        row = rendered_rows[sub]
        assert row["prompt"] != "(jitter failed — constraints too tight)"
        assert row["expected"] == answer == loaded[qid].expected_answer
        assert row["skill_id"] == skill == loaded[qid].skill_id
        assert row["marks"] == marks
        assert all("{" not in str(step) and "}" not in str(step) for step in row["steps"])

    assert not rows["7.2"].get("given_from")
    assert not rows["7.3.1"].get("given_from")
    assert rows["7.3.2"]["given_from"] == ["7.3.1"]


def test_q7_step_schemes_use_canonical_question_skills_and_two_official_routes():
    steps = load_steps(MEMO_PATH)
    for qid in ("2025_P1_Q7.2", "2025_P1_Q7.3.2"):
        groups = {}
        for step in steps[qid]:
            groups.setdefault(step["method_group"], []).append(step)
        assert {group: sum(step["marks"] for step in rows) for group, rows in groups.items()} == {
            "A": 4,
            "B": 4,
        }
        assert all(step["skill_id"] == (
            "finance.annuity.future" if qid.endswith("7.2") else "finance.loan.final"
        ) for step in steps[qid])

    q731 = steps["2025_P1_Q7.3.1"]
    assert q731[0]["skill_id"] == "finance.compound"
    assert all(step["skill_id"] == "finance.loan.n" for step in q731[1:])


def test_q7_official_alternative_routes_each_earn_four_marks_not_additively():
    q72_a = [
        "i=0.058/4",
        "F=2300[((1+i)^24-1)/i]",
        "F=2300[((1+i)^24-1)/i](1+i)",
        "F=66411.60",
    ]
    q72_b = [
        "i=0.058/4",
        "F=2300[((1+i)^25-1)/i]",
        "F=2300[((1+i)^25-1)/i]-2300",
        "F=66411.60",
    ]
    q732_a = [
        "A=915386.86(1+0.068/12)^129=1897482.712",
        "F=10000[((1+0.068/12)^129-1)/(0.068/12)]=1893309.16",
        "B=A-F=4173.552...",
        "Final payment=4173.552...(1+0.068/12)=4197.21",
    ]
    q732_b = [
        "P=10000[1-(1+0.068/12)^-0.419...]/(0.068/12)",
        "n=0.419...",
        "P=4173.55...",
        "Final payment=4173.55...(1+0.068/12)=4197.21",
    ]
    q732_a_full_precision = [
        "A=915386.8637666667(1+0.068/12)^129=1897482.7199598756",
        "F=10000[((1+0.068/12)^129-1)/(0.068/12)]=1893309.16",
        "B=A-F=4173.559582437459",
        "Final payment=4173.559582437459(1+0.068/12)=4197.21",
    ]
    q732_b_full_precision = [
        "P=10000[1-(1+0.068/12)^-0.419...]/(0.068/12)",
        "n=0.419...",
        "P=4173.559582437459",
        "Final payment=4173.559582437459(1+0.068/12)=4197.21",
    ]
    q732_a_memo_literal = [
        q732_a[0],
        q732_a[1],
        "Balance after 129 months = R4 173,552",
        q732_a[3],
    ]
    for qid, route_a, route_b in (
        ("2025_P1_Q7.2", q72_a, q72_b),
        ("2025_P1_Q7.3.2", q732_a, q732_b),
    ):
        for route in (route_a, route_b):
            result = grade_steps(qid, route)
            assert result["awarded_marks"] == result["total_marks"] == 4
        answer_only = grade_steps(qid, ["F=66411.60" if qid.endswith("7.2") else "Final payment=4197.21"])
        assert answer_only["awarded_marks"] == 1
        assert answer_only["total_marks"] == 4

    for route in (q732_a_full_precision, q732_b_full_precision, q732_a_memo_literal):
        result = grade_steps("2025_P1_Q7.3.2", route)
        assert result["awarded_marks"] == result["total_marks"] == 4
