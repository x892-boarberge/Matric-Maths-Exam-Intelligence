import numpy as np
import pytest
from src.tutor.missingness_validation import stratified_estimate,compare_missingness

def test_exact_adjustment():
    r=stratified_estimate([10,10,30,30],[0,0,1,1],[True,False,True,True])
    assert r["adjusted_mean"]==20
    assert r["observed_mean"]==pytest.approx(70/3)

def test_unsupported_stratum():
    assert stratified_estimate([10,30],[0,1],[True,False])["adjusted_mean"] is None

def test_outcome_associated_mar():
    r=compare_missingness(range(40),"MAR")
    assert abs(r["metrics"]["adjusted_mean"]["bias"])<abs(r["metrics"]["observed_mean"]["bias"])
    assert r["population_claim_authorized"] is False

def test_missing_values_not_used():
    r=stratified_estimate([10,np.nan,30],[0,0,1],[True,False,True])
    assert r["adjusted_mean"]==pytest.approx(50/3)
