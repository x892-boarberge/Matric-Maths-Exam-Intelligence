"""Focused source and mathematics checks for the draft 2025 P2 Q5 package."""
import json
import math
from pathlib import Path

from scripts.cli_tutor import _load_variant_pool_for_problem
from src.tutor.question_loader import load_year_questions
from src.tutor.step_grader import grade_steps

ROOT = Path(__file__).resolve().parents[1]
PARTS = {
    "5.1.1": ("1.1", 2, (13,)),
    "5.1.2": ("1.2", 5, (13,)),
    "5.1.3": ("1.3", 4, (13, 14)),
    "5.2.1": ("2.1", 4, (14,)),
    "5.2.2": ("2.2", 2, (14,)),
}
EXAM_SHA = "C2328B6C16333A0185DB91DA36A8CA9E36530E02A0F43844D4955B82C56B031A"
EXAM_URL = "https://www.education.gov.za/LinkClick.aspx?fileticket=8t-92qfBEV0%3D&forcedownload=true&mid=14845&portalid=0&tabid=5742"
MEMO_SHA = "3EF079AF681B149DFFE25FB72393401F8370B3F0952B1AF3F4026920F01B6A4C"
MEMO_URL = "https://www.education.gov.za/LinkClick.aspx?fileticket=0Hh6qly8lfU%3D&forcedownload=true&mid=14845&portalid=0&tabid=5742"


def load(path):
    return json.loads(path.read_text(encoding="utf-8"))


def pool_for(part):
    return load(ROOT / "data/processed/tutor/variant_pools" / f"2025_P2_Q5.{PARTS[part][0]}_pool.json")


def test_playbook_source_and_official_subquestion_marks():
    playbook = load(ROOT / "data/processed/tutor/playbooks/2025_P2_Q5.json")
    assert playbook["question_id"] == "2025_P2_Q5"
    assert playbook["authoring_status"] == "draft_awaiting_independent_mathematical_QA"
    assert playbook["activation_status"] == "draft_only_not_mastery_eligible"
    assert playbook["source"]["exam_sha256"] == EXAM_SHA
    assert playbook["source"]["official_exam_url"] == EXAM_URL
    assert playbook["source"]["memo_sha256"] == MEMO_SHA
    assert playbook["source"]["exam_printed_page"] == 7
    assert playbook["source"]["memo_printed_pages"] == [13, 14]
    assert playbook["source"]["official_memo_url"] == MEMO_URL
    assert playbook["source"]["excluded_local_memo_sha256"] == "48F257790CA4400CB9FBA5BBAAF9955DEEB1DFF268F72DA80E8E339CD8E95684"
    assert [q["n"] for q in playbook["subquestions"]] == list(PARTS)
    assert [q["marks"] for q in playbook["subquestions"]] == [2, 5, 4, 4, 2]
    assert sum(q["marks"] for q in playbook["subquestions"]) == 17
    by_part = {question["n"]: question for question in playbook["subquestions"]}
    for part in ("5.1.1", "5.1.2"):
        methods = by_part[part]["valid_alternative_methods"]
        assert methods
        assert all("50" not in method and "25" not in method for method in methods)
    for part in ("5.2.1", "5.2.2"):
        methods = by_part[part]["valid_alternative_methods"]
        assert all("u=x-a" in method for method in methods)
    assert len(playbook["subquestions"][2]["valid_alternative_methods"]) == 2
    assert "only" in playbook["subquestions"][2]["anchor_only_official_method"]
    assert playbook["subquestions"][4]["marking_readiness"] == (
        "blocked_formative_only_unverified_two_mark_allocation_and_endpoint_convention"
    )
    assert all("No official diagram" in q["diagram_status"] for q in playbook["subquestions"])


def test_all_parts_have_ten_distinct_non_anchor_draft_variants_and_provenance():
    for part, (canonical, marks, memo_pages) in PARTS.items():
        pool = pool_for(part)
        assert pool["source"]["question_id"] == "2025_P2_Q5"
        assert pool["source"]["subquestion"] == part
        assert pool["source"]["exam_printed_page"] == 7
        assert pool["source"]["exam_sha256"] == EXAM_SHA
        assert pool["source"]["official_exam_url"] == EXAM_URL
        assert pool["source"]["memo_sha256"] == MEMO_SHA
        assert pool["source"]["official_memo_url"] == MEMO_URL
        assert pool["source"]["memo_printed_pages"] == list(memo_pages)
        assert pool["source"]["official_marks"] == marks
        assert pool["activation_status"] == "draft_only_pending_independent_math_QA"
        assert pool["formal_mastery_eligible"] is False
        assert pool["selection"]["selected_count"] == 10
        variants = pool["variants"]
        assert len(variants) == 10
        assert len({v["variant_id"] for v in variants}) == 10
        assert all(v["source_question_id"] == "2025_P2_Q5" for v in variants)
        assert all(v["source_subquestion"] == part for v in variants)
        assert all(v["assessment_use"] == "formative_practice_only_not_mastery" for v in variants)
        assert all(v["variant_status"] == "candidate_pending_independent_math_QA" for v in variants)
        for variant in variants:
            blueprint = variant["marking_blueprint"]
            assert blueprint["total_marks"] == marks
            if part == "5.2.2":
                assert variant["marking_status"] == (
                    "blocked_unverified_two_mark_allocation_and_endpoint_convention"
                )
                assert blueprint["marking_status"] == "blocked_not_a_scoring_contract"
                assert blueprint["method_groups"] == []
            else:
                for method in blueprint["method_groups"]:
                    assert sum(step["marks"] for step in method["steps"]) == marks
        if part.startswith("5.1."):
            assert all(v["parameters"]["theta_deg"] != 50 for v in variants)
        else:
            assert all(v["parameters"]["shift_deg"] != 0 for v in variants)


def test_tangent_angle_variants_recompute_symbolic_answers():
    for part in ("5.1.1", "5.1.2", "5.1.3"):
        for variant in pool_for(part)["variants"]:
            theta = variant["parameters"]["theta_deg"]
            rad = math.radians
            k = math.tan(rad(theta))
            if part == "5.1.1":
                observed = math.cos(rad(90 - theta))
                expected = k / math.sqrt(k * k + 1)
            elif part == "5.1.2":
                half = rad(theta / 2)
                observed = (2 * math.sin(half) * math.cos(half)) / (-2 + 4 * math.sin(half) ** 2)
                expected = -k / 2
            else:
                observed = math.sin(rad(2 * theta - 90))
                expected = (k * k - 1) / (k * k + 1)
            assert math.isclose(observed, expected, rel_tol=1e-11, abs_tol=1e-11)


def test_shared_tangent_hints_are_parameterized_and_anchor_route_is_labeled():
    playbook = load(ROOT / "data/processed/tutor/playbooks/2025_P2_Q5.json")
    subquestions = {question["n"]: question for question in playbook["subquestions"]}
    for part in ("5.1.1", "5.1.2", "5.1.3"):
        hints = " ".join(subquestions[part]["hints"]).lower()
        assert "angle" in hints
        assert "50" not in hints
        assert "40" not in hints
        assert "25" not in hints
        assert "variant" in hints
    q513 = subquestions["5.1.3"]
    assert all("general method" in method.lower() for method in q513["valid_alternative_methods"])
    assert "50" in q513["anchor_only_official_method"]
    assert "only" in q513["anchor_only_official_method"].lower()

    for filename in (
        "TO_2025_P2_Q5_5_1_1_TAN_COMPLEMENT_V1.json",
        "TO_2025_P2_Q5_5_1_2_DOUBLE_ANGLE_V1.json",
        "TO_2025_P2_Q5_5_1_3_TAN_COMPOUND_V1.json",
    ):
        objective = load(ROOT / "data/processed/tutor/teaching_objectives" / filename)
        hint_text = " ".join(objective["lesson"]["hints"]).lower()
        assert "displayed" in hint_text
        assert "50" not in hint_text
        if filename.endswith(("5_1_1_TAN_COMPLEMENT_V1.json", "5_1_2_DOUBLE_ANGLE_V1.json")):
            alternatives = " ".join(objective["lesson"]["valid_alternative_methods"]).lower()
            assert "50" not in alternatives
            assert "25" not in alternatives


def test_shifted_hints_define_u_before_identity_and_domain_steps():
    playbook = load(ROOT / "data/processed/tutor/playbooks/2025_P2_Q5.json")
    subquestions = {question["n"]: question for question in playbook["subquestions"]}
    for part in ("5.2.1", "5.2.2"):
        first_hint = subquestions[part]["hints"][0].lower().replace(" ", "")
        assert "u=x-a" in first_hint
        assert all("u=x-a" in method.lower().replace(" ", "")
                   for method in subquestions[part]["valid_alternative_methods"])

    for filename in (
        "TO_2025_P2_Q5_5_2_1_REDUCTION_V1.json",
        "TO_2025_P2_Q5_5_2_2_RADICAL_DOMAIN_V1.json",
    ):
        objective = load(ROOT / "data/processed/tutor/teaching_objectives" / filename)
        first_hint = objective["lesson"]["hints"][0].lower().replace(" ", "")
        assert "u=x-a" in first_hint
        if filename.endswith("5_2_2_RADICAL_DOMAIN_V1.json"):
            probe = objective["lesson"]["prerequisite_probe"]["prompt"].lower().replace(" ", "")
            assert "u=x-a" in probe


def test_reduction_quotient_preserves_the_original_denominator_domain():
    for variant in pool_for("5.2.1")["variants"]:
        alpha = variant["parameters"]["shift_deg"]
        assert f"a={alpha} degrees" in variant["worked_solution"][0]
        assert "u=x-a" in variant["worked_solution"][0]
        x = alpha + 27
        u = math.radians(x - alpha)
        actual = (math.sin(math.radians(540 + x - alpha)) * math.cos(math.radians(90 + x - alpha))) / math.sin(math.radians(-(x - alpha)))
        assert math.isclose(actual, -math.sin(u), rel_tol=1e-11, abs_tol=1e-11)
        assert variant["expected_answers"][0]["value"] == f"-sin(x-{alpha} degrees)"
        assert "undefined" in variant["expected_answers"][0]["domain_note"]
        final_tick = variant["marking_blueprint"]["method_groups"][0]["steps"][-1]
        assert final_tick["accepted_forms"] == ["-sin(u)"]
        assert final_tick["match_mode"] == "equivalent_expression"
        assert "domain" not in final_tick["criterion"].lower()


def test_radical_domain_intervals_are_formative_only_and_match_all_ten_sign_regions():
    pool = pool_for("5.2.2")
    assert pool["marking_readiness"] == (
        "blocked_formative_only_unverified_two_mark_allocation_and_endpoint_convention"
    )
    for variant in pool_for("5.2.2")["variants"]:
        alpha = variant["parameters"]["shift_deg"]
        expected = f"[0,{alpha}) U ({alpha + 180},360] degrees"
        assert variant["expected_answers"][0]["value"] == expected
        assert len(variant["expected_answers"]) == 1
        assert "expected_answer_fallback" not in variant
        assert f"a={alpha} degrees" in variant["worked_solution"][0]
        assert "u=x-a" in variant["worked_solution"][0]
        assert "alpha" not in " ".join(variant["worked_solution"]).lower()
        assert f"a={alpha} degrees" in variant["worked_solution"][2]
        assert "alpha" not in variant["worked_solution"][2].lower()

        def interval_contains(x):
            return 0 <= x < alpha or alpha + 180 < x <= 360

        def real_domain_contains(x):
            if not 0 <= x <= 360:
                return False
            u = math.radians(x - alpha)
            if math.isclose(math.sin(u), 0.0, abs_tol=1e-11):
                return False  # The original denominator is zero.
            return -math.sin(u) >= 0

        # The interval notation [0,alpha) U (alpha+180,360] means
        # 0 <= x < alpha or alpha+180 < x <= 360.
        # Compare those endpoints with the evaluated radicand and denominator.
        probes = set(float(x) for x in range(361))
        probes.update((alpha - 0.01, alpha, alpha + 0.01,
                       alpha + 180 - 0.01, alpha + 180,
                       alpha + 180 + 0.01))
        for x in probes:
            if 0 <= x <= 360:
                assert interval_contains(x) == real_domain_contains(x)
        assert interval_contains(0) and interval_contains(360)
        assert not interval_contains(alpha)
        assert not interval_contains(alpha + 180)


def test_q5_2_2_runtime_scores_both_official_whole_answer_forms():
    for answer in ("x in (180;360)", "180 < x < 360"):
        result = grade_steps("2025_P2_Q5.2.2", [answer])
        assert result["total_marks"] == 2
        assert result["awarded_marks"] == 2
        assert len(result["steps"]) == 1
        assert result["steps"][0]["match_status"] == "MATCHED"

    for unsupported in ("x in [180;360]", "180 <= x <= 360"):
        result = grade_steps("2025_P2_Q5.2.2", [unsupported])
        assert result["total_marks"] == 2
        assert result["awarded_marks"] == 0


def test_objective_ids_match_canonical_q5_parts():
    for part, (canonical, _, _) in PARTS.items():
        name = "TO_2025_P2_Q5_" + part.replace(".", "_")
        candidates = list((ROOT / "data/processed/tutor/teaching_objectives").glob(name + "_*.json"))
        assert len(candidates) == 1
        objective = load(candidates[0])
        assert objective["question_id"] == f"2025_P2_Q5.{canonical}"
        assert objective["source"]["exam_sha256"] == EXAM_SHA
        assert objective["source"]["memo_sha256"] == MEMO_SHA
        if part == "5.2.2":
            assert objective["marking_readiness"] == (
                "blocked_formative_only_unverified_two_mark_allocation_and_endpoint_convention"
            )


def test_q5_draft_pools_remain_unavailable_until_verified_loader_approval():
    questions = {
        question.problem_id: question
        for question in load_year_questions(2025, paper="P2")
    }
    for part, (canonical, _, _) in PARTS.items():
        question_id = f"2025_P2_Q5.{canonical}"
        assert question_id in questions
        assert _load_variant_pool_for_problem(questions[question_id], canonical) == []
