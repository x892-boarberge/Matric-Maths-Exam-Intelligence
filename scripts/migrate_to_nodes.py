"""migrate_to_nodes.py — one-time B1 migration.

Creates cohort_meta, cohort_node, cohort_membership tables.
Creates a 'default_class' node, adds all learners as members,
runs initial rollup.

This is an idempotent data reconciliation, not a one-shot schema migration:
each run re-derives membership from the learner and attempt tables. Schema
revisions are tracked separately in cohort_schema_migration.

Usage:  py scripts\\migrate_to_nodes.py --initialize-cohort
        py scripts\\migrate_to_nodes.py --authorize-legacy-generation-bootstrap
"""
import argparse
import sqlite3
import sys
from pathlib import Path

ROOT = Path(__file__).parent.parent
sys.path.insert(0, str(ROOT))

from src.tutor.cohort_nodes import (
    DB, ensure_schema, create_node, add_member,
    rebuild_class_node, get_node, list_members, record_rebuild_failure,
)

NODE_ID = "default_class"
NODE_NAME = "Default Class"


def migrate(conn):
    """Create complete default-class membership and its first snapshot atomically."""
    conn.execute("BEGIN IMMEDIATE")
    rebuild_attempted = False
    try:
        tables = {
            row[0] for row in conn.execute(
                "SELECT name FROM sqlite_master WHERE type = 'table'"
            )
        }
        missing = {"learner", "attempt"} - tables
        if missing:
            raise RuntimeError(
                "Required learner evidence tables are missing: "
                + ", ".join(sorted(missing))
            )

        duplicates = conn.execute(
            "SELECT learner_id, COUNT(*) FROM cohort_membership "
            "WHERE node_id = ? AND left_at IS NULL "
            "GROUP BY learner_id HAVING COUNT(*) > 1 ORDER BY learner_id",
            (NODE_ID,),
        ).fetchall()
        if duplicates:
            raise RuntimeError(
                "Duplicate active memberships require review: "
                + ", ".join(repr(row[0]) for row in duplicates)
            )

        print(f"Creating node '{NODE_ID}' (level=class) ...")
        existing_node = conn.execute(
            "SELECT level, parent_id, name FROM cohort_meta WHERE node_id = ?",
            (NODE_ID,),
        ).fetchone()
        if existing_node and tuple(existing_node) == (
            "class", "default_school", NODE_NAME
        ):
            parent = conn.execute(
                "SELECT level FROM cohort_meta WHERE node_id = 'default_school'"
            ).fetchone()
            if not parent or parent[0] != "school":
                raise ValueError(
                    "default_class references a missing or invalid default_school"
                )
            created = False
        elif existing_node and tuple(existing_node) == ("class", None, NODE_NAME):
            created = False
        elif existing_node:
            raise ValueError(
                f"Node '{NODE_ID}' metadata conflict: {tuple(existing_node)!r}"
            )
        else:
            created = create_node(
                NODE_ID, "class", NODE_NAME, conn=conn, commit=False,
                allow_legacy_root=True,
            )
        print(f"  {'created' if created else 'already existed'}")

        learners = [row[0] for row in conn.execute(
            "SELECT learner_id FROM learner "
            "UNION SELECT learner_id FROM attempt ORDER BY learner_id"
        )]
        attempt_only = [row[0] for row in conn.execute(
            "SELECT DISTINCT a.learner_id FROM attempt AS a "
            "WHERE NOT EXISTS (SELECT 1 FROM learner AS l "
            "WHERE l.learner_id = a.learner_id) ORDER BY a.learner_id"
        )]
        membership_only = [row[0] for row in conn.execute(
            "SELECT DISTINCT cm.learner_id FROM cohort_membership AS cm "
            "WHERE cm.node_id = ? AND cm.left_at IS NULL "
            "AND NOT EXISTS (SELECT 1 FROM learner AS l "
            "WHERE l.learner_id = cm.learner_id) "
            "AND NOT EXISTS (SELECT 1 FROM attempt AS a "
            "WHERE a.learner_id = cm.learner_id) "
            "ORDER BY cm.learner_id",
            (NODE_ID,),
        )]
        if attempt_only:
            print(
                "Attempt-only IDs preserved; identity review suggested "
                f"({len(attempt_only)}): {attempt_only!r}"
            )
        if membership_only:
            print(
                "Active membership-only IDs preserved; source identity "
                f"unresolved ({len(membership_only)}): {membership_only!r}"
            )

        print(f"Adding {len(learners)} learners to '{NODE_ID}' ...")
        added = 0
        for lid in learners:
            if add_member(lid, NODE_ID, conn=conn, commit=False):
                added += 1
        print(f"  {added} new, {len(learners) - added} already members")

        print("Running initial rollup ...")
        rebuild_attempted = True
        node_id, dv = rebuild_class_node(NODE_ID, conn=conn, commit=False)
        node = get_node(NODE_ID, conn=conn)
        if node["freshness_status"] != "fresh":
            raise RuntimeError("Initial cohort snapshot is not fresh")
        conn.commit()
        print(f"  {node_id} @ {dv}")

        print("\nNode snapshot:")
        for k in ("node_id", "data_version", "learner_count", "active_count",
                  "attempt_count", "pass_count", "computed_from",
                  "source_generation", "source_missing", "freshness_status"):
            print(f"  {k}: {node.get(k)}")
        print(f"  state_distribution: {node.get('state_distribution')}")
        print(f"  threshold_snapshot: {node.get('threshold_snapshot')}")
        print(f"  misconception_freq ({len(node.get('misconception_freq', {}))} misconceptions)")

        members = list_members(NODE_ID, conn)
        print(f"\nMembers ({len(members)}): {members}")
        return node_id, dv
    except Exception as exc:
        if conn.in_transaction:
            conn.rollback()
        if rebuild_attempted:
            record_rebuild_failure(conn, NODE_ID, exc)
        raise


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "--database",
        type=Path,
        default=DB,
        help="Existing SQLite database to migrate",
    )
    authorization = parser.add_mutually_exclusive_group()
    authorization.add_argument(
        "--initialize-cohort",
        action="store_true",
        help=(
            "authorize cohort schema initialization only when a validated "
            "fresh-install provenance record is unused and application tables "
            "contain no data"
        ),
    )
    authorization.add_argument(
        "--authorize-legacy-generation-bootstrap",
        action="store_true",
        help=(
            "human-authorize the one-time generation migration for the exact "
            "canonical pre-generation schema"
        ),
    )
    args = parser.parse_args(argv)
    database_path = args.database
    if not database_path.exists():
        print(f"ERROR: {database_path} not found")
        return 1

    print(f"DB: {database_path}")
    conn = sqlite3.connect(database_path)
    conn.row_factory = sqlite3.Row
    try:
        print("Ensuring schema ...")
        ensure_schema(
            conn,
            initialize_cohort=args.initialize_cohort,
            authorize_legacy_generation_bootstrap=(
                args.authorize_legacy_generation_bootstrap
            ),
        )
        migrate(conn)
        return 0
    except (sqlite3.Error, RuntimeError, ValueError) as exc:
        print(f"ERROR: {exc}")
        return 1
    finally:
        conn.close()


if __name__ == "__main__":
    sys.exit(main())
