"""Run the synthetic whole-paper quality gate for 2024/2025 Mathematics P1."""
from __future__ import annotations

import argparse
import json
from pathlib import Path

from src.tutor.whole_paper_quality_gate import run_whole_paper_campaign


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(description=__doc__)
    years = parser.add_mutually_exclusive_group(required=True)
    years.add_argument("--year", type=int, help="single exam year (2024 or 2025)")
    years.add_argument("--years", help="comma-separated exam years, e.g. 2024,2025")
    parser.add_argument("--paper", default="P1", choices=("P1", "P2"))
    parser.add_argument("--include-variants", action="store_true")
    parser.add_argument("--include-teaching", action="store_true")
    parser.add_argument("--seed", type=int, default=20251102)
    parser.add_argument("--scenario-target", type=int, default=1000)
    parser.add_argument("--output", type=Path, help="optional machine-readable JSON output path")
    return parser


def main(argv: list[str] | None = None) -> int:
    args = build_parser().parse_args(argv)
    if args.year is not None:
        selected = [args.year]
    else:
        try:
            selected = [int(value.strip()) for value in args.years.split(",") if value.strip()]
        except ValueError as exc:
            raise SystemExit("--years must be comma-separated integers") from exc
    try:
        report = run_whole_paper_campaign(
            selected,
            paper=args.paper,
            seed=args.seed,
            include_variants=args.include_variants,
            include_teaching=args.include_teaching,
            scenario_target=args.scenario_target,
        )
    except ValueError as exc:
        raise SystemExit(str(exc)) from exc
    rendered = json.dumps(report, ensure_ascii=False, indent=2, sort_keys=True)
    if args.output:
        args.output.parent.mkdir(parents=True, exist_ok=True)
        args.output.write_text(rendered + "\n", encoding="utf-8")
    print(rendered)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
