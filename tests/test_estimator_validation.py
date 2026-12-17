import pytest
from src.tutor.estimator_validation import summarize,TRUTH

def test_exact_and_missing():
    rows=[dict(seed=1,estimates=TRUTH,intervals={k:[v-1,v+1] for k,v in TRUTH.items()}),
          dict(seed=2,estimates=None,intervals=None)]
    result=summarize(rows)
    for v in result["components"].values():
        assert v["bias"]==v["rmse"]==0
        assert v["mean_width"]==2
        assert v["conditional_coverage"]==1
        assert v["unconditional_coverage"]==.5
        assert v["coverage_wilson95"][0]<.5<v["coverage_wilson95"][1]
    assert result["population_claim_authorized"] is False

def test_duplicate_seed_rejected():
    with pytest.raises(ValueError):summarize([{"seed":1},{"seed":1}])

def test_bias_rmse():
    result=summarize([dict(seed=1,estimates={k:v+2 for k,v in TRUTH.items()},intervals=None),
                      dict(seed=2,estimates={k:v-4 for k,v in TRUTH.items()},intervals=None)])
    for v in result["components"].values():
        assert v["bias"]==-1
        assert v["rmse"]==pytest.approx(10**.5)
        assert v["conditional_coverage"] is None
