from itertools import combinations,product
import hashlib,io
import numpy as np
import pytest
from mm_ie_randomization import _score_p, exact_test, sensitivity, gate, wilson, gen, run_cell, mde, SCENARIOS

def test_exact_test_matches_brute_force_enumeration():
    blocks=[[1,1,0,0],[1,0,0,0]]
    totals=[sum(b) for b in blocks]; actual=[2,1]
    possible=[sum(sum(b[i] for i in c) for b,c in zip(blocks,p)) for p in product(*[list(combinations(range(len(b)),len(b)//2)) for b in blocks])]
    expected=np.mean(np.abs(2*np.array(possible)-sum(totals))>=abs(2*sum(actual)-sum(totals)))
    assert _score_p([4,4],totals,actual)==pytest.approx(expected)

@pytest.mark.parametrize("estimand,allocation,invariance",[("equal_school",True,"verified"),("learner_weighted",False,"verified"),("learner_weighted",True,"unknown"),("learner_weighted",True,"violated")])
def test_preconditions_fail_closed(estimand,allocation,invariance):
    assert exact_test([4],[2],[2],estimand=estimand,allocation_verified=allocation,invariance=invariance)=={"status":"not_assessable","p_value":None}

def test_complete_exact_eligible_and_degenerate():
    v=exact_test([4],[2],[2],estimand="learner_weighted",allocation_verified=True,invariance="verified")
    assert v["p_value"]==pytest.approx(1/3)
    assert _score_p([4,4],[0,0],[0,0])==1
    with pytest.raises(ValueError):_score_p([4],[4],[1])

def test_sensitivity_manual_and_two_estimands():
    # A 1/2 successes, B 2/2; 4 per arm
    c=np.array([[[[2,1],[2,2]]]])
    s=sensitivity([8],c,estimand="learner_weighted")
    np.testing.assert_allclose(s["observed"],[.5]);np.testing.assert_allclose(s["bounds"],[[-.25,.75]])
    # rB=1, rA=.5, d=.25 -> B lower=.875, A upper=.625 => .25,
    # B upper=1, A lower=.375 => .625.
    np.testing.assert_allclose(s["envelopes"][.25],[[.25,.625]])
    c=np.array([[[[2,0],[2,2]],[[4,4],[4,0]]]])
    a=sensitivity([4,8],c,estimand="learner_weighted");b=sensitivity([4,8],c,estimand="equal_school")
    assert a["observed"][0]==pytest.approx(-1/3);assert b["observed"][0]==0

def test_missing_school_arm_not_assessable_but_bounds_retained():
    c=np.array([[[[0,0],[2,1]],[[4,2],[4,2]]]])
    s=sensitivity([4,8],c,estimand="equal_school")
    assert not s["estimable"][0] and np.isnan(s["envelopes"][.25]).all()
    assert np.isfinite(s["bounds"]).all()
    with pytest.raises(ValueError):sensitivity([4,8],c,estimand="implicit")
    with pytest.raises(ValueError):sensitivity([4,8],c.astype(float),estimand="learner_weighted")

def test_gate_reserves_credible():
    kw=dict(estimand="learner_weighted",allocation_verified=True,invariance="verified",assessable=True,p_value=.001,envelope=[.10,.20])
    assert gate(**kw)=="insufficient"
    kw["envelope"]=[-.10,.20];assert gate(**kw)=="fragile"
    kw["invariance"]="violated";kw["p_value"]=None;assert gate(**kw)=="fragile"
    kw["invariance"]="unknown";assert gate(**kw)=="not_assessable"

def test_wilson_and_mde_excludes_invalid():
    lo,hi=wilson(400,500);assert lo<.8<hi and lo>.76
    cells=[]
    for d,k in [(.03,300),(.06,400),(.09,450)]:
        cells.append({"shift":d,"scenarios":{s:{"rejection_rate":k/500,"mc_interval":wilson(k,500)} for s in SCENARIOS[:-1]}})
    m=mde(cells);assert m["MAR"]=={"grid_observed_ge_80":.06,"grid_mc_lower_ge_80":.09}
    assert "MNAR" not in m

def test_paired_reproducible_and_sharp_null():
    sizes,truth,counts=gen("equal8",0.,3)
    assert np.all(truth==0)
    assert np.all(counts["complete"][:,:,:,0]==sizes[None,:,None]//2)
    a=io.BytesIO();b=io.BytesIO()
    z=run_cell("equal8",0.,3,a);zz=run_cell("equal8",0.,3,b)
    assert z==zz and a.getvalue()==b.getvalue()
    assert hashlib.sha256(a.getvalue()).hexdigest()==z["raw_jsonl_sha256"]
    assert z["scenarios"]["MNAR"]["rejection_rate"] is None
    assert all(x["estimates"]["learner_weighted"]["full_bounds"]["contains_realized_complete"]==3 for x in z["scenarios"].values())

def test_no_coercion_of_invalid_counts_or_invalid_gate_values():
    with pytest.raises(ValueError,match="integer counts"):
        _score_p([4],[2.9],[2])
    kw=dict(estimand="learner_weighted",allocation_verified=True,invariance="verified",assessable=True,p_value=float("nan"),envelope=[.1,.2])
    assert gate(**kw)=="not_assessable"
    kw["p_value"]=.01;kw["envelope"]=[.2,.1]
    assert gate(**kw)=="not_assessable"
    kw["envelope"]=[.1,.2];kw["estimand"]="equal_school"
    assert gate(**kw)=="not_assessable"
