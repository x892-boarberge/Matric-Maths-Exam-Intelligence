import pandas as pd
import pytest
from src.tutor.knowledge_baseline import history_features,evaluate_baseline

def fixture():
    return pd.DataFrame([dict(learner_id=str(i),skill_id="algebra",
        timestamp=f"2026-01-{j+1:02d}T12:00:00Z",correct=bool((i+j)%3),
        origin="synthetic",independent=True) for i in range(12) for j in range(10)])

def test_prior_only():
    data=history_features(fixture())
    assert (data[data.prior_count==0].prior_correct==0).all()
    for _,g in data.groupby("learner_id"):
        assert g.prior_correct.tolist()==(g.correct.cumsum()-g.correct.astype(int)).tolist()
    result=evaluate_baseline(fixture(),"2026-01-07T00:00:00Z")
    assert result["train_n"]==72 and result["test_n"]==48
    assert 0<=result["brier"]<=1
    assert not result["mastery_decision_authorized"]

def test_reject_non_synthetic_and_ties():
    data=fixture()
    data.loc[0,"origin"]="real_learner"
    with pytest.raises(ValueError):
        history_features(data)
    data=fixture()
    with pytest.raises(ValueError):
        history_features(pd.concat([data,data.iloc[:1]]))
