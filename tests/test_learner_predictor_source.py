import sqlite3
import json
from src.tutor.learner_store import SCHEMA
from src.tutor.learner_predictor_source import extract_prior_practice
from src.tutor.historical_regression_export import create_export_from_learner_store
from src.tutor.operational_predictors import extract_historical_predictors

def test_operational_source(tmp_path):
    source=tmp_path/"learners.db"
    cutoff="2026-02-01T00:00:00+00:00"
    with sqlite3.connect(source) as conn:
        conn.executescript(SCHEMA)
        for aid,origin,stamp in [("a","synthetic","2026-01-01T00:00:00+00:00"),
                                 ("b","development","2026-01-02T00:00:00+00:00"),
                                 ("c","synthetic",cutoff)]:
            evidence=json.dumps({"_methodmarker":{"schema_version":1,"source_provenance":origin}})
            conn.execute("INSERT INTO attempt(attempt_id,session_id,learner_id,skill_id,timestamp,evidence_json) VALUES (?,?,?,?,?,?)",
                         (aid,"s","l","algebra",stamp,evidence))
    before=source.read_bytes()
    p=extract_prior_practice(source,learner_id="l",cutoff=cutoff,origin="synthetic")
    assert p["value"]==1
    assert p["source_id"].startswith("attempt_ids_sha256:")
    a=dict(learner_id="l",assessment_id="exam",origin="synthetic",purpose="independent_reassessment",
           assisted=False,previously_exposed=False,mathematically_verified=True,outcome=72,timestamp=cutoff)
    m=dict(learner_id="l",start="2025-01-01T00:00:00+00:00",end=None,path=["p","d","s","c"])
    dest=tmp_path/"export.db"
    create_export_from_learner_store(dest,source,[a],[m])
    result=extract_historical_predictors(dest,"exam",["prior_attempt_count"],origin="synthetic")
    assert result["records"][0]["predictors"]["prior_attempt_count"]["value"]==1
    assert source.read_bytes()==before
