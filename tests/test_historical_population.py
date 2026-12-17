import pytest
from src.tutor.historical_population import analyze_historical_population

T = "2026-07-01T00:00:00+00:00"


def record(lid, passed, **extra):
    return dict(learner_id=lid, assessment_id="x", origin="synthetic",
                purpose="independent_reassessment", assisted=False,
                previously_exposed=False, mathematically_verified=True,
                passed=passed, timestamp=T) | extra


def member(lid, school, start="2026-01-01T00:00:00+00:00", end=None):
    return dict(learner_id=lid, path=["p", "d", school, "c"], start=start, end=end)


def run(records, memberships):
    return analyze_historical_population(records, memberships,
                                         assessment_id="x", origin="synthetic")


def test_transfer_boundary_and_variance():
    r = run([record("a", True), record("b", False)],
            [member("a", "old", end=T), member("a", "new", start=T),
             member("b", "old")])
    assert r["n"] == 2
    assert r["levels"]["school"]["incremental_sum_squares"] == pytest.approx(.5)
    assert r["within_classroom_sum_squares"] == 0
    assert sum(x["incremental_sum_squares"] for x in r["levels"].values()) + r["within_classroom_sum_squares"] == pytest.approx(r["total_sum_squares"])


def test_exclusions():
    r = run([record("a", True), record("a", False),
             record("b", True, assisted=True), record("c", True),
             record("d", True)],
            [member("a", "s"), member("d", "s"), member("d", "t")])
    assert r["n"] == 0
    assert r["observed_success_rate"] is None
    assert r["exclusions"] == {"repeated_eligible_learner": 1,
                               "ineligible_record": 1,
                               "missing_or_ambiguous_membership": 2}


def test_within_classroom_variation():
    r = run([record("a", True), record("b", False)],
            [member("a", "s"), member("b", "s")])
    assert r["within_classroom_sum_squares"] == pytest.approx(.5)
    assert not r["population_claim_authorized"]
    assert r["p_value"] is None
