"""MM-PI-03: actual Tanaka delivery and persistence, not just pure predicates."""
import json
import pytest
from scripts import cli_tutor
from src.tutor.presentation_assessment import assess_presentation, append_feedback, catalogue
from src.tutor.schemas import LearnerState, Problem
from src.tutor.tutor_engine import TutorEngine
from src.tutor.math_grader import grade
from src.tutor.step_grader import grade_steps_inline
from tests.test_variant_assessment_delivery import _approved, _store


def status(result, rule):
    return next(row["status"] for row in result["assessments"] if row["rule_id"] == rule)


@pytest.mark.parametrize("year", [2016, 2025, 2030])
@pytest.mark.parametrize("answer,expected", [("P(A) = 2", "triggered"), ("1/2", "not_triggered"), ("unknown", "not_assessable")])
def test_tanaka_three_states_year_independent(year, answer, expected):
    p = Problem(f"{year}_P1_Q1", "probability.set", "Probability", "", "",
                "Calculate the probability of A.", "1/2")
    a = TutorEngine(use_llm_phraser=False).step(LearnerState("synthetic", p.skill_id), p, answer)
    assert status(a.presentation, "PR_PROB_014") == expected
    advice = catalogue()["PR_PROB_014"]["advice"]
    assert a.tutor_message.count(advice) == int(expected == "triggered")
    assert a.presentation["marking_effect"] == "none"


@pytest.mark.parametrize("qid,rule,answer,correct", [
    ("2025_P1_Q11.1.2", "PR_PROB_014", "P=2", "P=12/35"),
    ("2024_P1_Q7.1", "PR_FIN_009", "A = R6860.1", "A = R6860.10"),
])
def test_actual_authorized_variant_delivery(tmp_path, capsys, qid, rule, answer, correct):
    p, pool = _approved(qid)
    item = pool[0]
    store = _store(tmp_path, p)
    try:
        for response, expected in [(answer, "triggered"), (correct, "not_triggered"), ("unknown", "not_assessable")]:
            result, attempt = cli_tutor._assess_and_record_variant(
                store, "synthetic", "session", p, item, [response], source_provenance="synthetic")
            assert result.answer == grade(response, result.expected_answer)
            assert result.marking == grade_steps_inline(item["step_scheme"], [response])
            assert status(result.presentation, rule) == expected
            assert json.loads(store.conn.execute(
                "SELECT evidence_json FROM attempt WHERE attempt_id=?", (attempt,)).fetchone()[0])["presentation"] == result.presentation
            # Avoid opening an unrelated teaching probe in this UI assertion.
            import src.tutor.teaching_objectives as objectives
            from unittest.mock import patch
            with patch.object(objectives, "find_for", return_value=None):
                cli_tutor._deliver_variant_feedback(store, attempt, p, item, result)
            assert capsys.readouterr().out.count(catalogue()[rule]["advice"]) == int(expected == "triggered")
    finally:
        store.close()


def test_counting_and_rates_do_not_inherit_context():
    for skill, prompt, expected in [
        ("probability.counting", "How many different codes can be formed?", "67 600"),
        ("finance.simple_interest", "Determine the rate of depreciation.", "r=12.5%"),
        ("algebra", "Solve for x", "x=2"),
    ]:
        result = assess_presentation(skill, prompt, expected, ["2"])
        assert all(row["status"] == "not_assessable" for row in result["assessments"])
        assert not result["feedback"]


def test_no_duplicate_advice_or_currency_only_false_positive():
    result = assess_presentation("finance.compound", "Calculate the amount.", "A=R12.30", ["12,30"])
    assert status(result, "PR_FIN_009") == "not_triggered"
    assert result["other_rules_not_assessed"] == 170
    result = assess_presentation("finance.compound", "Calculate the amount.", "A=R12.30", ["R12.3"])
    text = append_feedback("", result)
    assert append_feedback(text, result) == text
