from __future__ import annotations

import hashlib
import json
import math
from fractions import Fraction
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
TEMPLATES = ROOT / "data/processed/tutor/question_templates"
PLAYBOOKS = ROOT / "data/processed/tutor/playbooks"
OBJECTIVES = ROOT / "data/processed/tutor/teaching_objectives"
EXAM = ROOT / "data/raw/exams/2021_nov_p2_exam_maths.pdf"
MEMO = ROOT / "data/raw/memos/2021_nov_p2_memo_maths.pdf"
EXAM_SHA = "1054BD93001C333EBE55775F6E8D7F3F19FE2C989E84EA91EA301230C4795ACA"
MEMO_SHA = "3B91FE0382A7388787AAA361E06384ED8C6C4C9AD6AC2C75DA30C4DDC20DE69C"
EXPECTED = {
    "Q1": ({"1.1.1", "1.1.2", "1.1.3", "1.2", "1.3.1", "1.3.2"}, 10, [3], [3]),
    "Q2": ({"2.1", "2.2", "2.3", "2.4"}, 10, [4], [4]),
    "Q3": ({"3.1.1", "3.1.2", "3.2", "3.3.1", "3.3.2", "3.3.3", "3.4.1", "3.4.2a", "3.4.2b"}, 24, [5], [5, 6, 7]),
}


def read(path: Path):
    return json.loads(path.read_text(encoding="utf-8"))


def digest(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest().upper()


def test_source_identity_question_coverage_marks_and_draft_status():
    assert digest(EXAM) == EXAM_SHA
    assert digest(MEMO) == MEMO_SHA
    for q, (numbers, total, exam_pages, memo_pages) in EXPECTED.items():
        template = read(TEMPLATES / f"template_2021_P2_{q}.json")
        play = read(PLAYBOOKS / f"2021_P2_{q}.json")
        by_n = {row["n"]: row for row in template["subquestions"]}
        assert set(by_n) == numbers == set(play["subquestions"])
        assert sum(row["marks"] for row in by_n.values()) == total
        assert sum(row["marks"] for row in play["subquestions"].values()) == total
        assert play["question_marks_source_total"] == total
        for source in (play["source"],):
            assert source["exam_sha256"] == EXAM_SHA
            assert source["memo_sha256"] == MEMO_SHA
            assert source["exam_printed_pages"] == exam_pages
            assert source["memo_printed_pages"] == memo_pages
        assert play["content_status"] == "draft_formative_only"
        assert play["independent_review_status"] == "pending"
        assert "Independent" in play["mathematical_verification"]
        for n, item in play["subquestions"].items():
            assert item["question_id"] == f"2021_P2_Q{n}"
            assert item["marks"] == by_n[n]["marks"]
            assert item["skill_id"] == by_n[n]["skill_id"]
            assert item["expected"] and item["demonstration"]
            assert item["official_memo_methods"] and item["memo_marks"]
            assert item["dbe_diagnostic"]["use_boundary"]
            assert item["diagnosis_contract"]["missing_evidence"]
            for objective_id in item["teaching_objective_ids"]:
                obj = read(OBJECTIVES / f"{objective_id.removesuffix('_V1')}.json")
                assert obj["objective_id"] == objective_id
                assert obj["question_id"] == item["question_id"]
                assert obj["skill_id"] == item["skill_id"]
                assert obj["trigger_misconception"] is None
                assert obj["lesson"]["probe"]["expected"]
                assert obj["diagnostic_boundary"]


def test_independent_author_calculation_anchors():
    bread = [10, 11, 13, 14, 14, 15, 16, 18, 18, 19, 19, 20, 21, 35, 35, 37, 40, 41]
    mean = sum(bread) / len(bread)
    population_sd = math.sqrt(sum((x - mean) ** 2 for x in bread) / len(bread))
    assert sum(bread) == 396
    assert mean == 22
    assert round(population_sd, 4) == 10.1708
    assert sum(x > mean + population_sd for x in bread) == 5
    assert (bread[0], 14, (18 + 19) / 2, 35, bread[-1]) == (10, 14, 18.5, 35, 41)

    x = [26, 32, 36, 28, 40, 33, 29, 34, 27, 30]
    y = [48, 30, 26, 44, 23, 32, 39, 29, 42, 33]
    xbar, ybar = sum(x) / len(x), sum(y) / len(y)
    sxx = sum((u - xbar) ** 2 for u in x)
    sxy = sum((u - xbar) * (v - ybar) for u, v in zip(x, y))
    syy = sum((v - ybar) ** 2 for v in y)
    b = sxy / sxx
    a = ybar - b * xbar
    r = sxy / math.sqrt(sxx * syy)
    assert (sum(x), sum(y)) == (315, 346)
    assert math.isclose(sxx, 172.5, abs_tol=1e-10)
    assert math.isclose(sxy, -306.0, abs_tol=1e-10)
    assert math.isclose(syy, 612.4, abs_tol=1e-10)
    assert math.isclose(a, 90.47826086956522, abs_tol=1e-10)
    assert math.isclose(b, -1.773913043478261, abs_tol=1e-10)
    assert math.isclose(a + b * 38, 23.06956521739131, abs_tol=1e-10)
    assert math.isclose(r, -0.9415, abs_tol=0.001)

    assert Fraction(0 - (-2), 12 - 4) == Fraction(1, 4)
    assert round(math.tan(math.radians(81.87)), 0) == 7
    assert Fraction(-2 - 10, 4 - (-2)) == -2
    assert round(180 + math.degrees(math.atan(-2)) - 81.87, 2) == 34.70
    assert Fraction((-2) + 12, 2) == 5
    assert Fraction(10 + 0, 2) == 5
    assert (16 - 12) ** 2 + 16**2 == 272
    assert (12 - (-4)) ** 2 + (0 - (-4)) ** 2 == 272
    assert Fraction(-4 - 0, -4 - 12) == Fraction(1, 4)


def test_visual_contracts_and_documented_source_conflicts():
    q1 = read(PLAYBOOKS / "2021_P2_Q1.json")
    assert "Graph B" in q1["subquestions"]["1.3.1"]["expected"]
    assert "IQR=21" in q1["subquestions"]["1.3.1"]["expected"]
    q2 = read(PLAYBOOKS / "2021_P2_Q2.json")
    assert q2["source_data"]["pairs"] == [
        [26, 48], [32, 30], [36, 26], [28, 44], [40, 23],
        [33, 32], [29, 39], [34, 29], [27, 42], [30, 33],
    ]
    assert "Do not join points" in q2["subquestions"]["2.1"]["demonstration"]
    assert "23.07" in q2["subquestions"]["2.3"]["expected"]
    assert "23.22" in q2["subquestions"]["2.3"]["expected"]
    assert "unresolved" in q2["subquestions"]["2.3"]["marking_status"]

    q3 = read(PLAYBOOKS / "2021_P2_Q3.json")
    assert "B,C,E are collinear" in q3["source_interpretation_notes"][3]
    assert q3["subquestions"]["3.2"]["question_id"] == "2021_P2_Q3.2"
    assert q3["subquestions"]["3.3.3"]["expected"] == "M=(5,5), midpoint of AE."
    assert q3["subquestions"]["3.4.2a"]["marks"] == 2
    template = read(TEMPLATES / "template_2021_P2_Q3.json")
    midpoint = next(row for row in template["subquestions"] if row["n"] == "3.3.3")
    assert midpoint["expected_fn"] == "Midpoint of AE = (5; 5)"
    assert midpoint["marks"] == 2

    # These discrepancies are explicitly kept out of the shared active step-mark file.
    manifest = read(ROOT / "docs/content-reviews/2021_P2_Q1_Q3_source_manifest.json")
    conflicts = {row["question_id"]: row for row in manifest["shared_step_mark_discrepancies"]}
    assert conflicts["2021_P2_Q2.3"]["paper_memo_marks"] == 2
    assert conflicts["2021_P2_Q3.3.1"]["paper_memo_marks"] == 2
    assert conflicts["2021_P2_Q3.3.3"]["paper_memo_marks"] == 2
    assert conflicts["2021_P2_Q3.4.2a"]["paper_memo_marks"] == 2


def test_ten_source_faithful_variants_have_individual_two_mark_blueprints():
    pool_path = ROOT / "data/processed/tutor/variant_pools/2021_P2_Q3.1.1_pool.json"
    pool = read(pool_path)
    assert pool["content_status"] == "draft_formative_only"
    assert pool["assessment_eligibility"] == "FORMATIVE_ONLY"
    assert pool["formal_mastery_eligible"] is False
    assert pool["independent_math_review_status"] == "pending"
    variants = pool["variants"]
    assert len(variants) == 10
    assert len({row["variant_id"] for row in variants}) == 10
    for row in variants:
        assert row["source_year"] == 2021
        assert row["source_paper"] == "P2"
        assert row["source_question_id"] == "2021_P2_Q3"
        assert row["source_subquestion"] == "3.1.1"
        assert row["skill_id"] == "analytical.gradient"
        assert row["examiner_fingerprint"]["official_question_id"] == "2021_P2_Q3.1.1"
        assert sum(step["marks"] for step in row["step_scheme"]) == 2
        c, e = row["coordinates"]["C"], row["coordinates"]["E"]
        actual = Fraction(e["y"] - c["y"], e["x"] - c["x"])
        assert actual == Fraction(row["expected_answer"])
        assert sum(step["mark"] for step in row["mark_blueprint"]) == 2
        assert row["formal_mastery_eligible"] is False

    recovery = ROOT / "reports/quality-gates/content-recovery/2021_P2_Q1_Q3/template_2021_P2_Q3.pre-authoring.json"
    assert digest(recovery) == "04A35BBEED1A4555BCBB740CFDD55C6556A4ED0276E1571692FDF24AC9CF6443"
    assert digest(TEMPLATES / "template_2021_P2_Q3.json") != digest(recovery)
