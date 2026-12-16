from src.tutor.math_grader import MatchKind, grade
from src.tutor.question_loader import load_year_questions
from src.tutor.step_grader import grade_steps, load_steps


def test_q1_2_loaded_official_answer_accepts_equivalent_coordinate_forms():
    question = next(
        item for item in load_year_questions(2024, paper="P1")
        if item.problem_id == "2024_P1_Q1.2"
    )
    expected = question.expected_answer

    # This deliberately uses the answer string loaded from the source index,
    # including its whitespace-only x/y separators, rather than a normalized fixture.
    assert expected == "x = 7/2 y = -4 or x = 1 y = 1"
    supported = (
        "x=7/2 y=-4 or x=1 y=1",
        "x=1,y=1 or x=7/2,y=-4",
        "x=3.5 y=-4 or x=1 y=1",
        "(7/2,-4) or (1,1)",
        "(1;1) and (3.5;-4)",
        r"x=\frac{7}{2} y=-4 or x=1 y=1",
    )
    for answer in supported:
        result = grade(answer, expected)
        assert result.kind is MatchKind.MATCH, (answer, expected, result)


def test_q1_2_loaded_official_answer_rejects_incomplete_or_invalid_pairs():
    question = next(
        item for item in load_year_questions(2024, paper="P1")
        if item.problem_id == "2024_P1_Q1.2"
    )
    unsupported = (
        "x=7/2 y=-4",  # missing the second ordered pair
        "(1,1) or (-4,7/2)",  # coordinate axes have been interchanged
        "x=7/2 y=4 or x=1 y=1",  # wrong coordinate
        "x=7/2 y=-4 or x=1 y=1 or x=3 y=2",  # unsupported extra pair
        "x=7/0 y=-4 or x=1 y=1",  # invalid denominator
    )
    for answer in unsupported:
        result = grade(answer, question.expected_answer)
        assert result.kind is not MatchKind.MATCH, (answer, result)


def test_q1_2_source_official_methods_load_and_are_capped_at_five_marks():
    question_id = "2024_P1_Q1.2"
    loaded = load_steps(question_id=question_id)[question_id]
    groups = {group: [step for step in loaded if step["method_group"] == group]
              for group in {step["method_group"] for step in loaded}}
    assert set(groups) == {"A", "B"}
    assert {group: sum(step["marks"] for step in rows) for group, rows in groups.items()} == {"A": 5, "B": 5}

    route_a = [
        "y=3-2x",
        "(3-2x)^2+(3-2x)x=2",
        "2x^2-9x+7=0",
        "x=7/2 or x=1",
        "y=-4 or y=1",
    ]
    route_b = [
        "x=(3-y)/2",
        "y^2+y(3-y)/2=2",
        "y^2+3y-4=0",
        "y=-4 or y=1",
        "x=7/2 or x=1",
    ]
    for route in (route_a, route_b, route_a + route_b):
        result = grade_steps(question_id, route)
        assert result["total_marks"] == 5
        assert result["awarded_marks"] == 5
