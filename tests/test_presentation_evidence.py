import pytest
from src.tutor.presentation_evidence import assess_probability, assess_money_precision, Status

@pytest.mark.parametrize("answer,expected", [
    ("1.2", Status.TRIGGERED), ("P(A)=2", Status.TRIGGERED),
    ("101%", Status.TRIGGERED), ("5/4", Status.TRIGGERED),
    ("1", Status.NOT_TRIGGERED), ("0.25", Status.NOT_TRIGGERED),
    ("100%", Status.NOT_TRIGGERED), ("1/4", Status.NOT_TRIGGERED),
    ("1/0", Status.NOT_ASSESSABLE), ("2 + 3", Status.NOT_ASSESSABLE),
])
def test_probability(answer, expected):
    assert assess_probability(answer, is_probability=True).status == expected

def test_probability_context():
    assert assess_probability("2").status == Status.NOT_ASSESSABLE

@pytest.mark.parametrize("answer,expected", [
    ("R 12.00", Status.NOT_TRIGGERED), ("12.34", Status.NOT_TRIGGERED),
    ("R12", Status.TRIGGERED), ("12.3", Status.TRIGGERED),
    ("12.345", Status.TRIGGERED), ("R x", Status.NOT_ASSESSABLE),
])
def test_money(answer, expected):
    assert assess_money_precision(answer, requires_two_decimals=True).status == expected

def test_money_context():
    assert assess_money_precision("12").status == Status.NOT_ASSESSABLE
