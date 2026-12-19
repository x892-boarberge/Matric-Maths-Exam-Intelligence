import pandas as pd
import pytest
from scripts.run_moap_matched import fixture
from src.tutor.moap_matched import calibration_partitions, FEATURES

def test_boundaries_and_frozen_history():
    data=fixture(42)
    a,b="2026-01-07T00:00:00Z","2026-01-09T00:00:00Z"
    train,cal,test,n=calibration_partitions(data,a,b)
    assert len(train)==480 and len(cal)==80 and len(test)==80 and n==320
    assert train.timestamp.max()<pd.Timestamp(a)
    assert cal.timestamp.min()>=pd.Timestamp(a)
    assert cal.timestamp.max()<pd.Timestamp(b)
    assert test.timestamp.min()>=pd.Timestamp(b)
    assert test.prior_count.eq(6).all()
    changed=data.copy()
    mask=(changed.timestamp>=pd.Timestamp(a))&(changed.timestamp<pd.Timestamp(b))
    changed.loc[mask,"correct"]=~changed.loc[mask,"correct"]
    t2,c2,e2,n2=calibration_partitions(changed,a,b)
    pd.testing.assert_frame_equal(train,t2)
    pd.testing.assert_frame_equal(test,e2)
    assert not cal.correct.equals(c2.correct)
    assert n==n2

def test_invalid_boundary():
    with pytest.raises(ValueError):
        calibration_partitions(fixture(42),"2026-01-07T00:00:00Z","2026-01-06T00:00:00Z")
