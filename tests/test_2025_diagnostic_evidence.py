"""Evidence-to-diagnosis integration for the collected 2025 P1 Q2 findings."""
import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from src.tutor import dbe_diagnostic_evidence as dbe
from src.tutor.analyst import diagnostic_evidence_report
from src.tutor.diagnosis import diagnose
from src.tutor.learner_store import open_store
from src.tutor.math_grader import grade
from src.tutor.question_loader import load_year_questions
from src.tutor.step_grader import grade_steps
from src.tutor import teaching_objectives
from src.tutor.schemas import LearnerState, Problem, WorkingStep, WorkingSubmission
from src.tutor.tutor_engine import TutorEngine


def _diagnose(qid, skill, response, expected, lines, prompt=""):
    return diagnose(
        skill, response, expected, prompt,
        question_id=qid, learner_lines=lines,
    )


def test_bridge_loads_only_collected_2025_p1_q2_evidence_and_provenance():
    evidence = dbe.load_question_findings()
    assert (evidence["year"], evidence["paper"], evidence["question_number"]) == (
        2025, "P1", "2"
    )
    assert len(evidence["findings"]) == 12
    assert all(
        item["year"] == 2025
        and item["paper"] == "P1"
        and item["question_number"] == "2"
        and item["source_label"] == "DBE diagnostic"
        for item in evidence["findings"]
    )
    exact = dbe.load_question_findings("2025_P1_Q2.1.1")["findings"]
    assert len(exact) == 1
    assert exact[0]["subquestion_ref"] == "2.1.1"
    assert exact[0]["source_page_number"] == 232
    assert exact[0]["source_dataset"] == (
        "data/processed/diagnostics/diagnostic_errors_v9.csv"
    )
    assert exact[0]["source_reference_verified"] is False
    assert exact[0]["source_reference_status"] == (
        "collected_dbe_row_with_embedded_page_but_manifest_filename_mismatch"
    )
    assert exact[0]["source_document"]["manifest_filename_mismatch_note"]
    assert all(
        item["scope"] == "question_level_unscoped"
        for item in evidence["findings"]
        if not item["subquestion_ref"]
    )


@pytest.mark.parametrize("question_id", [
    "2024_P1_Q2", "2025_P2_Q2", "2025_P1_Q3", "2023_P1_Q2.1.1",
])
def test_bridge_rejects_other_year_paper_or_question(question_id):
    with pytest.raises(ValueError):
        dbe.load_question_findings(question_id)


@pytest.mark.parametrize("subquestion,skill_id,mid", [
    ("2.1.1", "sequences.gp.ratio", "M_SEQ_TYPE_CONFUSION"),
    ("2.1.3", "sequences.gp.sum_infinity", "M_SEQ_INFINITY"),
    ("2.2.1", "sequences.ap.difference", "M_SEQ_ARITH_FORMULA"),
    ("2.2.2", "sequences.ap.sum", "M_SEQ_SIGMA_COUNT"),
])
def test_exact_skill_and_misconception_links_are_corroborated(subquestion, skill_id, mid):
    findings = dbe.load_question_findings(
        "2025_P1_Q2." + subquestion.removeprefix("2.")
    )["findings"]
    assert len(findings) == 1
    finding = findings[0]
    assert finding["subquestion_ref"] == subquestion
    assert finding["skill_id"] == skill_id
    assert finding["skill_mapping_status"] == "corroborated_by_memo_and_primary_skill_map"
    assert [item["misconception_id"] for item in finding["misconception_links"]] == [mid]
    assert len(dbe.findings_for_misconception(
        "2025_P1_Q2." + subquestion.removeprefix("2."), mid
    )) == 1


def test_unscoped_dbe_error_is_not_guessed_into_a_subquestion():
    all_findings = dbe.load_question_findings()["findings"]
    unscoped_errors = [
        finding for finding in all_findings
        if not finding["subquestion_ref"] and finding["source_section"] == "errors"
    ]
    assert unscoped_errors
    assert all(not finding["misconception_links"] for finding in unscoped_errors)


def test_supported_geometric_as_arithmetic_error_requires_explicit_working():
    result = _diagnose(
        "2025_P1_Q2.1.1", "sequences.gp.ratio", "t=5", "t=-2",
        ["Equate adjacent differences", "T2-T1 = T3-T2", "t=5"],
    )
    assert result.misconception_id == "M_SEQ_TYPE_CONFUSION"
    assert "written step" in result.explanation

    answer_only = _diagnose(
        "2025_P1_Q2.1.1", "sequences.gp.ratio", "t=5", "t=-2", ["t=5"]
    )
    assert answer_only.error_type.value == "unknown"
    assert answer_only.misconception_id is None

    unrelated_steps = _diagnose(
        "2025_P1_Q2.1.1", "sequences.gp.ratio", "t=5", "t=-2",
        ["I multiplied by 2", "t=5"],
    )
    assert unrelated_steps.error_type.value == "unknown"
    assert unrelated_steps.misconception_id is None


def test_infinite_series_error_patterns_and_correct_solution():
    invalid_ratio = _diagnose(
        "2025_P1_Q2.1.3", "sequences.gp.sum_infinity", "S_inf=24", "16/3",
        ["a=8; r=-2", "S_inf=a/(1-r)", "S_inf=24"],
    )
    assert invalid_ratio.misconception_id == "M_SEQ_INFINITY"

    finite_formula = _diagnose(
        "2025_P1_Q2.1.3", "sequences.gp.sum_infinity",
        "S_n=8(1-r^n)/(1-r)", "16/3",
        ["r=-1/2", "S_n=8(1-r^n)/(1-r)", "I used the finite sum formula"],
    )
    assert finite_formula.misconception_id == "M_SEQ_INFINITY"

    correct = _diagnose(
        "2025_P1_Q2.1.3", "sequences.gp.sum_infinity", "16/3", "16/3",
        ["r=-1/2", "S_inf=8/(1-r)=16/3"],
    )
    assert correct.misconception_id is None
    assert correct.error_type.value == "none"

    answer_only = _diagnose(
        "2025_P1_Q2.1.3", "sequences.gp.sum_infinity", "10", "16/3", ["10"]
    )
    assert answer_only.error_type.value == "unknown"


def test_term_difference_error_is_not_confused_with_valid_method():
    wrong_common_difference = _diagnose(
        "2025_P1_Q2.2.1", "sequences.ap.difference", "4", "32",
        ["d=4", "Therefore answer=4"],
    )
    assert wrong_common_difference.misconception_id == "M_SEQ_ARITH_FORMULA"

    answer_only = _diagnose(
        "2025_P1_Q2.2.1", "sequences.ap.difference", "4", "32", ["4"]
    )
    assert answer_only.error_type.value == "unknown"

    valid = _diagnose(
        "2025_P1_Q2.2.1", "sequences.ap.difference", "32", "32",
        ["T14=55", "T6=23", "T14-T6=32"],
    )
    assert valid.error_type.value == "none"
    assert valid.misconception_id is None


def test_sigma_endpoint_error_and_equivalent_inclusive_count():
    wrong_count = _diagnose(
        "2025_P1_Q2.2.2", "sequences.ap.sum", "k=22", "k=21",
        ["n=117-k", "S_n=n/2[2a+(n-1)d]", "k=22"],
    )
    assert wrong_count.misconception_id == "M_SEQ_SIGMA_COUNT"

    correct_count = _diagnose(
        "2025_P1_Q2.2.2", "sequences.ap.sum", "k=20", "k=21",
        ["n=118-k", "number of terms=117-k+1", "k=20"],
    )
    assert correct_count.misconception_id is None

    answer_only = _diagnose(
        "2025_P1_Q2.2.2", "sequences.ap.sum", "k=22", "k=21", ["k=22"]
    )
    assert answer_only.error_type.value == "unknown"


def test_valid_alternative_2025_answers_are_not_diagnosed():
    cases = [
        ("2025_P1_Q2.1.1", "sequences.gp.ratio", "t=-2", "t=-2",
         ["(t-2)/(t+10)=(t+4)/(t-2)", "(t-2)^2=(t+4)(t+10)", "t=-2"]),
        ("2025_P1_Q2.1.3", "sequences.gp.sum_infinity", "16/3", "16/3",
         ["|r|=1/2<1", "S_inf=8/(1+1/2)=16/3"]),
        ("2025_P1_Q2.2.1", "sequences.ap.difference", "32", "32",
         ["T14=55", "T6=23", "T14-T6=32"]),
        ("2025_P1_Q2.2.2", "sequences.ap.sum", "k=21", "k=21",
         ["n=118-k", "T117=467", "k=21"]),
    ]
    for qid, skill, response, expected, lines in cases:
        result = _diagnose(qid, skill, response, expected, lines)
        assert result.error_type.value == "none", (qid, result)
        assert result.misconception_id is None


def test_question_specific_teaching_is_selected_for_canonical_and_drill_ids():
    teaching_objectives._CACHE = None
    cases = [
        ("2025_P1_Q2.1.1", "M_SEQ_TYPE_CONFUSION", "TO_2025_P1_Q2_211_GP_RATIO_V1"),
        ("drill_2025_P1_Q2.1.3_v1", "M_SEQ_INFINITY", "TO_2025_P1_Q2_213_INFINITY_V1"),
        ("2025_P1_Q2.2.1", "M_SEQ_ARITH_FORMULA", "TO_2025_P1_Q2_221_TERM_DIFFERENCE_V1"),
        ("drill_2025_P1_Q2.2.2_v1", "M_SEQ_SIGMA_COUNT", "TO_2025_P1_Q2_222_SIGMA_COUNT_V1"),
    ]
    for qid, mid, objective_id in cases:
        objective = teaching_objectives.find_for(mid, question_id=qid)
        assert objective is not None
        assert objective["objective_id"] == objective_id
        assert objective["authoring_provenance"] == "educator_authored_from_dbe_diagnostic"
        assert objective["dbe_source"]["year"] == 2025

    teaching_objectives._CACHE = None
    old_year = teaching_objectives.find_for(
        "M_SEQ_SIGMA_COUNT", question_id="2024_P1_Q2.1.2"
    )
    current_year = teaching_objectives.find_for(
        "M_SEQ_SIGMA_COUNT", question_id="2025_P1_Q2.2.2"
    )
    assert old_year["question_id"] == "2024_P1_Q2.1.2"
    assert current_year["question_id"] == "2025_P1_Q2.2.2"


def test_tutor_prompt_overrides_cover_exact_2025_q2_subquestions():
    problems = {
        problem.problem_id: problem
        for problem in load_year_questions(2025, paper="P1")
        if problem.problem_id.startswith("2025_P1_Q2.")
    }
    assert set(problems) >= {
        "2025_P1_Q2.1.1", "2025_P1_Q2.1.2", "2025_P1_Q2.1.3",
        "2025_P1_Q2.2.1", "2025_P1_Q2.2.2",
    }
    assert "Show that t = -2" in problems["2025_P1_Q2.1.1"].prompt
    assert "T_25" in problems["2025_P1_Q2.1.2"].prompt
    assert "infinite" in problems["2025_P1_Q2.1.3"].prompt.lower()
    assert "T_14" in problems["2025_P1_Q2.2.1"].prompt
    assert "calculate k" in problems["2025_P1_Q2.2.2"].prompt.lower()
    assert problems["2025_P1_Q2.1.1"].skill_id == "sequences.gp.ratio"
    assert problems["2025_P1_Q2.1.2"].skill_id == "sequences.gp.term"
    assert problems["2025_P1_Q2.1.3"].skill_id == "sequences.gp.sum_infinity"
    assert problems["2025_P1_Q2.2.1"].skill_id == "sequences.ap.difference"
    assert problems["2025_P1_Q2.2.2"].skill_id == "sequences.ap.sum"


def test_partial_credit_for_2025_working_is_unchanged():
    assert grade("t=-2", "t=-2").kind.value == "match"
    assert grade("16/3", "16/3").kind.value == "match"
    result = grade_steps(
        "2025_P1_Q2.1.1",
        ["(t-2)/(t+10)=(t+4)/(t-2)"],
    )
    assert result["total_marks"] == 3
    assert result["awarded_marks"] == 1
    assert result["steps"][0]["matched"] is True


def test_tutor_engine_passes_2025_question_identity_and_written_work():
    problem = Problem(
        problem_id="2025_P1_Q2.1.1",
        skill_id="sequences.gp.ratio",
        topic="Sequences",
        subtopic="Geometric sequences",
        structure_type="routine_calculation",
        prompt="The series is geometric. Show that t=-2.",
        expected_answer="t=-2",
    )
    submission = WorkingSubmission(steps=[
        WorkingStep(1, "Equate adjacent differences"),
        WorkingStep(2, "T2-T1 = T3-T2"),
        WorkingStep(3, "t=5"),
    ])
    action = TutorEngine(use_llm_phraser=False).step(
        LearnerState(learner_id="synthetic-test", skill_id=problem.skill_id),
        problem,
        submission,
    )
    assert action.diagnosis.misconception_id == "M_SEQ_TYPE_CONFUSION"

    answer_only = TutorEngine(use_llm_phraser=False).step(
        LearnerState(learner_id="synthetic-test", skill_id=problem.skill_id),
        problem,
        "t=5",
    )
    assert answer_only.diagnosis.error_type.value == "unknown"
    assert answer_only.diagnosis.misconception_id is None


def test_hypotheses_are_explicitly_unestablished_and_probes_are_candidates():
    hypotheses = dbe.root_cause_hypotheses("2025_P1_Q2")
    assert len(hypotheses) == 4
    assert all(item["claim_type"] == "educator_hypothesis" for item in hypotheses)
    assert all(item["established"] is False for item in hypotheses)
    assert all(item["probe"]["prompt"] for item in hypotheses)


def test_analyst_reports_dbe_scope_support_and_unavailable_real_evidence_by_default():
    report = diagnostic_evidence_report()
    assert report["question_id"] == "2025_P1_Q2"
    assert report["year"] == 2025
    assert report["real_learner_evidence"]["status"] == "unavailable"
    assert report["real_learner_evidence"]["attempt_records"] is None
    assert len(report["tutor_diagnosis_coverage"]["supported"]) == 4
    assert report["candidate_root_causes_and_probes"]
    assert all(
        item["established"] is False
        for item in report["candidate_root_causes_and_probes"]
    )
    assert all(
        item["scope"] == "question_level_unscoped"
        for item in report["candidate_teaching_improvements"]
    )
    unsupported_aspects = {
        aspect
        for item in report["tutor_diagnosis_coverage"]["unsupported_or_untested"]
        for aspect in item["documented_aspects_not_supported"]
    }
    assert "failure to cross-multiply or expand correctly" in unsupported_aspects
    assert "first-term substitution error 4(1)-1 instead of 4k-1" in unsupported_aspects
    skills = {item["skill_id"] for item in report["skill_reports"]}
    assert skills == {
        "sequences.gp.ratio", "sequences.gp.sum_infinity",
        "sequences.ap.difference", "sequences.ap.sum",
    }
    assert any(
        item["subquestion_ref"] is None
        for item in report["tutor_diagnosis_coverage"]["unsupported_or_untested"]
    )


def test_analyst_counts_only_recorded_real_learner_tier_without_exposing_ids(tmp_path):
    store = open_store(tmp_path / "2025-diagnostic-evidence.sqlite")
    try:
        for index, provenance in enumerate((
            "real_learner", "development", "synthetic", "unknown"
        )):
            learner_id = f"TEST-{index}"
            store.load_learner(learner_id)
            session_id = store.start_session(learner_id, "sequences.gp.ratio")
            store.save_attempt(
                session_id, learner_id, "sequences.gp.ratio",
                response="t=5", diagnosis_rule_id="D_TEST",
                misconception_id="M_SEQ_TYPE_CONFUSION",
                hint_level=None, error_type="procedural",
                evidence={"test_case": index},
                question_id="2025_P1_Q2.1.1",
                provenance=provenance,
                attempt_id=f"att-dbe-test-{index}",
            )
        report = diagnostic_evidence_report("2025_P1_Q2", conn=store.conn)
        real = report["real_learner_evidence"]
        assert real["status"] == "available_by_recorded_provenance"
        assert real["attempt_records"] == 1
        assert real["attempts_by_skill"] == {"sequences.gp.ratio": 1}
        assert real["attempts_by_misconception"] == {
            "M_SEQ_TYPE_CONFUSION": 1
        }
        assert real["provenance_counts"] == {
            "real_learner": 1, "development": 1,
            "synthetic": 1, "unknown": 1,
        }
        assert real["identity_independently_verified"] is False
        assert all(f"TEST-{index}" not in repr(report) for index in range(4))
        assert all(f"att-dbe-test-{index}" not in repr(report) for index in range(4))
    finally:
        store.close()


def test_dbe_rows_are_not_individual_learner_observations():
    report = diagnostic_evidence_report()
    assert any(
        "not individual learner observations" in limitation
        for limitation in report["limitations"]
    )
    assert any(
        "prevalence" in limitation and "effectiveness" in limitation
        for limitation in report["limitations"]
    )
