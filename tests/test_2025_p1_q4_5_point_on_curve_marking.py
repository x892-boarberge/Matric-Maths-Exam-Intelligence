from __future__ import annotations

from src.tutor.step_grader import grade_steps


QUESTION_ID = "2025_P1_Q4.5"


def _grade(point: str):
    return grade_steps(
        QUESTION_ID,
        [
            "decreasing exponential; horizontal asymptote y=0",
            "y-intercept (0;1)",
            point,
        ],
    )


def test_any_exact_or_rounded_point_on_the_inverse_curve_gets_the_point_mark():
    for point in (
        "point (-1;3)",
        "point (1;1/3)",
        "point (-2;9)",
        "point (2;1/9)",
        "point (0.5;0.577)",
        "point (-1, 3)",
        r"point \left(1;\frac{1}{3}\right)",
        "wrong point (1;1/3), actually use (-1;3)",
    ):
        result = _grade(point)
        assert (result["awarded_marks"], result["total_marks"]) == (3, 3), (point, result)


def test_wrong_nonpositive_near_intercept_or_negated_points_do_not_get_the_other_point_mark():
    for point in (
        "point (1;1/2)",
        "point (0;1)",
        "point (0;0.9991)",
        "point (19;0)",
        "point (19;-1/10000000000)",
        "not the point (1;1/3)",
        "point (1;1/3) is not on this graph",
        "no coordinate evidence",
    ):
        result = _grade(point)
        assert (result["awarded_marks"], result["total_marks"]) == (2, 3), (point, result)


def test_one_point_row_awards_at_most_one_mark_even_with_multiple_valid_points():
    result = _grade("points (-1;3) and (1;1/3)")
    assert (result["awarded_marks"], result["total_marks"]) == (3, 3)
