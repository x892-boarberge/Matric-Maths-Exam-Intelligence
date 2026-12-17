import numpy as np
import pytest
from src.tutor.participation_inference import adjusted_outcomes

def test_exact_weighted_control():
    r=adjusted_outcomes([10,np.nan,30,30],[True,False,True,True],[.5,.5,1,1],[10,10,30,30])
    assert r["ipw"]==r["aipw"]==20
    assert r["identification_bounds"]==[17.5,42.5]
    assert r["effective_sample_size"]==pytest.approx(16/6)
    assert r["population_claim_authorized"] is False

def test_sensitivity_and_no_observations():
    r=adjusted_outcomes([np.nan],[False],[.5],[90],shifts=[-100,0,100])
    assert r["ipw"] is None and r["aipw"] is None
    assert [v["mean"] for v in r["sensitivity"]]==[0,90,100]

def test_zero_propensity_rejected():
    with pytest.raises(ValueError):
        adjusted_outcomes([10],[True],[0],[10])

def test_correct_propensity_wrong_prediction():
    r=adjusted_outcomes([10,np.nan,30,30],[True,False,True,True],[.5,.5,1,1],[0,0,0,0])
    assert r["aipw"]==20
