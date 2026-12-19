"""Offline synthetic research orchestration; no production learner writes."""
import json
from .knowledge_baseline import evaluate_baseline
from .moap_calibration import calibrated_predictions
from .moap_dkt import benchmark_dkt
from .moap_tracking import track_metrics

def run_educational_research(events, calibration_start, test_start, destination, *, tracking_directory=None, deep=False):
    baseline=evaluate_baseline(events,test_start)
    calibrated=calibrated_predictions(events,calibration_start,test_start)
    calibrated.pop("predictions")
    results={"origin":"synthetic","population_claim_authorized":False,
             "mastery_decision_authorized":False,"baseline":baseline,"calibrated":calibrated,
             "comparison_warning":"Different training windows and eligible rows; not a head-to-head ranking."}
    if deep:
        results["dkt"]=benchmark_dkt(events,test_start)
    if tracking_directory is not None:
        metrics={f"{name}.{key}":value for name,section in results.items() if isinstance(section,dict)
                 for key,value in section.items() if type(value) in (int,float)}
        results["tracking_run_id"]=track_metrics(tracking_directory,"synthetic-education",metrics,origin="synthetic")
    payload=json.dumps(results,allow_nan=False,indent=2)
    with open(destination,"x",encoding="utf-8") as stream:
        stream.write(payload)
    return results
