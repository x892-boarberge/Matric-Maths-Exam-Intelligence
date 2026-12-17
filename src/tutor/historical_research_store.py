"""Read-only research adapter for audited historical evidence tables.

The tables are an explicit export contract, not a migration of legacy attempts.
Missing tables fail closed. No current membership is substituted.
"""
import sqlite3
from contextlib import closing
import warnings
from pathlib import Path
import json

from .historical_population import analyze_historical_population


def analyze_database(path, *, assessment_id, origin="real_learner"):
    with closing(sqlite3.connect(Path(path).resolve().as_uri() + "?mode=ro", uri=True)) as conn:
        try:
            conn.row_factory = sqlite3.Row
            conn.execute("BEGIN")
            assessments = []
            for row in conn.execute(
                "SELECT learner_id, assessment_id, origin, purpose, assisted, "
                "previously_exposed, mathematically_verified, passed, timestamp "
                "FROM research_assessment WHERE assessment_id = ?", (assessment_id,)
            ):
                a = dict(row)
                for key in ("assisted", "previously_exposed", "mathematically_verified", "passed"):
                    v = a[key]
                    a[key] = bool(v) if type(v) is int and v in (0, 1) else None
                assessments.append(a)
            memberships = []
            for row in conn.execute(
                "SELECT learner_id, start, end, path_json FROM research_membership "
                "WHERE learner_id IN (SELECT learner_id FROM research_assessment "
                "WHERE assessment_id = ?)", (assessment_id,)
            ):
                m = dict(row)
                m["path"] = json.loads(m.pop("path_json"))
                memberships.append(m)
            return analyze_historical_population(assessments, memberships,
                                                 assessment_id=assessment_id, origin=origin)
        finally:
            conn.rollback()


def fit_nested_gaussian(outcomes, paths):
    """REML random-intercept model for continuous outcomes, not binary marks.

    Optional statsmodels dependency. No fixed-effect causal claims. Reject
    unreplicated nesting and nonconvergence rather than publish estimates.
    """
    import numpy as np
    import pandas as pd
    import statsmodels.formula.api as smf

    y = np.asarray(outcomes, dtype=float)
    if y.ndim != 1 or len(y) != len(paths) or not np.isfinite(y).all():
        raise ValueError("Aligned finite continuous outcomes required")
    if len(y) < 20 or len(set(y)) < 3:
        raise ValueError("Insufficient continuous outcome variation")
    if any(len(p) != 4 or any(not isinstance(v, str) or not v for v in p) for p in paths):
        raise ValueError("Complete nested paths required")
    names = ("province", "district", "school", "classroom")
    data = pd.DataFrame({"outcome": y})
    for depth, name in enumerate(names, 1):
        data[name] = [json.dumps(p[:depth]) for p in paths]
        if data[name].nunique() < 2:
            raise ValueError("Unreplicated institutional level")
        if depth > 1 and data[name].nunique() <= data[names[depth-2]].nunique():
            raise ValueError("Confounded nested levels")
    if data["classroom"].nunique() >= len(y):
        raise ValueError("No within-classroom replication")
    model = smf.mixedlm("outcome ~ 1", data, groups=data["province"],
                        re_formula="1", vc_formula={name: "0 + C(" + name + ")"
                        for name in names[1:]})
    from statsmodels.tools.sm_exceptions import ConvergenceWarning
    with warnings.catch_warnings(record=True) as caught:
        warnings.simplefilter('always', ConvergenceWarning)
        fit = model.fit(reml=True)
    if any(issubclass(w.category, ConvergenceWarning) for w in caught):
        return {'status': 'fit_warning', 'warnings': [str(w.message) for w in caught],
                'population_claim_authorized': False}
    if not fit.converged:
        return {"status": "not_converged", "population_claim_authorized": False}
    components = dict(zip(model.exog_vc.names, map(float, fit.vcomp)))
    components["province"] = float(fit.cov_re.iloc[0, 0])
    components["residual"] = float(fit.scale)
    if not all(np.isfinite(v) and v >= 0 for v in components.values()):
        return {"status": "invalid_fit", "population_claim_authorized": False}
    return {"status": "conditional_reml_fit", "n": len(y),
            "variance_components": components, "population_claim_authorized": False,
            "scope": "continuous_outcome_random_intercepts"}
