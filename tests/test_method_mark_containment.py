import pytest
from src.tutor.step_grader import grade_steps_inline

@pytest.mark.parametrize("form,line,mode,expected", [
    ("angles in the same segment", "not angles in the same segment", "keyword", 0),
    ("opposite angles are supplementary", "opposite angles are supplementary is incorrect", "keyword", 0),
    ("AB parallel CD", "AB parallel CD and AB not parallel CD", "exact", 0),
    ("x=3", "x=30", "keyword", 0),
    ("x=3", "x=3.5", "keyword", 0),
    ("x=3", "not x=3", "keyword", 0),
    ("x=3", "x=300", "keyword", 0),
    ("x=3", "x=3 is wrong", "keyword", 0),
    ("x=3", "x=3 is false", "keyword", 0),
    ("x=3", "x=3", "keyword", 1),
    ("x=3", "x = 3", "keyword", 1),
    ("x=3", "therefore x=3", "keyword", 1),
    ("x=3", "x=3", "exact", 1),
    ("angles in the same segment", "angles in the same segment", "keyword", 1),
    ("angles in the same segment", "angle ABC = angle ADC because angles in the same segment", "keyword", 1),
    ("not independent", "not independent", "exact", 1),
    ("not independent", "not independent", "keyword", 1),
    ("not parallel", "not parallel", "keyword", 1),
    ("false", "false", "exact", 1),
])
def test_containment(form,line,mode,expected):
    steps=[dict(index=1,desc="Synthetic criterion",marks=1,forms=[form],match_mode=mode,is_final=False,method_group="A")]
    assert grade_steps_inline(steps,[line])["awarded_marks"]==expected
