"""Source-grounded, independent property checks for S7-H diagram questions.

The expected properties below are derived from the locally stored November
2024/2025 P1 question pages and official memoranda.  This module deliberately
does not import variant pools, the learner grader, or tutor-generated answers.
"""
from __future__ import annotations

from fractions import Fraction
from math import pi
from pathlib import Path
from typing import Any

ROOT = Path(__file__).resolve().parents[2]


def _qids(year: int, question: int, parts: tuple[str, ...]) -> dict[str, tuple[str, ...]]:
    return {f"{year}_P1_Q{question}.{part}": props for part, props in parts}


# Each subquestion is explicitly mapped to the source-backed properties it
# requires.  Pages are the printed page numbers in the official PDFs.
GROUP_SPECS: dict[str, dict[str, Any]] = {
    "2024_Q3": {
        "year": 2024, "paper_page": 4, "memo_pages": {5},
        "items": _qids(2024, 3, (
            ("1", ("nested_circle_radius",)),
            ("2", ("nested_circle_area_series",)),
            ("3", ("diameter_circle_index",)),
        )),
    },
    "2024_Q4": {
        "year": 2024, "paper_page": 4, "memo_pages": {7},
        "items": _qids(2024, 4, (("3", ("exponential_graph",)),)),
    },
    "2024_Q5": {
        "year": 2024, "paper_page": 5, "memo_pages": {8},
        "items": _qids(2024, 5, (
            ("1", ("vertical_asymptote_parameter",)),
            ("2", ("horizontal_asymptote",)),
            ("3", ("hyperbola_intercepts",)),
            ("4", ("hyperbola_sign_region",)),
            ("5", ("domain_range_preserving_reflection",)),
        )),
    },
    "2024_Q6": {
        "year": 2024, "paper_page": 6, "memo_pages": {9},
        "items": _qids(2024, 6, (
            ("1", ("parabola_vertex",)),
            ("2", ("parabola_line_intersections",)),
            ("3", ("vertical_gap_maximum",)),
            ("4", ("tangent_translation",)),
        )),
    },
    "2024_Q9": {
        "year": 2024, "paper_page": 8, "memo_pages": {16},
        "items": _qids(2024, 9, (
            ("1", ("cubic_turning_points_and_decrease",)),
            ("2", ("derivative_intercepts",)),
            ("3", ("cubic_concavity",)),
            ("4", ("three_positive_intersections",)),
        )),
    },
    "2024_Q11": {
        "year": 2024, "paper_page": 9, "memo_pages": {17},
        "items": _qids(2024, 11, (
            ("1", ("venn_regions_and_union",)),
            ("2", ("at_least_two_probability",)),
            ("3", ("independence_test",)),
        )),
    },
    "2025_Q4": {
        "year": 2025, "paper_page": 5, "memo_pages": {8},
        "items": _qids(2025, 4, (
            ("1", ("logarithm_point",)),
            ("2", ("logarithm_intercept",)),
            ("5", ("inverse_exponential_graph",)),
        )),
    },
    "2025_Q5": {
        "year": 2025, "paper_page": 6, "memo_pages": {9, 10},
        "items": _qids(2025, 5, (
            ("1", ("hyperbola_domain",)),
            ("2", ("parabola_range",)),
            ("3.1", ("parabola_hyperbola_inequality",)),
            ("3.2", ("parabola_level_set",)),
            ("4", ("parabola_equation",)),
            ("5", ("intercept_distance",)),
            ("6", ("tangent_at_intersection",)),
        )),
    },
    "2025_Q6": {
        "year": 2025, "paper_page": 7, "memo_pages": {11, 12},
        "items": _qids(2025, 6, (
            ("1", ("line_intercept",)),
            ("2", ("hyperbola_and_line",)),
            ("3", ("translated_symmetry_axis",)),
        )),
    },
    "2025_Q9": {
        "year": 2025, "paper_page": 9, "memo_pages": {16, 17},
        "items": _qids(2025, 9, (
            ("1", ("cubic_turning_point",)),
            ("2", ("cubic_concavity",)),
            ("3", ("product_sign_intervals",)),
            ("4", ("line_cubic_three_intersections",)),
        )),
    },
    "2025_Q10": {
        "year": 2025, "paper_page": 10, "memo_pages": {18},
        "items": _qids(2025, 10, (("1", ("cylinder_geometry_and_volume",)),)),
    },
    "2025_Q11": {
        "year": 2025, "paper_page": 11, "memo_pages": {19},
        "items": {
            "2025_P1_Q11.1.1": ("contingency_table_independence",),
            "2025_P1_Q11.1.2": ("contingency_table_counts",),
        },
    },
}

QUESTION_TO_GROUP = {
    qid: group_id
    for group_id, group in GROUP_SPECS.items()
    for qid in group["items"]
}


def _properties(group_id: str) -> tuple[dict[str, Any], str]:
    """Compute exact properties from source equations, labels, or stated data."""
    if group_id == "2024_Q3":
        radii = [Fraction(6)]
        for _ in range(9):
            radii.append(radii[-1] / 2)
        area_ratio = Fraction(1, 4)
        area_coefficient = Fraction(36) * (1 - area_ratio**10) / (1 - area_ratio)
        diameter = Fraction(3, 128)
        n = next(i for i, radius in enumerate(radii, 1) if 2 * radius == diameter)
        return ({
            "radius_sequence_first_three_cm": [str(x) for x in radii[:3]],
            "radius_limit": "0 as circle number tends to infinity",
            "diagram_relationship": "each inner circle passes through the preceding centre and is internally tangent to its predecessor",
            "radius_ratio": "1/2",
            "third_circle_radius_cm": str(radii[2]),
            "area_ratio": str(area_ratio),
            "first_ten_area_sum_exact": f"{area_coefficient}π cm²",
            "first_ten_area_sum_rounded_cm2": f"{area_coefficient * pi:.2f}",
            "diameter_3_over_128_circle_number": n,
        }, "Internal tangency plus passage through the prior centre gives R-r=r, hence r=R/2; areas therefore have ratio 1/4. The geometric sum and diameter index are evaluated with exact fractions." )
    if group_id == "2024_Q4":
        a = Fraction(2, 3)  # a^2-1=-5/9 and a>0 from the source.
        return ({
            "function": "(2/3)^x - 1", "domain": "R", "range": "(-1, +∞)",
            "x_intercept": "(0, 0)", "y_intercept": "(0, 0)",
            "horizontal_asymptote": "y=-1", "monotonicity": "strictly decreasing",
            "end_behavior": "x→-∞: f→+∞; x→+∞: f→-1 from above",
            "base": str(a),
        }, "The stated point gives a²=4/9; positivity fixes a=2/3. Since 0<a<1 the exponential is decreasing; translating down one gives the intercept and asymptote.")
    if group_id == "2024_Q5":
        # The source gives x=1 as the excluded domain value, centre (1,-2)
        # from y=x-3, and f(0)=1.
        p = -1  # x+p=0 at the stated excluded value x=1
        q = 1 - 3  # symmetry line at x=1 meets the vertical asymptote
        a = p * (1 - q)  # f(0)=a/p+q=1
        return ({
            "function": "-3/(x-1)-2", "p": p, "a": a, "q": q,
            "vertical_asymptote": "x=1", "horizontal_asymptote": "y=-2",
            "domain": "R\\{1}", "range": "R\\{-2}",
            "y_intercept": "(0, 1)", "x_intercept": "(-1/2, 0)",
            "branch_behavior": "x→1-: +∞; x→1+: -∞; both outer ends approach y=-2",
            "nonnegative_region": "[-1/2, 1)",
            "valid_decreasing_reflection": "reflect in y-axis, then translate 2 right",
            "reflected_domain": "R\\{1}", "reflected_range": "R\\{-2}",
        }, "The domain fixes p=-1; intersecting y=x-3 with x=1 gives centre (1,-2), so q=-2. Substituting (0,1) gives a=-3. Solving the numerator and checking signs on both sides of x=1 gives the stated region.")
    if group_id == "2024_Q6":
        f = lambda x: -x*x + 4*x + 5
        g = lambda x: 2*x + 2
        gap = lambda x: f(x) - g(x)
        vertex_x = Fraction(2)
        vertex_y = f(vertex_x)
        tangency_m = Fraction(-16, 8)  # discriminant 16+8m=0
        tangent_x = 1 - tangency_m
        return ({
            "parabola": "-x²+4x+5", "vertex": f"({vertex_x}, {vertex_y})",
            "parabola_domain": "R", "parabola_range": "(-∞,9]",
            "parabola_end_behavior": "f→-∞ as x→±∞",
            "roots": ["-1", "5"], "y_intercept": "(0,5)",
            "line": "2x+2", "line_parabola_intersections": ["(-1,0)", "(3,8)"],
            "vertical_gap": "-x²+2x+3", "f_g_order_region": "(-1,3)",
            "maximum_gap_x": "1", "maximum_gap": str(gap(1)),
            "tangent_translation_m": int(tangency_m),
            "tangency_point": f"({tangent_x}, {g(tangent_x)})",
            "tangent_slope": "2",
        }, "Completing the square gives the vertex; factoring f and f-g gives intercepts and ordering. The gap quadratic has its vertex at x=1. For k=f(x+m), the tangency discriminant is 16+8m, so m=-2 and the slopes agree at x=3.")
    if group_id == "2024_Q9":
        return ({
            "turning_points_from_source_labels": [["1", "9"], ["5/2", "8"]],
            "y_intercept_from_source_label": ["0", "7"],
            "domain": "R", "range_from_source_end_behavior": "R",
            "point_labels": {"A": "(1,9)", "B": "(5/2,8)", "C": "(0,7)"},
            "end_behavior_from_source_arrows": "f→-∞ as x→-∞; f→+∞ as x→+∞",
            "decreasing_interval": "(1, 5/2)",
            "derivative_x_intercepts": ["1", "5/2"],
            "inflection_x_from_turning_point_midpoint": "7/4",
            "concave_up_interval": "(7/4, +∞)",
            "three_positive_intersection_shift": "-9 < k < -8",
        }, "The exact turning-point and y-intercept coordinates are printed on the original graph. A cubic's derivative zeros are its turning-point abscissae; the inflection abscissa is their midpoint. The official memo confirms the concavity and strict shift interval. No polynomial is inferred from the schematic sketch.")
    if group_id == "2024_Q11":
        # Region variables follow the exam's M/T/G set counts.
        mt, mg, tg, t_only = 5, 4, 3, 6
        triple = 16 - t_only - mt - tg
        m_only = 22 - mt - mg - triple
        g_only = 18 - mg - tg - triple
        union = m_only + t_only + g_only + mt + mg + tg + triple
        at_least_two = mt + mg + tg + triple
        p_intersection = Fraction(mt + triple, union)
        product = Fraction(22, union) * Fraction(16, union)
        return ({
            "set_labels": ["M", "T", "G"],
            "venn_regions": {"M_only": m_only, "T_only": t_only, "G_only": g_only,
                            "MT_only": mt, "MG_only": mg, "TG_only": tg, "MTG": triple},
            "union_total": union, "set_totals": {"M": 22, "T": 16, "G": 18},
            "at_least_two_probability": str(Fraction(at_least_two, union)),
            "P_M_intersection_T": str(p_intersection), "P_M_times_P_T": str(product),
            "independent": p_intersection == product,
        }, "Subtract the stated pair-only and T-only regions from the set totals to obtain the triple intersection and remaining single-set regions. The union and probability comparisons are exact integer/fraction calculations, matching the official memorandum's Venn values.")
    if group_id == "2025_Q4":
        return ({
            "function": "log_(1/3)(x)", "point": "(3,-1)", "x_intercept": "(1,0)",
            "original_domain": "(0,+∞)", "original_range": "R",
            "inverse": "(1/3)^x", "inverse_domain": "R", "inverse_range": "(0,+∞)",
            "inverse_x_intercept": "none", "inverse_y_intercept": "(0,1)",
            "inverse_asymptote": "y=0", "reflected_point": "(-1,3)",
            "inverse_monotonicity": "strictly decreasing",
            "inverse_end_behavior": "x→-∞: y→+∞; x→+∞: y→0+",
        }, "Evaluating log base 1/3 at x=3 gives -1. Inverting swaps x and y, producing (1/3)^x; its positivity and decreasing base establish domain, range, intercept, asymptote, and reflected point.")
    if group_id == "2025_Q5":
        a = Fraction(6-8, (5-3)**2)  # vertex P(3,8), and D(5,6)
        f = lambda x: a*(x-3)**2 + 8
        g = lambda x: -4/(x-3) + 8
        # f-g has its only finite intersection at x=5; x=3 is excluded by g.
        tangent_x = 5
        tangent_y = f(tangent_x)
        return ({
            "g_function": "-4/(x-3)+8", "g_domain": "R\\{3}",
            "g_range": "R\\{8}", "g_asymptotes": ["x=3", "y=8"],
            "parabola": "-1/2(x-3)²+8", "vertex": "(3,8)",
            "point_labels": {"P": "(3,8)", "D": "(5,6)"},
            "parabola_domain": "R", "parabola_end_behavior": "f→-∞ as x→±∞",
            "parabola_range": "(-∞,8]", "parabola_x_intercepts": ["-1", "7"],
            "hyperbola_branch_behavior": "x→3-: +∞; x→3+: -∞; horizontal asymptote y=8",
            "D": "(5,6)", "g_x_intercept_T": "(7/2,0)",
            "g_le_f_region": "(3,5]", "f_less_than_6_region": "(-∞,1)∪(5,+∞)",
            "M_x_intercept": "-1", "MT_length": "9/2",
            "tangent_at_D": "y=-2x+16", "tangent_point": f"({tangent_x},{tangent_y})",
            "tangent_slope": "-2",
        }, "The asymptotes locate the parabola vertex. Substituting D(5,6) gives its exact quadratic; its roots, range and inequalities follow algebraically. The hyperbola intercept is solved from g=0; the tangent follows f'(x)=3-x at D.")
    if group_id == "2025_Q6":
        # From c=p, q=1+c, a=-p and a/(p+3)=2.
        p = Fraction(-6, 3)
        a = -p
        c = p
        q = 1 + c
        f = lambda x: a/(x+p)+q
        g = lambda x: x-2
        return ({
            "solved_parameters": {"a": str(a), "p": str(p), "q": str(q), "c": str(c)},
            "f_function": "2/(x-2)-1", "f_domain": "R\\{2}",
            "f_range": "R\\{-1}", "f_asymptotes": ["x=2", "y=-1"],
            "f_branch_behavior": "x→2-: -∞; x→2+: +∞; horizontal asymptote y=-1",
            "g_function": "x+c", "g_x_intercept_in_terms_of_p": "(-p,0)",
            "g_x_intercept_after_solving_parameters": "(2,0)",
            "f_g_intersections": ["(0,-2)", "(3,1)"],
            "translated_symmetry_axis": "y=x-3",
            "axis_intersections": ["(2-√2,-1-√2)", "(2+√2,-1+√2)"],
        }, "Solving the source's two intersection conditions gives f=2/(x-2)-1 and g=x-2. The translated slope-one axis is y=x-3; intersecting it with f gives (x-2)²=2.")
    if group_id == "2025_Q9":
        f = lambda x: x**3 - 8*x**2 + 5*x + 14
        d = lambda x: 3*x**2 - 16*x + 5
        d2 = lambda x: 6*x - 16
        max_x, min_x = Fraction(1, 3), Fraction(5)
        roots = [-1, 2, 7]
        shift_poly = lambda x: f(x) + 11*x
        crit = [Fraction(4, 3), Fraction(4)]
        levels = [shift_poly(x) for x in crit]
        return ({
            "function": "x³-8x²+5x+14", "x_intercepts": [str(x) for x in roots],
            "y_intercept": "(0,14)", "domain": "R", "range": "R",
            "point_labels": {"A": "(-1,0)", "B": "(2,0)", "C": "(7,0)", "D": "local maximum", "E": "local minimum"},
            "turning_points": [f"({max_x},{Fraction(400,27)})", f"({min_x},{f(min_x)})"],
            "concave_down_interval": "(-∞,8/3)",
            "f_times_second_derivative_negative": "(-1,2)∪(8/3,7)",
            "three_line_intersections_t_interval": f"({levels[1]},{levels[0]})",
            "line_intersection_critical_x": [str(x) for x in crit],
            "second_derivative_zero": str(Fraction(8, 3)),
            "derivative_at_turning_points": [str(d(max_x)), str(d(min_x))],
            "second_derivative_sample_signs": ["negative for x<8/3", "positive for x>8/3"],
        }, "Factor the source cubic for its roots, differentiate exactly for turning and inflection points, and use sign intervals for f·f''. For y=-11x+t, solve f+11x=t; the critical levels at x=4 and 4/3 give strict three-intersection bounds.")
    if group_id == "2025_Q10":
        # The rectangle perimeter is 50, so x+h=25; x>h and h>0.
        x_lower = Fraction(25, 2)
        critical_x = Fraction(50, 3)  # V' numerator is x(50-3x)
        h_at_critical = 25 - critical_x
        return ({
            "rectangle_relation": "x+h=25", "dimension_constraint": "25/2 < x < 25",
            "diagram_dimensions": {"rectangle_width": "x", "rectangle_height": "h", "cylinder_height": "h", "rolled_width": "circumference x", "ends": "open"},
            "cylinder_height": "25-x", "circumference": "x",
            "radius": "x/(2π)", "volume": "x²(25-x)/(4π)",
            "volume_derivative_zero_inside_domain": str(x_lower < critical_x < 25),
            "maximizing_x": str(critical_x), "height_at_maximum": str(h_at_critical),
        }, "Use the stated rectangle perimeter and x>h to obtain the open feasible interval. Rolling length x into circumference gives r=x/(2π); differentiating the volume confirms x=50/3 lies inside the feasible interval and is the maximum.")
    if group_id == "2025_Q11":
        male_total = 36 + 54
        female_total = 210 - male_total
        total_juice = Fraction(36, 210) * Fraction(210 * 210, male_total)
        assert total_juice.denominator == 1
        total_juice = int(total_juice)
        total_energy = 210 - total_juice
        female_juice = total_juice - 36
        female_energy = total_energy - 54
        return ({
            "grand_total": 210, "male_total": male_total, "female_total": female_total,
            "table_labels": {"rows": ["Female", "Male", "Total"], "columns": ["Juice", "Energy drinks", "Total"]},
            "juice_total": total_juice, "energy_total": total_energy,
            "female_juice": female_juice, "female_energy": female_energy,
            "memo_probability_female_energy_from_all_learners": str(Fraction(female_energy,210)),
            "conditional_probability_energy_given_female": str(Fraction(female_energy,female_total)),
            "independence_identity": "P(M∩J)=P(M)P(J)",
        }, "Apply the stated independence equation to the two-way table and conserve row/column totals. The table counts are exact. The wording of Q11.1.2 can be read conditionally, while the official memo uses 72/210; that denominator ambiguity is disclosed rather than resolved by this property check.")
    raise KeyError(group_id)


def evaluate_graph_property_question(question_id: str, ledger_row: dict[str, Any]) -> dict[str, Any]:
    """Return source-checked independent properties for one exact subquestion."""
    group_id = QUESTION_TO_GROUP.get(question_id)
    if group_id is None:
        declared = (ledger_row.get("diagram") or {}).get("declared_status")
        return {
            "question_id": question_id,
            "independent_property_validation": "NOT_VERIFIED" if declared in {"required", "partial"} else "NOT_REQUIRED",
            "source_evidence": None,
            "focused_properties": [],
            "question_context_properties": {},
            "derivation": None,
            "independence_basis": None,
        }
    group = GROUP_SPECS[group_id]
    manual = (ledger_row.get("original_content") or {}).get("manual_review") or {}
    image_path = str(manual.get("exam_image") or "")
    memo_pages = set(manual.get("memo_pages") or ([manual.get("memo_page")] if manual.get("memo_page") else []))
    year = group["year"]
    paper_path = f"data/raw/exams/{year}_nov_p1_exam_maths.pdf"
    memo_path = f"data/raw/memos/{year}_nov_p1_memo_maths.pdf"
    source_ok = bool(
        manual.get("paper_page") == group["paper_page"]
        and memo_pages
        and memo_pages.issubset(group["memo_pages"])
        and image_path
        and Path(image_path).name == f"{year}_P1_p{group['paper_page']:02d}.png"
        and (ROOT / image_path).is_file()
        and (ROOT / paper_path).is_file()
        and (ROOT / memo_path).is_file()
    )
    properties, derivation = _properties(group_id)
    focused = GROUP_SPECS[group_id]["items"][question_id]
    return {
        "question_id": question_id,
        "independent_property_validation": "PASS" if source_ok else "NOT_VERIFIED",
        "source_evidence": {
            "original_exam_pdf": paper_path,
            "printed_exam_page": group["paper_page"],
            "reviewed_exam_page_image": image_path,
            "official_memo_pdf": memo_path,
            "official_memo_pages": sorted(group["memo_pages"]),
            "ledger_memo_rows": manual.get("memo_rows", []),
            "source_files_present": source_ok,
        },
        "focused_properties": list(focused),
        "independently_derived_properties": properties,
        "question_context_properties": properties,
        "derivation": derivation,
        "independence_basis": "hand-derived from original question conditions and official memo; no tutor output or variant pool used",
        "notes": (
            ["Educator review required for 2025_P1_Q11.1.2: the wording supports a conditional 72/120 reading, while the official memo gives the joint probability 72/210. No answer or marking rubric is changed by this note."]
            if question_id == "2025_P1_Q11.1.2" else []
        ),
    }


def graph_property_question_ids() -> set[str]:
    return set(QUESTION_TO_GROUP)

