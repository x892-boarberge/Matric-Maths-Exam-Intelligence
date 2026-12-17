"""Run from repository root: python -m scripts.verify_national_research."""
import json
import time
import subprocess
import sys
import tempfile
from src.tutor.national_research import NationalREML

def benchmark(n):
    start=time.perf_counter()
    model=NationalREML()
    for i in range(n):
        c=i//40
        path=tuple(map(str,(c//20000,c//2000,c//20,c)))
        model.add(path, float(30+i%41+c%7))
    aggregated=time.perf_counter()
    likelihood=model.nll([4,9,16,25,36])
    return dict(n=model.n,classrooms=len(model.leaves),aggregation_seconds=aggregated-start,
                likelihood_seconds=time.perf_counter()-aggregated,nll=likelihood)

def main():
    with tempfile.TemporaryDirectory(prefix="MM-national-") as tmp:
        result=subprocess.run([sys.executable,"-m","pytest","tests/test_national_research.py",
          "tests/test_population_statistics.py","tests/test_institutional_association.py",
          "tests/test_historical_population.py","tests/test_historical_research_store.py",
          "tests/test_assessment_coverage.py","tests/test_fixed_province_research.py",
          "-p","no:cacheprovider","--basetemp",tmp+"/pytest"])
    report=dict(test_exit_code=result.returncode,benchmarks=[benchmark(n) for n in (2000000,5000000,7000000)],
                synthetic_only=True,population_claim_authorized=False)
    with open("national-research-verification.json","w",encoding="utf-8") as f:
        json.dump(report,f,indent=2,allow_nan=False)
    return result.returncode

if __name__=="__main__":
    raise SystemExit(main())
