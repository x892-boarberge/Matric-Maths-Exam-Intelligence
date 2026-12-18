import pytest
from src.tutor.historical_regression_export import create_historical_export, fit_historical_export
from src.tutor.operational_predictors import extract_historical_predictors
import numpy as np

def records():
    rng=np.random.default_rng(812)
    i=0
    for p in range(3):
        for d in range(3):
            district=rng.normal()
            for s in range(3):
                school=rng.normal()
                for c in range(3):
                    classroom=rng.normal()
                    for _ in range(12):
                        i+=1
                        x=rng.normal()
                        yield dict(learner_id=str(i),assessment_id="fixture",origin="synthetic",
                            purpose="independent_reassessment",assisted=False,previously_exposed=False,
                            mathematically_verified=True,path=list(map(str,(p,d,s,c))),
                            outcome=20+3*x+p+district+school+classroom+rng.normal(),
                            outcome_timestamp="2026-02-01T00:00:00+00:00",
                            predictors={"prior":dict(value=x,available_at="2026-01-01T00:00:00+00:00",source_id="fixture")})



def test_historical_pipeline(tmp_path):
    rows=list(records())
    assessments=[]; memberships=[]; predictors=[]
    for r in rows:
        learner=r["learner_id"]
        assessments.append(dict(r,timestamp=r["outcome_timestamp"]))
        memberships.append(dict(learner_id=learner,start="2025-01-01T00:00:00+00:00",end=None,path=r["path"]))
        predictors.append(dict(r["predictors"]["prior"],learner_id=learner,origin="synthetic",name="prior",measured_at="2025-12-31T00:00:00+00:00"))
    predictors.append(dict(predictors[0],value=999,available_at="2026-03-01T00:00:00+00:00"))
    path=tmp_path/"history.db"
    create_historical_export(path,assessments,memberships,predictors)
    before=path.read_bytes()
    extracted=extract_historical_predictors(path,"fixture",["prior"],origin="synthetic")
    assert len(extracted["records"])==len(rows)
    assert extracted["records"][0]["predictors"]["prior"]["value"]==rows[0]["predictors"]["prior"]["value"]
    result=fit_historical_export(path,"fixture",["prior"],origin="synthetic")
    assert result["included"]==len(rows)
    assert result["fit"]["coefficients"]["prior"]["estimate"]==pytest.approx(3,abs=.2)
    assert path.read_bytes()==before
    with pytest.raises(ValueError):
        fit_historical_export(path,"fixture",["prior"],origin="real_learner")
    with pytest.raises(FileExistsError):
        create_historical_export(path,[],[],[])
