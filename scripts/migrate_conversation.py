"""Backward-compatible command for the central learner-events migration.

Usage:
  py scripts\\migrate_conversation.py
  py scripts\\migrate_conversation.py --database path\\to\\learners.db
  py scripts\\migrate_conversation.py --database path\\to\\learners.db --install-mastery
"""
import argparse
import sqlite3
import sys
from pathlib import Path

ROOT = Path(__file__).parent.parent
DB = ROOT / "data" / "learner_store" / "learners.db"


def main(database_path=None, *, install_mastery=False):
    database_path = Path(database_path) if database_path is not None else DB
    if not database_path.exists():
        print(f"ERROR: {database_path} not found")
        return 1

    if str(ROOT) not in sys.path:
        sys.path.insert(0, str(ROOT))
    from src.tutor.schema_migrations import (
        MigrationError,
        apply_schema_migrations,
    )

    conn = None
    try:
        conn = sqlite3.connect(
            database_path.resolve().as_uri() + "?mode=ro", uri=True
        )
        exists = conn.execute(
            "SELECT 1 FROM main.sqlite_schema "
            "WHERE type = 'table' AND name = 'learner_events'"
        ).fetchone()
        if not exists:
            print(
                "ERROR: learner_events table not found. Run CLI once first."
            )
            return 1
    except sqlite3.Error as exc:
        print(f"ERROR: unable to inspect {database_path}: {exc}")
        return 1
    finally:
        if conn is not None:
            conn.close()

    try:
        result = apply_schema_migrations(
            database_path, install_mastery=install_mastery
        )
    except (MigrationError, OSError, sqlite3.Error) as exc:
        print(f"ERROR: {exc}")
        return 1
    print(f"learner_events migration complete: {result.database_path}")
    print(f"Applied migrations: {list(result.applied_migrations)}")
    return 0


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "--database",
        default=DB,
        help="Existing SQLite database with learner_events",
    )
    parser.add_argument(
        "--install-mastery",
        action="store_true",
        help="Explicitly install mastery schemas on an existing database",
    )
    args = parser.parse_args()
    sys.exit(main(args.database, install_mastery=args.install_mastery))
