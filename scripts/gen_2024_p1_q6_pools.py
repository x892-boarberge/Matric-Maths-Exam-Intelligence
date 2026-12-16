"""Generate 30 linked 2024 P1 Q6 parabola/line practice sets."""
from __future__ import annotations

import argparse
import json
from fractions import Fraction
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
POOL_DIR = ROOT / "data" / "processed" / "tutor" / "variant_pools"
SKILLS = {"6.1": "functions.parabola.turning", "6.2": "functions.parabola.intercept", "6.3": "functions.optimisation.length", "6.4": "functions.parabola.parameter"}


def _f(value: Fraction) -> str:
    return str(value.numerator) if value.denominator == 1 else f"{value.numerator}/{value.denominator}"


def _step(index: int, desc: str, marks: int, forms: list[str], group: str = "A", final: bool = False) -> dict:
    return {"index": index, "desc": desc, "marks": marks, "forms": forms, "method_group": group, "is_final": final, "match_mode": "keyword"}


def _item(sub: str, index: int, root: int, c: int, slope: int, intercept: int,
          question: str, answer: str, demo: str, alt: list[str], scheme: list[dict],
          params: dict, misconception_id: str, misconception: list[str]) -> dict:
    set_id = f"2024_P1_Q6_LINKED_{index:02d}"
    return {
        "variant_id": f"2024_P1_Q{sub}_SET_{index:02d}",
        "variant_set_id": set_id,
        "source_year": 2024,
        "source_paper": "P1",
        "source_question_id": "2024_P1_Q6",
        "source_subquestion": sub,
        "skill_id": SKILLS[sub],
        "variant_question": question,
        "expected_answer": answer,
        "expected": answer,
        "demonstration": demo,
        "alternative_working": alt,
        "step_scheme": scheme,
        "misconception_examples": [{
            "working": misconception,
            "expected_misconception_id": misconception_id,
            "authoring_provenance": "educator_authored_hypothesis_for_2024_P1_Q6",
        }],
        "parameters": {**params, "variant_set_id": set_id},
        "variant_authoring_provenance": "synthetic_question_faithful_parameter_variation",
    }


def build_pools() -> dict[str, list[dict]]:
    pools = {sub: [] for sub in SKILLS}
    for index in range(1, 31):
        root = -index
        c = root * root - 4 * root
        slope = 1 - root
        intercept = root * (root - 1)
        c_point = c + 3
        vertex_y = c + 4
        max_length = Fraction((3 - root) ** 2, 4)
        vertex_x = Fraction(root + 3, 2)
        m_tangent = Fraction((root - 3) ** 2, 4 * (root - 1))
        function = f"f(x)=-x^2+4x+{c}"
        line = f"g(x)={slope}x{intercept:+d}"
        link = {"root_a": root, "constant_c": c, "line_slope": slope, "line_intercept": intercept, "c_point_y": c_point, "vertex_x_numerator": vertex_x.numerator, "vertex_x_denominator": vertex_x.denominator, "vertex_y": vertex_y, "max_length_numerator": max_length.numerator, "max_length_denominator": max_length.denominator, "tangent_m_numerator": m_tangent.numerator, "tangent_m_denominator": m_tangent.denominator}

        q61_question = f"For {function}, find the turning point B."
        q61_demo = f"a=-1, b=4\nx_B=-b/(2a)=-4/(2(-1))=2\ny_B=f(2)={vertex_y}\nf(x)=-(x-2)^2+{vertex_y}\nB=(2;{vertex_y})"
        q61_scheme = [
            _step(1, "Use the vertex x-formula", 1, ["x=-b/(2a)", "x=-4/(2(-1))"]),
            _step(2, "Find vertex x-coordinate", 1, ["x=2" ]),
            _step(3, "Find vertex y-coordinate", 1, [f"y={vertex_y}", f"B=(2;{vertex_y})"], final=True),
            _step(1, "Complete the square", 1, [f"f(x)=-(x-2)^2+{vertex_y}"], group="B"),
            _step(2, "Read the vertex", 2, [f"B=(2;{vertex_y})"], group="B", final=True),
        ]
        pools["6.1"].append(_item(
            "6.1", index, root, c, slope, intercept, q61_question, f"B=(2;{vertex_y})", q61_demo,
            [f"f(x)=-(x-2)^2+{vertex_y}", f"B=(2;{vertex_y})"], q61_scheme, link,
            "M_2024_P1_Q6_VERTEX_SIGN", ["a=-1; b=4", "x=b/(2a)=-2"],
        ))

        q62_question = f"For {function}, C=({3};{c_point}) is the other intersection with {line}. Show A and verify the equation of AC."
        q62_demo = f"Set f(x)=0; the x-intercepts are {root} and {4-root}.\nA=({root};0).\nm=({c_point}-0)/(3-({root}))={slope}.\ny={slope}(x-({root}))={slope}x{intercept:+d}.\ny={slope}x{intercept:+d}"
        q62_scheme = [
            _step(1, "Find the shared x-intercept A", 1, [f"A=({root};0)"]),
            _step(2, "Find gradient AC", 1, [f"m={slope}", f"m=({c_point}-0)/(3-({root}))={slope}"]),
            _step(3, "Write line equation", 1, [f"y={slope}x{intercept:+d}"], final=True),
            _step(1, "Find the gradient from A and C", 1, [f"m=({c_point}-0)/(3-({root}))={slope}"], group="B"),
            _step(2, "Use point A in point-slope form", 1, [f"y={slope}(x-({root}))"], group="B"),
            _step(3, "Simplify the line", 1, [f"y={slope}x{intercept:+d}"], group="B", final=True),
        ]
        pools["6.2"].append(_item(
            "6.2", index, root, c, slope, intercept, q62_question, f"A=({root};0); y={slope}x{intercept:+d}", q62_demo,
            [f"m=({c_point}-0)/(3-({root}))={slope}", f"y={slope}(x-({root}))", f"y={slope}x{intercept:+d}"], q62_scheme, link,
            "M_2024_P1_Q6_SECANT_SLOPE_REVERSAL", [f"A=({root};0); C=(3;{c_point})", "m=(x_C-x_A)/(y_C-y_A)"],
        ))

        q63_question = f"For {function} and {line}, find the maximum vertical distance EH where f>g."
        q63_expression = f"EH=-x^2+{root+3}x{-3*root:+d}"
        q63_demo = f"EH=f-g={function[5:]}-({line[5:]})\n{q63_expression}\nx_vertex={_f(vertex_x)}\nEH_max={_f(max_length)}"
        q63_scheme = [
            _step(1, "Subtract g from f", 1, ["EH=f-g", q63_expression]),
            _step(2, "Simplify the difference", 1, [q63_expression]),
            _step(3, "Find the vertex x-coordinate", 1, [f"x={_f(vertex_x)}"]),
            _step(4, "State maximum length", 1, [f"EH_max={_f(max_length)}", _f(max_length)], final=True),
            _step(1, "Complete the square", 1, [f"EH=- (x-({_f(vertex_x)}))^2+{_f(max_length)}"], group="B"),
            _step(2, "Read maximum from vertex form", 1, [f"EH_max={_f(max_length)}"], group="B"),
            _step(3, "State maximum length", 2, [f"EH_max={_f(max_length)}", _f(max_length)], group="B", final=True),
        ]
        pools["6.3"].append(_item(
            "6.3", index, root, c, slope, intercept, q63_question, f"EH_max={_f(max_length)}", q63_demo,
            [f"EH=- (x-({_f(vertex_x)}))^2+{_f(max_length)}", f"EH_max={_f(max_length)}"], q63_scheme, link,
            "M_2024_P1_Q6_VERTICAL_DISTANCE_ORDER", [f"f(x)={function}", f"EH=g(x)-f(x)={-1}x^2+{root+3}x{-3*root:+d}"],
        ))

        q64_question = f"Given k(x)=f(x+m)=-x^2-2mx-m^2+4x+4m+{c}, determine m such that {line} is tangent to k."
        q64_demo = (
            f"k(x)=-x^2+(-2m+4)x+({c}+4m-m^2)\n"
            f"k(x)-g(x)=-x^2+({root+3}-2m)x+(-3({root})+4m-m^2)\n"
            f"D=({root+3}-2m)^2-4(3({root})-4m+m^2)=0\n"
            f"({root}-3)^2+4m(1-{root})=0\n"
            f"m={_f(m_tangent)}"
        )
        q64_scheme = [
            _step(1, "Expand k(x) or differentiate", 1, ["k'(x)=-2x-2m+4", f"k(x)=-x^2+({-2}m+4)x+({c}+4m-m^2)"]),
            _step(2, "Use tangent condition", 1, [f"D=({root+3}-2m)^2-4(3({root})-4m+m^2)=0"]),
            _step(3, "Simplify discriminant equation", 1, [f"({root}-3)^2+4m(1-{root})=0"]),
            _step(4, "Solve for m", 1, [f"m={_f(m_tangent)}"]),
            _step(5, "State parameter", 1, [f"m={_f(m_tangent)}"], final=True),
            _step(1, "Find point where slopes match", 1, [f"x_t=({root+3}-2m)/2"] , group="B"),
            _step(2, "Equate the point values", 1, [f"k(x_t)=g(x_t)"], group="B"),
            _step(3, "Simplify the tangency equation", 1, [f"({root}-3)^2+4m(1-{root})=0"], group="B"),
            _step(4, "Solve for m", 1, [f"m={_f(m_tangent)}"], group="B"),
            _step(5, "State parameter", 1, [f"m={_f(m_tangent)}"], group="B", final=True),
        ]
        pools["6.4"].append(_item(
            "6.4", index, root, c, slope, intercept, q64_question, f"m={_f(m_tangent)}", q64_demo,
            [f"k'(x)=-2x-2m+4={slope}", f"x_t=({root+3}-2m)/2", f"k(x_t)=g(x_t)", f"({root}-3)^2+4m(1-{root})=0", f"m={_f(m_tangent)}"], q64_scheme, link,
            "M_2024_P1_Q6_TANGENCY_POINT_NOT_CHECKED", [f"k'(x)=g'(x)={slope}", f"x={_f(Fraction(3-root,2))}; m={_f(m_tangent)}"],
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
                "year": 2024, "paper": "P1", "question_id": "2024_P1_Q6", "subquestion": sub,
                "exam_document": "data/raw/exams/2024_nov_p1_exam_maths.pdf",
                "marking_source": "data/processed/memo_step_marks/memo_step_marks_2024_P1.csv",
                "pool_authoring_note": "Thirty linked rational-root parabola/line geometry sets shared across Q6.1-Q6.4.",
            },
            "variant_authoring_provenance": "synthetic_question_faithful_parameter_variation",
            "variants": variants,
        }
        path.write_text(json.dumps(payload, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    print(json.dumps({sub: len(variants) for sub, variants in pools.items()}, sort_keys=True))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
