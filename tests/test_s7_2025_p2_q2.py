from __future__ import annotations

import csv
import hashlib
import json
import math
from pathlib import Path


ROOT = Path(__file__).resolve().parents[1]
SUBS = ("2.1.1", "2.1.2", "2.1.3", "2.1.4", "2.2")
SKILLS = {
    "2.1.1": "stats.cumulative.total",
    "2.1.2": "stats.frequency.count",
    "2.1.3": "stats.histogram",
    "2.1.4": "stats.skewness",
    "2.2": "stats.mean.parameter",
}
ANCHOR_HISTOGRAM = [16, 24, 19, 8, 3]
ANCHOR_BASKETBALL_SCORES = [11, 14, 19, 20, 8, 10, 2, 14]
EXAM_SHA256 = "C2328B6C16333A0185DB91DA36A8CA9E36530E02A0F43844D4955B82C56B031A"
OFFICIAL_MEMO_SHA256 = "3EF079AF681B149DFFE25FB72393401F8370B3F0952B1AF3F4026920F01B6A4C"


def _read(path: Path):
    return json.loads(path.read_text(encoding="utf-8"))


def _pool(sub: str):
    return _read(ROOT / "data/processed/tutor/variant_pools" / f"2025_P2_Q{sub}_pool.json")


def _playbook():
    return _read(ROOT / "data/processed/tutor/playbooks/2025_P2_Q2.json")


def _csv_rows(path: Path):
    with path.open(encoding="utf-8-sig", newline="") as handle:
        return list(csv.DictReader(handle))


def test_official_sources_pages_and_quarantine_are_recorded_without_source_edits():
    exam_path = ROOT / "data/raw/exams/2025_nov_p2_exam_maths.pdf"
    local_memo = ROOT / "data/raw/memos/2025_nov_p2_memo_maths.pdf"
    local_memo_ocr = ROOT / "data/processed/ocr/text/2025_nov_p2_memo_maths_ocr.txt"
    digest = hashlib.sha256(exam_path.read_bytes()).hexdigest().upper()
    assert digest == EXAM_SHA256
    assert local_memo.is_file()
    assert hashlib.sha256(local_memo.read_bytes()).hexdigest().upper() == _pool("2.2")["source"]["local_memo_candidate_sha256"]
    assert "MATHEMATICS P1" in local_memo_ocr.read_text(encoding="utf-8", errors="replace")

    question_page = (ROOT / "data/processed/diagrams/pages/2025_nov_p2_exam_maths_p4.txt").read_text(
        encoding="utf-8", errors="replace"
    )
    assert "QUESTION 2" in question_page
    assert "cumulative frequency table" in question_page.lower()
    assert "basketball team" in question_page.lower()

    playbook = _playbook()
    source = playbook["source"]
    assert source["exam_printed_page"] == 4
    assert source["official_memo_sha256"] == OFFICIAL_MEMO_SHA256
    assert source["memo_printed_pages"] == [4, 5]
    assert "education.gov.za/LinkClick.aspx" in source["official_memo_document"]
    assert source["local_memo_candidate_status"] == "misidentified_as_2025_P1_preserved_and_not_used"
    assert playbook["official_question_subquestion_count"] == 5
    assert playbook["official_question_total_marks"] == 12
    assert set(playbook["subquestions"]) == set(SUBS)
    assert sum(item["memo_marks_total"] for item in playbook["subquestions"].values()) == 12


def test_all_five_subquestions_have_ten_stable_selected_non_anchor_variants():
    playbook = _playbook()
    memo_answers = _csv_rows(ROOT / "data/processed/memo_answers/memo_answers_2025_P2.csv")
    for sub in SUBS:
        pool = _pool(sub)
        variants = pool["variants"]
        assert pool["variant_count"] == pool["selected_variant_count"] == len(variants) == 10
        assert pool["official_anchor_excluded"] is True
        assert pool["independent_qa_status"] == "awaiting_independent_math_QA"
        assert pool["formal_assessment_status"] == "inactive_pending_QA"
        assert len({variant["variant_id"] for variant in variants}) == 10
        assert pool["skill_id"] == SKILLS[sub]
        assert all(variant["skill_id"] == SKILLS[sub] for variant in variants)
        assert all(variant["source_question_id"] == "2025_P2_Q2" for variant in variants)
        assert all(variant["source_subquestion"] == sub for variant in variants)
        assert all(variant["source_exam_printed_page"] == 4 for variant in variants)
        assert all(variant["source_memo_printed_page"] == (5 if sub == "2.2" else 4) for variant in variants)
        assert all(variant["selection_status"] == "selected_for_independent_QA" for variant in variants)
        if sub.startswith("2.1"):
            assert all(
                variant["variant_question"].replace(" ", "").count("0<t\u2264") == 5
                for variant in variants
            )
        assert all(variant["marking_blueprint"]["marks_total"] == playbook["subquestions"][sub]["memo_marks_total"] for variant in variants)
        assert all(sum(step["marks"] for step in variant["step_scheme"]) == playbook["subquestions"][sub]["memo_marks_total"] for variant in variants)

        row = next(
            answer for answer in memo_answers
            if answer["question_number"] == "2" and answer["subquestion"] == sub
        )
        assert row["skill_id"] == pool["skill_id"]
        assert playbook["subquestions"][sub]["skill_id"] == pool["skill_id"]

        objective_ids = playbook["subquestions"][sub]["teaching_objective_ids"]
        assert len(objective_ids) == 1
        objective_path = ROOT / "data/processed/tutor/teaching_objectives" / f"{objective_ids[0].removesuffix('_V1')}.json"
        objective = _read(objective_path)
        assert objective["objective_id"] == objective_ids[0]
        assert objective["question_id"] == f"2025_P2_Q{sub}"
        assert objective["skill_id"] == SKILLS[sub]
        assert objective["trigger_misconception"] is None
        assert objective["diagnostic_contract"]["missing_work"] == "missing evidence only; not a misconception"

    blockers = " ".join(playbook["integration_blockers"]).lower()
    assert "template skill ids do not match" not in blockers
    assert "q2.1.3 remains inactive" in blockers
    assert playbook["source_template_status"].startswith("Reconciled")
    assert "provided_data" in playbook["source_template_status"]


def test_cumulative_frequency_variants_recompute_totals_intervals_and_histograms():
    family_ids = None
    cumulative_by_variant = {}
    for sub in ("2.1.1", "2.1.2", "2.1.3", "2.1.4"):
        variants = _pool(sub)["variants"]
        ids = [variant["variant_set_id"] for variant in variants]
        family_ids = ids if family_ids is None else family_ids
        assert ids == family_ids
        for variant in variants:
            p = variant["parameters"]
            cf = p["cumulative_frequencies"]
            assert len(cf) == 5 and all(isinstance(value, int) and value >= 0 for value in cf)
            assert cf == sorted(cf)
            assert [row["cumulative_frequency"] for row in p["cumulative_table"]] == cf
            assert all(
                "<t\u2264" in row["interval"].replace(" ", "")
                for row in p["cumulative_table"]
            )
            assert "cumulative-frequency table" in variant["variant_question"].lower()
            frequencies = [cf[0], *(cf[i] - cf[i - 1] for i in range(1, 5))]
            assert all(value > 0 for value in frequencies)
            cumulative_by_variant[variant["variant_set_id"]] = (cf, frequencies)

            if sub == "2.1.1":
                assert int(variant["expected_answer"]) == cf[-1]
                assert variant["parameters"]["total"] == cf[-1]
            elif sub == "2.1.2":
                assert int(variant["expected_answer"]) == cf[3] - cf[1]
                assert variant["marking_blueprint"]["marks_total"] == 2
            elif sub == "2.1.3":
                assert p["class_frequencies"] == frequencies
                assert p["bin_boundaries_minutes"] == [0, 20, 40, 60, 80, 100]
                assert p["adjacent_bars_touch"] is True
                rows = variant["marking_blueprint"]["rows"]
                assert [row["mark_id"] for row in rows] == [
                    "2.1.3.two_frequencies", "2.1.3.all_frequencies", "2.1.3.no_gaps"
                ]
            else:
                assert frequencies != ANCHOR_HISTOGRAM
                midpoints = [10, 30, 50, 70, 90]
                count = sum(frequencies)
                mean = sum(f * midpoint for f, midpoint in zip(frequencies, midpoints)) / count
                moment_2 = sum(f * (midpoint - mean) ** 2 for f, midpoint in zip(frequencies, midpoints)) / count
                moment_3 = sum(f * (midpoint - mean) ** 3 for f, midpoint in zip(frequencies, midpoints)) / count
                skewness = moment_3 / moment_2**1.5
                assert skewness > 0
                assert math.isclose(p["grouped_midpoint_skewness"], round(skewness, 3), abs_tol=1e-9)
                assert variant["expected_answer"] == "Skewed to the right (positively skewed)."

    original = _pool("2.1.1")["variants"]
    assert all(v["parameters"]["cumulative_frequencies"] != [16, 40, 59, 67, 70] for v in original)


def test_official_q21_answers_and_histogram_mark_allocation_are_source_grounded():
    playbook = _playbook()
    q211 = playbook["subquestions"]["2.1.1"]
    q212 = playbook["subquestions"]["2.1.2"]
    q213 = playbook["subquestions"]["2.1.3"]
    q214 = playbook["subquestions"]["2.1.4"]
    assert q211["expected"] == "70 visitors."
    assert "67−40=27" in q212["official_method"]
    assert q212["memo_mark_allocation"] == ["1: difference 67−40", "1: answer 27"]
    assert q213["memo_mark_allocation"] == [
        "1: two frequencies correct", "1: all frequencies correct", "1: no gaps between bars"
    ]
    assert "16, 24, 19, 8 and 3" in q213["official_method"]
    assert any(
        "positively skewed" in answer.casefold()
        for answer in q214["accepted_answers"]
    )
    diagram = playbook["diagram"]
    assert diagram["original_table_cumulative_frequencies"] == [16, 40, 59, 67, 70]
    assert diagram["derived_class_frequencies"] == ANCHOR_HISTOGRAM
    assert diagram["exact_bin_boundaries_minutes"] == [0, 20, 40, 60, 80, 100]


def test_template_skills_match_official_rows_and_hides_answer_histogram():
    template = json.loads(
        (ROOT / "data/processed/tutor/question_templates/template_2025_P2_Q2.json").read_text(encoding="utf-8")
    )
    rows = {row["n"]: row for row in template["subquestions"]}
    pools = {
        "2.1.1": _pool("2.1.1"),
        "2.1.2": _pool("2.1.2"),
        "2.2": _pool("2.2"),
    }
    for subquestion, pool in pools.items():
        assert rows[subquestion]["skill_id"] == pool["skill_id"]
    q22 = rows["2.2"]
    assert q22["given_from"] == []
    assert q22["requires_skills"] == ["stats.mean.parameter", "stats.std_dev", "stats.std_dev.interval"]
    q212 = rows["2.1.2"]
    assert q212["given_from"] == []
    for subquestion in ("2.1.1", "2.1.2", "2.1.3", "2.1.4"):
        assert rows[subquestion]["provided_data"]["cumulative_frequency_table"] == [
            {"interval": "0 < t ≤ 20", "cumulative_frequency": 16},
            {"interval": "0 < t ≤ 40", "cumulative_frequency": 40},
            {"interval": "0 < t ≤ 60", "cumulative_frequency": 59},
            {"interval": "0 < t ≤ 80", "cumulative_frequency": 67},
            {"interval": "0 < t ≤ 100", "cumulative_frequency": 70},
        ]
    assert "The eight scores are 11, 14, 19, 20, 8, 10, 2 and 14" in q22["prompt_template"]
    assert "The 9th player scored 10" not in q22["prompt_template"]
    assert q22["provided_data"] == {
        "player_count": 9,
        "known_score_count": 8,
        "known_scores": ANCHOR_BASKETBALL_SCORES,
        "mean": 12,
    }
    assert q22["expected_fn"] == "3 players"
    assert template["diagram"] is None
    assert "diagram_spec" not in template
    assert "variant frequency table" in template["diagram_source_status"]


def test_nine_player_anchor_solution_and_all_population_sd_variants_are_independently_recomputed():
    known = ANCHOR_BASKETBALL_SCORES
    missing = 9 * 12 - sum(known)
    scores = known + [missing]
    assert missing == 10
    variance = sum((score - 12) ** 2 for score in scores) / 9
    sigma = math.sqrt(variance)
    assert math.isclose(sigma, 5.22812, abs_tol=0.00001)
    lower, upper = round(12 - round(sigma, 2), 2), round(12 + round(sigma, 2), 2)
    outside = [score for score in scores if score < lower or score > upper]
    assert (lower, upper, outside) == (6.77, 17.23, [19, 20, 2])

    variants = _pool("2.2")["variants"]
    assert all(v["parameters"]["known_scores"] != known for v in variants)
    for variant in variants:
        p = variant["parameters"]
        assert "The eight recorded scores are:" in variant["variant_question"]
        assert " + " not in variant["variant_question"]
        assert len(p["known_scores"]) == 8 and len(p["all_scores"]) == 9
        assert p["known_score_sum"] == sum(p["known_scores"])
        assert p["missing_score"] == 108 - p["known_score_sum"]
        assert sum(p["all_scores"]) == 108
        assert p["population_divisor"] == 9
        recomputed_sigma = math.sqrt(sum((score - 12) ** 2 for score in p["all_scores"]) / 9)
        assert math.isclose(p["standard_deviation_rounded"], round(recomputed_sigma, 2), abs_tol=1e-9)
        expected_interval = [round(12 - p["standard_deviation_rounded"], 2), round(12 + p["standard_deviation_rounded"], 2)]
        assert p["interval"] == expected_interval
        expected_outside = [score for score in p["all_scores"] if score < expected_interval[0] or score > expected_interval[1]]
        assert p["outside_count"] == len(expected_outside)
        assert variant["expected_answer"] == f"{len(expected_outside)} players"

    q22 = _playbook()["subquestions"]["2.2"]
    assert q22["memo_marks_total"] == 5
    assert q22["memo_mark_allocation"] == [
        "1: equating using mean", "1: missing score x=10", "1: standard deviation σ=5.23",
        "1: interval (6.77;17.23)", "1: 3 players"
    ]
    assert "all nine scores" in q22["official_method"]
    assert "sample SD" in " ".join(q22["acceptable_alternative_methods"])
