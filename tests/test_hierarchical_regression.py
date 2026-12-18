import numpy as np
import pytest
from src.tutor.hierarchical_regression import HierarchicalREML

@pytest.mark.parametrize("mode",["fixed","random"])
def test_dense_oracle(mode):
    rng = np.random.default_rng(17)
    model = HierarchicalREML(["prior"],province_effect=mode)
    paths=[]; rows=[]; y=[]
    for p in range(3):
        for d in range(2):
            for s in range(2):
                for c in range(2):
                    for i in range(2+c):
                        path=tuple(map(str,(p,d,s,c)))
                        x=rng.normal()
                        outcome=10+2*x+p+rng.normal()
                        model.add(path,[x],outcome)
                        paths.append(path); y.append(outcome)
                        rows.append([1,x]+([int(p==1),int(p==2)] if mode=="fixed" else []))
    X=np.array(rows); y=np.array(y)
    depths=range(2,5) if mode=="fixed" else range(1,5)
    v=np.arange(1,len(depths)+2,dtype=float)
    V=v[-1]*np.eye(len(y))
    for depth,var in zip(depths,v):
        V+=var*np.array([[a[:depth]==b[:depth] for b in paths] for a in paths])
    info=X.T@np.linalg.solve(V,X)
    beta=np.linalg.solve(info,X.T@np.linalg.solve(V,y))
    e=y-X@beta
    expected=.5*(np.linalg.slogdet(V)[1]+np.linalg.slogdet(info)[1]+e@np.linalg.solve(V,e)+(len(y)-X.shape[1])*np.log(2*np.pi))
    names,cells=model._design()
    actual,b,I=model._evaluate(v,cells,len(names))
    assert actual==pytest.approx(expected,abs=1e-8)
    np.testing.assert_allclose(b,beta)
    np.testing.assert_allclose(I,info)

def test_rank_deficiency():
    model=HierarchicalREML(["constant"])
    for p in range(2):
        for d in range(2):
            for s in range(2):
                for c in range(2):
                    for i in range(2):
                        model.add(tuple(map(str,(p,d,s,c))),[1],i)
    with pytest.raises(ValueError,match="Rank deficient"):
        model.fit()
