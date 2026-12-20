"""Synthetic block-randomized binary outcome interval calibration; no production access."""
from __future__ import annotations
import argparse
import hashlib
import json
from pathlib import Path
import platform
import sys
import time
import warnings
import numpy as np
import scipy
from scipy.special import expit
from scipy.stats import norm, t

SOURCE = "400bfcec12d660eef6e2d53b54d0fa79b2a03b86"
DESIGNS = {
    "balanced12": ([20]*12, 0.8, 0.0, 0.0),
    "few4": ([8,12,24,60], 1.2, 0.6, 0.55),
    "unequal12": ([8,10,12,14,16,20,28,36,44,56,80,120], 1.2, 0.5, 0.55),
    "dominant6": ([8,10,12,16,20,180], 1.2, 0.8, 0.55),
    "many40": ([8,16,24,40,64]*8, 1.2, 0.6, 0.55),
}
REGIMES = ("sharp_null", "heterogeneous_alternative")
SCENARIOS = ("complete", "MCAR", "MAR", "MNAR")
METHODS = ("observed_wald", "observed_school_t", "weighted_neyman_z", "weighted_neyman_t", "observed_school_equal_t")
R = 1000
Z = float(norm.ppf(.975))

def seeds(design, regime, n=R):
    start=2026140000+list(DESIGNS).index(design)*10000+REGIMES.index(regime)*2000
    return np.arange(start,start+n,dtype=np.int64)

def generate(design, regime, n=R):
    sizes, sigma, tau, size_link=DESIGNS[design]
    if regime not in REGIMES or n<1 or n>R: raise ValueError("invalid regime or trial count")
    sizes=np.array(sizes); g=len(sizes); N=sum(sizes)
    school=np.repeat(np.arange(g),sizes)
    log_size=np.log(sizes)-np.mean(np.log(sizes))
    starts=np.r_[0,np.cumsum(sizes)]
    a=np.empty((n,N),bool); b=a.copy(); assigned=a.copy()
    pmar=np.empty((n,N)); pmnar=pmar.copy(); masks={k:np.empty((n,N),bool) for k in SCENARIOS}
    for r,seed in enumerate(seeds(design,regime,n)):
        rng=np.random.default_rng(int(seed))
        prior=rng.normal(size=N); inst=rng.normal(size=g); shift=rng.normal(size=g)
        eta=-.8+.55*prior+sigma*inst[school]
        delta=0 if regime=="sharp_null" else (.40+tau*shift+size_link*log_size)[school]
        u=rng.random(N); a[r]=u<expit(eta); b[r]=u<expit(eta+delta)
        for j,m in enumerate(sizes):
            assigned[r,starts[j]:starts[j+1]]=rng.permutation(np.r_[np.zeros(m//2,bool),np.ones(m//2,bool)])
        y=np.where(assigned[r],b[r],a[r])
        pmar[r]=np.clip(expit(.8+.7*prior+.45*inst[school]),.08,.97)
        pmnar[r]=np.clip(expit(.4+1.5*y-1.4*assigned[r]+.45*inst[school]),.08,.97)
        for i,(key,p) in enumerate(zip(SCENARIOS,(1.,.7,pmar[r],pmnar[r]))):
            masks[key][r]=np.random.default_rng(int(seed)+100000*(i+1)).random(N)<p
    return sizes,a,b,assigned,masks,pmar,pmnar

def divide(x,y):
    x=np.asarray(x,float); y=np.asarray(y,float)
    return np.divide(x,y,out=np.full(np.broadcast_shapes(x.shape,y.shape),np.nan),where=y>0)

def interval(point, var, critical, eligible=True):
    point=np.asarray(point,float); var=np.asarray(var,float)
    ok=np.isfinite(point)&np.isfinite(var)&(var>0)&eligible
    se=np.sqrt(np.where(ok,var,np.nan)); lo=np.where(ok,point-critical*se,np.nan); hi=np.where(ok,point+critical*se,np.nan)
    return np.column_stack([point,lo,hi])

def estimators(sizes,assigned,y,observed,pwork):
    """Rows = independent trials; all arrays same shape. pwork is prespecified, not fitted."""
    sizes=np.asarray(sizes)
    if (assigned.ndim!=2 or any(x.shape!=assigned.shape for x in (y,observed,pwork))
        or sum(sizes)!=assigned.shape[1] or len(sizes)<2 or np.any(sizes<4) or np.any(sizes%2)
        or np.any(~np.isfinite(pwork)) or np.any((pwork<=0)|(pwork>1))):
        raise ValueError("invalid design or probabilities")
    if any(x.dtype!=bool for x in (assigned,y,observed)): raise ValueError("boolean membership/outcome/observation required")
    N=sum(sizes); G=len(sizes); r=len(assigned); starts=np.r_[0,np.cumsum(sizes)]
    m_b=assigned&observed; m_a=~assigned&observed
    nb=m_b.sum(1); na=m_a.sum(1); sb=(m_b&y).sum(1); sa=(m_a&y).sum(1)
    rb=divide(sb,nb); ra=divide(sa,na); point=rb-ra
    # Unbiased sample variance of a binary variable divided by n = p(1-p)/(n-1).
    vw=divide(rb*(1-rb),nb-1)+divide(ra*(1-ra),na-1)
    vcluster=np.zeros(r); vblock=np.zeros(r); ht=np.zeros(r); ed=np.zeros((r,G))
    z=(observed&y)/pwork
    crit=float(t.ppf(.975,G-1))
    for j,m in enumerate(sizes):
        sl=slice(starts[j],starts[j+1])
        bj=assigned[:,sl]; zj=z[:,sl]; yj=y[:,sl]; bm=m_b[:,sl]; am=m_a[:,sl]
        if np.any(bj.sum(1)!=m//2): raise ValueError("block allocation must be balanced")
        n_b=bm.sum(1); n_a=am.sum(1); s_b=(bm&yj).sum(1); s_a=(am&yj).sum(1)
        score=divide(s_b-rb*n_b,nb)-divide(s_a-ra*n_a,na)
        vcluster+=score**2
        ed[:,j]=divide(s_b,n_b)-divide(s_a,n_a)
        half=m//2
        zb=(zj*bj).sum(1); za=(zj*~bj).sum(1)
        vb=np.maximum(0,((zj*zj*bj).sum(1)-zb*zb/half)/(half-1))
        va=np.maximum(0,((zj*zj*~bj).sum(1)-za*za/half)/(half-1))
        w=m/N; ht+=w*(zb-za)/half; vblock+=w*w*(vb+va)/half
    eq=ed.mean(1); veq=ed.var(1,ddof=1)/G
    ans={
      "observed_wald":interval(point,vw,Z,(nb>=2)&(na>=2)),
      "observed_school_t":interval(point,vcluster*G/(G-1),crit,(nb>=2)&(na>=2)),
      "weighted_neyman_z":interval(ht,vblock,Z),
      "weighted_neyman_t":interval(ht,vblock,crit),
      "observed_school_equal_t":interval(eq,veq,crit),
    }
    half=N//2; bounds=np.column_stack([(sb-(sa+half-na))/half, (sb+half-nb-sa)/half])
    return ans,np.column_stack([na,nb,sa,sb]),bounds

def metrics(values,truth):
    point,lo,hi=values.T
    ok=np.isfinite(lo)&np.isfinite(hi); valid_point=np.isfinite(point)
    covered=ok&(lo-1e-12<=truth)&(truth<=hi+1e-12)
    rejected=ok&((lo>0)|(hi<0))
    n=len(truth); k=int(ok.sum()); q=int(covered.sum()); p=q/k if k else None
    errors=point[valid_point]-truth[valid_point]
    def mean(a): return float(np.mean(a)) if len(a) else None
    return {
        "attempted":n, "intervals_estimable":k, "point_estimates_available":int(valid_point.sum()),
        "covered":q, "coverage_all":q/n, "coverage_estimable":p,
        "coverage_mcse_estimable":float(np.sqrt(p*(1-p)/k)) if k else None,
        "zero_rejected":int(rejected.sum()), "rejection_all":float(rejected.mean()),
        "rejection_estimable":float(rejected.sum()/k) if k else None,
        "mean_estimate":mean(point[valid_point]), "bias":mean(errors), "rmse":float(np.sqrt(np.mean(errors**2))) if len(errors) else None,
        "mean_width":mean((hi-lo)[ok]), "intervals_outside_risk_range":int((ok&((lo< -1)|(hi>1))).sum()),
        "descriptive_screen":bool(k/n>=.99 and p is not None and .93<=p<=.97),
    }

def jsonable(a):
    if isinstance(a,dict): return {k:jsonable(v) for k,v in a.items()}
    if isinstance(a,(list,tuple,np.ndarray)): return [jsonable(v) for v in a]
    if isinstance(a,(np.floating,float)): return float(a) if np.isfinite(a) else None
    if isinstance(a,np.integer): return int(a)
    if isinstance(a,np.bool_): return bool(a)
    return a

def encoded(obj):
    return (json.dumps(jsonable(obj),sort_keys=True,separators=(",",":"),allow_nan=False)+"\n").encode()

def run_cell(design,regime,n=R,raw=None):
    sizes,a,b,assigned,masks,pmar,pmnar=generate(design,regime,n)
    N=sum(sizes); G=len(sizes); starts=np.r_[0,np.cumsum(sizes)]
    effect=b.astype(int)-a.astype(int)
    learner_truth=effect.mean(1)
    school_truth=np.column_stack([effect[:,starts[j]:starts[j+1]].mean(1) for j in range(G)]).mean(1)
    y=np.where(assigned,b,a)
    complete_ref=((y&assigned).sum(1)-(y&~assigned).sum(1))/(N//2)
    scen={}
    for key in SCENARIOS:
        p=np.ones_like(pmar) if key=="complete" else np.full_like(pmar,.7) if key=="MCAR" else pmar
        ans,counts,bounds=estimators(sizes,assigned,y,masks[key],p)
        valid=(bounds[:,0]-1e-12<=complete_ref)&(complete_ref<=bounds[:,1]+1e-12)
        if not np.all(valid): raise AssertionError("missingness bound must contain full realized contrast")
        scen[key]=dict(methods=ans, counts=counts,bounds=bounds)
    digest=hashlib.sha256(); sentinels=[]
    for i,seed in enumerate(seeds(design,regime,n)):
        row=dict(seed=int(seed),learner_truth=learner_truth[i],school_truth=school_truth[i],complete_ref=complete_ref[i],scenarios={})
        for key,s in scen.items():
            row["scenarios"][key]=dict(counts=s["counts"][i],bounds=s["bounds"][i],methods={k:v[i] for k,v in s["methods"].items()})
        line=encoded(row);digest.update(line)
        if raw is not None: raw.write(line)
        if i<2: sentinels.append(jsonable(row))
    result=dict(design=design,regime=regime,origin="synthetic",n_trials=n,school_sizes=sizes.tolist(),learners_per_trial=int(N),
                seed_first=int(seeds(design,regime,n)[0]),seed_last=int(seeds(design,regime,n)[-1]),
                mean_learner_truth=float(learner_truth.mean()),mean_school_truth=float(school_truth.mean()),
                learner_truth_quantiles=np.quantile(learner_truth,[.05,.5,.95]).tolist(),
                learner_truth_positive=int((learner_truth>0).sum()),learner_truth_negative=int((learner_truth<0).sum()),
                mean_complete_assigned_contrast=float(complete_ref.mean()),raw_jsonl_sha256=digest.hexdigest(),sentinels=sentinels,scenarios={})
    for key,s in scen.items():
        counts=s["counts"]; bounds=s["bounds"]
        result["scenarios"][key]=dict(A_observed=float(counts[:,0].mean()/(N//2)),B_observed=float(counts[:,1].mean()/(N//2)),
           mean_missingness_bound_width=float(np.mean(bounds[:,1]-bounds[:,0])),bounds_contain_complete=int(n),
           methods={k:metrics(v,school_truth if k=="observed_school_equal_t" else learner_truth) for k,v in s["methods"].items()})
    return result

def main():
    p=argparse.ArgumentParser(description=__doc__);p.add_argument("--output",required=True,type=Path)
    p.add_argument("--raw-dir",type=Path,help="optional directory for raw per-cell JSONL (must not exist)")
    args=p.parse_args()
    args.output.mkdir(parents=True,exist_ok=False)
    if args.raw_dir: args.raw_dir.mkdir(parents=True,exist_ok=False)
    start=time.perf_counter(); cells=[]
    for d in DESIGNS:
        for r in REGIMES:
            name=d+"__"+r
            if args.raw_dir:
                with (args.raw_dir/(name+".jsonl")).open("xb") as raw: result=run_cell(d,r,raw=raw)
            else: result=run_cell(d,r)
            path=args.output/(name+".json")
            path.write_bytes((json.dumps(jsonable(result),indent=2,sort_keys=True,allow_nan=False)+"\n").encode())
            cells.append(dict(name=name,sha256=hashlib.sha256(path.read_bytes()).hexdigest(),raw_jsonl_sha256=result["raw_jsonl_sha256"]))
            print(f"{name}: {R} independent trials complete",flush=True)
    meta=dict(protocol="MM-IE-02",source_sha=SOURCE,origin="synthetic",independent_trials=len(cells)*R,paired_scenario_analyses=len(cells)*R*len(SCENARIOS),
              interval_attempts=len(cells)*R*len(SCENARIOS)*len(METHODS),python=sys.version,numpy=np.__version__,scipy=scipy.__version__,platform=platform.platform(),
              elapsed_seconds=time.perf_counter()-start,cells=cells,real_causal_effect_authorized=False,population_claim_authorized=False,mastery_policy_change_authorized=False)
    (args.output/"manifest.json").write_text(json.dumps(meta,indent=2,sort_keys=True)+"\n")
if __name__=="__main__": main()
