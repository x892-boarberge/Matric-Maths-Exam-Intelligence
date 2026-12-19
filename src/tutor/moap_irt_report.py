"""Separate IRT research report; not a ranking against skill-level DKT."""
import json
from .moap_irt import benchmark_irt
from .moap_tracking import track_metrics

def run_irt_report(events, cutoff, destination, *, tracking_directory=None):
    metrics=benchmark_irt(events,cutoff)
    report={"origin":"synthetic","irt":metrics,"population_claim_authorized":False,
            "comparison_warning":"Item-level holdouts differ from skill-level tracing."}
    if tracking_directory is not None:
        report["tracking_run_id"]=track_metrics(tracking_directory,"synthetic-irt",
            {k:v for k,v in metrics.items() if type(v) in (int,float)},origin="synthetic")
    with open(destination,"x",encoding="utf-8") as stream:
        stream.write(json.dumps(report,allow_nan=False,indent=2))
    return report
