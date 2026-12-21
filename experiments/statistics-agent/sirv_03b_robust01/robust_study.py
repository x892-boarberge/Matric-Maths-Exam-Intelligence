"""Research-only uncertainty and selection sensitivity. Synthetic data only."""
from __future__ import annotations
from collections import Counter
from concurrent.futures import ProcessPoolExecutor,as_completed
import argparse, hashlib, itertools, json, math, os, platform, sys, time
from pathlib import Path
import numpy as np
import scipy
from scipy.optimize import minimize
from scipy.special import expit
from scipy.stats import t

# Reuse unchanged, pinned CAL01 data generator and summary utilities.
sys.path.insert(0,str(Path(__file__).resolve().parents[1]/"sirv_03b_cal01"))
from calibration import generate, mask_for, audit_sizes, COLUMNS, TRUTH, wilson, coverage_label, Z
from src.tutor.hierarchical_regression import HierarchicalREML

SOURCE_SHA="33af471e910b59a1fc260e9587eba3ad3e02b15f"
N=100
UNCERTAINTY={"unequal_fixed":("unequal","fixed",2026130001),
             "sparse_fixed":("sparse","fixed",2026131001),
             "sparse_random":("sparse","random",2026131001)}
SELECTION=("MCAR","MAR","MNAR")
METHODS=("normal","province_t","province_jackknife_t")

def fit_subset(paths,x,y,mode,omit=None):
    model=HierarchicalREML(COLUMNS,province_effect=mode)
    try:
        for p,row,value in zip(paths,x,y):
            if p[0]!=omit: model.add(p,row,value)
        f=model.fit()
        if f["status"]!="conditional_reml_fit": return dict(status=f["status"])
        coeff={k:dict(estimate=f["coefficients"][k]["estimate"],se=f["coefficients"][k]["standard_error"]) for k in COLUMNS}
        if any(not math.isfinite(c["estimate"]) or not math.isfinite(c["se"]) or c["se"]<=0 for c in coeff.values()):
            raise ValueError("invalid slope uncertainty")
        return dict(status=f["status"],boundary=f["boundary"],coefficients=coeff)
    except (ValueError,ArithmeticError,np.linalg.LinAlgError) as e:
        return dict(status="exception",kind=type(e).__name__,message=str(e))

def interval(center,se,critical):
    if not all(math.isfinite(float(v)) for v in (center,se,critical)) or se<=0 or critical<=0:
        raise ValueError("invalid interval")
    return dict(estimate=float(center),se=float(se),lo=float(center-critical*se),hi=float(center+critical*se))

def jackknife_se(values):
    values=np.asarray(values,float)
    if values.ndim!=1 or len(values)<3 or not np.isfinite(values).all():
        raise ValueError("at least 3 valid province-deletion estimates required")
    return float(np.sqrt((len(values)-1)/len(values)*np.sum((values-values.mean())**2)))

def run_uncertainty(scenario,seed):
    profile,mode,_=UNCERTAINTY[scenario]
    start=time.perf_counter()
    paths,x,y,_=generate(seed,profile)
    provinces=sorted({p[0] for p in paths}); g=len(provinces)
    full=fit_subset(paths,x,y,mode)
    deletes={p:fit_subset(paths,x,y,mode,omit=p) for p in provinces}
    result=dict(scenario=scenario,seed=seed,n=len(y),groups=g,full=full,deletes=deletes,
                intervals={},status_by_method={})
    result["status_by_method"]["normal"]=full["status"]
    result["status_by_method"]["province_t"]=full["status"]
    if full["status"]=="conditional_reml_fit":
        crit=float(t.ppf(.975,g-1))
        for name,z in (("normal",Z),("province_t",crit)):
            try:
                result["intervals"][name]={k:interval(c["estimate"],c["se"],z) for k,c in full["coefficients"].items()}
                result["status_by_method"][name]="available"
            except ValueError:
                result["status_by_method"][name]="invalid_interval"
    if full["status"]!="conditional_reml_fit":
        result["status_by_method"]["province_jackknife_t"]="full_fit_unavailable"
    elif any(d["status"]!="conditional_reml_fit" for d in deletes.values()):
        result["status_by_method"]["province_jackknife_t"]="incomplete_deletions"
    else:
        try:
            result["intervals"]["province_jackknife_t"]={
                k:interval(full["coefficients"][k]["estimate"],
                           jackknife_se([d["coefficients"][k]["estimate"] for d in deletes.values()]),
                           float(t.ppf(.975,g-1))) for k in COLUMNS}
            result["status_by_method"]["province_jackknife_t"]="available"
        except ValueError:
            result["status_by_method"]["province_jackknife_t"]="invalid_interval"
    result["elapsed_seconds"]=time.perf_counter()-start
    return result

def is_hit(record,k):
    return record is not None and record[k]["lo"]<=TRUTH[k]<=record[k]["hi"]

def summarize_uncertainty(rows):
    if not rows or len({r["scenario"] for r in rows})!=1 or len({r["seed"] for r in rows})!=len(rows):
        raise ValueError("one scenario, unique seed rows required")
    out={}
    for method in METHODS:
        vals=[r["intervals"].get(method) for r in rows]
        valid=[v for v in vals if v is not None]
        slopes={}
        for k,truth in TRUTH.items():
            z=[v[k] for v in valid]; err=np.array([v["estimate"]-truth for v in z]); hits=sum(is_hit(v,k) for v in valid)
            ci=wilson(hits,len(rows))
            reference=[r["intervals"].get("normal") for r in rows]
            width=[v["hi"]-v["lo"] for v in z]
            width_ratios=[(v[k]["hi"]-v[k]["lo"])/(b[k]["hi"]-b[k]["lo"]) for v,b in zip(vals,reference) if v is not None and b is not None]
            slopes[k]=dict(hits=hits,attempted=len(rows),available=len(valid),
                unconditional_coverage=hits/len(rows),conditional_coverage=hits/len(valid) if valid else None,
                wilson95=ci,label_at_90=coverage_label(ci),bias=float(err.mean()) if len(err) else None,
                rmse=float(np.sqrt(np.mean(err**2))) if len(err) else None,
                mean_se=float(np.mean([v["se"] for v in z])) if z else None,
                mean_width=float(np.mean(width)) if width else None,
                mean_paired_width_ratio=float(np.mean(width_ratios)) if width_ratios else None,
                paired_net_hits=sum(int(is_hit(a,k))-int(is_hit(b,k)) for a,b in zip(vals,reference)))
        out[method]=dict(status_counts=dict(Counter(r["status_by_method"][method] for r in rows)),
            all_three_hits=sum(all(is_hit(v,k) for k in COLUMNS) for v in valid),slopes=slopes)
    return dict(primary_status_counts=dict(Counter(r["full"]["status"] for r in rows)),
        primary_boundaries=sum(bool(r["full"].get("boundary")) for r in rows),
        delete_status_counts=dict(Counter(d["status"] for r in rows for d in r["deletes"].values())),
        delete_boundaries=sum(bool(d.get("boundary")) for r in rows for d in r["deletes"].values()),
        methods=out)

def design(paths,x):
    provinces=sorted({p[0] for p in paths})
    X=np.c_[np.ones(len(x)),x]
    for p in provinces[1:]: X=np.c_[X,np.array([a[0]==p for a in paths],float)]
    return X

def ols(X,y,weight=None):
    X=np.asarray(X,float); y=np.asarray(y,float)
    if len(y)!=len(X) or not len(y) or not np.isfinite(X).all() or not np.isfinite(y).all():
        raise ValueError("finite aligned nonempty OLS data required")
    if weight is not None:
        weight=np.asarray(weight,float)
        if weight.shape!=y.shape or np.any(weight<=0) or not np.isfinite(weight).all():
            raise ValueError("positive finite weights required")
        w=np.sqrt(weight); X=X*w[:,None]; y=y*w
    beta,_,rank,_=np.linalg.lstsq(X,y,rcond=None)
    if rank!=X.shape[1] or not np.isfinite(beta).all(): raise ValueError("rank deficient OLS design")
    return beta

def probability(paths,x,y,mechanism):
    if mechanism=="MCAR": return np.full(len(y),.65)
    if mechanism=="MAR":
        province=np.array([int(p[0]) for p in paths])
        p=expit(.6+1.15*x[:,0]-.7*x[:,2]+.22*(province%3-1))
    elif mechanism=="MNAR": p=expit(.6+.5*(y-50)+.18*x[:,0]*(y-50))
    else: raise ValueError("unknown mechanism")
    return np.clip(p,.03,.97)

def fit_propensity(X,mask):
    if not mask.any() or mask.all(): raise ValueError("participation variation required")
    obs=mask.astype(float)
    def target(b):
        eta=X@b
        return np.sum(np.logaddexp(0.,eta)-obs*eta)/len(obs),X.T@(expit(eta)-obs)/len(obs)
    f=minimize(target,np.zeros(X.shape[1]),jac=True,method="L-BFGS-B",options={"gtol":1e-9,"maxiter":1000})
    if not f.success or not np.isfinite(f.x).all(): raise ValueError("logistic propensity failed")
    raw=expit(X@f.x)
    p=np.clip(raw,.03,.97)
    return p,int(np.count_nonzero(raw!=p))

def weighted(X,y,mask,p):
    w=1/p[mask]
    b=ols(X[mask],y[mask],w)
    return b,dict(ess=float(w.sum()**2/(w@w)),max_weight=float(w.max()),min_weight=float(w.min()))

def sensitivity(X,y,mask,observed_beta):
    # At delta=0, fitted imputation preserves the complete-case coefficient.
    y_aug=X@observed_beta
    y_aug[mask]=y[mask]
    center=ols(X,y_aug)
    # For each missing predictor shift, solve the complete-design projection.
    missing_basis=X[:,:4]*(~mask)[:,None]
    P,_,rank,_=np.linalg.lstsq(X,missing_basis,rcond=None)
    if rank!=X.shape[1]: raise ValueError("rank deficient sensitivity projection")
    radius=np.abs(P)@np.array([3.,.5,.5,.5])
    return {k:dict(lo=float(center[j]-radius[j]),hi=float(center[j]+radius[j]),center=float(center[j]))
            for j,k in enumerate(COLUMNS,1)}

def coeff(beta): return {k:float(v) for k,v in zip(COLUMNS,beta[1:4])}

def run_selection(seed):
    paths,x,y,_=generate(seed,"unequal"); X=design(paths,x); full=ols(X,y); result={}
    for mechanism in SELECTION:
        mask=mask_for(seed,mechanism,paths,x,y); a=audit_sizes(paths,y,mask)
        r=dict(seed=seed,mechanism=mechanism,reference=coeff(full),structure=a,methods={},status={})
        try:
            observed=ols(X[mask],y[mask]); r["methods"]["naive"]=coeff(observed);r["status"]["naive"]="available"
        except (ValueError,ArithmeticError,np.linalg.LinAlgError) as e:
            observed=None;r["status"]["naive"]=str(e)
        for name in ("estimated_IPW","oracle_IPW"):
            try:
                if name=="estimated_IPW": p,clipped=fit_propensity(X,mask)
                else: p,clipped=probability(paths,x,y,mechanism),None
                b,w=weighted(X,y,mask,p);r["methods"][name]=coeff(b);r["status"][name]="available"
                r[name+"_weights"]=dict(w,clipped=clipped)
            except (ValueError,ArithmeticError,np.linalg.LinAlgError) as e:
                r["status"][name]=str(e)
        if observed is not None:
            try: r["sensitivity"]=sensitivity(X,y,mask,observed);r["status"]["sensitivity"]="available"
            except (ValueError,ArithmeticError,np.linalg.LinAlgError) as e: r["status"]["sensitivity"]=str(e)
        else: r["status"]["sensitivity"]="naive_unavailable"
        result[mechanism]=r
    return result

def summarize_selection(rows):
    if not rows or len({r["seed"] for r in rows})!=len(rows) or len({r["mechanism"] for r in rows})!=1:
        raise ValueError("one mechanism, unique seeds required")
    out={}
    for m in ("reference","naive","estimated_IPW","oracle_IPW"):
        good=[r for r in rows if m=="reference" or r["status"][m]=="available"]
        slopes={}
        for k,truth in TRUTH.items():
            err=np.array([(r["reference"] if m=="reference" else r["methods"][m])[k]-truth for r in good])
            paired=np.array([(r["reference"] if m=="reference" else r["methods"][m])[k]-r["reference"][k] for r in good])
            slopes[k]=dict(available=len(good),bias=float(err.mean()) if len(err) else None,
                rmse=float(np.sqrt(np.mean(err**2))) if len(err) else None,
                paired_bias=float(paired.mean()) if len(err) else None,
                paired_rmse=float(np.sqrt(np.mean(paired**2))) if len(err) else None)
        out[m]=dict(slopes=slopes,status_counts=dict(Counter(r["status"][m] for r in rows)) if m!="reference" else {"available":len(rows)})
        w=[r[m+"_weights"] for r in good if m+"_weights" in r]
        if w: out[m]["weights"]=dict(mean_ess=float(np.mean([x["ess"] for x in w])),
            max_weight=max(x["max_weight"] for x in w),clipped_total=sum(x["clipped"] for x in w if x["clipped"] is not None) if m=="estimated_IPW" else None)
    good=[r for r in rows if r["status"]["sensitivity"]=="available"]
    sens={}
    for k,truth in TRUTH.items():
        intervals=[r["sensitivity"][k] for r in good]
        sens[k]=dict(available=len(good),truth_inside=sum(v["lo"]<=truth<=v["hi"] for v in intervals),
            full_sample_inside=sum(v["lo"]<=r["reference"][k]<=v["hi"] for v,r in zip(intervals,good)),
            mean_width=float(np.mean([v["hi"]-v["lo"] for v in intervals])) if intervals else None)
    return dict(repetitions=len(rows),generated=sum(r["structure"]["generated"] for r in rows),
        included=sum(r["structure"]["included"] for r in rows),methods=out,
        sensitivity=sens,sensitivity_status=dict(Counter(r["status"]["sensitivity"] for r in rows)))

def main():
    parser=argparse.ArgumentParser(description=__doc__);parser.add_argument("--output",type=Path,required=True)
    parser.add_argument("--workers",type=int,default=7)
    args=parser.parse_args()
    if not 1<=args.workers<=8: parser.error("workers 1..8")
    start=time.perf_counter()
    uncertainty={k:[] for k in UNCERTAINTY};selection={k:[] for k in SELECTION}
    with args.output.open("x",encoding="utf-8") as fp:
        with ProcessPoolExecutor(max_workers=args.workers) as pool:
            futures={pool.submit(run_uncertainty,k,s):("U",k) for k,(_,_,first) in UNCERTAINTY.items() for s in range(first,first+N)}
            futures.update({pool.submit(run_selection,s):("S",None) for s in range(2026132001,2026132001+N)})
            for i,f in enumerate(as_completed(futures),1):
                typ,key=futures[f]; r=f.result()
                if typ=="U": uncertainty[key].append(r)
                else:
                    for m in SELECTION: selection[m].append(r[m])
                if i%25==0 or i==len(futures): print(f"{i}/{len(futures)} tasks completed, {time.perf_counter()-start:.1f}s",flush=True)
        for rows in (*uncertainty.values(),*selection.values()):
            rows.sort(key=lambda r:r["seed"]);assert len(rows)==N
        report=dict(protocol="SIRV-03B-ROBUST01",source_sha=SOURCE_SHA,
            source_sha256=hashlib.sha256(Path("src/tutor/hierarchical_regression.py").read_bytes()).hexdigest(),
            generator_sha256=hashlib.sha256((Path(__file__).resolve().parents[1]/"sirv_03b_cal01/calibration.py").read_bytes()).hexdigest(),
            origin="synthetic",population_claim_authorized=False,causal_effect_authorized=False,
            python=sys.version,numpy=np.__version__,scipy=scipy.__version__,platform=platform.platform(),
            workers=args.workers,thread_env={k:os.environ.get(k) for k in ("OPENBLAS_NUM_THREADS","OMP_NUM_THREADS","MKL_NUM_THREADS")},
            elapsed_seconds=time.perf_counter()-start,
            uncertainty_summaries={k:summarize_uncertainty(v) for k,v in uncertainty.items()},
            selection_summaries={k:summarize_selection(v) for k,v in selection.items()},
            uncertainty_runs=uncertainty,selection_runs=selection)
        json.dump(report,fp,indent=2,allow_nan=False);fp.write("\n")

if __name__=="__main__": main()
