"""Matched temporal evaluation of baseline and calibrated probabilities."""
import pandas as pd
from sklearn.linear_model import LogisticRegression
from sklearn.metrics import brier_score_loss, log_loss
from .knowledge_baseline import history_features, FEATURES

def compare_calibration(events, calibration_start, test_start):
    data=history_features(events)
    a,b=map(pd.Timestamp,(calibration_start,test_start))
    if a.tzinfo is None or b.tzinfo is None or a>=b:
        raise ValueError("Invalid temporal boundaries")
    train=data[data.timestamp<a]
    cal=data[(data.timestamp>=a)&(data.timestamp<b)]
    test=data[data.timestamp>=b]
    if any(x.correct.nunique()!=2 for x in (train,cal,test)):
        raise ValueError("Both classes required in each partition")
    model=LogisticRegression(max_iter=1000).fit(train[FEATURES],train.correct)
    calibrator=LogisticRegression(max_iter=1000).fit(model.decision_function(cal[FEATURES]).reshape(-1,1),cal.correct)
    raw=model.predict_proba(test[FEATURES])[:,1]
    calibrated=calibrator.predict_proba(model.decision_function(test[FEATURES]).reshape(-1,1))[:,1]
    constant=[float(train.correct.mean())]*len(test)
    return {"origin":"synthetic","test_n":len(test),"train_n":len(train),"calibration_n":len(cal),
            "models":{name:{"brier":float(brier_score_loss(test.correct,p)),
                            "log_loss":float(log_loss(test.correct,p))}
                      for name,p in (("constant",constant),("logistic",raw),("calibrated",calibrated))},
            "population_claim_authorized":False,"mastery_decision_authorized":False}
