"""Render a synthetic aggregate report using an installed Quarto CLI."""
import argparse
import json
import shutil
import subprocess
from pathlib import Path
from tempfile import TemporaryDirectory

def main():
    parser=argparse.ArgumentParser()
    parser.add_argument("metrics",type=Path)
    parser.add_argument("destination",type=Path)
    args=parser.parse_args()
    report=json.loads(args.metrics.read_text(encoding="utf-8"))
    if report.get("origin")!="synthetic" or report.get("population_claim_authorized") is not False:
        raise ValueError("Only synthetic research reports")
    quarto=shutil.which("quarto")
    if quarto is None:
        raise RuntimeError("Quarto CLI is required")
    template=Path(__file__).resolve().parents[1]/"docs/research-governance/moap-report.qmd"
    with TemporaryDirectory() as tmp:
        root=Path(tmp)
        shutil.copyfile(template,root/"report.qmd")
        (root/"moap-metrics.json").write_text(json.dumps(report,allow_nan=False),encoding="utf-8")
        subprocess.run([quarto,"render","report.qmd","--to","html"],cwd=root,check=True)
        with args.destination.open("xb") as output:
            output.write((root/"report.html").read_bytes())

if __name__=="__main__":
    main()
