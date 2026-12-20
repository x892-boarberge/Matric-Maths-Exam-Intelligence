"""Synthetic, additive SIRV-03B multi-predictor diagnostics.

Run from repository root (PYTHONPATH=. for direct script execution).
No operational learner data access. No model/source modifications.
"""
from __future__ import annotations

import argparse
import hashlib
import json
import math
import os
import platform
import resource
import sys
import time
from pathlib import Path

import numpy as np
import scipy
from scipy.special import expit
from src.tutor.hierarchical_regression import HierarchicalREML

SOURCE_SHA = "458c9ffe1a28588ad99b893ba1246aac47399876"
COLUMNS = ("prior", "practice", "context")
TRUTH = dict(zip(COLUMNS, (2.0, -1.25, 0.75)))
VARIANCE_TRUTH = dict(province=1.5, district=1., school=1., classroom=1., residual=2.)

def generate(seed: int, provinces: int = 9, districts: int = 2,
             schools: int = 2, classrooms: int = 2,
             min_learners: int = 5, max_learners: int = 12):
    if min(provinces, districts, schools, classrooms, min_learners) < 1 or max_learners < min_learners:
        raise ValueError("positive hierarchy and valid class size required")
    rng = np.random.default_rng(seed)
    paths, xs, ys = [], [], []
    for p in range(provinces):
        pv = rng.normal(scale=math.sqrt(VARIANCE_TRUTH["province"]))
        for d in range(districts):
            dv = rng.normal()
            for s in range(schools):
                sv = rng.normal()
                for c in range(classrooms):
                    cv, context = rng.normal(size=2)
                    size = int(rng.integers(min_learners, max_learners + 1))
                    for _ in range(size):
                        prior, independent = rng.normal(size=2)
                        practice = .35 * prior + math.sqrt(1 - .35**2) * independent
                        y = (50 + 2 * prior - 1.25 * practice + .75 * context +
                             pv + dv + sv + cv + rng.normal(scale=math.sqrt(2)))
                        paths.append(tuple(map(str, (p, d, s, c))))
                        xs.append((prior, practice, context))
                        ys.append(y)
    return paths, np.asarray(xs), np.asarray(ys)

def select(seed, mechanism, x, y):
    if mechanism == "complete":
        return np.ones(len(y), dtype=bool)
    if mechanism == "MCAR":
        p = np.full(len(y), .70)
    elif mechanism == "MAR":
        p = expit(1 + 1.1 * x[:, 0])
    elif mechanism == "MNAR":
        p = expit(1 + .85 * (y - 50 - x @ np.array(list(TRUTH.values()))))
    else:
        raise ValueError("unknown missingness mechanism")
    p = np.clip(p, .05, .95)
    return np.random.default_rng(seed + 48371).random(len(y)) < p

def selection_audit(paths, y, mask):
    counts = {}
    province_counts = {}
    for path, observed in zip(paths, mask):
        for key, container in ((path, counts), (path[0], province_counts)):
            cell = container.setdefault(key, [0, 0])
            cell[0] += 1
            cell[1] += int(observed)
    return {
        "generated": len(y), "included": int(mask.sum()),
        "fraction": float(mask.mean()), "classrooms": len(counts),
        "classroom_min_observed": min(v[1] for v in counts.values()),
        "classroom_max_observed": max(v[1] for v in counts.values()),
        "classrooms_unobserved": sum(v[1] == 0 for v in counts.values()),
        "province_counts": {k: dict(generated=v[0], included=v[1]) for k, v in sorted(province_counts.items())},
        "mean_outcome_shift": float(y[mask].mean() - y.mean()) if mask.any() else None,
    }

def fit_one(seed, mechanism, mode, data=None):
    paths, x, y = generate(seed) if data is None else data
    mask = select(seed, mechanism, x, y)
    audit = selection_audit(paths, y, mask)
    model = HierarchicalREML(COLUMNS, province_effect=mode)
    start = time.perf_counter()
    try:
        for path, row, outcome, keep in zip(paths, x, y, mask):
            if keep:
                model.add(path, row, outcome)
        ingestion = time.perf_counter() - start
        start_fit = time.perf_counter()
        fit = model.fit()
        return dict(seed=seed, mechanism=mechanism, mode=mode, selection=audit, fit=fit,
                    ingestion_seconds=ingestion, fit_seconds=time.perf_counter() - start_fit)
    except (ValueError, ArithmeticError, np.linalg.LinAlgError) as e:
        return dict(seed=seed, mechanism=mechanism, mode=mode, selection=audit,
                    fit=dict(status="exception", error_type=type(e).__name__, message=str(e)),
                    elapsed_seconds=time.perf_counter() - start)

def wilson(hits, n):
    if not n:
        return None
    z = 1.959963984540054
    p = hits / n
    den = 1 + z*z/n
    mid = (p + z*z/(2*n)) / den
    half = z * math.sqrt(p*(1-p)/n + z*z/(4*n*n)) / den
    return [max(0., mid-half), min(1., mid+half)]

def summarize(rows):
    if not rows or len({r["seed"] for r in rows}) != len(rows):
        raise ValueError("distinct nonempty replicates required")
    mode, mechanism = rows[0]["mode"], rows[0]["mechanism"]
    if any((r["mode"], r["mechanism"]) != (mode, mechanism) for r in rows):
        raise ValueError("summaries must retain scenario and mode")
    total = len(rows)
    accepted = [r["fit"] for r in rows if r["fit"]["status"] == "conditional_reml_fit"]
    slopes = {}
    for name, truth in TRUTH.items():
        estimates = [f["coefficients"][name] for f in accepted]
        errors = np.array([v["estimate"] - truth for v in estimates])
        intervals = [v["interval95"] for v in estimates]
        hits = sum(lo <= truth <= hi for lo, hi in intervals)
        slopes[name] = dict(truth=truth, accepted=len(estimates), hits=hits,
                            bias=float(errors.mean()) if len(errors) else None,
                            rmse=float(np.sqrt(np.mean(errors**2))) if len(errors) else None,
                            mean_width=float(np.mean([hi-lo for lo, hi in intervals])) if intervals else None,
                            conditional_coverage=hits/len(intervals) if intervals else None,
                            unconditional_coverage=hits/total,
                            coverage_wilson95=wilson(hits, total))
    variances = {}
    for name, truth in VARIANCE_TRUTH.items():
        if name == "province" and mode == "fixed":
            continue
        estimates = np.array([f["variance_components"][name] for f in accepted])
        err = estimates - truth
        variances[name] = dict(truth=truth, accepted=len(err),
                               bias=float(err.mean()) if len(err) else None,
                               rmse=float(np.sqrt(np.mean(err**2))) if len(err) else None)
    status_counts = {}
    for r in rows:
        status = r["fit"]["status"]
        status_counts[status] = status_counts.get(status, 0) + 1
    return dict(mode=mode, mechanism=mechanism, attempted=total, accepted=len(accepted),
                status_counts=status_counts, boundary_count=sum(bool(f["boundary"]) for f in accepted),
                slopes=slopes, variances=variances,
                total_generated=sum(r["selection"]["generated"] for r in rows),
                total_included=sum(r["selection"]["included"] for r in rows),
                zero_observed_classrooms=sum(r["selection"]["classrooms_unobserved"] for r in rows),
                population_claim_authorized=False, causal_effect_authorized=False)

def paired_delta(complete, selected):
    refs = {r["seed"]: r["fit"] for r in complete}
    result = {}
    both = [(refs[r["seed"]], r["fit"]) for r in selected
            if refs[r["seed"]]["status"] == r["fit"]["status"] == "conditional_reml_fit"]
    for name in COLUMNS:
        v = [b["coefficients"][name]["estimate"] - a["coefficients"][name]["estimate"]
             for a, b in both]
        result[name] = dict(pairs=len(v), mean_difference=float(np.mean(v)) if v else None)
    return result

def metadata():
    return dict(protocol="SIRV-03B-MP01", source_sha=SOURCE_SHA,
                python=sys.version, numpy=np.__version__, scipy=scipy.__version__,
                platform=platform.platform(),
                source_sha256=hashlib.sha256(Path("src/tutor/hierarchical_regression.py").read_bytes()).hexdigest(),
                blas_threads={k: os.environ.get(k) for k in ("OPENBLAS_NUM_THREADS", "OMP_NUM_THREADS", "MKL_NUM_THREADS")},
                origin="synthetic", population_claim_authorized=False, causal_effect_authorized=False)

def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--output", required=True, type=Path)
    parser.add_argument("--benchmark", action="store_true", help="run only independent large synthetic benchmark")
    args = parser.parse_args()
    start = time.perf_counter()
    if args.benchmark:
        data = generate(2026122201, provinces=9, districts=3, schools=3, classrooms=3,
                        min_learners=40, max_learners=40)
        result = dict(metadata=metadata(), benchmark=fit_one(2026122201, "complete", "fixed", data))
    else:
        groups = {}
        for mode in ("fixed", "random"):
            key = mode + "_complete"
            groups[key] = [fit_one(seed, "complete", mode) for seed in range(2026122001, 2026122025)]
            print(key, len(groups[key]), "completed", flush=True)
        for mechanism in ("complete", "MCAR", "MAR", "MNAR"):
            key = "paired_" + mechanism
            groups[key] = [fit_one(seed, mechanism, "fixed") for seed in range(2026122101, 2026122113)]
            print(key, len(groups[key]), "completed", flush=True)
        result = dict(metadata=metadata(), summaries={k:summarize(v) for k,v in groups.items()},
                      paired_differences={k:paired_delta(groups["paired_complete"],groups["paired_"+k])
                                          for k in ("MCAR","MAR","MNAR")}, runs=groups)
    result["elapsed_seconds"] = time.perf_counter() - start
    result["peak_process_rss_bytes"] = int(resource.getrusage(resource.RUSAGE_SELF).ru_maxrss * (1024 if sys.platform.startswith("linux") else 1))
    result["rss_note"] = "OS process high-water mark including interpreter, imports and datasets; not Python-only allocation."
    with args.output.open("x", encoding="utf-8") as file:
        json.dump(result, file, indent=2, allow_nan=False)
        file.write("\n")

if __name__ == "__main__":
    main()
