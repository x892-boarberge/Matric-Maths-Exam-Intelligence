"""Generate 30 linked 2024 P1 Q5 hyperbola parameter and transformation variants."""
from __future__ import annotations

import argparse
import json
from fractions import Fraction
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
POOL_DIR = ROOT / "data" / "processed" / "tutor" / "variant_pools"
SKILLS = {
    "5.1": "functions.hyperbola.parameter",
    "5.2": "functions.line.intercept",
    "5.3": "functions.hyperbola.equation",
    "5.4": "functions.inequality",
    "5.5": "functions.transformation",
}


def _f(value: Fraction) -> str:
    return str(value.numerator) if value.denominator == 1 else f"{value.numerator}/{value.denominator}"


def _step(index: int, description: str, marks: int, forms: list[str], group: str = "A", final: bool = False) -> dict:
    return {"index": index, "desc": description, "marks": marks, "forms": forms, "method_group": group, "is_final": final, "match_mode": "keyword"}


def _make(sub: str, index: int, pole: int, q: int, y_intercept: int, a: int, symmetry_intercept: int,
          root: Fraction, question: str, answer: str, demo: str, alternative: list[str], scheme: list[dict],
          misconception: list[str], misconception_id: str) -> dict:
    set_id = f"2024_P1_Q5_LINKED_{index:02d}"
    return {
        "variant_id": f"2024_P1_Q{sub}_SET_{index:02d}",
        "variant_set_id": set_id,
        "source_year": 2024,
        "source_paper": "P1",
        "source_question_id": "2024_P1_Q5",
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
            "authoring_provenance": "educator_authored_hypothesis_for_2024_P1_Q5",
        }],
        "parameters": {
            "pole": pole, "horizontal_asymptote": q, "y_intercept": y_intercept,
            "a": a, "symmetry_intercept": symmetry_intercept,
            "x_intercept_numerator": root.numerator, "x_intercept_denominator": root.denominator,
            "variant_set_id": set_id,
        },
        "variant_authoring_provenance": "synthetic_question_faithful_parameter_variation",
    }


def build_pools() -> dict[str, list[dict]]:
    pools = {sub: [] for sub in SKILLS}
    for index in range(1, 31):
        pole = index
        q = -(1 + (index - 1) % 6)
        y_intercept = q + 2 + (index - 1) % 4
        p = -pole
        a = (y_intercept - q) * p
        symmetry_intercept = q - pole
        root = Fraction(pole) - Fraction(a, q)
        set_id = f"2024_P1_Q5_LINKED_{index:02d}"

        q51_question = f"For f(x)=a/(x+p)+q with domain excluding x={pole}, write down p."
        q51_demo = f"x+p=0 at the vertical asymptote x={pole}.\n-p={pole}, so p={p}."
        q51_steps = [_step(1, "Relate the pole to the denominator", 1, [f"-p={pole}", f"p={p}"], final=True)]
        pools["5.1"].append(_make(
            "5.1", index, pole, q, y_intercept, a, symmetry_intercept, root,
            q51_question, f"p={p}", q51_demo, [f"Denominator is zero at x={pole}", f"-p={pole}, p={p}"], q51_steps,
            [f"domain excludes x={pole}", f"p={pole}"], "M_2024_P1_Q5_POLE_SIGN",
        ))

        q52_question = f"The hyperbola has vertical asymptote x={pole} and line of symmetry g(x)=x{symmetry_intercept:+d}. Determine its horizontal asymptote."
        q52_demo = f"The centre has x-coordinate {pole}.\ng({pole})={pole}{symmetry_intercept:+d}={q}.\nHorizontal asymptote: y={q}."
        q52_steps = [
            _step(1, "Substitute the pole into the symmetry line", 1, [f"g({pole})={pole}{symmetry_intercept:+d}={q}", f"q=g({pole})={q}"]),
            _step(2, "State horizontal asymptote", 1, [f"y={q}", f"q={q}"], final=True),
        ]
        pools["5.2"].append(_make(
            "5.2", index, pole, q, y_intercept, a, symmetry_intercept, root,
            q52_question, f"y={q}", q52_demo, [f"Centre x={pole}", f"q=g({pole})={q}", f"y={q}"], q52_steps,
            [f"g(0)={symmetry_intercept}", f"q={symmetry_intercept}"], "M_2024_P1_Q5_CENTRE_ON_SYMMETRY_LINE",
        ))

        q53_question = f"Given f(x)=a/(x-{pole}){q:+d} and y-intercept (0;{y_intercept}), calculate a."
        q53_demo = f"{y_intercept}=a/(0-{pole}){q:+d}\n{y_intercept-q}=a/(-{pole})\na={a}."
        q53_steps = [
            _step(1, "Substitute the y-intercept", 1, [f"{y_intercept}=a/(0-{pole}){q:+d}", f"{y_intercept}=a/(-{pole})-({abs(q)})"]),
            _step(2, "Solve for a", 1, [f"a={a}"], final=True),
        ]
        pools["5.3"].append(_make(
            "5.3", index, pole, q, y_intercept, a, symmetry_intercept, root,
            q53_question, f"a={a}", q53_demo, [f"{y_intercept}=a/(-{pole})-({abs(q)})", f"a={a}"], q53_steps,
            [f"{y_intercept}=a/(0+{pole}){q:+d}", f"a={abs(a)}"], "M_2024_P1_Q5_Y_INTERCEPT_SIGN",
        ))

        q54_question = f"For f(x)={a}/(x-{pole}){q:+d}, for which values of x is f(x)>=0?"
        q54_answer = f"{_f(root)}<=x<{pole}"
        q54_demo = f"{a}/(x-{pole}){q:+d}=0 gives x={_f(root)}.\nThe vertical asymptote x={pole} is excluded.\nThe graph is nonnegative from x={_f(root)} up to x={pole}.\nSolution: {q54_answer}."
        q54_steps = [
            _step(1, "Find the x-intercept", 1, [f"x={_f(root)}"]),
            _step(2, "State interval and endpoints", 2, [q54_answer, f"x in [{_f(root)};{pole})"], final=True),
        ]
        pools["5.4"].append(_make(
            "5.4", index, pole, q, y_intercept, a, symmetry_intercept, root,
            q54_question, q54_answer, q54_demo, [f"zero at x={_f(root)}", f"x in [{_f(root)};{pole})"], q54_steps,
            [f"x-intercept={_f(root)}", f"solution x in [{_f(root)};{pole}]"], "M_2024_P1_Q5_POLE_INCLUDED",
        ))

        q55_question = f"For f(x)={a}/(x-{pole}){q:+d}, describe a transformation that preserves the domain and range but makes h'(x)<0."
        q55_answer = f"Reflect about x={pole}."
        q55_demo = f"Reflect about x={pole}.\nThis leaves x={pole} and y={q} fixed, so domain and range remain unchanged.\nThe branch direction is reversed and h'(x)<0."
        q55_steps = [
            _step(1, "Name a reflection that preserves both asymptotes", 2, [f"reflect about x={pole}", f"reflect about y={q}"], final=True),
            _step(1, "Reflect in the x-axis", 1, ["reflect in the x-axis", "reflect x-axis"], group="B"),
            _step(2, "Translate vertically to restore the range", 1, [f"translate {-2*q} units down", f"translate {-2*q} down"], group="B", final=True),
        ]
        pools["5.5"].append(_make(
            "5.5", index, pole, q, y_intercept, a, symmetry_intercept, root,
            q55_question, q55_answer, q55_demo,
            ["Reflect in the x-axis", f"Translate {-2*q} units down"], q55_steps,
            ["h(x)=-f(x)", "I only reflected in the x-axis; no vertical translation"], "M_2024_P1_Q5_TRANSFORM_RANGE_CHANGED",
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
                "year": 2024, "paper": "P1", "question_id": "2024_P1_Q5", "subquestion": sub,
                "exam_document": "data/raw/exams/2024_nov_p1_exam_maths.pdf",
                "marking_source": "data/processed/memo_step_marks/memo_step_marks_2024_P1.csv",
                "pool_authoring_note": "Thirty linked variations preserving the 2024 Q5 hyperbola pole, centre, intercept, sign intervals and asymptote transformations.",
            },
            "variant_authoring_provenance": "synthetic_question_faithful_parameter_variation",
            "variants": variants,
        }
        path.write_text(json.dumps(payload, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    print(json.dumps({sub: len(variants) for sub, variants in pools.items()}, sort_keys=True))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
