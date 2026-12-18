"""Build a new synthetic-only research export from governed records."""
import json
import sqlite3
from pathlib import Path
from contextlib import closing

def export_synthetic_records(path, records):
    path=Path(path)
    # Exclusive creation prevents overwriting operational databases.
    with path.open("xb"):
        pass
    try:
        with closing(sqlite3.connect(path)) as conn, conn:
            conn.execute("CREATE TABLE research_regression_v1 (learner_id TEXT NOT NULL, assessment_id TEXT NOT NULL, origin TEXT NOT NULL, record_json TEXT NOT NULL)")
            for record in records:
                if record.get("origin")!="synthetic":
                    raise ValueError("Only synthetic records permitted")
                for key in ("learner_id","assessment_id"):
                    if not isinstance(record.get(key),str) or not record[key]:
                        raise ValueError("Missing identity: "+key)
                conn.execute("INSERT INTO research_regression_v1 VALUES (?,?,?,?)",
                    (record["learner_id"],record["assessment_id"],record["origin"],json.dumps(record,sort_keys=True,allow_nan=False)))
            conn.execute("CREATE INDEX regression_lookup ON research_regression_v1(assessment_id,origin,learner_id)")
    except Exception:
        path.unlink(missing_ok=True)
        raise
