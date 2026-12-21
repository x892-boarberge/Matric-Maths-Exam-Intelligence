import numpy as np
import pytest

from study import COLUMNS, TRUTH, generate, fit_one, summarize, select, selection_audit
from src.tutor.hierarchical_regression import HierarchicalREML

def small():
    return generate(2026122202, provinces=4, min_learners=3, max_learners=6)

def model_from(data, mode="fixed", scale=1., order=None):
    paths, x, y = data
    model = HierarchicalREML(COLUMNS, province_effect=mode)
    for i in range(len(y)) if order is None else order:
        model.add(paths[i], x[i] * np.array([scale, 1, 1]), y[i])
    return model

@pytest.mark.parametrize("mode", ["fixed", "random"])
def test_dense_full_fit(mode):
    data = small()
    paths, x, y = data
    model = model_from(data, mode)
    fit = model.fit()
    assert fit["status"] == "conditional_reml_fit"
    provinces = sorted({p[0] for p in paths})
    X = np.c_[np.ones(len(y)), x]
    if mode == "fixed":
        X = np.c_[X, *[np.array([p[0] == u for p in paths], dtype=float) for u in provinces[1:]]]
    v = fit["variance_components"]
    V = np.eye(len(y)) * v["residual"]
    for depth, label in enumerate(("province", "district", "school", "classroom"), 1):
        if label in v:
            V += v[label] * np.array([[a[:depth] == b[:depth] for b in paths] for a in paths])
    Vinv_X = np.linalg.solve(V, X)
    info = X.T @ Vinv_X
    beta = np.linalg.solve(info, X.T @ np.linalg.solve(V,y))
    se = np.sqrt(np.diag(np.linalg.inv(info)))
    names = ["intercept", *COLUMNS] + (["province:"+p for p in provinces[1:]] if mode=="fixed" else [])
    np.testing.assert_allclose([fit["coefficients"][name]["estimate"] for name in names], beta, atol=1e-6, rtol=1e-6)
    np.testing.assert_allclose([fit["coefficients"][name]["standard_error"] for name in names], se, atol=1e-6, rtol=1e-6)
    e = y - X@beta
    ll = -.5*(np.linalg.slogdet(V)[1]+np.linalg.slogdet(info)[1]+e@np.linalg.solve(V,e)+(len(y)-len(beta))*np.log(2*np.pi))
    assert fit["restricted_log_likelihood"] == pytest.approx(ll,abs=1e-6,rel=1e-6)

def test_reproducible_and_unbalanced():
    a=small(); b=small()
    assert a[0]==b[0]
    np.testing.assert_array_equal(a[1],b[1])
    np.testing.assert_array_equal(a[2],b[2])
    counts = selection_audit(a[0],a[2],np.ones(len(a[2]),bool))
    assert counts["classroom_min_observed"] < counts["classroom_max_observed"]
    assert counts["included"] == len(a[2])

@pytest.mark.parametrize("kind",["identical","near","insufficient"])
def test_fail_closed_design(kind):
    paths,x,y=small()
    x=x.copy()
    if kind=="identical":
        x[:,1]=x[:,0]
    elif kind=="near":
        x[:,1]=x[:,0]+1e-7*x[:,1]
    else:
        paths=[("p",*p[1:]) for p in paths]
    with pytest.raises(ValueError,match="Rank deficient|Ill-conditioned|Insufficient"):
        model_from((paths,x,y)).fit()

def test_scale_and_order_invariance():
    data=small()
    a=model_from(data).fit()
    b=model_from(data,scale=100.,order=np.random.default_rng(1).permutation(len(data[2]))).fit()
    assert a["status"]==b["status"]=="conditional_reml_fit"
    for k in COLUMNS:
        factor=100 if k=="prior" else 1
        assert a["coefficients"][k]["estimate"] == pytest.approx(b["coefficients"][k]["estimate"]*factor,abs=1e-4)
        np.testing.assert_allclose(a["coefficients"][k]["interval95"],np.array(b["coefficients"][k]["interval95"])*factor,atol=1e-4,rtol=1e-4)

def test_missingness_counts_and_no_claims():
    data=small()
    for kind in ("MCAR","MAR","MNAR"):
        mask=select(42,kind,data[1],data[2])
        assert np.array_equal(mask,select(42,kind,data[1],data[2]))
        assert 0 < mask.sum() < len(mask)
        a=selection_audit(data[0],data[2],mask)
        assert a["included"]==mask.sum()
        assert sum(v["included"] for v in a["province_counts"].values())==mask.sum()
    r=fit_one(42,"complete","fixed",data)
    assert r["fit"]["status"]=="conditional_reml_fit"
    fail=dict(r,seed=43,fit={"status":"not_converged"})
    s=summarize([r,fail])
    assert s["attempted"]==2 and s["accepted"]==1
    assert s["status_counts"]["not_converged"]==1
    assert not s["population_claim_authorized"] and not s["causal_effect_authorized"]
    for k in TRUTH:
        assert s["slopes"][k]["unconditional_coverage"] <= .5
