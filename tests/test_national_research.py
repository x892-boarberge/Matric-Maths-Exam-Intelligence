import numpy as np
import pytest
from src.tutor.national_research import NationalREML
from src.tutor.research_outcomes import adjusted_mean, paired_change, binary_nested_map

def test_dense_oracle():
    paths=[tuple(map(str,(p,d,s,c))) for p in range(3) for d in range(2) for s in range(2) for c in range(2) for i in range(3)]
    y=np.random.default_rng(42).normal(50,8,len(paths))
    model=NationalREML()
    for p,v in zip(paths,y): model.add(p,v)
    for variances in ([4,9,16,25,36],[0,9,16,25,36]):
        V=variances[-1]*np.eye(len(y))
        for d,v in enumerate(variances[:-1],1):
            V+=v*np.array([[a[:d]==b[:d] for b in paths] for a in paths])
        one=np.ones(len(y))
        a=one@np.linalg.solve(V,one)
        b=one@np.linalg.solve(V,y)
        q=y@np.linalg.solve(V,y)
        expected=.5*(np.linalg.slogdet(V)[1]+np.log(a)+q-b*b/a+(len(y)-1)*np.log(2*np.pi))
        assert model.nll(variances)==pytest.approx(expected,abs=1e-8)

def test_adjustment():
    assert adjusted_mean(["a","a","b","b"],[0,None,1,1])["estimate"]==.5
    assert adjusted_mean(["a","b"],[1,None])["estimate"] is None

def test_paired():
    r=paired_change([(1,"baseline",20),(1,"followup",40),(2,"baseline",30)])
    assert r["mean_change"]==20 and r["missing_followup"]==1
    assert not r["causal_effect_authorized"]

def test_binary():
    paths=[("p","d","s","a")]*20+[("p","d","s","b")]*20
    r=binary_nested_map(paths,[0]*18+[1]*2+[0]*2+[1]*18)
    assert r["status"]=="conditional_map"
    assert r["effects"][paths[0]]<r["effects"][paths[-1]]
