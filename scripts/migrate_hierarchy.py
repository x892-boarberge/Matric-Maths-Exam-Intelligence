"""migrate_hierarchy.py — create the parent chain above 'default_class'.

B2 migration: adds school / district / province / national nodes.
This is an idempotent hierarchy reconciliation, not a one-shot schema
migration: each run validates metadata and refreshes stale snapshots. Schema
revisions are tracked separately in cohort_schema_migration.

Usage:  py scripts\\migrate_hierarchy.py
"""
import sqlite3
import argparse
import sys
from pathlib import Path

ROOT = Path(__file__).parent.parent
sys.path.insert(0, str(ROOT))

from src.tutor.cohort_nodes import (
    DB, ensure_schema, create_node, add_member, get_node, rebuild_cascade,
    rebuild_node, record_rebuild_failure, _now_iso,
)


HIERARCHY = [
    # (node_id, level, name, parent_id)
    ("national", "national", "South Africa", None),
    ("default_province", "province", "Default Province", "national"),
    ("default_district", "district", "Default District", "default_province"),
    ("default_school", "school", "Default School", "default_district"),
    ("default_class", "class", "Default Class", "default_school"),
]

def reconcile_individual_nodes(conn):
    """Create and rebuild one individual cohort node per known learner."""
    learner_ids = [
        row[0] for row in conn.execute(
            "SELECT learner_id FROM learner "
            "UNION SELECT learner_id FROM attempt "
            "ORDER BY learner_id"
        )
    ]
    individual_ids = []
    for learner_id in learner_ids:
        if not isinstance(learner_id, str) or not learner_id.strip():
            continue
        node_id = f"individual:{learner_id}"
        created = create_node(
            node_id,
            "individual",
            learner_id,
            "default_class",
            conn=conn,
            commit=False,
        )
        add_member(
            learner_id,
            node_id,
            conn=conn,
            commit=False,
        )
        if created:
            print(f"  created   individual {node_id}")
        individual_ids.append(node_id)
    active_individual_memberships = conn.execute(
        "SELECT node_id, learner_id FROM cohort_membership "
        "WHERE node_id LIKE 'individual:%' AND left_at IS NULL"
    ).fetchall()
    current_ids = set(individual_ids)
    stale_ids = []
    for node_id, learner_id in active_individual_memberships:
        if node_id not in current_ids:
            conn.execute(
                "UPDATE cohort_membership SET left_at = ? "
                "WHERE node_id = ? AND learner_id = ? AND left_at IS NULL",
                (_now_iso(), node_id, learner_id),
            )
            if node_id not in stale_ids:
                stale_ids.append(node_id)

    for node_id in individual_ids + stale_ids:
        rebuild_node(node_id, conn=conn, commit=False)
    return individual_ids + stale_ids


def migrate_hierarchy(conn):
    """Create or validate the hierarchy and rebuild it atomically."""
    conn.execute("BEGIN IMMEDIATE")
    rebuild_attempted = False
    individual_ids = []
    try:
        hierarchy_changed = False
        for node_id, level, name, parent_id in HIERARCHY[:-1]:
            created = create_node(
                node_id, level, name, parent_id, conn=conn, commit=False
            )
            hierarchy_changed = hierarchy_changed or created
            print(f"  {'created' if created else 'exists  '} {level:<10} {node_id}")

        node_id, level, name, parent_id = HIERARCHY[-1]
        existing = conn.execute(
            "SELECT level, parent_id, name FROM cohort_meta WHERE node_id = ?",
            (node_id,),
        ).fetchone()
        if existing:
            actual = tuple(existing)
            expected = (level, parent_id, name)
            if actual == expected:
                created = False
            elif actual == (level, None, name):
                conn.execute(
                    "UPDATE cohort_meta SET parent_id = ? WHERE node_id = ?",
                    (parent_id, node_id),
                )
                created = True
                hierarchy_changed = True
                print("  repaired documented legacy default_class null parent")
            else:
                raise ValueError(
                    f"Node '{node_id}' metadata conflict: found {actual!r}, "
                    f"expected {expected!r}; no changes applied"
                )
        else:
            created = create_node(
                node_id, level, name, parent_id, conn=conn, commit=False
            )
            hierarchy_changed = hierarchy_changed or created
        print(f"  {'created' if created else 'exists  '} {level:<10} {node_id}")

        rebuild_attempted = True
        individual_ids = reconcile_individual_nodes(conn)
        if individual_ids:
            print(
                f"\nReconciled {len(individual_ids)} individual cohort node(s)."
            )

        snapshots_fresh = all(
            (snapshot := get_node(node_id, conn=conn)) is not None
            and snapshot["freshness_status"] == "fresh"
            for node_id, _, _, _ in HIERARCHY
        )
        if hierarchy_changed or not snapshots_fresh:
            print("\nCascade rebuild from default_class ...")
            rebuild_attempted = True
            results = rebuild_cascade("default_class", conn=conn, commit=False)
        else:
            print("\nAll hierarchy snapshots are already fresh; rebuild skipped.")
            results = []
        for rebuilt_id, dv in results:
            node = get_node(rebuilt_id, conn=conn)
            print(f"  {rebuilt_id:<20} @ {dv}  learners={node['learner_count']}  "
                  f"attempts={node['attempt_count']}")

        pairs = [
            ("default_class", "default_school"),
            ("default_school", "default_district"),
            ("default_district", "default_province"),
            ("default_province", "national"),
        ]
        for child, parent in pairs:
            child_node = get_node(child, conn=conn)
            parent_node = get_node(parent, conn=conn)
            if parent_node["learner_count"] < child_node["learner_count"]:
                raise RuntimeError(
                    f"Hierarchy rollup mismatch: {parent} has "
                    f"{parent_node['learner_count']} learners, fewer than "
                    f"{child} ({child_node['learner_count']})"
                )
            if child_node["freshness_status"] != "fresh" or \
                    parent_node["freshness_status"] != "fresh":
                raise RuntimeError(
                    f"Freshness check failed for {child} and {parent}"
                )

        conn.commit()
        print("\nConsistency checks passed.")
        return results
    except Exception as exc:
        if conn.in_transaction:
            conn.rollback()
        if rebuild_attempted:
            attempted_ids = individual_ids + [
                node_id for node_id, _, _, _ in HIERARCHY
            ]
            for node_id in attempted_ids:
                record_rebuild_failure(conn, node_id, exc)
        raise


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "--database",
        type=Path,
        default=DB,
        help="Existing SQLite database to migrate",
    )
    args = parser.parse_args([] if argv is None else argv)
    database_path = args.database
    if not database_path.exists():
        print(f"ERROR: {database_path} not found")
        return 1

    print(f"DB: {database_path}")
    conn = sqlite3.connect(database_path)
    conn.row_factory = sqlite3.Row

    try:
        ensure_schema(conn)
        migrate_hierarchy(conn)
        return 0
    except (sqlite3.Error, ValueError, RuntimeError) as exc:
        print(f"ERROR: {exc}")
        return 1
    finally:
        conn.close()


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))