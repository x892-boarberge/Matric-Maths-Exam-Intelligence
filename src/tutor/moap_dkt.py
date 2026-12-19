"""Experimental pyKT DKT benchmark on strictly chronological synthetic events."""
import pandas as pd
from .knowledge_baseline import history_features

def benchmark_dkt(events, cutoff, *, epochs=10, seed=42):
    import torch
    from pykt.models.dkt import DKT
    from sklearn.metrics import brier_score_loss, log_loss
    data=history_features(events)
    cutoff=pd.Timestamp(cutoff)
    if cutoff.tzinfo is None or epochs<1:
        raise ValueError("Aware cutoff and positive epochs required")
    vocab={s:i for i,s in enumerate(sorted(data.loc[data.timestamp<cutoff,"skill_id"].unique()))}
    if not vocab:
        raise ValueError("Empty training vocabulary")
    torch.manual_seed(seed)
    model=DKT(len(vocab),32)
    optimizer=torch.optim.Adam(model.parameters(),lr=.001)
    sequences=[]
    excluded=0
    for _,g in data.groupby("learner_id"):
        if not g.skill_id.isin(vocab).all():
            excluded+=len(g)
            continue
        q=torch.tensor([vocab[s] for s in g.skill_id],dtype=torch.long)
        y=torch.tensor(g.correct.astype(int).tolist(),dtype=torch.long)
        train=torch.tensor((g.timestamp<cutoff).tolist(),dtype=torch.bool)
        if len(q)>1:
            sequences.append((q,y,train))
    model.train()
    for _ in range(epochs):
        for q,y,train in sequences:
            n=int(train.sum())
            if n<2:
                continue
            pred=model(q[:n-1][None,:],y[:n-1][None,:])[0].gather(1,q[1:n,None]).squeeze(1)
            loss=torch.nn.functional.binary_cross_entropy(pred,y[1:n].float())
            optimizer.zero_grad()
            loss.backward()
            optimizer.step()
    model.eval()
    predictions,labels=[],[]
    with torch.no_grad():
        for q,y,train in sequences:
            pred=model(q[:-1][None,:],y[:-1][None,:])[0].gather(1,q[1:,None]).squeeze(1)
            mask=~train[1:]
            predictions.extend(pred[mask].tolist())
            labels.extend(y[1:][mask].tolist())
    if not labels:
        raise ValueError("No eligible evaluation transitions")
    return {"test_n":len(labels),"excluded_unknown_skill_events":excluded,
            "brier":float(brier_score_loss(labels,predictions)),
            "log_loss":float(log_loss(labels,predictions,labels=[0,1])),
            "population_claim_authorized":False,"mastery_decision_authorized":False}
