"""Run offline synthetic research from an audited SQLite export."""
import argparse
import json
from pathlib import Path
from src.tutor.moap_export_reader import read_history
from src.tutor.moap_pipeline import run_educational_research

def main():
    p=argparse.ArgumentParser()
    p.add_argument("export",type=Path)
    p.add_argument("mapping",type=Path)
    p.add_argument("calibration_start")
    p.add_argument("test_start")
    p.add_argument("destination",type=Path)
    p.add_argument("--tracking-directory",type=Path)
    p.add_argument("--deep",action="store_true")
    a=p.parse_args()
    events=read_history(a.export,json.loads(a.mapping.read_text(encoding="utf-8")))
    run_educational_research(events,a.calibration_start,a.test_start,a.destination,
        tracking_directory=a.tracking_directory,deep=a.deep)

if __name__=="__main__":
    main()
