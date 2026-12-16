from src.tutor.math_grader import MatchKind, grade


OFFICIAL_Q1_2_ANSWER = "x=7/2,y=-4 or x=1,y=1"


def test_coordinate_matcher_accepts_fractional_pairs_and_reordered_solutions():
    answers = (
        "x=7/2,y=-4 or x=1,y=1",
        "x=1,y=1 or x=7/2,y=-4",
        "(7/2,-4) or (1,1)",
        "(1;1) or (3.5;-4)",
        r"x=\frac{7}{2},y=-4 or x=1,y=1",
    )
    for answer in answers:
        result = grade(answer, OFFICIAL_Q1_2_ANSWER)
        assert result.kind is MatchKind.MATCH, (answer, result)


def test_coordinate_matcher_does_not_accept_a_wrong_fractional_coordinate():
    result = grade("x=1,y=1 or x=7/2,y=4", OFFICIAL_Q1_2_ANSWER)
    assert result.kind is not MatchKind.MATCH


def test_coordinate_matcher_requires_the_complete_ordered_coordinate_pairs():
    unsupported = (
        "(1,1) or (-4,7/2)",  # x and y have been interchanged in the fractional point
        "x=7/2,y=-4",  # one of the two required solutions is missing
        "x=7/2,y=-4 or x=1,y=1 or x=3,y=2",  # extra unsupported solution
        "x=7/0,y=-4 or x=1,y=1",  # invalid denominator
        "x=7//2,y=-4 or x=1,y=1",  # malformed fraction
    )
    for answer in unsupported:
        result = grade(answer, OFFICIAL_Q1_2_ANSWER)
        assert result.kind is not MatchKind.MATCH, (answer, result)
