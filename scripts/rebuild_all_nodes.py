"""rebuild_all_nodes.py — scheduled rebuild of the cohort node tree.

Rebuilds bottom-up (class -> school -> district -> province -> national),
so each node is rebuilt exactly once. No cascades, no duplicates.

Usage:
  py scripts\\rebuild_all_nodes.py
  py scripts\\rebuild_all_nodes.py --dry-run
  py scripts\\rebuild_all_nodes.py --days 30
"""
import sqlite3
import argparse
import sys
import time
from pathlib import Path

ROOT = Path(__file__).parent.parent
sys.path.insert(0, str(ROOT))

from src.tutor.cohort_nodes import (
    DB, CohortSourceIntegrityError, CohortTriggerIntegrityError,
    ensure_schema, rebuild_node, get_node, record_rebuild_failure,
)

LEVEL_ORDER = [
    "individual", "class", "school", "district", "province", "national",
]


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--dry-run", action="store_true")
    parser.add_argument("--days", type=int, default=30)
    parser.add_argument(
        "--database",
        type=Path,
        default=DB,
        help="Existing SQLite database to rebuild",
    )
    args = parser.parse_args([] if argv is None else argv)
    dry_run = args.dry_run
    days = args.days
    database_path = args.database

    if not database_path.exists():
        print(f"ERROR: {database_path} not found")
        return 1

    conn = sqlite3.connect(database_path)
    conn.row_factory = sqlite3.Row

    try:
        ensure_schema(conn, validate_only=dry_run)
        if not dry_run:
            conn.execute("BEGIN IMMEDIATE")

        # Load all nodes grouped by level
        by_level = {lvl: [] for lvl in LEVEL_ORDER}
        for r in conn.execute(
            "SELECT node_id, level FROM cohort_meta ORDER BY level, node_id"
        ).fetchall():
            if r["level"] in by_level:
                by_level[r["level"]].append(r["node_id"])

        total = sum(len(v) for v in by_level.values())
        if total == 0:
            print("No nodes found. Run migrate_hierarchy.py first.")
            return 1

        print(f"Rebuild plan (days={days}, dry_run={dry_run}):")
        for lvl in LEVEL_ORDER:
            n = len(by_level[lvl])
            if n:
                print(f"  {lvl:<10} {n} node(s)")

        if dry_run:
            print("\n--dry-run: no changes.")
            return 0

        print(f"\nRebuilding {total} nodes bottom-up ...")
        t0 = time.time()
        results = []
        failures = []

        for lvl in LEVEL_ORDER:
            for node_id in by_level[lvl]:
                try:
                    nid, dv = rebuild_node(
                        node_id, conn=conn, days=days, commit=False
                    )
                    node = get_node(nid, conn=conn)
                    results.append((lvl, node_id, dv, node["learner_count"],
                                    node["attempt_count"]))
                except Exception as e:
                    failures.append((node_id, str(e)))
                    print(f"  FAILED     {node_id:<22} {e}")

        if failures:
            conn.rollback()
            print("  All snapshots from this run were rolled back.")
            error = "; ".join(
                f"{node_id}: {message}" for node_id, message in failures
            )
            status_failures = []
            for node_ids in by_level.values():
                for node_id in node_ids:
                    try:
                        record_rebuild_failure(conn, node_id, error)
                    except (sqlite3.Error, RuntimeError) as exc:
                        status_failures.append((node_id, str(exc)))
            for node_id, message in status_failures:
                print(f"  FAILED to record rebuild status for {node_id}: {message}")
            if status_failures:
                print(
                    "WARNING: rebuild failure status could not be durably "
                    "recorded; existing snapshots may still appear fresh."
                )
        else:
            try:
                conn.commit()
            except sqlite3.Error as exc:
                conn.rollback()
                print(f"ERROR: could not commit rebuild run: {exc}")
                status_failures = []
                error = f"Batch rebuild commit failed: {exc}"
                for node_ids in by_level.values():
                    for node_id in node_ids:
                        try:
                            record_rebuild_failure(conn, node_id, error)
                        except (sqlite3.Error, RuntimeError) as status_error:
                            status_failures.append((node_id, str(status_error)))
                for node_id, message in status_failures:
                    print(
                        f"  FAILED to record rebuild status for {node_id}: "
                        f"{message}"
                    )
                if status_failures:
                    print(
                        "WARNING: rebuild failure status could not be durably "
                        "recorded; existing snapshots may still appear fresh."
                    )
                return 1
            for lvl, node_id, dv, learners, attempts in results:
                print(f"  {lvl:<10} {node_id:<22} @ {dv}  "
                      f"L={learners:<5} A={attempts}")

        elapsed = time.time() - t0
        print(f"\nDone in {elapsed:.2f}s")
        print(f"  Rebuilt:  {0 if failures else len(results)}")
        print(f"  Failed:   {len(failures)}")

        if failures:
            print("\nFailures:")
            for nid, err in failures:
                print(f"  {nid}: {err}")
            return 1

        # Sanity: root rollup >= leaf rollup
        if "national" in by_level and by_level["national"]:
            root = get_node(by_level["national"][0], conn=conn)
            leaves = [r for r in results if r[0] == "class"]
            leaf_total = sum(r[3] for r in leaves)
            print(f"\nConsistency:")
            print(f"  national learner_count: {root['learner_count']}")
            print(f"  sum of class learners:  {leaf_total}")
            if root["learner_count"] != leaf_total:
                print(f"  [WARN] mismatch — check hierarchy topology")
            else:
                print(f"  [PASS]")

        return 0
    except (CohortSourceIntegrityError, CohortTriggerIntegrityError) as exc:
        print(f"ERROR: {exc}")
        return 1
    finally:
        if conn.in_transaction:
            conn.rollback()
        conn.close()


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
