"""Synthetic independent reference; never a population or causal validation."""
import numpy as np
import pandas as pd
import pytest
import statsmodels.formula.api as smf
from src.tutor.hierarchical_regression import HierarchicalREML

def test_fixed_province_against_statsmodels():
    rng = np.random.default_rng(819)
    rows = []
    streaming = HierarchicalREML(["x", "z"], province_effect="fixed")
    for p in range(3):
        for d in range(3):
            district = f"{p}/{d}"
            a = rng.normal(0, 2)
            for s in range(3):
                school = f"{district}/{s}"
                b = rng.normal(0, 1.5)
                for c in range(3):
                    classroom = f"{school}/{c}"
                    u = rng.normal(0, 1)
                    for _ in range(8+c):
                        x, z = rng.normal(size=2)
                        y = 10+p+2*x-.5*z+a+b+u+rng.normal()
                        rows.append(dict(province=str(p), district=district,
                                         school=school, classroom=classroom,
                                         x=x,z=z,y=y))
                        streaming.add((str(p),district,school,classroom),[x,z],y)
    data = pd.DataFrame(rows)
    reference = smf.mixedlm("y ~ x + z + C(province)", data,
                            groups=data["district"], re_formula="1",
                            vc_formula={"school":"0+C(school)",
                                        "classroom":"0+C(classroom)"}).fit(
                                            reml=True, method="lbfgs")
    actual = streaming.fit()
    assert reference.converged
    assert actual["status"] == "conditional_reml_fit"
    assert not actual["boundary"]
    assert not actual["population_claim_authorized"]
    for name in ("x","z"):
        assert actual["coefficients"][name]["estimate"] == pytest.approx(reference.fe_params[name],abs=0.005)
        assert actual["coefficients"][name]["standard_error"] == pytest.approx(reference.bse_fe[name],rel=.02)
    expected = dict(zip(reference.model.exog_vc.names, reference.vcomp))
    expected.update(district=float(reference.cov_re.iloc[0,0]), residual=reference.scale)
    for name, value in expected.items():
        assert actual["variance_components"][name] == pytest.approx(value,rel=.05,abs=.02)
    assert actual["restricted_log_likelihood"] == pytest.approx(reference.llf,abs=.02)
