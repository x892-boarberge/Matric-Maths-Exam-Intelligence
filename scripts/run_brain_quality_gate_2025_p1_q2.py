"""Run the isolated synthetic learner quality gate for 2025 P1 Question 2."""
from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from src.tutor.brain_quality_gate_2025_p1_q2 import concise_report, run_quality_gate


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--seed", type=int, default=20251102)
    parser.add_argument(
        "--skip-cli-smoke", action="store_true",
        help="Skip the representative CLI picker/single-anchor exercise.",
    )
    args = parser.parse_args()
    result = run_quality_gate(args.seed, include_cli_smoke=not args.skip_cli_smoke)
    print(json.dumps(concise_report(result), indent=2, ensure_ascii=False, sort_keys=True))


if __name__ == "__main__":
    main()
