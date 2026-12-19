"""Ten-seed pipeline verification, not inferential."""
import json
import statistics
import sys
import importlib.metadata
from scripts.run_moap_matched import fixture
from src.tutor.moap_matched import benchmark

def main():
    seeds=list(range(42,52))
    runs=[]
    for seed in seeds:
        runs.append(benchmark(fixture(seed),"2026-01-07T00:00:00Z",test_start="2026-01-09T00:00:00Z",seed=seed,epochs=10))
    summary={name:{metric:{"mean":statistics.mean(r["models"][name][metric] for r in runs),"sd":statistics.stdev(r["models"][name][metric] for r in runs)} for metric in ("brier","log_loss")} for name in runs[0]["models"]}
    result={"classification":"pipeline verification, not inferential","seeds":seeds,"learners_per_seed":80,"epochs":10,"train_cutoff":"2026-01-07T00:00:00Z","test_start":"2026-01-09T00:00:00Z","versions":{p:importlib.metadata.version(p) for p in ("torch","pykt-toolkit","EduCDM","numpy","pandas","scikit-learn")},"runs":runs,"summary":summary,"population_claim_authorized":False}
    with open(sys.argv[1],"x",encoding="utf-8") as f:
        json.dump(result,f,indent=2,allow_nan=False)
    print(json.dumps(result,indent=2))
if __name__=="__main__":
    main()
