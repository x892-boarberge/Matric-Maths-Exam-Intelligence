from __future__ import annotations

import copy
import json
import re
from fractions import Fraction
from pathlib import Path


ROOT = Path(__file__).resolve().parents[1]
POOL_DIR = ROOT / "data/processed/tutor/variant_pools"


def _pool(subquestion: str) -> dict:
    path = POOL_DIR / f"2025_P1_Q{subquestion}_pool.json"
    return json.loads(path.read_text(encoding="utf-8"))


def _fraction_text(value: Fraction) -> str:
    return str(value)


def _term(value: Fraction, variable: str, first: bool) -> str:
    if value == 0:
        return ""
    sign = "-" if value < 0 else ("" if first else "+")
    magnitude = abs(value)
    if variable:
        coefficient = "" if magnitude == 1 else f"{_fraction_text(magnitude)}*"
        return f"{sign}{coefficient}{variable}"
    return f"{sign}{_fraction_text(magnitude)}"


def _standard_form(parameters: dict) -> str:
    a = Fraction(parameters["parabola_a_numerator"], parameters["parabola_a_denominator"])
    h = Fraction(parameters["vertex_x"])
    k = Fraction(parameters["vertex_y"])
    coefficients = (a, -2 * a * h, a * h * h + k)
    terms = [
        _term(coefficients[0], "x^2", True),
        _term(coefficients[1], "x", not bool(coefficients[0])),
        _term(coefficients[2], "", not bool(coefficients[0] or coefficients[1])),
    ]
    return "f(x)=" + "".join(terms)


def _q531_closed_endpoint(variant: dict) -> bool:
    parameters = variant["parameters"]
    h = parameters["vertical_asymptote_x"]
    d_x = parameters["intersection_x"]
    endpoint = f"{h}<x<={d_x}"
    demo = variant["demonstration"].replace(" ", "")
    alternatives = " ".join(variant["alternative_working"]).replace(" ", "")
    return (
        variant["expected_answer"].replace(" ", "") == endpoint
        and endpoint in demo
        and endpoint in alternatives
        and f"g(x)<=f(x)" in demo
        and f"g(x)=f(x)" in demo
    )


def _q54_expanded_blueprint(variant: dict) -> bool:
    standard = _standard_form(variant["parameters"])
    compact_question = re.sub(r"\s+", "", variant["variant_question"].lower())
    scheme = variant["step_scheme"]
    descriptions = [step["desc"].lower() for step in scheme]
    return (
        variant["expected_answer"] == standard
        and variant["expected"] == standard
        and "derive" in compact_question
        and "expandedstandard-form" in compact_question
        and standard.lower() in compact_question
        and len(scheme) == 3
        and [step["marks"] for step in scheme] == [1, 1, 1]
        and "turning-point form" in descriptions[0]
        and "determine a" in descriptions[1]
        and "expand" in descriptions[2]
        and standard in scheme[2]["forms"]
    )


def _q55_instantiated_equations(variant: dict) -> bool:
    p = variant["parameters"]
    standard = _standard_form(p)
    parabola_zero = f"{standard}=0"
    g_numerator = p["hyperbola_numerator"]
    pole = p["vertical_asymptote_x"]
    asymptote = p["horizontal_asymptote_y"]
    hyperbola_zero = f"{g_numerator}/(x-{pole})+{asymptote}=0"
    t_value = Fraction(p["t_x_numerator"], p["t_x_denominator"])
    t_work = f"x_T={t_value}; T=({t_value};0)"
    scheme = variant["step_scheme"]
    return (
        standard in variant["variant_question"]
        and parabola_zero in variant["demonstration"]
        and hyperbola_zero in variant["demonstration"]
        and parabola_zero in scheme[0]["forms"]
        and hyperbola_zero in scheme[3]["forms"]
        and t_work in scheme[4]["forms"]
        and t_work in variant["demonstration"]
        and "f(x)=0" not in scheme[0]["forms"]
        and "g(x)=0" not in scheme[3]["forms"]
    )


def test_q531_demonstrations_and_guided_work_keep_the_closed_intersection_endpoint():
    variants = _pool("5.3.1")["variants"]
    assert len(variants) == 30
    assert all(_q531_closed_endpoint(variant) for variant in variants)

    negative = copy.deepcopy(variants[0])
    h = negative["parameters"]["vertical_asymptote_x"]
    d_x = negative["parameters"]["intersection_x"]
    negative["demonstration"] = negative["demonstration"].replace(f"{h}<x<={d_x}", f"{h}<x<{d_x}")
    assert not _q531_closed_endpoint(negative)


def test_q54_variants_ask_for_and_mark_the_expanded_standard_form():
    variants = _pool("5.4")["variants"]
    assert len(variants) == 30
    assert all(_q54_expanded_blueprint(variant) for variant in variants)

    negative = copy.deepcopy(variants[0])
    h = negative["parameters"]["vertex_x"]
    k = negative["parameters"]["vertex_y"]
    negative["expected_answer"] = f"f(x)=a(x-{h})^2+{k}"
    negative["expected"] = negative["expected_answer"]
    assert not _q54_expanded_blueprint(negative)

    negative = copy.deepcopy(variants[0])
    negative["step_scheme"][2]["desc"] = "State the vertex form"
    assert not _q54_expanded_blueprint(negative)


def test_q55_blueprints_require_the_instantiated_equations_and_solved_intercept():
    variants = _pool("5.5")["variants"]
    assert len(variants) == 30
    for variant in variants:
        assert _q55_instantiated_equations(variant), variant["variant_id"]

    negative = copy.deepcopy(variants[0])
    negative["step_scheme"][0]["forms"] = ["f(x)=0"]
    assert not _q55_instantiated_equations(negative)

    negative = copy.deepcopy(variants[0])
    negative["step_scheme"][3]["forms"] = ["g(x)=0"]
    assert not _q55_instantiated_equations(negative)

    negative = copy.deepcopy(variants[0])
    negative["step_scheme"][4]["forms"] = ["T is the hyperbola x-intercept"]
    assert not _q55_instantiated_equations(negative)
