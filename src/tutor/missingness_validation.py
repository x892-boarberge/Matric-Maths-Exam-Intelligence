"""SIRV-02: outcome-associated participation controls and stratified estimation."""
import numpy as np
from .reml_calibration import simulate

def participation_control(seed,mechanism,provinces=9):
    if mechanism not in ("MCAR","MAR","MNAR"):
        raise ValueError("Unknown mechanism")
    paths,y,_,x=simulate(seed,provinces,"MCAR")
    # Observed binary prior-achievement proxy changes expected outcome.
    y=y+10*x
    rng=np.random.default_rng(seed+2000003)
    probability=np.full(len(y),.75) if mechanism=="MCAR" else (
        np.where(x==1,.9,.4) if mechanism=="MAR" else np.where(y>=55,.9,.4))
    observed=rng.random(len(y))<probability
    return paths,y,x,observed

def stratified_estimate(y,x,observed):
    y=np.asarray(y,float);x=np.asarray(x);observed=np.asarray(observed)
    if y.ndim!=1 or x.shape!=y.shape or observed.shape!=y.shape or observed.dtype!=bool or not len(y):
        raise ValueError("Aligned nonempty arrays and boolean observation mask required")
    if not np.isfinite(y[observed]).all() or not np.isin(x,[0,1]).all():
        raise ValueError("Invalid observed outcomes or strata")
    cells=[]; estimate=0.
    for k in (0,1):
        mask=x==k;n=int(mask.sum());m=int((mask&observed).sum())
        mean=float(y[mask&observed].mean()) if m else None
        cells.append(dict(stratum=k,enrolled=n,observed=m,mean=mean))
        if m:estimate+=n/len(y)*mean
    supported=all(c["observed"] or not c["enrolled"] for c in cells)
    return dict(adjusted_mean=estimate if supported else None,
                observed_mean=float(y[observed].mean()) if observed.any() else None,
                coverage=float(observed.mean()),cells=cells,
                assumption="within_stratum_mean_exchangeability",population_claim_authorized=False)

def compare_missingness(seeds,mechanism):
    seeds=list(seeds)
    if not seeds or len(set(seeds))!=len(seeds):raise ValueError("Distinct seeds required")
    rows=[]
    for seed in seeds:
        _,y,x,o=participation_control(seed,mechanism)
        r=stratified_estimate(y,x,o)
        truth=float(y.mean())
        rows.append(dict(seed=seed,truth=truth,**r))
    metrics={}
    for key in ("observed_mean","adjusted_mean"):
        errors=np.array([r[key]-r["truth"] for r in rows if r[key] is not None])
        metrics[key]=dict(available=len(errors),bias=float(errors.mean()) if len(errors) else None,
                          rmse=float(np.sqrt(np.mean(errors**2))) if len(errors) else None)
    return dict(mechanism=mechanism,total=len(rows),metrics=metrics,population_claim_authorized=False)
