"""Synthetic exact blocked sharp-null inference and missingness sensitivity."""
from __future__ import annotations
import argparse, functools, hashlib, json, platform, sys, time
from pathlib import Path
import numpy as np
import scipy
from scipy.special import expit
from scipy.stats import hypergeom, norm

SOURCE="04f4c6214444250e00b559598923cafddd41edf8"
DESIGNS={"equal8":[20]*8,"equal16":[20]*16,"equal32":[20]*32,"equal64":[20]*64,"dominant6":[8,10,12,16,20,180]}
EFFECTS=(0.,.03,.06,.09,.12,.15,.20)
SCENARIOS=("complete","MCAR","MAR","MNAR")
ESTIMANDS=("learner_weighted","equal_school")
R=500
ALPHA=.05

def seeds(design,shift,n=R):
    if not 1<=n<=R: raise ValueError("trial count")
    start=2026150000+list(DESIGNS).index(design)*10000+EFFECTS.index(shift)*1000
    return np.arange(start,start+n,dtype=np.int64)

@functools.lru_cache(maxsize=None)
def block_pmf(n,k):
    if n<2 or n%2 or not 0<=k<=n: raise ValueError("invalid block")
    return hypergeom.pmf(np.arange(n//2+1),n,k,n//2)

def _score_p(sizes, total_success, b_success):
    """Internal numerical convolution, deliberately no validity claim."""
    sizes=np.asarray(sizes); total_success=np.asarray(total_success); b_success=np.asarray(b_success)
    if any(not np.issubdtype(v.dtype,np.integer) for v in (sizes,total_success,b_success)): raise ValueError("integer counts required")
    if (sizes.ndim!=1 or sizes.shape!=total_success.shape or sizes.shape!=b_success.shape or not len(sizes)
        or np.any(sizes<2) or np.any(sizes%2) or np.any(total_success<0) or np.any(total_success>sizes)
        or np.any(b_success<np.maximum(0,total_success-sizes//2)) or np.any(b_success>np.minimum(total_success,sizes//2))):
        raise ValueError("impossible block counts")
    dist=np.array([1.])
    for m,k in zip(sizes,total_success): dist=np.convolve(dist,block_pmf(int(m),int(k)))
    center=total_success.sum(); obs=abs(2*b_success.sum()-center)
    eligible=np.abs(2*np.arange(len(dist))-center)>=obs
    return float(np.clip(dist[eligible].sum()/dist.sum(),0,1))

def exact_test(sizes,total_success,b_success,*,estimand,allocation_verified,invariance):
    if estimand!="learner_weighted" or allocation_verified is not True or invariance!="verified":
        return {"status":"not_assessable","p_value":None}
    return {"status":"assessable_sharp_null_only","p_value":_score_p(sizes,total_success,b_success)}

def divide(a,b):
    a=np.asarray(a,float);b=np.asarray(b,float)
    return np.divide(a,b,out=np.full(np.broadcast_shapes(a.shape,b.shape),np.nan),where=b>0)

def sensitivity(sizes,counts,*,estimand,radii=(.10,.25)):
    """counts[...,school,arm(A,B),field(measured,success)] from fixed roster."""
    sizes=np.asarray(sizes)
    c=np.asarray(counts)
    if (estimand not in ESTIMANDS or sizes.ndim!=1 or not len(sizes) or np.any(sizes<2) or np.any(sizes%2)
        or c.ndim!=4 or c.shape[1:]!=(len(sizes),2,2) or not np.issubdtype(c.dtype,np.integer)
        or np.any(c<0) or np.any(c[:,:,:,0]>sizes[None,:,None]//2) or np.any(c[:,:,:,1]>c[:,:,:,0])
        or any(not 0<=r<=1 for r in radii)):
        raise ValueError("explicit valid estimand and counts required")
    if estimand=="learner_weighted":
        c=c.sum(1,keepdims=True);sizes=np.array([sizes.sum()])
    assigned=sizes[None,:,None]/2
    measured=c[:,:,:,0]; success=c[:,:,:,1]; missing=assigned-measured
    r=divide(success,measured); valid=np.all(measured>0,axis=(1,2))
    def contrast(low,high):
        return np.column_stack([(low[:,:,1]-high[:,:,0]).mean(1),(high[:,:,1]-low[:,:,0]).mean(1)])
    whole=contrast(success/assigned,(success+missing)/assigned)
    estimates=(r[:,:,1]-r[:,:,0]).mean(1)
    envelopes={}
    for d in radii:
        lower=(success+missing*np.clip(r-d,0,1))/assigned
        upper=(success+missing*np.clip(r+d,0,1))/assigned
        envelopes[d]=contrast(lower,upper)
    return dict(observed=estimates,estimable=valid,bounds=whole,envelopes=envelopes)

def gate(*,estimand,allocation_verified,invariance,assessable,p_value,envelope):
    if (estimand not in ESTIMANDS or allocation_verified is not True or not assessable
        or invariance not in ("verified","violated") or envelope is None
        or np.asarray(envelope).shape!=(2,) or not np.all(np.isfinite(envelope))
        or envelope[0]>envelope[1]):
        return "not_assessable"
    if invariance=="violated": return "fragile"
    if estimand!="learner_weighted" or p_value is None or not np.isfinite(p_value) or not 0<=p_value<=1: return "not_assessable"
    if p_value>ALPHA: return "insufficient"
    if envelope[0]<=0<=envelope[1]: return "fragile"
    # A sharp-null test alone never substantiates a directional average effect.
    return "insufficient"

def wilson(k,n):
    if not n: return None
    z=float(norm.ppf(.975));p=k/n; den=1+z*z/n
    center=(p+z*z/(2*n))/den
    half=z*np.sqrt(p*(1-p)/n+z*z/(4*n*n))/den
    return [max(0.,float(center-half)),min(1.,float(center+half))]

def gen(design,shift,n):
    sizes=np.asarray(DESIGNS[design]);N=int(sizes.sum());G=len(sizes)
    school=np.repeat(np.arange(G),sizes); starts=np.r_[0,np.cumsum(sizes)]
    counts={key:np.empty((n,G,2,2),np.int16) for key in SCENARIOS}
    truth=np.zeros((n,2))
    for i,seed in enumerate(seeds(design,shift,n)):
        rng=np.random.default_rng(int(seed)); prior=rng.normal(size=N); inst=rng.normal(size=G)
        pa=np.clip(expit(-.8+.55*prior+.8*inst[school]),.08,.75)
        u=rng.random(N);a=u<pa;b=u<pa+shift
        eff=b.astype(int)-a.astype(int)
        truth[i]=[eff.mean(),np.mean(np.add.reduceat(eff,starts[:-1])/sizes)]
        x=np.concatenate([rng.permutation(np.r_[np.zeros(m//2,bool),np.ones(m//2,bool)]) for m in sizes])
        y=np.where(x,b,a)
        pm=np.clip(expit(.8+.7*prior+.45*inst[school]),.08,.97)
        pn=np.clip(expit(.4+1.5*y-1.4*x+.45*inst[school]),.08,.97)
        for j,(key,p) in enumerate(zip(SCENARIOS,(1.,.7,pm,pn))):
            obs=np.random.default_rng(int(seed)+100000*(j+1)).random(N)<p
            for arm,mask in enumerate((~x,x)):
                counts[key][i,:,arm,0]=np.add.reduceat(obs&mask,starts[:-1],dtype=int)
                counts[key][i,:,arm,1]=np.add.reduceat(obs&mask&y,starts[:-1],dtype=int)
    return sizes,truth,counts

def tip(sizes,counts,estimand):
    c=counts[None,...]
    full=sensitivity(sizes,c,estimand=estimand,radii=(1.,))
    if not full["estimable"][0]:return None
    if not full["envelopes"][1.][0,0]<=0<=full["envelopes"][1.][0,1]:return None
    lo,hi=0.,1.
    if abs(full["observed"][0])<1e-15:return 0.
    for _ in range(30):
        mid=(lo+hi)/2
        rng=sensitivity(sizes,c,estimand=estimand,radii=(mid,))["envelopes"][mid][0]
        if rng[0]<=0<=rng[1]:hi=mid
        else:lo=mid
    return hi

def jsonable(a):
    if isinstance(a,dict):return {str(k):jsonable(v) for k,v in a.items()}
    if isinstance(a,(list,tuple,np.ndarray)):return [jsonable(v) for v in a]
    if isinstance(a,(np.floating,float)):return float(a) if np.isfinite(a) else None
    if isinstance(a,np.integer):return int(a)
    if isinstance(a,np.bool_):return bool(a)
    return a

def encode(a):return (json.dumps(jsonable(a),sort_keys=True,separators=(",",":"),allow_nan=False)+"\n").encode()

def sensitivity_metrics(est,truth,complete):
    valid=est["estimable"]; observed=est["observed"]
    def mean(a):return float(np.mean(a)) if len(a) else None
    def range_metrics(b):
        finite=np.isfinite(b).all(1)
        inside=finite&(b[:,0]-1e-12<=complete)&(complete<=b[:,1]+1e-12)
        excludes=finite&((b[:,0]>0)|(b[:,1]<0))
        return dict(available=int(finite.sum()),contains_realized_complete=int(inside.sum()),excludes_zero=int(excludes.sum()),
                    mean_width=mean((b[:,1]-b[:,0])[finite]))
    return dict(estimable=int(valid.sum()),mean_observed=mean(observed[valid]),observed_bias_vs_truth=mean((observed-truth)[valid]),
                full_bounds=range_metrics(est["bounds"]),sensitivity={str(d):range_metrics(b) for d,b in est["envelopes"].items()})

def run_cell(design,shift,n=R,raw=None):
    sizes,truth,counts=gen(design,shift,n)
    half=sizes.sum()/2; G=len(sizes)
    complete=np.column_stack([sensitivity(sizes,counts["complete"],estimand=e)["observed"] for e in ESTIMANDS])
    all_results={}; digest=hashlib.sha256(); sentinels=[]
    for key,c in counts.items():
        est={e:sensitivity(sizes,c,estimand=e) for e in ESTIMANDS}
        p=np.array([_score_p(sizes,row[:,:,1].sum(1),row[:,1,1]) for row in c])
        inv="violated" if key=="MNAR" else "verified"
        flags=[gate(estimand="learner_weighted",allocation_verified=True,invariance=inv,
                    assessable=bool(est[ESTIMANDS[0]]["estimable"][i]),
                    p_value=None if inv=="violated" else p[i],
                    envelope=est[ESTIMANDS[0]]["envelopes"][.25][i]) for i in range(n)]
        sm={}
        for j,e in enumerate(ESTIMANDS):
            sm[e]=sensitivity_metrics(est[e],truth[:,j],complete[:,j])
            if sm[e]["full_bounds"]["contains_realized_complete"]!=n:raise AssertionError("bound failed")
        measured=c[:,:,:,0].sum(1)/half
        k=int((p<=ALPHA+1e-12).sum())
        summary=dict(valid_randomization_test=inv=="verified",rejections=k if inv=="verified" else None,
                     rejection_rate=k/n if inv=="verified" else None,mc_interval=wilson(k,n) if inv=="verified" else None,
                     invalid_diagnostic_rejections=k if inv=="violated" else None,invalid_diagnostic_rate=k/n if inv=="violated" else None,
                     A_observation=float(measured[:,0].mean()),B_observation=float(measured[:,1].mean()),
                     imbalance_gt_10pp=int((np.abs(measured[:,1]-measured[:,0])>.10).sum()),
                     estimates=sm,gate={f:flags.count(f) for f in ("not_assessable","fragile","insufficient","credible_under_stated_assumptions")})
        all_results[key]=(summary,p,flags,est)
    for i,seed in enumerate(seeds(design,shift,n)):
        row=dict(seed=int(seed),truth=truth[i],complete_contrast=complete[i],scenarios={})
        for key,(summary,p,flag,est) in all_results.items():
            row["scenarios"][key]=dict(counts=counts[key][i],valid_p=p[i] if summary["valid_randomization_test"] else None,
              invalid_diagnostic_p=None if summary["valid_randomization_test"] else p[i],gate=flag[i],
              estimands={e:dict(observed=x["observed"][i],bounds=x["bounds"][i],envelopes={d:z[i] for d,z in x["envelopes"].items()}) for e,x in est.items()})
        line=encode(row);digest.update(line)
        if raw is not None:raw.write(line)
        if i<2:
            row["tipping_radius_learner"]={k:tip(sizes,counts[k][i],"learner_weighted") for k in SCENARIOS}
            sentinels.append(jsonable(row))
    return jsonable(dict(design=design,shift=shift,school_sizes=sizes,learners_per_trial=int(sizes.sum()),trials=n,
      seed_first=seeds(design,shift,n)[0],seed_last=seeds(design,shift,n)[-1],mean_finite_truth=truth.mean(0),
      mean_complete_realized=complete.mean(0),raw_jsonl_sha256=digest.hexdigest(),sentinels=sentinels,
      scenarios={k:v[0] for k,v in all_results.items()}))

def mde(cells):
    out={}
    for key in SCENARIOS[:-1]:
        candidates=[(c["shift"],c["scenarios"][key]) for c in cells if c["shift"]>0]
        obs=next((d for d,s in candidates if s["rejection_rate"]>=.8),None)
        lower=next((d for d,s in candidates if s["mc_interval"][0]>=.8),None)
        out[key]=dict(grid_observed_ge_80=obs,grid_mc_lower_ge_80=lower)
    return out

def main():
    parser=argparse.ArgumentParser(description=__doc__);parser.add_argument("--output",type=Path,required=True);parser.add_argument("--raw-dir",type=Path)
    args=parser.parse_args();args.output.mkdir(parents=True,exist_ok=False)
    if args.raw_dir:args.raw_dir.mkdir(parents=True,exist_ok=False)
    start=time.perf_counter(); manifest=[];mde_grid={}
    for design in DESIGNS:
        cells=[]
        for shift in EFFECTS:
            name=f"{design}__{round(shift*100):02d}pp"
            if args.raw_dir:
                with (args.raw_dir/(name+".jsonl")).open("xb") as f: cell=run_cell(design,shift,raw=f)
            else:cell=run_cell(design,shift)
            cells.append(cell);path=args.output/(name+".json");path.write_bytes(encode(cell))
            manifest.append(dict(name=name,sha256=hashlib.sha256(path.read_bytes()).hexdigest(),raw_jsonl_sha256=cell["raw_jsonl_sha256"]))
            print(name, R, "trials complete",flush=True)
        mde_grid[design]=mde(cells)
    meta=dict(protocol="MM-IE-03A",source_sha=SOURCE,origin="synthetic",trials=len(manifest)*R,paired_analyses=len(manifest)*R*len(SCENARIOS),
      python=sys.version,numpy=np.__version__,scipy=scipy.__version__,platform=platform.platform(),elapsed_seconds=time.perf_counter()-start,
      cells=manifest,mde_grid=mde_grid,real_causal_effect_authorized=False,population_claim_authorized=False,production_evidence_labels_authorized=False)
    (args.output/"manifest.json").write_text(json.dumps(meta,indent=2,sort_keys=True)+"\n")
if __name__=="__main__":main()
