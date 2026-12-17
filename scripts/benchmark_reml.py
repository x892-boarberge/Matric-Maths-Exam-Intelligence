"""Paired optimizer benchmark; does not overwrite historical reports."""
import json
import time
import numpy as np
from scipy.optimize import minimize
from src.tutor.national_research import NationalREML
from src.tutor.reml_calibration import simulate

def main():
    rows=[]
    for seed in range(5):
        paths,y,obs,_=simulate(seed)
        model=NationalREML()
        for p,v,o in zip(paths,y,obs):
            if o:model.add(p,v)
        start=time.perf_counter()
        old=minimize(model.nll,[4.,9.,16.,25.,36.],method="L-BFGS-B",
                     bounds=[(0,None)]*4+[(1e-9,None)])
        old_seconds=time.perf_counter()-start
        start=time.perf_counter()
        new=model.fit()
        new_seconds=time.perf_counter()-start
        gap=abs(old.fun+new["restricted_log_likelihood"])
        rows.append(dict(seed=seed,n=model.n,old_seconds=old_seconds,new_seconds=new_seconds,
                         speedup=old_seconds/new_seconds,likelihood_gap=float(gap),
                         old_converged=bool(old.success),new_converged=new["converged"],
                         max_variance_difference=float(np.max(np.abs(old.x-list(new["variance_components"].values()))))))
    print(json.dumps(dict(rows=rows,synthetic_only=True,population_claim_authorized=False),indent=2))
if __name__=="__main__":main()
