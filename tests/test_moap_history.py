import pytest
from src.tutor.moap_history import adapt_assessments

def record():
    return dict(event_id="e1",learner_id="l1",skill_id="algebra",
        timestamp="2026-01-01T12:00:00Z",origin="synthetic",
        purpose="independent_reassessment",assisted=False,
        previously_exposed=False,mathematically_verified=True,passed=True)

def test_valid():
    assert adapt_assessments([record()]).correct.tolist()==[True]

@pytest.mark.parametrize("field,value",[("assisted",True),("previously_exposed",True),
    ("mathematically_verified",False),("origin","real_learner"),("passed",1)])
def test_invalid(field,value):
    r=record()
    r[field]=value
    with pytest.raises(ValueError):
        adapt_assessments([r])

def test_duplicate():
    with pytest.raises(ValueError):
        adapt_assessments([record(),record()])
