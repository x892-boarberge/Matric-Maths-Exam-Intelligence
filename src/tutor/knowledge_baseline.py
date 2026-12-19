"""Offline predictive research only; never changes mastery or diagnosis."""
import pandas as pd
from sklearn.linear_model import LogisticRegression
from sklearn.metrics import brier_score_loss, log_loss, roc_auc_score

FEATURES = ["prior_count", "prior_correct", "skill_count", "skill_correct"]

def history_features(events):
    required = {"learner_id","skill_id","timestamp","correct","origin","independent"}
    if set(events.columns) != required or events.isna().any().any():
        raise ValueError("Incomplete or unexpected evidence")
    if not events.origin.eq("synthetic").all() or not events.independent.map(lambda x: isinstance(x,bool) and x).all():
        raise ValueError("Only synthetic independent evidence")
    if not pd.api.types.is_bool_dtype(events.correct):
        raise ValueError("Boolean correctness required")
    for name in ("learner_id","skill_id"):
        if not events[name].map(lambda x: isinstance(x,str) and bool(x.strip())).all():
            raise ValueError("Invalid identity")
    data = events.copy()
    times = data.timestamp.map(pd.Timestamp)
    if not times.map(lambda x: x.tzinfo is not None).all():
        raise ValueError("Timezone required")
    data["timestamp"] = pd.to_datetime(times,utc=True)
    if data.duplicated(["learner_id","timestamp"]).any():
        raise ValueError("Ambiguous event order")
    data = data.sort_values("timestamp").reset_index(drop=True)
    for keys, prefix in [(["learner_id"],"prior"),(["learner_id","skill_id"],"skill")]:
        groups = data.groupby(keys,sort=False)
        data[prefix+"_count"] = groups.cumcount()
        data[prefix+"_correct"] = groups.correct.cumsum()-data.correct.astype(int)
    return data

def evaluate_baseline(events, cutoff):
    data = history_features(events)
    cutoff = pd.Timestamp(cutoff)
    if cutoff.tzinfo is None:
        raise ValueError("Timezone required")
    train = data[data.timestamp < cutoff]
    test = data[data.timestamp >= cutoff]
    if train.correct.nunique()!=2 or test.correct.nunique()!=2:
        raise ValueError("Both classes required in each temporal partition")
    model = LogisticRegression(max_iter=1000).fit(train[FEATURES],train.correct)
    p = model.predict_proba(test[FEATURES])[:,1]
    base = [float(train.correct.mean())]*len(test)
    return {"train_n":len(train),"test_n":len(test),
            "brier":float(brier_score_loss(test.correct,p)),
            "baseline_brier":float(brier_score_loss(test.correct,base)),
            "log_loss":float(log_loss(test.correct,p)),
            "auc":float(roc_auc_score(test.correct,p)),
            "population_claim_authorized":False,"mastery_decision_authorized":False,
            "evaluation":"chronological_online_history"}
