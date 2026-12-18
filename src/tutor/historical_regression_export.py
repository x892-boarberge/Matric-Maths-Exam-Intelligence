"""Isolated historical research export, never an operational database migration."""
import sqlite3
import json
from pathlib import Path
from contextlib import closing
from .operational_predictors import extract_historical_predictors
from .hierarchical_regression import HierarchicalREML
from .research_predictors import eligible_predictors

def create_historical_export(path, assessments, memberships, predictors):
    path=Path(path)
    with path.open("xb"):
        pass
    try:
        with closing(sqlite3.connect(path)) as conn, conn:
            conn.execute("""CREATE TABLE research_assessment_continuous_v1
                (learner_id TEXT NOT NULL, assessment_id TEXT NOT NULL, origin TEXT NOT NULL,
                 purpose TEXT NOT NULL, assisted INTEGER NOT NULL, previously_exposed INTEGER NOT NULL,
                 mathematically_verified INTEGER NOT NULL, outcome REAL, timestamp TEXT NOT NULL)""")
            conn.execute("""CREATE TABLE research_membership
                (learner_id TEXT NOT NULL,start TEXT NOT NULL,end TEXT,path_json TEXT NOT NULL)""")
            conn.execute("""CREATE TABLE research_predictor_v1
                (learner_id TEXT NOT NULL,origin TEXT NOT NULL,name TEXT NOT NULL,value REAL,
                 available_at TEXT NOT NULL,source_id TEXT NOT NULL,measured_at TEXT NOT NULL)""")
            for a in assessments:
                if a["origin"] not in ("synthetic","real_learner"):
                    raise ValueError("Invalid origin")
                if any(type(a[k]) is not bool for k in ("assisted","previously_exposed","mathematically_verified")):
                    raise ValueError("Explicit eligibility flags required")
                if a["outcome"] is not None and type(a["outcome"]) not in (int,float):
                    raise ValueError("Explicit continuous outcome required")
                conn.execute("INSERT INTO research_assessment_continuous_v1 VALUES (?,?,?,?,?,?,?,?,?)",
                    tuple(a[k] for k in ("learner_id","assessment_id","origin","purpose","assisted","previously_exposed","mathematically_verified","outcome","timestamp")))
            for m in memberships:
                conn.execute("INSERT INTO research_membership VALUES (?,?,?,?)",
                    (m["learner_id"],m["start"],m["end"],json.dumps(m["path"])))
            for p in predictors:
                if p["origin"] not in ("synthetic","real_learner") or not p["source_id"]:
                    raise ValueError("Explicit predictor provenance required")
                if p["value"] is not None and type(p["value"]) not in (int,float):
                    raise ValueError("Numeric predictor required")
                conn.execute("INSERT INTO research_predictor_v1 VALUES (?,?,?,?,?,?,?)",
                    tuple(p[k] for k in ("learner_id","origin","name","value","available_at","source_id","measured_at")))
            conn.execute("CREATE INDEX membership_lookup ON research_membership(learner_id)")
            conn.execute("CREATE INDEX predictor_lookup ON research_predictor_v1(learner_id,origin,name)")
    except Exception:
        path.unlink(missing_ok=True)
        raise

def fit_historical_export(path, assessment_id, columns, *, origin, province_effect="fixed"):
    if origin!="synthetic":
        raise ValueError("Authentic learner fitting not yet authorized")
    columns=tuple(columns)
    extracted=extract_historical_predictors(path,assessment_id,columns,origin=origin)
    model=HierarchicalREML(columns,province_effect=province_effect)
    missing=0
    for record in extracted["records"]:
        values=eligible_predictors(record,columns)
        if values is None:
            missing+=1
            continue
        model.add(record["path"],values,record["outcome"])
    return dict(exclusions=extracted["exclusions"],missing_predictor=missing,included=model.n,
                fit=model.fit() if model.n else None,population_claim_authorized=False,
                causal_effect_authorized=False)

def create_export_from_learner_store(destination, learner_store, assessments, memberships, predictors=()):
    """Join audited outcomes to strictly prior recorded practice activity."""
    from .learner_predictor_source import extract_prior_practice
    assessments=list(assessments)
    predictors=list(predictors)
    seen=set()
    for a in assessments:
        key=(a["learner_id"],a["origin"])
        if key in seen:
            raise ValueError("One assessment per learner and origin required")
        seen.add(key)
        p=extract_prior_practice(learner_store,learner_id=a["learner_id"],
                                 cutoff=a["timestamp"],origin=a["origin"])
        if p is not None:
            predictors.append(p)
    create_historical_export(destination,assessments,memberships,predictors)
