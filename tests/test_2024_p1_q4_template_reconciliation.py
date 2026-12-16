from __future__ import annotations

import json
from fractions import Fraction
from pathlib import Path

from src.tutor.question_loader import load_template_for, load_year_questions, subquestion_info
from src.tutor.step_grader import load_steps


ROOT = Path(__file__).resolve().parents[1]


def test_q4_3_template_is_complete_and_matches_the_existing_source_backed_content():
    template = load_template_for("2024_P1_Q4.3")
    assert template is not None
    subquestion = next(row for row in template["subquestions"] if row["n"] == "4.3")
    assert subquestion["marks"] == 3
    assert subquestion["skill_id"] == "functions.exponential.sketch"
    assert "intercepts with the axes" in subquestion["prompt_template"]
    assert "asymptotes" in subquestion["prompt_template"]

    loaded = {problem.problem_id: problem for problem in load_year_questions(2024, paper="P1")}
    problem = loaded["2024_P1_Q4.3"]
    assert problem.expected_answer == "decreasing; asymptote y=-1; y-intercept (0;0)"
    info = subquestion_info(problem.problem_id)
    assert info is not None
    assert info["skill_id"] == problem.skill_id == subquestion["skill_id"]
    assert info["marks"] == 3

    memo_steps = load_steps(ROOT / "data/processed/memo_step_marks/memo_step_marks_2024_P1.csv")[problem.problem_id]
    assert [(row["memo_line"], row["marks"]) for row in memo_steps] == [
        ("(0;0)", 1),
        ("y=-1", 1),
        ("decreasing", 1),
    ]

    playbook = json.loads((ROOT / "data/processed/tutor/playbooks/2024_P1_Q4.json").read_text(encoding="utf-8"))
    q4_3 = playbook["subquestions"]["4.3"]
    assert q4_3["question_id"] == problem.problem_id
    assert "TO_2024_P1_Q4_3_BASE_DIRECTION" in q4_3["teaching_objective_ids"]
    objective = json.loads(
        (ROOT / "data/processed/tutor/teaching_objectives/TO_2024_P1_Q4_3_BASE_DIRECTION.json").read_text(
            encoding="utf-8"
        )
    )
    assert objective["question_id"] == problem.problem_id
    assert objective["authoring_provenance"] == "educator_authored_hypothetical"

    pool = json.loads(
        (ROOT / "data/processed/tutor/variant_pools/2024_P1_Q4.3_pool.json").read_text(encoding="utf-8")
    )
    assert pool["source"]["question_id"] == "2024_P1_Q4"
    assert pool["source"]["subquestion"] == "4.3"
    assert all(row["skill_id"] == problem.skill_id for row in pool["variants"])


def test_q4_3_original_exponential_intercepts_asymptote_and_direction_recompute():
    a = Fraction(2, 3)
    assert a**2 - 1 == Fraction(-5, 9)
    assert a > 0
    assert a**0 - 1 == 0
    assert (Fraction(2, 3) ** 1) - 1 < 0
    assert (Fraction(2, 3) ** 2) - 1 < (Fraction(2, 3) ** 1) - 1
    assert (Fraction(2, 3) ** 3) - 1 > -1
