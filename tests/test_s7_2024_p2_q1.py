from __future__ import annotations

import csv
import json
import math
import statistics
from pathlib import Path

import pytest

from src.tutor.step_grader import grade_steps_inline


ROOT = Path(__file__).resolve().parents[1]
SUBS = ("1.1", "1.2", "1.3", "1.4", "1.5", "1.6")
OFFICIAL_MARKS = {"1.1": 3, "1.2": 1, "1.3": 2, "1.4": 1, "1.5": 1, "1.6": 2}
OBJECTIVES = {
    "1.1": "TO_2024_P2_Q1_1_REGRESSION_LINE_V1",
    "1.2": "TO_2024_P2_Q1_2_CORRELATION_V1",
    "1.3": "TO_2024_P2_Q1_3_REGRESSION_PREDICTION_V1",
    "1.4": "TO_2024_P2_Q1_4_MEAN_Y_V1",
    "1.5": "TO_2024_P2_Q1_5_STANDARD_DEVIATION_TRANSLATION_V1",
    "1.6": "TO_2024_P2_Q1_6_MAXIMUM_REGRESSION_SHORTFALL_V1",
}
RUNTIME_SKILLS = {
    "1.1": "stats.regression.equation",
    "1.2": "stats.correlation.r",
    "1.3": "stats.regression.predict",
    "1.4": "stats.mean",
    "1.5": "stats.standard_deviation.invariance",
    "1.6": "stats.regression.outlier",
}


def _read(path: Path):
    return json.loads(path.read_text(encoding="utf-8"))


def _pool(sub: str):
    return _read(ROOT / "data/processed/tutor/variant_pools" / f"2024_P2_Q1.{sub[-1]}_pool.json")


def _regression(x_values, y_values):
    n = len(x_values)
    mean_x = sum(x_values) / n
    mean_y = sum(y_values) / n
    sxx = sum((x - mean_x) ** 2 for x in x_values)
    syy = sum((y - mean_y) ** 2 for y in y_values)
    sxy = sum((x - mean_x) * (y - mean_y) for x, y in zip(x_values, y_values))
    slope = sxy / sxx
    intercept = mean_y - slope * mean_x
    r = sxy / math.sqrt(sxx * syy)
    return intercept, slope, r


def _csv_rows(path: Path):
    with path.open(newline="", encoding="utf-8-sig") as stream:
        return list(csv.DictReader(stream))


def test_q1_source_pages_marks_and_official_answers():
    playbook = _read(ROOT / "data/processed/tutor/playbooks/2024_P2_Q1.json")
    template = _read(ROOT / "data/processed/tutor/question_templates/template_2024_P2_Q1.json")
    assert (ROOT / "data/raw/exams/2024_nov_p2_exam_maths.pdf").is_file()
    assert (ROOT / "data/raw/memos/2024_nov_p2_memo_maths.pdf").is_file()
    assert playbook["source"]["exam_printed_page"] == 3
    assert playbook["source"]["memo_printed_page"] == 3
    assert playbook["total_marks"] == sum(OFFICIAL_MARKS.values()) == 10
    assert {item["n"]: item["marks"] for item in template["subquestions"]} == OFFICIAL_MARKS
    assert set(playbook["subquestions"]) == set(SUBS)
    assert {sub: playbook["subquestions"][sub]["skill_id"] for sub in SUBS} == RUNTIME_SKILLS
    answer_rows = _csv_rows(ROOT / "data/processed/memo_answers/memo_answers_2024_P2.csv")
    answer_skills = {row["subquestion"]: row["skill_id"] for row in answer_rows if row["question_number"] == "1"}
    for sub in SUBS:
        if sub != "1.4":
            assert answer_skills[sub] == RUNTIME_SKILLS[sub]
    assert {sub: playbook["subquestions"][sub]["memo_marks_total"] for sub in SUBS} == OFFICIAL_MARKS
    assert playbook["source_diagram_review"]["review_status"].startswith("The original examination page")
    assert playbook["source_diagram_review"]["data_table"]["x_values"] == [34, 32, 40, 27, 33, 28, 27, 55, 39, 44, 30, 57, 28, 32, 31]
    assert playbook["source_diagram_review"]["data_table"]["y_values"] == [26, 21, 6, 20, 16, 26, 23, 7, 18, 14, 17, 8, 28, 25, 20]
    assert playbook["subquestions"]["1.1"]["expected"] == "ŷ = 39.46 − 0.59x"
    assert playbook["subquestions"]["1.2"]["expected"] == "r = −0.8"
    assert playbook["subquestions"]["1.3"]["expected"] == "22.35 push-ups per minute"
    assert playbook["subquestions"]["1.4"]["expected"] == "18.33 push-ups per minute"
    assert "stays the same" in playbook["subquestions"]["1.5"]["expected"]
    assert playbook["subquestions"]["1.6"]["expected"] == "10 additional push-ups per minute"


def test_q1_source_table_calculations_and_maximum_shortfall():
    playbook = _read(ROOT / "data/processed/tutor/playbooks/2024_P2_Q1.json")
    x_values = playbook["source_diagram_review"]["data_table"]["x_values"]
    y_values = playbook["source_diagram_review"]["data_table"]["y_values"]
    intercept, slope, r = _regression(x_values, y_values)
    assert sum(x_values) == 537
    assert sum(y_values) == 275
    assert sum(x_values) / len(x_values) == pytest.approx(35.8)
    assert sum(y_values) / len(y_values) == pytest.approx(18.3333333333)
    assert intercept == pytest.approx(39.4560012438)
    assert slope == pytest.approx(-0.5900186567)
    assert r == pytest.approx(-0.7979453714)
    assert round(39.46 - 0.59 * 29, 2) == 22.35
    assert round(sum(y_values) / len(y_values), 2) == 18.33
    assert max(39.46 - 0.59 * x - y for x, y in zip(x_values, y_values)) == pytest.approx(9.86, abs=0.01)
    assert (39.46 - 0.59 * 40) - 6 == pytest.approx(9.86, abs=0.01)
    assert 16 - 6 == 10
    assert "positive 0.8" not in playbook["subquestions"]["1.2"]["common_error_evidence"]["source_conflict"]


def test_q1_diagnostic_rows_and_objectives_keep_aggregate_provenance():
    playbook = _read(ROOT / "data/processed/tutor/playbooks/2024_P2_Q1.json")
    rows = _csv_rows(ROOT / "data/processed/diagnostics/diagnostic_errors_v9.csv")
    assert {"year", "paper", "question_number", "subquestion_ref", "source_section", "source"}.issubset(rows[0])
    assert "row_id" not in rows[0] and "page" not in rows[0]
    q1_rows = [row for row in rows if row["year"] == "2024" and row["paper"] == "P2" and row["question_number"] == "1" and row["source_section"] == "errors"]
    for sub in SUBS:
        item = playbook["subquestions"][sub]
        objective_path = ROOT / "data/processed/tutor/teaching_objectives" / f"{OBJECTIVES[sub]}.json"
        objective = _read(objective_path)
        assert objective["objective_id"] == OBJECTIVES[sub]
        assert objective["question_id"] == f"2024_P2_Q{sub}"
        assert objective["skill_id"] == RUNTIME_SKILLS[sub]
        assert objective["trigger_misconception"] is None
        assert "hypothetical" in objective["authoring_note"].lower()
        evidence = item["common_error_evidence"]
        assert evidence["diagnostic_row_identity_status"].lower().find("no stable row id") >= 0
        assert evidence["example_status"].startswith("hypothetical")
        if sub == "1.3":
            evidence_row = next(row for row in q1_rows if not row["subquestion_ref"] and "x = 29" in row["error_text"])
            assert objective["dbe_source"]["subquestion_ref"] == ""
        else:
            evidence_row = next(row for row in q1_rows if row["subquestion_ref"] == sub)
        lookup = {key: evidence_row[key] for key in ("year", "paper", "question_number", "subquestion_ref", "source_section", "source")}
        assert evidence["diagnostic_row_lookup"] == lookup
        assert objective["dbe_source"]["source_dataset"] == "data/processed/diagnostics/diagnostic_errors_v9.csv"
    assert "interchanged a and b" in playbook["subquestions"]["1.1"]["common_error_evidence"]["summary"]
    assert "mean of the x-values" in playbook["subquestions"]["1.4"]["common_error_evidence"]["summary"]
    assert "failed to subtract 6" in playbook["subquestions"]["1.6"]["common_error_evidence"]["summary"]
    assert "without a minus sign" in playbook["subquestions"]["1.2"]["common_error_evidence"]["summary"]


@pytest.mark.parametrize("sub", SUBS)
def test_q1_pool_has_30_distinct_exact_skill_variants_and_full_method_marks(sub):
    pool = _pool(sub)
    assert pool["activation_status"] == "draft_only_pending_P2_completion_ledger_approval"
    assert pool["source"]["exam_printed_page"] == 3
    assert pool["source"]["memo_printed_pages"] == [3]
    assert pool["source"]["subquestion"] == sub
    variants = pool["variants"]
    assert len(variants) == 30
    assert len({variant["variant_id"] for variant in variants}) == 30
    assert len({variant["variant_question"] for variant in variants}) == 30
    for variant in variants:
        assert variant["source_year"] == 2024
        assert variant["source_paper"] == "P2"
        assert variant["source_question_id"] == "2024_P2_Q1"
        assert variant["source_subquestion"] == sub
        assert variant["skill_id"] == RUNTIME_SKILLS[sub]
        assert sum(step["marks"] for step in variant["step_scheme"]) == OFFICIAL_MARKS[sub]
        score = grade_steps_inline(variant["step_scheme"], variant["demonstration"].splitlines())
        assert score["awarded_marks"] == score["total_marks"] == OFFICIAL_MARKS[sub], (variant["variant_id"], score)
        p = variant["parameters"]
        if sub in {"1.1", "1.2"}:
            intercept, slope, r = _regression(p["x_values"], p["y_values"])
            if sub == "1.1":
                assert p["expected_a"] == pytest.approx(intercept)
                assert p["expected_b"] == pytest.approx(slope)
                assert variant["expected_answer"].startswith("y_hat=")
            else:
                assert p["expected_r"] == pytest.approx(r)
                assert p["rounded_r"] == pytest.approx(round(r, 2))
                assert variant["expected_answer"] == f"r={p['rounded_r']:.2f}"
        elif sub == "1.3":
            expected = round(p["intercept"] + p["slope"] * p["x"], 2)
            assert p["expected_prediction"] == pytest.approx(expected)
            assert variant["expected_answer"] == f"y_hat={expected:.2f}"
        elif sub == "1.4":
            mean = sum(p["y_values"]) / p["n"]
            assert p["sum_y"] == sum(p["y_values"])
            assert p["expected_mean"] == pytest.approx(mean)
            assert variant["expected_answer"] == f"mean={p['rounded_mean']:.2f}"
        elif sub == "1.5":
            assert p["shifted_observations"] == [value + p["add_constant"] for value in p["observations"]]
            assert statistics.pstdev(p["observations"]) == pytest.approx(statistics.pstdev(p["shifted_observations"]))
            assert variant["expected_answer"] == "The standard deviation is unchanged."
        else:
            intercept, slope, _ = _regression(p["x_values"], p["observed_y"])
            assert p["least_squares_intercept"] == pytest.approx(intercept)
            assert p["least_squares_slope"] == pytest.approx(slope)
            gaps = [target - observed for target, observed in zip(p["target_y"], p["observed_y"])]
            assert max(gaps) == p["largest_shortfall"]
            assert gaps.count(p["largest_shortfall"]) == 1
            assert p["target_y_at_max"] - p["current_y"] == p["largest_shortfall"]
            assert variant["expected_answer"] == f"increase={p['largest_shortfall']}"


@pytest.mark.xfail(strict=True, reason="Integrator-owned memo_answers row 2024_P2_Q1.4 is mislabeled as a prediction at x=36; no shared mapping was changed.")
def test_shared_answer_map_q14_labels_the_official_mean_question():
    rows = _csv_rows(ROOT / "data/processed/memo_answers/memo_answers_2024_P2.csv")
    row = next(row for row in rows if row["question_number"] == "1" and row["subquestion"] == "1.4")
    assert "mean" in row["question_text_short"].lower()


@pytest.mark.xfail(strict=True, reason="Integrator-owned memo_step_marks row 2024_P2_Q1.4 is labeled Predicted value rather than mean; no shared marking row was changed.")
def test_shared_step_mark_q14_describes_a_mean():
    rows = _csv_rows(ROOT / "data/processed/memo_step_marks/memo_step_marks_2024_P2.csv")
    row = next(row for row in rows if row["question_id"] == "2024_P2_Q1.4")
    assert "mean" in row["step_description"].lower()


@pytest.mark.xfail(strict=True, reason="The shared runtime answer mapping identifies Q1.4 as stats.regression.predict, but the official question and authored content assess stats.mean.")
def test_shared_q14_skill_identity_matches_official_mean_content():
    rows = _csv_rows(ROOT / "data/processed/memo_answers/memo_answers_2024_P2.csv")
    row = next(row for row in rows if row["question_number"] == "1" and row["subquestion"] == "1.4")
    assert row["skill_id"] == RUNTIME_SKILLS["1.4"]
