import math
import pytest
from src.tutor.historical_research_store import fit_nested_gaussian

def test_fixed_province_exact_control():
    paths, y = [], []
    # Nine named provinces; two districts, schools and classrooms per parent.
    n = 288
    amps = [math.sqrt(m*d/n) for m,d in zip(
        [408,264,136,36], [9,18,36,216])]
    for p in range(9):
        for d in range(2):
            for s in range(2):
                for c in range(2):
                    for i in range(4):
                        paths.append(tuple(map(str,(p,d,s,c))))
                        y.append(40+2*p+sum(a*(-1)**j for a,j in zip(amps,(d,s,c,i))))
    result = fit_nested_gaussian(y,paths,province_effect="fixed")
    assert result["status"] == "conditional_reml_fit", result
    assert "province" not in result["variance_components"]
    import json
    for p in range(9):
        assert result["fixed_province_means"][json.dumps((str(p),))] == pytest.approx(40+2*p,abs=.001)
    for k,v in dict(district=9,school=16,classroom=25,residual=36).items():
        assert result["variance_components"][k] == pytest.approx(v,rel=.03)
    assert not result["population_claim_authorized"]
