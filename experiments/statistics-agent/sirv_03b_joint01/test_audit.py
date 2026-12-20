import json
import sqlite3
from hashlib import sha256
import pytest

from audit import audit_historical,audit_direct,membership,predictor,direct_predictor,time,numeric
from fixture import ASSESSMENT,COLUMNS,CUTOFF,START,PRIOR,EARLIER,FUTURE,PATH,NEW,historical_case_matrix,direct_case_matrix,evidence
from src.tutor.historical_regression_export import create_historical_export
from src.tutor.regression_export import export_synthetic_records
from src.tutor.operational_predictors import extract_historical_predictors

def test_exact_case_matrix_and_joint_denominator():
    e=evidence(); h=e["historical"]; d=e["direct"]
    assert e["inputs_unchanged"]
    assert (h["rows"],h["unique_learners"])==(21,20)
    assert h["counts"]==dict(duplicate_identity=1,ineligible=1,eligible=18,numerical_complete=12,path_complete=8,attested_complete=4)
    assert h["marginals"]["outcome"]=={"observed":15,"observed_zero":1,"missing_value":2}
    assert h["marginals"]["membership"]=={"unique_temporal":13,"missing_membership":2,"no_active_membership":2,"ambiguous_membership":1}
    assert h["marginals"]["attestation"]=={"synthetically_attested":9,"not_assessed":5,"missing_same_origin_attestation":1,"late_attestation":1,"attestation_mismatch":1,"ambiguous_attestation":1}
    assert h["marginals"]["prior"]=={"observed":12,"observed_zero":1,"missing_no_record":2,"missing_no_asof_record":1,"missing_value":1,"ambiguous_latest":1}
    assert any(p["count"]==1 and p["states"]==dict(outcome="missing_value",prior="missing_no_record",practice="missing_no_record",membership="missing_membership",attestation="not_assessed") for p in h["joint_patterns"])
    assert (d["rows"],d["unique_learners"])==(7,6)
    assert d["counts"]==dict(duplicate_identity=1,ineligible=1,eligible=4,numerical_complete=2,path_complete=2,attested_complete=0)
    assert d["marginals"]["attestation"]=={"not_historically_attested":4}
    for r in (h,d):
        assert all(sum(v.values())==r["counts"]["eligible"] for v in r["marginals"].values())
        assert sum(x["count"] for x in r["joint_patterns"])==r["counts"]["eligible"]
        assert not r["population_claim_authorized"] and not r["causal_effect_authorized"] and not r["operational_use_authorized"]

def row(start=START,end=None,path=PATH):
    return dict(start=start,end=end,path=path)

def att(r,**kw):
    return dict(dict(r,origin="synthetic",source_id="synthetic_registry",available_at=EARLIER),**kw)

def test_half_open_transfer_timezone_equivalence():
    # 02:00+02:00 and midnight UTC are the exact same instant.
    end="2026-02-01T02:00:00+02:00"
    a=row(end=end); b=row(start=end,path=NEW)
    assert membership([a,b],[att(a),att(b,start=CUTOFF)],time(CUTOFF))==("unique_temporal","synthetically_attested")
    assert membership([a,b],[att(a)],time(CUTOFF))==("unique_temporal","no_active_attestation")

@pytest.mark.parametrize("bad",[row(end=START),row(start="2025-01-01"),row(path=["p","d","s"," "]),row(path="pdsc")])
def test_invalid_legacy_membership(bad):
    assert membership([bad],[],time(CUTOFF))==("invalid_membership","not_assessed")

def test_attestation_origin_availability_and_ambiguity():
    r=row()
    assert membership([r],[],time(CUTOFF))==("unique_temporal","missing_same_origin_attestation")
    assert membership([r],[att(r,origin="development")],time(CUTOFF))==("unique_temporal","missing_same_origin_attestation")
    assert membership([r],[att(r,available_at=CUTOFF)],time(CUTOFF))==("unique_temporal","late_attestation")
    assert membership([r],[att(r,source_id="")],time(CUTOFF))==("unique_temporal","invalid_attestation")
    assert membership([r],[att(row(path=NEW))],time(CUTOFF))==("unique_temporal","attestation_mismatch")
    assert membership([r],[att(r),att(r,source_id="duplicate")],time(CUTOFF))==("unique_temporal","ambiguous_attestation")
    assert membership([r,r],[att(r)],time(CUTOFF))==("ambiguous_membership","not_assessed")

def p(value,available=PRIOR,measured=None,source_id="fixture"):
    return dict(value=value,available_at=available,measured_at=measured or available,source_id=source_id)

def test_predictor_timestamps_zero_and_latest_null():
    t=time(CUTOFF)
    assert predictor([p(0),p(99,CUTOFF),p(100,FUTURE)],t)=="observed_zero"
    assert predictor([p(0,EARLIER),p(None)],t)=="missing_value"
    assert predictor([p(0,CUTOFF)],t)=="missing_no_asof_record"
    assert predictor([p(0),p(1)],t)=="ambiguous_latest"
    assert predictor([p(0,measured=FUTURE)],t)=="invalid_measurement_order"
    assert predictor([p(0,available="2026-01-01")],t)=="invalid_timestamp"
    assert predictor([p(0,source_id="")],t)=="invalid_source"
    assert predictor([p(True)],t)=="invalid_value"
    assert predictor([p(0)],None)=="invalid_cutoff"
    assert direct_predictor(p(0,CUTOFF),t)=="invalid_temporal_leakage"
    assert numeric(0)=="observed_zero" and numeric(None)=="missing_value"

def test_historical_sequential_excludes_joint_gap(tmp_path):
    a,m,p,att=historical_case_matrix()
    ids={"complete","joint","only_prior","outcome_missing"}
    a=[r for r in a if r["learner_id"] in ids]
    m=[r for r in m if r["learner_id"] in ids]
    p=[r for r in p if r["learner_id"] in ids]
    path=tmp_path/"history.db"
    create_historical_export(path,a,m,p)
    old=extract_historical_predictors(path,ASSESSMENT,COLUMNS,origin="synthetic")
    assert old["exclusions"]=={"missing_or_invalid_outcome":2}
    assert len(old["records"])==2
    audit=audit_historical(path,ASSESSMENT,COLUMNS,att)
    assert audit["counts"]["eligible"]==4
    assert audit["marginals"]["outcome"]["missing_value"]==2
    assert audit["marginals"]["prior"]["missing_no_record"]==2
    assert audit["marginals"]["practice"]["missing_no_record"]==1
    assert audit["marginals"]["membership"]["missing_membership"]==1

def test_reject_mixed_origin_at_table_boundary(tmp_path):
    path=tmp_path/"direct.db"
    export_synthetic_records(path,direct_case_matrix())
    # Intentionally fake non-synthetic label in isolated synthetic test fixture.
    with sqlite3.connect(path) as conn:
        conn.execute("UPDATE research_regression_v1 SET origin='development' WHERE learner_id='zero'")
    before=sha256(path.read_bytes()).hexdigest()
    with pytest.raises(ValueError,match="entirely synthetic"):
        audit_direct(path,ASSESSMENT,COLUMNS)
    assert sha256(path.read_bytes()).hexdigest()==before

def test_direct_identity_and_provenance_mismatch(tmp_path):
    path=tmp_path/"direct.db"; export_synthetic_records(path,direct_case_matrix())
    with sqlite3.connect(path) as conn:
        raw=conn.execute("SELECT record_json FROM research_regression_v1 WHERE learner_id='zero'").fetchone()[0]
        r=json.loads(raw); r["learner_id"]="different"
        conn.execute("UPDATE research_regression_v1 SET record_json=? WHERE learner_id='zero'",(json.dumps(r),))
    with pytest.raises(ValueError,match="identity/provenance mismatch"):
        audit_direct(path,ASSESSMENT,COLUMNS)

def test_invalid_historical_values_retained_in_denominator(tmp_path):
    a,m,p,att=historical_case_matrix()
    a=[r for r in a if r["learner_id"]=="complete"]
    m=[r for r in m if r["learner_id"]=="complete"]
    p=[r for r in p if r["learner_id"]=="complete"]
    path=tmp_path/"invalid.db"
    create_historical_export(path,a,m,p)
    with sqlite3.connect(path) as conn:
        conn.execute("UPDATE research_assessment_continuous_v1 SET outcome='not_numeric'")
        conn.execute("UPDATE research_membership SET path_json='not-json'")
        conn.execute("UPDATE research_predictor_v1 SET source_id='' WHERE name='prior'")
    before=sha256(path.read_bytes()).hexdigest()
    r=audit_historical(path,ASSESSMENT,COLUMNS,att)
    assert r["counts"]["eligible"]==1 and r["counts"]["numerical_complete"]==0
    assert r["joint_patterns"]==[dict(count=1,states=dict(outcome="invalid_value",prior="invalid_source",practice="observed",membership="invalid_membership",attestation="not_assessed"))]
    assert sha256(path.read_bytes()).hexdigest()==before

def test_invalid_cutoff_cannot_count_as_complete(tmp_path):
    path=tmp_path/"direct.db"
    row=next(r for r in direct_case_matrix() if r["learner_id"]=="complete")
    row["outcome_timestamp"]="2026-02-01"  # no timezone
    export_synthetic_records(path,[row])
    r=audit_direct(path,ASSESSMENT,COLUMNS)
    assert r["counts"]["eligible"]==1 and r["counts"]["numerical_complete"]==0
    assert r["marginals"]["membership"]=={"invalid_cutoff":1}
    assert r["marginals"]["prior"]=={"invalid_cutoff":1}

def test_historical_rejects_non_synthetic_predictor_even_outside_scope(tmp_path):
    a,m,p,att=historical_case_matrix()
    path=tmp_path/"mixed.db"; create_historical_export(path,a,m,p)
    with sqlite3.connect(path) as conn:
        conn.execute("UPDATE research_predictor_v1 SET origin='development' WHERE learner_id='duplicate'")
    with pytest.raises(ValueError,match="entirely synthetic"):
        audit_historical(path,ASSESSMENT,COLUMNS,att)
