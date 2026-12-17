"""SIRV-01: reproducible synthetic estimator diagnostics, not publication authority."""
import math
import numpy as np
from .national_research import NationalREML,NAMES
from .reml_calibration import simulate
from .research_inference import bootstrap_variances

TRUTH=dict(zip(NAMES,(4.,9.,16.,25.,36.)))

def summarize(runs):
    if not runs or len({r["seed"] for r in runs})!=len(runs):
        raise ValueError("Distinct nonempty simulation runs required")
    total=len(runs)
    result={}
    for k,true in TRUTH.items():
        estimates=[r["estimates"][k] for r in runs if r["estimates"] is not None]
        intervals=[r["intervals"][k] for r in runs if r["intervals"] is not None]
        errors=np.asarray(estimates)-true
        hits=sum(lo<=true<=hi for lo,hi in intervals)
        p=hits/total
        z=1.959963984540054
        den=1+z*z/total
        center=(p+z*z/(2*total))/den
        margin=z*math.sqrt(p*(1-p)/total+z*z/(4*total**2))/den
        result[k]=dict(truth=true,accepted=len(estimates),intervals=len(intervals),
            bias=float(errors.mean()) if len(errors) else None,
            rmse=float(np.sqrt(np.mean(errors**2))) if len(errors) else None,
            boundary_rate=sum(v<1e-6 for v in estimates)/len(estimates) if estimates else None,
            mean_width=float(np.mean([hi-lo for lo,hi in intervals])) if intervals else None,
            unconditional_coverage=p,conditional_coverage=hits/len(intervals) if intervals else None,
            coverage_wilson95=[max(0.,center-margin),min(1.,center+margin)])
    return dict(total=total,components=result,population_claim_authorized=False)

def evaluate_seed(seed,mechanism,*,provinces=9,replicates=199):
    paths,y,obs,_=simulate(seed,provinces,mechanism)
    model=NationalREML()
    for p,v,o in zip(paths,y,obs):
        if o:model.add(p,v)
    fit=model.fit()
    estimates=fit["variance_components"] if fit["converged"] else None
    boot=bootstrap_variances(model,replicates=replicates,seed=seed+1000003) if estimates is not None else {}
    return dict(seed=seed,mechanism=mechanism,provinces=provinces,replicates=replicates,
        observed_fraction=float(obs.mean()),mean_selection_bias=float(y[obs].mean()-y.mean()),
        estimates=estimates,intervals=boot.get("intervals"),bootstrap_failures=boot.get("failures"),
        status="converged" if estimates is not None else "not_converged")
