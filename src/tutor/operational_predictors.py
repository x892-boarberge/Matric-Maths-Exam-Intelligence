"""Extract audited historical records; never infer marks from binary outcomes."""
import json
import math
import sqlite3
from pathlib import Path
from contextlib import closing
from collections import Counter
from .research_predictors import eligible_predictors, _time

def extract_historical_predictors(path, assessment_id, columns, *, origin):
    if origin not in ("synthetic", "real_learner") or not assessment_id:
        raise ValueError("Explicit evidence scope required")
    columns=tuple(columns)
    if not columns or len(set(columns))!=len(columns):
        raise ValueError("Unique predictors required")
    records=[]
    excluded=Counter()
    with closing(sqlite3.connect(Path(path).resolve().as_uri()+"?mode=ro",uri=True)) as conn:
        conn.row_factory=sqlite3.Row
        conn.execute("BEGIN")
        # Explicit audited continuous-outcome extension, not legacy binary passed.
        query="""SELECT * FROM research_assessment_continuous_v1
                 WHERE assessment_id=? AND origin=? ORDER BY learner_id"""
        rows=list(conn.execute(query,(assessment_id,origin)))
        counts=Counter(r["learner_id"] for r in rows)
        for a in rows:
            learner=a["learner_id"]
            if not learner or counts[learner]!=1:
                excluded["duplicate_or_missing_identity"]+=1
                continue
            if a["purpose"]!="independent_reassessment" or a["assisted"]!=0 or a["previously_exposed"]!=0 or a["mathematically_verified"]!=1:
                excluded["ineligible"]+=1
                continue
            t=_time(a["timestamp"])
            y=a["outcome"]
            if type(y) not in (int,float) or not math.isfinite(y):
                excluded["missing_or_invalid_outcome"]+=1
                continue
            matches=[]
            for m in conn.execute("SELECT start,end,path_json FROM research_membership WHERE learner_id=?",(learner,)):
                lo=_time(m["start"]); hi=_time(m["end"]) if m["end"] is not None else None
                p=json.loads(m["path_json"])
                if len(p)!=4 or any(not isinstance(k,str) or not k for k in p) or (hi is not None and hi<=lo):
                    raise ValueError("Invalid historical membership")
                if lo<=t and (hi is None or t<hi):
                    matches.append(p)
            if len(matches)!=1:
                excluded["missing_or_ambiguous_membership"]+=1
                continue
            predictors={}
            for name in columns:
                candidates=[]
                for v in conn.execute("""SELECT value,available_at,source_id,measured_at
                    FROM research_predictor_v1 WHERE learner_id=? AND origin=? AND name=?""",(learner,origin,name)):
                    available=_time(v["available_at"]); measured=_time(v["measured_at"])
                    if measured>available:
                        raise ValueError("Measurement after availability")
                    if available<t:
                        candidates.append((available,dict(v)))
                if candidates:
                    latest=max(k for k,_ in candidates)
                    selected=[v for k,v in candidates if k==latest]
                    if len(selected)!=1:
                        raise ValueError("Ambiguous predictor provenance")
                    predictors[name]=selected[0]
            record=dict(learner_id=learner,assessment_id=assessment_id,origin=origin,
                purpose=a["purpose"],assisted=False,previously_exposed=False,
                mathematically_verified=True,outcome=y,outcome_timestamp=a["timestamp"],
                path=matches[0],predictors=predictors)
            eligible_predictors(record,columns)
            records.append(record)
    return dict(records=records,exclusions=dict(excluded),population_claim_authorized=False,
                causal_effect_authorized=False)
