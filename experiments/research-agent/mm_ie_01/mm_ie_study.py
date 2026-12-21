"""Synthetic active-comparator experiment; no production or real learner data."""
from __future__ import annotations
import argparse, copy, hashlib, json, platform, sys, time
from datetime import datetime,timedelta,timezone
from pathlib import Path
import numpy as np
import scipy
from scipy.special import expit
from mm_ie_evidence import adjudicate,summarize,STAGES

SOURCE="9584573cf549d183b6a9671ecd398f16ba4fbc3e"
T0=datetime(2026,1,1,tzinfo=timezone.utc)
AS_OF=(T0+timedelta(days=45)).isoformat()
SCOPE={"origin":"synthetic","skill":"synthetic_algebra","target":"synthetic_target_error"}
SCENARIOS=("complete","MCAR","MAR","MNAR")
N=100

def when(days): return (T0+timedelta(days=days)).isoformat()
def item(name,family):
    return dict(item_id="synthetic_item_"+name,
                fingerprint=hashlib.sha256(("synthetic_content_"+name).encode()).hexdigest(),
                family="synthetic_family_"+family,content_verified=True)
def assessment(learner,stage,name,family,days,success):
    return dict(SCOPE,learner_id=learner,attempt_id=learner+"_"+stage,stage=stage,
                timestamp=when(days),**item(name,family),assisted=False,
                previously_exposed=False,prior_exposure_verified=True,seen_fingerprints_before=[],
                mathematically_verified=True,target_opportunity=True,passed=bool(success),
                target_present=not bool(success))
def episode(learner,classroom,strategy,outcomes):
    baseline=assessment(learner,"baseline","base","base",-1,False)
    # Same item immediate retry is intentionally not independent evidence.
    immediate=assessment(learner,"immediate","base","base",.3,outcomes[0])
    immediate.update(previously_exposed=True,assisted=True)
    transfer=assessment(learner,"transfer","transfer","alternative",3,outcomes[1])
    retention=assessment(learner,"retention","retention","alternative",33,outcomes[2])
    delivery=dict(SCOPE,learner_id=learner,delivery_id=learner+"_delivery",delivery_verified=True,
                  timestamp=when(.1),strategy=strategy,version="synthetic_"+strategy+"_v1",
                  examples=[item("worked_"+strategy,"example")])
    return dict(SCOPE,learner_id=learner,episode_id=learner+"_episode",classroom=classroom,
                strategy=strategy,assigned_version="synthetic_"+strategy+"_v1",allocation_method="synthetic_block_randomized",allocation_source="synthetic_seeded_roster",
                assigned_at=when(0),baseline=baseline,delivery=delivery,assessments=[immediate,transfer,retention])

def generate(seed):
    rng=np.random.default_rng(seed); n=240
    classroom=np.repeat(np.arange(12),20); assigned=np.concatenate([rng.permutation(np.repeat([0,1],10)) for _ in range(12)])
    prior=rng.normal(size=n); latent=rng.normal(size=12)[classroom]
    base=np.array([.2,-.4,-.8])[None,:]+.55*prior[:,None]+.8*latent[:,None]
    u=rng.random((n,3))
    potential_a=u<expit(base);potential_b=u<expit(base+np.array([.9,.55,.35]))
    actual=np.where(assigned[:,None]==1,potential_b,potential_a)
    records=[episode("synthetic_"+str(i),"class_"+str(classroom[i]),"B" if assigned[i] else "A",actual[i]) for i in range(n)]
    return records,prior,assigned,actual,potential_a,potential_b

def observation_mask(seed,scenario,prior,assigned,outcomes):
    keep=np.ones(outcomes.shape,bool)
    if scenario=="complete": return keep
    for j in (1,2):
        if scenario=="MCAR": p=np.full(len(prior),.7);offset=3893
        elif scenario=="MAR": p=np.clip(expit(.8+.7*prior),.03,.97);offset=18121
        elif scenario=="MNAR": p=np.clip(expit(.4+1.5*outcomes[:,j]-1.4*assigned),.03,.97);offset=29791
        else: raise ValueError("unknown scenario")
        keep[:,j]=np.random.default_rng(seed+offset+100000*j).random(len(prior))<p
    return keep

def one_trial(seed):
    records,prior,assigned,actual,pa,pb=generate(seed)
    truth={k:float(pb[:,j].mean()-pa[:,j].mean()) for j,k in enumerate(STAGES)}
    ref={k:float(actual[assigned==1,j].mean()-actual[assigned==0,j].mean()) for j,k in enumerate(STAGES)}
    result={}
    for scenario in SCENARIOS:
        keep=observation_mask(seed,scenario,prior,assigned,actual)
        # copy only the assessment list; source events remain identical and unmodified.
        exports=[dict(e,assessments=[a for j,a in enumerate(e["assessments"]) if keep[i,j]]) for i,e in enumerate(records)]
        rows=adjudicate(exports,AS_OF); summary=summarize(rows)
        result[scenario]=dict(seed=seed,scenario=scenario,finite_causal_truth=truth,
                              complete_assigned_difference=ref,summary=summary)
    return result

def summarize_trials(rows):
    if not rows or len({r["seed"] for r in rows})!=len(rows) or len({r["scenario"] for r in rows})!=1:
        raise ValueError("single scenario, distinct seed trials required")
    result={}
    for k in STAGES:
        endpoints=[r["summary"]["endpoints"][k] for r in rows]
        good=[(r,e["observed_difference_B_minus_A"]) for r,e in zip(rows,endpoints) if e["observed_difference_B_minus_A"] is not None]
        err=np.array([x-r["finite_causal_truth"][k] for r,x in good])
        paired=np.array([x-r["complete_assigned_difference"][k] for r,x in good])
        bounds=[e["assigned_difference_missingness_bounds"] for e in endpoints]
        if any(b is None for b in bounds): raise ValueError("analysis window not mature")
        result[k]=dict(trials=len(rows),observed_difference_available=len(good),
            mean_true_finite_ATE=float(np.mean([r["finite_causal_truth"][k] for r in rows])),
            mean_complete_assigned_difference=float(np.mean([r["complete_assigned_difference"][k] for r in rows])),
            mean_observed_difference=float(np.mean([x for _,x in good])) if good else None,
            bias_vs_finite_ATE=float(err.mean()) if len(err) else None,
            rmse_vs_finite_ATE=float(np.sqrt(np.mean(err**2))) if len(err) else None,
            paired_bias_vs_complete=float(paired.mean()) if len(paired) else None,
            paired_rmse_vs_complete=float(np.sqrt(np.mean(paired**2))) if len(paired) else None,
            mean_missingness_bound_width=float(np.mean([hi-lo for lo,hi in bounds])),
            complete_assigned_difference_inside=sum(lo-1e-12<=r["complete_assigned_difference"][k]<=hi+1e-12 for r,(lo,hi) in zip(rows,bounds)),
            arms={s:dict(assigned=sum(e[s]["assigned"] for e in endpoints),measured=sum(e[s]["measured"] for e in endpoints),
                         success=sum(e[s]["success"] for e in endpoints),failure=sum(e[s]["failure"] for e in endpoints))
                  for s in ("A","B")})
    return result

def main():
    parser=argparse.ArgumentParser(description=__doc__);parser.add_argument("--output",type=Path,required=True)
    args=parser.parse_args();start=time.perf_counter()
    groups={k:[] for k in SCENARIOS}
    with args.output.open("x",encoding="utf-8") as f:
        for i,seed in enumerate(range(2026133001,2026133001+N),1):
            for k,v in one_trial(seed).items(): groups[k].append(v)
            if i%20==0: print(f"{i}/{N} independent synthetic trials completed",flush=True)
        data=dict(protocol="MM-IE-01",source_sha=SOURCE,origin="synthetic",real_causal_effect_authorized=False,
                  population_claim_authorized=False,mastery_policy_change_authorized=False,python=sys.version,
                  numpy=np.__version__,scipy=scipy.__version__,platform=platform.platform(),
                  independent_trials=N,analyses=N*len(SCENARIOS),elapsed_seconds=time.perf_counter()-start,
                  summaries={k:summarize_trials(v) for k,v in groups.items()},runs=groups)
        json.dump(data,f,indent=2,allow_nan=False);f.write("\n")
if __name__=="__main__": main()
