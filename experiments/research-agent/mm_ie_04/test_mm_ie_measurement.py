import hashlib

import numpy as np
import pytest

from mm_ie_measurement import (
    Z, abstention_bounds, audit_estimates, block_stats, cohort, group_map,
    interval, one, run_cell,
)


def test_block_balance_and_sharp_null():
    n,b,a,y,truth=cohort([8,12,32,144],0,np.random.default_rng(1))
    assert truth==0
    np.testing.assert_array_equal(np.bincount(b,weights=a),n/2)
    assert len(y)==196


def test_invalid_block_sizes():
    with pytest.raises(ValueError):
        cohort([6],0,np.random.default_rng(1))


def test_hand_binary_variance_and_perfect_measurement():
    n=np.array([8,8])
    b=np.repeat([0,1],8)
    a=np.tile([0,0,0,0,1,1,1,1],2)
    y=np.array([1,0,0,0,1,1,1,0]*2)
    q,v=block_stats(n,b,a,y)
    np.testing.assert_allclose(q,[[.25,.75]]*2)
    np.testing.assert_allclose(v,[[.0625,.0625]]*2)
    out=interval(n,q,v,np.ones((1,2)),np.zeros((1,2)),group_map("pooled"))
    assert out[0]==pytest.approx(.5)
    assert out[2]-out[0]==pytest.approx(Z*.25)


def test_differential_correction_recovers_same_prevalence():
    n=np.array([20,20])
    rates=np.array([[.85,.95],[.95,.75]])
    p=.4
    q=np.tile(p*rates.sum(axis=1)-p+1-rates[:,1],(2,1))
    naive=interval(n,q,np.zeros_like(q),np.ones((1,2)),np.zeros((1,2)),group_map("pooled"))
    corrected=interval(n,q,np.zeros_like(q),rates,np.zeros_like(rates),group_map("arm"))
    assert naive[0]==pytest.approx(.16)
    assert corrected[0]==pytest.approx(0)


def test_pooled_audit_denominators():
    c=np.array([[[9,8],[7,6]],[[5,4],[3,2]]])
    r,v=audit_estimates(c,10,group_map("pooled"))
    np.testing.assert_allclose(r,[[.6,.5]])
    np.testing.assert_allclose(v,[[.24/40,.25/40]])


def test_weak_discrimination_refused():
    q=np.full((2,2),.5)
    assert interval(np.array([10,10]),q,q*0,np.array([[.55,.55]]),np.zeros((1,2)),group_map("pooled")) is None
    assert interval(np.array([10,10]),q,q*0,np.array([[.7,.7]]),np.full((1,2),.02),group_map("pooled")) is None


def test_shared_audit_gradient_cancels_for_equal_rates():
    q=np.full((2,2),.5)
    out=interval(np.array([10,10]),q,q*0,np.array([[.9,.9]]),np.full((1,2),.001),group_map("pooled"))
    assert out[:3]==pytest.approx([0,0,0])
    ar=np.full((2,2),.9)
    separate=interval(np.array([10,10]),q,q*0,ar,np.full((2,2),.001),group_map("arm"))
    assert separate[2]>0


def test_independent_audit_variance_matches_hand_derivatives():
    n=np.array([10,10]);q=np.tile([.3,.7],(2,1));r=np.full((2,2),.9)
    out=interval(n,q,q*0,r,np.full((2,2),.001),group_map("arm"))
    expected_var=.001*((.25/.8)**2+(.75/.8)**2+(.75/.8)**2+(.25/.8)**2)
    assert out[2]-out[0]==pytest.approx(Z*np.sqrt(expected_var))


def test_out_of_range_flag_no_clipping():
    q=np.tile([0.,1.],(2,1))
    out=interval(np.array([10,10]),q,q*0,np.array([[.9,.9]]),np.zeros((1,2)),group_map("pooled"))
    assert out[0]>1 and out[3]


def test_abstention_is_unknown_not_negative():
    n=np.array([8]);b=np.zeros(8,int);a=np.repeat([0,1],4)
    y=np.array([1,1,0,0,1,0,1,0],bool)
    known=np.array([1,0,1,0,1,1,1,0],bool)
    o=abstention_bounds(n,b,a,y,known)
    assert o["observed_only"]==pytest.approx(2/3-1/2)
    assert o["bounds"]==pytest.approx([-.25,.50])
    assert o["assessability"]==[.5,.75]
    known[:4]=False
    assert abstention_bounds(n,b,a,y,known)["observed_only"] is None


def test_no_interval_when_abstention_and_transport_is_diagnostic():
    row=one([24]*12,0,np.random.default_rng(6))
    assert "bounds" in row["scenarios"]["abstention"]
    assert "naive" not in row["scenarios"]["abstention"]
    assert row["scenarios"]["transport_shift"]["oracle"] is not None


def test_repeatable_and_refusal_denominator():
    a,raw=run_cell("unequal4",0,4,11)
    b,raw2=run_cell("unequal4",0,4,11)
    assert a==b and raw==raw2
    assert a["raw_sha256"]==hashlib.sha256(raw).hexdigest()
    w=a["scenarios"]["weak"]["cell50"]
    assert w["returned"]+w["refused"]==4
    assert w["coverage_all"]<=w.get("coverage_returned",1)
