"""Generate linked derivative, tangent and inverse-branch variants for 2024 P1 Q8."""
from __future__ import annotations

import argparse
import json
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
POOL_DIR = ROOT / "data" / "processed" / "tutor" / "variant_pools"
SKILLS = {
    "8.1.1": "calculus.derivative.rules", "8.1.2": "calculus.derivative.rules",
    "8.2": "calculus.tangent", "8.3.1": "calculus.derivative.first_principles",
    "8.3.2": "calculus.derivative.domain", "8.3.3": "calculus.inverse",
}


def _step(index: int, desc: str, marks: int, forms: list[str], group: str = "A", final: bool = False) -> dict:
    return {"index": index, "desc": desc, "marks": marks, "forms": forms, "method_group": group, "is_final": final, "match_mode": "keyword"}


def _item(sub: str, index: int, set_id: str, question: str, answer: str, demo: str,
          alt: list[str], steps: list[dict], params: dict, mis_id: str, mis_lines: list[str]) -> dict:
    return {
        "variant_id": f"2024_P1_Q{sub}_SET_{index:02d}",
        "variant_set_id": set_id,
        "source_year": 2024,
        "source_paper": "P1",
        "source_question_id": "2024_P1_Q8",
        "source_subquestion": sub,
        "skill_id": SKILLS[sub],
        "variant_question": question,
        "expected_answer": answer,
        "expected": answer,
        "demonstration": demo,
        "alternative_working": alt,
        "step_scheme": steps,
        "misconception_examples": [{
            "working": mis_lines,
            "expected_misconception_id": mis_id,
            "authoring_provenance": "educator_authored_hypothesis_for_2024_P1_Q8",
        }],
        "parameters": {**params, "variant_set_id": set_id},
        "variant_authoring_provenance": "synthetic_question_faithful_parameter_variation",
    }


def build_pools() -> dict[str, list[dict]]:
    pools = {sub: [] for sub in SKILLS}
    for index in range(1, 31):
        set_id = f"2024_P1_Q8_LINKED_{index:02d}"
        a = 1 + (index - 1) % 5
        b = -(index + 2)
        q811 = f"Differentiate f(x)={a}x{b:+d}x^2."
        d811 = f"d/dx({a}x)={a}\nd/dx(({b})x^2)={2*b}x\nf'(x)={a}{2*b:+d}x"
        s811 = [
            _step(1, "Differentiate linear term", 1, [f"{a}", f"d/dx({a}x)={a}"]),
            _step(2, "Differentiate quadratic term", 1, [f"{2*b}x", f"f'(x)={a}{2*b:+d}x"], final=True),
        ]
        pools["8.1.1"].append(_item(
            "8.1.1", index, set_id, q811, f"f'(x)={a}{2*b:+d}x", d811,
            [f"f'(x)={a}+{2*b}x", f"f'(x)={a}{2*b:+d}x"], s811,
            {"linear_coefficient": a, "quadratic_coefficient": b},
            "M_2024_P1_Q8_POWER_RULE_TERM", [f"d/dx({b}x^2)={b}x", f"f'(x)={a}{b:+d}x"],
        ))

        coefficient = 1 + (index - 1) % 4
        exponent = 4 + index
        second_exp_text = f"{exponent-3}/3"
        q812 = f"Differentiate g(x)={coefficient}/x^2-cube_root(x^{exponent})."
        expected812 = f"g'(x)=-{2*coefficient}x^-3-({exponent}/3)x^({second_exp_text})"
        d812 = f"g(x)={coefficient}x^-2-x^({exponent}/3)\nd/dx({coefficient}x^-2)=-{2*coefficient}x^-3\nd/dx(-x^({exponent}/3))=-({exponent}/3)x^({second_exp_text})\n{expected812}"
        s812 = [
            _step(1, "Rewrite as powers", 1, [f"{coefficient}x^-2-x^({exponent}/3)"]),
            _step(2, "Differentiate reciprocal term", 1, [f"-{2*coefficient}x^-3"]),
            _step(3, "Apply power rule to fractional exponent", 2, [f"-({exponent}/3)x^({second_exp_text})", expected812], final=True),
        ]
        pools["8.1.2"].append(_item(
            "8.1.2", index, set_id, q812, expected812, d812,
            [f"g(x)={coefficient}x^-2-x^({exponent}/3)", f"d/dx({coefficient}x^-2)=-{2*coefficient}x^-3", f"d/dx(-x^({exponent}/3))=-({exponent}/3)x^({second_exp_text})"], s812,
            {"coefficient": coefficient, "root_exponent": exponent, "second_derivative_coefficient_num": -exponent, "second_derivative_coefficient_den": 3, "second_derivative_exponent_num": exponent-3, "second_derivative_exponent_den": 3},
            "M_2024_P1_Q8_FRACTIONAL_POWER", [f"cube_root(x^{exponent})=x^({exponent}/3)", f"g'(x)=-{2*coefficient}x^-3-({exponent}/3)x^({exponent}/3)"],
        ))

        # Cubic tangent at a fixed x-coordinate, with all coefficients varying.
        ca = 1 + (index - 1) % 3
        cb = -2 - (index - 1) % 7
        cc = 1 + (index - 1) % 5
        cd = 2 + (index - 1) % 6
        tangent_x = 2
        tangent_y = ca*tangent_x**3 + cb*tangent_x**2 + cc*tangent_x + cd
        tangent_m = 3*ca*tangent_x**2 + 2*cb*tangent_x + cc
        tangent_b = tangent_y - tangent_m*tangent_x
        tangent_expr = f"y={tangent_m}x{tangent_b:+d}"
        q82 = f"Find the tangent to f(x)={ca}x^3{cb:+d}x^2{cc:+d}x{cd:+d} at x=2."
        d82 = f"f'(x)={3*ca}x^2{2*cb:+d}x{cc:+d}\nm=f'(2)={tangent_m}\nf(2)={tangent_y}\ny-{tangent_y}={tangent_m}(x-2)\n{tangent_expr}"
        s82 = [
            _step(1, "Find tangent slope", 1, [f"m={tangent_m}", f"slope={tangent_m}", f"f'(2)={tangent_m}"]),
            _step(2, "Find point on curve", 1, [f"f(2)={tangent_y}", f"(2;{tangent_y})"]),
            _step(3, "Write tangent equation", 1, [tangent_expr], final=True),
        ]
        pools["8.2"].append(_item(
            "8.2", index, set_id, q82, tangent_expr, d82,
            [f"m={tangent_m}", f"f(2)={tangent_y}", f"y-{tangent_y}={tangent_m}(x-2)", tangent_expr], s82,
            {"cubic_a": ca, "cubic_b": cb, "cubic_c": cc, "cubic_d": cd, "tangent_x": 2, "tangent_y": tangent_y, "tangent_slope": tangent_m, "tangent_intercept": tangent_b},
            "M_2024_P1_Q8_TANGENT_POINT_VALUE", [f"m=f'(2)={tangent_m}", f"y=f'(2)={tangent_m}"],
        ))

        # First-principles derivative of a negative quadratic.
        cfp = 2 + index
        q831 = f"Use first principles to differentiate f(x)=-{cfp}x^2."
        answer831 = f"f'(x)=-{2*cfp}x"
        d831 = f"f'(x)=lim[h->0](f(x+h)-f(x))/h\nf(x+h)=-{cfp}x^2-{2*cfp}xh-{cfp}h^2\nf(x+h)-f(x)=-{2*cfp}xh-{cfp}h^2\nh(-{2*cfp}x-{cfp}h)/h=-{2*cfp}x-{cfp}h\n{answer831}"
        s831 = [
            _step(1, "Substitute into first-principles quotient", 1, ["f'(x)=lim[h->0](f(x+h)-f(x))/h", "f'(x)=lim(f(x+h)-f(x))/h"]),
            _step(2, "Expand f(x+h)", 1, [f"f(x+h)=-{cfp}x^2-{2*cfp}xh-{cfp}h^2"]),
            _step(3, "Simplify numerator", 1, [f"f(x+h)-f(x)=-{2*cfp}xh-{cfp}h^2", f"-{2*cfp}xh-{cfp}h^2"]),
            _step(4, "Factor and cancel h", 1, [f"h(-{2*cfp}x-{cfp}h)/h", f"h(-{2*cfp}x-{cfp}h)"]),
            _step(5, "Take limit", 1, [answer831], final=True),
            _step(1, "Substitute and expand", 1, [f"[-{cfp}(x+h)^2+{cfp}x^2]/h"], group="B"),
            _step(2, "Simplify numerator", 1, [f"(-{2*cfp}xh-{cfp}h^2)/h"], group="B"),
            _step(3, "Cancel common h", 1, [f"-{2*cfp}x-{cfp}h"], group="B"),
            _step(4, "Take the limit as h tends to zero", 1, [answer831], group="B"),
            _step(5, "State derivative", 1, [answer831], group="B", final=True),
        ]
        q831_alt = [f"[-{cfp}(x+h)^2+{cfp}x^2]/h", f"(-{2*cfp}xh-{cfp}h^2)/h", f"-{2*cfp}x-{cfp}h", answer831]
        pools["8.3.1"].append(_item(
            "8.3.1", index, set_id, q831, answer831, d831,
            q831_alt, s831,
            {"quadratic_coefficient": cfp, "expected_derivative_coefficient": -2*cfp},
            "M_2024_P1_Q8_FIRST_PRINCIPLES_CANCEL", [f"f(x)=-{cfp}x^2", f"f(x+h)=-{cfp}x^2-{cfp}h^2"],
        ))

        # Linked inverse-domain and requested negative inverse branch.
        inverse_coefficient = 2 + index
        q832 = f"For f(x)=-{inverse_coefficient}x^2, state a domain restriction that makes f inverse a function."
        answer832 = "x<=0"
        d832 = "The parabola is symmetric about its vertex.\nRestrict to one branch, for example x<=0."
        s832 = [_step(1, "Choose one monotone half-domain", 1, ["x<=0", "x>=0"], final=True)]
        pools["8.3.2"].append(_item(
            "8.3.2", index, set_id, q832, answer832, d832,
            ["Keep one side of the vertex", "Domain restriction x<=0"], s832,
            {"quadratic_coefficient": inverse_coefficient, "selected_domain_sign": "nonpositive"},
            "M_2024_P1_Q8_INVERSE_DOMAIN_UNRESTRICTED", [f"f(x)=-{inverse_coefficient}x^2", "domain is all real x"],
        ))
        q833 = f"For f(x)=-{inverse_coefficient}x^2, find the inverse branch for which f inverse(x)<=0."
        answer833 = f"y=-sqrt(-x/{inverse_coefficient}), x<=0"
        d833 = f"x=-{inverse_coefficient}y^2\ny=±sqrt(-x/{inverse_coefficient})\nBecause y<=0, choose the negative branch: {answer833}"
        s833 = [
            _step(1, "Swap x and y", 1, [f"x=-{inverse_coefficient}y^2"]),
            _step(2, "Solve for square-root branches", 1, [f"y=±sqrt(-x/{inverse_coefficient})"]),
            _step(3, "Choose the nonpositive branch", 1, [f"y=-sqrt(-x/{inverse_coefficient}), x<=0", f"y=-sqrt(-1/{inverse_coefficient}x)"], final=True),
        ]
        pools["8.3.3"].append(_item(
            "8.3.3", index, set_id, q833, answer833, d833,
            [f"x=-{inverse_coefficient}y^2", f"y=±sqrt(-x/{inverse_coefficient})", f"Since y<=0, y=-sqrt(-x/{inverse_coefficient}), x<=0"], s833,
            {"quadratic_coefficient": inverse_coefficient, "inverse_branch": "negative"},
            "M_2024_P1_Q8_INVERSE_BRANCH_SIGN", [f"x=-{inverse_coefficient}y^2", f"y=+sqrt(-x/{inverse_coefficient})"],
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
                "year": 2024, "paper": "P1", "question_id": "2024_P1_Q8", "subquestion": sub,
                "exam_document": "data/raw/exams/2024_nov_p1_exam_maths.pdf",
                "marking_source": "data/processed/memo_step_marks/memo_step_marks_2024_P1.csv",
                "pool_authoring_note": "Thirty linked differentiation, tangent, first-principles and inverse-branch variations.",
            },
            "variant_authoring_provenance": "synthetic_question_faithful_parameter_variation",
            "variants": variants,
        }
        path.write_text(json.dumps(payload, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    print(json.dumps({sub: len(variants) for sub, variants in pools.items()}, sort_keys=True))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
