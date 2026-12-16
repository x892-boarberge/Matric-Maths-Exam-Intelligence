"""Review and explicitly approve cohort membership cleanup candidates.

Dry-run is the default. Every membership change requires an explicit learner ID,
reviewer, and reason. Learner and attempt records are never deleted.

Usage:
  py scripts\\cleanup_garbage_learners.py
  py scripts\\cleanup_garbage_learners.py --approve-id ID --reviewer NAME --reason TEXT
"""
import argparse
import sqlite3
import sys
import uuid
from datetime import datetime, timezone
from pathlib import Path

ROOT = Path(__file__).parent.parent
DB = ROOT / "data" / "learner_store" / "learners.db"
NODE_ID = "default_class"

REQUIRED_TABLES = {
    "attempt",
    "cohort_membership",
    "cohort_meta",
    "cohort_node",
    "cohort_rebuild_status",
    "cohort_source_state",
    "cohort_cleanup_approval",
}


def review_signal(learner_id, conn):
    """Return a review cue, never an identity-validity decision."""
    if not learner_id or not learner_id.strip():
        return "blank identifier; verify identity"
    if len(learner_id) > 40:
        return "long identifier; verify identity"
    if any(char in learner_id for char in '\\/:*?"<>|'):
        return "path-like characters; verify identity"
    if len(learner_id) <= 1:
        count = conn.execute(
            "SELECT COUNT(*) FROM attempt WHERE learner_id = ?",
            (learner_id,),
        ).fetchone()[0]
        if count == 0:
            return "single-character ID with no attempts; verify identity"
    return None


def _require_schema(conn):
    existing = {
        row[0] for row in conn.execute(
            "SELECT name FROM sqlite_master WHERE type = 'table'"
        )
    }
    missing = REQUIRED_TABLES - existing
    if missing:
        raise RuntimeError(
            "Required cohort schema is missing; apply the approved versioned "
            "migration first: " + ", ".join(sorted(missing))
        )


def _candidate_rows(conn, node_id):
    candidates = []
    members = conn.execute(
        "SELECT learner_id FROM cohort_membership "
        "WHERE node_id = ? AND left_at IS NULL ORDER BY learner_id",
        (node_id,),
    ).fetchall()
    for row in members:
        learner_id = row["learner_id"]
        signal = review_signal(learner_id, conn)
        if signal:
            attempts = conn.execute(
                "SELECT COUNT(*) FROM attempt WHERE learner_id = ?",
                (learner_id,),
            ).fetchone()[0]
            candidates.append({
                "learner_id": learner_id,
                "signal": signal,
                "attempt_count": attempts,
            })
    return candidates


def _print_candidates(candidates):
    print(f"Review candidates: {len(candidates)}")
    for candidate in candidates:
        print(
            f"  {candidate['learner_id']!r}: {candidate['signal']}; "
            f"attempts={candidate['attempt_count']}"
        )
    print("These are review signals only; no ID is classified as invalid.")


def apply_approvals(conn, approved_ids, reviewer, approval_reason):
    """Apply approved soft-deletions and rebuild their node atomically."""
    if not approved_ids:
        raise ValueError("At least one --approve-id is required")
    if len(set(approved_ids)) != len(approved_ids):
        raise ValueError("Duplicate --approve-id values are not allowed")
    if not reviewer or not reviewer.strip():
        raise ValueError("A non-empty reviewer is required")
    if not approval_reason or not approval_reason.strip():
        raise ValueError("A non-empty approval reason is required")
    if conn.in_transaction:
        raise RuntimeError("Cleanup requires a connection with no active transaction")

    conn.execute("BEGIN IMMEDIATE")
    rebuild_attempted = False
    try:
        candidates = {
            row["learner_id"]: row
            for row in _candidate_rows(conn, NODE_ID)
        }
        now = datetime.now(timezone.utc).isoformat()
        changed = []
        for learner_id in approved_ids:
            candidate = candidates.get(learner_id)
            if candidate is None:
                active = conn.execute(
                    "SELECT COUNT(*) FROM cohort_membership "
                    "WHERE learner_id = ? AND node_id = ? AND left_at IS NULL",
                    (learner_id, NODE_ID),
                ).fetchone()[0]
                prior_approval = conn.execute(
                    "SELECT 1 FROM cohort_cleanup_approval "
                    "WHERE learner_id = ? AND node_id = ? LIMIT 1",
                    (learner_id, NODE_ID),
                ).fetchone()
                if active == 0 and prior_approval:
                    continue
                raise ValueError(
                    f"{learner_id!r} is not an active review candidate; "
                    "no changes applied"
                )

            approval_id = "clean_" + uuid.uuid4().hex
            conn.execute(
                "INSERT INTO cohort_cleanup_approval "
                "(approval_id, node_id, learner_id, reviewer, approved_at, "
                "approval_reason, candidate_signal, attempt_count) "
                "VALUES (?, ?, ?, ?, ?, ?, ?, ?)",
                (
                    approval_id, NODE_ID, learner_id, reviewer.strip(), now,
                    approval_reason.strip(), candidate["signal"],
                    candidate["attempt_count"],
                ),
            )
            updated = conn.execute(
                "UPDATE cohort_membership SET left_at = ? "
                "WHERE learner_id = ? AND node_id = ? AND left_at IS NULL",
                (now, learner_id, NODE_ID),
            )
            if updated.rowcount != 1:
                raise RuntimeError(
                    f"Expected one active membership for {learner_id!r}, "
                    f"updated {updated.rowcount}"
                )
            changed.append(learner_id)

        if not changed:
            conn.rollback()
            print("All requested approvals were already applied; no changes made.")
            return None

        from src.tutor.cohort_nodes import rebuild_class_node

        rebuild_attempted = True
        node_id, data_version = rebuild_class_node(
            NODE_ID, conn=conn, commit=False
        )
        snapshot = conn.execute(
            "SELECT source_generation FROM cohort_node "
            "WHERE node_id = ? AND data_version = ?",
            (node_id, data_version),
        ).fetchone()
        current = conn.execute(
            "SELECT generation FROM cohort_source_state WHERE singleton_id = 1"
        ).fetchone()
        if not snapshot or snapshot[0] != current[0]:
            raise RuntimeError("Cleanup rebuild did not produce a current snapshot")

        conn.commit()
        return node_id, data_version, changed
    except Exception as exc:
        if conn.in_transaction:
            conn.rollback()
        if rebuild_attempted:
            from src.tutor.cohort_nodes import record_rebuild_failure

            record_rebuild_failure(conn, NODE_ID, exc)
        raise


def _readonly_connection(path):
    uri = path.resolve().as_uri() + "?mode=ro"
    conn = sqlite3.connect(uri, uri=True)
    conn.row_factory = sqlite3.Row
    return conn


def _writable_existing_connection(path):
    uri = path.resolve().as_uri() + "?mode=rw"
    conn = sqlite3.connect(uri, uri=True)
    conn.row_factory = sqlite3.Row
    return conn


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "--dry-run", action="store_true",
        help="List review candidates without changing the database (default)",
    )
    parser.add_argument(
        "--approve-id", action="append", dest="approved_ids",
        help="Specific candidate ID approved for soft-deletion; repeat as needed",
    )
    parser.add_argument("--reviewer", help="Human reviewer name or identifier")
    parser.add_argument("--reason", help="Reason for approving these candidate IDs")
    args = parser.parse_args(argv)

    applying = bool(args.approved_ids)
    if args.dry_run and applying:
        parser.error("--dry-run cannot be combined with --approve-id")
    if applying and (not args.reviewer or not args.reason):
        parser.error("--reviewer and --reason are required with --approve-id")
    if not applying and (args.reviewer or args.reason):
        parser.error("--reviewer and --reason require at least one --approve-id")
    if not DB.exists():
        print(f"ERROR: database not found: {DB}")
        return 1

    conn = None
    try:
        conn = (
            _writable_existing_connection(DB)
            if applying else _readonly_connection(DB)
        )
        conn.row_factory = sqlite3.Row
        _require_schema(conn)
        if not applying:
            _print_candidates(_candidate_rows(conn, NODE_ID))
            return 0

        result = apply_approvals(
            conn, args.approved_ids, args.reviewer, args.reason
        )
        if result:
            node_id, data_version, changed = result
            print(f"Approved and updated {len(changed)} membership(s): {changed!r}")
            print(f"Rebuilt {node_id} @ {data_version}")
        return 0
    except (sqlite3.Error, RuntimeError, ValueError) as exc:
        print(f"ERROR: {exc}")
        return 1
    finally:
        if conn is not None:
            conn.close()


if __name__ == "__main__":
    sys.exit(main())
