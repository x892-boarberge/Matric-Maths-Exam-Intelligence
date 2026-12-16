from __future__ import annotations

import csv
import json
import math
import re
from fractions import Fraction

import pytest

from src.tutor.step_grader import grade_steps_inline, load_steps
from src.tutor.variant_pool_identity import validate_variant_identity
from src.tutor.whole_paper_quality_gate import ROOT


SUBS = ("4.1", "4.2", "4.3", "4.4", "4.5", "4.6")
SKILLS = {
    "4.1": "analytical_geom.circle.point",
    "4.2": "analytical_geom.tangent.equation",
    "4.3": "analytical_geom.circle.equation",
    "4.4": "analytical_geom.circle.point",
    "4.5": "analytical_geom.angle",
    "4.6": "analytical_geom.prove",
}
OFFICIAL_MARKS = {"4.1": 2, "4.2": 4, "4.3": 4, "4.4": 2, "4.5": 5, "4.6": 3}
PAIR_GRID = tuple((m, n) for m in range(1, 6) for n in range(m + 3, m + 9))


def _read(path):
    return json.loads(path.read_text(encoding="utf-8"))


def _pools():
    return {
        sub: _read(ROOT / "data/processed/tutor/variant_pools" / f"2024_P2_Q{sub}_pool.json")
        for sub in SUBS
    }


def _circle_context(m, n):
    k = m + 1
    return {
        "M": (1, k),
        "P": (m + 1, m + n + 1),
        "L": (1 - m, m + 1 - n),
        "R": (1 + n, 1),
        "r2": m * m + n * n,
    }


def test_q4_source_overlay_provenance_visual_support_and_official_marks():
    playbook = _read(ROOT / "data/processed/tutor/playbooks/2024_P2_Q4.json")
    template = _read(ROOT / "data/processed/tutor/question_templates/template_2024_P2_Q4.json")
    assert (ROOT / "data/raw/exams/2024_nov_p2_exam_maths.pdf").is_file()
    assert (ROOT / "data/raw/memos/2024_nov_p2_memo_maths.pdf").is_file()
    assert playbook["source"]["exam_printed_page"] == 6
    assert playbook["source"]["memo_printed_pages"] == {
        "4.1-4.3": 8, "4.4": 9, "4.5": 10, "4.6": 11
    }
    assert playbook["source"]["general_diagram_instruction"]["printed_page"] == 2
    assert playbook["source"]["general_diagram_instruction"]["item"] == 7
    assert playbook["total_marks"] == sum(OFFICIAL_MARKS.values()) == 20
    assert {item["n"]: item["marks"] for item in template["subquestions"]} == OFFICIAL_MARKS

    conflict = playbook["template_conflict"]
    assert conflict["template_file"].endswith("template_2024_P2_Q4.json")
    assert "conflicts" in conflict["status"]
    corrected = conflict["source_corrected_fact"].lower()
    assert "p, m and l" in corrected and "pl is a diameter" in corrected
    assert "r(d;1) is a separate point" in corrected
    assert "p(3;9)" in playbook["source_corrected_prompt"].lower()
    assert "r(d;1)" in playbook["source_corrected_prompt"].lower()
    assert "antipode" not in json.dumps(playbook).lower()

    diagram = playbook["diagram"]
    assert diagram["source_image"] == "data/processed/diagrams/pages/2024_P2_p06.png"
    assert "not necessarily drawn to scale" in diagram["not_to_scale_instruction"].lower()
    assert "tangent at r" not in diagram["accessible_description"].lower()
    q46 = playbook["subquestions"]["4.6"]
    assert "tangent tr at r" in q46["diagram_accessible_description"].lower()
    assert "draw radius mr" in " ".join(q46["geometric_construction"]["steps"]).lower()
    assert "perpendicular" in q46["geometric_construction"]["steps"][2].lower()

    assert set(playbook["subquestions"]) == set(SUBS)
    for sub in SUBS:
        item = playbook["subquestions"][sub]
        assert item["question_id"] == f"2024_P2_Q{sub}"
        assert item["skill_id"] == SKILLS[sub]
        assert item["memo_marks_total"] == OFFICIAL_MARKS[sub]
        assert len(item["hint_ladder"]) == 3
        assert item["teaching_objective_ids"]
        assert "See alternate" not in json.dumps(item)
    assert "ambiguous" in playbook["subquestions"]["4.4"]["common_error_evidence"]["status"]
    assert playbook["subquestions"]["4.4"]["common_error_evidence"]["hypothetical_example"] is None


def test_all_180_linked_variants_follow_the_shared_mn_family_and_circle_geometry():
    pools = _pools()
    all_set_ids = {sub: set() for sub in SUBS}
    for sub, pool in pools.items():
        assert pool["pool_id"] == f"2024_P2_Q{sub}_S7"
        variants = pool["variants"]
        assert len(variants) == 30
        assert [(v["parameters"]["scale_m"], v["parameters"]["scale_n"]) for v in variants] == list(PAIR_GRID)
        assert len({v["variant_question"] for v in variants}) == 30
        for index, ((m, n), item) in enumerate(zip(PAIR_GRID, variants), 1):
            params = item["parameters"]
            points = _circle_context(m, n)
            assert item["source_year"] == 2024
            assert item["source_paper"] == "P2"
            assert item["source_question_id"] == "2024_P2_Q4"
            assert item["source_subquestion"] == sub
            assert item["skill_id"] == SKILLS[sub]
            assert validate_variant_identity(
                item, year=2024, paper="P2", subquestion=sub, skill_id=SKILLS[sub]
            ) is None
            assert item["variant_set_id"] == f"2024_P2_Q4_LINKED_{index:02d}"
            all_set_ids[sub].add(item["variant_set_id"])
            for point_name in ("M", "P", "L"):
                assert tuple(params[point_name]) == points[point_name]
            assert points["r2"] == m * m + n * n
            if "circle_radius_squared" in params:
                assert params["circle_radius_squared"] == points["r2"]
            if "radius_squared" in params:
                assert params["radius_squared"] == points["r2"]

            if sub == "4.1":
                assert item["expected_answer"].replace(" ", "") == f"L({points['L'][0]};{points['L'][1]})"
                assert tuple(points["M"]) == tuple(
                    (points["P"][i] + points["L"][i]) / 2 for i in range(2)
                )
            elif sub == "4.2":
                lhs, rhs = item["expected_answer"].removeprefix("y = ").split(" x ")
                tangent_slope = Fraction(lhs)
                intercept = Fraction(rhs.replace(" ", ""))
                assert tangent_slope == Fraction(-m, n)
                assert tangent_slope * Fraction(n, m) == -1
                assert intercept == Fraction((m + 1) * (m + n) + n * n, n)
                px, py = points["P"]
                assert tangent_slope * px + intercept == py
            elif sub == "4.3":
                c0 = 2 * m + 2 - n * n
                match = re.fullmatch(r"x\^2\+y\^2-2x-(\d+)y([+-]\d+)=0", item["expected_answer"])
                assert match
                assert int(match.group(1)) == 2 * (m + 1)
                assert int(match.group(2)) == c0
                px, py = points["P"]
                assert (px - 1) ** 2 + (py - (m + 1)) ** 2 == points["r2"]
            elif sub == "4.4":
                assert params["d_positive"] == 1 + n
                assert params["d_other"] == 1 - n < 0
                assert item["expected_answer"] == f"d={1+n}"
                assert (1 + n - 1) ** 2 + (1 - (m + 1)) ** 2 == points["r2"]
                assert (1 - n - 1) ** 2 + (1 - (m + 1)) ** 2 == points["r2"]
            elif sub == "4.5":
                assert Fraction(n, m) == Fraction(n, m)
                slope_rl = Fraction(n - m, n + m)
                assert Fraction(params["slope_PL"]) == Fraction(n, m)
                assert Fraction(params["slope_RL"]) == slope_rl
                alpha = math.degrees(math.atan(n / m))
                beta = math.degrees(math.atan((n - m) / (n + m)))
                assert math.isclose(alpha - beta, 45.0, abs_tol=1e-10)
                expected_o = Fraction(n - m * (m + 1), n)
                expected_v = Fraction((n + 1) * (n - m) - (m + n), n - m)
                assert Fraction(params["O_x"]) == expected_o
                assert Fraction(params["V_x"]) == expected_v
                assert item["expected_answer"] == "angle L=45 degrees"
            else:
                assert params["m_MR"] == f"-{m}/{n}"
                assert params["m_RT"] == f"{n}/{m}"
                assert params["m_PT"] == f"-{m}/{n}"
                assert Fraction(params["m_RT"]) * Fraction(params["m_PT"]) == -1
                assert item["expected_answer"] == "PT perpendicular RT"
        expected_ids = {f"2024_P2_Q4_LINKED_{i:02d}" for i in range(1, 31)}
        assert all_set_ids[sub] == expected_ids

    # The official question is included at the pair (m,n)=(2,6).
    source_index = PAIR_GRID.index((2, 6))
    assert pools["4.1"]["variants"][source_index]["expected_answer"] == "L(-1;-3)"
    source_tangent = pools["4.2"]["variants"][source_index]["expected_answer"]
    source_slope, source_intercept = source_tangent.removeprefix("y = ").split(" x ")
    assert Fraction(source_slope) == Fraction(-1, 3)
    assert Fraction(source_intercept.replace(" ", "")) == 10
    assert pools["4.3"]["variants"][source_index]["expected_answer"] == "x^2+y^2-2x-6y-30=0"
    assert pools["4.4"]["variants"][source_index]["expected_answer"] == "d=7"


def test_official_methods_and_declared_marks_score_fully():
    for sub, pool in _pools().items():
        for item in pool["variants"]:
            scheme = item["step_scheme"]
            official = grade_steps_inline(scheme, item["demonstration"].splitlines())
            assert official["awarded_marks"] == official["total_marks"] == OFFICIAL_MARKS[sub]
            groups = {step["method_group"] for step in scheme}
            assert "A" in groups
            for group in groups:
                assert sum(step["marks"] for step in scheme if step["method_group"] == group) == OFFICIAL_MARKS[sub]
            assert grade_steps_inline(scheme, item["alternative_working"])['awarded_marks'] == OFFICIAL_MARKS[sub]
            if item.get("additional_alternative_working"):
                alternative = grade_steps_inline(scheme, item["additional_alternative_working"])
                assert alternative["awarded_marks"] == alternative["total_marks"] == OFFICIAL_MARKS[sub]
            assert "See alternate" not in json.dumps(item)


def test_objectives_keep_dbe_errors_evidenced_and_avoid_active_rules():
    playbook = _read(ROOT / "data/processed/tutor/playbooks/2024_P2_Q4.json")
    for sub in SUBS:
        item = playbook["subquestions"][sub]
        objective_id = item["teaching_objective_ids"][0]
        objective_file = objective_id.removesuffix("_V1") + ".json"
        objective = _read(ROOT / "data/processed/tutor/teaching_objectives" / objective_file)
        assert objective["question_id"] == f"2024_P2_Q{sub}"
        assert objective["trigger_misconception"] is None
        assert objective["dbe_source"]["source_section"] == "errors"
        assert "hypothetical" in objective["authoring_note"].lower()
    q44 = _read(ROOT / "data/processed/tutor/teaching_objectives/TO_2024_P2_Q4_4_4_ROOT.json")
    assert "ambiguous" in q44["authoring_note"].lower()
    assert q44["dbe_source"]["documented_error_summary"].find("inconsistent") >= 0


@pytest.mark.xfail(strict=True, reason="Integrator-owned step CSV totals Q4.4 as 3; official printed memo assigns 2.")
def test_shared_q44_step_mark_total_matches_official_total():
    steps = load_steps(question_id="2024_P2_Q4.4")["2024_P2_Q4.4"]
    assert sum(step["marks"] for step in steps) == OFFICIAL_MARKS["4.4"]


@pytest.mark.xfail(strict=True, reason="Integrator-owned step CSV totals Q4.6 as 4; official printed memo assigns 3.")
def test_shared_q46_step_mark_total_matches_official_total():
    steps = load_steps(question_id="2024_P2_Q4.6")["2024_P2_Q4.6"]
    assert sum(step["marks"] for step in steps) == OFFICIAL_MARKS["4.6"]


@pytest.mark.xfail(strict=True, reason="Integrator-owned answer CSV totals Q4.6 as 4; official printed memo assigns 3.")
def test_shared_q46_answer_mark_total_matches_official_total():
    answer_csv = ROOT / "data/processed/memo_answers/memo_answers_2024_P2.csv"
    with answer_csv.open(encoding="utf-8", newline="") as stream:
        row = next(
            row for row in csv.DictReader(stream)
            if row["question_number"] == "4" and row["subquestion"] == "4.6"
        )
    assert int(row["marks"]) == OFFICIAL_MARKS["4.6"]
