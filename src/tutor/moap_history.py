"""Governed synthetic assessment export adapter, not inferred attempt labels."""
import pandas as pd
from .knowledge_baseline import history_features

def adapt_assessments(records):
    rows=[]
    seen=set()
    for record in records:
        if record.get("origin")!="synthetic":
            raise ValueError("Synthetic evidence only")
        eid=record.get("event_id")
        if not isinstance(eid,str) or not eid.strip() or eid in seen:
            raise ValueError("Unique event identity required")
        seen.add(eid)
        if (record.get("purpose")!="independent_reassessment"
            or record.get("assisted") is not False
            or record.get("previously_exposed") is not False
            or record.get("mathematically_verified") is not True
            or type(record.get("passed")) is not bool):
            raise ValueError("Unqualified assessment evidence")
        rows.append(dict(learner_id=record["learner_id"],skill_id=record["skill_id"],
                         timestamp=record["timestamp"],correct=record["passed"],
                         origin="synthetic",independent=True))
    if not rows:
        raise ValueError("Empty evidence")
    frame=pd.DataFrame(rows)
    history_features(frame)
    return frame
