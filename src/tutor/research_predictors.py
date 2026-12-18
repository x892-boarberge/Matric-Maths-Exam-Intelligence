"""Explicit pre-outcome predictor contract; no implicit imputation."""
from datetime import datetime
import math

def _time(value):
    t = datetime.fromisoformat(value)
    if t.utcoffset() is None:
        raise ValueError("Timezone-aware timestamp required")
    return t

def eligible_predictors(record, columns):
    if record["origin"] not in ("synthetic","real_learner"):
        raise ValueError("Ineligible evidence origin")
    cutoff = _time(record["outcome_timestamp"])
    values = []
    missing = False
    for name in columns:
        item = record["predictors"].get(name)
        if item is None or item.get("value") is None:
            missing = True
            continue
        if _time(item["available_at"]) >= cutoff:
            raise ValueError("Predictor leakage: "+name)
        if not item.get("source_id"):
            raise ValueError("Missing predictor provenance")
        if isinstance(item["value"], bool):
            raise ValueError("Boolean predictor requires explicit encoding")
        value = float(item["value"])
        if not math.isfinite(value):
            raise ValueError("Nonfinite predictor")
        values.append(value)
    return None if missing else values
