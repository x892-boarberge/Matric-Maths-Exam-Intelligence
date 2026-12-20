"""Independent read-only synthetic missingness/provenance audit; not tutor runtime."""
from collections import Counter, defaultdict
from contextlib import closing
from datetime import datetime
from pathlib import Path
import json
import math
import sqlite3

ORIGIN = "synthetic"
OBSERVED = {"observed", "observed_zero"}

def time(value):
    if not isinstance(value, str):
        raise ValueError("timestamp must be string")
    t = datetime.fromisoformat(value)
    if t.utcoffset() is None:
        raise ValueError("timezone-aware timestamp required")
    return t

def numeric(value):
    if value is None:
        return "missing_value"
    if type(value) not in (int, float):
        return "invalid_value"
    try:
        if not math.isfinite(value):
            return "invalid_value"
    except OverflowError:
        return "invalid_value"
    return "observed_zero" if value == 0 else "observed"

def hierarchy(path):
    if not isinstance(path, (list, tuple)) or len(path)!=4 or any(
        not isinstance(k,str) or not k.strip() for k in path
    ):
        raise ValueError("four nonempty hierarchy identifiers required")
    return tuple(path)

def interval(rec, *, path_field="path"):
    lo=time(rec["start"])
    hi=None if rec.get("end") is None else time(rec["end"])
    if hi is not None and hi<=lo:
        raise ValueError("invalid membership interval")
    return lo,hi,hierarchy(rec[path_field])

def active(item, cutoff):
    lo,hi,_=item
    return lo<=cutoff and (hi is None or cutoff<hi)

def membership(rows, attestations, cutoff):
    if cutoff is None:
        return "invalid_cutoff","not_assessed"
    try:
        parsed=[interval(r) for r in rows]
    except (ValueError, TypeError, KeyError):
        return "invalid_membership","not_assessed"
    matches=[r for r in parsed if active(r,cutoff)]
    if not matches:
        return ("missing_membership" if not parsed else "no_active_membership"),"not_assessed"
    if len(matches)!=1:
        return "ambiguous_membership","not_assessed"
    # A legacy membership row has no origin or source ID.
    own=[r for r in attestations if r.get("origin")==ORIGIN]
    if not own:
        return "unique_temporal","missing_same_origin_attestation"
    try:
        parsed_evidence=[(interval(r),r) for r in own]
    except (ValueError, TypeError, KeyError):
        return "unique_temporal","invalid_attestation"
    active_evidence=[(i,r) for i,r in parsed_evidence if active(i,cutoff)]
    if not active_evidence:
        return "unique_temporal","no_active_attestation"
    if len(active_evidence)!=1:
        return "unique_temporal","ambiguous_attestation"
    i,r=active_evidence[0]
    if i!=matches[0]:
        return "unique_temporal","attestation_mismatch"
    if not isinstance(r.get("source_id"),str) or not r["source_id"].strip():
        return "unique_temporal","invalid_attestation"
    try:
        if time(r["available_at"])>=cutoff:
            return "unique_temporal","late_attestation"
    except (ValueError, TypeError, KeyError):
        return "unique_temporal","invalid_attestation"
    return "unique_temporal","synthetically_attested"

def predictor(rows, cutoff):
    if cutoff is None:
        return "invalid_cutoff"
    if not rows:
        return "missing_no_record"
    candidates=[]
    try:
        for r in rows:
            avail=time(r["available_at"])
            measured=time(r["measured_at"])
            if measured>avail:
                return "invalid_measurement_order"
            if avail<cutoff:
                candidates.append((avail,r))
    except (ValueError, TypeError, KeyError):
        return "invalid_timestamp"
    if not candidates:
        return "missing_no_asof_record"
    latest=max(t for t,_ in candidates)
    best=[r for t,r in candidates if t==latest]
    if len(best)!=1:
        return "ambiguous_latest"
    r=best[0]
    if not isinstance(r.get("source_id"),str) or not r["source_id"].strip():
        return "invalid_source"
    return numeric(r.get("value"))

def direct_predictor(item, cutoff):
    if cutoff is None:
        return "invalid_cutoff"
    if item is None:
        return "missing_no_record"
    if not isinstance(item,dict):
        return "invalid_value"
    try:
        if time(item["available_at"])>=cutoff:
            return "invalid_temporal_leakage"
    except (ValueError, TypeError, KeyError):
        if item.get("value") is None and "available_at" not in item:
            return "missing_value"
        return "invalid_timestamp"
    if not isinstance(item.get("source_id"),str) or not item["source_id"].strip():
        return "invalid_source"
    return numeric(item.get("value"))

def cutoff_of(value):
    try:
        return time(value)
    except (ValueError, TypeError, KeyError):
        return None

def read_db(path):
    return sqlite3.connect(Path(path).resolve().as_uri()+"?mode=ro",uri=True)

def synthetic_only(conn, tables):
    # These table names are fixed internal literals. Do not return non-synthetic data.
    for table in tables:
        if conn.execute("SELECT 1 FROM "+table+" WHERE origin IS NULL OR origin<>? LIMIT 1",(ORIGIN,)).fetchone():
            raise ValueError("only entirely synthetic assessment/predictor exports may be audited")

def scope(assessment_id, columns):
    columns=tuple(columns)
    if not isinstance(assessment_id,str) or not assessment_id.strip():
        raise ValueError("assessment identity required")
    if not columns or len(set(columns))!=len(columns) or any(
        not isinstance(c,str) or not c.strip() or c in {"outcome","membership","attestation"} for c in columns
    ):
        raise ValueError("unique predictor names distinct from audit fields required")
    return columns

def aggregate(grouped, evaluate, fields):
    total_rows=sum(len(rows) for rows in grouped.values())
    denominator=Counter()
    margins={k:Counter() for k in fields}
    patterns=Counter()
    for learner,rows in grouped.items():
        if not isinstance(learner,str) or not learner.strip():
            raise ValueError("missing learner identity")
        if len(rows)!=1:
            denominator["duplicate_identity"]+=1
            continue
        outcome=evaluate(learner,rows[0])
        if outcome is None:
            denominator["ineligible"]+=1
            continue
        denominator["eligible"]+=1
        for k,v in outcome.items():
            margins[k][v]+=1
        patterns[tuple(outcome[k] for k in fields)]+=1
        value_fields=[k for k in fields if k not in ("membership","attestation")]
        if all(outcome[k] in OBSERVED for k in value_fields):
            denominator["numerical_complete"]+=1
            if outcome["membership"] in ("unique_temporal","supplied_path"):
                denominator["path_complete"]+=1
                if outcome["attestation"]=="synthetically_attested":
                    denominator["attested_complete"]+=1
    result=dict(origin=ORIGIN,rows=total_rows,unique_learners=len(grouped),
        counts={k:denominator[k] for k in ("duplicate_identity","ineligible","eligible","numerical_complete","path_complete","attested_complete")},
        marginals={k:dict(v) for k,v in margins.items()},
        joint_patterns=[dict(states=dict(zip(fields,k)),count=v) for k,v in sorted(patterns.items())],
        population_claim_authorized=False,causal_effect_authorized=False,operational_use_authorized=False)
    assert sum(p["count"] for p in result["joint_patterns"])==denominator["eligible"]
    assert denominator["eligible"]+denominator["duplicate_identity"]+denominator["ineligible"]==len(grouped)
    assert all(sum(m.values())==denominator["eligible"] for m in margins.values())
    return result

def audit_historical(path, assessment_id, columns, attestations=()):
    columns=scope(assessment_id,columns)
    by_learner=defaultdict(list)
    for r in attestations:
        if not isinstance(r,dict) or not isinstance(r.get("learner_id"),str):
            raise ValueError("synthetic attestation identity required")
        by_learner[r["learner_id"]].append(r)
    with closing(read_db(path)) as conn:
        conn.row_factory=sqlite3.Row
        conn.execute("BEGIN")
        synthetic_only(conn,("research_assessment_continuous_v1","research_predictor_v1"))
        grouped=defaultdict(list)
        for a in conn.execute("SELECT * FROM research_assessment_continuous_v1 WHERE assessment_id=? AND origin=? ORDER BY learner_id",(assessment_id,ORIGIN)):
            grouped[a["learner_id"]].append(dict(a))
        def evaluate(learner,a):
            if (a["purpose"],a["assisted"],a["previously_exposed"],a["mathematically_verified"])!=("independent_reassessment",0,0,1):
                return None
            t=cutoff_of(a["timestamp"])
            out={"outcome":numeric(a["outcome"])}
            rows=[]
            for m in conn.execute("SELECT start,end,path_json FROM research_membership WHERE learner_id=?",(learner,)):
                try:
                    rows.append(dict(start=m["start"],end=m["end"],path=json.loads(m["path_json"])))
                except (ValueError,TypeError):
                    rows.append(dict(start=m["start"],end=m["end"],path=None))
            out["membership"],out["attestation"]=membership(rows,by_learner[learner],t)
            for c in columns:
                p=[dict(r) for r in conn.execute("SELECT value,available_at,measured_at,source_id FROM research_predictor_v1 WHERE learner_id=? AND origin=? AND name=?",(learner,ORIGIN,c))]
                out[c]=predictor(p,t)
            return out
        return aggregate(grouped,evaluate,("outcome",*columns,"membership","attestation"))

def audit_direct(path,assessment_id,columns):
    columns=scope(assessment_id,columns)
    with closing(read_db(path)) as conn:
        conn.execute("BEGIN")
        synthetic_only(conn,("research_regression_v1",))
        grouped=defaultdict(list)
        for learner,raw in conn.execute("SELECT learner_id,record_json FROM research_regression_v1 WHERE assessment_id=? AND origin=? ORDER BY learner_id",(assessment_id,ORIGIN)):
            r=json.loads(raw)
            if not isinstance(r,dict) or (r.get("learner_id"),r.get("assessment_id"),r.get("origin"))!=(learner,assessment_id,ORIGIN):
                raise ValueError("record identity/provenance mismatch")
            grouped[learner].append(r)
        def evaluate(learner,r):
            if (r.get("purpose")!="independent_reassessment" or r.get("assisted") is not False or
                r.get("previously_exposed") is not False or r.get("mathematically_verified") is not True):
                return None
            t=cutoff_of(r.get("outcome_timestamp"))
            out={"outcome":numeric(r.get("outcome"))}
            p=r.get("predictors")
            for c in columns:
                out[c]=direct_predictor(p.get(c),t) if isinstance(p,dict) else "invalid_predictor_container"
            try:
                hierarchy(r.get("path"))
                out["membership"]="supplied_path"
            except (TypeError,ValueError):
                out["membership"]="invalid_supplied_path"
            if t is None:
                out["membership"]="invalid_cutoff"
            out["attestation"]="not_historically_attested"
            return out
        return aggregate(grouped,evaluate,("outcome",*columns,"membership","attestation"))
