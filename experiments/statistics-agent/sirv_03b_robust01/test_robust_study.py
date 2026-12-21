import itertools
import numpy as np
import pytest
from scipy.stats import t
import robust_study as r

def test_fresh_protocol_counts():
    tasks=[(k,s) for k,(_,_,first) in r.UNCERTAINTY.items() for s in range(first,first+r.N)]
    assert len(tasks)==300 and len({s for _,s in tasks})==200
    assert sum(9 if k=="unequal_fixed" else 4 for k,_ in tasks)==1700
    sel=set(range(2026132001,2026132001+r.N))
    assert not sel & {s for _,s in tasks}
    assert t.ppf(.975,3)>t.ppf(.975,8)>r.Z

def test_jackknife_formula_and_invalid():
    # mean 2.0; sum squared deviations 2; (g-1)/g=2/3
    assert r.jackknife_se([1,2,3])==pytest.approx(np.sqrt(4/3))
    with pytest.raises(ValueError): r.jackknife_se([1,2])
    with pytest.raises(ValueError): r.jackknife_se([1,2,float("nan")])
    with pytest.raises(ValueError): r.interval(1,0,2)

def test_fail_closed_on_partial_refits(monkeypatch):
    base=dict(status="conditional_reml_fit",boundary=False,
              coefficients={k:dict(estimate=v,se=1.) for k,v in r.TRUTH.items()})
    def fake(paths,x,y,mode,omit=None):
        return dict(status="not_converged") if omit=="0" else base
    monkeypatch.setattr(r,"fit_subset",fake)
    a=r.run_uncertainty("sparse_fixed",2026131001)
    assert a["status_by_method"]["province_jackknife_t"]=="incomplete_deletions"
    assert "province_jackknife_t" not in a["intervals"]
    assert len(a["deletes"])==4
    assert a["status_by_method"]["normal"]=="available"
    s=r.summarize_uncertainty([a])
    assert s["delete_status_counts"]["not_converged"]==1
    for k in r.COLUMNS:
        assert s["methods"]["province_jackknife_t"]["slopes"][k]["unconditional_coverage"]==0
        assert s["methods"]["province_jackknife_t"]["slopes"][k]["conditional_coverage"] is None

def test_real_delete_whole_province():
    a=r.run_uncertainty("sparse_fixed",2026131001)
    assert a["full"]["status"]=="conditional_reml_fit"
    assert set(a["deletes"])=={"0","1","2","3"}
    assert a["status_by_method"]["province_jackknife_t"]=="available"
    for k in r.COLUMNS:
        fit=a["full"]["coefficients"][k]
        manual=r.jackknife_se([d["coefficients"][k]["estimate"] for d in a["deletes"].values()])
        assert a["intervals"]["province_jackknife_t"][k]["se"]==pytest.approx(manual)
        assert a["intervals"]["province_t"][k]["estimate"]==fit["estimate"]
        assert a["intervals"]["province_t"][k]["hi"]>a["intervals"]["normal"][k]["hi"]

def test_constant_weight_matches_unweighted_and_ess():
    paths,x,y,_=r.generate(31,"unequal");X=r.design(paths,x)
    mask=r.mask_for(31,"MCAR",paths,x,y)
    beta,diag=r.weighted(X,y,mask,np.full(len(y),.65))
    np.testing.assert_allclose(beta,r.ols(X[mask],y[mask]),atol=1e-10)
    assert diag["ess"]==pytest.approx(int(mask.sum()))
    with pytest.raises(ValueError):r.ols(X,y,np.zeros(len(y)))

def test_propensity_covariate_only_and_valid_range():
    paths,x,y,_=r.generate(32,"unequal");X=r.design(paths,x)
    mask=r.mask_for(32,"MAR",paths,x,y)
    p,clipped=r.fit_propensity(X,mask)
    assert p.shape==y.shape and np.all((p>=.03)&(p<=.97)) and clipped>=0
    with pytest.raises(ValueError):r.fit_propensity(X,np.ones(len(y),bool))

def test_sensitivity_matches_all_vertices_and_zero_center():
    paths,x,y,_=r.generate(33,"unequal");X=r.design(paths,x)
    mask=r.mask_for(33,"MNAR",paths,x,y); beta=r.ols(X[mask],y[mask])
    e=r.sensitivity(X,y,mask,beta); estimates=[]
    for delta in itertools.product((-3.,3.),(-.5,.5),(-.5,.5),(-.5,.5)):
        aug=X@beta+X[:,:4]@np.array(delta)
        aug[mask]=y[mask]
        estimates.append(r.ols(X,aug)[1:4])
    for j,k in enumerate(r.COLUMNS):
        assert e[k]["lo"]==pytest.approx(min(v[j] for v in estimates),abs=1e-10)
        assert e[k]["hi"]==pytest.approx(max(v[j] for v in estimates),abs=1e-10)
        assert e[k]["center"]==pytest.approx(beta[j+1],abs=1e-10)

def test_selection_methods_and_denominators():
    rows=r.run_selection(2026132001)
    assert set(rows)==set(r.SELECTION)
    for k,v in rows.items():
        assert set(v["methods"])=={"naive","estimated_IPW","oracle_IPW"}
        assert v["structure"]["included"]<v["structure"]["generated"]
        assert v["estimated_IPW_weights"]["ess"]<=v["structure"]["included"]+1e-9
        s=r.summarize_selection([v])
        assert s["repetitions"]==1
        assert all(z["available"]==1 for z in s["sensitivity"].values())
    v=rows["MCAR"]
    for k in r.COLUMNS:
        assert v["methods"]["naive"][k]==pytest.approx(v["methods"]["oracle_IPW"][k],abs=1e-10)
