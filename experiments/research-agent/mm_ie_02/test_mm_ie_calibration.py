import hashlib
import io
import numpy as np
import pytest
from mm_ie_calibration import (DESIGNS, SCENARIOS, METHODS, generate, estimators, metrics, seeds, run_cell)

@pytest.mark.parametrize("design", list(DESIGNS))
def test_fixed_allocation_each_school_and_null(design):
    sizes,a,b,x,masks,p,q=generate(design,"sharp_null",3)
    np.testing.assert_array_equal(a,b)
    assert masks["complete"].all()
    starts=np.r_[0,np.cumsum(sizes)]
    for j,sz in enumerate(sizes):
        assert np.all(x[:,starts[j]:starts[j+1]].sum(1)==sz//2)
    assert np.all((p>=.08)&(p<=.97)) and np.all((q>=.08)&(q<=.97))
    assert len(set(seeds(design,"sharp_null",3))&set(seeds(design,"heterogeneous_alternative",3)))==0

def test_complete_point_matches_realized_pooled_and_bound_degenerates():
    sizes,a,b,x,masks,p,q=generate("few4","heterogeneous_alternative",10)
    y=np.where(x,b,a); full=masks["complete"]
    ans,c,bounds=estimators(sizes,x,y,full,np.ones_like(p))
    expected=((y&x).sum(1)-(y&~x).sum(1))/(sum(sizes)//2)
    for k in METHODS[:-1]: np.testing.assert_allclose(ans[k][:,0],expected,atol=1e-13)
    np.testing.assert_allclose(bounds,np.column_stack([expected,expected]),atol=1e-13)
    assert np.all((ans["weighted_neyman_t"][:,2]-ans["weighted_neyman_t"][:,1]) >= (ans["weighted_neyman_z"][:,2]-ans["weighted_neyman_z"][:,1]))

def test_weighted_neyman_hand_calculation_with_missing_response():
    # each school has 2 per arm; outcomes transformed by p=.5, missing=0
    sizes=[4,4]
    x=np.array([[0,0,1,1,0,0,1,1]],bool)
    y=np.array([[1,1,1,0,0,1,1,1]],bool)
    obs=np.array([[1,0,1,1,1,1,1,0]],bool)
    p=np.full((1,8),.5)
    ans,counts,bounds=estimators(sizes,x,y,obs,p)
    # all four arm transformed samples are [2,0] or [0,2]: equal means,
    # each unbiased sample variance 2 and each school variance 2, weighted total 1.
    v=ans["weighted_neyman_z"][0]
    assert v[0]==pytest.approx(0)
    assert v[2]==pytest.approx(1.959963984540054)
    np.testing.assert_array_equal(counts,[[3,3,2,2]])
    np.testing.assert_allclose(bounds,[[-.25,.25]])

def test_equal_school_is_distinct_estimand():
    sizes=[4,8]; x=np.array([[0,0,1,1,0,0,0,0,1,1,1,1]],bool)
    y=np.array([[0,0,1,1,1,1,1,1,0,0,0,0]],bool)
    ans,_,_=estimators(sizes,x,y,np.ones_like(x),np.ones(x.shape))
    assert ans["weighted_neyman_z"][0,0]==pytest.approx(-1/3)
    assert ans["observed_school_equal_t"][0,0]==pytest.approx(0)

def test_no_measurements_not_false_precision():
    sizes=[4,4]; x=np.array([[0,0,1,1]*2],bool)
    ans,_,bounds=estimators(sizes,x,x,np.zeros_like(x),np.full(x.shape,.7))
    for v in ans.values(): assert np.isnan(v[:,1:]).all()
    np.testing.assert_array_equal(bounds,[[-1.,1.]])

def test_bad_probabilities_and_bad_balance_rejected():
    x=np.array([[0,0,1,1]*2],bool)
    p=np.ones(x.shape); p[0,0]=0
    with pytest.raises(ValueError): estimators([4,4],x,x,x,p)
    with pytest.raises(ValueError,match="balanced"): estimators([4,4],~np.zeros_like(x),x,x,np.ones(x.shape))

def test_metric_denominator_and_coverage():
    v=np.array([[0,-.1,.1],[.3,.1,.5],[.1,np.nan,np.nan]])
    m=metrics(v,np.zeros(3))
    assert m["coverage_all"]==1/3 and m["coverage_estimable"]==1/2
    assert m["rejection_all"]==1/3 and m["intervals_estimable"]==2
    assert not m["descriptive_screen"]

def test_raw_hash_reproducible_and_all_scenarios_paired():
    a=io.BytesIO(); b=io.BytesIO()
    z=run_cell("few4","heterogeneous_alternative",6,a)
    zz=run_cell("few4","heterogeneous_alternative",6,b)
    assert z==zz and a.getvalue()==b.getvalue()
    assert z["raw_jsonl_sha256"]==hashlib.sha256(a.getvalue()).hexdigest()
    assert all(s["bounds_contain_complete"]==6 for s in z["scenarios"].values())
    assert all(s["methods"][k]["attempted"]==6 for s in z["scenarios"].values() for k in METHODS)
