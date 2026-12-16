from __future__ import annotations

import csv
import hashlib
import json
import math
from fractions import Fraction
from pathlib import Path

import pytest

from src.tutor.question_loader import load_year_questions
from src.tutor.step_grader import grade_steps_inline, load_steps
ROOT = Path(__file__).resolve().parents[1]


SUBS = ("10.1", "10.2.1", "10.2.2")
MARKS = {"10.1": 6, "10.2.1": 5, "10.2.2": 4}
SKILL = "euclidean.prop_theorem"
EXPECTED = {
    "10.1": "RA/AS=RB/BT",
    "10.2.1": "OR:WS=1:2",
    "10.2.2": "PT=25 units",
}
EXAM_SHA256 = "959FACFEE1BC34C11D828AB6451C110E077903527AA1B3121F9C4672B790ADAF"
MEMO_SHA256 = "AEBC7356C0B94A4DBB7EA1637A3DFED5654A610CBED30991D50097D6374DB831"
OBJECTIVE_FILES = {
    "10.1": "TO_2024_P2_Q10_10_1_AREA_PROOF.json",
    "10.2.1": "TO_2024_P2_Q10_10_2_1_MIDPOINT_RATIO.json",
    "10.2.2": "TO_2024_P2_Q10_10_2_2_PARALLEL_RATIO_LENGTH.json",
}


def _read(path):
    return json.loads(path.read_text(encoding="utf-8"))


def _playbook():
    return _read(ROOT / "data/processed/tutor/playbooks/2024_P2_Q10.json")


def _pool(sub):
    return _read(ROOT / "data/processed/tutor/variant_pools" / f"2024_P2_Q{sub}_pool.json")


def _diagnostic_row(sub):
    path = ROOT / "data/processed/diagnostics/diagnostic_errors_v9.csv"
    with path.open(newline="", encoding="utf-8-sig") as stream:
        return next(row for row in csv.DictReader(stream)
                    if row["year"] == "2024" and row["paper"] == "P2"
                    and row["question_number"] == "10" and row["subquestion_ref"] == sub
                    and row["source_section"] == "errors" and row["source"] == "DBE diagnostic")


def test_q10_official_source_provenance_diagrams_and_mark_totals():
    playbook = _playbook()
    exam = ROOT / "data/raw/exams/2024_nov_p2_exam_maths.pdf"
    memo = ROOT / "data/raw/memos/2024_nov_p2_memo_maths.pdf"
    assert exam.is_file() and memo.is_file()
    assert hashlib.sha256(exam.read_bytes()).hexdigest().upper() == EXAM_SHA256
    assert hashlib.sha256(memo.read_bytes()).hexdigest().upper() == MEMO_SHA256
    assert playbook["source"]["exam_printed_page"] == 12
    assert playbook["source"]["memo_printed_pages"] == [20, 21, 22]
    assert playbook["total_marks"] == sum(MARKS.values()) == 15
    assert {sub: playbook["subquestions"][sub]["memo_marks_total"] for sub in SUBS} == MARKS
    assert {sub: playbook["subquestions"][sub]["expected"] for sub in SUBS} == EXPECTED
    assert "AB parallel to ST" in playbook["source_question_text"]
    assert "OV:OT=1:4" in playbook["source_question_text"]
    d10 = playbook["diagram_review"]["10.1"]
    assert "AB parallel ST (also indicated by matching arrow marks)" in d10["parallel"]
    assert d10["measurement_or_scale_inference"] == "none"
    d102 = playbook["diagram_review"]["10.2"]
    assert "OR perpendicular PS (explicitly stated and shown with a right-angle marker)" in d102["perpendicular"]
    assert "OV:OT=1:4 (explicitly stated)" in d102["ratio"]
    assert d102["measurement_or_scale_inference"] == "none"
    assert playbook["source"]["source_page_visual_review"]["copied_or_modified"] is False


def test_q101_area_proof_is_independently_consistent():
    q = _playbook()["subquestions"]["10.1"]
    assert len(q["memo_marks"]) == MARKS["10.1"]
    assert "h1" in q["demonstration"] and "h2" in q["demonstration"]
    assert "perpendicular" in q["demonstration"]
    # Parallel-line similarity forces x/(x+y)=u/(u+v), hence x/y=u/v.
    for x, y, scale in ((2, 3, 4), (5, 7, 3), (11, 9, 2)):
        u, v = x * scale, y * scale
        assert Fraction(x, x + y) == Fraction(u, u + v)
        assert Fraction(x, y) == Fraction(u, v)
    unlisted = q["mathematically_valid_unlisted_methods"][0]
    assert "mathematically_valid" in unlisted["verification_status"]
    assert "No separate official mark allocation" in unlisted["scoring_status"]


def test_q1021_midpoint_proof_and_official_alternatives():
    q = _playbook()["subquestions"]["10.2.1"]
    assert len(q["official_methods"]) == 3
    assert [m["status"] for m in q["official_methods"]] == [
        "official_memo_method", "official_memo_alternative", "official_memo_alternative"
    ]
    # Exact synthetic unit-circle check: P=(0,1), W=(0,-1), S=(3/5,4/5), R is the chord midpoint.
    px, py, wx, wy, sx, sy = 0.0, 1.0, 0.0, -1.0, 0.6, 0.8
    rx, ry = (px + sx) / 2, (py + sy) / 2
    or_length = math.hypot(rx, ry)
    ws_length = math.hypot(sx - wx, sy - wy)
    chord = (sx - px, sy - py)
    assert math.isclose((rx, ry)[0] * chord[0] + (rx, ry)[1] * chord[1], 0.0, abs_tol=1e-12)
    assert math.isclose(or_length / ws_length, 0.5, abs_tol=1e-12)
    assert q["expected"] == "OR:WS=1:2"


def test_q1022_source_chain_uses_the_correct_intercepted_segments():
    ov_to_ot = Fraction(1, 4)
    ov_to_vt = ov_to_ot / (1 - ov_to_ot)
    rs_to_st = ov_to_vt
    st = 15
    rs = rs_to_st * st
    pr = rs
    pt = pr + rs + st
    assert ov_to_vt == rs_to_st == Fraction(1, 3)
    assert rs == 5 and pr == 5 and pt == 25
    q = _playbook()["subquestions"]["10.2.2"]
    assert q["expected"] == "PT=25 units"
    assert "PT/PS" not in q["demonstration"]
    assert "OV/VT=RS/ST=1/3" in q["demonstration"]
    assert "PR=RS=5" in q["demonstration"]


def test_q10_exact_year_pools_are_unique_draft_only_and_math_checked():
    problems = {q.problem_id: q for q in load_year_questions(2024, paper="P2")}
    for sub in SUBS:
        pool = _pool(sub)
        assert pool["activation_status"] == "draft_only_pending_P2_completion_ledger_approval"
        assert pool["source"]["official_marks"] == MARKS[sub]
        assert len(pool["variants"]) == 30
        assert problems[f"2024_P2_Q{sub}"].skill_id == SKILL
        seen = set()
        for item in pool["variants"]:
            assert item["source_year"] == 2024
            assert item["source_paper"] == "P2"
            assert item["source_question_id"] == "2024_P2_Q10"
            assert item["source_subquestion"] == sub
            assert item["skill_id"] == SKILL
            assert item["source_year"] == 2024 and item["source_paper"] == "P2"
            assert item["source_subquestion"] == sub and item["skill_id"] == SKILL
            assert item["variant_id"] not in seen
            seen.add(item["variant_id"])
            assert sum(step["marks"] for step in item["step_scheme"]) == MARKS[sub]
            score = grade_steps_inline(item["step_scheme"], item["demonstration"].splitlines())
            assert score["awarded_marks"] == score["total_marks"] == MARKS[sub], (sub, item["variant_id"], score)
            assert "scale" in item["diagram_status"].lower()
        assert pool["variants"][0]["parameters"]["source_variant"] is True


def test_q10_objectives_preserve_diagnostic_provenance_and_no_false_trigger():
    playbook = _playbook()
    for sub in SUBS:
        item = playbook["subquestions"][sub]
        objective_id = item["teaching_objective_ids"][0]
        objective = _read(ROOT / "data/processed/tutor/teaching_objectives" / OBJECTIVE_FILES[sub])
        row = _diagnostic_row(sub)
        assert objective["objective_id"] == objective_id
        assert objective["question_id"] == f"2024_P2_Q{sub}"
        assert objective["skill_id"] == SKILL
        assert objective["trigger_misconception"] is None
        assert objective["dbe_source"]["subquestion_ref"] == sub
        assert objective["dbe_source"]["page_reference_status"] == "not recorded in processed row"
        assert row["source"] == "DBE diagnostic"
        assert row["error_text"].strip()
        evidence = item["common_error_evidence"]
        assert evidence["diagnostic_row_lookup"] == {
            "year": "2024", "paper": "P2", "question_number": "10",
            "subquestion_ref": sub, "source_section": "errors", "source": "DBE diagnostic"
        }
        assert "hypothetical" in evidence["example_status"]
        assert "No stable row ID" in evidence["diagnostic_row_identity_status"]
        assert "source_row_id" not in evidence
        assert len(item["hint_ladder"]) == 3


@pytest.mark.xfail(strict=True, reason="Integrator-owned memo_answers_2024_P2.csv has Q10.1 at 4 marks; official memo p20 assigns 6.")
def test_shared_q101_answer_row_matches_official_mark_total():
    path = ROOT / "data/processed/memo_answers/memo_answers_2024_P2.csv"
    with path.open(newline="", encoding="utf-8-sig") as stream:
        row = next(r for r in csv.DictReader(stream)
                   if r["year"] == "2024" and r["paper"] == "P2"
                   and r["question_number"] == "10" and r["subquestion_ref"] == "10.1")
    assert int(row["marks"]) == MARKS["10.1"]


@pytest.mark.xfail(strict=True, reason="Integrator-owned proof-step rows are keyed as 2024_P2_Q10.2; official subquestion identity is 2024_P2_Q10.2.1 with 5 marks.")
def test_shared_q1021_proof_rows_have_exact_subquestion_identity_and_total():
    qid = "2024_P2_Q10.2.1"
    steps = load_steps(question_id=qid)
    assert qid in steps
    assert sum(step["marks"] for step in steps[qid]) == MARKS["10.2.1"]