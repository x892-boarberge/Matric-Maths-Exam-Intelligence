"""Synthetic research controls; never authorize population claims."""
import numpy as np
from scipy.optimize import minimize

def province_profile(outcomes, paths, grid):
    """Profile restricted likelihood at fixed provincial variances.
    Nested sufficient statistics avoid dense covariance matrices.
    """
    y = np.asarray(outcomes, float)
    if y.ndim != 1 or len(y)!=len(paths) or not np.isfinite(y).all():
        raise ValueError("Aligned finite outcomes required")
    if any(len(p)!=4 for p in paths):
        raise ValueError("Four-level paths required")
    # Sufficient statistics at classroom leaves, then rank-one updates
    # up the tree. No observation-by-observation covariance matrices.
    from collections import defaultdict
    tree = defaultdict(lambda: [0,0.,0.])
    for value,p in zip(y,paths):
        t=tree[tuple(p)]
        t[0]+=1; t[1]+=value; t[2]+=value*value
    if len({p[0] for p in tree})<2:
        raise ValueError("Replicated provinces required")
    def objective(logv, province):
        district,school,classroom,residual=np.exp(logv)
        def update(t,v):
            a,b,c,ld=t
            den=1+v*a
            return np.array([a/den,b/den,c-v*b*b/den,ld+np.log1p(v*a)])
        level={p:update((n/residual,s/residual,q/residual,n*np.log(residual)),classroom)
               for p,(n,s,q) in tree.items()}
        for variance in (school,district,province):
            parents=defaultdict(lambda:np.zeros(4))
            for p,t in level.items():
                parents[p[:-1]]+=t
            level={p:update(t,variance) for p,t in parents.items()}
        a,b,c,ld=sum(level.values())
        return .5*(ld+np.log(a)+max(0,c-b*b/a)+(len(y)-1)*np.log(2*np.pi))
    rows=[]
    for p in grid:
        if not np.isfinite(p) or p<0:
            raise ValueError("Nonnegative finite profile grid required")
        fit=minimize(objective,np.log([9,16,25,36]),args=(p,),
                     method="L-BFGS-B",bounds=[(-16,16)]*4)
        rows.append(dict(province_variance=float(p),converged=bool(fit.success),
                         restricted_log_likelihood=-float(fit.fun),
                         nuisance_variances=dict(zip(("district","school","classroom","residual"),map(float,np.exp(fit.x))))))
    return dict(profile=rows,population_claim_authorized=False)

def simulate(seed, provinces=9, mechanism="MCAR"):
    """Unequal nested populations with explicit observed covariate for MAR."""
    if mechanism not in ("MCAR","MAR","MNAR") or provinces<2:
        raise ValueError("Invalid simulation design")
    rng=np.random.default_rng(seed)
    paths=[]; y=[]; observed=[]; covariate=[]
    for p in range(provinces):
        u=rng.normal(0,2)
        for d in range(2+p%3):
            v=rng.normal(0,3)
            for s in range(2+d%2):
                w=rng.normal(0,4)
                for c in range(2+s%2):
                    z=rng.normal(0,5)
                    for i in range(4+3*c):
                        x=int(rng.integers(0,2))
                        score=50+u+v+w+z+rng.normal(0,6)
                        prob=.25 if mechanism=="MCAR" else (.1+.3*x if mechanism=="MAR" else (.4 if score<50 else .1))
                        paths.append(tuple(map(str,(p,d,s,c))))
                        y.append(score); covariate.append(x)
                        observed.append(rng.random()>=prob)
    return paths,np.array(y),np.array(observed),np.array(covariate)

def calibrate(seeds, *, provinces=9, mechanism="MCAR"):
    from .historical_research_store import fit_nested_gaussian
    seeds=list(seeds)
    if not seeds or len(set(seeds))!=len(seeds):
        raise ValueError("Distinct simulation seeds required")
    truth=dict(province=4,district=9,school=16,classroom=25,residual=36)
    errors={k:[] for k in truth}; statuses={}; runs=[]
    for seed in seeds:
        paths,y,obs,x=simulate(seed,provinces,mechanism)
        result=fit_nested_gaussian(y[obs],[p for p,o in zip(paths,obs) if o])
        status=result["status"]
        statuses[status]=statuses.get(status,0)+1
        runs.append(dict(seed=seed,status=status,coverage=float(obs.mean()),
                         observed_mean=float(y[obs].mean()),full_mean=float(y.mean())))
        if status=="conditional_reml_fit":
            for k,v in truth.items():
                errors[k].append(result["variance_components"][k]-v)
    return dict(runs=runs,status_counts=statuses,mechanism=mechanism,
                conditional_on_accepted_fits={k:dict(n=len(e),bias=float(np.mean(e)) if e else None,
                rmse=float(np.sqrt(np.mean(np.square(e)))) if e else None) for k,e in errors.items()},
                population_claim_authorized=False)
