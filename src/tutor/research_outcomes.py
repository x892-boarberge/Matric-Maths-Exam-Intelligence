"""Conditional research estimators, not causal or publication decisions."""
import numpy as np
from scipy.special import expit
from scipy.optimize import minimize
from scipy.sparse import csr_matrix

def adjusted_mean(strata, outcomes):
    """Poststratification under within-stratum MAR; refuse empty observed strata."""
    if len(strata)!=len(outcomes) or not len(strata):
        raise ValueError("Aligned nonempty roster required")
    groups={}
    for key,y in zip(strata,outcomes):
        g=groups.setdefault(key,[0,0,0.])
        g[0]+=1
        if y is not None:
            y=float(y)
            if not np.isfinite(y): raise ValueError("Nonfinite outcome")
            g[1]+=1; g[2]+=y
    unsupported=[k for k,g in groups.items() if not g[1]]
    return dict(estimate=None if unsupported else sum(n*s/m for n,m,s in groups.values())/len(strata),
                unsupported_strata=unsupported,assumption="within_stratum_MAR",
                population_claim_authorized=False)

def paired_change(records):
    """One baseline and one followup per learner, missing followup retained."""
    groups={}
    for learner,occasion,value in records:
        if occasion not in ("baseline","followup") or not np.isfinite(value):
            raise ValueError("Invalid paired observation")
        g=groups.setdefault(learner,{})
        if occasion in g: raise ValueError("Duplicate occasion")
        g[occasion]=float(value)
    baseline=[g for g in groups.values() if "baseline" in g]
    changes=[g["followup"]-g["baseline"] for g in baseline if "followup" in g]
    return dict(baseline_n=len(baseline),paired_n=len(changes),missing_followup=len(baseline)-len(changes),
                mean_change=float(np.mean(changes)) if changes else None,
                causal_effect_authorized=False,population_claim_authorized=False)

def binary_nested_map(paths,outcomes,variances=(4.,4.,4.,4.)):
    """Penalized conditional logistic random intercepts with specified prior variances.
    Not marginal maximum likelihood; variance components are not estimated.
    """
    y=np.asarray(outcomes,float)
    if y.ndim!=1 or len(y)!=len(paths) or not len(y) or not np.isin(y,[0,1]).all():
        raise ValueError("Aligned binary outcomes required")
    if len(variances)!=4 or any(not np.isfinite(v) or v<=0 for v in variances):
        raise ValueError("Positive prior variances required")
    ids={}; rows=[]; cols=[]; penalty=[0.]
    for i,path in enumerate(paths):
        if len(path)!=4: raise ValueError("Four-level path required")
        rows.append(i);cols.append(0)
        for d,v in enumerate(variances,1):
            key=tuple(path[:d])
            if key not in ids:
                ids[key]=len(penalty);penalty.append(1/v)
            rows.append(i);cols.append(ids[key])
    X=csr_matrix((np.ones(len(rows)),(rows,cols)),shape=(len(y),len(penalty)))
    penalty=np.asarray(penalty)
    if len(set(y))<2: return dict(status="constant_outcome",population_claim_authorized=False)
    def objective(b):
        eta=X@b
        return float(np.sum(np.logaddexp(0,eta)-y*eta)+.5*np.dot(penalty,b*b)), X.T@(expit(eta)-y)+penalty*b
    fit=minimize(objective,np.zeros(len(penalty)),jac=True,method="L-BFGS-B")
    return dict(status="conditional_map" if fit.success else "not_converged",
                intercept=float(fit.x[0]) if fit.success else None,
                effects={k:float(fit.x[i]) for k,i in ids.items()} if fit.success else {},
                population_claim_authorized=False)
