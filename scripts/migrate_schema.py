"""Apply versioned MethodMarker schema migrations to an explicit SQLite file.

Usage:
  py scripts\\migrate_schema.py --database path\\to\\new.db --create-database
  py scripts\\migrate_schema.py --database path\\to\\existing.db
  py scripts\\migrate_schema.py --database path\\to\\existing.db --install-mastery
"""
import argparse
import sqlite3
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from src.tutor.schema_migrations import (
    MigrationError,
    apply_schema_migrations,
    create_fresh_database,
)


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "--database",
        required=True,
        help="SQLite database file to migrate",
    )
    migration_mode = parser.add_mutually_exclusive_group()
    migration_mode.add_argument(
        "--create-database",
        action="store_true",
        help=(
            "exclusively create a nonexistent SQLite file and install its "
            "initial schemas"
        ),
    )
    migration_mode.add_argument(
        "--install-mastery",
        action="store_true",
        help="Explicitly install mastery schemas on an existing database",
    )
    args = parser.parse_args(argv)
    try:
        if args.create_database:
            result = create_fresh_database(args.database)
        else:
            result = apply_schema_migrations(
                args.database, install_mastery=args.install_mastery
            )
    except (MigrationError, OSError, sqlite3.Error) as exc:
        print(f"ERROR: {exc}")
        return 1

    print(f"Database: {result.database_path}")
    print(f"Fresh installation: {result.fresh_install}")
    print(f"Applied migrations: {list(result.applied_migrations)}")
    print(f"Imported legacy records: {result.imported_legacy_records}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
