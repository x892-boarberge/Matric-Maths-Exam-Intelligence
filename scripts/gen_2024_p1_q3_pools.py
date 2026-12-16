"""Generate 30 coordinated, question-faithful 2024 P1 Q3 variant sets."""
from __future__ import annotations

import json
import math
import argparse
from decimal import Decimal, ROUND_HALF_UP, localcontext
from fractions import Fraction
from pathlib import Path


ROOT = Path(__file__).resolve().parents[1]
POOL_DIR = ROOT / "data" / "processed" / "tutor" / "variant_pools"
PAPER = "P1"
YEAR = 2024
SKILLS = {"3.1": "sequences.gp.term", "3.2": "sequences.gp.sum", "3.3": "sequences.gp.term"}


def _fraction(value: Fraction) -> str:
    return str(value.numerator) if value.denominator == 1 else f"{value.numerator}/{value.denominator}"


def _ordinal(value: int) -> str:
    """Return an English ordinal for the learner-facing circle name."""
    if 10 <= value % 100 <= 13:
        suffix = "th"
    else:
        suffix = {1: "st", 2: "nd", 3: "rd"}.get(value % 10, "th")
    return f"{value}{suffix}"


def _decimal_area(radius: int, count: int) -> Decimal:
    with localcontext() as context:
        context.prec = 48
        pi = Decimal("3.14159265358979323846264338327950288419716939937510")
        ratio = Decimal(1) / Decimal(4)
        total = pi * Decimal(radius * radius) * (Decimal(1) - ratio ** count) / (Decimal(1) - ratio)
        return total.quantize(Decimal("0.01"), rounding=ROUND_HALF_UP)


def _step(index: int, desc: str, marks: int, forms: list[str], group: str = "A", final: bool = False) -> dict:
    return {"index": index, "desc": desc, "marks": marks, "forms": forms, "method_group": group, "is_final": final, "match_mode": "keyword"}


def _base_variant(sub: str, index: int, set_id: str, question: str, answer: str, demo: str,
                  alternative: list[str], steps: list[dict], parameters: dict,
                  misconception: tuple[str, list[str]]) -> dict:
    qid = f"{YEAR}_{PAPER}_Q{sub}"
    return {
        "variant_id": f"{qid}_SET_{index:02d}",
        "variant_set_id": set_id,
        "source_year": YEAR,
        "source_paper": PAPER,
        "source_question_id": "2024_P1_Q3",
        "source_subquestion": sub,
        "skill_id": SKILLS[sub],
        "variant_question": question,
        "expected_answer": answer,
        "expected": answer,
        "demonstration": demo,
        "alternative_working": alternative,
        "step_scheme": steps,
        "misconception_examples": [{
            "working": misconception[1],
            "expected_misconception_id": misconception[0],
            "authoring_provenance": "educator_authored_hypothesis_for_2024_P1_Q3",
        }],
        "parameters": {**parameters, "variant_set_id": set_id},
        "variant_authoring_provenance": "synthetic_question_faithful_parameter_variation",
    }


def build_pools() -> dict[str, dict]:
    result = {sub: [] for sub in SKILLS}
    for index in range(1, 31):
        radius = index + 4
        set_id = f"2024_P1_Q3_LINKED_{index:02d}"

        # 3.1: every new radius is half the preceding radius, so r_3=R/4.
        third_radius = Fraction(radius, 4)
        third = _fraction(third_radius)
        third_decimal = f"{float(third_radius):.2f}"
        first_text = (
            f"The first circle has radius {radius} cm. Each next circle passes through the previous centre "
            "and touches the previous circle internally. Find the radius of the third circle."
        )
        demo1 = f"q = 1/2\nr_2 = {radius}/2 = {_fraction(Fraction(radius, 2))}\nr_3 = r_2/2 = {third_decimal} cm"
        scheme1 = [
            _step(1, "Apply the radius-halving relation", 1, ["q=1/2", "r_2=r_1/2", "r_2=r_1(1/2)"]),
            _step(2, "Give the third radius", 1, [third_decimal, f"{third_decimal}cm"], final=True),
        ]
        alt1 = ["q=1/2", f"r_2={radius}/2={_fraction(Fraction(radius,2))}", f"r_3=r_2/2={third_decimal} cm"]
        result["3.1"].append(_base_variant(
            "3.1", index, set_id, first_text, f"r_3 = {third_decimal} cm", demo1, alt1, scheme1,
            {"initial_radius": radius, "radius_ratio_numerator": 1, "radius_ratio_denominator": 2, "third_radius": third},
            ("M_2024_P1_Q3_RADIUS_INDEX", [f"r_1={radius}", f"r_3={radius}(1/2)^3={_fraction(Fraction(radius,8))}"]),
        ))

        # 3.2: area ratio is squared radius ratio, hence 1/4.
        count = index + 2
        area = _decimal_area(radius, count)
        area_text = (
            f"The first circle has radius {radius} cm. Each following circle has half the preceding radius. "
            f"Calculate the sum of the areas of the first {count} circles, correct to 2 decimal places."
        )
        demo2 = (
            f"A_1 = pi({radius})^2 = {radius*radius}pi\n"
            "q_A = (1/2)^2 = 1/4\n"
            f"S_{count} = {radius*radius}pi(1-(1/4)^{count})/(1-1/4)\n"
            f"S_{count} = {area:.2f} cm^2"
        )
        simplified = f"S_{count} = {radius*radius*4}/3 pi (1-1/4^{count})"
        scheme2 = [
            _step(1, "Find the first circle area", 1, [f"A_1=pi({radius})^2", f"A_1={radius*radius}pi"]),
            _step(2, "Find the area ratio", 1, ["q_A=(1/2)^2=1/4", "q_A=1/4"]),
            _step(3, "Use the finite geometric sum", 1, [f"S_{count}={radius*radius}pi(1-(1/4)^{count})/(1-1/4)"], group="A"),
            _step(4, "Round the total area", 1, [f"S_{count}={area:.2f}", f"{area:.2f}cm^2"], final=True),
            _step(1, "Find the first circle area", 1, [f"A_1=pi({radius})^2", f"A_1={radius*radius}pi"], group="B"),
            _step(2, "Use the simplified finite sum", 2, [simplified], group="B"),
            _step(3, "Round the total area", 1, [f"S_{count}={area:.2f}", f"{area:.2f}cm^2"], group="B", final=True),
        ]
        alt2 = [f"A_1=pi({radius})^2={radius*radius}pi", simplified, f"S_{count}={area:.2f} cm^2"]
        result["3.2"].append(_base_variant(
            "3.2", index, set_id, area_text, f"S_{count} = {area:.2f}", demo2, alt2, scheme2,
            {"initial_radius": radius, "circle_count": count, "area_ratio_numerator": 1, "area_ratio_denominator": 4, "expected_area_sum": str(area)},
            ("M_2024_P1_Q3_AREA_RATIO", [f"A_1=pi({radius})^2", "area ratio q_A=1/2", f"S_{count}=A_1(1-(1/2)^{count})/(1-1/2)"]),
        ))

        # 3.3: choose a different exact diameter for each linked question set.
        circle_index = index + 4
        diameter = Fraction(2 * radius, 2 ** (circle_index - 1))
        diameter_text = _fraction(diameter)
        diameter_problem = (
            f"A nested-circle pattern starts with radius {radius} cm and each later radius is half the previous one. "
            f"Which circle has diameter {diameter_text} cm?"
        )
        radius_target = diameter / 2
        ratio_rhs = Fraction(radius) / radius_target
        exponent = circle_index - 1
        demo3 = (
            f"r_n = {radius}(1/2)^(n-1)\n"
            f"r_target = {diameter_text}/2 = {_fraction(radius_target)} cm\n"
            f"(1/2)^(n-1) = 1/{ratio_rhs.denominator}\n"
            f"n-1={exponent}, so n={circle_index}"
        )
        alternative3 = [
            f"D_n=2r_n=2({radius})(1/2)^(n-1)",
            f"D_n={radius}/2^(n-2)",
            f"{diameter_text}={radius}/2^(n-2)",
            f"n={circle_index}",
        ]
        scheme3 = [
            _step(1, "Write the radius term", 1, [f"r_n={radius}(1/2)^(n-1)"]),
            _step(2, "Convert the target diameter to a radius", 1, [f"r_target={diameter_text}/2={_fraction(radius_target)}"]),
            _step(3, "Solve the exponent equation", 1, [f"(1/2)^(n-1)=1/{ratio_rhs.denominator}"]),
            _step(4, "State the circle number", 1, [f"n={circle_index}", f"The {_ordinal(circle_index)} circle"], final=True),
            _step(1, "Relate diameter and radius", 1, [f"D_n=2r_n=2({radius})(1/2)^(n-1)"], group="B"),
            _step(2, "Simplify the diameter term", 1, [f"D_n={radius}/2^(n-2)"], group="B"),
            _step(3, "Equate the given diameter", 1, [f"{diameter_text}={radius}/2^(n-2)"], group="B"),
            _step(4, "State the circle number", 1, [f"n={circle_index}", f"The {_ordinal(circle_index)} circle"], group="B", final=True),
        ]
        result["3.3"].append(_base_variant(
            "3.3", index, set_id, diameter_problem, f"n = {circle_index}", "\n".join(demo3.splitlines()[:1] + [demo3.splitlines()[1], demo3.splitlines()[2], demo3.splitlines()[3]]), alternative3, scheme3,
            {"initial_radius": radius, "target_diameter_numerator": diameter.numerator, "target_diameter_denominator": diameter.denominator, "target_circle_index": circle_index},
            ("M_2024_P1_Q3_DIAMETER_RADIUS", [f"r_n={radius}(1/2)^(n-1)", f"r_n={diameter_text}"]),
        ))
    return result


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--refresh-generated", action="store_true", help="refresh only existing S7 Q3 pools created by this generator")
    args = parser.parse_args(argv)
    pools = build_pools()
    POOL_DIR.mkdir(parents=True, exist_ok=True)
    for sub, items in pools.items():
        path = POOL_DIR / f"2024_P1_Q{sub}_pool.json"
        if path.exists():
            try:
                existing = json.loads(path.read_text(encoding="utf-8"))
            except (OSError, ValueError, UnicodeError) as exc:
                raise SystemExit(f"Refusing to overwrite unreadable pool: {path}") from exc
            if not args.refresh_generated or existing.get("pool_id") != f"2024_P1_Q{sub}_S7":
                raise SystemExit(f"Refusing to overwrite pool not owned by this S7 generator: {path}")
        payload = {
            "schema_version": 1,
            "pool_id": f"2024_P1_Q{sub}_S7",
            "source": {
                "year": YEAR, "paper": PAPER, "question_id": "2024_P1_Q3", "subquestion": sub,
                "exam_document": "data/raw/exams/2024_nov_p1_exam_maths.pdf",
                "marking_source": "data/processed/memo_step_marks/memo_step_marks_2024_P1.csv",
                "pool_authoring_note": "Thirty coordinated deterministic radius-pattern variations; values are linked by variant_set_id.",
            },
            "variant_authoring_provenance": "synthetic_question_faithful_parameter_variation",
            "variants": items,
        }
        path.write_text(json.dumps(payload, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    print(json.dumps({sub: len(items) for sub, items in pools.items()}, sort_keys=True))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
