"""Synthetic-only research episode adjudicator (no learner-store access)."""
from collections import Counter
from datetime import datetime,timedelta
import math

ORIGIN="synthetic"
STAGES=("immediate","transfer","retention")
WINDOWS={"immediate":(0,1),"transfer":(1,8),"retention":(30,38)}
STRATEGIES=("A","B")
MEASURED={"success","failure"}

def stamp(v):
    if not isinstance(v,str): raise ValueError("timestamp required")
    d=datetime.fromisoformat(v)
    if d.utcoffset() is None: raise ValueError("explicit time zone required")
    return d

def nonempty(v):
    return isinstance(v,str) and bool(v.strip())

def item_valid(e):
    return all(nonempty(e.get(k)) for k in ("item_id","fingerprint","family")) and e.get("content_verified") is True

def match(e,episode):
    return (e.get("origin")==ORIGIN and e.get("learner_id")==episode["learner_id"] and
            e.get("skill")==episode["skill"] and e.get("target")==episode["target"])

def baseline_valid(e,episode,assigned):
    return (match(e,episode) and item_valid(e) and e.get("mathematically_verified") is True
        and e.get("target_opportunity") is True and e.get("assisted") is False
        and e.get("previously_exposed") is False and e.get("prior_exposure_verified") is True
        and isinstance(e.get("seen_fingerprints_before"),list)
        and all(nonempty(x) for x in e["seen_fingerprints_before"])
        and e.get("fingerprint") not in e["seen_fingerprints_before"] and e.get("passed") is False
        and e.get("target_present") is True and nonempty(e.get("attempt_id"))
        and stamp(e.get("timestamp"))<assigned)

def delivery_status(e,assigned,as_of):
    d=e.get("delivery")
    if d is None: return "not_delivered"
    try:
        if (not match(d,e) or d.get("delivery_verified") is not True or
            not nonempty(d.get("delivery_id")) or not nonempty(d.get("version"))
            or d.get("strategy") not in STRATEGIES or
            not assigned<=stamp(d.get("timestamp"))<assigned+timedelta(days=1)
            or stamp(d.get("timestamp"))>as_of
            or not isinstance(d.get("examples"),list)
            or any(not item_valid(x) for x in d["examples"])):
            return "unverified_delivery"
    except (TypeError,ValueError): return "unverified_delivery"
    if d["strategy"]!=e["strategy"]: return "crossover"
    return "as_assigned" if d["version"]==e["assigned_version"] else "version_deviation"

def validate_episode(e,cutoff):
    if (e.get("origin")!=ORIGIN or not all(nonempty(e.get(k)) for k in ("episode_id","learner_id","classroom","skill","target","allocation_source","assigned_version"))
        or e.get("strategy") not in STRATEGIES or e.get("allocation_method")!="synthetic_block_randomized"):
        raise ValueError("invalid synthetic pre-allocation roster")
    assigned=stamp(e.get("assigned_at"))
    if assigned>cutoff or not baseline_valid(e.get("baseline",{}),e,assigned):
        raise ValueError("baseline/assignment must be valid before outcome collection")
    a=e.get("assessments")
    if not isinstance(a,list) or any(not isinstance(x,dict) or x.get("stage") not in STAGES for x in a):
        raise ValueError("invalid assessment roster")
    # No mixed or real-origin evidence inside the proposed synthetic contract.
    if any(x.get("origin")!=ORIGIN for x in a) or (e.get("delivery") is not None and e["delivery"].get("origin")!=ORIGIN):
        raise ValueError("synthetic-only evidence")
    return assigned

def stage_result(e,stage,assigned,as_of):
    lo,hi=WINDOWS[stage]; start=assigned+timedelta(days=lo); end=assigned+timedelta(days=hi)
    # Do not analyze the final planned endpoint before its window has closed.
    if as_of<end: return "pending"
    matches=[a for a in e["assessments"] if a["stage"]==stage]
    if not matches: return "missing"
    if len(matches)!=1: return "ambiguous_stage"
    a=matches[0]
    try:
        when=stamp(a.get("timestamp"))
        if not start<=when<end or when>as_of: return "outside_window"
        if not nonempty(a.get("attempt_id")) or not match(a,e): return "identity_mismatch"
        if not item_valid(a) or a.get("mathematically_verified") is not True or a.get("target_opportunity") is not True:
            return "unverified_measurement"
        if type(a.get("passed")) is not bool or type(a.get("target_present")) is not bool:
            return "unknown_measurement"
        if stage!="immediate":
            if a.get("assisted") is not False: return "assisted"
            if a.get("previously_exposed") is not False or a.get("prior_exposure_verified") is not True:
                return "exposure_unverified"
            history=a.get("seen_fingerprints_before")
            if not isinstance(history,list) or any(not nonempty(x) for x in history):
                return "exposure_unverified"
            old=[e["baseline"]]
            d=e.get("delivery")
            if d is not None:
                # An incomplete or untrusted recorded intervention may hide an exposure.
                if delivery_status(e,assigned,as_of)=="unverified_delivery": return "delivery_exposure_unverified"
                old.extend(d["examples"])
            for prev in e["assessments"]:
                if prev is a: continue
                # Invalid prior timestamps cannot establish complete chronology.
                if stamp(prev.get("timestamp"))<when:
                    if not item_valid(prev): return "exposure_unverified"
                    old.append(prev)
            if a["fingerprint"] in history or any(a["fingerprint"]==p["fingerprint"] or a["item_id"]==p["item_id"] for p in old):
                return "repeated_item"
            if stage=="transfer":
                source=[e["baseline"],*(d["examples"] if d is not None else [])]
                if any(a["family"]==p["family"] for p in source): return "not_structural_transfer"
        return "success" if a["passed"] and not a["target_present"] else "failure"
    except (KeyError,ValueError,TypeError):
        return "invalid_measurement"

def adjudicate(episodes,as_of):
    cutoff=stamp(as_of);rows=[];learners=set();identities=set();attempts=set();deliveries=set()
    for e in episodes:
        assigned=validate_episode(e,cutoff)
        if e["learner_id"] in learners or e["episode_id"] in identities:
            raise ValueError("one unique randomized episode per learner required")
        learners.add(e["learner_id"]);identities.add(e["episode_id"])
        d=e.get("delivery")
        if d is not None and nonempty(d.get("delivery_id")):
            if d["delivery_id"] in deliveries: raise ValueError("delivery reused within export")
            deliveries.add(d["delivery_id"])
        for event in [e["baseline"],*e["assessments"]]:
            aid=event.get("attempt_id")
            if nonempty(aid):
                if aid in attempts: raise ValueError("attempt reused within export")
                attempts.add(aid)
        s={k:stage_result(e,k,assigned,cutoff) for k in STAGES}
        joint=("pending" if "pending" in (s["transfer"],s["retention"]) else
            "success" if s["transfer"]==s["retention"]=="success" else
            "failure" if "failure" in (s["transfer"],s["retention"]) else "unknown")
        rows.append(dict(learner_id=e["learner_id"],classroom=e["classroom"],strategy=e["strategy"],
                         delivery=delivery_status(e,assigned,cutoff),**s,joint=joint))
    if not rows: raise ValueError("empty allocation roster")
    return rows

def risk(rows,field):
    n=len(rows)
    c=Counter(r[field] for r in rows);s=c["success"];f=c["failure"];measured=s+f
    return dict(assigned=n,measured=measured,success=s,failure=f,unknown=n-measured,
                pending=c["pending"],statuses=dict(c),observed_rate=s/measured if measured else None,
                assigned_risk_bounds=[s/n,(n-f)/n] if n else None)

def summarize(rows):
    arms={s:[r for r in rows if r["strategy"]==s] for s in STRATEGIES}
    if any(not a for a in arms.values()): raise ValueError("two assigned strategy arms required")
    stages={}
    for k in (*STAGES,"joint"):
        a,b=(risk(arms[s],k) for s in STRATEGIES)
        ready=not(a["pending"] or b["pending"])
        observed=(b["observed_rate"]-a["observed_rate"]) if ready and a["observed_rate"] is not None and b["observed_rate"] is not None else None
        alo,ahi=a["assigned_risk_bounds"];blo,bhi=b["assigned_risk_bounds"]
        stages[k]=dict(A=a,B=b,ready=ready,observed_difference_B_minus_A=observed,
                       assigned_difference_missingness_bounds=[blo-ahi,bhi-alo] if ready else None)
    return dict(assigned=len(rows),delivery={s:dict(Counter(r["delivery"] for r in arms[s])) for s in STRATEGIES},
                endpoints=stages,origin=ORIGIN,population_claim_authorized=False,
                real_causal_effect_authorized=False,mastery_policy_change_authorized=False)
