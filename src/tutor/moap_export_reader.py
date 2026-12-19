"""Read audited assessment exports, never infer correctness from attempts."""
import sqlite3
from pathlib import Path
from contextlib import closing
from .moap_history import adapt_assessments

def read_history(path, assessment_skills):
    if not assessment_skills or any(not isinstance(k,str) or not isinstance(v,str) or not k.strip() or not v.strip() for k,v in assessment_skills.items()):
        raise ValueError("Explicit assessment-to-skill mapping required")
    records=[]
    with closing(sqlite3.connect(Path(path).resolve().as_uri()+"?mode=ro",uri=True)) as conn:
        conn.execute("BEGIN")
        for assessment,skill in sorted(assessment_skills.items()):
            rows=conn.execute("""SELECT learner_id,timestamp,origin,purpose,assisted,
                previously_exposed,mathematically_verified,passed
                FROM research_assessment WHERE assessment_id=? AND origin='synthetic'""",(assessment,))
            for learner,stamp,origin,purpose,assisted,exposed,verified,passed in rows:
                if any(type(v) is not int or v not in (0,1) for v in (assisted,exposed,verified,passed)):
                    raise ValueError("Invalid assessment flags")
                import json
                records.append(dict(event_id=json.dumps([assessment,learner,stamp]),learner_id=learner,
                    skill_id=skill,timestamp=stamp,origin=origin,purpose=purpose,
                    assisted=bool(assisted),previously_exposed=bool(exposed),
                    mathematically_verified=bool(verified),passed=bool(passed)))
    return adapt_assessments(records)
