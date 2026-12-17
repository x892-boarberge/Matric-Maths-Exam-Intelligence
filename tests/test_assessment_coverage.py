import pytest
from src.tutor.assessment_coverage import assessment_coverage
from src.tutor.historical_research_store import fit_nested_gaussian

def test_unequal_school_coverage():
    roster, outcomes = {}, {}
    for school,n,a,s in [('A',200,180,144),('B',1500,900,630),('C',800,200,120)]:
        for i in range(n):
            key = (school,i)
            roster[key] = ('P','D',school,'C')
            if i<a:
                outcomes[key] = i<s
    r = assessment_coverage(roster,outcomes)
    g = r['groups'][()]
    assert g['missing'] == 1220
    assert g['observed_success'] == pytest.approx(894/1280)
    assert g['identification_bounds'] == pytest.approx((894/2500,2114/2500))
    assert g['sensitivity'][2]['roster_success'] == pytest.approx(1504/2500)
    assert r['groups'][('P','D','C')]['coverage'] == .25
    assert not r['population_claim_authorized']

def test_all_missing_and_empty():
    g = assessment_coverage({1:('P','D','S','C')},{})['groups'][()]
    assert g['observed_success'] is None
    assert g['identification_bounds'] == (0,1)
    assert assessment_coverage({}, {})['groups'][()]['coverage'] is None

def test_invalid_evidence():
    with pytest.raises(ValueError):
        assessment_coverage({}, {1:True})
    with pytest.raises(ValueError):
        assessment_coverage({1:('P','D','S','C')}, {1:0})

def test_unbalanced_mcar_control():
    import numpy as np
    pytest.importorskip('statsmodels')
    rng = np.random.default_rng(20261217)
    paths, y = [], []
    for p in range(32):
        u = rng.normal(0,2)
        for d in range(2+p%3):
            v = rng.normal(0,3)
            for s in range(2+d%2):
                w = rng.normal(0,4)
                for c in range(2+s%2):
                    z = rng.normal(0,5)
                    for i in range(4+3*c):
                        value = 50+u+v+w+z+rng.normal(0,6)
                        if rng.random() >= .25:
                            paths.append(tuple(map(str,(p,d,s,c))))
                            y.append(value)
    result = fit_nested_gaussian(y,paths)
    # Preserve the original stochastic experiment. A finite sample can
    # legitimately have a boundary optimum despite positive generating variance.
    from src.tutor.national_research import NationalREML
    model=NationalREML()
    for p,value in zip(paths,y):
        model.add(p,value)
    profile=model.profile([0.,1.,2.,4.,8.])
    assert all(row["converged"] for row in profile), profile
    assert profile[0]["restricted_log_likelihood"] >= max(
        row["restricted_log_likelihood"] for row in profile[1:]), profile
    independent=model.fit()
    assert independent["converged"], independent
    assert independent["variance_components"]["province"] < .01
    assert independent["restricted_log_likelihood"] == pytest.approx(
        profile[0]["restricted_log_likelihood"],abs=.01)
    assert result["status"] in ("fit_warning","conditional_reml_fit"), result
    candidates=[d for d in result["optimizer_diagnostics"]
                if d["converged"] and d["log_likelihood"] is not None]
    assert candidates
    assert max(d["log_likelihood"] for d in candidates)==pytest.approx(
        independent["restricted_log_likelihood"],abs=.01)
    if result["status"]=="fit_warning":
        assert "variance_components" not in result
    assert not result["population_claim_authorized"]
