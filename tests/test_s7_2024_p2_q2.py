from __future__ import annotations

import csv
import json
from decimal import Decimal, ROUND_HALF_UP
from pathlib import Path

import pytest


ROOT = Path(__file__).resolve().parents[1]
SUBS = ("2.1", "2.2", "2.3", "2.4", "2.5", "2.6")
MARKS = {"2.1": 1, "2.2": 1, "2.3": 2, "2.4": 2, "2.5": 2, "2.6": 2}
# Snapshot of Problem.skill_id values from the active main checkout's
# load_year_questions(2024, paper="P2"). The detached checkout's shared
# question template is left untouched by this Q2-only package.
SKILLS = {
    "2.1": "stats.median",
    "2.2": "stats.quartile",
    "2.3": "stats.iqr",
    "2.4": "stats.boxplot",
    "2.5": "stats.percentage",
    "2.6": "stats.interval",
}


def _read(path: Path):
    return json.loads(path.read_text(encoding="utf-8"))


def _playbook():
    return _read(ROOT / "data/processed/tutor/playbooks/2024_P2_Q2.json")


def _template():
    return _read(ROOT / "data/processed/tutor/question_templates/template_2024_P2_Q2.json")


def _pool(sub: str):
    part = sub.split(".", maxsplit=1)[1]
    return _read(ROOT / "data/processed/tutor/variant_pools" / f"2024_P2_Q2.{part}_pool.json")


def _csv_rows(path: Path):
    with path.open(encoding="utf-8-sig", newline="") as f:
        return list(csv.DictReader(f))


def _memo_answer(sub: str):
    return next(
        row
        for row in _csv_rows(ROOT / "data/processed/memo_answers/memo_answers_2024_P2.csv")
        if row["question_number"] == "2" and row["subquestion"] == sub
    )


def _memo_steps(sub: str):
    return [
        row
        for row in _csv_rows(ROOT / "data/processed/memo_step_marks/memo_step_marks_2024_P2.csv")
        if row["question_id"] == f"2024_P2_Q{sub}"
    ]


def test_q2_source_pages_template_and_official_mark_totals():
    playbook = _playbook()
    template = _template()
    assert (ROOT / "data/raw/exams/2024_nov_p2_exam_maths.pdf").is_file()
    assert (ROOT / "data/raw/memos/2024_nov_p2_memo_maths.pdf").is_file()
    assert playbook["source"]["exam_printed_page"] == 4
    assert "printed page 4" in playbook["source"]["memo_page_reference"].lower()
    assert set(playbook["subquestions"]) == set(SUBS)
    assert {item["n"]: item["marks"] for item in template["subquestions"]} == MARKS
    assert sum(item["memo_marks_total"] for item in playbook["subquestions"].values()) == 10
    for sub in SUBS:
        item = playbook["subquestions"][sub]
        assert item["question_id"] == f"2024_P2_Q{sub}"
        assert item["skill_id"] == SKILLS[sub]
        assert item["memo_marks_total"] == MARKS[sub]
        assert len(item["hint_ladder"]) == 3
        assert item["common_error_evidence"]["example_status"]
        assert item["common_error_evidence"]["page_reference_status"] == "not recorded in processed row"
        objective_name = (
            f"TO_2024_P2_Q2_{sub.replace('.', '_')}_"
            + {
                "2.1": "MEDIAN",
                "2.2": "LOWER_QUARTILE",
                "2.3": "IQR",
                "2.4": "BOXPLOT",
                "2.5": "PERCENTAGE",
                "2.6": "INTERVAL_APPLICATION",
            }[sub]
            + ".json"
        )
        objective = _read(ROOT / "data/processed/tutor/teaching_objectives" / objective_name)
        assert objective["question_id"] == item["question_id"]
        assert objective["skill_id"] == item["skill_id"]
        assert objective["trigger_misconception"] is None

    source_page = (ROOT / "data/processed/diagrams/pages/2024_nov_p2_exam_maths_p4.txt").read_text(
        encoding="utf-8"
    )
    memo_text = (ROOT / "data/processed/extracted_text_v2/2024_nov_p2_memo_maths.txt").read_text(
        encoding="utf-8"
    )
    assert "QUESTION 2" in source_page
    assert "60 employees" in source_page
    assert "draw a box" in source_page.lower()
    assert "2.1       Median = 65" in memo_text
    assert "Q1 = 44" in memo_text
    assert "IQR = 84" in memo_text
    assert "58,33%" in memo_text
    assert "90 minutes OR/OF 1,5 hours" in memo_text


def test_playbook_and_authored_assets_match_runtime_problem_skill_ids():
    playbook = _playbook()
    for sub in SUBS:
        runtime_skill_id = SKILLS[sub]
        assert playbook["subquestions"][sub]["skill_id"] == runtime_skill_id
        pool = _pool(sub)
        assert pool["skill_id"] == runtime_skill_id
        assert all(variant["skill_id"] == runtime_skill_id for variant in pool["variants"])
        objective_name = (
            f"TO_2024_P2_Q2_{sub.replace('.', '_')}_"
            + {
                "2.1": "MEDIAN",
                "2.2": "LOWER_QUARTILE",
                "2.3": "IQR",
                "2.4": "BOXPLOT",
                "2.5": "PERCENTAGE",
                "2.6": "INTERVAL_APPLICATION",
            }[sub]
            + ".json"
        )
        objective = _read(ROOT / "data/processed/tutor/teaching_objectives" / objective_name)
        assert objective["skill_id"] == runtime_skill_id


@pytest.mark.xfail(
    strict=True,
    reason="The shared question-specific template retains legacy skill IDs for 2.1, 2.2 and 2.4-2.6. Its skill fields are outside this Q2 package's write ownership.",
)
def test_legacy_shared_template_skill_ids_match_active_runtime_ids():
    template = _template()
    template_skills = {item["n"]: item["skill_id"] for item in template["subquestions"]}
    assert template_skills == SKILLS


def test_source_graph_readings_and_teaching_answers_are_consistent():
    playbook = _playbook()
    diagram = playbook["diagram"]
    assert diagram["source_printed_page"] == 4
    assert diagram["axis_scales"]["time_minutes"] == {"minimum": 0, "maximum": 140, "label_interval": 20}
    assert diagram["axis_scales"]["cumulative_frequency"] == {
        "minimum": 0,
        "maximum": 65,
        "label_interval": 5,
    }
    assert diagram["approximate_source_curve_points"] == [
        [0, 0], [20, 5], [40, 13], [60, 26], [80, 42], [100, 57], [120, 60]
    ]
    assert "not treat the visual readings as an exact frequency table" in diagram["point_status"]
    assert diagram["source_image"] == "data/processed/diagrams/pages/2024_P2_p04.png"
    assert diagram["source_raster_sha256"] == "9B079F4FDBBF606F04840E926E5AA9C707EF0246D50CE5D2827425E4DF650FE1"
    unsafe = diagram["render_safety"]["unsafe_existing_representations"]
    assert [item["status"] for item in unsafe] == ["unsafe_to_render", "unsafe_to_render"]
    assert unsafe[0]["path"].endswith("template_2024_P2_Q2.json#/diagram_spec")
    assert unsafe[1]["path"] == "data/processed/diagrams/2024_p2_verify/2024_P2_Q2.png"

    q21 = playbook["subquestions"]["2.1"]
    q22 = playbook["subquestions"]["2.2"]
    q23 = playbook["subquestions"]["2.3"]
    q24 = playbook["subquestions"]["2.4"]
    q25 = playbook["subquestions"]["2.5"]
    q26 = playbook["subquestions"]["2.6"]
    assert "N/2=30" in q21["demonstration"] and "65 minutes" in q21["expected"]
    assert "N/4=60/4=15" in q22["demonstration"] and "44 minutes" in q22["expected"]
    assert "84−44=40" in q23["demonstration"] and q23["memo_marks_total"] == 2
    assert q24["answer_representation"]["five_number_summary_minutes"] == [5, 44, 65, 84, 120]
    assert q24["answer_representation"]["box"] == {"left_q1": 44, "median": 65, "right_q3": 84}
    assert "34 employees and 56.67%" in q25["expected"]
    assert "35 employees and 58.33%" in q25["expected"]
    assert "60−26=34" in q25["demonstration"]
    assert "strict-greater-than-60 complement" in q25["demonstration"]
    assert "cannot isolate" in q25["demonstration"]
    assert "exactly at 60 minutes" in q25["answer_book_layout"][-1]
    q25_objective = _read(
        ROOT
        / "data/processed/tutor/teaching_objectives/TO_2024_P2_Q2_2_5_PERCENTAGE.json"
    )
    assert "strictly above" in q25_objective["lesson"]["concept"]
    assert "exact-x observations" in q25_objective["lesson"]["concept"]
    assert "ceil(50/20)=ceil(2.5)=3" in q26["demonstration"]
    assert "90 minutes=1.5 hours" in q26["demonstration"]


def test_diagnostic_provenance_is_source_grounded_and_not_individualized():
    rows = _csv_rows(ROOT / "data/processed/diagnostics/diagnostic_errors_v9.csv")
    q2_rows = [
        row
        for row in rows
        if row["year"] == "2024" and row["paper"] == "P2" and row["question_number"] == "2"
    ]
    assert any(
        row["subquestion_ref"] == "2.1" and "position of the median" in row["error_text"]
        for row in q2_rows
    )
    assert any(row["subquestion_ref"] == "2.2;2.3" and "semi-interquartile" in row["error_text"] for row in q2_rows)
    assert any(
        row["subquestion_ref"] == "2.1;2.3;2.4" and "not awarded any marks" in row["error_text"]
        for row in q2_rows
    )
    assert any("subtract 26 from 60" in row["error_text"] for row in q2_rows)
    assert any(row["subquestion_ref"] == "2.6" and "2,5 x 30" in row["error_text"] for row in q2_rows)
    for objective_path in (ROOT / "data/processed/tutor/teaching_objectives").glob("TO_2024_P2_Q2_*.json"):
        objective = _read(objective_path)
        assert objective["dbe_source"]["page_reference_status"] == "not recorded in processed row"
        assert objective["trigger_misconception"] is None
        note = objective["authoring_note"].lower()
        assert "not" in note or "no " in note


def test_six_draft_pools_have_30_recomputed_variants_each():
    for sub in SUBS:
        pool = _pool(sub)
        part = sub.split(".", maxsplit=1)[1]
        assert pool["pool_id"] == f"2024_P2_Q2.{part}_S7"
        assert pool["source"]["subquestion"] == sub
        assert pool["source"]["exam_printed_page"] == 4
        assert pool["source"]["memo_printed_page"] == 4
        assert pool["skill_id"] == SKILLS[sub]
        variants = pool["variants"]
        assert pool["variant_count"] == len(variants) == 30
        assert len({item["variant_id"] for item in variants}) == 30
        assert len({item["variant_question"] for item in variants}) == 30
        for index, item in enumerate(variants, 1):
            assert item["source_year"] == 2024
            assert item["source_paper"] == "P2"
            assert item["source_question_id"] == "2024_P2_Q2"
            assert item["source_subquestion"] == sub
            assert item["skill_id"] == SKILLS[sub]
            assert item["variant_id"] == f"2024_P2_Q2.{part}_SET_{index:02d}"

            p = item["parameters"]
            if sub == "2.1":
                assert p["median_position"] == p["total"] // 2
                assert p["ogive_points"][2] == [p["answer_time"], p["median_position"]]
                assert item["expected_answer"] == f"{p['answer_time']} minutes"
                assert f"At CF={p['median_position']}" in item["demonstration"]
            elif sub == "2.2":
                assert p["lower_quartile_position"] == p["total"] // 4
                assert p["ogive_points"][2] == [p["q1_time"], p["lower_quartile_position"]]
                assert item["expected_answer"] == f"{p['q1_time']} minutes"
            elif sub == "2.3":
                assert p["total"] % 4 == 0
                assert p["q3_position"] == 3 * p["total"] // 4
                assert p["q3"] - p["q1"] == p["iqr"]
                assert p["ogive_points"][3] == [p["q3"], p["q3_position"]]
                assert item["expected_answer"] == f"Q3={p['q3']}; IQR={p['iqr']}"
                assert sum(step["marks"] for step in item["step_scheme"]) == 2
            elif sub == "2.4":
                summary = p["five_number_summary"]
                assert summary == sorted(summary)
                assert len(set(summary)) == 5
                assert p["drawing_spec"]["box"] == [summary[1], summary[3]]
                assert p["drawing_spec"]["median"] == summary[2]
                assert p["drawing_spec"]["whiskers"] == [summary[0], summary[4]]
                assert sum(step["marks"] for step in item["step_scheme"]) == 2
            elif sub == "2.5":
                assert p["threshold_equality_count"] == 0
                assert "assume no employee takes exactly 60 minutes" in item["variant_question"].lower()
                assert p["qualifying_count"] == p["total"] - p["cumulative_frequency_at_threshold"]
                expected = (Decimal(p["qualifying_count"]) * Decimal(100) / Decimal(p["total"])).quantize(
                    Decimal("0.01"), rounding=ROUND_HALF_UP
                )
                assert p["percentage"] == f"{expected}%"
                assert sum(step["marks"] for step in item["step_scheme"]) == 2
            elif sub == "2.6":
                expected_intervals = (p["excess_minutes"] + p["interval_minutes"] - 1) // p["interval_minutes"]
                assert p["travel_minutes"] > p["threshold_minutes"]
                assert p["interval_count"] == expected_intervals
                assert p["allowed_minutes"] == expected_intervals * p["reward_minutes"]
                assert sum(step["marks"] for step in item["step_scheme"]) == 2


@pytest.mark.xfail(
    strict=True,
    reason="The official memo accepts 35/60=58.33% as a second graph-reading route, while shared Q2.5 answer and step rows contain only 34/60=56.67%.",
)
def test_shared_q25_mapping_includes_official_alternative_pair():
    answer = _memo_answer("2.5")["expected_answer"]
    steps = " ".join(row["acceptable_forms"] for row in _memo_steps("2.5"))
    assert "58.33" in answer and "35" in answer
    assert "58.33" in steps and "35" in steps


@pytest.mark.xfail(
    strict=True,
    reason="The shared Q2.4 answer row records only a generic box and whisker endpoints; it does not encode the source-derived Q1, median and Q3 locations needed to verify the drawing.",
)
def test_shared_q24_mapping_encodes_box_quartile_positions():
    answer = _memo_answer("2.4")["expected_answer"]
    assert all(str(value) in answer for value in (44, 65, 84))


def test_shared_step_table_contains_official_q26_hour_equivalent():
    forms = " ".join(row["acceptable_forms"] for row in _memo_steps("2.6"))
    assert "1.5 hours" in forms
