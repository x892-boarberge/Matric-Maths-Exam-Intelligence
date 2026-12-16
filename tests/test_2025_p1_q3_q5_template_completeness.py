import csv
import json
from pathlib import Path


ROOT = Path(__file__).resolve().parents[1]
TEMPLATE_DIR = ROOT / "data/processed/tutor/question_templates"


def _load_template(question_number):
    path = TEMPLATE_DIR / f"template_2025_P1_Q{question_number}.json"
    return json.loads(path.read_text(encoding="utf-8"))


def test_2025_p1_q3_to_q5_subquestion_coverage_and_memo_marks():
    # Question stems are on DBE exam pp. 4-6; memo allocations are on memo pp. 7-10.
    expected_marks = {
        "3": {"3.1": 2, "3.2": 3, "3.3": 3, "3.4": 2},
        "4": {"4.1": 1, "4.2": 1, "4.3": 2, "4.4": 1, "4.5": 3, "4.6": 2},
        "5": {"5.1": 1, "5.2": 1, "5.3.1": 2, "5.3.2": 2, "5.4": 3, "5.5": 6, "5.6": 3},
    }
    memo_path = ROOT / "data/processed/memo_step_marks/memo_step_marks_2025_P1.csv"
    with memo_path.open(encoding="utf-8-sig", newline="") as stream:
        rows = list(csv.DictReader(stream))

    for question_number, subquestions in expected_marks.items():
        template = _load_template(question_number)
        assert template["source"] == {"year": 2025, "paper": "P1", "qnum": question_number}
        template_rows = {item["n"]: item for item in template["subquestions"]}
        assert set(template_rows) == set(subquestions)
        for subquestion, mark_total in subquestions.items():
            assert template_rows[subquestion]["marks"] == mark_total
            memo_rows = [
                row for row in rows
                if row["question_id"] == f"2025_P1_Q{subquestion}"
                and row["method_group"] == "A"
            ]
            assert sum(int(row["marks"]) for row in memo_rows) == mark_total


def test_q4_6_and_q5_3_templates_contain_official_anchor_answers():
    q4 = {item["n"]: item for item in _load_template("4")["subquestions"]}
    q5 = {item["n"]: item for item in _load_template("5")["subquestions"]}

    assert all(value > 1 for sub in ("4.1", "4.3") for value in q4[sub]["ranges"]["base"])
    assert 3 in q4["4.1"]["ranges"]["base"] and 3 in q4["4.3"]["ranges"]["base"]
    assert q4["4.6"]["expected_fn"] == "0 < y < 3"
    assert q4["4.6"]["ranges"] == {}
    assert q4["4.6"]["skill_id"] == "functions.log.range"
    assert "h(x) = (1/3)^(x-5)" in " ".join(q4["4.6"]["steps"])
    assert "Range of y depends on base" not in " ".join(q4["4.6"]["steps"])

    assert q5["5.3.1"]["expected_fn"] == "3 < x <= 5"
    assert q5["5.3.2"]["expected_fn"] == "x < 1 or x > 5"
    assert all("see memo" not in q5[sub]["expected_fn"].lower() for sub in ("5.3.1", "5.3.2"))

    for question_number, subquestions in (("4", ("4.6",)), ("5", ("5.3.1", "5.3.2"))):
        playbook = json.loads(
            (ROOT / f"data/processed/tutor/playbooks/2025_P1_Q{question_number}.json").read_text(encoding="utf-8")
        )
        for subquestion in subquestions:
            entry = playbook["subquestions"][subquestion]
            assert entry["expected_answer"]
            assert entry["memo_marks"]
            assert entry["teaching_objective_ids"]


def test_q3_4_teaching_copy_and_objective_references_are_current():
    q3 = json.loads((ROOT / "data/processed/tutor/playbooks/2025_P1_Q3.json").read_text(encoding="utf-8"))
    q3_4 = q3["subquestions"]["3.4"]
    teaching_copy = " ".join(q3_4[key] for key in ("demonstration", "hack", "trap", "presentation"))
    assert "T_n=104" in q3_4["demonstration"]
    assert "n=35" in q3_4["demonstration"]
    assert "T_n = 30" not in teaching_copy
    assert "n = 9" not in teaching_copy

    for question_number in ("3", "4", "5"):
        playbook = json.loads(
            (ROOT / f"data/processed/tutor/playbooks/2025_P1_Q{question_number}.json").read_text(encoding="utf-8")
        )
        available_ids = set()
        for objective_path in (ROOT / "data/processed/tutor/teaching_objectives").glob(
            f"TO_2025_P1_Q{question_number}_*.json"
        ):
            objective = json.loads(objective_path.read_text(encoding="utf-8"))
            available_ids.add(objective["objective_id"])
        for entry in playbook["subquestions"].values():
            assert set(entry["teaching_objective_ids"]) <= available_ids
