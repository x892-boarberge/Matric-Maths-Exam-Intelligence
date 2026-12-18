"""Read-only versioned regression export. Complete-case association only."""
import hashlib
import json
import sqlite3
from collections import Counter
from contextlib import closing
from pathlib import Path
from .hierarchical_regression import HierarchicalREML
from .research_predictors import eligible_predictors

def analyze_regression_export(path, assessment_id, columns, *, origin, province_effect="fixed"):
    if origin != "synthetic":
        raise ValueError("Only synthetic research authorized at this stage")
    if not isinstance(assessment_id,str) or not assessment_id:
        raise ValueError("Assessment identity required")
    columns = tuple(columns)
    model = HierarchicalREML(columns,province_effect=province_effect)
    counts = Counter()
    missing = Counter()
    digest = hashlib.sha256()
    with closing(sqlite3.connect(Path(path).resolve().as_uri()+"?mode=ro",uri=True)) as conn:
        conn.execute("BEGIN")
        # Explicit versioned export; never infer from operational attempts.
        query = """SELECT learner_id, record_json FROM research_regression_v1
                   WHERE assessment_id=? AND origin=? ORDER BY learner_id,record_json"""
        previous = None
        def consume(rows):
            counts["candidate_learners"] += 1
            if len(rows)!=1:
                counts["duplicate_learner"] += 1
                return
            record=json.loads(rows[0])
            if record["origin"]!=origin or record["assessment_id"]!=assessment_id:
                raise ValueError("Export provenance mismatch")
            if record.get("purpose")!="independent_reassessment" or record.get("assisted") is not False or record.get("previously_exposed") is not False or record.get("mathematically_verified") is not True:
                counts["ineligible"] += 1
                return
            absent=[name for name in columns if record["predictors"].get(name,{}).get("value") is None]
            missing.update(absent)
            values=eligible_predictors(record,columns)
            if values is None:
                counts["missing_predictor"] += 1
                return
            if record.get("outcome") is None:
                counts["missing_outcome"] += 1
                return
            model.add(record["path"],values,record["outcome"])
            counts["included"] += 1
        rows=[]
        for learner,raw in conn.execute(query,(assessment_id,origin)):
            if learner is None:
                raise ValueError("Missing learner identity")
            digest.update(json.dumps([learner,raw],ensure_ascii=False).encode()+b"\n")
            if rows and learner!=previous:
                consume(rows)
                rows=[]
            rows.append(raw)
            previous=learner
        if rows:
            consume(rows)
    return dict(schema="research_regression_v1",origin=origin,assessment_id=assessment_id,
                dataset_sha256=digest.hexdigest(),predictors=list(columns),
                exclusions=dict(counts),missing_by_predictor=dict(missing),
                missing_data_method="complete_case_no_imputation",
                population_claim_authorized=False,causal_effect_authorized=False,
                fit=model.fit() if model.n else None)
