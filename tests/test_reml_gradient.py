import numpy as np
import pytest
from src.tutor.national_research import NationalREML

@pytest.mark.parametrize("v",[[4.,9.,16.,25.,36.],[0.,9.,0.,25.,36.],[.01,2.,3.,4.,5.]])
def test_gradient_against_original_likelihood(v):
    model=NationalREML()
    rng=np.random.default_rng(321)
    for p in range(3):
        for d in range(2):
            for s in range(2):
                for c in range(2):
                    for i in range(1+c*3):
                        model.add(tuple(map(str,(p,d,s,c))),rng.normal(50,8))
    v=np.array(v)
    value,gradient=model._compiled_objective()(v)
    assert value==pytest.approx(model.nll(v),abs=1e-9)
    for j in range(5):
        h=1e-4
        delta=np.eye(5)[j]*h
        if v[j]==0:
            numerical=(-3*model.nll(v)+4*model.nll(v+delta)-model.nll(v+2*delta))/(2*h)
        else:
            numerical=(model.nll(v+delta)-model.nll(v-delta))/(2*h)
        assert gradient[j]==pytest.approx(numerical,abs=1e-6)
