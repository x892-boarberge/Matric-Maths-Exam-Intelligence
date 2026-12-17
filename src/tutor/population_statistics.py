"""Aggregate categorical association calculations.

Callers must establish eligibility, independent sampling units and comparable
assessment conditions before inference. This module does not certify those
conditions or infer national representativeness from app membership.
"""
from numbers import Integral
from math import sqrt

from scipy.stats import chi2_contingency


def categorical_association(counts, *, evidence_origin, independent_units_verified=False,
                            comparable_measurement_verified=False):
    """Analyse a rectangular contingency table of independent unit counts.

    Synthetic controls can exercise the mathematics, never support population
    claims. Authentic data require explicit upstream design verification.
    """
    if evidence_origin not in {"synthetic", "real_learner", "development", "unknown"}:
        raise ValueError("Unsupported evidence origin")
    rows = [list(row) for row in counts]
    if len(rows) < 2 or len(rows[0]) < 2 or any(len(r) != len(rows[0]) for r in rows):
        raise ValueError("Require a rectangular table with at least two rows and columns")
    if any(isinstance(v, bool) or not isinstance(v, Integral) or v < 0
           for row in rows for v in row):
        raise ValueError("Counts must be nonnegative integers")
    rows = [[int(v) for v in row] for row in rows]
    n = sum(map(sum, rows))
    result = dict(n=n, counts=rows, evidence_origin=evidence_origin,
                  chi2=None, p_value=None, dof=None, cramers_v=None,
                  minimum_expected=None, status="descriptive_only",
                  population_claim_authorized=False)
    if not independent_units_verified or not comparable_measurement_verified:
        result["reason"] = "measurement_or_independence_not_verified"
        return result
    if evidence_origin not in {"synthetic", "real_learner"}:
        result["reason"] = "ineligible_evidence_origin"
        return result
    if any(sum(r) == 0 for r in rows) or any(sum(c) == 0 for c in zip(*rows)):
        result["reason"] = "empty_margin"
        return result
    chi2, p, dof, expected = chi2_contingency(rows, correction=False)
    result["minimum_expected"] = float(expected.min())
    # Conservative Pearson approximation gate; sparse tables need another method.
    if expected.min() < 5:
        result["reason"] = "sparse_expected_counts"
        return result
    result.update(chi2=float(chi2), p_value=float(p), dof=int(dof),
                  cramers_v=sqrt(float(chi2) / (n * min(len(rows)-1, len(rows[0])-1))),
                  status="synthetic_control" if evidence_origin == "synthetic"
                  else "conditional_association",
                  reason=None)
    return result
