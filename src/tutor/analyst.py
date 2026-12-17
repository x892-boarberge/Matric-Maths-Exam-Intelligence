"""analyst.py — deterministic query tools Tanaka calls during analysis.

Design principle: numbers are deterministic. The LLM chooses which tool
to call and interprets the result. Every function returns a dict with the
number AND the query that produced it, so the answer can be audited.

Cost transparency:
  find_anomaly  - O(snapshots)  - reads node history (cheap)
  compare       - O(1)          - two node snapshots (cheap)
  slice_learners - O(filtered)  - raw attempt scan (costly at scale)
  correlate     - O(learners)   - per-learner aggregation (costly at scale)

Functions named *_cheap can be called freely. Functions named *_scan
require explicit intent — they read raw data.

No LLM is invoked by any function in this module.
"""
import json
import math
import sqlite3
import statistics
from pathlib import Path
from datetime import datetime, timezone, timedelta
from collections import defaultdict, Counter

from .cohort_nodes import (
    DB, get_node, list_members, list_descendant_learners,
    current_source_generation, _snapshot_freshness_status, get_rebuild_status,
    _journal_freshness_evidence, _evidence_eligibility_policy,
    _attach_snapshot_provenance,
    EVIDENCE_ELIGIBILITY_POLICY_VERSION,
    _source_generation_trigger_gaps,
    _mandatory_source_generation_trigger_gaps,
    _mastery_source_availability,
    _snapshot_state_distribution_issues,
    _unique_json_object,
)


def _find_root():
    r = Path(".").resolve()
    for c in [r, *r.parents]:
        if (c / "src" / "tutor").is_dir():
            return c
    return r


ROOT = _find_root()


def _readonly_connection():
    path = Path(DB).resolve()
    if not path.is_file():
        raise FileNotFoundError(f"Analytical database not found: {path}")
    return sqlite3.connect(
        path.as_uri() + "?mode=ro",
        uri=True,
        isolation_level=None,
    )


_GENERAL_SNAPSHOT_METRICS = frozenset({
    "learner_count",
    "active_count",
    "attempt_count",
    "pass_count",
    "questions_asked",
    "answers_given",
    "answer_acceptance",
    "improvement_after",
})
_MASTERY_DEPENDENT_METRICS = frozenset({"pending_retention"})
_DEFAULT_COMPARISON_METRICS = (
    "learner_count", "active_count", "attempt_count", "pass_count",
)


def _decode_source_missing(value):
    if value is None:
        return None
    try:
        decoded = json.loads(value) if isinstance(value, str) else value
    except json.JSONDecodeError:
        return None
    return decoded if isinstance(decoded, list) else None


def _snapshot_evidence_metadata(snapshot):
    missing = snapshot.get("source_missing")
    return {
        "data_version": snapshot.get("data_version"),
        "source_generation": snapshot.get("source_generation"),
        "current_source_generation": snapshot.get("current_source_generation"),
        "freshness_status": snapshot.get("freshness_status", "unknown"),
        "source_missing": missing,
        "source_coverage_status": (
            "unknown" if missing is None else
            "incomplete" if missing else "complete"
        ),
        "snapshot_source_missing": snapshot.get("snapshot_source_missing"),
        "snapshot_source_coverage_status": snapshot.get(
            "snapshot_source_coverage_status", "unknown"
        ),
        "source_tracking_gaps": snapshot.get("source_tracking_gaps", {}),
        "current_source_availability": snapshot.get(
            "current_source_availability", {}
        ),
        "last_rebuild_status": snapshot.get("last_rebuild_status", "unknown"),
        "last_rebuild_error": snapshot.get("last_rebuild_error"),
        "journal_freshness": snapshot.get(
            "journal_freshness",
            {"status": "unverified", "state": "unverified"},
        ),
        "evidence_provenance": snapshot.get("evidence_provenance"),
        "evidence_eligibility_policy_version": (
            EVIDENCE_ELIGIBILITY_POLICY_VERSION
        ),
        "evidence_eligibility": snapshot.get(
            "evidence_eligibility",
            _evidence_eligibility_policy(),
        ),
        "mastery_metric_status": snapshot.get("mastery_metric_status", "unknown"),
        "mastery_freshness_status": snapshot.get(
            "mastery_freshness_status", "unknown"
        ),
        "mastery_evidence_coverage": snapshot.get("mastery_evidence_coverage"),
        "classification_status": snapshot.get("classification_status", "unknown"),
    }


def _comparison_evidence_metadata(node_a, node_b):
    return {
        "node_a_evidence": _snapshot_evidence_metadata(node_a),
        "node_b_evidence": _snapshot_evidence_metadata(node_b),
    }


def _comparison_unavailable(node_a, node_b, metric, reason):
    """Return an unavailable comparison without implying a numeric result."""
    result = {
        "error": "metric comparison unavailable",
        "comparison_status": "unavailable",
        "node_a": node_a.get("node_id"),
        "node_b": node_b.get("node_id"),
        "metric": metric,
        "reason": reason,
        "node_a_freshness": node_a.get("freshness_status", "unknown"),
        "node_b_freshness": node_b.get("freshness_status", "unknown"),
    }
    result.update(_comparison_evidence_metadata(node_a, node_b))
    return result


def _numeric_metric_issue(snapshot, metric, cohort_label):
    if metric not in snapshot:
        return f"{cohort_label} snapshot does not contain metric {metric!r}"
    value = snapshot[metric]
    if value is None:
        return f"{cohort_label} metric {metric!r} is unavailable (null)"
    if type(value) not in (int, float) or not math.isfinite(value):
        return f"{cohort_label} metric {metric!r} is not a finite number"
    return None


def _mastery_metric_issue(snapshot, cohort_label):
    status = snapshot.get("mastery_metric_status", "unknown")
    if status != "available":
        return f"{cohort_label} mastery metric status is {status!r}"
    freshness = snapshot.get("mastery_freshness_status", "unknown")
    if freshness != "fresh":
        return f"{cohort_label} mastery freshness status is {freshness!r}"
    coverage = snapshot.get("mastery_evidence_coverage")
    if not isinstance(coverage, dict) or coverage.get("status") != "complete":
        coverage_status = (
            coverage.get("status", "unknown")
            if isinstance(coverage, dict) else "unknown"
        )
        return f"{cohort_label} mastery evidence coverage is {coverage_status!r}"
    availability = snapshot.get("current_source_availability")
    mastery_source = (
        availability.get("mastery_decision")
        if isinstance(availability, dict) else None
    )
    if (
        not isinstance(mastery_source, dict)
        or mastery_source.get("status") != "available"
    ):
        return f"{cohort_label} current mastery source is unavailable"
    return None


def _history_evidence_metadata(snapshots):
    return [
        {
            "data_version": snapshot.get("data_version"),
            **_snapshot_evidence_metadata(snapshot),
        }
        for snapshot in snapshots
    ]


def _get_snapshots(node_id, limit=10, conn=None):
    """Internal: fetch N most recent snapshots of a node, newest first."""
    close_after = False
    if conn is None:
        conn = _readonly_connection()
        conn.row_factory = sqlite3.Row
        close_after = True
    read_transaction_started = False
    try:
        if not conn.in_transaction:
            conn.execute("BEGIN")
            read_transaction_started = True
        cur = conn.execute(
            "SELECT * FROM cohort_node WHERE node_id = ? "
            "ORDER BY computed_at DESC LIMIT ?",
            (node_id, limit),
        )
        rows = cur.fetchall()
        columns = [column[0] for column in cur.description]
        generation = current_source_generation(conn)
        trigger_gaps = _source_generation_trigger_gaps(conn)
        general_tracking_gaps = _mandatory_source_generation_trigger_gaps(
            trigger_gaps
        )
        mastery_available, mastery_issues = _mastery_source_availability(
            conn, trigger_gaps
        )
        rebuild_status = get_rebuild_status(conn, node_id)
        snapshots = []
        for row in rows:
            snapshot = (
                dict(row) if hasattr(row, "keys")
                else dict(zip(columns, row))
            )
            journal_evidence = _journal_freshness_evidence(
                conn,
                node_id,
                snapshot_data_version=snapshot.get("data_version"),
                snapshot_generation=snapshot.get("source_generation"),
            )
            snapshot_missing = _decode_source_missing(
                snapshot.get("source_missing")
            )
            snapshot["snapshot_source_missing"] = snapshot_missing
            snapshot["freshness_status"] = _snapshot_freshness_status(
                snapshot.get("source_generation"), generation,
                source_tracking_complete=not general_tracking_gaps,
                rebuild_status=rebuild_status,
                journal_evidence=journal_evidence,
            )
            snapshot["journal_freshness"] = journal_evidence
            _attach_snapshot_provenance(snapshot)
            snapshot["source_tracking_gaps"] = trigger_gaps
            snapshot["current_source_availability"] = {
                "mastery_decision": {
                    "status": "available" if mastery_available else "unavailable",
                    "issues": mastery_issues,
                }
            }
            mastery_captured = (
                snapshot_missing is not None
                and "mastery_decision" not in snapshot_missing
            )
            if snapshot_missing is not None:
                current_missing = (
                    [] if mastery_available else ["mastery_decision"]
                )
                snapshot["source_missing"] = sorted(
                    set(snapshot_missing) | set(current_missing)
                )
            else:
                snapshot["source_missing"] = None
            snapshot["source_coverage_status"] = (
                "unknown" if snapshot["source_missing"] is None else
                "incomplete" if snapshot["source_missing"] else "complete"
            )
            try:
                distribution = json.loads(
                    snapshot.get("state_distribution") or "{}",
                    object_pairs_hook=_unique_json_object,
                )
            except (json.JSONDecodeError, TypeError, ValueError):
                distribution = None
            distribution_issues = _snapshot_state_distribution_issues(
                distribution, snapshot.get("learner_count"),
                snapshot.get("active_count"),
            )
            active = snapshot.get("active_count")
            unknown = (
                distribution.get("unclassified")
                if not distribution_issues else None
            )
            known = (
                active - unknown
                if type(active) is int and type(unknown) is int else None
            )
            if not mastery_captured or not mastery_available:
                mastery_coverage = "unavailable"
            elif distribution_issues:
                mastery_coverage = "unknown"
            elif active == 0 or known == 0:
                mastery_coverage = "unavailable"
            elif unknown:
                mastery_coverage = "partial"
            else:
                mastery_coverage = "complete"
            snapshot["mastery_evidence_coverage"] = {
                "status": mastery_coverage,
                "active_learners": active if type(active) is int else None,
                "learners_with_qualifying_evidence": (
                    known if mastery_captured and mastery_available
                    and not distribution_issues else None
                ),
                "learners_without_qualifying_evidence": (
                    unknown if mastery_captured and mastery_available
                    and not distribution_issues else None
                ),
            }
            snapshot["mastery_metric_status"] = {
                "complete": "available", "partial": "partial",
            }.get(mastery_coverage, "unavailable")
            snapshot["mastery_freshness_status"] = (
                snapshot["freshness_status"]
                if mastery_captured and mastery_available else "unavailable"
            )
            if distribution_issues or not mastery_captured or not mastery_available:
                snapshot["classification_status"] = "unavailable"
            elif unknown and known:
                snapshot["classification_status"] = "partial"
            elif unknown:
                snapshot["classification_status"] = "unavailable"
            else:
                snapshot["classification_status"] = "available"
            snapshot["classification_validation_issues"] = distribution_issues
            snapshot["last_rebuild_status"] = (
                rebuild_status["status"] if rebuild_status else "unknown"
            )
            snapshot["last_rebuild_error"] = (
                rebuild_status["error"] if rebuild_status else None
            )
            snapshots.append(snapshot)
        return snapshots
    except Exception:
        if read_transaction_started and conn.in_transaction:
            conn.rollback()
        raise
    finally:
        if read_transaction_started and conn.in_transaction:
            conn.commit()
        if close_after:
            conn.close()


def list_snapshots(node_id, limit=20, conn=None):
    """List recent snapshots of a node, newest first. Returns list of dicts
    with data_version, computed_at, learner_count, active_count, attempt_count,
    pass_count, and source."""
    snaps = _get_snapshots(node_id, limit=limit, conn=conn)
    return [
        {
            "data_version": s["data_version"],
            "computed_at": s["computed_at"],
            "learner_count": s["learner_count"],
            "active_count": s["active_count"],
            "attempt_count": s["attempt_count"],
            "pass_count": s["pass_count"],
            "source_generation": s.get("source_generation"),
            "freshness_status": s["freshness_status"],
            "source_missing": s.get("source_missing"),
            "source_coverage_status": _snapshot_evidence_metadata(s)[
                "source_coverage_status"
            ],
            "source_tracking_gaps": s.get("source_tracking_gaps", {}),
            "last_rebuild_status": s.get("last_rebuild_status", "unknown"),
            "last_rebuild_error": s.get("last_rebuild_error"),
            "journal_freshness": s.get(
                "journal_freshness",
                {"status": "unverified", "state": "unverified"},
            ),
            "evidence_eligibility_policy_version": (
                EVIDENCE_ELIGIBILITY_POLICY_VERSION
            ),
            "evidence_provenance": s.get("evidence_provenance"),
            "evidence_eligibility": s.get(
                "evidence_eligibility",
                _evidence_eligibility_policy(),
            ),
            "mastery_metric_status": s.get("mastery_metric_status", "unknown"),
            "mastery_freshness_status": s.get(
                "mastery_freshness_status", "unknown"
            ),
            "mastery_evidence_coverage": s.get("mastery_evidence_coverage"),
            "classification_status": s.get("classification_status", "unknown"),
        }
        for s in snaps
    ]


def find_anomaly(node_id, metric="attempt_count", window=7, threshold=2.0, conn=None):
    """Detect if the latest value of `metric` is anomalous vs trailing baseline.

    Cost: O(window) - reads `window+1` snapshots, no raw scan.

    Returns:
      current, baseline_mean, baseline_std, z_score, is_anomaly, snapshots_used
      or {'error': ...} if insufficient history.
    """
    snaps = _get_snapshots(node_id, limit=window + 1, conn=conn)
    if len(snaps) < 3:
        result = {
            "error": "insufficient history",
            "snapshots_found": len(snaps),
            "minimum_required": 3,
            "hint": "run rebuild_all_nodes.py multiple times to accumulate history",
        }
        if snaps:
            result.update(_snapshot_evidence_metadata(snaps[0]))
            result["source_coverage_by_snapshot"] = _history_evidence_metadata(snaps)
        return result

    latest = snaps[0]
    if latest["freshness_status"] != "fresh":
        result = {
            "error": "latest snapshot is not fresh",
            "freshness_status": latest["freshness_status"],
            "node_id": node_id,
        }
        result.update(_snapshot_evidence_metadata(latest))
        result["source_coverage_by_snapshot"] = _history_evidence_metadata(snaps)
        return result
    baseline = snaps[1:]
    values = [s.get(metric) for s in baseline if s.get(metric) is not None]
    if not values:
        result = {"error": f"metric '{metric}' not found in baseline snapshots"}
        result.update(_snapshot_evidence_metadata(latest))
        result["source_coverage_by_snapshot"] = _history_evidence_metadata(snaps)
        return result
    if latest.get(metric) is None:
        result = {"error": f"metric '{metric}' not found in latest snapshot"}
        result.update(_snapshot_evidence_metadata(latest))
        result["source_coverage_by_snapshot"] = _history_evidence_metadata(snaps)
        return result

    current = latest[metric]
    mean = statistics.mean(values)
    stdev = statistics.stdev(values) if len(values) > 1 else 0.0

    if stdev == 0:
        z = float("inf") if current != mean else 0.0
    else:
        z = (current - mean) / stdev

    result = {
        "node_id": node_id,
        "metric": metric,
        "current": current,
        "baseline_mean": round(mean, 3),
        "baseline_std": round(stdev, 3),
        "z_score": round(z, 3) if z != float("inf") else "inf",
        "is_anomaly": abs(z) > threshold if z != float("inf") else True,
        "threshold": threshold,
        "snapshots_used": len(values),
        "window": window,
    }
    result.update(_snapshot_evidence_metadata(latest))
    result["source_coverage_by_snapshot"] = _history_evidence_metadata(snaps)
    return result


def compare(node_a, node_b, metric=None, conn=None):
    """Compare two nodes (or two snapshots via data_version strings).

    Cost: O(1) - reads up to two snapshot rows.

    If `metric` given, returns {a, b, delta} for that metric.
    Else returns per-metric diffs for learner/active/attempt/pass counts.
    """
    close_after = False
    if conn is None:
        conn = _readonly_connection()
        conn.row_factory = sqlite3.Row
        close_after = True
    read_transaction_started = False
    try:
        if not conn.in_transaction:
            conn.execute("BEGIN")
            read_transaction_started = True
        a = get_node(node_a, conn=conn)
        b = get_node(node_b, conn=conn)
        if not a or not b:
            result = {
                "error": "node not found",
                "node_a_found": bool(a),
                "node_b_found": bool(b),
            }
            if a:
                result["node_a_evidence"] = _snapshot_evidence_metadata(a)
            if b:
                result["node_b_evidence"] = _snapshot_evidence_metadata(b)
            return result

        if a["freshness_status"] != "fresh" or b["freshness_status"] != "fresh":
            result = {
                "error": "one or more snapshots are not fresh",
                "node_a_freshness": a["freshness_status"],
                "node_b_freshness": b["freshness_status"],
            }
            result.update(_comparison_evidence_metadata(a, b))
            return result

        if metric is not None:
            supported_metrics = (
                _GENERAL_SNAPSHOT_METRICS | _MASTERY_DEPENDENT_METRICS
            )
            if not isinstance(metric, str) or metric not in supported_metrics:
                return _comparison_unavailable(
                    a, b, metric,
                    f"unsupported snapshot metric {metric!r}",
                )

            if metric in _MASTERY_DEPENDENT_METRICS:
                for cohort_label, snapshot in (("node_a", a), ("node_b", b)):
                    issue = _mastery_metric_issue(snapshot, cohort_label)
                    if issue:
                        return _comparison_unavailable(a, b, metric, issue)

            issue = _numeric_metric_issue(a, metric, "node_a")
            if issue:
                return _comparison_unavailable(a, b, metric, issue)
            issue = _numeric_metric_issue(b, metric, "node_b")
            if issue:
                return _comparison_unavailable(a, b, metric, issue)

            va = a[metric]
            vb = b[metric]
            result = {
                "node_a": node_a,
                "node_b": node_b,
                "metric": metric,
                "a": va,
                "b": vb,
                "delta": vb - va,
                "pct_change": round((vb - va) / va * 100, 2) if va else None,
                "freshness_status": "fresh",
            }
            result.update(_comparison_evidence_metadata(a, b))
            return result

        diffs = {}
        for m in _DEFAULT_COMPARISON_METRICS:
            issue = _numeric_metric_issue(a, m, "node_a")
            if issue:
                return _comparison_unavailable(a, b, m, issue)
            issue = _numeric_metric_issue(b, m, "node_b")
            if issue:
                return _comparison_unavailable(a, b, m, issue)
            va = a[m]
            vb = b[m]
            diffs[m] = {
                "a": va,
                "b": vb,
                "delta": vb - va,
                "pct_change": round((vb - va) / va * 100, 2) if va else None,
            }
        result = {
            "node_a": node_a, "node_b": node_b, "diffs": diffs,
            "freshness_status": "fresh",
        }
        result.update(_comparison_evidence_metadata(a, b))
        return result
    except Exception:
        if read_transaction_started and conn.in_transaction:
            conn.rollback()
        raise
    finally:
        if read_transaction_started and conn.in_transaction:
            conn.commit()
        if close_after:
            conn.close()


def _learner_metrics(learner_ids, days=30, conn=None):
    """Internal: compute per-learner metrics from raw data.
    Returns dict learner_id -> {attempts, passes, accuracy, misconceptions, quits, skills}
    """
    close_after = False
    if conn is None:
        conn = _readonly_connection()
        close_after = True
    try:
        since = (datetime.now(timezone.utc) - timedelta(days=days)).isoformat()
        out = {}
        if not learner_ids:
            return out

        # Fetch attempts in chunks (500)
        attempts_by = defaultdict(list)
        for i in range(0, len(learner_ids), 500):
            chunk = learner_ids[i:i + 500]
            ph = ",".join("?" * len(chunk))
            for r in conn.execute(
                f"SELECT learner_id, error_type, misconception_id, skill_id "
                f"FROM attempt WHERE learner_id IN ({ph}) AND timestamp >= ?",
                (*chunk, since),
            ).fetchall():
                attempts_by[r[0]].append({
                    "error_type": r[1],
                    "misconception_id": r[2],
                    "skill_id": r[3],
                })

        # Fetch quit events
        quits_by = defaultdict(int)
        for i in range(0, len(learner_ids), 500):
            chunk = learner_ids[i:i + 500]
            ph = ",".join("?" * len(chunk))
            for r in conn.execute(
                f"SELECT learner_id, event_type FROM learner_events "
                f"WHERE learner_id IN ({ph}) AND timestamp >= ?",
                (*chunk, since),
            ).fetchall():
                if r[1] == "QUIT_AFTER_VARIANTS":
                    quits_by[r[0]] += 1

        for lid in learner_ids:
            atts = attempts_by.get(lid, [])
            n = len(atts)
            passes = sum(1 for a in atts
                         if str(a["error_type"] or "").lower() in ("none", "match"))
            mids = Counter(a["misconception_id"] for a in atts if a["misconception_id"])
            skills = set(a["skill_id"] for a in atts if a["skill_id"])
            out[lid] = {
                "attempts": n,
                "passes": passes,
                "accuracy": (passes / n) if n else 0.0,
                "misconception_count": sum(mids.values()),
                "top_misconception": mids.most_common(1)[0][0] if mids else None,
                "quits": quits_by.get(lid, 0),
                "skills": list(skills),
            }
        return out
    finally:
        if close_after:
            conn.close()


def slice_learners(node_id, where=None, days=30, conn=None):
    """Filter learners in a node by per-learner metrics, aggregate the result.

    Cost: O(filtered_attempts) - reads raw attempts for the node's members.

    where: dict metric -> (op, value), op in {'<','<=','>','>=','=='}
           valid metrics: attempts, passes, accuracy, misconception_count, quits
    Example: {'accuracy': ('<', 0.3), 'attempts': ('>=', 10)}

    Returns synthetic node dict (same shape as get_node) with an 'applied_filter'.
    """
    close_after = False
    if conn is None:
        conn = _readonly_connection()
        close_after = True
    try:
        members = list_descendant_learners(node_id, conn=conn)
        if not members:
            return {
                "node_id": node_id,
                "learner_count": 0,
                "error": "node has no members",
                "applied_filter": where or {},
            }

        metrics_by = _learner_metrics(members, days=days, conn=conn)

        def _match(lid, m):
            for key, (op, val) in (where or {}).items():
                actual = m.get(key)
                if actual is None:
                    return False
                if op == "<" and not actual < val: return False
                if op == "<=" and not actual <= val: return False
                if op == ">" and not actual > val: return False
                if op == ">=" and not actual >= val: return False
                if op == "==" and not actual == val: return False
            return True

        filtered = [lid for lid, m in metrics_by.items() if _match(lid, m)]
        if not filtered:
            return {
                "node_id": node_id,
                "learner_count": 0,
                "active_count": 0,
                "attempt_count": 0,
                "pass_count": 0,
                "applied_filter": where or {},
                "note": "no learners matched the filter",
            }

        attempts = sum(metrics_by[lid]["attempts"] for lid in filtered)
        passes = sum(metrics_by[lid]["passes"] for lid in filtered)

        return {
            "node_id": node_id,
            "learner_count": len(filtered),
            "active_count": sum(1 for lid in filtered if metrics_by[lid]["attempts"] > 0),
            "attempt_count": attempts,
            "pass_count": passes,
            "applied_filter": where or {},
            "learner_ids": sorted(filtered),
            "sample_size": len(filtered),
        }
    finally:
        if close_after:
            conn.close()


def correlate(node_id, metric_a, metric_b, days=30, conn=None):
    """Correlation between two per-learner metrics within a node.

    Cost: O(learners) - reads raw attempts for all node members.

    valid metrics: attempts, passes, accuracy, misconception_count, quits

    Returns Pearson r, n, and interpretation hint.
    """
    close_after = False
    if conn is None:
        conn = _readonly_connection()
        close_after = True
    try:
        members = list_descendant_learners(node_id, conn=conn)
        if len(members) < 3:
            return {
                "error": "insufficient learners",
                "n": len(members),
                "minimum_required": 3,
            }

        metrics_by = _learner_metrics(members, days=days, conn=conn)

        valid = [
            (lid, m) for lid, m in metrics_by.items()
            if m.get(metric_a) is not None and m.get(metric_b) is not None
        ]
        if len(valid) < 3:
            return {"error": "insufficient valid pairs", "n": len(valid)}

        xs = [m[metric_a] for _, m in valid]
        ys = [m[metric_b] for _, m in valid]
        n = len(xs)

        mx = sum(xs) / n
        my = sum(ys) / n
        num = sum((x - mx) * (y - my) for x, y in zip(xs, ys))
        dx = (sum((x - mx) ** 2 for x in xs)) ** 0.5
        dy = (sum((y - my) ** 2 for y in ys)) ** 0.5

        warnings_list = []
        if n < 10:
            warnings_list.append(f"small_sample: n={n} (recommend n>=10)")

        if dx == 0 or dy == 0:
            r = 0.0
            note = "zero variance in one metric — correlation undefined"
            warnings_list.append("zero_variance: one or both metrics constant")
        else:
            r = num / (dx * dy)
            note = ""
            if abs(r) < 0.1:
                note = "negligible correlation"
            elif abs(r) < 0.3:
                note = "weak correlation"
            elif abs(r) < 0.7:
                note = "moderate correlation"
            else:
                note = "strong correlation"
            if r > 0:
                note += " (positive)"
            elif r < 0:
                note += " (negative)"

        zeros_a = sum(1 for x in xs if x == 0)
        zeros_b = sum(1 for y in ys if y == 0)
        if zeros_a / n > 0.5:
            warnings_list.append(
                f"structural_artifact: {zeros_a}/{n} learners have {metric_a}=0"
            )
        if zeros_b / n > 0.5:
            warnings_list.append(
                f"structural_artifact: {zeros_b}/{n} learners have {metric_b}=0"
            )

        if warnings_list and abs(r) > 0.7 and dx > 0 and dy > 0:
            note = ("strong correlation (positive)" if r > 0
                    else "strong correlation (negative)")
            note += " BUT LIKELY SPURIOUS — see warnings"

        return {
            "node_id": node_id,
            "metric_a": metric_a,
            "metric_b": metric_b,
            "n": n,
            "pearson_r": round(r, 4),
            "note": note,
            "warnings": warnings_list,
            "caveat": (
                "Correlation is not causation. Any proposed causal claim "
                "requires a controlled test, not this number."
            ),
        }
    finally:
        if close_after:
            conn.close()


def diagnostic_evidence_report(question_id="2025_P1_Q2", conn=None):
    """Summarise collected DBE evidence and current tutor coverage for one question.

    This report never opens the configured learner database implicitly. If an
    explicitly supplied learner-store connection is available, it returns only
    aggregate attempt counts from records whose existing Brain provenance tier
    is ``real_learner``. That tier is recorded provenance, not independent
    identity verification, prevalence, causation, or evidence of effectiveness.
    """
    from .dbe_diagnostic_evidence import (
        load_question_findings,
        root_cause_hypotheses,
        tutor_support_for_question,
    )

    evidence = load_question_findings(question_id)
    support = tutor_support_for_question(question_id)
    hypotheses = root_cause_hypotheses(question_id)

    skill_reports = {}
    for finding in evidence["findings"]:
        skill_id = finding.get("skill_id")
        if not skill_id or not finding.get("subquestion_ref"):
            continue
        dbe_subquestion = finding["subquestion_ref"]
        tutor_subquestion = dbe_subquestion.removeprefix("2.")
        tutor_question_id = f"{evidence['question_id']}.{tutor_subquestion}"
        try:
            from .question_loader import subquestion_info
            template = subquestion_info(tutor_question_id) or {}
        except Exception:
            template = {}
        entry = skill_reports.setdefault(skill_id, {
            "skill_id": skill_id,
            "subquestions": [],
            "template_skill_ids": [],
            "related_skill_ids": [],
        })
        if dbe_subquestion not in entry["subquestions"]:
            entry["subquestions"].append(dbe_subquestion)
        template_skill = template.get("skill_id")
        if template_skill and template_skill not in entry["template_skill_ids"]:
            entry["template_skill_ids"].append(template_skill)
        for related in template.get("requires_skills", []):
            if related and related not in entry["related_skill_ids"]:
                entry["related_skill_ids"].append(related)

    prerequisite_hypotheses = []
    for hypothesis in hypotheses:
        subquestion = next((
            finding.get("subquestion_ref")
            for finding in evidence["findings"]
            if any(link.get("misconception_id") == hypothesis.get("misconception_id")
                   for link in finding.get("misconception_links", []))
        ), None)
        prerequisite_hypotheses.append({
            "subquestion_ref": subquestion,
            "hypothesis_id": hypothesis.get("hypothesis_id"),
            "misconception_id": hypothesis.get("misconception_id"),
            "possible_weakness": hypothesis.get("hypothesis"),
            "claim_type": hypothesis.get("claim_type"),
            "established": False,
            "probe": hypothesis.get("probe"),
        })

    recommendations = [
        {
            "finding_id": finding["finding_id"],
            "scope": finding["scope"],
            "subquestion_ref": finding["subquestion_ref"],
            "recommendation": finding["source_text"],
            "provenance": "DBE diagnostic; question-level unless a subquestion is present",
        }
        for finding in evidence["findings"]
        if finding.get("source_section") == "suggestions"
    ]

    real_evidence = {
        "status": "unavailable",
        "attempt_records": None,
        "attempts_by_skill": {},
        "attempts_by_misconception": {},
        "provenance_counts": None,
        "reason": "No learner-store connection was supplied.",
        "identity_independently_verified": False,
        "interpretation_limit": (
            "Recorded provenance counts are attempt records only; they do not establish "
            "population prevalence, root cause, correlation, or teaching effectiveness."
        ),
    }
    if conn is not None:
        try:
            attempt_table = conn.execute(
                "SELECT 1 FROM sqlite_master WHERE type='table' AND name='attempt'"
            ).fetchone()
            if attempt_table is None:
                real_evidence["reason"] = "The supplied database has no attempt table."
            else:
                columns = {
                    row[1] for row in conn.execute("PRAGMA table_info(attempt)")
                }
                required = {"question_id", "skill_id", "misconception_id", "evidence_json"}
                if not required.issubset(columns):
                    real_evidence["reason"] = (
                        "The supplied attempt schema lacks provenance or question fields."
                    )
                else:
                    parent_id = evidence["question_id"]
                    exact_prefix = parent_id + "."
                    drill_prefix = "drill_" + parent_id + "."
                    rows = conn.execute(
                        "SELECT skill_id, misconception_id, evidence_json FROM attempt "
                        "WHERE question_id = ? "
                        "OR substr(question_id, 1, ?) = ? "
                        "OR substr(question_id, 1, ?) = ?",
                        (parent_id, len(exact_prefix), exact_prefix,
                         len(drill_prefix), drill_prefix),
                    ).fetchall()
                    from .learner_store import provenance_from_evidence_json
                    provenance_counts = Counter()
                    skill_counts = Counter()
                    misconception_counts = Counter()
                    real_count = 0
                    for row in rows:
                        provenance = provenance_from_evidence_json(row[2])
                        provenance_counts[provenance] += 1
                        if provenance != "real_learner":
                            continue
                        real_count += 1
                        if row[0]:
                            skill_counts[row[0]] += 1
                        if row[1]:
                            misconception_counts[row[1]] += 1
                    real_evidence.update({
                        "status": (
                            "available_by_recorded_provenance"
                            if real_count else "none"
                        ),
                        "attempt_records": real_count,
                        "attempts_by_skill": dict(skill_counts),
                        "attempts_by_misconception": dict(misconception_counts),
                        "provenance_counts": dict(provenance_counts),
                        "reason": (
                            "Counts use only the recorded real_learner provenance tier."
                            if real_count else
                            "No matching attempts are recorded with real_learner provenance."
                        ),
                    })
        except sqlite3.Error as exc:
            real_evidence["reason"] = (
                f"The supplied learner evidence could not be read ({type(exc).__name__})."
            )

    return {
        "question_id": evidence["question_id"],
        "year": evidence["year"],
        "paper": evidence["paper"],
        "question_number": evidence["question_number"],
        "dbe_documented_findings": evidence["findings"],
        "skill_reports": list(skill_reports.values()),
        "tutor_diagnosis_coverage": {
            "supported": support["supported"],
            "unsupported_or_untested": support["unsupported_or_unscoped"],
        },
        "candidate_root_causes_and_probes": prerequisite_hypotheses,
        "candidate_teaching_improvements": recommendations,
        "real_learner_evidence": real_evidence,
        "source_status": evidence["source_status"],
        "limitations": evidence["limitations"] + [
            "DBE diagnostic findings describe examination cohorts, not individual learner observations.",
            "Educator hypotheses are not established causes and do not promote teaching policy.",
            "Attempt counts by recorded provenance are not population prevalence, correlation, or teaching-effectiveness estimates.",
        ],
    }


def compare_assessment_outcomes(node_a, node_b, outcomes, *, assessment_id,
                                evidence_origin, independent_units_verified=False,
                                comparable_measurement_verified=False, conn=None):
    """Compare disjoint institutional memberships using one outcome per learner.

    outcomes maps learner IDs to independently adjudicated boolean outcomes
    for the specified assessment; missing outcomes are not failures.
    Membership is current, not historical. Callers must verify assessment-time
    membership and sampling design before enabling conditional inference.
    """
    from .population_statistics import categorical_association

    if not isinstance(assessment_id, str) or not assessment_id.strip():
        raise ValueError("assessment_id is required")
    if any(type(value) is not bool for value in outcomes.values()):
        raise ValueError("Outcomes must be adjudicated booleans")
    owned = conn is None
    if owned:
        conn = _readonly_connection()
    started = not conn.in_transaction
    try:
        if started:
            conn.execute("BEGIN")
        a = set(list_descendant_learners(node_a, conn=conn))
        b = set(list_descendant_learners(node_b, conn=conn))
        if a & b:
            raise ValueError("Institutional groups overlap")
        groups = []
        for node, members in ((node_a, a), (node_b, b)):
            observed = members.intersection(outcomes)
            passed = sum(outcomes[lid] for lid in observed)
            groups.append(dict(node_id=node, members=len(members),
                               assessed=len(observed), missing=len(members)-len(observed),
                               passed=passed, failed=len(observed)-passed))
        result = categorical_association(
            [[g["passed"], g["failed"]] for g in groups],
            evidence_origin=evidence_origin,
            independent_units_verified=independent_units_verified,
            comparable_measurement_verified=comparable_measurement_verified,
        )
        result.update(assessment_id=assessment_id, groups=groups,
                      membership_scope="current_membership",
                      caveat="Caller-adjudicated outcomes; missing assessments excluded. "
                             "Association is not causation or national representativeness.")
        return result
    finally:
        if started and conn.in_transaction:
            conn.rollback()
        if owned:
            conn.close()
