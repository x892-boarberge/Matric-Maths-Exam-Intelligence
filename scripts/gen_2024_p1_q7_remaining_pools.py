"""Generate 30 linked 2024 P1 Q7.2/Q7.3 finance variants per subquestion."""
from __future__ import annotations

import argparse
import json
import math
from decimal import Decimal, ROUND_HALF_UP, localcontext
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
POOL_DIR = ROOT / "data" / "processed" / "tutor" / "variant_pools"
SKILLS = {"7.2": "finance.simple_interest", "7.3.1": "finance.loan.interest", "7.3.2": "finance.loan.n"}
CENT = Decimal("0.01")


def _money(value: Decimal) -> str:
    return f"{value.quantize(CENT, rounding=ROUND_HALF_UP):.2f}"


def _step(index: int, desc: str, forms: list[str], group: str = "A", final: bool = False) -> dict:
    return {"index": index, "desc": desc, "marks": 1, "forms": forms, "method_group": group, "is_final": final, "match_mode": "keyword"}


def _payment(principal: Decimal, annual_rate: Decimal, months: int) -> Decimal:
    rate = annual_rate / Decimal(1200)
    amount = principal * rate / (Decimal(1) - (Decimal(1) + rate) ** (-months))
    return amount.quantize(CENT, rounding=ROUND_HALF_UP)


def _balance_at_term(payment: Decimal, monthly_rate: Decimal, remaining_months: int) -> Decimal:
    return payment * (Decimal(1) - (Decimal(1) + monthly_rate) ** (-remaining_months)) / monthly_rate


def _base_item(sub: str, index: int, set_id: str, question: str, answer: str,
               demo: str, alternative: list[str], scheme: list[dict], params: dict,
               misconception_id: str, misconception: list[str]) -> dict:
    return {
        "variant_id": f"2024_P1_Q{sub}_SET_{index:02d}",
        "variant_set_id": set_id,
        "source_year": 2024,
        "source_paper": "P1",
        "source_question_id": "2024_P1_Q7",
        "source_subquestion": sub,
        "skill_id": SKILLS[sub],
        "variant_question": question,
        "expected_answer": answer,
        "expected": answer,
        "demonstration": demo,
        "alternative_working": alternative,
        "step_scheme": scheme,
        "misconception_examples": [{
            "working": misconception,
            "expected_misconception_id": misconception_id,
            "authoring_provenance": "educator_authored_hypothesis_for_2024_P1_Q7",
        }],
        "parameters": {**params, "variant_set_id": set_id},
        "variant_authoring_provenance": "synthetic_question_faithful_parameter_variation",
    }


def build_pools() -> dict[str, list[dict]]:
    pools = {sub: [] for sub in SKILLS}
    with localcontext() as context:
        context.prec = 48
        for index in range(1, 31):
            set_id = f"2024_P1_Q7_FINANCE_LINKED_{index:02d}"

            # Straight-line rate: vary both the period and retained-value fraction.
            years_depreciated = 1 + (index - 1) % 10
            retained_percent = 20 + 10 * ((index - 1) // 10)
            original_printer_value = 2000 + index * 175
            final_fraction = Decimal(retained_percent) / Decimal(100)
            annual_rate_percent = (Decimal(1) - final_fraction) * Decimal(100) / Decimal(years_depreciated)
            annual_rate_text = f"{annual_rate_percent.quantize(Decimal('0.01'), rounding=ROUND_HALF_UP):.2f}"
            q72_question = (
                f"After {years_depreciated} years, a printer originally worth R{original_printer_value} is worth "
                f"{retained_percent}% of its original value. Determine the annual depreciation rate under a straight-line method."
            )
            q72_demo = (
                f"Final/original value={retained_percent}/100={final_fraction}\n"
                f"{final_fraction}=1-{years_depreciated}i\n"
                f"i={annual_rate_text}% p.a."
            )
            q72_steps = [
                _step(1, "Substitute into the straight-line relation", [f"{final_fraction}=1-{years_depreciated}i"]),
                _step(2, "State annual rate", [f"i={annual_rate_text}%", f"{annual_rate_text}%"], final=True),
                _step(1, "Divide total loss by years", [f"{100-retained_percent}%/{years_depreciated}={annual_rate_text}%"], group="B"),
                _step(2, "State annual rate", [f"i={annual_rate_text}%", f"{annual_rate_text}%"], group="B", final=True),
            ]
            pools["7.2"].append(_base_item(
                "7.2", index, set_id, q72_question, f"r={annual_rate_text}%", q72_demo,
                [f"Total loss={100-retained_percent}%", f"Annual rate={100-retained_percent}%/{years_depreciated}={annual_rate_text}%"],
                q72_steps,
                {"years_depreciated": years_depreciated, "retained_percent": retained_percent, "original_value": original_printer_value, "annual_rate_percent": annual_rate_text},
                "M_2024_P1_Q7_SIMPLE_VS_COMPOUND",
                [f"A=P(1-{annual_rate_text}/100)^{years_depreciated}", "I used compound depreciation."],
            ))

            # One coherent loan stem is shared by Q7.3.1 and Q7.3.2.
            principal = Decimal(70000 + 2500 * index)
            annual_rate = Decimal(8 + index % 8)
            years = 4 + (index - 1) % 3
            months_total = years * 12
            monthly_payment = _payment(principal, annual_rate, months_total)
            monthly_rate = annual_rate / Decimal(1200)
            q73_stem = (
                f"A loan of R{int(principal)} is repaid over {years} years at {annual_rate}% p.a., "
                f"compounded monthly, in monthly instalments of R{_money(monthly_payment)}."
            )

            total_paid = monthly_payment * months_total
            total_interest = (total_paid - principal).quantize(CENT, rounding=ROUND_HALF_UP)
            q731_question = f"{q73_stem} Calculate the total interest paid over the full term."
            q731_demo = (
                f"Number of payments={years}*12={months_total}\n"
                f"Total repayments={_money(monthly_payment)}*{months_total}={_money(total_paid)}\n"
                f"Interest={_money(total_paid)}-{int(principal)}=R{_money(total_interest)}"
            )
            q731_steps = [
                _step(1, "Calculate total repayments", [f"{_money(monthly_payment)}*{months_total}={_money(total_paid)}", f"total={_money(total_paid)}"]),
                _step(2, "Subtract principal", [f"{_money(total_paid)}-{int(principal)}={_money(total_interest)}", f"interest={_money(total_interest)}", f"R{_money(total_interest)}"], final=True),
                _step(1, "Use total repayments minus principal", [f"interest={_money(monthly_payment)}*{months_total}-{int(principal)}"], group="B"),
                _step(2, "State total interest", [f"{_money(total_interest)}", f"interest={_money(total_interest)}"], group="B", final=True),
            ]
            pools["7.3.1"].append(_base_item(
                "7.3.1", index, set_id, q731_question, f"R{_money(total_interest)}", q731_demo,
                [f"Interest={_money(monthly_payment)}*{months_total}-{int(principal)}", f"Interest=R{_money(total_interest)}"],
                q731_steps,
                {"principal": str(principal), "annual_rate_percent": str(annual_rate), "years": years, "months": months_total, "monthly_payment": str(monthly_payment), "expected_interest": str(total_interest)},
                "M_2024_P1_Q7_INTEREST_INCLUDES_PRINCIPAL",
                [f"Total repayments={_money(monthly_payment)}*{months_total}={_money(total_paid)}", f"Interest={_money(total_paid)}"],
            ))

            # Calculate a lump sum that shortens the remaining term by a known
            # integer number of months, then independently test that result.
            elapsed_months = 24
            remaining = months_total - elapsed_months
            months_saved = 1 + (index - 1) % 18
            target_remaining = remaining - months_saved
            balance_before = _balance_at_term(monthly_payment, monthly_rate, remaining)
            balance_after_target = _balance_at_term(monthly_payment, monthly_rate, target_remaining)
            extra_payment = (balance_before - balance_after_target).quantize(CENT, rounding=ROUND_HALF_UP)
            actual_new_balance = balance_before - extra_payment
            ratio = Decimal(1) - actual_new_balance * monthly_rate / monthly_payment
            actual_new_term = -ratio.ln() / (Decimal(1) + monthly_rate).ln()
            actual_months_saved = (Decimal(remaining) - actual_new_term).quantize(Decimal("1"), rounding=ROUND_HALF_UP)
            balance_before_text = _money(balance_before)
            extra_text = _money(extra_payment)
            balance_after_text = _money(actual_new_balance)
            new_term_text = f"{actual_new_term.quantize(Decimal('0.01'), rounding=ROUND_HALF_UP):.2f}"
            log_line = f"n=-log(1-({balance_after_text}*{monthly_rate})/{_money(monthly_payment)})/log(1+{monthly_rate})={new_term_text}"
            q732_question = (
                f"{q73_stem} After 2 years, the borrower makes an additional payment of R{extra_text} "
                f"with the regular instalment and then continues the same instalment. How many months earlier is the loan repaid?"
            )
            q732_demo = (
                f"i={annual_rate}/1200\n"
                f"Months remaining after 2 years n={remaining}\n"
                f"P={_money(monthly_payment)}[1-(1+i)^(-{remaining})]/i\n"
                f"Balance before={balance_before_text}\n"
                f"Balance after={balance_before_text}-{extra_text}={balance_after_text}\n"
                f"{log_line}\n"
                f"New remaining term n={new_term_text}\n"
                f"Months earlier={int(actual_months_saved)} months earlier"
            )
            q732_steps = [
                _step(1, "State monthly rate", [f"i={annual_rate}/1200"]),
                _step(2, "State months remaining", [f"n={remaining}"]),
                _step(3, "Substitute into present-value annuity formula", [f"P={_money(monthly_payment)}[1-(1+i)^(-{remaining})]/i"]),
                _step(4, "Find balance before lump sum", [f"balance before={balance_before_text}"]),
                _step(5, "Subtract additional payment", [f"balance after={balance_before_text}-{extra_text}={balance_after_text}", f"balance after={balance_after_text}"]),
                _step(6, "Solve new remaining term", [log_line, f"n={new_term_text}"]),
                _step(7, "State months saved", [f"months earlier={int(actual_months_saved)} months earlier", f"{int(actual_months_saved)} months earlier"], final=True),
                _step(1, "Find future value of the loan", [f"A={int(principal)}(1+i)^{elapsed_months}"], group="B"),
                _step(2, "Find future value of paid instalments", [f"F={_money(monthly_payment)}((1+i)^{elapsed_months}-1)/i"], group="B"),
                _step(3, "Find outstanding balance", [f"A-F=balance before={balance_before_text}", f"balance before={balance_before_text}"], group="B"),
                _step(4, "Subtract the additional payment", [f"balance after lump sum={balance_before_text}-{extra_text}={balance_after_text}", f"balance after={balance_before_text}-{extra_text}={balance_after_text}", f"balance after={balance_after_text}"], group="B"),
                _step(5, "Solve new remaining term", [log_line, f"n={new_term_text}"], group="B"),
                _step(6, "Compare with months originally remaining", [f"{remaining}-{new_term_text}={int(actual_months_saved)}"], group="B"),
                _step(7, "State months saved", [f"{int(actual_months_saved)} months earlier"], group="B", final=True),
            ]
            q732_alt = [
                f"A={int(principal)}(1+i)^{elapsed_months}",
                f"F={_money(monthly_payment)}((1+i)^{elapsed_months}-1)/i",
                f"A-F=balance before={balance_before_text}",
                f"Balance after lump sum={balance_before_text}-{extra_text}={balance_after_text}",
                log_line,
                f"n={new_term_text}",
                f"Months earlier={remaining}-{new_term_text}={int(actual_months_saved)}",
                f"{int(actual_months_saved)} months earlier",
            ]
            pools["7.3.2"].append(_base_item(
                "7.3.2", index, set_id, q732_question, f"{int(actual_months_saved)} months earlier", q732_demo, q732_alt, q732_steps,
                {"principal": str(principal), "annual_rate_percent": str(annual_rate), "years": years, "months_total": months_total, "elapsed_months": elapsed_months, "monthly_payment": str(monthly_payment), "monthly_rate": str(monthly_rate), "months_remaining": remaining, "additional_payment": str(extra_payment), "target_remaining_months": target_remaining, "expected_months_earlier": int(actual_months_saved)},
                "M_2024_P1_Q7_LUMP_SUM_NOT_SUBTRACTED",
                [f"balance_before={balance_before_text}", f"balance_after_extra={balance_before_text}"],
            ))
    return pools


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--refresh-generated", action="store_true", help="refresh only pools with this generator's S7 pool_id")
    args = parser.parse_args(argv)
    pools = build_pools()
    POOL_DIR.mkdir(parents=True, exist_ok=True)
    for sub, variants in pools.items():
        path = POOL_DIR / f"2024_P1_Q{sub}_pool.json"
        if path.exists():
            existing = json.loads(path.read_text(encoding="utf-8"))
            if not args.refresh_generated or existing.get("pool_id") != f"2024_P1_Q{sub}_S7":
                raise SystemExit(f"Refusing to overwrite a pool not owned by this S7 generator: {path}")
        payload = {
            "schema_version": 1,
            "pool_id": f"2024_P1_Q{sub}_S7",
            "source": {
                "year": 2024, "paper": "P1", "question_id": "2024_P1_Q7", "subquestion": sub,
                "exam_document": "data/raw/exams/2024_nov_p1_exam_maths.pdf",
                "marking_source": "data/processed/memo_step_marks/memo_step_marks_2024_P1.csv",
                "pool_authoring_note": "Thirty coordinated deterministic financial mathematics variants with exact linked loan parameters.",
            },
            "variant_authoring_provenance": "synthetic_question_faithful_parameter_variation",
            "variants": variants,
        }
        path.write_text(json.dumps(payload, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    print(json.dumps({sub: len(variants) for sub, variants in pools.items()}, sort_keys=True))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
