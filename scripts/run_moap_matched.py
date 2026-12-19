"""Reproducible synthetic Phase A runner; no real learner data."""
import argparse
import json
import traceback
import importlib.metadata
import numpy as np
import pandas as pd
from src.tutor.moap_matched import benchmark

def fixture(seed):
    rng=np.random.default_rng(seed)
    rows=[]
    for u in range(80):
        ability=rng.normal()
        for t in range(12):
            item=(u+t)%24
            p=1/(1+np.exp(-(ability+.08*t-(item%5-2)*.3)))
            rows.append(dict(learner_id=str(u),item_id=str(item),skill_id=str(item%3),timestamp=pd.Timestamp("2026-01-01",tz="UTC")+pd.Timedelta(days=t),correct=bool(rng.random()<p),origin="synthetic",independent=True))
    return pd.DataFrame(rows)

def main():
    parser=argparse.ArgumentParser()
    parser.add_argument("destination")
    args=parser.parse_args()
    seed=42
    result={"seed":seed,"origin":"synthetic","cutoff":"2026-01-09T00:00:00Z","epochs":10,"versions":{}}
    for name in ["torch","pykt-toolkit","EduCDM","numpy","pandas","scikit-learn"]:
        try:
            result["versions"][name]=importlib.metadata.version(name)
        except importlib.metadata.PackageNotFoundError:
            result["versions"][name]=None
    try:
        result.update(benchmark(fixture(seed),result["cutoff"],epochs=10,seed=seed))
        result["status"]="completed"
    except Exception:
        result["status"]="failed"
        result["traceback"]=traceback.format_exc()
    with open(args.destination,"x",encoding="utf-8") as f:
        json.dump(result,f,indent=2,allow_nan=False)
    print(json.dumps(result,indent=2))
    return int(result["status"]!="completed")

if __name__=="__main__":
    raise SystemExit(main())
