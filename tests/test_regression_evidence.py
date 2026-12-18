import numpy as np
import pytest
from src.tutor.regression_export import export_synthetic_records
from src.tutor.regression_evidence import analyze_regression_export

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

def test_end_to_end(tmp_path):
    rows=list(records())
    missing=dict(rows[0],learner_id="missing",predictors={})
    duplicate=dict(rows[0],learner_id="duplicate")
    path=tmp_path/"research.db"
    export_synthetic_records(path,[*rows,missing,duplicate,duplicate])
    before=path.read_bytes()
    result=analyze_regression_export(path,"fixture",["prior"],origin="synthetic")
    assert path.read_bytes()==before
    assert result["exclusions"]["included"]==len(rows)
    assert result["exclusions"]["duplicate_learner"]==1
    assert result["missing_by_predictor"]=={"prior":1}
    assert result["fit"]["status"]=="conditional_reml_fit"
    assert result["fit"]["coefficients"]["prior"]["estimate"]==pytest.approx(3,abs=.2)
    assert not result["population_claim_authorized"]
    with pytest.raises(FileExistsError):
        export_synthetic_records(path,rows)

def test_reject_real(tmp_path):
    path=tmp_path/"research.db"
    with pytest.raises(ValueError):
        export_synthetic_records(path,[dict(next(records()),origin="real_learner")])
    assert not path.exists()
