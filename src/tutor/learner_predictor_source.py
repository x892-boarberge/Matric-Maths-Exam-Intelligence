"""Read-only operational attempt-derived predictors; no inferred assessment marks."""
import sqlite3
from pathlib import Path
from contextlib import closing
from .learner_store import classify_attempt_provenance
from .research_predictors import _time

def extract_prior_practice(path, *, learner_id, cutoff, origin):
    if origin not in ("synthetic","real_learner") or not learner_id:
        raise ValueError("Explicit learner and origin required")
    t=_time(cutoff)
    ids=[]
    latest=None
    with closing(sqlite3.connect(Path(path).resolve().as_uri()+"?mode=ro",uri=True)) as conn:
        conn.execute("BEGIN")
        for aid,stamp,evidence in conn.execute(
            "SELECT attempt_id,timestamp,evidence_json FROM attempt WHERE learner_id=? ORDER BY attempt_id",(learner_id,)):
            if classify_attempt_provenance(evidence)!=origin:
                continue
            when=_time(stamp)
            if when>=t:
                continue
            ids.append(aid)
            latest=when if latest is None else max(latest,when)
    if not ids:
        return None
    import hashlib,json
    return dict(value=len(ids),available_at=latest.isoformat(),measured_at=latest.isoformat(),
                source_id="attempt_ids_sha256:"+hashlib.sha256(json.dumps(ids).encode()).hexdigest(),
                learner_id=learner_id,origin=origin,name="prior_attempt_count")
