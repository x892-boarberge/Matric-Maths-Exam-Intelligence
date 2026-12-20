import io,hashlib
import numpy as np
import pytest
from mm_ie_dr import logistic_fit,crossfit,generate,block_values,combine,diagnostics,sensitivity,gate,one,run_cell,TARGETS

def test_fit_nonempty_and_finite():
    X=np.column_stack((np.ones(6),np.arange(6)))
    b=logistic_fit(X,[0,0,1,0,1,1])
    assert np.isfinite(b).all() and b[1]>0
    assert logistic_fit(X[:0],[]) is None

def test_crossfit_no_heldout_outcome_or_response_leakage():
    sizes,school,folds,X,x,truth,measured,expo,s=generate("balanced12","larger",2026192000)
    p,y,r=s["MAR"]
    a=crossfit(X,school,folds,x,r,y)
    held=folds[school]==0;y2=y.copy();r2=r.copy();y2[held]=~y2[held];r2[held]=~r2[held]
    b=crossfit(X,school,folds,x,r2,y2)
    for name in ("p","m"):
        for spec in ("rich","lean"):np.testing.assert_allclose(a[name][spec][:,held],b[name][spec][:,held],equal_nan=True)

def test_hand_augmented_estimate_and_variance():
    sizes=np.array([4,4]);x=np.array([0,0,1,1]*2,bool)
    y=np.array([1,0,1,1,0,0,1,0],bool);r=np.ones(8,bool)
    p=np.ones((2,8));m=np.array([[.2]*8,[.5]*8])
    v,var=block_values(sizes,x,y,r,p,m)
    # constant m cancels for complete balanced assignments
    np.testing.assert_allclose(v,[.5,.5]);np.testing.assert_allclose(var,[.25,.25])
    out=combine(sizes,v,var,True);assert out[0,0]==pytest.approx(.5);assert out[0,2]-out[0,0]==pytest.approx(1.95996398454*np.sqrt(.125))

def test_ipw_and_aipw_correct_hand_missing():
    sizes=np.array([4]);x=np.array([0,0,1,1],bool)
    y=np.array([1,1,1,1],bool);r=np.array([1,0,1,0],bool)
    p=np.full((2,4),.5);m=np.array([[.2]*4,[.8]*4])
    v,var=block_values(sizes,x,y,r,p,m)
    assert v[0]==pytest.approx(0.)
    v,_=block_values(sizes,x,y,r,p,None);assert v[0]==pytest.approx(0.)

def test_equal_school_and_learner_weighting_separate():
    sizes=np.array([4,12]);a=combine(sizes,np.array([1.,-1.]),np.ones(2))
    assert a[0,0]==pytest.approx(-.5) and a[1,0]==0.

def test_sensitivity_incomplete_school_arm():
    sizes=np.array([4,4]);x=np.array([0,0,1,1]*2,bool);r=np.array([0,0,1,1,1,1,1,1],bool);y=x.copy()
    s=sensitivity(sizes,x,r,y)
    assert np.isfinite(s[0]).all() and np.isnan(s[1,0]).all() and np.isfinite(s[1,1]).all()

def test_overlap_metrics_and_candidate_no_credible():
    x=np.array([0,0,1,1],bool);r=np.ones(4,bool);p=np.full((2,4),.01)
    d=diagnostics(x,r,p,np.full(4,.01));assert d["clipped"]==1 and d["ess_ratios"]==[1,1]
    kw=dict(estimand=TARGETS[0],assignment_verified=True,measurement_verified=True,no_interference=True,observation="supported",
            interval=[.10,.20],sensitivity_range=[.09,.21],diag=dict(clipped=0.,ess_ratios=[.8,.8],measured=[40,40]))
    assert gate(**kw)==("insufficient","candidate_only_pending_review",True)
    kw["sensitivity_range"]=[.04,.21];assert gate(**kw)==("fragile","sensitivity_below_threshold",False)
    kw["interval"]=[.05,.12];assert gate(**kw)[0]=="insufficient"
    kw["observation"]="violated";assert gate(**kw)[0]=="fragile"
    kw["measurement_verified"]=False;assert gate(**kw)[0]=="not_assessable"
    kw["measurement_verified"]=True;kw["no_interference"]=False;assert gate(**kw)[0]=="not_assessable"
    kw["no_interference"]=True;kw["observation"]="unknown";assert gate(**kw)[0]=="not_assessable"

def test_invalid_ranges_and_low_ess_block_candidate():
    kw=dict(estimand=TARGETS[1],assignment_verified=True,measurement_verified=True,no_interference=True,observation="supported",
            interval=[.10,.20],sensitivity_range=[.09,.21],diag=dict(clipped=.051,ess_ratios=[.9,.9],measured=[40,40]))
    assert gate(**kw)==("fragile","overlap_or_count",False)
    kw["interval"]=[.2,.1];assert gate(**kw)[0]=="not_assessable"

def test_null_assignment_and_spillover_measurement_refusal():
    sizes,school,folds,X,x,truth,mt,expo,s=generate("dominant6","null",2026200000)
    np.testing.assert_array_equal(truth,[0.,0.])
    for j in range(len(sizes)):assert x[school==j].sum()==sizes[j]//2
    a=one("dominant6","null",2026200000)
    for key in ("mismeasurement","spillover"):assert all(g[0]=="not_assessable" for g in a["scenarios"][key]["gates"])
    assert all(not g[2] for g in a["scenarios"]["MNAR"]["gates"])

def test_reproduction_and_spillover_no_coverage_claim():
    a=io.BytesIO();b=io.BytesIO()
    r=run_cell("balanced12","null",2,a);s=run_cell("balanced12","null",2,b)
    assert r==s and a.getvalue()==b.getvalue()
    assert r["raw_sha256"]==hashlib.sha256(a.getvalue()).hexdigest()
    assert "coverage_all" not in r["scenarios"]["spillover"]["metrics"][TARGETS[0]]["aipw_rich_rich"]["z"]
