"""Generate 30 coordinated 2024 P1 Q9 cubic-graph feature variants."""
from __future__ import annotations

import argparse
import json
from fractions import Fraction
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
POOL_DIR = ROOT / "data" / "processed" / "tutor" / "variant_pools"
SKILLS = {"9.1": "calculus.cubic.increasing", "9.2": "calculus.cubic.intercept", "9.3": "calculus.cubic.concave", "9.4": "calculus.cubic.parameter"}


def _f(value: Fraction) -> str:
    return str(value.numerator) if value.denominator == 1 else f"{value.numerator}/{value.denominator}"


def _step(index: int, desc: str, marks: int, forms: list[str], final: bool = False) -> dict:
    return {"index": index, "desc": desc, "marks": marks, "forms": forms, "method_group": "A", "is_final": final, "match_mode": "keyword"}


def _item(sub: str, index: int, set_id: str, question: str, answer: str, demo: str,
          alternative: list[str], scheme: list[dict], params: dict,
          misconception_id: str, misconception: list[str]) -> dict:
    return {
        "variant_id": f"2024_P1_Q{sub}_SET_{index:02d}",
        "variant_set_id": set_id,
        "source_year": 2024,
        "source_paper": "P1",
        "source_question_id": "2024_P1_Q9",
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
            "authoring_provenance": "educator_authored_hypothesis_for_2024_P1_Q9",
        }],
        "parameters": {**params, "variant_set_id": set_id},
        "graph_features": {"turning_points": [params["u"], params["v"]], "y_intercept": params["y_intercept"], "graph_orientation": "positive_leading_cubic"},
        "variant_authoring_provenance": "synthetic_question_faithful_parameter_variation",
    }


def build_pools() -> dict[str, list[dict]]:
    pools = {sub: [] for sub in SKILLS}
    for index in range(1, 31):
        u = index + 1
        v = u + 2
        leading = 2  # f'(x)=6(x-u)(x-v)
        y_intercept = 1
        # Integral of 6(x-u)(x-v), plus the y-intercept.
        def f(x: int) -> int:
            return 2*x**3 - 3*(u+v)*x**2 + 6*u*v*x + y_intercept
        maximum_y = f(u)
        minimum_y = f(v)
        inflection = Fraction(u+v, 2)
        set_id = f"2024_P1_Q9_LINKED_{index:02d}"
        common = {"u": u, "v": v, "leading_cubic_coefficient": leading, "y_intercept": y_intercept, "local_maximum_y": maximum_y, "local_minimum_y": minimum_y, "inflection_x_numerator": inflection.numerator, "inflection_x_denominator": inflection.denominator}
        graph_text = f"A cubic graph has local maximum A({u};{maximum_y}) and local minimum B({v};{minimum_y}); its y-intercept is C(0;{y_intercept})."

        q91 = f"{graph_text} For which values of x is f decreasing?"
        a91 = f"{u}<x<{v}"
        d91 = f"A is the local maximum at x={u}.\nB is the local minimum at x={v}.\nf decreases between them.\n{a91}."
        s91 = [_step(1, "State the open interval between turning points", 2, [a91, f"x in ({u};{v})"], final=True)]
        pools["9.1"].append(_item("9.1", index, set_id, q91, a91, d91, [f"Local maximum x={u}", f"Local minimum x={v}", a91], s91, common,
                                    "M_2024_P1_Q9_MONOTONIC_INTERVAL", [f"Turning points x={u} and x={v}", f"f is increasing for x<{u} or x>{v}"]))

        q92 = f"{graph_text} Write down the x-intercepts of f', the derivative of f."
        a92 = f"({u};0) and ({v};0)"
        d92 = f"At a turning point, f'(x)=0.\nf'({u})=0 and f'({v})=0.\nThe derivative intercepts are ({u};0) and ({v};0)."
        # Explicit f'(u)=0 is equivalent evidence for each derivative intercept.
        s92 = [_step(1, "First derivative intercept", 1, [f"({u};0)", f"x={u}", f"f'({u})=0"]), _step(2, "Second derivative intercept", 1, [f"({v};0)", f"x={v}", f"f'({v})=0"], final=True)]
        pools["9.2"].append(_item("9.2", index, set_id, q92, a92, d92, [f"f'({u})=0", f"f'({v})=0"], s92, common,
                                    "M_2024_P1_Q9_FUNCTION_ROOTS_FOR_DERIVATIVE", ["Solve f(x)=0", f"The roots of f are the x-intercepts of f' at {u} and {v}"]))

        q93 = f"{graph_text} For which values of x is f concave up?"
        a93 = f"x>{_f(inflection)}"
        d93 = f"The inflection x-coordinate is the midpoint: ({u}+{v})/2={_f(inflection)}.\nThe graph is concave up to the right.\n{a93}."
        s93 = [_step(1, "Find inflection x-coordinate", 1, [f"({u}+{v})/2={_f(inflection)}", f"x_inflection={_f(inflection)}"]), _step(2, "State concave-up interval", 1, [a93], final=True)]
        pools["9.3"].append(_item("9.3", index, set_id, q93, a93, d93, [f"x_inflection=({u}+{v})/2={_f(inflection)}", a93], s93, common,
                                    "M_2024_P1_Q9_INFLECTION_Y_AVERAGE", [f"Turning-point heights are {maximum_y} and {minimum_y}", f"x=({maximum_y}+{minimum_y})/2={_f(Fraction(maximum_y+minimum_y,2))}"]))

        q94 = f"{graph_text} Determine k for which y=f(x)+k has three positive x-intercepts."
        a94 = f"-{maximum_y}<k<-{minimum_y}"
        d94 = f"x-intercepts satisfy f(x)=-k.\nFor three intersections, the level must be between the local heights: {minimum_y}<-k<{maximum_y}.\nSince f(0)={y_intercept} is below the minimum, all three intersections are positive.\n{a94}."
        s94 = [_step(1, "Use the horizontal level between turning heights", 2, [a94, f"{minimum_y}<-k<{maximum_y}"], final=True)]
        pools["9.4"].append(_item("9.4", index, set_id, q94, a94, d94, [f"{minimum_y}<-k<{maximum_y}", a94], s94, common,
                                    "M_2024_P1_Q9_VERTICAL_SHIFT_SIGN", [f"Turning heights are {maximum_y} and {minimum_y}", f"{minimum_y}<k<{maximum_y}"]))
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
                "year": 2024, "paper": "P1", "question_id": "2024_P1_Q9", "subquestion": sub,
                "exam_document": "data/raw/exams/2024_nov_p1_exam_maths.pdf",
                "marking_source": "data/processed/memo_step_marks/memo_step_marks_2024_P1.csv",
                "pool_authoring_note": "Thirty coordinated cubic graph-feature variations with turning points and y-intercept in each linked set.",
            },
            "variant_authoring_provenance": "synthetic_question_faithful_parameter_variation",
            "variants": variants,
        }
        path.write_text(json.dumps(payload, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    print(json.dumps({sub: len(variants) for sub, variants in pools.items()}, sort_keys=True))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
