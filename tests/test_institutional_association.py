import sqlite3

import pytest

from src.tutor import analyst


@pytest.fixture
def setup(monkeypatch):
    conn = sqlite3.connect(":memory:")
    members = {"a": ["a1", "a1", "a2", "a3"], "b": ["b1", "b2"]}
    monkeypatch.setattr(analyst, "list_descendant_learners",
                        lambda node, conn: members[node])
    yield conn, members
    conn.close()


def compare(conn, outcomes, **kwargs):
    return analyst.compare_assessment_outcomes(
        "a", "b", outcomes, assessment_id="control-1",
        evidence_origin="synthetic", conn=conn, **kwargs)


def test_missing_not_failure_and_duplicate_membership(setup):
    conn, _ = setup
    result = compare(conn, {"a1": True, "a2": False, "b1": True,
                            "outside": False})
    assert result["counts"] == [[1, 1], [1, 0]]
    assert result["groups"][0]["members"] == 3
    assert result["groups"][0]["missing"] == 1
    assert result["groups"][1]["missing"] == 1
    assert result["n"] == 3
    assert result["p_value"] is None
    assert not conn.in_transaction


def test_overlap_rejected(setup):
    conn, members = setup
    members["b"].append("a1")
    with pytest.raises(ValueError, match="overlap"):
        compare(conn, {})
    assert not conn.in_transaction


def test_caller_transaction_preserved(setup):
    conn, _ = setup
    conn.execute("BEGIN")
    compare(conn, {})
    assert conn.in_transaction


def test_non_boolean_outcomes_rejected(setup):
    conn, _ = setup
    with pytest.raises(ValueError, match="booleans"):
        compare(conn, {"a1": 1})


def test_large_disjoint_groups(setup):
    conn, members = setup
    members["a"] = [f"a{i}" for i in range(100)]
    members["b"] = [f"b{i}" for i in range(100)]
    outcomes = {f"a{i}": i < 70 for i in range(100)}
    outcomes.update({f"b{i}": i < 30 for i in range(100)})
    result = compare(conn, outcomes, independent_units_verified=True,
                     comparable_measurement_verified=True)
    assert result["chi2"] == pytest.approx(32)
    assert result["cramers_v"] == pytest.approx(0.4)
    assert result["status"] == "synthetic_control"
    assert not result["population_claim_authorized"]
