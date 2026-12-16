"""Generate 30 linked 2024 P1 Q4 exponential-function practice sets."""
from __future__ import annotations

import argparse
import json
from fractions import Fraction
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
POOL_DIR = ROOT / "data" / "processed" / "tutor" / "variant_pools"
SKILLS = {
    "4.1": "functions.exponential.value",
    "4.2": "functions.exponential.range",
    "4.3": "functions.exponential.sketch",
    "4.4": "functions.exponential.value",
}


def _frac(value: Fraction) -> str:
    return str(value.numerator) if value.denominator == 1 else f"{value.numerator}/{value.denominator}"


def _function(base: Fraction, shift: int) -> str:
    term = f"({base.numerator}/{base.denominator})^x"
    if shift < 0:
        return f"{term} - {abs(shift)}"
    if shift > 0:
        return f"{term} + {shift}"
    return term


def _step(index: int, desc: str, marks: int, forms: list[str], group: str = "A", final: bool = False) -> dict:
    return {"index": index, "desc": desc, "marks": marks, "forms": forms, "method_group": group, "is_final": final, "match_mode": "keyword"}


def _variant(sub: str, index: int, base: Fraction, shift: int, point_y: Fraction, exponent: int) -> dict:
    qid = f"2024_P1_Q{sub}"
    set_id = f"2024_P1_Q4_LINKED_{index:02d}"
    function = _function(base, shift)
    base_text = f"{base.numerator}/{base.denominator}"
    point_text = _frac(point_y)
    base_compact = f"({base_text})^2"
    if sub == "4.1":
        question = f"Given f(x)=a^x{shift:+d} for a>0 and B(2; {point_text}) lies on f, calculate a."
        # Display a compact conventional minus instead of '+-'.
        question = question.replace("+-", "-")
        demo = f"f(2)={base_compact}{shift:+d}={point_text}\na^2={base_text}^2={_frac(base**2)}\na={base_text} because a>0"
        steps = [
            _step(1, "Substitute B into f", 1, [f"f(2)={base_compact}{shift:+d}={point_text}".replace("+-", "-")]),
            _step(2, "Choose the positive base", 1, [f"a={base_text}", f"a={float(base):g}"], final=True),
            _step(1, "Solve a squared from the point", 1, [f"a^2={_frac(point_y-Fraction(shift))}"], group="B"),
            _step(2, "Choose the positive root", 1, [f"a={base_text}", f"a={float(base):g}"], group="B", final=True),
        ]
        alternatives = [f"a^2={_frac(point_y-Fraction(shift))}", f"a={base_text}"]
        misconception = [f"a^2={_frac(base**2)}", f"a=-{base_text}"]
        expected = f"a = {base_text}"
        params = {"base_numerator": base.numerator, "base_denominator": base.denominator, "vertical_shift": shift, "point_x": 2, "point_y_numerator": point_y.numerator, "point_y_denominator": point_y.denominator}
        objective = "M_2024_P1_Q4_NEGATIVE_BASE"
    elif sub == "4.2":
        question = f"For f(x)={function}, write down its range."
        range_text = f"y>{shift}"
        demo = f"{base_text}^x>0 for all real x\ny={base_text}^x{shift:+d}>{shift}\nRange: {range_text}".replace("+-", "-")
        steps = [_step(1, "State the strict shifted range", 1, [range_text], group="A", final=True), _step(1, "State the range in interval notation", 1, [f"y in ({shift}; infinity)"], group="B", final=True)]
        alternatives = [f"{base_text}^x>0", f"Range: y in ({shift}; infinity)"]
        misconception = [f"{base_text}^x>0", "Range: y>0"]
        expected = range_text
        params = {"base_numerator": base.numerator, "base_denominator": base.denominator, "vertical_shift": shift}
        objective = "M_2024_P1_Q4_RANGE_SHIFT"
    elif sub == "4.3":
        question = f"Sketch f(x)={function}. Show the intercept, horizontal asymptote and correct direction."
        intercept = 1 + shift
        direction = "decreasing" if base < 1 else "increasing"
        demo = f"f(0)=1{shift:+d}={intercept}; y-intercept (0;{intercept})\nHorizontal asymptote y={shift}\nSince a={base_text} is {'between 0 and 1' if base < 1 else 'greater than 1'}, the graph is {direction}.".replace("+-", "-")
        steps = [
            _step(1, "Give the y-intercept", 1, [f"(0;{intercept})", f"y-intercept (0;{intercept})"]),
            _step(2, "Give the horizontal asymptote", 1, [f"y={shift}", f"asymptote y={shift}"]),
            _step(3, "Show graph direction", 1, [direction, f"graph is {direction}"], final=True),
            _step(1, "Give the y-intercept", 1, [f"(0;{intercept})", f"y-intercept (0;{intercept})"], group="B"),
            _step(2, "Give the horizontal asymptote", 1, [f"y={shift}", f"asymptote y={shift}"], group="B"),
            _step(3, "Show graph direction", 1, [direction, f"graph is {direction}"], group="B", final=True),
        ]
        alternatives = [f"y-intercept (0;{intercept})", f"asymptote y={shift}", f"graph is {direction}"]
        opposite = "increasing" if direction == "decreasing" else "decreasing"
        misconception = [f"f(0)=1{shift:+d}={intercept}", f"The graph is {opposite} because of the base {base_text}."]
        expected = f"{direction}; asymptote y={shift}; y-intercept (0;{intercept})"
        params = {"base_numerator": base.numerator, "base_denominator": base.denominator, "vertical_shift": shift, "expected_direction": direction, "y_intercept": intercept}
        objective = "M_2024_P1_Q4_GRAPH_DIRECTION"
    else:
        target_y = base**exponent + shift
        question = f"For f(x)={function}, C lies on f at y={_frac(target_y)}. Determine C', the image of C reflected about y=x."
        x_point = exponent
        original = f"C=({x_point};{_frac(target_y)})"
        image = f"C'=({_frac(target_y)};{x_point})"
        demo = f"{_frac(target_y)}={base_text}^x{shift:+d}\n{_frac(target_y-Fraction(shift))}={base_text}^x, so x={x_point}\n{original}\nReflection swaps coordinates: {image}".replace("+-", "-")
        steps = [
            _step(1, "Solve the exponential point", 1, [f"{_frac(target_y-Fraction(shift))}={base_text}^x", f"x={x_point}"]),
            _step(2, "State C", 1, [original]),
            _step(3, "Swap coordinates for C'", 1, [image, image.replace(";", "; ")], final=True),
            _step(1, "Solve with logarithms", 1, [f"x=log_{base_text}({_frac(target_y-Fraction(shift))})"], group="B"),
            _step(2, "State C", 1, [original], group="B"),
            _step(3, "Reflect in y=x by swapping coordinates", 1, [image], group="B", final=True),
        ]
        alternatives = [f"x=log_{base_text}({_frac(target_y-Fraction(shift))})", original, f"C' = ({_frac(target_y)}; {x_point})"]
        misconception = [original, f"C'=({x_point};{_frac(target_y)})"]
        expected = image
        params = {"base_numerator": base.numerator, "base_denominator": base.denominator, "vertical_shift": shift, "target_x": exponent, "target_y_numerator": target_y.numerator, "target_y_denominator": target_y.denominator}
        objective = "M_2024_P1_Q4_REFLECTION_NOT_SWAPPED"
    return {
        "variant_id": f"{qid}_SET_{index:02d}",
        "variant_set_id": set_id,
        "source_year": 2024,
        "source_paper": "P1",
        "source_question_id": "2024_P1_Q4",
        "source_subquestion": sub,
        "skill_id": SKILLS[sub],
        "variant_question": question,
        "expected_answer": expected,
        "expected": expected,
        "demonstration": demo,
        "alternative_working": alternatives,
        "step_scheme": steps,
        "misconception_examples": [{
            "working": misconception,
            "expected_misconception_id": objective,
            "authoring_provenance": "educator_authored_hypothesis_for_2024_P1_Q4",
        }],
        "parameters": {**params, "variant_set_id": set_id},
        "variant_authoring_provenance": "synthetic_question_faithful_parameter_variation",
    }


def build_pools() -> dict[str, list[dict]]:
    pools = {sub: [] for sub in SKILLS}
    exponents = [-3, -2, -1, 1, 2, 3, -4, 4, -5, 5]
    for index in range(1, 31):
        if index % 2:
            base = Fraction(index + 1, index + 3)
        else:
            base = Fraction(index + 3, index + 1)
        shift = -(index % 6 + 1)
        point_y = base**2 + shift
        exponent = exponents[(index - 1) % len(exponents)]
        for sub in SKILLS:
            pools[sub].append(_variant(sub, index, base, shift, point_y, exponent))
    return pools


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--refresh-generated", action="store_true", help="refresh only pools bearing this generator's S7 pool_id")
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
                "year": 2024, "paper": "P1", "question_id": "2024_P1_Q4", "subquestion": sub,
                "exam_document": "data/raw/exams/2024_nov_p1_exam_maths.pdf",
                "marking_source": "data/processed/memo_step_marks/memo_step_marks_2024_P1.csv",
                "pool_authoring_note": "Thirty coordinated rational-base and vertical-shift variants; all four subquestions share each parameter set.",
            },
            "variant_authoring_provenance": "synthetic_question_faithful_parameter_variation",
            "variants": variants,
        }
        path.write_text(json.dumps(payload, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    print(json.dumps({sub: len(variants) for sub, variants in pools.items()}, sort_keys=True))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
