"""Synthetic research controls; never authorize population claims."""
import numpy as np
from scipy.linalg import cho_factor, cho_solve
from scipy.optimize import minimize

def province_profile(outcomes, paths, grid):
    """Profile restricted likelihood at fixed provincial variances.
    Dense blocks are intended for controlled experiments, not national deployment.
    """
    y = np.asarray(outcomes, float)
    if y.ndim != 1 or len(y)!=len(paths) or not np.isfinite(y).all():
        raise ValueError("Aligned finite outcomes required")
    if any(len(p)!=4 for p in paths):
        raise ValueError("Four-level paths required")
    groups = {}
    for i,p in enumerate(paths):
        groups.setdefault(p[0], []).append(i)
    if len(groups)<2 or max(map(len,groups.values()))>500:
        raise ValueError("Profile requires replicated provinces and blocks <=500")
    blocks=[]
    for ids in groups.values():
        pp=[paths[i] for i in ids]
        kernels=[np.array([[a[:d]==b[:d] for b in pp] for a in pp],float)
                 for d in (2,3,4)]
        blocks.append((y[ids],np.ones(len(ids)),kernels+[np.eye(len(ids))]))
    def objective(logv, province):
        v=np.exp(logv)
        a=b=c=ld=0.
        for yy,one,k in blocks:
            cov=province+sum(t*m for t,m in zip(v,k))
            cf=cho_factor(cov)
            iy=cho_solve(cf,yy)
            io=cho_solve(cf,one)
            a+=one@io
            b+=one@iy
            c+=yy@iy
            ld+=2*np.log(np.diag(cf[0])).sum()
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
