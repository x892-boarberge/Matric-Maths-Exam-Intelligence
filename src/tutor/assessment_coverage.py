"""Descriptive roster-based assessment coverage; no population inference."""
from collections import defaultdict
from math import isfinite

def assessment_coverage(roster, outcomes, *, missing_success_rates=(0, .25, .5, .75, 1)):
    """Roster maps unique learner IDs to historical four-level paths.
    Outcomes maps assessed IDs to verified boolean outcomes; absent IDs are missing.
    Sensitivity scenarios are assumptions, not imputations or confidence intervals.
    """
    rates = tuple(missing_success_rates)
    if any(isinstance(r, bool) or not isinstance(r, (int,float)) or not isfinite(r)
           or not 0 <= r <= 1 for r in rates):
        raise ValueError("Scenario rates must be finite probabilities")
    if set(outcomes) - set(roster):
        raise ValueError("Outcome outside eligible roster")
    if any(type(v) is not bool for v in outcomes.values()):
        raise ValueError("Verified boolean outcomes required")
    groups = defaultdict(lambda: [0,0,0])
    for learner, path in roster.items():
        if not isinstance(path, (tuple,list)) or len(path) != 4 or any(
            not isinstance(x,str) or not x for x in path):
            raise ValueError("Complete historical membership required")
        for depth in range(5):
            g = groups[tuple(path[:depth])]
            g[0] += 1
            if learner in outcomes:
                g[1] += 1
                g[2] += outcomes[learner]
    def summarize(n,a,s):
        m = n-a
        return dict(enrolled=n, assessed=a, successful=s, missing=m,
                    coverage=a/n if n else None,
                    observed_success=s/a if a else None,
                    identification_bounds=(s/n,(s+m)/n) if n else None,
                    sensitivity=[dict(assumed_missing_success=r,
                                      roster_success=(s+r*m)/n if n else None)
                                 for r in rates])
    groups.setdefault((), [0,0,0])
    return dict(groups={p:summarize(*v) for p,v in groups.items()},
                missingness_mechanism="unknown", population_claim_authorized=False)
