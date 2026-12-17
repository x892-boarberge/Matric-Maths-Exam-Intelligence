"""Synthetic analytic controls; no learner database or external LLM."""
from datetime import datetime, timedelta

import pytest

from scripts.statistical_report import (
    beta_p_above, beta_posterior, wilson_ci, trajectory_regression, fmt_pct,
)


def test_uniform_prior_without_observations():
    assert beta_p_above(0, 0) == pytest.approx(0.4)
    assert beta_posterior(0, 0) == pytest.approx((0.5, 0.025, 0.975))


def test_nonuniform_prior_without_observations():
    # Beta(2,1) CDF = x**2.
    assert beta_p_above(0, 0, 0.6, 2, 1) == pytest.approx(0.64)
    assert beta_posterior(0, 0, 2, 1) == pytest.approx(
        (2/3, 0.025**0.5, 0.975**0.5))


def test_posterior_polynomial_oracle():
    # Beta(3,2) CDF = 4*x**3 - 3*x**4.
    assert beta_p_above(2, 3) == pytest.approx(1 - 4*0.6**3 + 3*0.6**4)
    assert beta_posterior(2, 3)[0] == pytest.approx(0.6)


def test_missing_wilson_is_not_failure():
    assert wilson_ci(0, 0) == (None, None, None)
    assert fmt_pct(*wilson_ci(0, 0)) == "unavailable"
    assert wilson_ci(0, 4)[0] == 0


def test_wilson_symmetric_oracle():
    assert wilson_ci(2, 4, 2) == pytest.approx(
        (0.5, 0.5 - 0.5/2**0.5, 0.5 + 0.5/2**0.5))


@pytest.mark.parametrize("k,n", [(-1, 2), (3, 2), (0, -1), (0.5, 2), (True, 2)])
def test_invalid_counts(k, n):
    for fn in (wilson_ci, beta_posterior, beta_p_above):
        with pytest.raises(ValueError):
            fn(k, n)


@pytest.mark.parametrize("a,b", [(0, 1), (1, -1), (float("nan"), 1), (1, float("inf"))])
def test_invalid_prior(a, b):
    with pytest.raises(ValueError):
        beta_posterior(0, 0, a, b)
    with pytest.raises(ValueError):
        beta_p_above(0, 0, prior_alpha=a, prior_beta=b)


@pytest.mark.parametrize("t", [-0.1, 1.1, float("nan")])
def test_invalid_threshold(t):
    with pytest.raises(ValueError):
        beta_p_above(0, 0, t)


def test_regression_no_time_variation():
    result = trajectory_regression([datetime(2026, 1, 1)] * 5, [0, 0, 1, 1, 1])
    assert result["slope"] is None
    assert result["p_value"] is None
    assert result["direction"] == "no time variation"


def test_regression_analytic_slope():
    times = [datetime(2026, 1, 1) + timedelta(days=i) for i in range(5)]
    assert trajectory_regression(times, [0, 0, 1, 1, 1])["slope"] == pytest.approx(0.3)


def test_regression_invalid_inputs():
    with pytest.raises(ValueError):
        trajectory_regression([], [1])
    with pytest.raises(ValueError):
        trajectory_regression([datetime(2026, 1, 1)], [2])
