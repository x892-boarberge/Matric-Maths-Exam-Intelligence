import numpy as np
import pytest
from src.tutor.hierarchical_regression import HierarchicalREML

@pytest.mark.parametrize("mode",["fixed","random"])
def test_multivariable_recovery(mode):
    rng=np.random.default_rng(712)
    model=HierarchicalREML(["x","z"],province_effect=mode)
    for p in range(9):
        a=rng.normal()
        for d in range(3):
            b=rng.normal()
            for s in range(3):
                c=rng.normal()
                for k in range(3):
                    u=rng.normal()
                    for i in range(12+k):
                        x=rng.normal()
                        z=100*(.6*x+rng.normal())
                        y=20+2*x-.03*z+a+b+c+u+rng.normal()
                        model.add(tuple(map(str,(p,d,s,k))),[x,z],y)
    fit=model.fit()
    assert fit["status"]=="conditional_reml_fit"
    assert fit["coefficients"]["x"]["estimate"]==pytest.approx(2,abs=.15)
    assert fit["coefficients"]["z"]["estimate"]==pytest.approx(-.03,abs=.002)
    assert not fit["population_claim_authorized"]
