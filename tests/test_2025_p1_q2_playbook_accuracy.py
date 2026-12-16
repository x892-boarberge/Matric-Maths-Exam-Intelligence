from __future__ import annotations

import hashlib
import json
from fractions import Fraction
from pathlib import Path

from src.tutor.diagnosis import diagnose
from src.tutor.question_loader import load_year_questions
from src.tutor.step_grader import load_steps


ROOT = Path(__file__).resolve().parents[1]
PLAYBOOK_PATH = ROOT / "data/processed/tutor/playbooks/2025_P1_Q2.json"
MEMO_MARKS_PATH = ROOT / "data/processed/memo_step_marks/memo_step_marks_2025_P1.csv"


def _playbook() -> dict:
    return json.loads(PLAYBOOK_PATH.read_text(encoding="utf-8"))


def test_2025_p1_q2_worked_mathematics_matches_the_anchor_and_mark_rows():
    playbook = _playbook()
    subs = playbook["subquestions"]

    assert playbook["source"]["exam_printed_page"] == 3
    assert playbook["source"]["memo_printed_pages"] == [5, 6]
    assert (ROOT / playbook["source"]["exam_file"]).is_file()
    assert (ROOT / playbook["source"]["memo_file"]).is_file()
    exam_hash = hashlib.sha256((ROOT / playbook["source"]["exam_file"]).read_bytes()).hexdigest().upper()
    memo_hash = hashlib.sha256((ROOT / playbook["source"]["memo_file"]).read_bytes()).hexdigest().upper()
    assert exam_hash == playbook["source"]["exam_sha256"]
    assert memo_hash == playbook["source"]["memo_sha256"]
    exam_ocr = (ROOT / "data/processed/ocr/text/2025_nov_p1_exam_maths_ocr.txt").read_text(encoding="utf-8")
    assert "QUESTION 2" in exam_ocr
    assert "2.1.3 Calculate the sum of the infinite series." in exam_ocr
    assert "2.2.2 Calculate the value of k." in exam_ocr

    # Verify the anchor values independently with exact arithmetic.
    t = -2
    terms = (t + 10, t - 2, t + 4)
    assert terms == (8, -4, 2)
    assert Fraction(terms[1], terms[0]) == Fraction(terms[2], terms[1]) == Fraction(-1, 2)
    assert 8 * Fraction(-1, 2) ** 24 == Fraction(1, 2**21)
    ratio = Fraction(-1, 2)
    assert abs(ratio) < 1
    assert Fraction(8, 1) / (1 - ratio) == Fraction(16, 3)
    assert (4 * 14 - 1) - (4 * 6 - 1) == 32

    k = 21
    n = 117 - k + 1
    first, last = 4 * k - 1, 4 * 117 - 1
    assert (n, first, last) == (97, 83, 467)
    assert Fraction(n, 2) * (first + last) == 26675
    assert Fraction(117, 2) * (2 * 3 + 116 * 4) == 27495
    assert Fraction(20, 2) * (2 * 3 + 19 * 4) == 820
    assert 27495 - 26675 == 820
    assert 2 * k**2 - 3 * k - 819 == 0
    assert (2 * k + 39) * (k - 21) == 0
    assert Fraction(-39, 2).denominator != 1

    assert "T_25=8(-1/2)^24" in subs["2.1.2"]["demonstration"]
    sum_working = subs["2.1.3"]["demonstration"].replace(" ", "")
    assert "S_inf=a/(1-r)" in sum_working
    assert sum_working.endswith("=16/3.")
    assert "118-k" in subs["2.2.2"]["demonstration"]
    assert "Method C" in subs["2.2.2"]["demonstration"]

    # The totals and alternatives here are derived from the normalized official
    # memorandum rows; alternative method groups are not additive.
    rows_by_qid = load_steps(MEMO_MARKS_PATH)
    expected_method_totals = {
        "2025_P1_Q2.1.1": {"A": 3},
        "2025_P1_Q2.1.2": {"A": 3, "B": 3},
        "2025_P1_Q2.1.3": {"A": 2},
        "2025_P1_Q2.2.1": {"A": 2},
        "2025_P1_Q2.2.2": {"A": 5, "C": 5},
    }
    assert sum(next(iter(totals.values())) for totals in expected_method_totals.values()) == playbook["total_marks"]
    for sub, expected in expected_method_totals.items():
        actual = {
            method: sum(row["marks"] for row in rows_by_qid[sub] if row["method_group"] == method)
            for method in {row["method_group"] for row in rows_by_qid[sub]}
        }
        assert actual == expected

    assert "2 marks total" in subs["2.1.3"]["memo_marks"][0]
    assert "not a separate mark" in subs["2.1.3"]["memo_marks"][1]
    assert "Methods A and B are alternatives" in " ".join(subs["2.1.2"]["memo_marks"])
    assert "alternatives, not cumulative" in " ".join(subs["2.2.2"]["memo_marks"])
    for entry in subs.values():
        assert "free mark" not in " ".join(entry["memo_marks"]).lower()
        assert "lose a mark" not in " ".join(entry["memo_marks"]).lower()


def test_2025_p1_q2_empty_work_stays_missing_evidence():
    playbook = _playbook()
    problems = {
        problem.problem_id: problem
        for problem in load_year_questions(2025, paper="P1")
        if problem.problem_id in {item["question_id"] for item in playbook["subquestions"].values()}
    }
    assert set(problems) == {item["question_id"] for item in playbook["subquestions"].values()}
    assert "missing evidence" in playbook["diagnostic_note"].lower()

    for entry in playbook["subquestions"].values():
        assert "missing evidence" in entry["missing_work_policy"].lower()
        problem = problems[entry["question_id"]]
        result = diagnose(
            problem.skill_id,
            "",
            problem.expected_answer,
            prompt=problem.prompt,
            question_id=problem.problem_id,
            learner_lines=[],
        )
        assert result.misconception_id is None, entry["question_id"]


def test_2025_p1_q2_playbook_points_to_existing_objectives():
    playbook = _playbook()
    objective_dir = ROOT / "data/processed/tutor/teaching_objectives"
    objective_ids = {
        json.loads(path.read_text(encoding="utf-8")).get("objective_id")
        for path in objective_dir.glob("TO_2025_P1_Q2_*.json")
    }
    for entry in playbook["subquestions"].values():
        assert entry["question_id"]
        assert entry["skill_id"]
        assert set(entry["teaching_objective_ids"]) <= objective_ids

