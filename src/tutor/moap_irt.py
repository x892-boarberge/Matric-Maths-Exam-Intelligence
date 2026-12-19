"""EduCDM reference benchmark: distinct item responses, synthetic only."""
import numpy as np
import pandas as pd
from sklearn.metrics import brier_score_loss, log_loss

def benchmark_irt(events, cutoff, *, epochs=20):
    from EduCDM import EMIRT
    from EduCDM.IRT.irt import irt3pl
    required={"learner_id","item_id","timestamp","correct","origin","independent"}
    if set(events.columns)!=required or events.isna().any().any():
        raise ValueError("Invalid evidence schema")
    if not events.origin.eq("synthetic").all() or not pd.api.types.is_bool_dtype(events.independent) or not events.independent.all() or not pd.api.types.is_bool_dtype(events.correct):
        raise ValueError("Independent synthetic binary evidence required")
    if events.duplicated(["learner_id","item_id"]).any():
        raise ValueError("Repeated item responses are not eligible")
    data=events.copy()
    times=data.timestamp.map(pd.Timestamp)
    cutoff=pd.Timestamp(cutoff)
    if cutoff.tzinfo is None or not times.map(lambda t:t.tzinfo is not None).all():
        raise ValueError("Timezone required")
    data["timestamp"]=pd.to_datetime(times,utc=True)
    train=data[data.timestamp<cutoff]
    test=data[data.timestamp>=cutoff]
    users={v:i for i,v in enumerate(sorted(train.learner_id.unique()))}
    items={v:i for i,v in enumerate(sorted(train.item_id.unique()))}
    if not users or not items or train.correct.nunique()!=2:
        raise ValueError("Insufficient training evidence")
    matrix=np.full((len(users),len(items)),-1,dtype=int)
    for row in train.itertuples():
        matrix[users[row.learner_id],items[row.item_id]]=int(row.correct)
    model=EMIRT(matrix,len(users),len(items))
    model.train(lr=.001,epoch=epochs)
    probabilities=irt3pl(np.sum(model.a*(model.stu_prof[:,None,:]-model.b),axis=-1),1,0,model.c)
    eligible=test[test.learner_id.isin(users)&test.item_id.isin(items)]
    if eligible.empty:
        raise ValueError("No known learner/item holdouts")
    p=np.array([probabilities[users[row.learner_id],items[row.item_id]] for row in eligible.itertuples()])
    if not np.isfinite(p).all() or ((p<0)|(p>1)).any():
        raise ValueError("Invalid model probabilities")
    return {"test_n":len(eligible),"excluded_n":len(test)-len(eligible),
            "brier":float(brier_score_loss(eligible.correct,p)),
            "log_loss":float(log_loss(eligible.correct,p,labels=[0,1])),
            "population_claim_authorized":False,"mastery_decision_authorized":False}
