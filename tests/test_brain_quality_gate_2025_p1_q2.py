"""Reproducibility and safety tests for the 1,000-case 2025 P1 Q2 gate."""
from collections import Counter

from src.tutor.brain_quality_gate_2025_p1_q2 import (
    QUESTION_IDS,
    TARGET_DISTRIBUTION,
    generate_scenarios,
    run_cli_smoke,
    run_quality_gate,
    validate_scenario,
)


def test_scenario_generation_is_deterministic_and_hits_target_distribution():
    first = generate_scenarios(20251102)
    second = generate_scenarios(20251102)
    assert first == second
    assert len(first) == 1000
    assert len({scenario.learner_id for scenario in first}) == 1000
    assert first[0].learner_id == "Learner-0001"
    assert first[-1].learner_id == "Learner-1000"
    assert dict(Counter(scenario.category for scenario in first)) == TARGET_DISTRIBUTION
    assert {scenario.question_id for scenario in first} == set(QUESTION_IDS)
    # Includes repeated synthetic cases whose visible T_25 substitution uses
    # exponent 25 instead of the required 24; this remains an educator
    # hypothesis, not a DBE finding or a claim about underlying cause.
    assert sum(s.expected_misconception_id is not None for s in first) == 368


def test_all_scenarios_have_independent_mathematical_fixture_checks():
    scenarios = generate_scenarios(314159)
    failures = [
        (scenario.scenario_id, scenario.method_id, validate_scenario(scenario))
        for scenario in scenarios
        if not validate_scenario(scenario)[0]
    ]
    assert failures == []


def test_full_gate_records_only_synthetic_attempts_and_reports_failures():
    result = run_quality_gate(seed=271828, include_cli_smoke=False)
    assert result["scenario_count"] == 1000
    assert result["all_scenario_fixtures_independently_validated"] is True
    assert result["category_distribution"] == TARGET_DISTRIBUTION
    assert len(result["attempt_records"]) == 1000
    assert result["temporary_store_audit"] == {
        "attempt_count": 1000,
        "provenance_counts": {"synthetic": 1000},
        "temporary_database_path": True,
        "database_mode": "in-memory SQLite",
    }
    assert all(item["provenance"] == "synthetic" for item in result["attempt_records"])
    assert all(item["question_id"] in QUESTION_IDS for item in result["attempt_records"])
    assert all(item["attempt_id"].startswith("qg-2025-p1-q2-") for item in result["attempt_records"])
    assert all(
        item["follow_up_assessment_kind"] == "synthetic_teaching_probe"
        for item in result["attempt_records"]
        if item["teaching_delivered"]
    )
    assert all(item["pass_fail_reason"] for item in result["attempt_records"])
    assert all(
        item["visible_work_supports_expected_diagnosis"]
        for item in result["attempt_records"]
        if item["expected_misconception_id"]
    )

    diagnostic = result["diagnostic_quality"]
    assert diagnostic["known_diagnosis_denominator"] == 373
    assert diagnostic["diagnosis_recall"] is not None
    assert diagnostic["diagnosis_precision"] is not None
    assert diagnostic["marking_denominator"] == 1000
    assert diagnostic["marking_agreements"] + diagnostic["marking_disagreements"] == 1000
    assert diagnostic.get("evidence_integrity_failures", 0) == 0
    assert diagnostic["ambiguous_correctly_uncertain"] <= 200
    assert diagnostic["true_positive"] == 373
    assert diagnostic["false_positive"] == 0
    assert diagnostic["false_negative"] == 0
    assert diagnostic["marking_agreements"] == 1000
    assert diagnostic["marking_disagreements"] == 0
    assert result["candidate_errors"]
    assert result["diagnosis_failure_examples"] == []
    assert result["marking_disagreement_examples"] == {}
    assert set(result["results_by_subquestion"]) == set(QUESTION_IDS)


def test_actual_cli_picker_and_single_anchor_flow_use_temp_synthetic_store():
    result = run_cli_smoke(seed=20251102)
    assert result["ran"] is True
    assert result["top_level_main_executed"] is False
    assert result["question_id"] == "2025_P1_Q2.2.1"
    assert result["selected_question_ids"] == sorted(QUESTION_IDS)
    assert result["provenance"] == "synthetic"
    assert result["all_attempts_provenance"] == ["synthetic"] * 6
    assert result["attempt_count"] == 6
    assert result["misconception_id"] == "M_SEQ_ARITH_FORMULA"
    assert result["displayed_marks"] == ["3/3", "3/3", "2/2", "0/2", "2/2", "5/5"]
    assert result["teaching_displayed"] is True
    assert result["probe_correct_displayed"] is True
    assert result["objective_id"] == "TO_2025_P1_Q2_221_TERM_DIFFERENCE_V1"
    assert result["objective_version"].startswith("sha256:")
    assert result["objective_probe_assessment"] == {
        "kind": "teaching_objective_probe",
        "available": True,
        "correct": True,
    }
    assert result["interventions_recorded"] == 1
    assert result["temporary_store_only"] is True
    assert "fixes learners.db" in result["startup_limitation"]
