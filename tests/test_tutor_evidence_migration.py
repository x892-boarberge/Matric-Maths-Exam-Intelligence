"""Disposable database controls for tutor evidence provisioning."""
import sqlite3

import pytest

from src.tutor.learner_store import open_production_store, open_test_store
from src.tutor.schema_migrations import (
    create_fresh_database, apply_schema_migrations, require_tutor_schema,
    MigrationError,
)


def test_fresh_production_evidence_tables(tmp_path):
    path = tmp_path / "fresh.db"
    create_fresh_database(path)
    store = open_production_store(path)
    try:
        for table in ("tutor_discovery", "intervention", "outcome"):
            assert store.conn.execute(f"SELECT count(*) FROM {table}").fetchone()[0] == 0
    finally:
        store.close()


def test_legacy_evidence_preserved_on_repeated_migration(tmp_path):
    path = tmp_path / "legacy.db"
    store = open_test_store(path)
    try:
        store.conn.execute(
            "INSERT INTO intervention "
            "(intervention_id, learner_id, skill_id, action_type, action_desc, applied_at) "
            "VALUES (?, ?, ?, ?, ?, ?)",
            ("synthetic-i", "synthetic-l", "algebra", "hint", "control", "2026-01-01"),
        )
        store.conn.commit()
    finally:
        store.close()
    apply_schema_migrations(path)
    apply_schema_migrations(path)
    store = open_production_store(path)
    try:
        assert store.conn.execute(
            "SELECT action_desc FROM intervention WHERE intervention_id='synthetic-i'"
        ).fetchone()[0] == "control"
    finally:
        store.close()


def test_missing_evidence_table_rejected(tmp_path):
    path = tmp_path / "broken.db"
    create_fresh_database(path)
    with sqlite3.connect(path) as conn:
        conn.execute("DROP TABLE intervention")
    with pytest.raises(MigrationError):
        require_tutor_schema(path)
