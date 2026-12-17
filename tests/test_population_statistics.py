import math

import pytest

from src.tutor.population_statistics import categorical_association


def analyze(table, origin="synthetic", **kwargs):
    flags = dict(independent_units_verified=True, comparable_measurement_verified=True)
    flags.update(kwargs)
    return categorical_association(table, evidence_origin=origin, **flags)


def test_balanced_null():
    r = analyze([[50, 50], [50, 50]])
    assert r["chi2"] == 0
    assert r["p_value"] == 1
    assert r["cramers_v"] == 0


def test_known_association():
    # Expected counts 50 each: four contributions of 400/50.
    r = analyze([[70, 30], [30, 70]])
    assert r["chi2"] == pytest.approx(32)
    assert r["dof"] == 1
    assert r["p_value"] == pytest.approx(math.erfc(4))
    assert r["cramers_v"] == pytest.approx(0.4)
    assert r["status"] == "synthetic_control"
    assert not r["population_claim_authorized"]


def test_million_scale_effect_size_invariant():
    small = analyze([[70, 30], [30, 70]])
    large = analyze([[700000, 300000], [300000, 700000]])
    assert large["chi2"] == pytest.approx(10000 * small["chi2"])
    assert large["cramers_v"] == pytest.approx(small["cramers_v"])


@pytest.mark.parametrize("flag", ["independent_units_verified", "comparable_measurement_verified"])
def test_unverified_design(flag):
    assert analyze([[70, 30], [30, 70]], **{flag: False})["p_value"] is None


@pytest.mark.parametrize("table", [[[1, 2], [2, 1]], [[0, 0], [10, 10]]])
def test_unsupported_tables_are_descriptive(table):
    assert analyze(table)["status"] == "descriptive_only"


@pytest.mark.parametrize("table", [[[True, 2], [2, 1]], [[-1, 2], [2, 1]], [[1.5, 2], [2, 1]], [[1, 2], [3]]])
def test_invalid_counts(table):
    with pytest.raises(ValueError):
        analyze(table)


def test_development_is_not_population_evidence():
    assert analyze([[70, 30], [30, 70]], "development")["p_value"] is None


def test_authentic_association_does_not_certify_representativeness():
    r = analyze([[70, 30], [30, 70]], "real_learner")
    assert r["status"] == "conditional_association"
    assert not r["population_claim_authorized"]
