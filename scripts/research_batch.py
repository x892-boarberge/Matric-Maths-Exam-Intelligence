"""Parallel synthetic calibration with source-bound checkpoints."""
import argparse
from concurrent.futures import ProcessPoolExecutor
import hashlib
import json
from pathlib import Path
import platform
import numpy
import scipy
from src.tutor.estimator_validation import evaluate_seed,summarize

def worker(job):
    seed,mechanism,provinces,replicates=job
    return evaluate_seed(seed,mechanism,provinces=provinces,replicates=replicates)

def main():
    p=argparse.ArgumentParser()
    p.add_argument("--seeds",type=int,default=5)
    p.add_argument("--replicates",type=int,default=99)
    p.add_argument("--workers",type=int,default=2)
    p.add_argument("--provinces",type=int,default=9)
    p.add_argument("--output",default="sirv-parallel.json")
    a=p.parse_args()
    if min(a.seeds,a.workers)<1 or a.replicates<20 or a.provinces<2:p.error("Invalid design")
    root=Path(__file__).resolve().parents[1]
    sources={str(f.relative_to(root)):hashlib.sha256(f.read_bytes()).hexdigest()
             for f in [Path(__file__).resolve(),*sorted((root/"src/tutor").glob("*.py"))]}
    design=dict(seeds=a.seeds,replicates=a.replicates,provinces=a.provinces,
                python=platform.python_version(),numpy=numpy.__version__,scipy=scipy.__version__,sources=sources)
    target=Path(a.output)
    report=json.loads(target.read_text()) if target.exists() else dict(design=design,runs={},synthetic_only=True,population_claim_authorized=False)
    if report.get("design")!=design or report.get("synthetic_only") is not True or report.get("population_claim_authorized") is not False:
        raise ValueError("Checkpoint provenance mismatch; choose a new output")
    jobs=[(s,m,a.provinces,a.replicates) for m in ("MCAR","MAR","MNAR") for s in range(a.seeds)
          if f"{m}:{s}" not in report["runs"]]
    with ProcessPoolExecutor(max_workers=a.workers) as pool:
        for row in pool.map(worker,jobs):
            key=f'{row["mechanism"]}:{row["seed"]}'
            report["runs"][key]=row
            report["summary"]={m:summarize([r for r in report["runs"].values() if r["mechanism"]==m])
                               for m in ("MCAR","MAR","MNAR") if any(r["mechanism"]==m for r in report["runs"].values())}
            tmp=target.with_suffix(target.suffix+".tmp")
            tmp.write_text(json.dumps(report,indent=2,allow_nan=False))
            tmp.replace(target)
            print(key,len(report["runs"]),3*a.seeds,flush=True)
    print(target)
if __name__=="__main__":main()
