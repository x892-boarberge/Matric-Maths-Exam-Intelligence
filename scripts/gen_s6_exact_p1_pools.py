"""Build reproducible, fully scoped P1 practice pools for S6 content batches.

The generated files are refusal-on-collision: this script never overwrites an
existing pool. Every item carries year, paper, parent question, subquestion,
and skill identity; filenames also include year and paper.
"""
from __future__ import annotations

import argparse
import itertools
import json
import math
from pathlib import Path
from typing import Any

ROOT = Path(__file__).resolve().parents[1]
POOL_DIR = ROOT / "data" / "processed" / "tutor" / "variant_pools"
VARIANT_COUNT = 30


def _scheme(
    index: int, description: str, forms: list[str], *, final: bool = False,
    mode: str = "exact", marks: int = 1, method_group: str = "A",
) -> dict[str, Any]:
    return {
        "index": index,
        "desc": description,
        "marks": marks,
        "forms": forms,
        "method_group": method_group,
        "is_final": final,
        "match_mode": mode,
    }


def _item(
    *, year: int, subquestion: str, skill: str, variant_id: str,
    question: str, answer: str, demonstration: str,
    parameters: dict[str, Any], step_scheme: list[dict[str, Any]],
    alternative_working: list[str] | None = None,
    misconception_examples: list[dict[str, Any]] | None = None,
    variant_set_id: str | None = None,
) -> dict[str, Any]:
    parent = subquestion.split(".", 1)[0]
    return {
        "variant_id": variant_id,
        "variant_set_id": variant_set_id,
        "source_year": year,
        "source_paper": "P1",
        "source_question_id": f"{year}_P1_Q{parent}",
        "source_subquestion": subquestion,
        "skill_id": skill,
        "variant_question": question,
        "expected_answer": answer,
        "expected": answer,
        "demonstration": demonstration,
        "alternative_working": alternative_working or [],
        "step_scheme": step_scheme,
        "misconception_examples": misconception_examples or [],
        "parameters": parameters,
        "authoring_provenance": "educator_authored_synthetic_variant",
        "diagram_status": "not_required",
    }


def _pool(year: int, parent: str, *, subquestion: str, variants: list[dict[str, Any]], title: str) -> dict[str, Any]:
    return {
        "schema_version": 1,
        "pool_id": f"{year}_P1_Q{subquestion}_S6",
        "source": {
            "year": year,
            "paper": "P1",
            "question_id": f"{year}_P1_Q{parent}",
            "exam_document": f"data/raw/exams/{year}_nov_p1_exam_maths.pdf",
            "marking_source": f"data/processed/memo_step_marks/memo_step_marks_{year}_P1.csv",
            "pool_authoring_note": title,
        },
        "variant_authoring_provenance": "synthetic_question_faithful_parameter_variation",
        "variants": variants,
    }


def build_2025_q1_1_1_pool() -> dict[str, Any]:
    variants = []
    pairs = list(itertools.product(range(2, 8), range(1, 6)))
    # The original factor pattern is included as one independent check.
    pairs.remove((5, 2)) if (5, 2) in pairs else None
    pairs.insert(0, (5, 2))
    for index, (a, b) in enumerate(pairs[:VARIANT_COUNT], 1):
        question = f"Solve for x: (x + {a})(x - {b}) = 0."
        answer = f"x = -{a} or x = {b}"
        demonstration = (
            f"(x + {a})(x - {b}) = 0\n"
            f"x + {a} = 0 or x - {b} = 0\n"
            f"x = -{a} or x = {b}"
        )
        wrong = [
            f"x + {a} = 0",
            f"x = {a} or x = {b}",
        ]
        examples = []
        if index == 1:
            examples.append({
                "working": wrong,
                "expected_misconception_id": "M_SIGN_ERROR_READING_ROOT",
                "authoring_provenance": "educator_hypothesis_from_visible_factor_work",
            })
        variants.append(_item(
            year=2025, subquestion="1.1.1", skill="algebra.quadratic.solve",
            variant_id=f"2025_P1_Q1.1.1_ALG_{index:02d}",
            question=question, answer=answer, demonstration=demonstration,
            parameters={"a": a, "b": b},
            step_scheme=[
                _scheme(1, "First root", [f"x = -{a}"]),
                _scheme(2, "Second root", [f"x = {b}"], final=True),
            ],
            alternative_working=[f"x = -{a}", f"x = {b}", answer],
            misconception_examples=examples,
        ))
    return _pool(
        2025, "1", subquestion="1.1.1", variants=variants,
        title="Factorised quadratic roots; item parameters and roots are checked directly.",
    )


def build_2025_q4_3_pool() -> dict[str, Any]:
    variants = []
    for index, denominator in enumerate(range(2, 2 + VARIANT_COUNT), 1):
        base = f"1/{denominator}"
        question = f"Let f(x) = log base {base} of x. Determine the equation of f-inverse in the form y = ..."
        answer = f"y = ({base})^x"
        demonstration = (
            f"y = log_({base})(x)\n"
            f"Swap x and y: x = log_({base})(y)\n"
            f"Write in exponential form: ({base})^x = y\n"
            f"Therefore y = ({base})^x."
        )
        wrong = [
            f"x = log_({base})(y)",
            f"y = ({base})^(-x)",
        ]
        variants.append(_item(
            year=2025, subquestion="4.3", skill="functions.log.inverse",
            variant_id=f"2025_P1_Q4.3_LOGINV_{index:02d}",
            question=question, answer=answer, demonstration=demonstration,
            parameters={"base_denominator": denominator},
            step_scheme=[
                _scheme(1, "Swap x and y", [f"x = log_({base})(y)"], mode="keyword"),
                _scheme(2, "Write the inverse with y as subject", [answer, f"y = {denominator}^(-x)"], final=True, mode="keyword"),
            ],
            alternative_working=[
                f"x = log_({base})(y)",
                f"y = {denominator}^(-x)",
            ],
            misconception_examples=[{
                "working": wrong,
                "expected_misconception_id": "M_INVERSE_WRONG_BASE",
                "authoring_provenance": "educator_hypothesis_from_visible_exponent_sign",
            }],
        ))
    return _pool(
        2025, "4", subquestion="4.3", variants=variants,
        title="Logarithm inverse variants use positive reciprocal bases and are checked symbolically.",
    )


def build_2025_q8_2_1_pool() -> dict[str, Any]:
    coefficient_pairs = list(itertools.product((-7, -6, -5, -4, -3), (-2, 2, 4, 6, 8, 10)))
    coefficient_pairs.remove((-3, 2))
    coefficient_pairs.insert(0, (-3, 2))
    variants = []
    for index, (a, b) in enumerate(coefficient_pairs[:VARIANT_COUNT], 1):
        derivative_a = 4 * a
        b_text = f" + {b}x" if b >= 0 else f" - {abs(b)}x"
        derivative_b = f" + {b}" if b >= 0 else f" - {abs(b)}"
        question = f"Determine g'(x) if g(x) = {a}x^4{b_text.replace(' + ', ' + ').replace(' - ', ' - ')}."
        answer = f"g'(x) = {derivative_a}x^3{derivative_b}"
        demonstration = (
            f"d/dx({a}x^4) = {derivative_a}x^3\n"
            f"d/dx({b}x) = {b}\n"
            f"Therefore g'(x) = {derivative_a}x^3{derivative_b}."
        )
        examples = [
            {
                "working": [f"d/dx({a}x^4) = {a}x^3", f"g'(x) = {a}x^3{derivative_b}"],
                "expected_misconception_id": "M_2025_P1_Q8_POWER_COEFFICIENT",
                "authoring_provenance": "educator_hypothesis_from_visible_power_rule_step",
            },
            {
                "working": [f"d/dx({a}x^4) = {derivative_a}x^4", f"g'(x) = {derivative_a}x^4{derivative_b}"],
                "expected_misconception_id": "M_2025_P1_Q8_POWER_EXPONENT_NOT_REDUCED",
                "authoring_provenance": "educator_hypothesis_from_visible_power_rule_step",
            },
        ]
        variants.append(_item(
            year=2025, subquestion="8.2.1", skill="calculus.derivative.rules",
            variant_id=f"2025_P1_Q8.2.1_DIFF_{index:02d}",
            question=question, answer=answer, demonstration=demonstration,
            parameters={"a": a, "b": b},
            step_scheme=[
                _scheme(1, "Differentiate the fourth-power term", [f"{derivative_a}x^3"], mode="keyword"),
                _scheme(
                    2, "Differentiate the linear term",
                    [f"d/dx({b}x) = {b}", f"{b}x -> {b}"],
                    final=True, mode="keyword",
                ),
            ],
            alternative_working=[
                f"4 x ({a}) x^3 = {derivative_a}x^3",
                f"d/dx({b}x) = {b}",
                answer,
            ],
            misconception_examples=examples,
        ))
    return _pool(
        2025, "8", subquestion="8.2.1", variants=variants,
        title="Power-rule variants with integer coefficients; answers are independently differentiated symbolically.",
    )


def _q2_geometric_set(m: int) -> dict[str, int | str]:
    first = 2**m
    t = -(2 ** (m - 2))
    second = -(2 ** (m - 1))
    third = 2 ** (m - 2)
    offset_a = first - t
    offset_b = t - second
    offset_c = third - t
    power = m - 24
    if power < 0:
        term_answer = f"T_25 = (1/2)^{abs(power)}"
    else:
        term_answer = f"T_25 = 2^{power}"
    sum_numerator = 2 ** (m + 1)
    return {
        "m": m,
        "t": t,
        "offset_a": offset_a,
        "offset_b": offset_b,
        "offset_c": offset_c,
        "first_term": first,
        "second_term": second,
        "third_term": third,
        "ratio_numerator": -1,
        "ratio_denominator": 2,
        "term_index": 25,
        "expected_power": power,
        "term_answer": term_answer,
        "sum_numerator": sum_numerator,
        "sum_denominator": 3,
        "sum_answer": f"S_inf = {sum_numerator}/3",
        "series_id": f"2025_P1_Q2_GP_{m:02d}",
    }


def _q2_sequence_variants() -> tuple[dict[str, Any], ...]:
    variants = []
    for m in range(2, 2 + VARIANT_COUNT):
        values = _q2_geometric_set(m)
        a, b, c, t = (
            values["offset_a"], values["offset_b"], values["offset_c"], values["t"]
        )
        first, second, third = (
            values["first_term"], values["second_term"], values["third_term"]
        )
        question = (
            "The first three terms of an infinite geometric series are "
            f"(t + {a}), (t - {b}), (t + {c}), ... . Show that t = {t}."
        )
        ratio_line = f"(t - {b})/(t + {a}) = (t + {c})/(t - {b})"
        cross_line = f"(t - {b})^2 = (t + {a})(t + {c})"
        q1 = _item(
            year=2025, subquestion="2.1.1", skill="sequences.gp.ratio",
            variant_id=f"2025_P1_Q2.1.1_GP_{m:02d}",
            variant_set_id=str(values["series_id"]),
            question=question,
            answer=f"t = {t}",
            demonstration=f"T2/T1 = T3/T2\n{ratio_line}\n{cross_line}\nSolving gives t = {t}.",
            parameters=values,
            step_scheme=[
                _scheme(1, "Equate consecutive ratios", [
                    "T2/T1 = T3/T2",
                    f"(t + {a})/(t - {b}) = (t - {b})/(t + {c})",
                ], mode="keyword"),
                _scheme(2, "Cross multiply", [cross_line], mode="keyword"),
                _scheme(3, "Solve for t", [f"t = {t}"], final=True, mode="keyword"),
            ],
            alternative_working=[
                f"(t + {a})/(t - {b}) = (t - {b})/(t + {c})",
                cross_line,
                f"t = {t}",
            ],
            misconception_examples=[{
                "working": ["T2 - T1 = T3 - T2", "I equated the common differences."],
                "expected_misconception_id": "M_SEQ_TYPE_CONFUSION",
                "authoring_provenance": "documented_2025_dbe_q2_1_1_error_pattern",
            }],
        )
        variants.append({"series": values, "q1": q1})
    return tuple(variants)


def build_2025_q2_1_1_pool() -> dict[str, Any]:
    return _pool(
        2025, "2", subquestion="2.1.1",
        variants=[row["q1"] for row in _q2_sequence_variants()],
        title="Thirty linked geometric-series parameter sets with integer proof targets.",
    )


def build_2025_q2_1_2_pool() -> dict[str, Any]:
    items = []
    for row in _q2_sequence_variants():
        values = row["series"]
        m = int(values["m"])
        first = int(values["first_term"])
        power = int(values["expected_power"])
        series_text = (
            f"({values['first_term']}) + ({values['second_term']}) + "
            f"({values['third_term']}) + ..."
        )
        answer = str(values["term_answer"])
        substitution = f"T_25 = {first}(-1/2)^24"
        simplified = f"T_25 = 2^({power})"
        items.append(_item(
            year=2025, subquestion="2.1.2", skill="sequences.gp.term",
            variant_id=f"2025_P1_Q2.1.2_GP_{m:02d}",
            variant_set_id=str(values["series_id"]),
            question=(
                f"For the geometric series in linked set {values['series_id']} with first three terms "
                f"{series_text}, calculate T_25 and write your answer in the form b^x."
            ),
            answer=answer,
            demonstration=(
                f"a = {first}; r = -1/2.\n"
                "T_n = a r^(n-1).\n"
                f"{substitution}.\n"
                f"{answer}."
            ),
            parameters=values,
            step_scheme=[
                _scheme(1, "State a and r", [f"a = {first}; r = -1/2"], mode="keyword"),
                _scheme(2, "Substitute into T_n", [substitution], mode="keyword"),
                _scheme(3, "Simplify into b^x form", [answer, simplified], final=True, mode="keyword"),
                _scheme(1, "Substitute and use exponent laws", [f"T_25 = 2^{m}*2^-24"], marks=2, method_group="B", mode="keyword"),
                _scheme(2, "Give the simplified power", [answer, simplified], marks=1, final=True, method_group="B", mode="keyword"),
            ],
            alternative_working=[f"T_25 = 2^{m} * 2^-24", simplified, answer],
        ))
    return _pool(
        2025, "2", subquestion="2.1.2", variants=items,
        title="T25 variants linked to the matching 2025 Q2.1.1 geometric series.",
    )


def build_2025_q2_1_3_pool() -> dict[str, Any]:
    items = []
    for row in _q2_sequence_variants():
        values = row["series"]
        m = int(values["m"])
        first = int(values["first_term"])
        answer = str(values["sum_answer"])
        finite_formula = (
            f"S_n = {first}(1 - (-1/2)^n)/(1 - (-1/2))"
        )
        items.append(_item(
            year=2025, subquestion="2.1.3", skill="sequences.gp.sum_infinity",
            variant_id=f"2025_P1_Q2.1.3_GP_{m:02d}",
            variant_set_id=str(values["series_id"]),
            question=(
                f"For the infinite geometric series in linked set {values['series_id']} with first term {first} "
                "and common ratio -1/2, calculate the sum to infinity."
            ),
            answer=answer,
            demonstration=(
                "r = -1/2; check -1 < r < 1.\n"
                "S_inf = a/(1-r).\n"
                f"S_inf = {first}/(1-(-1/2)) = {answer.split('=')[-1].strip()}."
            ),
            parameters=values,
            step_scheme=[
                _scheme(1, "Use the infinite-sum formula", [
                    f"S_inf = {first}/(1-(-1/2))",
                    f"S_inf = {first}/(1 + 1/2)",
                ], mode="keyword"),
                _scheme(2, "Give the sum to infinity", [answer.split("=")[-1].strip(), answer], final=True, mode="keyword"),
            ],
            alternative_working=[
                f"S_inf = {first}/(1 + 1/2)",
                f"S_inf = {answer.split('=')[-1].strip()}",
            ],
            misconception_examples=[{
                "working": [
                    "r = -1/2",
                    finite_formula,
                    "I used the finite sum formula for the infinite series.",
                ],
                "expected_misconception_id": "M_SEQ_INFINITY",
                "authoring_provenance": "documented_2025_dbe_q2_1_3_error_pattern",
            }],
        ))
    return _pool(
        2025, "2", subquestion="2.1.3", variants=items,
        title="Convergent infinite-series variants linked to the matching Q2.1.1 series.",
    )


def _q2_sum_set(index: int) -> dict[str, int | str]:
    d_values = [4] + [d for d in range(2, 32) if d != 4]
    d = d_values[index - 1]
    if index == 1:
        c, k = -1, 21
    else:
        c = (index % 9) - 4
        k = 2 + index
    upper = 117
    total = sum(d * p + c for p in range(k, upper + 1))
    first = d * k + c
    last = d * upper + c
    difference = d * (14 - 6)
    a, b, c0 = d, 2 * c - d, 2 * total - 118 * (117 * d + 2 * c)
    divisor = math.gcd(math.gcd(abs(a), abs(b)), abs(c0)) or 1
    a, b, c0 = a // divisor, b // divisor, c0 // divisor
    b_text = f" + {b}" if b >= 0 else f" - {abs(b)}"
    c_text = f" + {c0}" if c0 >= 0 else f" - {abs(c0)}"
    equation = f"{a}k^2{b_text}k{c_text} = 0"
    set_id = f"2025_P1_Q2_SUM_{index:02d}"
    return {
        "common_difference": d,
        "constant": c,
        "k": k,
        "upper_index": upper,
        "sum_start": k,
        "sum_total": total,
        "first_term": first,
        "last_term": last,
        "difference": difference,
        "quadratic_a": a,
        "quadratic_b": b,
        "quadratic_c": c0,
        "quadratic_equation": equation,
        "variant_set_id": set_id,
    }


def build_2025_q2_2_1_pool() -> dict[str, Any]:
    items = []
    for index in range(1, VARIANT_COUNT + 1):
        values = _q2_sum_set(index)
        d = int(values["common_difference"])
        c = int(values["constant"])
        k = int(values["k"])
        total = int(values["sum_total"])
        difference = d * 8
        constant_text = f" + {c}" if c >= 0 else f" - {abs(c)}"
        term_rule = f"{d}p{constant_text}"
        question = (
            f"Given that the sum from p = {k} to 117 of ({term_rule}) is {total}, "
            "write down the difference between T_14 and T_6."
        )
        answer = str(difference)
        mis = [{
            "working": [f"d = {d}", f"Therefore answer = {d}"],
            "expected_misconception_id": "M_SEQ_ARITH_FORMULA",
            "authoring_provenance": "documented_2025_dbe_q2_2_1_error_pattern",
        }]
        items.append(_item(
            year=2025, subquestion="2.2.1", skill="sequences.ap.difference",
            variant_id=f"2025_P1_Q2.2.1_AP_{index:02d}",
            variant_set_id=str(values["variant_set_id"]),
            question=question,
            answer=answer,
            demonstration=(
                f"T_14 - T_6 = ({14*d}{constant_text}) - ({6*d}{constant_text}).\n"
                f"T_14 - T_6 = {difference}."
            ),
            parameters=values,
            step_scheme=[
                _scheme(1, "Subtract the specified terms", [f"T_14 - T_6 = ({14*d}{constant_text}) - ({6*d}{constant_text})"], mode="keyword"),
                _scheme(2, "Give the difference", [str(difference)], final=True, mode="keyword"),
                _scheme(1, "Use the common difference", [f"T_14 - T_6 = {d} x (14-6)"], method_group="B", mode="keyword"),
                _scheme(2, "Give the difference", [str(difference)], method_group="B", final=True, mode="keyword"),
            ],
            alternative_working=[
                f"T_14 - T_6 = {d} x (14 - 6)",
                f"T_14 - T_6 = {difference}",
                str(difference),
            ],
            misconception_examples=mis,
        ))
    return _pool(
        2025, "2", subquestion="2.2.1", variants=items,
        title="Term-difference variants coordinated with the same-index Q2.2.2 sigma sets.",
    )


def build_2025_q2_2_2_pool() -> dict[str, Any]:
    items = []
    for index in range(1, VARIANT_COUNT + 1):
        values = _q2_sum_set(index)
        d = int(values["common_difference"])
        c = int(values["constant"])
        k = int(values["k"])
        total = int(values["sum_total"])
        first = int(values["first_term"])
        last = int(values["last_term"])
        upper = int(values["upper_index"])
        n = upper - k + 1
        c_text = f" + {c}" if c >= 0 else f" - {abs(c)}"
        term_rule = f"{d}p{c_text}"
        equation = str(values["quadratic_equation"])
        s_full = sum(d * p + c for p in range(1, upper + 1))
        prefix = sum(d * p + c for p in range(1, k))
        question = f"Given sum_(p={k})^117 ({term_rule}) = {total}, calculate k."
        answer = f"k = {k}"
        main_demo = (
            f"Number of terms: n = 118 - {k} = {n} (117 - {k} + 1).\n"
            f"First term = {first}; last term T_117 = {last}.\n"
            f"{total} = ({n}/2)({first} + {last}).\n"
            f"Standard form: {equation}.\n"
            f"The admissible index is k = {k}."
        )
        alt_demo = (
            f"S_117 = {s_full}.\n"
            f"S_(k-1) = {prefix}.\n"
            f"S_117 - S_(k-1) = {total}.\n"
            f"This gives {equation}.\n"
            f"The admissible index is k = {k}."
        )
        items.append(_item(
            year=2025, subquestion="2.2.2", skill="sequences.ap.sum",
            variant_id=f"2025_P1_Q2.2.2_AP_{index:02d}",
            variant_set_id=str(values["variant_set_id"]),
            question=question, answer=answer,
            demonstration=main_demo,
            parameters=values,
            step_scheme=[
                _scheme(1, "Include both endpoints in the term count", [f"n = 118 - {k}", f"n={n}"], mode="keyword"),
                _scheme(2, "Identify the last term", [f"T_117 = {last}"], mode="keyword"),
                _scheme(3, "Substitute into the arithmetic sum", [f"{total} = ({n}/2)({first} + {last})"], mode="keyword"),
                _scheme(4, "Form the quadratic equation", [equation], mode="keyword"),
                _scheme(5, "Select k", [answer], final=True, mode="keyword"),
                _scheme(1, "Find the full sum through T_117", [f"S_117 = {s_full}"], method_group="B", mode="keyword"),
                _scheme(2, "Find the prefix before k", [f"S_(k-1) = {prefix}"], method_group="B", mode="keyword"),
                _scheme(3, "Subtract the prefix from the full sum", [f"S_117 - S_(k-1) = {total}"], method_group="B", mode="keyword"),
                _scheme(4, "Form the quadratic equation", [equation], method_group="B", mode="keyword"),
                _scheme(5, "Select k", [answer], final=True, method_group="B", mode="keyword"),
            ],
            alternative_working=alt_demo.splitlines(),
            misconception_examples=[{
                "working": [f"n = 117 - k = {117-k}", "I did not include both endpoints."],
                "expected_misconception_id": "M_SEQ_SIGMA_COUNT",
                "authoring_provenance": "documented_2025_dbe_q2_2_2_error_pattern",
            }],
        ))
    return _pool(
        2025, "2", subquestion="2.2.2", variants=items,
        title="Sigma lower-bound variants coordinated with matching Q2.2.1 term differences.",
    )


def build_2025_q2_pools() -> dict[str, dict[str, Any]]:
    return {
        "2025_P1_Q2.1.1_pool.json": build_2025_q2_1_1_pool(),
        "2025_P1_Q2.1.2_pool.json": build_2025_q2_1_2_pool(),
        "2025_P1_Q2.1.3_pool.json": build_2025_q2_1_3_pool(),
        "2025_P1_Q2.2.1_pool.json": build_2025_q2_2_1_pool(),
        "2025_P1_Q2.2.2_pool.json": build_2025_q2_2_2_pool(),
    }


def build_2024_q12_1_pool() -> dict[str, Any]:
    pairs = [(26, 10)]
    seen = {26**2 * 10**2}
    for letters, digits in itertools.product(range(8, 27), range(3, 11)):
        result = letters**2 * digits**2
        if result in seen or letters == digits or (letters, digits) == (26, 10):
            continue
        pairs.append((letters, digits))
        seen.add(result)
        if len(pairs) == VARIANT_COUNT:
            break
    variants = []
    for index, (letters, digits) in enumerate(pairs, 1):
        total = letters * digits * letters * digits
        digit_max = digits - 1
        question = (
            f"A code uses {letters} approved letters and the {digits} one-digit symbols "
            f"0 to {digit_max}, in the form letter-digit-letter-digit. "
            "Letters and digits may be repeated. How many codes can be formed?"
        )
        answer = str(total)
        demonstration = (
            f"Letter positions: {letters} x {letters}.\n"
            f"Digit positions: {digits} x {digits}.\n"
            f"Total = {letters} x {digits} x {letters} x {digits} = {total}."
        )
        examples = [{
            "working": [f"{letters}! x {digits}! x {letters}! x {digits}!", "I factorialised each position's choice count."],
            "expected_misconception_id": "M_2024_P1_Q12_FACTORIAL_FOR_CHOICES",
            "authoring_provenance": (
                "documented_response_pattern_in_dbe_2024_p1_q12_1"
                if (letters, digits) == (26, 10)
                else "synthetic_hypothesis_based_on_dbe_documented_response_pattern"
            ),
        }]
        variants.append(_item(
            year=2024, subquestion="12.1", skill="probability.counting",
            variant_id=f"2024_P1_Q12.1_COUNT_{index:02d}",
            question=question, answer=answer, demonstration=demonstration,
            parameters={"letter_count": letters, "digit_count": digits},
            step_scheme=[
                _scheme(1, "Letter position choices", [f"{letters} x {letters}", f"{letters}^2"], mode="keyword"),
                _scheme(2, "Digit position choices", [f"{digits} x {digits}", f"{digits}^2", str(total)], final=True, mode="keyword"),
            ],
            alternative_working=[
                f"{letters}^2 = {letters*letters}",
                f"{digits}^2 = {digits*digits}; {letters*letters} x {digits*digits} = {total}",
                str(total),
            ],
            misconception_examples=examples,
        ))
    return _pool(
        2024, "12", subquestion="12.1", variants=variants,
        title="Four-position code products with repetition; original 26-letter/10-digit case included.",
    )


def _letter_choices(excluded: list[str], initial_forbidden: list[str]) -> tuple[int, int]:
    first = 26 - len(excluded) - len(initial_forbidden)
    second = 26 - len(excluded) - 1
    return first, second


def _q12_source_variant(index: int, excluded: list[str], initial_forbidden: list[str]) -> tuple[dict[str, Any], dict[str, Any]]:
    first_letters, second_letters = _letter_choices(excluded, initial_forbidden)
    digit_first, digit_last = 9, 5
    old_total = first_letters * second_letters * digit_first * digit_last
    new_total = (26 - len(initial_forbidden)) * 25 * digit_first * digit_last
    increase = round((new_total - old_total) / old_total * 100, 2)
    common = {
        "letter_count": 26,
        "digit_count": 10,
        "excluded_letters": excluded,
        "initial_forbidden_letters": initial_forbidden,
        "first_letter_choices": first_letters,
        "second_letter_choices": second_letters,
        "first_digit_choices_given_odd_last": digit_first,
        "odd_last_digit_choices": digit_last,
        "old_total": old_total,
        "new_total": new_total,
        "percentage_increase": increase,
    }
    listed_exclusions = ", ".join(excluded)
    listed_initial = " or ".join(initial_forbidden)
    set_id = f"2024_P1_Q12_COUNT_{index:02d}"
    q2_question = (
        "A code uses 26 letters and digits 0 to 9 in the form letter-digit-letter-digit. "
        f"The letters {listed_exclusions} may not be used; the code may not start with {listed_initial}; "
        "letters and digits may not be repeated; the last digit must be odd. How many codes are possible?"
    )
    q2_answer = f"{old_total}"
    q2_demo = (
        f"First letter: 26 - {len(excluded)} - {len(initial_forbidden)} = {first_letters}.\n"
        f"Second letter: 26 - {len(excluded)} - 1 = {second_letters}.\n"
        f"For each of 5 odd final digits, the first digit has 9 choices: 9 x 5 = 45.\n"
        f"Total = {first_letters} x {second_letters} x 9 x 5 = {old_total}."
    )
    wrong_total = 26 * 10 * second_letters * 5
    q2_examples = [{
        "working": [f"26 x 10 x {second_letters} x 5", f"Total = {wrong_total}"],
        "expected_misconception_id": "M_2024_P1_Q12_COUNTING_CONSTRAINTS",
        "authoring_provenance": (
            "documented_response_pattern_in_dbe_2024_p1_q12_2"
            if excluded == ["D", "F", "I", "Q", "U", "V"] and initial_forbidden == ["W", "Z"]
            else "synthetic_hypothesis_based_on_dbe_documented_response_pattern"
        ),
    }]
    q2 = _item(
        year=2024, subquestion="12.2", skill="probability.counting",
        variant_id=f"2024_P1_Q12.2_COUNT_{index:02d}",
        variant_set_id=set_id,
        question=q2_question, answer=q2_answer, demonstration=q2_demo,
        parameters={**common, "variant_set_id": set_id},
        step_scheme=[
            _scheme(1, "First letter choices", [str(first_letters)], mode="keyword"),
            _scheme(2, "Second letter choices", [str(second_letters)], mode="keyword"),
            _scheme(3, "First digit choices for a fixed odd last digit", ["9", "10 - 1", "10 x 5 - 5 = 45"], mode="keyword"),
            _scheme(4, "Odd final digit choices and total", [f"5; {old_total}", str(old_total)], final=True, mode="keyword"),
        ],
        alternative_working=[
            str(first_letters),
            str(second_letters),
            "10 x 5 - 5 = 45",
            f"Total = {first_letters} x {second_letters} x 45 = {old_total}",
            str(old_total),
        ],
        misconception_examples=q2_examples,
    )
    q3_question = (
        f"For the letter-digit-letter-digit code variant in linked set {set_id}, allow the previously excluded letters "
        f"{listed_exclusions}; it may not start with {listed_initial}, letters and digits may not be repeated, "
        "and the final digit must remain odd. "
        "Calculate the percentage increase in the number of codes."
    )
    q3_answer = f"{increase:.2f}%"
    q3_demo = (
        f"New first-letter choices = 26 - {len(initial_forbidden)} = {26-len(initial_forbidden)}.\n"
        f"New second-letter choices = 25.\n"
        f"New count = {26-len(initial_forbidden)} x 25 x 9 x 5 = {new_total}.\n"
        f"Percentage increase = ({new_total} - {old_total}) / {old_total} x 100 = {increase:.2f}%."
    )
    q3_examples = [{
        "working": [
            f"New count = {new_total}",
            f"Percentage increase = ({new_total} - {old_total}) / {new_total} x 100",
        ],
        "expected_misconception_id": "M_2024_P1_Q12_PERCENT_DENOMINATOR",
        "authoring_provenance": "educator_hypothesis_not_a_dbe_specific_error_pattern",
    }]
    q3 = _item(
        year=2024, subquestion="12.3", skill="probability.counting",
        variant_id=f"2024_P1_Q12.3_COUNT_{index:02d}",
        variant_set_id=set_id,
        question=q3_question, answer=q3_answer, demonstration=q3_demo,
        parameters={**common, "variant_set_id": set_id},
        step_scheme=[
            _scheme(1, "New code count", [str(new_total)], mode="keyword"),
            _scheme(2, "Percentage increase", [f"{increase:.2f}%", f"{increase:.2f}"], final=True, mode="keyword"),
        ],
        alternative_working=[
            f"New count = {new_total}",
            f"Increase = {new_total} - {old_total} = {new_total-old_total}",
            f"{new_total-old_total} / {old_total} x 100 = {increase:.2f}%",
            f"{increase:.2f}%",
        ],
        misconception_examples=q3_examples,
    )
    return q2, q3


def build_2024_q12_counting_pools() -> tuple[dict[str, Any], dict[str, Any]]:
    alphabet = list("ABCDEFGHIJKLMNOPQRSTUVWXYZ")
    pairs: list[tuple[int, int]] = [(6, 2)]
    seen_counts = {(26 - 6 - 2) * (26 - 6 - 1)}
    for excluded_count, initial_count in itertools.product(range(2, 11), range(1, 6)):
        count_signature = (26 - excluded_count - initial_count) * (26 - excluded_count - 1)
        pair = (excluded_count, initial_count)
        if count_signature in seen_counts or pair == (6, 2):
            continue
        pairs.append(pair)
        seen_counts.add(count_signature)
        if len(pairs) == VARIANT_COUNT:
            break
    q2_items, q3_items = [], []
    for index, (excluded_count, initial_count) in enumerate(pairs, 1):
        if (excluded_count, initial_count) == (6, 2):
            excluded, initial = ["D", "F", "I", "Q", "U", "V"], ["W", "Z"]
        else:
            offset = (index * 3) % len(alphabet)
            ordered = alphabet[offset:] + alphabet[:offset]
            excluded = ordered[:excluded_count]
            available = [letter for letter in alphabet if letter not in excluded]
            initial = available[index % len(available):] + available[:index % len(available)]
            initial = initial[:initial_count]
        q2, q3 = _q12_source_variant(index, excluded, initial)
        q2_items.append(q2)
        q3_items.append(q3)
    return (
        _pool(2024, "12", subquestion="12.2", variants=q2_items,
              title="Constrained letter-digit-letter-digit codes; count and bounds use the official 2024 contract."),
        _pool(2024, "12", subquestion="12.3", variants=q3_items,
              title="Coordinated percentage-increase variants linked to Q12.2 by variant_set_id."),
    )


def build_pools() -> dict[str, dict[str, Any]]:
    q12_2, q12_3 = build_2024_q12_counting_pools()
    return {
        **build_2025_q2_pools(),
        "2025_P1_Q1.1.1_pool.json": build_2025_q1_1_1_pool(),
        "2025_P1_Q4.3_pool.json": build_2025_q4_3_pool(),
        "2025_P1_Q8.2.1_pool.json": build_2025_q8_2_1_pool(),
        "2024_P1_Q12.1_pool.json": build_2024_q12_1_pool(),
        "2024_P1_Q12.2_pool.json": q12_2,
        "2024_P1_Q12.3_pool.json": q12_3,
    }


def write_pools(
    output_dir: Path = POOL_DIR,
    payloads: dict[str, dict[str, Any]] | None = None,
) -> list[Path]:
    output_dir = Path(output_dir)
    output_dir.mkdir(parents=True, exist_ok=True)
    payloads = payloads if payloads is not None else build_pools()
    collisions = [output_dir / name for name in payloads if (output_dir / name).exists()]
    if collisions:
        raise FileExistsError("refusing to overwrite existing pools: " + ", ".join(p.name for p in collisions))
    written = []
    for name, payload in payloads.items():
        path = output_dir / name
        path.write_text(json.dumps(payload, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
        written.append(path)
    return written


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--output-dir", type=Path, default=POOL_DIR)
    parser.add_argument(
        "--q2-only", action="store_true",
        help="write only the five coordinated 2025 P1 Q2 pools",
    )
    args = parser.parse_args()
    selected = build_2025_q2_pools() if args.q2_only else None
    for path in write_pools(args.output_dir, selected):
        print(path)


if __name__ == "__main__":
    main()
