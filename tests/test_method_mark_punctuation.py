import pytest
from src.tutor.step_grader import _line_matches
@pytest.mark.parametrize("form,line,expected", [
("OR=WS/2", "midpoint theorem gives OR=WS/2.", True),
("OR:WS=1:2", "Therefore OR:WS=1:2.", True),
("x=3", "x=3.", True),
("x=3", "x=3.5", False),
("x=3", "x=30", False),
("x=3", "not x=3.", False),
("x=3", "x=3.0", False),
])
def test_punctuation(form,line,expected):
    assert _line_matches(line,[form],mode="keyword") is expected
