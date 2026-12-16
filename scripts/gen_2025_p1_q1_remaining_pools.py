"""Generate exact-identity 2025 P1 Q1 variants except the existing Q1.1.1 pool."""
from __future__ import annotations

import argparse
import json
import math
from decimal import Decimal, ROUND_HALF_UP
from fractions import Fraction
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
POOL_DIR = ROOT / "data" / "processed" / "tutor" / "variant_pools"
SKILLS = {
    "1.1.2": "algebra.quadratic.solve", "1.1.3": "algebra.quadratic.inequality",
    "1.1.4": "algebra.exponential.solve", "1.1.5": "algebra.surd.solve",
    "1.2": "algebra.simultaneous.solve",
}


def _step(index: int, desc: str, marks: int, forms: list[str], group: str = "A", final: bool = False) -> dict:
    return {"index": index, "desc": desc, "marks": marks, "forms": forms, "method_group": group, "is_final": final, "match_mode": "keyword"}


def _fraction(n: int, d: int) -> str:
    value = Fraction(n, d)
    return str(value.numerator) if value.denominator == 1 else f"{value.numerator}/{value.denominator}"


def _item(sub: str, index: int, question: str, answer: str, demo: str, alternative: list[str],
          scheme: list[dict], params: dict, misconception_id: str, misconception: list[str]) -> dict:
    set_id = f"2025_P1_Q1_LINKED_{index:02d}"
    return {
        "variant_id": f"2025_P1_Q1.{sub}_SET_{index:02d}",
        "variant_set_id": set_id,
        "source_year": 2025,
        "source_paper": "P1",
        "source_question_id": "2025_P1_Q1",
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
            "authoring_provenance": f"educator_authored_hypothesis_for_2025_P1_Q1.{sub}",
        }],
        "parameters": {**params, "variant_set_id": set_id},
        "variant_authoring_provenance": "synthetic_question_faithful_parameter_variation",
    }


def _round2(value: float) -> str:
    return str(Decimal(str(value)).quantize(Decimal("0.01"), rounding=ROUND_HALF_UP))


def build_pools() -> dict[str, list[dict]]:
    pools = {sub: [] for sub in SKILLS}
    for index in range(1, 31):
        set_id = f"2025_P1_Q1_LINKED_{index:02d}"
        b = 8 + index
        discriminant = b*b - 40
        roots = sorted([(-b+math.sqrt(discriminant))/10,(-b-math.sqrt(discriminant))/10],reverse=True)
        answer112 = f"x={_round2(roots[0])} or x={_round2(roots[1])}"
        q112 = f"Solve 5x^2+2=-{b}x, correct to two decimal places."
        formula = f"x=(-{b}±sqrt({discriminant}))/10"
        completed = f"(x+{b}/10)^2=({discriminant})/100"
        substitution112 = f"x=(-{b}±sqrt({b}^2-4(5)(2)))/(2*5)"
        demo112 = f"Standard form: 5x^2+{b}x+2=0.\n{substitution112}.\n{formula}.\n{answer112}."
        scheme112 = [
            _step(1, "Write standard form", 1, [f"5x^2+{b}x+2=0"]),
            _step(2, "Substitute into formula", 1, [f"x=(-{b}±sqrt({b}^2-40))/10"]),
            _step(3, "Simplify the discriminant", 1, [formula]),
            _step(4, "Round both roots", 1, [answer112], final=True),
            _step(1, "Complete the square", 1, [completed], group="B"),
            _step(2, "Solve the completed square", 1, [formula], group="B"),
            _step(3, "Round both roots", 2, [answer112], group="B", final=True),
        ]
        scheme112[1]["forms"] = [substitution112]
        scheme112[2]["forms"] = [f"sqrt({discriminant})"]
        pools["1.1.2"].append(_item(
            "1.1.2", index, q112, answer112, demo112,
            [completed, formula, answer112], scheme112,
            {"quadratic_a": 5, "quadratic_b": b, "quadratic_c": 2, "discriminant": discriminant, "root_positive_branch": roots[0], "root_negative_branch": roots[1]},
            "M_2025_P1_Q1_112_STANDARD_FORM_ROUNDING",
            [q112, f"5x^2-{b}x+2=0", f"b=-{b}"],
        ))

        linear = index + 1
        boundary = Fraction(linear, 8)
        boundary_text = _fraction(boundary.numerator, boundary.denominator)
        answer113 = f"x<0 or x>{boundary_text}"
        q113 = f"Solve the inequality 8x^2>{linear}x."
        demo113 = f"8x^2-{linear}x>0.\nx(8x-{linear})>0.\nCritical values: 0 and {boundary_text}.\nx=0 or x={boundary_text}.\n{answer113}."
        scheme113 = [
            _step(1, "Write standard form", 1, [f"8x^2-{linear}x>0"]),
            _step(2, "Factorise", 1, [f"x(8x-{linear})>0"]),
            _step(3, "State critical values", 1, [f"x=0 or x={boundary_text}"]),
            _step(4, "Select outside intervals", 1, [answer113], final=True),
            _step(1, "Factorise", 1, [f"x(8x-{linear})>0"], group="B"),
            _step(2, "Test signs", 1, ["x=1/16 gives negative"], group="B"),
            _step(3, "State outside intervals", 2, [answer113], group="B", final=True),
        ]
        pools["1.1.3"].append(_item(
            "1.1.3", index, q113, answer113, demo113,
            [f"x(8x-{linear})>0", "x=1/16 gives negative", answer113], scheme113,
            {"quadratic_a": 8, "linear_coefficient": linear, "positive_root_num": boundary.numerator, "positive_root_den": boundary.denominator},
            "M_2025_P1_Q1_113_INTERVALS",
            [q113, f"critical values 0 and {boundary_text}", f"0<x<{boundary_text}"],
        ))

        exponent = index + 2
        other_exponent = (index - 1) % exponent
        p, q = 2**exponent, 2**other_exponent
        middle, constant = 2*(p+q), 2*p*q
        answer114 = f"x={other_exponent} or x={exponent}"
        q114 = f"Solve 2*2^(2x)-{middle}*2^x+{constant}=0."
        d114 = f"k=2^x; 2k^2-{middle}k+{constant}=0.\n2(k-{p})(k-{q})=0.\nk={p} or k={q}.\nSubstitute back: {answer114}."
        scheme114 = [
            _step(1, "Substitute k=2^x", 1, [f"k=2^x; 2k^2-{middle}k+{constant}=0"]),
            _step(2, "Factorise", 1, [f"2(k-{p})(k-{q})=0"]),
            _step(3, "State both k-values", 1, [f"k={p} or k={q}"]),
            _step(4, "Convert both values to x", 1, [answer114], final=True),
            _step(1, "Use the hidden quadratic", 1, [f"2k^2-{middle}k+{constant}=0"], group="B"),
            _step(2, "Factorise", 1, [f"2(k-{p})(k-{q})=0"], group="B"),
            _step(3, "Substitute back", 2, [answer114], group="B", final=True),
        ]
        pools["1.1.4"].append(_item(
            "1.1.4", index, q114, answer114, d114,
            [f"2k^2-{middle}k+{constant}=0", f"2(k-{p})(k-{q})=0", f"k={p} or k={q}", f"2^x={p} gives x={exponent}; 2^x={q} gives x={other_exponent}", answer114], scheme114,
            {"quadratic_a": 2, "quadratic_b": -middle, "quadratic_c": constant, "positive_root_one": p, "positive_root_two": q, "exponent_one": exponent, "exponent_two": other_exponent},
            "M_2025_P1_Q1_114_BACK_SUBSTITUTION",
            [f"k={p} or k={q}", "these are my final answers"],
        ))

        m = index + 1
        c = m*(m-1)
        answer115 = f"x=1/{m*m}"
        q115 = f"Solve sqrt(1/sqrt(x)+{c})=1/sqrt(x)."
        d115 = f"Let k=1/sqrt(x)>0.\nsqrt(k+{c})=k.\nk^2-k-{c}=0.\n(k-{m})(k+{m-1})=0.\nk={m}; reject k=-{m-1}.\n1/sqrt(x)={m}.\nTherefore x=1/{m*m}."
        scheme115 = [
            _step(1, "Use the substitution", 1, ["k=1/sqrt(x)"]),
            _step(2, "Square and form the quadratic", 1, [f"k^2-k-{c}=0"]),
            _step(3, "Solve for k and reject the negative root", 1, [f"k={m}; reject k=-{m-1}"]),
            _step(4, "Convert k back to x", 1, [f"1/sqrt(x)={m}"]),
            _step(5, "State x", 1, [answer115], final=True),
        ]
        pools["1.1.5"].append(_item(
            "1.1.5", index, q115, answer115, d115,
            [f"k=1/sqrt(x)", f"sqrt(k+{c})=k", f"k^2-k-{c}=0", f"k={m}; reject k=-{m-1}", f"1/sqrt(x)={m}", answer115], scheme115,
            {"c": c, "positive_k": m, "negative_k": -(m-1), "answer_num": 1, "answer_den": m*m},
            "M_2025_P1_Q1_115_SURD_SQUARING",
            [q115, f"(1/sqrt(x)+{c})^2=(1/sqrt(x))^2", "I squared the terms separately"],
        ))

        t = index
        j = t + ((index - 1) % t)
        x1, x2 = -j, 5*t+j
        y1, y2 = x1-4*t, x2-4*t
        constant = 4*j*(5*t+j)
        q12 = f"Find x and y if x=y+{4*t} and 5xy=x^2+{constant}."
        answer12 = f"(x={x1}, y={y1}) or (x={x2}, y={y2})"
        d12 = (
            f"x=y+{4*t}.\n5xy=x^2+{constant}.\n"
            f"Substitute: 5(y+{4*t})y=(y+{4*t})^2+{constant}.\n"
            f"Standard form: 4y^2+{12*t}y-{(16*t*t+constant)}=0.\n"
            f"y={y1} or y={y2}.\nx={x1} or x={x2}.\n{answer12}."
        )
        scheme12 = [
            _step(1, "Translate the first relation", 1, [f"x=y+{4*t}"]),
            _step(2, "Translate the second relation", 1, [f"5xy=x^2+{constant}"]),
            _step(3, "Substitute into the second relation", 1, [f"5(y+{4*t})y=(y+{4*t})^2+{constant}"]),
            _step(4, "Write standard form", 1, [f"4y^2+{12*t}y-{(16*t*t+constant)}=0"]),
            _step(5, "Find both y-values", 1, [f"y={y1} or y={y2}"]),
            _step(6, "Find both x-values", 1, [answer12], final=True),
            _step(1, "Isolate y", 1, [f"y=x-{4*t}"], group="B"),
            _step(2, "Translate the product relation", 1, [f"5xy=x^2+{constant}"], group="B"),
            _step(3, "Substitute into the product relation", 1, [f"5x(x-{4*t})=x^2+{constant}"], group="B"),
            _step(4, "Write standard form", 1, [f"4x^2-{20*t}x-{constant}=0"], group="B"),
            _step(5, "Find both x-values", 1, [f"x={x1} or x={x2}"], group="B"),
            _step(6, "Find both corresponding y-values", 1, [answer12], group="B", final=True),
        ]
        pools["1.2"].append(_item(
            "1.2", index, q12, answer12, d12,
            [f"y=x-{4*t}", f"5xy=x^2+{constant}", f"5x(x-{4*t})=x^2+{constant}", f"4x^2-{20*t}x-{constant}=0", f"x={x1} or x={x2}", answer12], scheme12,
            {"offset": 4*t, "constant": constant, "x1": x1, "x2": x2, "y1": y1, "y2": y2},
            "M_2025_P1_Q1_2_WORD_RELATIONS",
            [q12, f"5xy=x^2", f"x=y+{4*t}"],
        ))
    return pools


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--refresh-generated", action="store_true")
    args = parser.parse_args(argv)
    pools = build_pools()
    for sub, variants in pools.items():
        path = POOL_DIR / f"2025_P1_Q{sub}_pool.json"
        if path.exists():
            old = json.loads(path.read_text(encoding="utf-8"))
            if not args.refresh_generated or old.get("pool_id") != f"2025_P1_Q{sub}_S7":
                raise SystemExit(f"Refusing to overwrite a pool not owned by this generator: {path}")
        payload = {
            "schema_version": 1,
            "pool_id": f"2025_P1_Q{sub}_S7",
            "source": {
                "year": 2025, "paper": "P1", "question_id": "2025_P1_Q1", "subquestion": sub,
                "exam_document": "data/raw/exams/2025_nov_p1_exam_maths.pdf",
                "marking_source": "data/raw/memos/2025_nov_p1_memo_maths.pdf",
                "pool_authoring_note": "Thirty exact-year algebra variants with independently computed roots and memorandum-aligned scoring.",
            },
            "variant_authoring_provenance": "synthetic_question_faithful_parameter_variation",
            "variants": variants,
        }
        path.write_text(json.dumps(payload, ensure_ascii=False, indent=2)+"\n", encoding="utf-8")
    print(json.dumps({sub: len(items) for sub, items in pools.items()}, sort_keys=True))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
