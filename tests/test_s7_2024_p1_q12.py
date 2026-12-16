from __future__ import annotations

import json
import tempfile
from pathlib import Path

from src.tutor.learner_store import open_store
from src.tutor.question_loader import load_year_questions
from src.tutor.step_grader import load_steps
from src.tutor.whole_paper_quality_gate import (
    ROOT,
    _run_cli_objective_smokes,
    _run_exact_variant_scenarios,
    _validate_variant_package,
)


QUESTION_IDS = {f"2024_P1_Q12.{sub}" for sub in ("1", "2", "3")}


def test_q12_original_questions_answers_and_official_mark_totals():
    problems = {p.problem_id: p for p in load_year_questions(2024, paper="P1")}
    expected = {
        "2024_P1_Q12.1": "67 600",
        "2024_P1_Q12.2": "15 390",
        "2024_P1_Q12.3": "75.44%",
    }
    assert set(expected).issubset(problems)
    assert {qid: problems[qid].expected_answer for qid in expected} == expected
    assert all("code" in problems[qid].prompt.lower() for qid in expected)

    marks = load_steps(ROOT / "data/processed/memo_step_marks/memo_step_marks_2024_P1.csv")
    assert [sum(row["marks"] for row in marks[qid]) for qid in expected] == [2, 4, 2]

    playbook = json.loads(
        (ROOT / "data/processed/tutor/playbooks/2024_P1_Q12.json").read_text(encoding="utf-8")
    )
    assert playbook["question_id"] == "2024_P1_Q12"
    assert playbook["question_version"] == "2024-11-P1-Q12-v1"
    assert playbook["source"]["exam_page"] == 9
    assert playbook["source"]["memo_page"] == 18
    assert set(playbook["subquestions"]) == {"12.1", "12.2", "12.3"}
    objective_dir = ROOT / "data/processed/tutor/teaching_objectives"
    objective_records = {
        objective["objective_id"]: objective
        for path in objective_dir.glob("*.json")
        if (objective := json.loads(path.read_text(encoding="utf-8"))).get("objective_id")
    }
    for sub in ("12.1", "12.2", "12.3"):
        entry = playbook["subquestions"][sub]
        question_id = f"2024_P1_Q{sub}"
        assert entry["question_id"] == question_id
        assert entry["skill_id"] == problems[question_id].skill_id
        assert entry["demonstration"].strip()
        assert entry["memo_marks"]
        assert entry["teaching_objective_ids"]
        for objective_id in entry["teaching_objective_ids"]:
            objective = objective_records[objective_id]
            assert objective["question_id"] == question_id


def test_q12_answers_recompute_from_the_original_position_restrictions():
    # Q12.1: repetition is permitted, so multiply the choices in the four slots.
    original_codes = 26 * 10 * 26 * 10
    assert original_codes == 67_600

    # Q12.2: the first letter has 18 choices; the second has 19 after no-repeat;
    # the first digit has 9 choices after choosing an odd last digit in 5 ways.
    restricted_codes = 18 * 19 * 9 * 5
    assert restricted_codes == 15_390

    # Q12.3: the six letters become available, while W/Z remain excluded initially.
    revised_codes = 24 * 25 * 9 * 5
    increase_percent = (revised_codes - restricted_codes) / restricted_codes * 100
    assert revised_codes == 27_000
    assert round(increase_percent, 2) == 75.44


def test_all_q12_exact_year_variants_are_valid_and_question_faithful():
    problems = {p.problem_id: p for p in load_year_questions(2024, paper="P1")}
    for sub in ("12.1", "12.2", "12.3"):
        path = ROOT / "data/processed/tutor/variant_pools" / f"2024_P1_Q{sub}_pool.json"
        payload = json.loads(path.read_text(encoding="utf-8"))
        variants = payload["variants"]
        assert len(variants) == 30
        assert len({v["variant_question"] for v in variants}) == 30
        for variant in variants:
            assert variant["source_year"] == 2024
            assert variant["source_paper"] == "P1"
            assert variant["source_question_id"] == "2024_P1_Q12"
            assert variant["source_subquestion"] == sub
            assert variant["skill_id"] == problems[f"2024_P1_Q{sub}"].skill_id
            result = _validate_variant_package(
                variant,
                year=2024,
                paper="P1",
                subquestion=sub,
                path_year=2024,
                path_paper="P1",
                problem=problems[f"2024_P1_Q{sub}"],
            )
            assert result["identity_status"] == "YEAR_SCOPED_BY_FILENAME"
            assert result["mathematics"]["status"] == "VALIDATED", result
            assert result["demonstration_status"] == "VALIDATED", result
            assert result["marking_status"] == "VALIDATED", result


def test_each_q12_variant_runs_synthetic_marking_teaching_probe_and_retry():
    with tempfile.TemporaryDirectory(prefix="methodmarker-s7-2024-q12-") as temp_dir:
        store = open_store(Path(temp_dir) / "synthetic.sqlite")
        try:
            report = _run_exact_variant_scenarios(
                2024, "P1", store, only_subquestions={"12.1", "12.2", "12.3"}
            )
            assert report["failure_count"] == 0, report["failures"][:5]
            assert report["scenario_count"] == 540
            assert report["counts"]["variant_teaching_delivered_and_linked"] == 90
            assert report["counts"]["variant_teaching_probes_correct"] == 90
            for sub in ("12.1", "12.2", "12.3"):
                row = report["per_question"][f"2024_P1_Q{sub}"]
                assert row["correct_answers_accepted"] == 30
                assert row["valid_alternatives_accepted"] == 30
                assert row["valid_alternative_full_marks"] == 30
                assert row["partial_method_below_full"] == 30
                assert row["supported_misconceptions_recognized"] == 30
                assert row["unsupported_work_not_misdiagnosed"] >= 60
                assert row["variant_teaching_delivered_and_linked"] == 30
                assert row["variant_teaching_probes_correct"] == 30
            attempts = store.conn.execute("SELECT attempt_id FROM attempt").fetchall()
            assert len(attempts) == 540
            assert all(store.get_attempt_provenance(row[0]) == "synthetic" for row in attempts)
        finally:
            store.close()


def test_actual_cli_delivers_q12_specific_teaching_probe_and_variant_retry():
    report = _run_cli_objective_smokes([2024], "P1", only_question_ids=QUESTION_IDS)
    cases = {row["question_id"]: row for row in report["cases"]}
    assert set(cases) == QUESTION_IDS
    assert all(row["status"] == "PASS" for row in cases.values()), cases
    assert all(
        row["attempt_link_matches"]
        and row["version_hash_present"]
        and row["probe_correct"]
        and row["retry_status"] == "PASS"
        and row["variant_attempt_provenance"] == ["synthetic"]
        for row in cases.values()
    )
