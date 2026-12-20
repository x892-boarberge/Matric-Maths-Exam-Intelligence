import numpy as np
import pytest
from calibration import (
    COLUMNS,TRUTH,SCENARIOS,N,Z,generate,mask_for,audit_sizes,
    known_variance,interval_record,wilson,coverage_label,summary,
    paired_compare,run_one
)
from src.tutor.hierarchical_regression import HierarchicalREML

def test_prespecified_seed_plan():
    tasks=[(k,s) for k,(_,_,_,start) in SCENARIOS.items() for s in range(start,start+N)]
    assert len(tasks)==700
    assert len(set(seed for _,seed in tasks))==300
    assert len({k for k,_ in tasks})==7
    assert len(set(tasks))==700

def test_profiles_and_paired_reproducibility():
    for profile in ("balanced","unequal","sparse"):
        paths,x,y,v=generate(31,profile)
        p2,x2,y2,v2=generate(31,profile)
        assert paths==p2 and v==v2
        np.testing.assert_array_equal(x,x2)
        np.testing.assert_array_equal(y,y2)
        sizes=audit_sizes(paths,y,np.ones(len(y),dtype=bool))
        classroom=sizes["levels"]["classroom"]
        if profile=="balanced":
            assert len(y)==576 and classroom["size_min"]==classroom["size_max"]==8
        elif profile=="unequal":
            assert classroom["size_min"]<classroom["size_max"]
            school=sizes["levels"]["school"]
            assert school["size_min"]<school["size_max"]
        else:
            assert sizes["levels"]["province"]["generated"]==4
            assert 3<=classroom["size_min"]<=classroom["size_max"]<=5
            assert v["school"]==6
        for mechanism in ("MCAR","MAR","MNAR"):
            mask=mask_for(31,mechanism,paths,x,y)
            assert np.array_equal(mask,mask_for(31,mechanism,paths,x,y))
            assert 0<mask.sum()<len(mask)
            a=audit_sizes(paths,y,mask)
            assert a["included"]==mask.sum()
            assert all(l["generated"]==l["observed"]+l["lost"] for l in a["levels"].values())

@pytest.mark.parametrize("mode",["fixed","random"])
def test_known_variance_dense_oracle(mode):
    paths,x,y,v=generate(44,"sparse")
    model=HierarchicalREML(COLUMNS,province_effect=mode)
    for path,row,outcome in zip(paths,x,y):
        model.add(path,row,outcome)
    actual=known_variance(model,v)
    X=np.c_[np.ones(len(y)),x]
    provinces=sorted({p[0] for p in paths})
    if mode=="fixed":
        X=np.c_[X,*[np.array([p[0]==u for p in paths],float) for u in provinces[1:]]]
    V=np.eye(len(y))*v["residual"]
    for depth,label in enumerate(("province","district","school","classroom"),1):
        if mode=="fixed" and label=="province": continue
        V+=v[label]*np.array([[p[:depth]==q[:depth] for q in paths] for p in paths])
    info=X.T@np.linalg.solve(V,X); beta=np.linalg.solve(info,X.T@np.linalg.solve(V,y))
    se=np.sqrt(np.diag(np.linalg.inv(info)))
    for i,k in enumerate(COLUMNS,1):
        np.testing.assert_allclose([actual[k]["estimate"],actual[k]["se"],actual[k]["lo"],actual[k]["hi"]],
            [beta[i],se[i],beta[i]-Z*se[i],beta[i]+Z*se[i]],atol=1e-7,rtol=1e-7)

def row(seed,hit=True,status="conditional_reml_fit",scenario="a"):
    fit={k:interval_record(v if hit else v+10,1) for k,v in TRUTH.items()}
    return dict(seed=seed,scenario=scenario,status=status,fit=fit,known_status="available",known_variance=fit)

def test_failure_denominator_and_intervals():
    rows=[row(1),row(2,False),row(3,status="not_converged")]
    s=summary(rows,"fit")
    assert s["available"]==2 and s["attempts"]==3 and s["all_three_hit_count"]==1
    for k in COLUMNS:
        assert s["slopes"][k]["hits"]==1
        assert s["slopes"][k]["conditional_coverage"]==.5
        assert s["slopes"][k]["unconditional_coverage"]==pytest.approx(1/3)
    assert summary(rows,"known_variance")["available"]==3
    assert coverage_label(wilson(100,100))=="supports_at_least_90"
    assert coverage_label(wilson(95,100))=="inconclusive_at_90"
    assert coverage_label(wilson(60,100))=="evidence_below_90"
    with pytest.raises(ValueError): interval_record(1,0)
    with pytest.raises(ValueError): interval_record(float("nan"),1)
    with pytest.raises(ValueError): summary([row(1),row(1)],"fit")

def test_paired_metrics_account_for_failure():
    a=[row(1,True,scenario="a"),row(2,status="not_converged",scenario="a")]
    b=[row(1,False,scenario="b"),row(2,True,scenario="b")]
    delta=paired_compare(a,b)
    for k in COLUMNS:
        assert delta[k]["available_pairs"]==1
        assert delta[k]["net_hits_difference"]==0
        assert delta[k]["comparison_only_hit"]==1
        assert delta[k]["reference_only_hit"]==1
    with pytest.raises(ValueError): paired_compare(a,b[:1])

def test_real_estimator_on_prespecified_synthetic_case():
    for scenario in ("sparse_high_fixed","sparse_high_random"):
        r=run_one(scenario,2026125001)
        assert r["status"]=="conditional_reml_fit"
        assert r["known_status"]=="available"
        assert r["structure"]["included"]==r["structure"]["generated"]
        assert set(r["fit"])==set(COLUMNS)
