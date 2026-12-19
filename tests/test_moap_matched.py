import pandas as pd
import pytest
from src.tutor.moap_matched import partitions

def test_matched_first_future_only():
    rows=[]
    for u in range(8):
        for t in range(4):
            rows.append(dict(learner_id=str(u),item_id=str((u+t)%8),skill_id="s",timestamp=f"2026-01-0{t+1}T00:00:00Z",correct=bool((u+t)%2),origin="synthetic",independent=True))
    data=pd.DataFrame(rows)
    train,test,n=partitions(data,"2026-01-03T00:00:00Z")
    assert len(train)==16 and len(test)==8 and n==16
    assert test.prior_count.eq(2).all()
    with pytest.raises(ValueError):
        partitions(pd.concat([data,data.iloc[:1]]),"2026-01-03T00:00:00Z")
