"""Three chronological partitions; synthetic research only."""
import pandas as pd
from sklearn.linear_model import LogisticRegression
from sklearn.metrics import brier_score_loss, log_loss
from .knowledge_baseline import history_features, FEATURES

def calibrated_predictions(events, calibration_start, test_start):
    data = history_features(events)
    a,b = map(pd.Timestamp,(calibration_start,test_start))
    if a.tzinfo is None or b.tzinfo is None or a >= b:
        raise ValueError("Ordered timezone-aware cutoffs required")
    train = data[data.timestamp < a]
    cal = data[(data.timestamp >= a)&(data.timestamp < b)]
    test = data[data.timestamp >= b]
    if any(x.correct.nunique()!=2 for x in (train,cal,test)):
        raise ValueError("Both classes required in every partition")
    model = LogisticRegression(max_iter=1000).fit(train[FEATURES],train.correct)
    calibrator = LogisticRegression(max_iter=1000).fit(
        model.decision_function(cal[FEATURES]).reshape(-1,1),cal.correct)
    raw = model.predict_proba(test[FEATURES])[:,1]
    p = calibrator.predict_proba(model.decision_function(test[FEATURES]).reshape(-1,1))[:,1]
    return {"train_n":len(train),"calibration_n":len(cal),"test_n":len(test),
            "raw_brier":float(brier_score_loss(test.correct,raw)),
            "calibrated_brier":float(brier_score_loss(test.correct,p)),
            "log_loss":float(log_loss(test.correct,p)),
            "population_claim_authorized":False,
            "mastery_decision_authorized":False,
            "predictions":test[["learner_id","skill_id","timestamp"]].assign(probability_correct=p,risk=1-p)}
