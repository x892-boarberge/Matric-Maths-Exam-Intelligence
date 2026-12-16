"""Run the independent original-question S7-H campaign and update its ledger evidence."""
from __future__ import annotations

import argparse
import json
from pathlib import Path

from src.tutor.s7_h_holdouts import DEFAULT_REPORT_PATH, ROOT, run_and_write_s7_h


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--output", type=Path, default=DEFAULT_REPORT_PATH)
    args = parser.parse_args(argv)
    report = run_and_write_s7_h(args.output)
    print(json.dumps({
        "status": report["status"],
        "ledger_status": report["ledger_status"],
        "report": report["report_path"],
        "years": report["years"],
        "diagnosis_metrics": report["diagnosis_metrics"],
    }, indent=2, sort_keys=True))
    return 0 if not any(row["s7_h_status"] == "FAIL" for row in report["subquestions"].values()) else 1


if __name__ == "__main__":
    raise SystemExit(main())
