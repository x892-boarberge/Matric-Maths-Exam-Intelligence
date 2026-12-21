"""Draft synthetic cross-fitted response models and AIPW calibration."""
from __future__ import annotations
import argparse, hashlib, json, platform, sys, time
from pathlib import Path
import numpy as np
import scipy
from scipy.special import expit
from scipy.stats import norm, t

SOURCE="4a16e3d8f460374adfb09d6a65acc760b8dfc770"
DESIGNS={"balanced12":[20]*12,"dominant6":[8,10,12,16,20,180],"many40":[8,16,24,40,64]*8}
REGIMES=("null","small","larger")
SCENARIOS=("complete","MAR","weak","MNAR","mismeasurement","spillover")
TARGETS=("learner_weighted","equal_school")
PAIRINGS=("rich_rich","rich_lean","lean_rich","lean_lean")
METHODS=("observed","ipw","outcome")+tuple("aipw_"+x for x in PAIRINGS)
R=200
Z=float(norm.ppf(.975))
MIN_EFFECT=.05

def seeds(design,regime,n=R):
    if not 1<=n<=R:raise ValueError("trial count")
    start=2026190000+list(DESIGNS).index(design)*10000+REGIMES.index(regime)*1000
    return range(start,start+n)

def logistic_fit(X,y):
    """Fixed ridge, no tuning; return None if no training records or nonconvergence."""
    X=np.asarray(X,float);y=np.asarray(y,float)
    if X.ndim!=2 or X.shape[0]!=len(y) or not len(y) or not np.isfinite(X).all() or np.any((y!=0)&(y!=1)):return None
    pen=np.full(X.shape[1],.1);pen[0]=.01; beta=np.zeros(X.shape[1])
    def objective(b):
        eta=X@b
        return np.sum(np.logaddexp(0,eta)-y*eta)+.5*np.dot(pen*b,b)
    for _ in range(40):
        q=expit(X@beta);grad=X.T@(q-y)+pen*beta
        h=X.T@((q*(1-q))[:,None]*X)+np.diag(pen)
        try:step=np.linalg.solve(h,grad)
        except np.linalg.LinAlgError:return None
        if np.max(np.abs(step))<1e-6:return beta
        obj=objective(beta);scale=1.
        for j in range(15):
            candidate=beta-scale*step
            if objective(candidate)<=obj+1e-10:break
            scale*=.5
        else:return None
        beta=candidate
    return None

def crossfit(X,school,folds,assigned,observed,y,complete=False):
    """Predictions for all enrolled pupils, not fitted on their school's outcomes."""
    out={"p":{},"m":{}}
    for spec,cols in (("rich",slice(None)),("lean",slice(0,2))):
        features=X[:,cols];p=np.full((2,len(X)),np.nan);m=p.copy()
        for f in (0,1):
            test=folds[school]==f
            for a in (0,1):
                train=~test&(assigned==a)
                if complete:p[a,test]=1.
                else:
                    fit=logistic_fit(features[train],observed[train])
                    if fit is not None:p[a,test]=expit(features[test]@fit)
                fit=logistic_fit(features[train&observed],y[train&observed])
                if fit is not None:m[a,test]=expit(features[test]@fit)
        out["p"][spec]=p;out["m"][spec]=m
    return out

def generate(design,regime,seed):
    sizes=np.asarray(DESIGNS[design]);school=np.repeat(np.arange(len(sizes)),sizes);N=int(sizes.sum())
    rng=np.random.default_rng(seed);x=rng.normal(size=N);z=rng.normal(size=len(sizes));l=np.log(sizes)-np.log(sizes).mean()
    X=np.column_stack((np.ones(N),x,z[school],x*x-1,l[school]))
    eta=-.8+.65*x+.45*z[school]+.65*(x*x-1)
    delta=0. if regime=="null" else .14 if regime=="small" else .55+.35*z[school]+.35*l[school]
    u=rng.random(N);a=u<expit(eta);b=u<expit(eta+delta)
    assigned=np.concatenate([rng.permutation(np.r_[np.zeros(m//2,bool),np.ones(m//2,bool)]) for m in sizes])
    folds=np.empty(len(sizes),int);folds[rng.permutation(len(sizes))]=np.arange(len(sizes))%2
    actual=np.where(assigned,b,a)
    err=np.random.default_rng(seed+700000).random(N)
    ma=err<np.where(a,.85,.05);mb=err<np.where(b,.95,.25)
    mactual=np.where(assigned,mb,ma)
    partner=np.arange(N)^1  # all blocks even, adjacent within school defined before allocation
    exposure=assigned[partner]
    spill=u<expit(eta+delta*assigned+1.4*exposure)
    # no-interference latent ATE is a reference, not the spillover estimand
    def truths(a,b):
        eff=b.astype(int)-a.astype(int)
        return np.array([eff.mean(),np.mean(np.add.reduceat(eff,np.r_[0,np.cumsum(sizes)[:-1]])/sizes)])
    truth=truths(a,b);measured_truth=truths(ma,mb)
    pmar=expit(.7+.65*x+.50*z[school]+.5*(x*x-1)-.65*assigned)
    pweak=expit(.1+2*x+1.5*z[school]+.7*(x*x-1)-.65*assigned)
    pmnar=expit(.4+1.5*actual-1.4*assigned+.45*z[school])
    results={}
    for i,(key,p,y) in enumerate(zip(SCENARIOS,(np.ones(N),pmar,pweak,pmnar,pmar,pmar),(actual,actual,actual,actual,mactual,spill))):
        observed=np.random.default_rng(seed+100000*(i+1)).random(N)<p
        results[key]=(p,y,observed)
    return sizes,school,folds,X,assigned,truth,measured_truth,exposure,results

def safe_div(a,b):
    return np.divide(a,b,out=np.full(np.broadcast_shapes(np.shape(a),np.shape(b)),np.nan),where=np.asarray(b)>0)

def block_values(sizes,x,y,r,p=None,m=None):
    """Vectorized school contrasts and residual sampling variance."""
    sizes=np.asarray(sizes);starts=np.r_[0,np.cumsum(sizes)[:-1]];half=sizes/2
    def reduce(v):return np.add.reduceat(v,starts)
    if p is None and m is None:
        rates=[]
        for arm in (0,1):
            obs=(x==arm)&r
            rates.append(safe_div(reduce((obs&y).astype(int)),reduce(obs.astype(int))))
        return rates[1]-rates[0],np.full(len(sizes),np.nan)
    base=reduce(m[1]-m[0])/sizes if m is not None else np.zeros(len(sizes))
    if p is None:return base,np.full(len(sizes),np.nan)
    points=[];variances=[]
    for arm in (0,1):
        mask=x==arm;pp=np.maximum(p[arm],.05)
        residual=y.astype(float) if m is None else y.astype(float)-m[arm]
        v=np.where(mask&r,residual/pp,0.)
        v=np.where(mask&~np.isfinite(pp),np.nan,v)
        if m is not None:v=np.where(mask&~np.isfinite(m[arm]),np.nan,v)
        sv=reduce(v);sq=reduce(v*v)
        points.append(sv/half)
        variances.append(np.maximum(0.,sq-sv**2/half)/(half-1)/half)
    return base+points[1]-points[0],variances[0]+variances[1]

def combine(sizes,points,vars_,interval=False):
    weights=np.vstack((sizes/np.sum(sizes),np.full(len(sizes),1/len(sizes))))
    v=weights@points
    out=np.full((2,5),np.nan);out[:,0]=v
    if interval:
        vv=(weights**2)@vars_;se=np.sqrt(np.where(np.isfinite(vv)&(vv>0),vv,np.nan));crit=float(t.ppf(.975,len(sizes)-1))
        out[:,1]=v-Z*se;out[:,2]=v+Z*se;out[:,3]=v-crit*se;out[:,4]=v+crit*se
    return out

def diagnostics(x,r,p,ptrue):
    pred=p[x.astype(int),np.arange(len(x))]
    if not np.isfinite(pred).all():return dict(clipped=np.nan,ess_ratios=[np.nan,np.nan],measured=[int((r&(x==a)).sum()) for a in (0,1)],brier=np.nan,p_rmse=np.nan)
    ratios=[]
    for a in (0,1):
        w=1/np.maximum(pred[(x==a)&r],.05)
        ratios.append(float(w.sum()**2/(w@w)/sum(x==a)) if len(w) else 0.)
    return dict(clipped=float(np.mean(pred<.05)),ess_ratios=ratios,measured=[int((r&(x==a)).sum()) for a in (0,1)],
                brier=float(np.mean((pred-r)**2)),p_rmse=float(np.sqrt(np.mean((pred-ptrue)**2))))

def sensitivity(sizes,x,r,y):
    """Assigned-risk contrast sensitivity, not a causal confidence interval."""
    starts=np.r_[0,np.cumsum(sizes)[:-1]];counts=np.zeros((len(sizes),2,2),int)
    for a in (0,1):
        mask=(x==a)&r
        counts[:,a,0]=np.add.reduceat(mask.astype(int),starts)
        counts[:,a,1]=np.add.reduceat((mask&y).astype(int),starts)
    ans=[]
    for target in TARGETS:
        c=counts.sum(0,keepdims=True) if target==TARGETS[0] else counts
        assigned=np.array([sum(sizes)/2])[:,None] if target==TARGETS[0] else sizes[:,None]/2
        n=c[:,:,0];s=c[:,:,1];missing=assigned-n;q=safe_div(s,n)
        lo=(s+missing*np.clip(q-.25,0,1))/assigned;hi=(s+missing*np.clip(q+.25,0,1))/assigned
        full_lo=s/assigned;full_hi=(s+missing)/assigned
        range_=[float(np.mean(lo[:,1]-hi[:,0])),float(np.mean(hi[:,1]-lo[:,0]))]
        bounds=[float(np.mean(full_lo[:,1]-full_hi[:,0])),float(np.mean(full_hi[:,1]-full_lo[:,0]))]
        ans.append([range_,bounds])
    return np.asarray(ans)

def gate(*,estimand,assignment_verified,measurement_verified,no_interference,observation,interval,sensitivity_range,diag):
    """Internal candidate screen; cannot issue credible label."""
    if estimand not in TARGETS or assignment_verified is not True or measurement_verified is not True or no_interference is not True:
        return "not_assessable","prerequisite",False
    if observation not in ("supported","violated"):return "not_assessable","observation_unknown",False
    if (np.asarray(interval).shape!=(2,) or np.asarray(sensitivity_range).shape!=(2,) or not np.isfinite(interval).all()
        or not np.isfinite(sensitivity_range).all() or interval[0]>=interval[1] or sensitivity_range[0]>sensitivity_range[1]
        or not np.isfinite(diag["clipped"]) or not np.isfinite(diag["ess_ratios"]).all()):
        return "not_assessable","invalid_or_missing_estimate",False
    if observation=="violated":return "fragile","nonignorable_observation",False
    if diag["clipped"]>.05 or min(diag["ess_ratios"])<.25 or min(diag["measured"])<20:return "fragile","overlap_or_count",False
    if interval[0]<=MIN_EFFECT:return "insufficient","interval_below_threshold",False
    if sensitivity_range[0]<=MIN_EFFECT:return "fragile","sensitivity_below_threshold",False
    return "insufficient","candidate_only_pending_review",True

def one(design,regime,seed):
    sizes,school,folds,X,x,true,measured,exposure,scens=generate(design,regime,seed)
    result={"seed":seed,"truth":true,"measured_truth":measured,"scenarios":{}}
    for key,(ptrue,y,r) in scens.items():
        fit=crossfit(X,school,folds,x,r,y,complete=key=="complete")
        pr=fit["p"]["rich"];mr=fit["m"]["rich"]
        methods={}
        for name,p,m in [("observed",None,None),("ipw",pr,None),("outcome",None,mr)]+[
            ("aipw_"+pair,fit["p"][pair.split("_")[0]],fit["m"][pair.split("_")[1]]) for pair in PAIRINGS]:
            points,v=block_values(sizes,x,y,r,p,m);methods[name]=combine(sizes,points,v,name.startswith("aipw"))
        diag=diagnostics(x,r,pr,ptrue);sens=sensitivity(sizes,x,r,y)
        # "verified" flags are known synthetic scenario declarations only.
        g=[gate(estimand=e,assignment_verified=True,measurement_verified=key!="mismeasurement",
                no_interference=key!="spillover",observation="violated" if key=="MNAR" else "supported",
                interval=methods["aipw_rich_rich"][j,1:3],sensitivity_range=sens[j,0],diag=diag) for j,e in enumerate(TARGETS)]
        complete=combine(sizes,*block_values(sizes,x,y,np.ones_like(r)))[:,0]
        if not np.all((sens[:,1,0]-1e-12<=complete)&(complete<=sens[:,1,1]+1e-12)):raise AssertionError("bounds fail")
        result["scenarios"][key]=dict(methods=methods,diag=diag,sensitivity=sens,gates=g,realized_complete=complete,
             exposure_by_arm=[float(exposure[x==a].mean()) for a in (0,1)] if key=="spillover" else None)
    return result

def mean_finite(x):
    x=np.asarray(x,float);x=x[np.isfinite(x)]
    return float(x.mean()) if len(x) else None

def method_metrics(v,truth,measured,scenario,interval_attempted):
    point=v[:,0];err=point-truth;available=np.isfinite(point)
    m=dict(n=len(v),point_available=int(available.sum()),mean_point=mean_finite(point),bias=mean_finite(err),rmse=mean_finite(err**2))
    m["rmse"]=None if m["rmse"] is None else float(np.sqrt(m["rmse"]))
    if scenario=="mismeasurement":m["bias_vs_measured"]=mean_finite(point-measured)
    if not interval_attempted:return m
    for key,j in (("z",1),("t",3)):
        lo=v[:,j];hi=v[:,j+1];valid=np.isfinite(lo)&np.isfinite(hi)
        # Spillover estimate cannot identify the no-exposure reference target.
        m[key]=dict(intervals_available=int(valid.sum()),mean_width=mean_finite(hi[valid]-lo[valid]))
        if scenario!="spillover":
            covered=valid&(lo<=truth+1e-12)&(truth<=hi+1e-12);rejected=valid&((lo>0)|(hi<0))
            m[key].update(covered=int(covered.sum()),coverage_all=float(covered.mean()),
                          coverage_available=float(covered.sum()/valid.sum()) if valid.any() else None,
                          zero_rejected=int(rejected.sum()),rejection_all=float(rejected.mean()))
    return m

def jsonable(a):
    if isinstance(a,dict):return {k:jsonable(v) for k,v in a.items()}
    if isinstance(a,(list,tuple,np.ndarray)):return [jsonable(v) for v in a]
    if isinstance(a,(np.floating,float)):return float(a) if np.isfinite(a) else None
    if isinstance(a,np.integer):return int(a)
    if isinstance(a,np.bool_):return bool(a)
    return a

def encode(a):return (json.dumps(jsonable(a),sort_keys=True,separators=(",",":"),allow_nan=False)+"\n").encode()

def run_cell(design,regime,n=R,raw=None):
    rows=[];digest=hashlib.sha256()
    for seed in seeds(design,regime,n):
        row=one(design,regime,seed);line=encode(row);digest.update(line)
        if raw is not None:raw.write(line)
        rows.append(row)
    truth=np.asarray([r["truth"] for r in rows]);measured=np.asarray([r["measured_truth"] for r in rows])
    out=dict(design=design,regime=regime,school_sizes=DESIGNS[design],trials=n,mean_truth=truth.mean(0),
        mean_measured_truth=measured.mean(0),raw_sha256=digest.hexdigest(),first_seed=rows[0]["seed"],last_seed=rows[-1]["seed"],sentinels=rows[:2],scenarios={})
    for key in SCENARIOS:
        s=[r["scenarios"][key] for r in rows];diag=[x["diag"] for x in s]
        flags={}
        for j,e in enumerate(TARGETS):
            g=[x["gates"][j] for x in s];candidate=np.array([a[2] for a in g]);meaningful=truth[:,j]>MIN_EFFECT+1e-12
            flags[e]=dict(labels={label:sum(a[0]==label for a in g) for label in ("not_assessable","fragile","insufficient","credible")},
                 reasons={reason:sum(a[1]==reason for a in g) for reason in sorted({a[1] for a in g})},
                 candidate=int(candidate.sum()),true_le_threshold=int((~meaningful).sum()),false_candidate=int((candidate&~meaningful).sum()),
                 true_gt_threshold=int(meaningful.sum()),true_candidate=int((candidate&meaningful).sum()),
                 observed_sensitivity_bounds_available=int(sum(np.isfinite(x["sensitivity"][j,0]).all() for x in s)))
        out["scenarios"][key]=dict(diag=dict(mean_clipped=mean_finite([d["clipped"] for d in diag]),mean_p_rmse=mean_finite([d["p_rmse"] for d in diag]),
             mean_brier=mean_finite([d["brier"] for d in diag]),mean_ess_ratios=[mean_finite([d["ess_ratios"][a] for d in diag]) for a in (0,1)],
             mean_measured=[mean_finite([d["measured"][a] for d in diag]) for a in (0,1)]),
             gates=flags,mean_complete=[mean_finite([x["realized_complete"][j] for x in s]) for j in (0,1)],
             exposure_by_arm=[mean_finite([x["exposure_by_arm"][a] for x in s]) for a in (0,1)] if key=="spillover" else None,
             metrics={e:{method:method_metrics(np.asarray([x["methods"][method][j] for x in s]),truth[:,j],measured[:,j],key,method.startswith("aipw"))
                         for method in METHODS} for j,e in enumerate(TARGETS)})
    return jsonable(out)

def main():
    p=argparse.ArgumentParser(description=__doc__);p.add_argument("--output",type=Path,required=True);p.add_argument("--raw-dir",type=Path)
    args=p.parse_args();args.output.mkdir(parents=True,exist_ok=False)
    if args.raw_dir:args.raw_dir.mkdir(parents=True,exist_ok=False)
    start=time.perf_counter();cells=[]
    for design in DESIGNS:
        for regime in REGIMES:
            name=design+"__"+regime
            if args.raw_dir:
                with (args.raw_dir/(name+".jsonl")).open("xb") as raw:row=run_cell(design,regime,raw=raw)
            else:row=run_cell(design,regime)
            fn=args.output/(name+".json");fn.write_bytes(encode(row))
            cells.append(dict(name=name,sha256=hashlib.sha256(fn.read_bytes()).hexdigest(),raw_sha256=row["raw_sha256"]))
            print(name,R,"independent cohorts complete",flush=True)
    manifest=dict(protocol="MM-IE-03B",source=SOURCE,origin="synthetic",trials=len(cells)*R,paired_analyses=len(cells)*R*len(SCENARIOS),
         python=sys.version,numpy=np.__version__,scipy=scipy.__version__,platform=platform.platform(),elapsed_seconds=time.perf_counter()-start,cells=cells,
         real_effect_claim_authorized=False,production_labels_authorized=False)
    (args.output/"manifest.json").write_text(json.dumps(manifest,indent=2,sort_keys=True)+"\n")
if __name__=="__main__":main()
