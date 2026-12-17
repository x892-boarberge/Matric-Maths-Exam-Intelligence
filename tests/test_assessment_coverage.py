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
    assert result['status'] == 'conditional_reml_fit', result
    for name, expected in dict(province=4,district=9,school=16,classroom=25,residual=36).items():
        assert .2*expected < result['variance_components'][name] < 3*expected
    assert not result['population_claim_authorized']
