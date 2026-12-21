"""Synthetic measurement study; never imported by operational scoring."""
import argparse
import hashlib
import json
from pathlib import Path

import numpy as np

SEED = 20262104
Z = 1.959963984540054
DESIGNS = {"balanced12": [24]*12, "unequal4": [8,12,32,144], "large32": [40]*32}
# Array order: arm, domain, sensitivity/specificity.
RATES = {
    "perfect": [[[1,1]]*2]*2,
    "homogeneous": [[[.90,.94]]*2]*2,
    "differential": [[[.85,.95]]*2, [[.95,.75]]*2],
    "domain_specific": [[[.90,.95],[.78,.90]], [[.94,.70],[.78,.96]]],
    "weak": [[[.55,.55]]*2]*2,
}
RATES["transport_shift"] = RATES["domain_specific"]
RATES["abstention"] = RATES["domain_specific"]
METHODS = ("naive","oracle","pooled50","arm50","cell50","cell200","cell50_no_audit_variance")


def cohort(sizes, effect, rng):
    """Return block sizes, latent outcomes, assigned arm, and true finite ATE."""
    sizes = np.asarray(sizes)
    if np.any(sizes < 8) or np.any(sizes % 4):
        raise ValueError("school sizes must be >=8 and divisible by four")
    n = np.repeat(sizes//2, 2)
    block = np.repeat(np.arange(len(n)), n)
    p = 1/(1+np.exp(-(np.repeat(rng.normal(0,.8,len(sizes)),2)
                      + np.tile([.3,-.3],len(sizes)))))
    p = np.clip(p,.08,.85)[block]
    u = rng.random(n.sum())
    y0, y1 = u < p, u < p+effect
    arm = np.concatenate([rng.permutation(np.repeat([0,1], k//2)) for k in n])
    return n, block, arm, np.where(arm==1,y1,y0), float(y1.mean()-y0.mean())


def block_stats(n, block, arm, measured):
    """Complete data only. Columns A, B; block-level proportion and sampling variance."""
    k = n[:,None]/2
    hits = np.bincount(block*2+arm,weights=measured,minlength=2*len(n)).reshape(-1,2)
    q = hits/k
    return q, q*(1-q)/(k-1)


def group_map(level):
    # group labels by arm/domain
    return {"pooled": np.zeros((2,2),int),
            "arm": np.repeat(np.arange(2)[:,None],2,axis=1),
            "cell": np.arange(4).reshape(2,2)}[level]


def audit_estimates(counts, per_class, groups):
    """Each audit group pools independent binomial trials, known positives/negatives separately."""
    labels = np.unique(groups)
    totals = np.array([counts[groups==g].sum(axis=0) for g in labels])
    denom = np.array([(groups==g).sum()*per_class for g in labels])[:,None]
    r = totals/denom
    return r, r*(1-r)/denom


def interval(n, q, v, rates, audit_var, groups, *, guard=True):
    """Return estimate, CI and physical-range flag, or None for weak discrimination."""
    rates, audit_var = np.asarray(rates), np.asarray(audit_var)
    j = rates.sum(axis=1)-1
    if (not np.isfinite(rates).all() or np.any((rates<0)|(rates>1)) or
        np.any(j <= 0) or (guard and np.any(j-Z*np.sqrt(audit_var.sum(axis=1)) <= .20))):
        return None
    g = groups[:,np.arange(len(n))%2].T
    J = j[g]
    p = (q+rates[g,1]-1)/J
    w = n[:,None]/n.sum()*np.array([-1.,1.])
    est = np.sum(w*p)
    variance = np.sum(w*w*v/(J*J))
    # The same estimated sensitivity/specificity may affect multiple block/arm rates.
    # Sum derivatives before squaring to retain shared-audit covariance.
    for idx in range(len(j)):
        use = g==idx
        d_se = np.sum((-w*p/J)[use])
        d_sp = np.sum((w*(1-p)/J)[use])
        variance += d_se*d_se*audit_var[idx,0]+d_sp*d_sp*audit_var[idx,1]
    margin = Z*np.sqrt(variance)
    arm_rates = np.sum(n[:,None]/n.sum()*p,axis=0)
    invalid = bool(np.any((arm_rates<0)|(arm_rates>1)))
    return [float(est),float(est-margin),float(est+margin),invalid]


def abstention_bounds(n, block, arm, measured, assessed):
    """Bounds on realized assigned measured difference, not a causal latent contrast."""
    shape = (len(n),2)
    idx = block*2+arm
    h = np.bincount(idx,weights=measured&assessed,minlength=2*len(n)).reshape(shape)
    a = np.bincount(idx,weights=assessed,minlength=2*len(n)).reshape(shape)
    k = n[:,None]/2
    w = n/n.sum()
    lo, hi = h/k, (h+k-a)/k
    obs = None if np.any(a==0) else float(w@(h[:,1]/a[:,1]-h[:,0]/a[:,0]))
    return {"observed_only":obs,"bounds":[float(w@(lo[:,1]-hi[:,0])),float(w@(hi[:,1]-lo[:,0]))],
            "assessability":[float(x) for x in (a.sum(axis=0)/k.sum())]}


def one(sizes, effect, rng):
    n,b,a,y,truth = cohort(sizes,effect,rng)
    d = b%2
    # Shared uniforms across regimes improve paired comparison; audits independent of cohort.
    u, r = rng.random(len(y)), rng.random(len(y))
    out = {"truth":truth,"scenarios":{}}
    for name, values in RATES.items():
        rates = np.asarray(values)
        measured = u < np.where(y,rates[a,d,0],1-rates[a,d,1])
        if name=="abstention":
            assessed = r < np.where(y,.95,np.where(a==0,.75,.45))
            out["scenarios"][name] = abstention_bounds(n,b,a,measured,assessed)
            continue
        q,v = block_stats(n,b,a,measured)
        audit_rates = np.asarray(RATES["homogeneous"] if name=="transport_shift" else values)
        c50 = rng.binomial(50,audit_rates)
        c200 = c50+rng.binomial(150,audit_rates)
        scenarios = {
            "naive": interval(n,q,v,np.ones((1,2)),np.zeros((1,2)),group_map("pooled")),
            "oracle": interval(n,q,v,rates.reshape(4,2),np.zeros((4,2)),group_map("cell"),guard=False),
        }
        for method,level,k in (("pooled50","pooled",50),("arm50","arm",50),
                               ("cell50","cell",50),("cell200","cell",200)):
            groups = group_map(level)
            ar,av = audit_estimates(c50 if k==50 else c200,k,groups)
            scenarios[method] = interval(n,q,v,ar,av,groups)
            if method=="cell50":
                # Equivalent refusal rule; only propagate variance differently.
                scenarios["cell50_no_audit_variance"] = (None if scenarios[method] is None
                    else interval(n,q,v,ar,np.zeros_like(av),groups))
        out["scenarios"][name] = scenarios
    return out


def summarize(rows, name, method, effect):
    returned = [(row["truth"],row["scenarios"][name][method]) for row in rows
                if row["scenarios"][name][method] is not None]
    n=len(rows); k=len(returned)
    z={"returned":k,"refused":n-k,"coverage_all":0.,"null_reject_all":0. if effect==0 else None}
    if not k:
        return z
    actual=np.asarray([x[0] for x in returned]); r=np.asarray([x[1] for x in returned])
    diff=r[:,0]-actual
    cover=(r[:,1]<=actual)&(r[:,2]>=actual)
    reject=(r[:,1]>0)|(r[:,2]<0)
    z.update(bias=float(diff.mean()),rmse=float(np.sqrt(np.mean(diff**2))),
             coverage_returned=float(cover.mean()),coverage_all=float(cover.sum()/n),
             mean_width=float(np.mean(r[:,2]-r[:,1])),out_of_range=int(r[:,3].sum()),
             null_reject_returned=float(reject.mean()) if effect==0 else None,
             null_reject_all=float(reject.sum()/n) if effect==0 else None)
    return z


def run_cell(design, effect, reps, seed):
    rng=np.random.default_rng(seed)
    rows=[one(DESIGNS[design],effect,rng) for _ in range(reps)]
    raw="".join(json.dumps(r,sort_keys=True,allow_nan=False)+"\n" for r in rows).encode()
    results={name:{method:summarize(rows,name,method,effect) for method in METHODS}
             for name in RATES if name!="abstention"}
    abst=[row["scenarios"]["abstention"] for row in rows]
    observed=[r["observed_only"] for r in abst if r["observed_only"] is not None]
    results["abstention"]={"mean_assessability":np.mean([r["assessability"] for r in abst],axis=0).tolist(),
        "mean_bounds":np.mean([r["bounds"] for r in abst],axis=0).tolist(),
        "observed_only_available":len(observed),"mean_observed_only":float(np.mean(observed)) if observed else None}
    return {"design":design,"effect_probability_shift":effect,"replicates":reps,"seed":seed,
            "mean_finite_truth":float(np.mean([row["truth"] for row in rows])),
            "raw_sha256":hashlib.sha256(raw).hexdigest(),"scenarios":results},raw


def main():
    parser=argparse.ArgumentParser()
    parser.add_argument("--output",type=Path,required=True)
    parser.add_argument("--raw-dir",type=Path,required=True)
    parser.add_argument("--replicates",type=int,default=500)
    args=parser.parse_args()
    if args.replicates<1: parser.error("replicates must be positive")
    args.raw_dir.mkdir(parents=True,exist_ok=True)
    cells=[]
    for i,design in enumerate(DESIGNS):
        for j,effect in enumerate((0.,.08)):
            cell,raw=run_cell(design,effect,args.replicates,SEED+100*i+j)
            (args.raw_dir/f"{design}_{j}.jsonl").write_bytes(raw)
            cells.append(cell)
    args.output.write_text(json.dumps({"seed":SEED,"numpy":np.__version__,"cells":cells},
                     sort_keys=True,indent=2,allow_nan=False)+"\n",encoding="utf-8")


if __name__=="__main__":
    main()
