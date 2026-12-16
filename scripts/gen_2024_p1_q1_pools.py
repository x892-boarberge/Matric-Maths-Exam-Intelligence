"""Generate 30 exact-identity 2024 P1 Q1 algebra/proof variants per subquestion."""
from __future__ import annotations

import argparse
import json
import math
from decimal import Decimal, ROUND_HALF_UP
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
POOL_DIR = ROOT / "data" / "processed" / "tutor" / "variant_pools"
SKILLS = {
    "1.1.1": "algebra.quadratic.solve", "1.1.2": "algebra.quadratic.solve",
    "1.1.3": "algebra.quadratic.inequality", "1.1.4": "algebra.exponential.solve",
    "1.1.5": "algebra.surd.solve", "1.2": "algebra.simultaneous.solve",
    "1.3": "algebra.proof.integer",
}


def _step(index: int, desc: str, marks: int, forms: list[str], group: str = "A", final: bool = False) -> dict:
    return {"index": index, "desc": desc, "marks": marks, "forms": forms, "method_group": group, "is_final": final, "match_mode": "keyword"}


def _item(sub: str, index: int, question: str, answer: str, demo: str, alternative: list[str],
          scheme: list[dict], params: dict, misconception_id: str, misconception: list[str]) -> dict:
    set_id = f"2024_P1_Q1_LINKED_{index:02d}"
    return {
        "variant_id": f"2024_P1_Q{sub}_SET_{index:02d}",
        "variant_set_id": set_id,
        "source_year": 2024,
        "source_paper": "P1",
        "source_question_id": "2024_P1_Q1",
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
            "authoring_provenance": f"educator_authored_hypothesis_for_2024_P1_Q1.{sub}",
        }],
        "parameters": {**params, "variant_set_id": set_id},
        "variant_authoring_provenance": "synthetic_question_faithful_parameter_variation",
    }


def _round2(value: float) -> str:
    return str(Decimal(str(value)).quantize(Decimal("0.01"), rounding=ROUND_HALF_UP))


def build_pools() -> dict[str, list[dict]]:
    pools = {sub: [] for sub in SKILLS}
    for index in range(1, 31):
        set_id = f"2024_P1_Q1_LINKED_{index:02d}"
        r = index + 1
        q111 = f"Solve for x: x(x-{r})=0."
        a111 = f"x=0 or x={r}"
        d111 = f"Set each factor equal to zero.\nx=0 or x-{r}=0.\n{a111}."
        s111 = [
            _step(1, "Apply the zero-product rule", 1, ["x=0", f"x-{r}=0"]),
            _step(2, "State both roots", 1, [a111], final=True),
        ]
        pools["1.1.1"].append(_item(
            "1.1.1", index, q111, a111, d111,
            ["zero-product rule", "x=0", f"x={r}", a111], s111,
            {"root_zero": 0, "root_nonzero": r}, "M_2024_P1_Q1_111_MISSING_FACTOR_ROOT",
            [q111, f"x={r}; I divided by x"],
        ))

        b = index + 3
        discriminant = b*b - 8
        plus = _round2((b + math.sqrt(discriminant)) / 4)
        minus = _round2((b - math.sqrt(discriminant)) / 4)
        q112 = f"Solve for x, correct to two decimal places: 2x^2+1={b}x."
        a112 = f"x={plus} or x={minus}"
        exact_roots = f"x=({b}+sqrt({discriminant}))/4 or x=({b}-sqrt({discriminant}))/4"
        d112 = (
            f"Standard form: 2x^2-{b}x+1=0.\n"
            f"x=({b}±sqrt({b}^2-8))/4.\n"
            f"x=({b}±sqrt({discriminant}))/4.\n{a112}."
        )
        completed = f"(x-{b}/4)^2=({discriminant})/16"
        s112 = [
            _step(1, "Write standard form", 1, [f"2x^2-{b}x+1=0"]),
            _step(2, "Use the quadratic formula", 1, [f"x=({b}±sqrt({b}^2-8))/4"]),
            _step(3, "Simplify the surd form", 1, [f"sqrt({discriminant})"]),
            _step(4, "Round both roots to two decimal places", 1, [a112], final=True),
            _step(1, "Complete the square", 1, [completed], group="B"),
            _step(2, "Solve the completed square", 1, [exact_roots], group="B"),
            _step(3, "Round both roots", 2, [a112], group="B", final=True),
        ]
        pools["1.1.2"].append(_item(
            "1.1.2", index, q112, a112, d112,
            [completed, exact_roots, a112], s112,
            {"quadratic_a": 2, "quadratic_b": -b, "quadratic_c": 1, "discriminant": discriminant, "root_plus": plus, "root_minus": minus},
            "M_2024_P1_Q1_112_STANDARD_FORM_SIGN",
            [q112, f"2x^2+{b}x+1=0", f"b=+{b}"],
        ))

        left = -index
        right = index + 2
        linear = -(left + right)
        constant = left * right
        q113 = f"Solve the inequality: x^2{linear:+d}x{constant:+d}>0."
        a113 = f"x<{left} or x>{right}"
        factor = f"(x{(-left):+d})(x{(-right):+d})>0"
        d113 = f"Factor: {factor}.\nCritical values are {left} and {right}.\nx={left} or x={right}.\nThe upward parabola is positive outside them.\n{a113}."
        s113 = [
            _step(1, "Factorise and find roots", 1, [factor]),
            _step(2, "State critical values", 1, [f"x={left} or x={right}"]),
            _step(3, "Choose positive intervals", 2, [a113], final=True),
            _step(1, "Find critical values", 1, [f"x={left} or x={right}"], group="B"),
            _step(2, "Test a point between the roots", 1, ["x=0 gives negative"], group="B"),
            _step(3, "State outside intervals", 2, [a113], group="B", final=True),
        ]
        pools["1.1.3"].append(_item(
            "1.1.3", index, q113, a113, d113,
            [f"x={left} or x={right}", "x=0 gives negative", a113], s113,
            {"root_left": left, "root_right": right, "quadratic_a": 1, "quadratic_b": linear, "quadratic_c": constant},
            "M_2024_P1_Q1_113_INEQUALITY_AS_EQUATION",
            [q113, f"critical values {left} and {right}", f"{left}<x<{right}"],
        ))

        exponent = index + 2
        shift = 1 + (index % (exponent - 2))
        positive_root = 2**exponent
        negative_root_abs = positive_root - 2**shift
        constant_term = positive_root * negative_root_abs
        q114 = f"Solve: 2^(2x)-2^(x+{shift})-{constant_term}=0."
        a114 = f"x={exponent}"
        d114 = (
            f"Let u=2^x. Then u^2-{2**shift}u-{constant_term}=0.\n"
            f"(u-{positive_root})(u+{negative_root_abs})=0.\n"
            f"2^x={positive_root} or 2^x=-{negative_root_abs}.\nReject 2^x=-{negative_root_abs} because 2^x cannot be negative.\n{a114}."
        )
        s114 = [
            _step(1, "Use exponential laws and substitution", 1, ["u=2^x", f"u^2-{2**shift}u-{constant_term}=0"]),
            _step(2, "Factorise the hidden quadratic", 1, [f"(u-{positive_root})(u+{negative_root_abs})=0"]),
            _step(3, "State exponential candidates", 1, [f"2^x={positive_root} or 2^x=-{negative_root_abs}"]),
            _step(4, "Reject the negative exponential value", 1, ["reject the negative value", "2^x cannot be negative"]),
            _step(5, "Solve for x", 1, [a114], final=True),
        ]
        pools["1.1.4"].append(_item(
            "1.1.4", index, q114, a114, d114,
            [f"u=2^x", f"(u-{positive_root})(u+{negative_root_abs})=0", f"2^x={positive_root} or 2^x=-{negative_root_abs}", f"Reject 2^x=-{negative_root_abs}; 2^x cannot be negative", f"x={exponent}"], s114,
            {"base": 2, "positive_exponent": exponent, "shift": shift, "positive_root": positive_root, "negative_root_abs": negative_root_abs, "constant": constant_term},
            "M_2024_P1_Q1_114_EXPONENT_LAW_OR_INVALID_ROOT",
            [q114, f"2^x=-{negative_root_abs}", f"x={exponent} or x is the log of a negative value"],
        ))

        coefficient = index
        c = 1 + (index % 3)
        valid_root = (index - 1) % 5
        radicand_constant = coefficient*valid_root + (valid_root+c)**2
        extraneous_root = -(2*c + coefficient + valid_root)
        q115 = f"Solve: sqrt(-{coefficient}x+{radicand_constant})-x={c}."
        a115 = f"x={valid_root}"
        d115 = (
            f"Isolate the root: sqrt(-{coefficient}x+{radicand_constant})=x+{c}.\n"
            f"Square and solve: x={valid_root} or x={extraneous_root}.\n"
            f"Substitute into the original equation; x={extraneous_root} is invalid.\n"
            f"x={extraneous_root} invalid; x={valid_root} valid.\n{a115}."
        )
        s115 = [
            _step(1, "Isolate the radical", 1, [f"sqrt(-{coefficient}x+{radicand_constant})=x+{c}"]),
            _step(2, "Square and solve the quadratic", 1, [f"x={valid_root} or x={extraneous_root}"]),
            _step(3, "Check both candidates in the original equation", 1, [f"x={extraneous_root} invalid; x={valid_root} valid"]),
            _step(4, "State the valid solution", 1, [a115], final=True),
            _step(1, "Apply the right-side domain condition", 1, [f"x+{c}>=0"], group="B"),
            _step(2, "Isolate and square the radical", 1, [f"- {coefficient}x+{radicand_constant}=(x+{c})^2"], group="B"),
            _step(3, "Reject the candidate outside the original domain", 1, [f"x={extraneous_root} is invalid"], group="B"),
            _step(4, "State the valid solution", 1, [a115], group="B", final=True),
        ]
        pools["1.1.5"].append(_item(
            "1.1.5", index, q115, a115, d115,
            [f"x+{c}>=0", f"-{coefficient}x+{radicand_constant}=(x+{c})^2", f"x={extraneous_root} is invalid", f"x={valid_root}"], s115,
            {"radicand_coefficient": coefficient, "radicand_constant": radicand_constant, "right_constant": c, "valid_root": valid_root, "extraneous_root": extraneous_root},
            "M_2024_P1_Q1_115_EXTRANEOUS_SURD_ROOT",
            [f"squared equation gives x={valid_root} or x={extraneous_root}", f"answer x={valid_root} or x={extraneous_root}"],
        ))

        m = index + 1
        x1 = 1
        x2 = 3*m - x1
        total_linear = 2*m
        y1 = total_linear - 2*x1
        y2 = total_linear - 2*x2
        product = y1*(x1+y1)
        q12 = f"Solve simultaneously: 2x+y={total_linear} and y^2+xy={product}."
        a12 = f"(x={x1}, y={y1}) or (x={x2}, y={y2})"
        d12 = (
            f"From 2x+y={total_linear}, y={total_linear}-2x.\n"
            f"Substitute: ({total_linear}-2x)^2+x({total_linear}-2x)={product}.\n"
            f"This gives 2(x-{x1})(x-{x2})=0.\n"
            f"x={x1} or x={x2}.\nx={x1} gives y={y1}; x={x2} gives y={y2}.\n{a12}."
        )
        substitute_y = f"({total_linear}-2x)^2+x({total_linear}-2x)={product}"
        poly_x = f"2(x-{x1})(x-{x2})=0"
        group_a = [
            _step(1, "Isolate y", 1, [f"y={total_linear}-2x"]),
            _step(2, "Substitute into the second equation", 1, [substitute_y]),
            _step(3, "Solve the quadratic", 1, [poly_x]),
            _step(4, "State both x-values", 1, [f"x={x1} or x={x2}"]),
            _step(5, "Find both corresponding y-values", 1, [a12], final=True),
        ]
        group_b = [
            _step(1, "Isolate x", 1, [f"x=({total_linear}-y)/2"], group="B"),
            _step(2, "Substitute for x", 1, [f"y^2+(({total_linear}-y)/2)y={product}"], group="B"),
            _step(3, "Solve for y", 1, [f"y^2+{total_linear}y-{2*product}=0"], group="B"),
            _step(4, "State both y-values", 1, [f"y={y1} or y={y2}"], group="B"),
            _step(5, "Find both corresponding x-values", 1, [a12], group="B", final=True),
        ]
        pools["1.2"].append(_item(
            "1.2", index, q12, a12, d12,
            [f"x=({total_linear}-y)/2", f"y^2+(({total_linear}-y)/2)y={product}", f"y^2+{total_linear}y-{2*product}=0", f"y={y1} or y={y2}", a12], group_a+group_b,
            {"linear_sum": total_linear, "product": product, "x1": x1, "x2": x2, "y1": y1, "y2": y2},
            "M_2024_P1_Q1_2_OMIT_COORDINATE",
            [f"x={x1} or x={x2}", "these are the simultaneous solutions"],
        ))

        start = index + 1
        q13 = f"For the product (1+1/{start})(1+1/{start+1})... (1+1/n), n>={start}, determine the values of n that make the product an integer."
        a13 = f"n=km-1 with m={start} and integer k>=2"
        form = f"(n+1)/{start}"
        d13 = (
            f"Rewrite as ({start+1}/{start})({start+2}/{start+1})...((n+1)/n).\n"
            f"Cancel adjacent factors to get {form}.\n"
            f"This is an integer when n+1 is divisible by {start}: n=k*{start}-1, k>=2."
        )
        s13 = [
            _step(1, "Rewrite factors as ratios", 1, [f"({start+1}/{start})({start+2}/{start+1})"]),
            _step(2, "Cancel adjacent terms", 1, [form]),
            _step(3, "State the divisibility condition", 1, [f"n=k*{start}-1"], final=True),
            _step(1, "Generate small products", 1, [f"n={start} gives {start+1}/{start}"], group="B"),
            _step(2, "Identify the cancellation pattern", 1, [form], group="B"),
            _step(3, "State the integer condition", 1, [f"n=k*{start}-1"], group="B", final=True),
        ]
        pools["1.3"].append(_item(
            "1.3", index, q13, a13, d13,
            [f"n={start} gives {start+1}/{start}", f"product={form}", f"n=k*{start}-1, k>=2"], s13,
            {"start_denominator": start}, "M_2024_P1_Q1_3_TELESCOPING_CONCLUSION",
            [f"product={form}", f"n is a multiple of {start}"],
        ))
    return pools


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--refresh-generated", action="store_true")
    args = parser.parse_args(argv)
    pools = build_pools()
    for sub, variants in pools.items():
        path = POOL_DIR / f"2024_P1_Q{sub}_pool.json"
        if path.exists():
            old = json.loads(path.read_text(encoding="utf-8"))
            if not args.refresh_generated or old.get("pool_id") != f"2024_P1_Q{sub}_S7":
                raise SystemExit(f"Refusing to overwrite a pool not owned by this generator: {path}")
        payload = {
            "schema_version": 1,
            "pool_id": f"2024_P1_Q{sub}_S7",
            "source": {
                "year": 2024, "paper": "P1", "question_id": "2024_P1_Q1", "subquestion": sub,
                "exam_document": "data/raw/exams/2024_nov_p1_exam_maths.pdf",
                "marking_source": "data/processed/memo_step_marks/memo_step_marks_2024_P1.csv",
                "pool_authoring_note": "Thirty exact-year algebra variants with distinct parameters, alternative working and educator-authored misconception examples.",
            },
            "variant_authoring_provenance": "synthetic_question_faithful_parameter_variation",
            "variants": variants,
        }
        path.write_text(json.dumps(payload, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    print(json.dumps({sub: len(items) for sub, items in pools.items()}, sort_keys=True))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
