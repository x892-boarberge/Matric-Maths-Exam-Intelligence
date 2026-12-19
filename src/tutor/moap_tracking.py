"""Local experiment tracking, aggregate synthetic metrics only."""
import math
from pathlib import Path

def track_metrics(directory, experiment, metrics, *, origin):
    import mlflow
    if origin != "synthetic":
        raise ValueError("Synthetic research only")
    if not metrics or any(type(v) not in (int,float) or not math.isfinite(v) for v in metrics.values()):
        raise ValueError("Finite scalar metrics required")
    client = mlflow.MlflowClient(tracking_uri=Path(directory).resolve().as_uri())
    existing = client.get_experiment_by_name(experiment)
    eid = existing.experiment_id if existing else client.create_experiment(experiment)
    run = client.create_run(eid,tags={"origin":"synthetic","population_claim_authorized":"false"})
    rid = run.info.run_id
    try:
        for key,value in metrics.items():
            client.log_metric(rid,key,value)
        client.set_terminated(rid,status="FINISHED")
    except Exception:
        client.set_terminated(rid,status="FAILED")
        raise
    return rid
