from __future__ import annotations

import json
import hashlib
import re
from fractions import Fraction
from pathlib import Path

from src.tutor.template_jitter import jitter_template
from src.tutor.step_grader import grade_steps_inline


ROOT = Path(__file__).resolve().parents[1]
TEMPLATE_PATH = ROOT / "data/processed/tutor/question_templates/template_2025_P1_Q2.json"
P21_PATH = ROOT / "data/processed/tutor/variant_pools/2025_P1_Q2.2.1_pool.json"
P22_PATH = ROOT / "data/processed/tutor/variant_pools/2025_P1_Q2.2.2_pool.json"


def _read(path: Path) -> dict:
    return json.loads(path.read_text(encoding="utf-8"))


def _method_marks(variant: dict) -> dict[str, int]:
    totals: dict[str, int] = {}
    for step in variant["step_scheme"]:
        group = step["method_group"]
        totals[group] = totals.get(group, 0) + step["marks"]
    return totals


def test_2025_p1_q2_template_contains_all_official_parts_without_false_dependencies():
    template = _read(TEMPLATE_PATH)
    parts = {part["n"]: part for part in template["subquestions"]}
    assert set(parts) == {"2.1.1", "2.1.2", "2.1.3", "2.2.1", "2.2.2"}
    assert sum(part["marks"] for part in parts.values()) == 15
    assert {part["n"]: part["marks"] for part in parts.values()} == {
        "2.1.1": 3,
        "2.1.2": 3,
        "2.1.3": 2,
        "2.2.1": 2,
        "2.2.2": 5,
    }
    assert {part["n"]: part["skill_id"] for part in parts.values()} == {
        "2.1.1": "sequences.gp.ratio",
        "2.1.2": "sequences.gp.term",
        "2.1.3": "sequences.gp.sum_infinity",
        "2.2.1": "sequences.ap.difference",
        "2.2.2": "sequences.ap.sum",
    }
    assert parts["2.1.2"]["given_from"] == ["2.1.1"]
    assert parts["2.1.3"]["given_from"] == ["2.1.1"]
    for sub in ("2.2.1", "2.2.2"):
        assert "given_from" not in parts[sub]
        assert "requires_skills" not in parts[sub]
        assert not re.search(r"p\s*=\s*\{?\d", parts[sub]["prompt_template"])
        assert "p=k" in parts[sub]["prompt_template"].replace(" ", "")
    assert "{k_ans}" not in parts["2.2.2"]["prompt_template"]

    generated = jitter_template(template, seed=20251205)
    assert generated["total_marks"] == 15
    assert [part["n"] for part in generated["subquestions"]] == [
        "2.1.1", "2.1.2", "2.1.3", "2.2.1", "2.2.2"
    ]
    assert generated["subquestions"][3]["expected"] == "T_14 - T_6 = 32"
    assert generated["subquestions"][4]["expected"] == "k = 21"
    assert "p=k" in generated["subquestions"][4]["prompt"].replace(" ", "")
    assert "p=21" not in generated["subquestions"][4]["prompt"].replace(" ", "")


def test_2025_p1_q2_ap_pools_keep_the_sigma_lower_bound_symbolic_and_paired():
    p21, p22 = _read(P21_PATH), _read(P22_PATH)
    assert len(p21["variants"]) == len(p22["variants"]) == 30
    q21_by_set = {variant["variant_set_id"]: variant for variant in p21["variants"]}
    q22_by_set = {variant["variant_set_id"]: variant for variant in p22["variants"]}
    assert set(q21_by_set) == set(q22_by_set)

    for set_id, q22 in q22_by_set.items():
        q21 = q21_by_set[set_id]
        for variant in (q21, q22):
            assert re.search(r"p\s*=\s*k\b", variant["variant_question"])
            assert not re.search(r"p\s*=\s*\d+", variant["variant_question"])
            assert variant["parameters"]["k"] == variant["parameters"]["sum_start"]
            assert variant["parameters"]["sum_total"] == q22["parameters"]["sum_total"]
        assert q21["skill_id"] == "sequences.ap.difference"
        assert q22["skill_id"] == "sequences.ap.sum"
        assert q21["parameters"]["common_difference"] == q22["parameters"]["common_difference"]
        assert q21["parameters"]["constant"] == q22["parameters"]["constant"]
        assert q21["expected_answer"] == str(8 * q22["parameters"]["common_difference"])
        assert _method_marks(q21) == {"A": 2, "B": 2}
        assert grade_steps_inline(q21["step_scheme"], q21["demonstration"].splitlines())["awarded_marks"] == 2
        assert grade_steps_inline(q21["step_scheme"], q21["alternative_working"])["awarded_marks"] == 2


def test_2025_p1_q2_sigma_variants_are_correct_and_prefix_route_uses_method_c():
    pool = _read(P22_PATH)
    memo_path = ROOT / pool["source"]["memo_document"]
    assert pool["source"]["memo_printed_page"] == 6
    assert memo_path.is_file()
    assert hashlib.sha256(memo_path.read_bytes()).hexdigest().upper() == pool["source"]["memo_sha256"]
    assert {variant["variant_id"] for variant in pool["variants"] if variant["variant_id"].endswith(("_02", "_04", "_13", "_22"))} == {
        "2025_P1_Q2.2.2_AP_02",
        "2025_P1_Q2.2.2_AP_04",
        "2025_P1_Q2.2.2_AP_13",
        "2025_P1_Q2.2.2_AP_22",
    }

    for variant in pool["variants"]:
        params = variant["parameters"]
        m, c = params["common_difference"], params["constant"]
        k, upper = params["k"], params["upper_index"]
        n = upper - k + 1
        first, last, total = m * k + c, m * upper + c, params["sum_total"]
        assert n * (first + last) // 2 == total
        assert params["first_term"] == first
        assert params["last_term"] == last
        assert params["difference"] == 8 * m
        assert variant["expected_answer"] == f"k = {k}"
        assert n * (2 * first + (n - 1) * m) // 2 == total
        qa, qb, qc = (
            params["quadratic_a"],
            params["quadratic_b"],
            params["quadratic_c"],
        )
        assert qa * k**2 + qb * k + qc == 0
        scale = m // qa
        assert m % qa == 0
        assert (qa * scale, qb * scale, qc * scale) == (
            m,
            2 * c - m,
            2 * total - 13806 * m - 236 * c,
        )

        # The lower root implied by the same sum must not create another
        # integer index; source notation does not state a positive-k domain.
        other_root = Fraction(m - 2 * c, m) - k
        assert other_root.denominator != 1, (variant["variant_id"], other_root)

        s117 = 117 * (2 * (m + c) + 116 * m) // 2
        prefix_n = k - 1
        prefix = prefix_n * (2 * (m + c) + (prefix_n - 1) * m) // 2
        assert s117 - prefix == total
        alternative_lines = [line.rstrip(".") for line in variant["alternative_working"]]
        assert f"S_117 = {s117}" in alternative_lines
        c2_line = f"S_(k-1) = {s117} - {total} = {prefix}"
        assert c2_line in alternative_lines
        prefix_formula = f"{prefix} = (k-1)/2[2({m + c})+{m}(k-2)]"
        assert prefix_formula in alternative_lines

        assert _method_marks(variant) == {"A": 5, "B": 5, "C": 5}
        assert grade_steps_inline(variant["step_scheme"], variant["demonstration"].splitlines())["awarded_marks"] == 5
        assert grade_steps_inline(variant["step_scheme"], variant["alternative_working"])["awarded_marks"] == 5

        term_k = f"{m}k + {c}" if c >= 0 else f"{m}k - {abs(c)}"
        method_b_formula = f"{total} = (118-k)/2[2({term_k})+(118-k-1){m}]"
        method_b_substitution = f"Substitute a = {term_k}, d = {m}: {method_b_formula}"
        simplified_constant = 117 * m + 2 * c
        simplified_inside = (
            f"{m}k + {simplified_constant}"
            if simplified_constant > 0
            else f"{m}k - {abs(simplified_constant)}"
            if simplified_constant < 0
            else f"{m}k"
        )
        method_b_simplified = f"Simplify: {total} = (118-k)/2[{simplified_inside}]"
        method_b = variant["additional_alternative_working"]
        assert f"Number of terms: n = 118-k = {n}." in method_b
        assert method_b[1] == method_b_substitution
        assert method_b[2] == method_b_simplified
        assert f"Standard form: {params['quadratic_equation']}." in method_b
        assert f"The admissible index is k = {k}." in method_b
        b_scheme = [step for step in variant["step_scheme"] if step["method_group"] == "B"]
        assert [step["marks"] for step in b_scheme] == [1, 1, 1, 1, 1]
        assert b_scheme[1]["forms"] == [method_b_substitution]
        assert b_scheme[2]["forms"] == [method_b_simplified]
        assert grade_steps_inline(b_scheme, method_b)["awarded_marks"] == 5
        without_simplification = method_b[:2] + method_b[3:]
        assert grade_steps_inline(b_scheme, without_simplification)["awarded_marks"] < 5
        assert grade_steps_inline(b_scheme, [f"k = {k}"])["awarded_marks"] == 1

        c_scheme = [step for step in variant["step_scheme"] if step["method_group"] == "C"]
        c2 = next(step for step in c_scheme if step["index"] == 2)
        assert c2["desc"] == "Subtract the required total"
        assert c2["forms"] == [c2_line, f"{s117} - {total} = {prefix}"]
        bare_prefix = grade_steps_inline(c_scheme, [f"S_(k-1) = {prefix}"])
        bare_c2 = next(step for step in bare_prefix["steps"] if step["desc"] == c2["desc"])
        assert bare_c2["matched"] is False
        evaluated_prefix = grade_steps_inline(c_scheme, [c2_line])
        evaluated_c2 = next(step for step in evaluated_prefix["steps"] if step["desc"] == c2["desc"])
        assert evaluated_c2["matched"] is True
        c3 = next(step for step in c_scheme if step["index"] == 3)
        assert c3["desc"] == "Substitute the prefix-sum formula"
        assert c3["forms"] == [prefix_formula]
        restatement_only = list(variant["alternative_working"])
        restatement_only[2] = f"S_117 - S_(k-1) = {total}"
        assert grade_steps_inline(c_scheme, restatement_only)["awarded_marks"] < 5

    reparameterized = {
        "2025_P1_Q2.2.2_AP_02": (3, 1, 4, 20805, Fraction(-11, 3)),
        "2025_P1_Q2.2.2_AP_04": (5, 1, 6, 34552, Fraction(-27, 5)),
        "2025_P1_Q2.2.2_AP_13": (14, 1, 15, 95275, Fraction(-99, 7)),
        "2025_P1_Q2.2.2_AP_22": (23, 1, 24, 152515, Fraction(-531, 23)),
    }
    by_id = {variant["variant_id"]: variant for variant in pool["variants"]}
    for variant_id, expected in reparameterized.items():
        variant = by_id[variant_id]
        params = variant["parameters"]
        assert (
            params["common_difference"],
            params["constant"],
            params["k"],
            params["sum_total"],
            -Fraction(params["quadratic_b"] + params["quadratic_a"] * params["k"], params["quadratic_a"]),
        ) == expected
