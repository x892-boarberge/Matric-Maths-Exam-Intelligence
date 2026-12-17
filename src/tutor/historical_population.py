"""Research-only analysis of explicitly sourced assessment and membership records.

No historical membership is inferred from current membership. No operational
mastery decision is changed. Inputs must come from an audited evidence export.
"""
from datetime import datetime
from collections import defaultdict
from math import isfinite
from statistics import mean


def _time(value):
    t = datetime.fromisoformat(value)
    if t.utcoffset() is None:
        raise ValueError("Timezone-aware timestamps required")
    return t


def analyze_historical_population(assessments, memberships, *, assessment_id,
                                  origin="real_learner"):
    """One eligible outcome per learner; nested descriptive variance decomposition.

    Membership intervals are half-open [start, end). Path order is province,
    district, school, classroom. Repeated eligible outcomes are excluded rather
    than selecting the best result. No iid p-values are produced.
    """
    if origin not in {"real_learner", "synthetic"} or not assessment_id:
        raise ValueError("Explicit assessment and eligible origin required")
    history = defaultdict(list)
    for m in memberships:
        start = _time(m["start"])
        end = _time(m["end"]) if m["end"] is not None else None
        path = tuple(m["path"])
        if len(path) != 4 or any(not isinstance(x, str) or not x for x in path):
            raise ValueError("Complete institutional path required")
        if end is not None and end <= start:
            raise ValueError("Invalid membership interval")
        history[m["learner_id"]].append((start, end, path))
    candidates = defaultdict(list)
    excluded = defaultdict(int)
    for a in assessments:
        if a.get("assessment_id") != assessment_id:
            continue
        if (a.get("origin") != origin or a.get("purpose") != "independent_reassessment"
                or a.get("assisted") is not False or a.get("previously_exposed") is not False
                or a.get("mathematically_verified") is not True
                or type(a.get("passed")) is not bool):
            excluded["ineligible_record"] += 1
            continue
        candidates[a["learner_id"]].append(a)
    observations = []
    for learner, records in candidates.items():
        if len(records) != 1:
            excluded["repeated_eligible_learner"] += 1
            continue
        a = records[0]
        t = _time(a["timestamp"])
        matches = [path for start, end, path in history[learner]
                   if start <= t and (end is None or t < end)]
        if len(matches) != 1:
            excluded["missing_or_ambiguous_membership"] += 1
            continue
        observations.append((matches[0], int(a["passed"])))
    n = len(observations)
    overall = mean(y for _, y in observations) if n else None
    previous = 0.0
    levels = {}
    for depth, label in enumerate(("province", "district", "school", "classroom"), 1):
        groups = defaultdict(lambda: [0, 0])
        for path, y in observations:
            cell = groups[path[:depth]]
            cell[0] += 1
            cell[1] += y
        between = sum(k * (s/k - overall)**2 for k, s in groups.values()) if n else 0.0
        levels[label] = {"groups": len(groups),
                         "incremental_sum_squares": max(0.0, between - previous)}
        previous = between
    total = sum((y-overall)**2 for _, y in observations) if n else 0.0
    return {"assessment_id": assessment_id, "origin": origin, "n": n,
            "observed_success_rate": overall, "exclusions": dict(excluded),
            "levels": levels, "total_sum_squares": total,
            "within_classroom_sum_squares": max(0.0, total-previous),
            "analysis_scope": "nested_descriptive_variance",
            "population_claim_authorized": False,
            "p_value": None}
