"""Assumption-explicit mean estimation; no causal or population authorization."""
import numpy as np

def adjusted_outcomes(outcomes, observed, propensity, prediction, *, bounds=(0.,100.), shifts=(-20.,-10.,0.,10.,20.)):
    y=np.asarray(outcomes,float)
    o=np.asarray(observed)
    p=np.asarray(propensity,float)
    m=np.asarray(prediction,float)
    lo,hi=map(float,bounds)
    shifts=list(shifts)
    if y.ndim!=1 or not len(y) or any(a.shape!=y.shape for a in (o,p,m)) or o.dtype!=bool:
        raise ValueError("Aligned nonempty vectors and boolean mask required")
    if not np.isfinite([lo,hi]).all() or lo>=hi or not np.isfinite(shifts).all():
        raise ValueError("Invalid sensitivity assumptions")
    if not np.isfinite(y[o]).all() or np.any((y[o]<lo)|(y[o]>hi)):
        raise ValueError("Invalid observed scores")
    if not np.isfinite(p).all() or np.any((p<=0)|(p>1)):
        raise ValueError("Positive participation probabilities required")
    if not np.isfinite(m).all() or np.any((m<lo)|(m>hi)):
        raise ValueError("Invalid outcome predictions")
    n=len(y); missing=int((~o).sum()); total=float(y[o].sum())
    w=1/p[o]
    return dict(n=n,observed=int(o.sum()),coverage=float(o.mean()),
        observed_mean=float(y[o].mean()) if o.any() else None,
        identification_bounds=[(total+missing*lo)/n,(total+missing*hi)/n],
        ipw=float(np.dot(w,y[o])/w.sum()) if o.any() else None,
        aipw=float(m.mean()+np.sum(w*(y[o]-m[o]))/n) if o.any() else None,
        effective_sample_size=float(w.sum()**2/np.dot(w,w)) if o.any() else 0.,
        minimum_propensity=float(p.min()),
        sensitivity=[dict(shift=float(d),mean=float((total+np.clip(m[~o]+d,lo,hi).sum())/n)) for d in shifts],
        assumptions=["MAR conditional on measured covariates","positive participation probability",
                     "AIPW requires valid nuisance estimation; supplied predictions are not verified"],
        population_claim_authorized=False,causal_claim_authorized=False)
