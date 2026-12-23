"""MM-REASON-001: lexical similarity must not certify contradictory proofs.

Acceptance tests, not evidence of a completed correction.
"""
import pytest

from src.tutor.math_grader import MatchKind, grade

EXPECTED = "Opposite angles of a cyclic quadrilateral are supplementary."


@pytest.mark.parametrize("response", [
    "Opposite angles of a cyclic quadrilateral are not supplementary.",
    "Opposite angles of a cyclic quadrilateral are never supplementary.",
])
def test_contradictory_proof_must_not_match(response):
    assert grade(response, EXPECTED).kind is not MatchKind.MATCH


def test_identical_expected_statement_remains_accepted():
    assert grade(EXPECTED, EXPECTED).kind is MatchKind.MATCH


@pytest.mark.parametrize(("response", "expected"), [
    ("12", "12"),
    ("1/2", "0.5"),
    ("x=3", "x=3"),
])
def test_existing_simple_answer_acceptance(response, expected):
    assert grade(response, expected).kind is MatchKind.MATCH
