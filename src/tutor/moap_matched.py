"""Frozen-history, matched-item synthetic benchmark."""
import numpy as np
import pandas as pd
from sklearn.linear_model import LogisticRegression
from sklearn.metrics import brier_score_loss, log_loss
from .knowledge_baseline import history_features, FEATURES

def partitions(events, cutoff):
    if "item_id" not in events or events.item_id.isna().any():
        raise ValueError("Item identity required")
    if not events.item_id.map(lambda x:isinstance(x,str) and bool(x.strip())).all():
        raise ValueError("Invalid item identity")
    if events.duplicated(["learner_id","item_id"]).any():
        raise ValueError("Repeated items")
    if events.groupby("item_id").skill_id.nunique().gt(1).any():
        raise ValueError("Inconsistent item skill")
    data=history_features(events.drop(columns="item_id"))
    items=events.copy()
    items["timestamp"]=pd.to_datetime(items.timestamp,utc=True)
    data=data.merge(items[["learner_id","timestamp","item_id"]],on=["learner_id","timestamp"],validate="one_to_one")
    cutoff=pd.Timestamp(cutoff)
    if cutoff.tzinfo is None:
        raise ValueError("Aware cutoff required")
    train=data[data.timestamp<cutoff]
    future=data[data.timestamp>=cutoff]
    # First future response only: all models use frozen pre-cutoff history.
    target=future.groupby("learner_id",sort=False).head(1)
    test=target[target.learner_id.isin(train.learner_id)&target.item_id.isin(train.item_id)&target.skill_id.isin(train.skill_id)]
    if train.correct.nunique()!=2 or test.correct.nunique()!=2:
        raise ValueError("Both classes required")
    return train,test,len(future)

def calibration_partitions(events, cutoff, test_start):
    train, calibration, _ = partitions(events, cutoff)
    cutoff, test_start = pd.Timestamp(cutoff), pd.Timestamp(test_start)
    if test_start.tzinfo is None or test_start <= cutoff:
        raise ValueError("Invalid calibration boundary")
    calibration = calibration[calibration.timestamp < test_start]
    # Remove calibration responses before computing any test history.
    times = pd.to_datetime(events.timestamp, utc=True)
    frozen = events[(times < cutoff) | (times >= test_start)]
    _, test, future_n = partitions(frozen, cutoff)
    if calibration.correct.nunique() != 2:
        raise ValueError("Both calibration classes required")
    return train, calibration, test, future_n

def benchmark(events, cutoff, *, test_start=None, epochs=10, seed=42, max_cells=1000000):
    import torch
    from pykt.models.dkt import DKT
    from EduCDM import EMIRT
    from EduCDM.IRT.irt import irt3pl
    calibration=None
    if test_start is None:
        train,test,future_n=partitions(events,cutoff)
    else:
        train,calibration,test,future_n=calibration_partitions(events,cutoff,test_start)
    users={v:i for i,v in enumerate(sorted(train.learner_id.unique()))}
    items={v:i for i,v in enumerate(sorted(train.item_id.unique()))}
    skills={v:i for i,v in enumerate(sorted(train.skill_id.unique()))}
    if epochs<1 or len(users)*len(items)>max_cells:
        raise ValueError("Invalid epochs or dense matrix exceeds budget")
    logistic=LogisticRegression(max_iter=1000).fit(train[FEATURES],train.correct)
    matrix=np.full((len(users),len(items)),-1,dtype=int)
    for row in train.itertuples():
        matrix[users[row.learner_id],items[row.item_id]]=int(row.correct)
    state=np.random.get_state()
    try:
        np.random.seed(seed)
        irt=EMIRT(matrix,len(users),len(items))
        irt.train(lr=.001,epoch=epochs)
    finally:
        np.random.set_state(state)
    ip=irt3pl(np.sum(irt.a*(irt.stu_prof[:,None,:]-irt.b),axis=-1),1,0,irt.c)
    torch.manual_seed(seed)
    dkt=DKT(len(skills),32)
    opt=torch.optim.Adam(dkt.parameters(),lr=.001)
    sequences={u:(torch.tensor([skills[s] for s in g.skill_id]),torch.tensor(g.correct.astype(int).tolist())) for u,g in train.groupby("learner_id")}
    if not any(len(q)>1 for q,y in sequences.values()):
        raise ValueError("No training transitions")
    dkt.train()
    for _ in range(epochs):
        for q,y in sequences.values():
            if len(q)<2:
                continue
            p=dkt(q[:-1][None,:],y[:-1][None,:])[0].gather(1,q[1:,None]).squeeze(1)
            loss=torch.nn.functional.binary_cross_entropy(p,y[1:].float())
            opt.zero_grad()
            loss.backward()
            opt.step()
    dkt.eval()
    dp=[]
    with torch.no_grad():
        for row in test.itertuples():
            q,y=sequences[row.learner_id]
            dp.append(float(dkt(q[None,:],y[None,:])[0,-1,skills[row.skill_id]]))
    predictions={"constant":np.full(len(test),train.correct.mean()),"logistic":logistic.predict_proba(test[FEATURES])[:,1],"dkt":dp,"irt":[ip[users[r.learner_id],items[r.item_id]] for r in test.itertuples()]}
    if calibration is not None:
        calibrator=LogisticRegression(max_iter=1000).fit(logistic.decision_function(calibration[FEATURES]).reshape(-1,1),calibration.correct)
        predictions["calibrated_logistic"]=calibrator.predict_proba(logistic.decision_function(test[FEATURES]).reshape(-1,1))[:,1]
    metrics={}
    for name,p in predictions.items():
        p=np.asarray(p)
        if not np.isfinite(p).all() or ((p<0)|(p>1)).any():
            raise ValueError("Invalid probabilities: "+name)
        metrics[name]={"test_n":len(test),"excluded_n":future_n-len(test),"brier":float(brier_score_loss(test.correct,p)),"log_loss":float(log_loss(test.correct,p,labels=[0,1]))}
    return {"origin":"synthetic","train_n":len(train),"calibration_n":0 if calibration is None else len(calibration),"test_n":len(test),"excluded_future_n":future_n-len(test),"seed":seed,"models":metrics,"population_claim_authorized":False,"mastery_decision_authorized":False}
