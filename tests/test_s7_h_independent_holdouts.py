from __future__ import annotations

import json
from fractions import Fraction

from src.tutor import s7_h_holdouts
from src.tutor.s7_h_graph_checks import (
    GROUP_SPECS,
    _properties,
    evaluate_graph_property_question,
    graph_property_question_ids,
)
from src.tutor.diagnosis import diagnose
from src.tutor.question_loader import load_year_questions
from src.tutor.step_grader import grade_steps, load_steps
from src.tutor.variant_pool_identity import load_verified_pool
from src.tutor.whole_paper_quality_gate import _objective_smoke_cases


def test_hand_authored_original_question_error_cases_cover_exact_98_ids():
    ledger = json.loads(s7_h_holdouts.LEDGER_PATH.read_text(encoding="utf-8"))
    expected = set(ledger["subquestions"])
    cases = _objective_smoke_cases()
    actual = {qid for _year, qid, _working, _mid in cases}
    assert actual == expected
    assert len(cases) >= 98
    assert all("_P1_Q" in qid and working and mid for _year, qid, working, mid in cases)


def test_only_hash_bound_validated_exact_year_pools_route_and_known_blocks_fail_closed():
    pool_dir = s7_h_holdouts.ROOT / "data" / "processed" / "tutor" / "variant_pools"
    seen = set()
    unavailable = set()
    total = 0
    blocked_ids = {"2025_P1_Q2.2.1", "2025_P1_Q2.2.2"}
    for year in (2024, 2025):
        for problem in load_year_questions(year, paper="P1"):
            pool = load_verified_pool(pool_dir, problem)
            if problem.problem_id in blocked_ids:
                assert pool == [], problem.problem_id
                unavailable.add(problem.problem_id)
                continue
            expected_pool_size = 10 if problem.problem_id == "2025_P1_Q1.1.1" else 30
            assert len(pool) == expected_pool_size, problem.problem_id
            seen.add(problem.problem_id)
            total += len(pool)
    assert unavailable == blocked_ids
    assert len(seen) == 96
    assert total == 2860


def test_original_question_memo_holdouts_check_every_question_without_variant_pools():
    ledger = json.loads(s7_h_holdouts.LEDGER_PATH.read_text(encoding="utf-8"))
    for year in (2024, 2025):
        result = s7_h_holdouts._run_reference_holdouts(year, ledger)
        expected = {
            qid for qid in ledger["subquestions"]
            if qid.startswith(f"{year}_P1_")
        }
        assert set(result["questions"]) == expected
        assert result["question_count"] == 49
        assert result["questions_with_source_reference"] == 49
        assert result["method_groups_tested"] == result["method_groups_passed"], [
            (qid, method) for qid, row in result["questions"].items()
            for method in row["marking_cases"]["methods"] if method["status"] != "PASS"
        ]
        expected_partial = {2024: (44, 3, 2), 2025: (42, 6, 1)}[year]
        assert result["partial_working_questions_passed"] == expected_partial[0]
        assert result["partial_working_not_applicable"] == expected_partial[1]
        assert result["partial_working_not_verified"] == expected_partial[2]
        assert result["questions_with_independent_alternative_method"] == sum(
            row["marking_cases"]["alternative_valid_method_status"] == "PASS"
            for row in result["questions"].values()
        )
        assert all(
            row["marking_cases"]["partial_working"]["status"] in {"PASS", "NOT_APPLICABLE", "NOT_VERIFIED"}
            for row in result["questions"].values()
        )
        assert all(
            error["error_marking_status"] == "PASS"
            for row in result["questions"].values()
            for error in row["diagnosis_cases"]["visible_error_fixtures"]
        )
        for row in result["questions"].values():
            if row["graph_properties"]["diagram_status"] in {"required", "partial"}:
                assert row["graph_properties"]["independent_property_validation"] == "PASS"
                assert row["graph_properties"]["source_evidence"]["source_files_present"]
                assert row["graph_properties"]["independence_basis"].startswith("hand-derived")
                assert row["graph_properties"]["independently_derived_properties"]
        assert all(not row["test_independence"]["variant_pool_read"] for row in result["questions"].values())


def test_graph_property_contract_matches_exact_40_ledger_ids_and_original_sources():
    ledger = json.loads(s7_h_holdouts.LEDGER_PATH.read_text(encoding="utf-8"))
    required = {
        qid for qid, row in ledger["subquestions"].items()
        if row.get("diagram", {}).get("declared_status") in {"required", "partial"}
    }
    assert len(required) == 40
    assert graph_property_question_ids() == required
    assert all("variant_pool" not in str(GROUP_SPECS[group]) for group in GROUP_SPECS)
    for qid in sorted(required):
        evidence = evaluate_graph_property_question(qid, ledger["subquestions"][qid])
        assert evidence["independent_property_validation"] == "PASS", qid
        source = evidence["source_evidence"]
        assert (s7_h_holdouts.ROOT / source["original_exam_pdf"]).is_file(), qid
        assert (s7_h_holdouts.ROOT / source["official_memo_pdf"]).is_file(), qid
        assert (s7_h_holdouts.ROOT / source["reviewed_exam_page_image"]).is_file(), qid
        assert source["printed_exam_page"] == ledger["subquestions"][qid]["original_content"]["manual_review"]["paper_page"]
        assert source["ledger_memo_rows"]
        assert evidence["focused_properties"]
        assert evidence["derivation"]


def test_2024_nested_circle_geometry_and_series_are_independently_exact():
    circles, _ = _properties("2024_Q3")
    radii = [Fraction(6, 2**n) for n in range(10)]
    area_coefficient = sum(r*r for r in radii)
    assert circles["radius_sequence_first_three_cm"] == ["6", "3", "3/2"]
    assert "internally tangent" in circles["diagram_relationship"]
    assert Fraction(circles["third_circle_radius_cm"]) == Fraction(3, 2)
    assert Fraction(circles["area_ratio"]) == Fraction(1, 4)
    assert Fraction(circles["first_ten_area_sum_exact"].split("π")[0]) == area_coefficient
    assert circles["diameter_3_over_128_circle_number"] == 10
    assert round(float(area_coefficient) * 3.141592653589793, 2) == 150.80


def test_2024_q3_1_official_two_methods_and_partial_marks_are_exercised():
    direct = grade_steps("2024_P1_Q3.1", ["r2=6/2=3", "r3=3/2=1.5"])
    direct_partial = grade_steps("2024_P1_Q3.1", ["r2=6/2=3"])
    general = grade_steps("2024_P1_Q3.1", ["r3=6(1/2)^2", "r3=1.5"])
    general_partial = grade_steps("2024_P1_Q3.1", ["r3=6(1/2)^2"])
    assert (direct["awarded_marks"], direct["total_marks"]) == (2, 2)
    assert (direct_partial["awarded_marks"], direct_partial["total_marks"]) == (1, 2)
    assert (general["awarded_marks"], general["total_marks"]) == (2, 2)
    assert (general_partial["awarded_marks"], general_partial["total_marks"]) == (1, 2)


def test_2024_q11_1_official_venn_mark_groups_support_partial_credit():
    full = grade_steps("2024_P1_Q11.1", [
        "MTG=2", "MT=5; MG=4; TG=3", "M only=11; T only=6; G only=9",
    ])
    central_only = grade_steps("2024_P1_Q11.1", ["MTG=2"])
    central_and_pairs = grade_steps("2024_P1_Q11.1", ["MTG=2", "MT=5; MG=4; TG=3"])
    assert (full["awarded_marks"], full["total_marks"]) == (3, 3)
    assert (central_only["awarded_marks"], central_only["total_marks"]) == (1, 3)
    assert (central_and_pairs["awarded_marks"], central_and_pairs["total_marks"]) == (2, 3)


def test_2024_official_or_transformations_and_max_gap_method_are_distinct():
    x_axis_reflection = grade_steps("2024_P1_Q5.5", ["reflection in x-axis", "translation 4 units down"])
    derivative_max = grade_steps("2024_P1_Q6.3", [
        "EH=-x^2+4x+5-(2x+2)", "EH=-x^2+2x+3", "x=1", "EH_max=4",
    ])
    vertex_max = grade_steps("2024_P1_Q6.3", [
        "EH=-x^2+4x+5-(2x+2)", "EH=-x^2+2x+3", "x=-b/(2a)=1", "EH_max=4",
    ])
    assert (x_axis_reflection["awarded_marks"], x_axis_reflection["total_marks"]) == (2, 2)
    assert (derivative_max["awarded_marks"], derivative_max["total_marks"]) == (4, 4)
    assert (vertex_max["awarded_marks"], vertex_max["total_marks"]) == (4, 4)


def test_official_or_methods_for_geometric_index_vertex_and_concavity_are_separately_marked():
    cases = {
        "2024_P1_Q3.3": [
            ["3/256", "3/256=6(1/2)^(n-1)", "1/512=(1/2)^(n-1)", "n=10"],
            ["3/256", "3/256=6(1/2)^(n-1)", "n-1=log_(1/2)(1/512)", "n=10"],
        ],
        "2024_P1_Q6.1": [
            ["x=-4/(2(-1))", "x=2", "B(2;9)"],
            ["f'(x)=-2x+4=0", "x=2", "B(2;9)"],
        ],
        "2025_P1_Q3.3": [
            ["n=-38/(2(-1))", "n=19", "T19=360"],
            ["T_n'=-2n+38=0", "n=19", "T19=360"],
        ],
        "2025_P1_Q9.2": [
            ["f''(x)=6x-16", "f''(x)<0", "x<8/3"],
            ["x=(1/3+5)/2=8/3", "f''(x)<0", "x<8/3"],
        ],
    }
    for question_id, methods in cases.items():
        assert len(methods) == 2
        for working in methods:
            marked = grade_steps(question_id, working)
            assert marked["awarded_marks"] == marked["total_marks"] > 0, (question_id, working, marked)


def test_2024_exponential_and_hyperbola_features_match_source_equations():
    exp, _ = _properties("2024_Q4")
    assert exp["base"] == "2/3"
    assert exp["domain"] == "R" and exp["range"] == "(-1, +∞)"
    assert exp["x_intercept"] == exp["y_intercept"] == "(0, 0)"
    assert exp["horizontal_asymptote"] == "y=-1" and exp["monotonicity"] == "strictly decreasing"
    assert exp["end_behavior"] == "x→-∞: f→+∞; x→+∞: f→-1 from above"

    hyp, _ = _properties("2024_Q5")
    assert hyp["function"] == "-3/(x-1)-2"
    assert hyp["vertical_asymptote"] == "x=1" and hyp["horizontal_asymptote"] == "y=-2"
    assert hyp["domain"] == "R\\{1}" and hyp["range"] == "R\\{-2}"
    assert hyp["y_intercept"] == "(0, 1)" and hyp["x_intercept"] == "(-1/2, 0)"
    assert hyp["nonnegative_region"] == "[-1/2, 1)"
    for x in (Fraction(-1), Fraction(0), Fraction(1, 2), Fraction(2)):
        value = -Fraction(3, 1)/(x-1)-2
        expected = x >= Fraction(-1, 2) and x < 1
        assert (value >= 0) == expected


def test_2024_parabola_line_and_cubic_properties_are_memo_consistent():
    parabola, _ = _properties("2024_Q6")
    assert parabola["vertex"] == "(2, 9)"
    assert parabola["roots"] == ["-1", "5"]
    assert parabola["line_parabola_intersections"] == ["(-1,0)", "(3,8)"]
    assert parabola["f_g_order_region"] == "(-1,3)"
    assert parabola["maximum_gap_x"] == "1" and parabola["maximum_gap"] == "4"
    assert parabola["tangent_translation_m"] == -2 and parabola["tangency_point"] == "(3, 8)"

    cubic, _ = _properties("2024_Q9")
    assert cubic["turning_points_from_source_labels"] == [["1", "9"], ["5/2", "8"]]
    assert cubic["domain"] == "R" and cubic["range_from_source_end_behavior"] == "R"
    assert cubic["point_labels"] == {"A": "(1,9)", "B": "(5/2,8)", "C": "(0,7)"}
    assert cubic["decreasing_interval"] == "(1, 5/2)"
    assert cubic["derivative_x_intercepts"] == ["1", "5/2"]
    assert cubic["inflection_x_from_turning_point_midpoint"] == "7/4"
    assert cubic["concave_up_interval"] == "(7/4, +∞)"
    assert cubic["three_positive_intersection_shift"] == "-9 < k < -8"


def test_2024_venn_region_counts_reconcile_and_independence_is_rejected():
    venn, _ = _properties("2024_Q11")
    regions = venn["venn_regions"]
    assert regions == {"M_only": 11, "T_only": 6, "G_only": 9, "MT_only": 5, "MG_only": 4, "TG_only": 3, "MTG": 2}
    assert venn["set_labels"] == ["M", "T", "G"]
    assert sum(regions.values()) == venn["union_total"] == 40
    assert venn["at_least_two_probability"] == "7/20"
    assert venn["P_M_intersection_T"] == "7/40"
    assert venn["P_M_times_P_T"] == "11/50"
    assert venn["independent"] is False


def test_2025_inverse_log_graph_features_are_exact():
    inverse, _ = _properties("2025_Q4")
    assert inverse["point"] == "(3,-1)" and inverse["x_intercept"] == "(1,0)"
    assert inverse["inverse"] == "(1/3)^x"
    assert inverse["inverse_domain"] == "R" and inverse["inverse_range"] == "(0,+∞)"
    assert inverse["inverse_x_intercept"] == "none" and inverse["inverse_y_intercept"] == "(0,1)"
    assert inverse["inverse_asymptote"] == "y=0" and inverse["reflected_point"] == "(-1,3)"
    assert inverse["inverse_monotonicity"] == "strictly decreasing"


def test_2025_parabola_hyperbola_and_intersection_properties_are_exact():
    p, _ = _properties("2025_Q5")
    assert p["g_asymptotes"] == ["x=3", "y=8"]
    assert p["parabola"] == "-1/2(x-3)²+8" and p["vertex"] == "(3,8)"
    assert p["point_labels"] == {"P": "(3,8)", "D": "(5,6)"}
    assert p["hyperbola_branch_behavior"] == "x→3-: +∞; x→3+: -∞; horizontal asymptote y=8"
    assert p["parabola_x_intercepts"] == ["-1", "7"] and p["parabola_range"] == "(-∞,8]"
    assert p["g_x_intercept_T"] == "(7/2,0)" and p["g_le_f_region"] == "(3,5]"
    assert p["f_less_than_6_region"] == "(-∞,1)∪(5,+∞)"
    assert p["MT_length"] == "9/2" and p["tangent_at_D"] == "y=-2x+16"

    h, _ = _properties("2025_Q6")
    assert h["f_asymptotes"] == ["x=2", "y=-1"]
    assert h["f_branch_behavior"] == "x→2-: -∞; x→2+: +∞; horizontal asymptote y=-1"
    assert h["f_domain"] == "R\\{2}" and h["f_range"] == "R\\{-1}"
    assert h["g_x_intercept_in_terms_of_p"] == "(-p,0)"
    assert h["g_x_intercept_after_solving_parameters"] == "(2,0)"
    assert h["f_g_intersections"] == ["(0,-2)", "(3,1)"]
    assert h["translated_symmetry_axis"] == "y=x-3"
    assert h["axis_intersections"] == ["(2-√2,-1-√2)", "(2+√2,-1+√2)"]


def test_2025_cubic_roots_turning_points_signs_and_line_levels_are_exact():
    cubic, _ = _properties("2025_Q9")
    assert cubic["x_intercepts"] == ["-1", "2", "7"]
    assert cubic["domain"] == cubic["range"] == "R"
    assert cubic["point_labels"]["E"] == "local minimum"
    assert cubic["turning_points"] == ["(1/3,400/27)", "(5,-36)"]
    assert cubic["second_derivative_zero"] == "8/3"
    assert cubic["concave_down_interval"] == "(-∞,8/3)"
    assert cubic["f_times_second_derivative_negative"] == "(-1,2)∪(8/3,7)"
    assert cubic["three_line_intersections_t_interval"] == "(14,634/27)"
    assert cubic["derivative_at_turning_points"] == ["0", "0"]


def test_2025_cylinder_and_contingency_table_properties_preserve_source_ambiguity():
    cylinder, _ = _properties("2025_Q10")
    assert cylinder["rectangle_relation"] == "x+h=25"
    assert cylinder["diagram_dimensions"]["rolled_width"] == "circumference x"
    assert cylinder["dimension_constraint"] == "25/2 < x < 25"
    assert cylinder["radius"] == "x/(2π)" and cylinder["volume"] == "x²(25-x)/(4π)"
    assert cylinder["maximizing_x"] == "50/3" and cylinder["height_at_maximum"] == "25/3"
    assert cylinder["volume_derivative_zero_inside_domain"] == "True"

    table, _ = _properties("2025_Q11")
    assert table["table_labels"] == {"rows": ["Female", "Male", "Total"], "columns": ["Juice", "Energy drinks", "Total"]}
    assert (table["male_total"], table["female_total"], table["juice_total"], table["energy_total"]) == (90,120,84,126)
    assert (table["female_juice"], table["female_energy"]) == (48,72)
    assert Fraction(36,210) == Fraction(90,210)*Fraction(84,210)
    assert table["memo_probability_female_energy_from_all_learners"] == "12/35"
    assert table["conditional_probability_energy_given_female"] == "3/5"
    assert "Educator review required" in evaluate_graph_property_question(
        "2025_P1_Q11.1.2", json.loads(s7_h_holdouts.LEDGER_PATH.read_text(encoding="utf-8"))["subquestions"]["2025_P1_Q11.1.2"]
    )["notes"][0]


def test_partial_working_na_remains_distinct_and_reports_exact_source_policy():
    ledger = json.loads(s7_h_holdouts.LEDGER_PATH.read_text(encoding="utf-8"))
    fresh_rows = {}
    for year in (2024, 2025):
        fresh_rows.update(s7_h_holdouts._run_reference_holdouts(year, ledger)["questions"])
    not_applicable_ids = {
        qid for qid, row in fresh_rows.items()
        if row["marking_cases"]["partial_working"]["status"] == "NOT_APPLICABLE"
    }
    assert len(not_applicable_ids) == 9
    assert not_applicable_ids == {
        "2024_P1_Q4.2", "2024_P1_Q5.1", "2024_P1_Q8.3.2",
        "2025_P1_Q4.1", "2025_P1_Q4.2", "2025_P1_Q4.4", "2025_P1_Q5.1",
        "2025_P1_Q5.2", "2025_P1_Q6.1",
    }
    assert all(
        fresh_rows[qid]["marking_cases"]["partial_working"]["not_applicable_basis"]
        for qid in not_applicable_ids
    )
    assert all(
        fresh_rows[qid]["marking_cases"]["partial_working"]["status"] != "PASS"
        for qid in not_applicable_ids
    )
    unresolved_multi_mark_ids = {
        qid for qid,row in fresh_rows.items()
        if row["marking_cases"]["partial_working"]["status"] == "NOT_VERIFIED"
    }
    assert unresolved_multi_mark_ids == {
        "2024_P1_Q9.1", "2024_P1_Q9.4", "2025_P1_Q6.3",
    }


def test_distinct_alternative_method_status_is_not_inferred_from_notation_or_n_a():
    ledger = json.loads(s7_h_holdouts.LEDGER_PATH.read_text(encoding="utf-8"))
    fresh_rows = {}
    for year in (2024, 2025):
        fresh_rows.update(s7_h_holdouts._run_reference_holdouts(year, ledger)["questions"])
    pass_ids = {
        qid for qid, row in fresh_rows.items()
        if row["marking_cases"]["alternative_method_assessment"]["status"] == "PASS"
    }
    not_verified_ids = {
        qid for qid, row in fresh_rows.items()
        if row["marking_cases"]["alternative_method_assessment"]["status"] == "NOT_VERIFIED"
    }
    not_applicable_ids = {
        qid for qid, row in fresh_rows.items()
        if row["marking_cases"]["alternative_method_assessment"]["status"] == "NOT_APPLICABLE"
    }
    failed_ids = {
        qid for qid, row in fresh_rows.items()
        if row["marking_cases"]["alternative_method_assessment"]["status"] == "FAIL"
    }
    assert pass_ids == {
        "2024_P1_Q3.1", "2024_P1_Q3.3", "2024_P1_Q6.1", "2024_P1_Q6.3", "2024_P1_Q7.3.2",
        "2025_P1_Q2.2.2", "2025_P1_Q3.3", "2025_P1_Q3.4", "2025_P1_Q9.2",
    }
    assert len(not_verified_ids) == 85
    assert not_applicable_ids == {
        "2024_P1_Q5.5", "2024_P1_Q8.3.1", "2025_P1_Q6.3", "2025_P1_Q8.1",
    }
    assert not failed_ids
    assert len(pass_ids | not_applicable_ids | not_verified_ids | failed_ids) == 98
    assert {
        "2024_P1_Q3.1", "2024_P1_Q3.3", "2024_P1_Q6.1",
        "2024_P1_Q6.3", "2025_P1_Q3.3", "2025_P1_Q9.2",
    } <= pass_ids
    assert pass_ids.isdisjoint(not_verified_ids | not_applicable_ids)

    na_row = fresh_rows["2024_P1_Q8.3.1"]
    na_assessment = na_row["marking_cases"]["alternative_method_assessment"]
    assert na_assessment["determination"] == "TASK_EXPLICITLY_CONSTRAINS_METHOD"
    assert "from first principles" in na_assessment["rationale"]
    assert na_assessment["source_reference"]["paper_page"] == 7
    assert na_assessment["source_reference"]["memo_page"] == 14
    assert na_row["marking_cases"]["alternative_valid_method_status"] == "NOT_VERIFIED"
    assert na_row["marking_cases"]["status"] == "PASS"
    assert na_row["marking_cases"]["partial_working"]["status"] == "PASS"
    assert s7_h_holdouts._alternative_method_gate_satisfied(na_row["marking_cases"])
    for qid in not_applicable_ids:
        assessment = fresh_rows[qid]["marking_cases"]["alternative_method_assessment"]
        assert assessment["source_reference"]["exam_image"]
        assert assessment["source_reference"]["paper_page"]
        assert assessment["source_reference"]["memo_page"]
        assert assessment["rationale"]
        assert fresh_rows[qid]["marking_cases"]["alternative_valid_method_status"] == "NOT_VERIFIED"
    assert fresh_rows["2024_P1_Q5.5"]["marking_cases"]["alternative_method_assessment"]["determination"] == "ALTERNATE_OUTCOMES_NOT_ALTERNATE_METHODS"
    assert fresh_rows["2025_P1_Q6.3"]["marking_cases"]["alternative_method_assessment"]["determination"] == "ALTERNATE_OUTCOMES_NOT_ALTERNATE_METHODS"

    # N/A closes only the alternative-method applicability gate. Any unrelated
    # unmet criterion still blocks the aggregate holdout criteria.
    incomplete = {
        "answer_reference": {"status": "PASS"},
        "marking_cases": {
            **na_row["marking_cases"],
            "partial_working": {"status": "NOT_VERIFIED"},
        },
        "diagnosis_cases": {"status": "PASS", "visible_error_fixtures": [{"id": "visible-error"}]},
        "teaching_interactions": {"variant_practice_disabled": True},
        "variant_validation": {"status": "PASS"},
        "graph_properties": {"independent_property_validation": "NOT_REQUIRED"},
    }
    assert not s7_h_holdouts._s7_h_non_alternative_criteria_pass(incomplete, "PASS")
    assert s7_h_holdouts._alternative_method_gate_satisfied(incomplete["marking_cases"])

    unresolved = [fresh_rows[qid] for qid in sorted(not_verified_ids)]
    for row in unresolved:
        review = row["marking_cases"]["alternative_method_assessment"]
        assert review["status"] == "NOT_VERIFIED"
        assert review["question_id"] == row["question_id"]
        assert review["question_wording_reviewed"] == row["original_question"]
        assert review["source_reference"]["exam_image"]
        assert review["source_reference"]["paper_page"]
        assert review["source_reference"]["memo_page"]
        assert review["rationale"]

    # A source task that merely looks like a direct answer does not become N/A
    # without a task constraint or proof that a second method is impossible.
    assert fresh_rows["2024_P1_Q4.2"]["marking_cases"]["alternative_method_assessment"]["status"] == "NOT_VERIFIED"
    equivalent = fresh_rows["2024_P1_Q2.1.2"]["marking_cases"]["alternative_method_assessment"]
    assert equivalent["status"] == "NOT_VERIFIED"
    assert equivalent["determination"] == "EQUIVALENT_REPRESENTATION_ONLY"
    assert fresh_rows["2025_P1_Q2.1.2"]["marking_cases"]["alternative_method_assessment"]["status"] == "NOT_VERIFIED"
    assert fresh_rows["2025_P1_Q8.1"]["marking_cases"]["alternative_method_assessment"]["status"] == "NOT_APPLICABLE"


def test_approved_alternative_method_policy_has_explicit_four_state_counts_and_inventory():
    ledger = json.loads(s7_h_holdouts.LEDGER_PATH.read_text(encoding="utf-8"))
    reviewed = {}
    for year in (2024, 2025):
        reviewed.update(s7_h_holdouts._run_reference_holdouts(year, ledger)["questions"])
    counts = s7_h_holdouts._alternative_method_applicability_counts(reviewed)
    assert counts == {
        "PASS": 9,
        "NOT_APPLICABLE": 4,
        "NOT_VERIFIED": 85,
        "FAIL": 0,
    }
    assert sum(counts.values()) == 98
    assert {
        qid for qid, row in reviewed.items()
        if row["marking_cases"]["alternative_method_assessment"]["status"] == "NOT_APPLICABLE"
    } == {"2024_P1_Q5.5", "2024_P1_Q8.3.1", "2025_P1_Q6.3", "2025_P1_Q8.1"}


def test_three_multi_mark_partial_working_cases_remain_unverified_without_invented_marks():
    ledger = json.loads(s7_h_holdouts.LEDGER_PATH.read_text(encoding="utf-8"))
    fresh_rows = {}
    for year in (2024, 2025):
        fresh_rows.update(s7_h_holdouts._run_reference_holdouts(year, ledger)["questions"])
    for qid in ("2024_P1_Q9.1", "2024_P1_Q9.4", "2025_P1_Q6.3"):
        marking = fresh_rows[qid]["marking_cases"]
        assert marking["partial_working"]["status"] == "NOT_VERIFIED"
        assert marking["partial_working"]["awarded_marks"] is None
        assert marking["partial_working"]["total_marks"] is None
        assert marking["memo_total_marks"] == 2
        assert not marking["partial_working"]["response_lines"]
    q63 = fresh_rows["2025_P1_Q6.3"]["marking_cases"]
    assert q63["method_group_count"] == 2
    assert q63["alternative_method_assessment"]["status"] == "NOT_APPLICABLE"
    assert q63["alternative_valid_method_status"] == "NOT_VERIFIED"
    assert q63["methods"][0]["expected_marks_from_memo"] == 2
    assert q63["methods"][1]["expected_marks_from_memo"] == 2


def test_actual_cli_original_question_holdout_handles_correct_and_confused_probes_without_variants():
    qid = "2024_P1_Q1.1.1"
    correct = s7_h_holdouts._run_cli_objective_smokes(
        [2024], "P1", only_question_ids={qid}, probe_mode="correct",
        include_variant_practice=False,
    )
    confused = s7_h_holdouts._run_cli_objective_smokes(
        [2024], "P1", only_question_ids={qid}, probe_mode="confused",
        include_variant_practice=False,
    )
    correct_row = correct["cases"][0]
    confused_row = confused["cases"][0]
    assert correct_row["status"] == "PASS", correct_row
    assert correct_row["probe_correct"] and correct_row["retry_mark_awarded"] == correct_row["retry_mark_total"]
    assert confused_row["status"] == "PASS", confused_row
    assert not confused_row["probe_correct"] and confused_row["probe_response_handled"]
    assert confused_row["retry_mark_awarded"] == confused_row["retry_mark_total"]
    assert correct_row["variant_attempt_count"] == confused_row["variant_attempt_count"] == 0
    assert correct_row["synthetic_provenance"] and confused_row["synthetic_provenance"]


def test_cli_does_not_show_unverified_embedded_example_when_exact_pool_is_unavailable(tmp_path, monkeypatch, capsys):
    from scripts import cli_tutor

    problem = next(
        item for item in load_year_questions(2024, paper="P1")
        if item.problem_id == "2024_P1_Q2.1.1"
    )
    playbook_dir = tmp_path / "data" / "processed" / "tutor" / "playbooks"
    playbook_dir.mkdir(parents=True)
    (playbook_dir / "2024_P1_Q2.json").write_text(json.dumps({
        "subquestions": {
            "2.1.1": {
                "question_id": problem.problem_id,
                "variant_question": "UNVERIFIED EMBEDDED VARIANT MUST NOT BE SHOWN",
                "memo_steps": ["unverified worked answer"],
                "hack": "Use the arithmetic-series formula.",
                "trap": "Do not confuse a term with a sum.",
                "presentation": "Show the formula substitution.",
            }
        }
    }), encoding="utf-8")
    monkeypatch.setattr(cli_tutor, "ROOT", tmp_path)
    monkeypatch.setattr(cli_tutor, "_load_variant_pool_for_problem", lambda *_args, **_kwargs: [])

    assert cli_tutor._show_playbook_if_available(problem) is False
    output = capsys.readouterr().out
    assert "UNVERIFIED EMBEDDED VARIANT MUST NOT BE SHOWN" not in output
    assert "unverified worked answer" not in output


def test_full_memo_marked_correct_work_suppresses_pattern_diagnosis_but_not_real_pole_error():
    qid = "2024_P1_Q1.1.4"
    problem = next(item for item in load_year_questions(2024, paper="P1") if item.problem_id == qid)
    correct_lines = [
        step["forms"][0]
        for step in load_steps(question_id=qid)[qid]
        if step["method_group"] == "A"
    ]
    marked = grade_steps(qid, correct_lines)
    assert marked["awarded_marks"] == marked["total_marks"] == 5
    result = diagnose(
        problem.skill_id, "\n".join(correct_lines), problem.expected_answer,
        prompt=problem.prompt, question_id=qid, learner_lines=correct_lines,
        accepted_as_full=True,
    )
    assert result.misconception_id is None

    pole_qid = "2024_P1_Q5.4"
    pole_problem = next(item for item in load_year_questions(2024, paper="P1") if item.problem_id == pole_qid)
    pole_lines = ["x=-1/2", "x in [-1/2;1]"]
    pole_grade = grade_steps(pole_qid, pole_lines)
    assert pole_grade["awarded_marks"] < pole_grade["total_marks"]
    pole_diagnosis = diagnose(
        pole_problem.skill_id, "\n".join(pole_lines), pole_problem.expected_answer,
        prompt=pole_problem.prompt, question_id=pole_qid, learner_lines=pole_lines,
    )
    assert pole_diagnosis.misconception_id == "M_2024_P1_Q5_POLE_INCLUDED"
