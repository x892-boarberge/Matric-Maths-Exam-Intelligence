"""Pre-specified synthetic calibration study. No operational learner data."""
from __future__ import annotations
from collections import Counter
from concurrent.futures import ProcessPoolExecutor, as_completed
import argparse
import hashlib
import json
import math
import os
from pathlib import Path
import platform
import sys
import time

import numpy as np
import scipy
from scipy.special import expit
from scipy.stats import norm
from src.tutor.hierarchical_regression import HierarchicalREML

SOURCE_SHA = "b8fc7209984a0625920dbb5f1e8151a501070d81"
COLUMNS = ("prior","practice","classroom_context")
TRUTH = dict(zip(COLUMNS,(2.,-1.25,.75)))
STANDARD = dict(province=1.5,district=1.,school=1.,classroom=1.,residual=2.)
HIGH = dict(province=4.,district=3.,school=6.,classroom=3.,residual=1.5)
SCENARIOS = {
    "balanced_complete": ("balanced","complete","fixed",2026123001),
    "unequal_complete": ("unequal","complete","fixed",2026124001),
    "unequal_MCAR": ("unequal","MCAR","fixed",2026124001),
    "unequal_MAR": ("unequal","MAR","fixed",2026124001),
    "unequal_MNAR": ("unequal","MNAR","fixed",2026124001),
    "sparse_high_fixed": ("sparse","complete","fixed",2026125001),
    "sparse_high_random": ("sparse","complete","random",2026125001),
}
N = 100
Z = float(norm.ppf(.975))

def generate(seed, profile):
    if profile not in ("balanced","unequal","sparse"):
        raise ValueError("unknown profile")
    rng=np.random.default_rng(seed)
    v=HIGH if profile=="sparse" else STANDARD
    paths=[]; xs=[]; ys=[]
    def effect(label):
        return rng.normal(scale=math.sqrt(v[label]))
    for p in range(4 if profile=="sparse" else 9):
        a=effect("province")
        for d in range(2):
            b=effect("district")
            nschools=int(rng.integers(1,4)) if profile=="unequal" else 2
            for s in range(nschools):
                c=effect("school")
                nclasses=int(rng.integers(1,4)) if profile=="unequal" else 2
                # Size is independent of latent effects. Shared school size introduces imbalance.
                target=int(rng.integers(4,19)) if profile=="unequal" else 8
                for k in range(nclasses):
                    u=effect("classroom"); context=rng.normal()
                    if profile=="unequal":
                        size=int(np.clip(target+rng.integers(-3,4),3,20))
                    elif profile=="sparse":
                        size=int(rng.integers(3,6))
                    else:
                        size=8
                    for _ in range(size):
                        prior,noise=rng.normal(size=2)
                        practice=.35*prior+math.sqrt(1-.35**2)*noise
                        y=50+2*prior-1.25*practice+.75*context+a+b+c+u+effect("residual")
                        paths.append(tuple(map(str,(p,d,s,k))))
                        xs.append((prior,practice,context)); ys.append(y)
    return paths,np.asarray(xs),np.asarray(ys),dict(v)

def mask_for(seed, mechanism, paths,x,y):
    if mechanism=="complete": return np.ones(len(y),bool)
    if mechanism=="MCAR":
        prob=np.full(len(y),.65); offset=6271
    elif mechanism=="MAR":
        # All terms are observed covariates or observed institutional labels, not latent effects.
        province=np.array([int(p[0]) for p in paths])
        prob=expit(.6+1.15*x[:,0]-.7*x[:,2]+.22*(province%3-1))
        offset=17239
    elif mechanism=="MNAR":
        prob=expit(.6+.5*(y-50)+.18*x[:,0]*(y-50))
        offset=40267
    else: raise ValueError("unknown participation mechanism")
    return np.random.default_rng(seed+offset).random(len(y))<np.clip(prob,.03,.97)

def audit_sizes(paths,y,mask):
    levels={}
    for depth,label in ((1,"province"),(2,"district"),(3,"school"),(4,"classroom")):
        allcounts=Counter(p[:depth] for p in paths)
        keep=Counter(p[:depth] for p,o in zip(paths,mask) if o)
        levels[label]=dict(generated=len(allcounts),observed=len(keep),
            lost=len(allcounts)-len(keep),size_min=min(allcounts.values()),size_max=max(allcounts.values()),
            observed_size_min=min(keep.values()) if keep else None,observed_size_max=max(keep.values()) if keep else None)
    return dict(generated=len(y),included=int(mask.sum()),levels=levels,
                mean_shift=float(y[mask].mean()-y.mean()) if mask.any() else None)

def interval_record(beta,se):
    if not math.isfinite(float(beta)) or not math.isfinite(float(se)) or se<=0:
        raise ValueError("invalid interval")
    return dict(estimate=float(beta),se=float(se),lo=float(beta-Z*se),hi=float(beta+Z*se))

def known_variance(model,truth):
    names,cells=model._design()
    labels=["district","school","classroom","residual"]
    if model.province_effect=="random": labels.insert(0,"province")
    _,coef,info=model._evaluate([truth[k] for k in labels],cells,len(names))
    se=np.sqrt(np.diag(np.linalg.solve(info,np.eye(len(names)))))
    return {k:interval_record(coef[names.index(k)],se[names.index(k)]) for k in COLUMNS}

def run_one(scenario,seed):
    profile,mechanism,mode,_=SCENARIOS[scenario]
    start=time.perf_counter()
    paths,x,y,truth=generate(seed,profile)
    mask=mask_for(seed,mechanism,paths,x,y)
    audit=audit_sizes(paths,y,mask)
    r=dict(scenario=scenario,seed=seed,structure=audit,mode=mode,
           profile=profile,mechanism=mechanism,variance_truth=truth)
    model=HierarchicalREML(COLUMNS,province_effect=mode)
    for p,row,value,ok in zip(paths,x,y,mask):
        if ok: model.add(p,row,value)
    try:
        fit=model.fit()
        r["status"]=fit["status"]
        if r["status"]=="conditional_reml_fit":
            vals={}
            for k in COLUMNS:
                c=fit["coefficients"][k]
                v=interval_record(c["estimate"],c["standard_error"])
                if not np.allclose([v["lo"],v["hi"]],c["interval95"],rtol=1e-11,atol=1e-11):
                    raise ValueError("reported interval formula mismatch")
                vals[k]=v
            r["fit"]=vals
            r["variance_components"]=fit["variance_components"]
            r["boundary"]=fit["boundary"]
            r["condition"]=fit["design_condition"]
    except (ValueError, ArithmeticError, np.linalg.LinAlgError) as e:
        r["status"]="exception"
        r["error"]=dict(kind=type(e).__name__,message=str(e))
    try:
        r["known_variance"]=known_variance(model,truth)
        r["known_status"]="available"
    except (ValueError,ArithmeticError,np.linalg.LinAlgError) as e:
        r["known_status"]="exception"
        r["known_error"]=dict(kind=type(e).__name__,message=str(e))
    r["elapsed_seconds"]=time.perf_counter()-start
    return r

def wilson(hits,n):
    if n<=0: return None
    p=hits/n; den=1+Z*Z/n
    c=(p+Z*Z/(2*n))/den
    h=Z*math.sqrt(p*(1-p)/n+Z*Z/(4*n*n))/den
    return [max(0.,c-h),min(1.,c+h)]

def coverage_label(ci):
    if ci is None: return "not_evaluated"
    if ci[0]>=.90: return "supports_at_least_90"
    if ci[1]<.90: return "evidence_below_90"
    return "inconclusive_at_90"

def estimates_for(r,key):
    if key=="fit" and r["status"]!="conditional_reml_fit":
        return None
    if key=="known_variance" and r["known_status"]!="available":
        return None
    return r.get(key)

def hit(record,k):
    return record is not None and record[k]["lo"]<=TRUTH[k]<=record[k]["hi"]

def summary(rows,key):
    total=len(rows)
    if not total or len({r["seed"] for r in rows})!=total or len({r["scenario"] for r in rows})!=1:
        raise ValueError("distinct seeds within one scenario required")
    good=[estimates_for(r,key) for r in rows]
    good=[g for g in good if g is not None]
    result={}
    for k,truth in TRUTH.items():
        estimate=np.array([g[k]["estimate"] for g in good])
        se=np.array([g[k]["se"] for g in good])
        err=estimate-truth
        hits=sum(hit(g,k) for g in good)
        ci=wilson(hits,total)
        result[k]=dict(truth=truth,accepted=len(good),hits=int(hits),attempted=total,
            unconditional_coverage=hits/total,conditional_coverage=hits/len(good) if good else None,
            coverage_wilson95=ci,label_at_90=coverage_label(ci),
            nominal_95_excluded=not (ci[0]<=.95<=ci[1]),
            bias=float(err.mean()) if good else None,rmse=float(np.sqrt(np.mean(err**2))) if good else None,
            empirical_sd=float(np.std(estimate,ddof=1)) if len(good)>1 else None,
            mean_estimated_se=float(se.mean()) if good else None,
            mean_width=float(np.mean([g[k]["hi"]-g[k]["lo"] for g in good])) if good else None)
    return dict(attempts=total,available=len(good),
        all_three_hit_count=sum(all(hit(g,k) for k in COLUMNS) for g in good),
        slopes=result)
def summarize_scenario(rows):
    n=len(rows)
    a=sum(r["structure"]["generated"] for r in rows); b=sum(r["structure"]["included"] for r in rows)
    levels={}
    for k in ("province","district","school","classroom"):
        vs=[r["structure"]["levels"][k] for r in rows]
        levels[k]=dict(generated=sum(v["generated"] for v in vs),lost=sum(v["lost"] for v in vs),
            generated_min_size=min(v["size_min"] for v in vs),generated_max_size=max(v["size_max"] for v in vs))
    shifts=[r["structure"]["mean_shift"] for r in rows if r["structure"]["mean_shift"] is not None]
    return dict(status_counts=dict(Counter(r["status"] for r in rows)),
        known_status_counts=dict(Counter(r["known_status"] for r in rows)),
        boundary_count=sum(bool(r.get("boundary")) for r in rows),
        generated=a,included=b,participation=b/a,levels=levels,
        mean_shift=float(np.mean(shifts)) if shifts else None,
        fit=summary(rows,"fit"),known_variance=summary(rows,"known_variance"))
def paired_compare(rows,ref):
    base={r["seed"]:r for r in ref}
    if len(base)!=len(ref) or set(base)!={r["seed"] for r in rows}:
        raise ValueError("paired seed identity required")
    out={}
    for k in COLUMNS:
        pairs=[(estimates_for(r,"fit"),estimates_for(base[r["seed"]],"fit")) for r in rows]
        good=[(a,b) for a,b in pairs if a is not None and b is not None]
        delta=[a[k]["estimate"]-b[k]["estimate"] for a,b in good]
        out[k]=dict(available_pairs=len(good),mean_estimate_difference=float(np.mean(delta)) if delta else None,
                    net_hits_difference=sum(int(hit(a,k))-int(hit(b,k)) for a,b in pairs),
                    both_hit=sum(hit(a,k) and hit(b,k) for a,b in pairs),
                    comparison_only_hit=sum(hit(a,k) and not hit(b,k) for a,b in pairs),
                    reference_only_hit=sum(hit(b,k) and not hit(a,k) for a,b in pairs))
    return out

def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--output",type=Path,required=True)
    parser.add_argument("--workers",type=int,default=4)
    args=parser.parse_args()
    if not 1<=args.workers<=8: parser.error("workers must be between 1 and 8")
    tasks=[(k,s) for k,(_,_,_,start) in SCENARIOS.items() for s in range(start,start+N)]
    results={k:[] for k in SCENARIOS}
    start=time.perf_counter()
    # Open exclusively before starting: refuse overwrites. Incomplete file must not be certified.
    with args.output.open("x",encoding="utf-8") as f:
        with ProcessPoolExecutor(max_workers=args.workers) as pool:
            futures={pool.submit(run_one,*t):t for t in tasks}
            for i,future in enumerate(as_completed(futures),1):
                r=future.result()  # unexpected infrastructure exception fails the run rather than invent fits
                results[r["scenario"]].append(r)
                if i%50==0 or i==len(tasks):
                    print(f"{i}/{len(tasks)} fits completed, {time.perf_counter()-start:.1f}s",flush=True)
        for k,rs in results.items():
            rs.sort(key=lambda r:r["seed"])
            assert len(rs)==N
        report=dict(protocol="SIRV-03B-CAL01",source_sha=SOURCE_SHA,origin="synthetic",
            population_claim_authorized=False,causal_effect_authorized=False,
            source_sha256=hashlib.sha256(Path("src/tutor/hierarchical_regression.py").read_bytes()).hexdigest(),
            python=sys.version,numpy=np.__version__,scipy=scipy.__version__,platform=platform.platform(),
            thread_env={k:os.environ.get(k) for k in ("OPENBLAS_NUM_THREADS","OMP_NUM_THREADS","MKL_NUM_THREADS")},
            workers=args.workers,attempts=len(tasks),distinct_seeds=len({s for _,s in tasks}),
            elapsed_seconds=time.perf_counter()-start,scenario_summaries={k:summarize_scenario(rs) for k,rs in results.items()},
            paired_differences={k:paired_compare(results[k],results["sparse_high_fixed" if k=="sparse_high_random" else "unequal_complete"])
                for k in ("unequal_MCAR","unequal_MAR","unequal_MNAR","sparse_high_random")},runs=results)
        json.dump(report,f,indent=2,allow_nan=False); f.write("\n")

if __name__=="__main__":
    main()
