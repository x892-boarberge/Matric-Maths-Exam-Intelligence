"""Generate year-scoped compound-growth variants for 2024/2025 P1 Q7.1.

The pools preserve each source question's compounding model. Outputs are
created only when absent; the script refuses to overwrite existing work.
"""
from __future__ import annotations

import argparse
import itertools
import json
import random
from decimal import Decimal, ROUND_HALF_UP
from pathlib import Path


ROOT = Path(__file__).resolve().parents[1]
DEFAULT_OUTPUT = ROOT / "data" / "processed" / "tutor" / "variant_pools"
POOL_SIZE = 30


def _money(value: Decimal) -> str:
    return str(value.quantize(Decimal("0.01"), rounding=ROUND_HALF_UP))


def _decimal_text(value: Decimal) -> str:
    return format(value.normalize(), "f")


def _ordinal(value: int) -> str:
    suffix = "th" if 10 <= value % 100 <= 20 else {1: "st", 2: "nd", 3: "rd"}.get(value % 10, "th")
    return f"{value}{suffix}"


def _computed_amount(principal: int, rate: str, years: int, frequency: int) -> Decimal:
    periodic_rate = Decimal(rate) / Decimal(100 * frequency)
    return (Decimal(principal) * (Decimal(1) + periodic_rate) ** (years * frequency)).quantize(
        Decimal("0.01"), rounding=ROUND_HALF_UP
    )


def _case_parameters(year: int) -> list[tuple[int, str, int]]:
    if year == 2024:
        combinations = list(itertools.product(
            (3_500, 4_000, 4_500, 5_000, 6_000, 7_500),
            ("5.5", "6.1", "6.8", "7.2", "8.0"),
            (8, 10, 12, 14, 16, 18, 20),
        ))
        original = (5_000, "6.8", 16)
        seed = 2024_071
    elif year == 2025:
        combinations = list(itertools.product(
            (25_000, 30_000, 35_000, 40_000, 45_000, 50_000),
            ("5.6", "6.7", "7.8", "8.3", "9.1"),
            (3, 4, 5, 6, 7),
        ))
        original = (40_000, "7.8", 5)
        seed = 2025_071
    else:
        raise ValueError("Only the locally verified 2024 and 2025 P1 Q7.1 models are supported")
    combinations.remove(original)
    random.Random(seed).shuffle(combinations)
    selected = combinations[:POOL_SIZE]
    if len(selected) != POOL_SIZE or len(set(selected)) != POOL_SIZE:
        raise ValueError(f"Unable to construct {POOL_SIZE} unique variants for {year}")
    return selected


def build_pool(year: int) -> dict:
    frequency = 4 if year == 2024 else 1
    variants = []
    for index, (principal, rate, years) in enumerate(_case_parameters(year), 1):
        amount = _computed_amount(principal, rate, years, frequency)
        amount_text = _money(amount)
        periods = years * frequency
        if year == 2024:
            question = (
                f"A family deposits R{principal} into a savings account when a child is born. "
                f"The account earns {rate}% p.a., compounded quarterly. Calculate the accumulated "
                f"amount on the child's {_ordinal(years)} birthday."
            )
            periodic = Decimal(rate) / Decimal(400)
            wrong_annual_amount = (
                Decimal(principal) * (Decimal(1) + Decimal(rate) / Decimal(100)) ** years
            ).quantize(Decimal("0.01"), rounding=ROUND_HALF_UP)
            wrong_period_count_amount = (
                Decimal(principal) * (Decimal(1) + periodic) ** years
            ).quantize(Decimal("0.01"), rounding=ROUND_HALF_UP)
            periodic_text = _decimal_text(periodic)
            alternative_working = [
                f"i = {periodic_text}; n = {periods}",
                f"A = {principal}(1 + {periodic_text})^{periods}",
                f"A = R{amount_text}",
            ]
            setup = f"i = {rate}/400 = {periodic_text}; n = {periods}"
            substitution = f"A = {principal}(1 + {rate}/400)^{periods}"
            step_scheme = [
                {"index": 1, "desc": "State quarterly periodic rate and period count", "marks": 1,
                 "forms": [f"i={rate}/400={periodic_text};n={periods}", f"i={periodic_text};n={periods}"],
                 "match_mode": "keyword", "is_final": False, "method_group": "A"},
                {"index": 2, "desc": "Substitute into the compound amount formula", "marks": 1,
                 "forms": [substitution, f"A={principal}(1+{periodic_text})^{periods}"],
                 "match_mode": "keyword", "is_final": False, "method_group": "A"},
                {"index": 3, "desc": "State the accumulated amount", "marks": 1,
                 "forms": [f"A={amount_text}", amount_text], "match_mode": "keyword",
                 "is_final": True, "method_group": "A"},
            ]
            misconception_examples = [
                {"misconception_id": "M_FIN_COMPOUND_FREQUENCY", "working": [
                    f"i = {rate}/100", f"n = {years}",
                    f"A = {principal}(1 + {rate}/100)^{years} = R{_money(wrong_annual_amount)}"
                ], "expected_misconception_id": "M_FIN_COMPOUND_FREQUENCY"},
                {"misconception_id": "M_FIN_COMPOUND_FREQUENCY", "working": [
                    f"i = {rate}/400", f"n = {years}",
                    f"A = {principal}(1 + {rate}/400)^{years} = R{_money(wrong_period_count_amount)}"
                ], "expected_misconception_id": "M_FIN_COMPOUND_FREQUENCY"},
            ]
        else:
            question = (
                f"A holiday costs R{principal} now. Its cost is predicted to increase by {rate}% "
                f"per annum. What will it cost in {years} years' time?"
            )
            simple_amount = (
                Decimal(principal) * (Decimal(1) + Decimal(rate) / Decimal(100) * years)
            ).quantize(Decimal("0.01"), rounding=ROUND_HALF_UP)
            decimal_rate_text = _decimal_text(Decimal(rate) / Decimal(100))
            alternative_working = [
                f"A = {principal}(1 + {decimal_rate_text})^{years}",
                f"A = R{amount_text}",
            ]
            setup = f"P = R{principal}; r = {rate}/100; n = {years}"
            substitution = f"A = {principal}(1 + {rate}/100)^{years}"
            step_scheme = [
                {"index": 1, "desc": "Substitute into the compound-growth formula", "marks": 1,
                 "forms": [substitution, f"A={principal}(1+{Decimal(rate)/Decimal(100)})^{years}"],
                 "match_mode": "keyword", "is_final": False, "method_group": "A"},
                {"index": 2, "desc": "State the future cost", "marks": 1,
                 "forms": [f"A={amount_text}", amount_text], "match_mode": "keyword",
                 "is_final": True, "method_group": "A"},
            ]
            misconception_examples = [
                {"misconception_id": "M_FIN_SIMPLE_VS_COMPOUND", "working": [
                    f"P = {principal}; i = {rate}/100; n = {years}",
                    f"A = P(1 + in) = {principal}(1 + {Decimal(rate)/Decimal(100)}*{years}) = R{_money(simple_amount)}"
                ], "expected_misconception_id": "M_FIN_SIMPLE_VS_COMPOUND"},
                {"misconception_id": "M_FIN_AMOUNT_ROLE_SWAP", "working": [
                    f"A = {principal}",
                    f"P = A(1 + {Decimal(rate)/Decimal(100)})^{years}",
                    "I used P for the future amount and A for today's amount."
                ], "expected_misconception_id": "M_FIN_AMOUNT_ROLE_SWAP"},
            ]

        demonstration = "\n".join([
            setup,
            substitution,
            f"A = R{amount_text}",
        ])
        variants.append({
            "variant_id": f"{year}_P1_Q7.1_FIN_{index:02d}",
            "source_question_id": f"{year}_P1_Q7",
            "source_year": year,
            "source_paper": "P1",
            "source_subquestion": "7.1",
            "skill_id": "finance.compound",
            "parameters": {
                "principal": principal,
                "annual_rate_percent": rate,
                "years": years,
                "compounding_per_year": frequency,
                "periods": periods,
                "expected_amount": amount_text,
            },
            "variant_question": question,
            "expected_answer": f"A = R{amount_text}",
            "expected": f"A = R{amount_text}",
            "demonstration": demonstration,
            "alternative_working": alternative_working,
            "memo_marks": (
                ["1 mark: periodic rate and number of periods", "1 mark: formula substitution", "1 mark: final amount"]
                if year == 2024 else
                ["1 mark: substitution into compound-growth formula", "1 mark: final amount"]
            ),
            "step_scheme": step_scheme,
            "misconception_examples": misconception_examples,
            "fast_path": "Identify the starting amount, periodic rate and number of compounding periods before evaluating.",
            "trap": "Do not substitute years for quarterly periods or replace compound growth with simple interest.",
            "presentation": "Show the formula substitution and round only the final amount to cents.",
            "diagram_status": "not_required",
            "authoring_provenance": "educator_authored_parameter_variant_of_exact_year_question",
        })
    return {
        "pool_id": f"{year}_P1_Q7.1_FINANCE_COMPOUND_GROWTH_V1",
        "source": {
            "year": year,
            "paper": "P1",
            "question_id": f"{year}_P1_Q7.1",
            "exam_document": f"data/raw/exams/{year}_nov_p1_exam_maths.pdf",
            "memorandum_document": f"data/raw/memos/{year}_nov_p1_memo_maths.pdf",
            "diagnostic_dataset": "data/processed/diagnostics/diagnostic_errors_v9.csv",
            "diagnostic_subquestion_ref": "7.1",
            "diagnostic_source_page": None,
        },
        "variant_authoring_provenance": "educator_authored; parameter variations preserve the cited year's question structure",
        "variants": variants,
    }


def write_pools(output_dir: Path = DEFAULT_OUTPUT, *, replace_generated: bool = False) -> list[Path]:
    output_dir = Path(output_dir)
    output_dir.mkdir(parents=True, exist_ok=True)
    targets = [output_dir / f"{year}_7.1_pool.json" for year in (2024, 2025)]
    existing = [path for path in targets if path.exists()]
    if existing and not replace_generated:
        raise FileExistsError("Refusing to overwrite existing pool(s): " + ", ".join(p.name for p in existing))
    if replace_generated:
        for path in existing:
            try:
                existing_payload = json.loads(path.read_text(encoding="utf-8-sig"))
            except (OSError, ValueError, UnicodeError) as exc:
                raise FileExistsError(f"Refusing to replace unreadable pool: {path.name}") from exc
            expected_pool_id = f"{path.name[:4]}_P1_Q7.1_FINANCE_COMPOUND_GROWTH_V1"
            if not isinstance(existing_payload, dict) or existing_payload.get("pool_id") != expected_pool_id:
                raise FileExistsError(f"Refusing to replace non-generated pool: {path.name}")
    written = []
    for year, path in zip((2024, 2025), targets):
        path.write_text(json.dumps(build_pool(year), ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
        written.append(path)
    return written


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--output-dir", type=Path, default=DEFAULT_OUTPUT)
    parser.add_argument(
        "--replace-generated", action="store_true",
        help="replace only pools bearing this generator's exact pool_id",
    )
    args = parser.parse_args(argv)
    for path in write_pools(args.output_dir, replace_generated=args.replace_generated):
        print(path)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
