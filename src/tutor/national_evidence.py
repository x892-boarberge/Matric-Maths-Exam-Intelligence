"""Read-only audited export integration; never infer eligibility from legacy attempts."""
import sqlite3
from contextlib import closing
from pathlib import Path
import json
from .historical_population import _time
from .national_research import NationalREML
from .research_inference import bootstrap_variances
from .reml_calibration import simulate

def analyze_export(path, assessment_id, *, origin="real_learner"):
    if origin not in ("real_learner","synthetic") or not assessment_id:
        raise ValueError("Explicit evidence scope required")
    cells={}; excluded=0
    with closing(sqlite3.connect(Path(path).resolve().as_uri()+"?mode=ro",uri=True)) as conn:
        conn.execute("BEGIN")
        query="""WITH eligible AS (
          SELECT learner_id,passed,timestamp FROM research_assessment
          WHERE assessment_id=? AND origin=? AND purpose='independent_reassessment'
          AND assisted=0 AND previously_exposed=0 AND mathematically_verified=1
          AND typeof(passed)='integer' AND passed IN (0,1)
        ), unique_eligible AS (
          SELECT learner_id,passed,timestamp FROM eligible GROUP BY learner_id HAVING count(*)=1
        )
        SELECT a.learner_id,a.passed,a.timestamp,m.start,m.end,m.path_json
        FROM unique_eligible a LEFT JOIN research_membership m ON a.learner_id=m.learner_id
        ORDER BY a.learner_id"""
        current=None; matches=[]; outcome=None
        def flush():
            nonlocal excluded
            if len(matches)!=1:
                excluded+=1;return
            cell=cells.setdefault(matches[0],[0,0])
            cell[0]+=1;cell[1]+=outcome
        for learner,y,stamp,start,end,path_json in conn.execute(query,(assessment_id,origin)):
            if learner!=current:
                if current is not None: flush()
                current=learner;matches=[];outcome=y
            if start is None: continue
            t=_time(stamp);lo=_time(start);hi=_time(end) if end is not None else None
            p=tuple(json.loads(path_json))
            if len(p)!=4 or any(not isinstance(k,str) or not k for k in p) or (hi is not None and hi<=lo):
                raise ValueError("Invalid membership")
            if lo<=t and (hi is None or t<hi): matches.append(p)
        if current is not None: flush()
    n=sum(v[0] for v in cells.values());s=sum(v[1] for v in cells.values())
    return dict(n=n,successes=s,observed_rate=s/n if n else None,
                membership_exclusions=excluded,classrooms=len(cells),
                origin=origin,population_claim_authorized=False)

def interval_coverage(seeds, *, provinces=9, mechanism="MCAR", replicates=199):
    truth=dict(province=4,district=9,school=16,classroom=25,residual=36)
    counts={k:0 for k in truth}; available=0; total=0
    for seed in seeds:
        total+=1
        paths,y,obs,_=simulate(seed,provinces,mechanism)
        model=NationalREML()
        for p,v,o in zip(paths,y,obs):
            if o:model.add(p,v)
        result=bootstrap_variances(model,replicates=replicates,seed=seed)
        intervals=result.get("intervals")
        if intervals is None:continue
        available+=1
        for k,v in truth.items():
            lo,hi=intervals[k];counts[k]+=int(lo<=v<=hi)
    if not total:raise ValueError("Nonempty seeds required")
    return dict(total=total,available=available,mechanism=mechanism,
                unconditional_coverage={k:v/total for k,v in counts.items()},
                conditional_coverage={k:v/available if available else None for k,v in counts.items()},
                population_claim_authorized=False)
