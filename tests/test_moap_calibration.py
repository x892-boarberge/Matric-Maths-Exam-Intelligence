import pandas as pd
import pytest
from src.tutor.moap_calibration import calibrated_predictions

def events():
    return pd.DataFrame([dict(learner_id=str(i),skill_id="algebra",timestamp=f"2026-01-{j+1:02d}T12:00:00Z",correct=bool((i+j)%3),origin="synthetic",independent=True) for i in range(12) for j in range(12)])

def test_three_windows():
    result=calibrated_predictions(events(),"2026-01-05T00:00:00Z","2026-01-09T00:00:00Z")
    assert result["train_n"]==result["calibration_n"]==result["test_n"]==48
    p=result["predictions"]
    assert p.probability_correct.between(0,1).all()
    assert ((p.risk+p.probability_correct-1).abs()<1e-12).all()

def test_invalid_cutoffs():
    with pytest.raises(ValueError):
        calibrated_predictions(events(),"2026-01-09T00:00:00Z","2026-01-05T00:00:00Z")
