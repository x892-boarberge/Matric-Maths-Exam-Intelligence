"""Run from repository root: python -m scripts.verify_national_research."""
import json
import time
import subprocess
import sys
import tempfile
import sqlite3
from pathlib import Path
from src.tutor.national_evidence import analyze_export, interval_coverage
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

def export_benchmark(n):
    start=time.perf_counter()
    with tempfile.TemporaryDirectory(prefix="MM-export-") as tmp:
        path=Path(tmp)/"synthetic.db"
        with sqlite3.connect(path) as conn:
            conn.executescript("""
            CREATE TABLE research_assessment(learner_id INTEGER,assessment_id TEXT,origin TEXT,purpose TEXT,assisted INTEGER,previously_exposed INTEGER,mathematically_verified INTEGER,passed INTEGER,timestamp TEXT);
            CREATE TABLE research_membership(learner_id INTEGER,start TEXT,end TEXT,path_json TEXT);
            """)
            conn.executemany("INSERT INTO research_assessment VALUES (?,'control','synthetic','independent_reassessment',0,0,1,?,'2026-01-02T00:00:00+00:00')",((i,i%2) for i in range(n)))
            conn.executemany("INSERT INTO research_membership VALUES (?,'2026-01-01T00:00:00+00:00',NULL,?)",((i,json.dumps([str(i//800000),str(i//80000),str(i//800),str(i//40)])) for i in range(n)))
            conn.execute("CREATE INDEX membership_learner ON research_membership(learner_id)")
        conn.close()
        written=time.perf_counter()
        result=analyze_export(path,"control",origin="synthetic")
        assert result["n"]==n and result["successes"]==n//2
        return dict(n=n,write_seconds=written-start,analysis_seconds=time.perf_counter()-written,result=result)

def main():
    import argparse
    import traceback
    parser=argparse.ArgumentParser()
    parser.add_argument("--skip-regression",action="store_true")
    parser.add_argument("--resume",action="store_true")
    args=parser.parse_args()
    report=dict(synthetic_only=True,population_claim_authorized=False,stages={})
    target=Path("national-research-verification.json")
    if args.resume:
        report=json.loads(target.read_text(encoding="utf-8"))
        if report.get("synthetic_only") is not True or report.get("population_claim_authorized") is not False:
            raise ValueError("Unexpected report scope")
    def save():
        temp=target.with_suffix(".tmp")
        temp.write_text(json.dumps(report,indent=2,allow_nan=False),encoding="utf-8")
        temp.replace(target)
    def stage(name,fn):
        if args.resume and report["stages"].get(name,{}).get("status")=="completed":
            print("PRESERVED",name,flush=True)
            return
        print("START",name,flush=True)
        report["stages"][name]={"status":"running"}
        save()
        try:
            result=fn()
            report["stages"][name]={"status":"completed","result":result}
        except Exception:
            report["stages"][name]={"status":"failed","traceback":traceback.format_exc()}
            print(report["stages"][name]["traceback"],flush=True)
        save()
        print(name,report["stages"][name]["status"],flush=True)
    def regression():
        with tempfile.TemporaryDirectory(prefix="MM-national-") as tmp:
            subprocess.run([sys.executable,"-m","pytest","tests/test_national_research.py",
              "tests/test_population_statistics.py","tests/test_institutional_association.py",
              "tests/test_historical_population.py","tests/test_historical_research_store.py",
              "tests/test_assessment_coverage.py","tests/test_fixed_province_research.py",
              "-p","no:cacheprovider","--basetemp",tmp+"/pytest"],check=True)
        return {"exit_code":0}
    if args.skip_regression:
        report["stages"]["regression"]={"status":"skipped_by_operator"}
        save()
    else:
        stage("regression",regression)
    for n in (2000000,5000000,7000000):
        stage(f"likelihood_{n}",lambda:benchmark(n))
        stage(f"export_{n}",lambda:export_benchmark(n))
    for mechanism in ("MCAR","MAR","MNAR"):
        stage("coverage_"+mechanism,lambda:interval_coverage(range(20),mechanism=mechanism,replicates=20))
    return int(any(s["status"]=="failed" for s in report["stages"].values()))

if __name__=="__main__":
    raise SystemExit(main())
