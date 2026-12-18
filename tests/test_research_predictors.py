import pytest
from src.tutor.research_predictors import eligible_predictors

def test_temporal_contract():
    record=dict(origin="synthetic",outcome_timestamp="2026-02-01T00:00:00+00:00",
                predictors={"prior":dict(value=40,available_at="2026-01-01T00:00:00+00:00",source_id="fixture")})
    assert eligible_predictors(record,["prior"])==[40]
    assert eligible_predictors(record,["missing"]) is None
    record["predictors"]["prior"]["available_at"]=record["outcome_timestamp"]
    with pytest.raises(ValueError,match="leakage"):
        eligible_predictors(record,["prior"])
