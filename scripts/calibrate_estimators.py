"""Separate resumable SIRV-01 experiment; preserves national benchmark report."""
import argparse
import json
from pathlib import Path
from src.tutor.estimator_validation import evaluate_seed,summarize

def main():
    p=argparse.ArgumentParser()
    p.add_argument("--seeds",type=int,default=20)
    p.add_argument("--replicates",type=int,default=99)
    p.add_argument("--provinces",type=int,default=9)
    a=p.parse_args()
    if a.seeds<1 or a.replicates<20 or a.provinces<2:p.error("Invalid design")
    target=Path(f"sirv01-p{a.provinces}-b{a.replicates}.json")
    report=json.loads(target.read_text()) if target.exists() else {"runs":{},"synthetic_only":True,"population_claim_authorized":False}
    for mechanism in ("MCAR","MAR","MNAR"):
        runs=report["runs"].setdefault(mechanism,{})
        for seed in range(a.seeds):
            if str(seed) not in runs:
                print(mechanism,seed+1,a.seeds,flush=True)
                runs[str(seed)]=evaluate_seed(seed,mechanism,provinces=a.provinces,replicates=a.replicates)
            report.setdefault("summary",{})[mechanism]=summarize([runs[str(i)] for i in range(seed+1)])
            tmp=target.with_suffix(".tmp")
            tmp.write_text(json.dumps(report,indent=2,allow_nan=False))
            tmp.replace(target)
    print(target,flush=True)

if __name__=="__main__":main()
