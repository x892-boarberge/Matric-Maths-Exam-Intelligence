"""New estimator full-fit benchmark; synthetic data only."""
import json
import time
import tracemalloc
import numpy as np
from src.tutor.hierarchical_regression import HierarchicalREML

def main():
    rng=np.random.default_rng(123)
    model=HierarchicalREML(["prior"])
    tracemalloc.start()
    start=time.perf_counter()
    for p in range(9):
        for d in range(3):
            a=rng.normal()
            for s in range(3):
                b=rng.normal()
                for c in range(3):
                    u=rng.normal()
                    for i in range(30):
                        x=rng.normal()
                        model.add(tuple(map(str,(p,d,s,c))),[x],50+2*x+p+a+b+u+rng.normal())
    ingestion=time.perf_counter()-start
    start=time.perf_counter()
    fit=model.fit()
    elapsed=time.perf_counter()-start
    _,peak=tracemalloc.get_traced_memory()
    print(json.dumps(dict(n=model.n,ingestion_seconds=ingestion,fit_seconds=elapsed,
                          python_traced_peak_bytes=peak,fit=fit),allow_nan=False))
    if fit["status"]!="conditional_reml_fit":
        raise SystemExit(1)

if __name__=="__main__":
    main()
