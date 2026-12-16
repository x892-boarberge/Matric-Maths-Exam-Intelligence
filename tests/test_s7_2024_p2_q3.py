from __future__ import annotations

import json
import math
import re
import struct
from fractions import Fraction

import pytest

from scripts.cli_tutor import _load_variant_pool_for_problem
from src.tutor.diagnosis import diagnose
from src.tutor.question_loader import load_year_questions
from src.tutor.step_grader import grade_steps_inline, load_steps
from src.tutor.variant_pool_identity import validate_variant_identity
from src.tutor.whole_paper_quality_gate import ROOT


SUBS = ("3.1", "3.2", "3.3", "3.4", "3.5", "3.6", "3.7")
SKILLS = {
    "3.1": "analytical_geom.gradient",
    "3.2": "analytical_geom.line_equation",
    "3.3": "analytical_geom.parameter",
    "3.4": "analytical_geom.distance",
    "3.5": "analytical_geom.ratio",
    "3.6": "analytical_geom.area_ratio",
    "3.7": "analytical_geom.point",
}
OFFICIAL_MARKS = {"3.1": 2, "3.2": 2, "3.3": 1, "3.4": 2, "3.5": 2, "3.6": 4, "3.7": 6}
PAIR_GRID = tuple((a, b) for a in range(2, 8) for b in range(1, 6))


def _read(path):
    return json.loads(path.read_text(encoding="utf-8"))


def _pools():
    return {
        sub: _read(ROOT / "data/processed/tutor/variant_pools" / f"2024_P2_Q{sub}_pool.json")
        for sub in SUBS
    }


def test_q3_source_template_and_paper_memo_totals():
    template = _read(ROOT / "data/processed/tutor/question_templates/template_2024_P2_Q3.json")
    playbook = _read(ROOT / "data/processed/tutor/playbooks/2024_P2_Q3.json")
    assert (ROOT / "data/raw/exams/2024_nov_p2_exam_maths.pdf").is_file()
    assert (ROOT / "data/raw/memos/2024_nov_p2_memo_maths.pdf").is_file()
    assert playbook["source"]["exam_printed_page"] == 5
    assert "printed page 5" in playbook["source"]["memo_page_reference"].lower()
    assert "printed page 7" in playbook["source"]["memo_page_reference"]
    assert playbook["diagram"]["source_image"] == "data/processed/diagrams/pages/2024_P2_p05.png"
    assert set(playbook["subquestions"]) == set(SUBS)
    assert {item["n"]: item["marks"] for item in template["subquestions"]} == OFFICIAL_MARKS
    for sub in SUBS:
        item = playbook["subquestions"][sub]
        assert item["question_id"] == f"2024_P2_Q{sub}"
        assert item["skill_id"] == SKILLS[sub]
        assert item["memo_marks_total"] == OFFICIAL_MARKS[sub]
        assert item["diagram_status"] == "required"
        assert len(item["hint_ladder"]) == 3
        assert item["common_error_evidence"]["example_status"].startswith("educator-authored hypothetical")
    assert playbook["subquestions"]["3.7"]["acceptable_alternative_methods"]
    assert "midpoint" in playbook["subquestions"]["3.7"]["acceptable_alternative_methods"][0].lower()
    assert playbook["subquestions"]["3.3"]["memo_marks_total"] == 1
    visual = playbook["subquestions"]["3.6"]
    image_path = ROOT / visual["diagram_reference"]
    image = image_path.read_bytes()
    assert image.startswith(b"\x89PNG\r\n\x1a\n")
    width, height = struct.unpack(">II", image[16:24])
    assert width >= 800 and height >= 600
    construction = visual["diagram_construction"]
    assert construction["points"] == {
        "A": [-3, 15], "B": [-1, -6], "C": [-9, 0], "D": [3, -9], "M": [1, -1]
    }
    assert construction["parallel_relation"] == ["AC", "MB"]
    assert "two identical transverse marks" in construction["matching_parallel_marks"].lower()
    assert "not to scale" in visual["diagram_alt_text"].lower()
    points = construction["points"]
    ax, ay = points["A"]
    bx, by = points["B"]
    cx, cy = points["C"]
    dx, dy = points["D"]
    mx, my = points["M"]
    assert (mx - ax) * (dy - ay) == (my - ay) * (dx - ax)  # M lies on AD
    assert (bx - cx) * (dy - cy) == (by - cy) * (dx - cx)  # B lies on CD
    assert (bx - mx) * (ay - cy) == (by - my) * (ax - cx)  # MB || AC
    assert {tuple(segment) for segment in construction["segments"]} == {
        ("A", "C"), ("C", "D"), ("D", "A"), ("M", "B")
    }


def test_all_210_linked_variants_cover_ordered_pairs_and_independently_recompute():
    pools = _pools()
    set_ids = {sub: set() for sub in SUBS}
    for sub, pool in pools.items():
        assert pool["pool_id"] == f"2024_P2_Q{sub}_S7"
        variants = pool["variants"]
        assert len(variants) == 30
        assert len({item["variant_question"] for item in variants}) == 30
        assert [
            (item["parameters"]["scale_a"], item["parameters"]["scale_b"])
            for item in variants
        ] == list(PAIR_GRID)
        for index, ((a, b), item) in enumerate(zip(PAIR_GRID, variants), 1):
            assert item["source_year"] == 2024
            assert item["source_paper"] == "P2"
            assert item["source_question_id"] == "2024_P2_Q3"
            assert item["source_subquestion"] == sub
            assert item["skill_id"] == SKILLS[sub]
            assert validate_variant_identity(
                item, year=2024, paper="P2", subquestion=sub, skill_id=SKILLS[sub]
            ) is None
            assert item["variant_set_id"] == f"2024_P2_Q3_LINKED_{index:02d}"
            set_ids[sub].add(item["variant_set_id"])
            p = item["parameters"]
            expected_c = [-9 * a, 0]
            expected_d = [3 * a, -9 * b]
            expected_b = [-a, -6 * b]
            assert p["C"] == expected_c
            assert p["D"] == expected_d
            if sub in {"3.3", "3.5"}:
                assert p["B"] == expected_b
            if "B" in p:
                assert p["B"] == expected_b
            slope = Fraction(-9 * b, 12 * a)
            dc = 3 * math.sqrt(16 * a * a + 9 * b * b)
            db = math.sqrt(16 * a * a + 9 * b * b)
            if sub == "3.1":
                match = re.fullmatch(r"m_DC\s*=\s*([+-]?\d+)\s*/\s*(\d+)", item["expected_answer"])
                assert match and Fraction(int(match.group(1)), int(match.group(2))) == slope
            elif sub == "3.2":
                match = re.fullmatch(
                    r"y\s*=\s*([+-]?\d+)\s*/\s*(\d+)\s*x\s*([+-]?\d+)\s*/\s*(\d+)",
                    item["expected_answer"],
                )
                assert match
                actual_slope = Fraction(int(match.group(1)), int(match.group(2)))
                actual_intercept = Fraction(int(match.group(3)), int(match.group(4)))
                assert actual_slope == slope
                assert actual_intercept == Fraction(-27 * b, 4)
            elif sub == "3.3":
                assert item["expected_answer"].replace(" ", "") == f"k={-6*b}"
                assert p["official_mark_total"] == 1
            elif sub == "3.4":
                assert math.isclose(math.hypot(12 * a, -9 * b), dc)
                assert p["radicand"] == 16 * a * a + 9 * b * b
                assert item["expected_answer"] == f"DC=3sqrt({p['radicand']}) units"
            elif sub == "3.5":
                assert math.isclose(db / dc, 1 / 3)
                assert p["DB"] == f"sqrt({16*a*a+9*b*b})"
                assert p["DC"] == f"3sqrt({16*a*a+9*b*b})"
                assert item["expected_answer"].replace(" ", "") == "DB/DC=1/3"
            elif sub == "3.6":
                mx, my = p["M"]
                assert (mx, my) == (a, 8 * a - 9 * b)
                ac = (6 * a, 24 * a - 9 * b)
                mb = (-2 * a, 3 * b - 8 * a)
                assert Fraction(mb[0], ac[0]) == Fraction(-1, 3)
                assert Fraction(mb[1], ac[1]) == Fraction(-1, 3)
                assert Fraction(2 * a, 6 * a) == Fraction(1, 3)  # DM/DA
                assert Fraction(1, 3) ** 2 == Fraction(1, 9)
                assert item["expected_answer"] == "Area(MBD)/Area(ACD)=1/9"
            elif sub == "3.7":
                a_x, a_y = -3 * a, 24 * a - 9 * b
                nd = math.hypot(3 * a, 12 * a)
                ad = math.hypot(a_x - 3 * a, a_y + 9 * b)
                assert p["A"] == [a_x, a_y]
                assert p["midpoint_N"] == [0, 12 * a - 9 * b]
                assert p["t"] == 6 * a
                assert p["AD_length"] == f"6*{a}*sqrt(17)"
                assert p["ND_length"] == f"3*{a}*sqrt(17)"
                assert p["other_intersection_x"] == 9 * a
                assert Fraction(a_y - (-9 * b), a_x - 3 * a) == -4
                assert math.isclose(ad, 6 * a * math.sqrt(17))
                assert math.isclose(nd, ad / 2)
                assert f"t=6*{a}" in item["additional_alternative_working"][1]
                assert f"AD=6*{a} sqrt(17)" in item["variant_question"]
                for x in (9 * a, -3 * a):
                    y = -4 * x + 12 * a - 9 * b
                    assert (x - 3 * a) ** 2 + (y + 9 * b) ** 2 == 612 * a * a
                assert item["expected_answer"] == f"A({a_x}; {a_y})"
                assert "midpoint" in item["alternative_working"][3].lower()
            else:
                raise AssertionError(f"unexpected Q3 subquestion: {sub}")
        assert len(set_ids[sub]) == 30
    expected_sets = {f"2024_P2_Q3_LINKED_{i:02d}" for i in range(1, 31)}
    assert all(set_ids[sub] == expected_sets for sub in SUBS)
    assert pools["3.3"]["variants"][0]["parameters"]["B"] == [-2, -6]
    assert pools["3.5"]["variants"][0]["parameters"]["B"] == [-2, -6]
    assert pools["3.7"]["variants"][0]["parameters"]["A"] == [-6, 39]


def test_official_and_equivalent_practice_methods_receive_declared_marks():
    for sub, pool in _pools().items():
        for item in pool["variants"]:
            scheme = item["step_scheme"]
            official = grade_steps_inline(scheme, item["demonstration"].splitlines())
            alternative = grade_steps_inline(scheme, item["alternative_working"])
            assert official["awarded_marks"] == official["total_marks"] == OFFICIAL_MARKS[sub]
            assert alternative["awarded_marks"] == alternative["total_marks"] == OFFICIAL_MARKS[sub]
            groups = sorted({step["method_group"] for step in scheme})
            assert "A" in groups and "B" in groups
            for group in groups:
                assert sum(step["marks"] for step in scheme if step["method_group"] == group) == OFFICIAL_MARKS[sub]
            if sub == "3.7":
                assert item["additional_alternative_working"]
                vector = grade_steps_inline(scheme, item["additional_alternative_working"])
                assert vector["awarded_marks"] == vector["total_marks"] == 6


def test_dbe_evidence_is_not_promoted_to_unsupported_live_diagnosis():
    playbook = _read(ROOT / "data/processed/tutor/playbooks/2024_P2_Q3.json")
    for sub in SUBS:
        item = playbook["subquestions"][sub]
        objective_id = item["teaching_objective_ids"][0]
        objective_file = objective_id.removesuffix("_V1") + ".json"
        objective = _read(ROOT / "data/processed/tutor/teaching_objectives" / objective_file)
        assert objective["trigger_misconception"] is None
        assert objective["dbe_source"]["source_section"] == "errors"
        assert "not recorded" in objective["dbe_source"]["page_reference_status"]
        assert "hypothetical" in objective["authoring_note"].lower()
    result = diagnose(
        "analytical_geom.gradient", "m=-4/3", "m=-3/4",
        prompt="Calculate the gradient of DC using D(3;-9) and C(-9;0).",
        question_id="2024_P2_Q3.1",
        learner_lines=["m=(3-(-9))/((-9)-0)=-4/3"],
    )
    # This explicit coordinate swap is covered by an existing generic
    # Analytical Geometry rule. No new P2-Q3 trigger was authored above.
    assert result.misconception_id == "M_AGEO_GRADIENT_SWAP"
    correct = diagnose(
        "analytical_geom.gradient", "m=-3/4", "m=-3/4",
        prompt="Calculate the gradient of DC using D(3;-9) and C(-9;0).",
        question_id="2024_P2_Q3.1",
        learner_lines=["m=(-9-0)/(3-(-9))=-3/4"],
    )
    assert correct.misconception_id is None


def test_cli_rejects_unvalidated_pools_and_q3_loader_identity_is_present():
    problems = {item.problem_id: item for item in load_year_questions(2024, paper="P2")}
    question = problems["2024_P2_Q3.1"]
    assert question.skill_id == SKILLS["3.1"]
    # A new pool is not learner-facing until protected integration validation
    # records its exact file hash and PASS evidence in the completion ledger.
    assert _load_variant_pool_for_problem(question, "3.1") == []


@pytest.mark.xfail(strict=True, reason="Integrator-owned shared step-mark CSV has 2 marks for official one-mark Q3.3; source correction is pending.")
def test_shared_q33_step_mark_total_matches_printed_official_total():
    steps = load_steps(question_id="2024_P2_Q3.3")["2024_P2_Q3.3"]
    assert sum(step["marks"] for step in steps) == 1
