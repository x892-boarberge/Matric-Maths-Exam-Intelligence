import sqlite3
import subprocess
import sys
from concurrent.futures import ThreadPoolExecutor
from threading import Barrier
from pathlib import Path

import pytest

from scripts import cli_tutor, migrate_conversation
from src.tutor import schema_migrations as migrations
from src.tutor.learner_store import (
    LearnerStoreStorageError,
    open_store,
    open_production_store,
)
from src.tutor import plan_runner, retention_scheduler


ROOT = Path(__file__).resolve().parents[1]
MIGRATE_SCHEMA_SCRIPT = ROOT / "scripts" / "migrate_schema.py"
MIGRATE_CONVERSATION_SCRIPT = ROOT / "scripts" / "migrate_conversation.py"


def _connect(path):
    return sqlite3.connect(path)


def _create_existing_store(path):
    conn = _connect(path)
    conn.executescript(
        migrations.LEARNER_STORE_LEARNER_DDL
        + "; "
        + migrations.LEARNER_STORE_SESSION_DDL
        + "; "
        + migrations.LEARNER_STORE_ATTEMPT_DDL
        + "; "
        + migrations.LEARNER_STORE_MASTERY_DDL
        + "; "
    )
    conn.execute(
        "CREATE INDEX idx_attempt_learner_skill "
        "ON attempt(learner_id, skill_id, timestamp)"
    )
    conn.execute(
        "CREATE INDEX idx_mastery_learner ON mastery(learner_id)"
    )
    conn.commit()
    conn.close()


def _create_event_baseline(path, *, extension_columns=(), indexes=()):
    conn = _connect(path)
    conn.execute(migrations.LEARNER_EVENTS_V1_DDL)
    conn.execute(
        "INSERT INTO learner_events "
        "(event_id, learner_id, event_type, timestamp) "
        "VALUES ('evt-1', 'learner-1', 'BASELINE', '2026-01-01T00:00:00Z')"
    )
    for column in extension_columns:
        definition = next(
            item for item in migrations.LEARNER_EVENT_COLUMNS
            if item[0] == column
        )
        conn.execute(
            f'ALTER TABLE learner_events ADD COLUMN "{column}" {definition[1]}'
        )
    for index_name in indexes:
        conn.execute(migrations.LEARNER_EVENT_INDEX_SQL[index_name])
    conn.commit()
    conn.close()


def _schema_migration_row(path, migration_id):
    conn = _connect(path)
    try:
        return conn.execute(
            "SELECT checksum, dependencies_json, record_kind "
            "FROM schema_migrations WHERE migration_id = ?",
            (migration_id,),
        ).fetchone()
    finally:
        conn.close()


def _run_migration_cli(cwd, *arguments):
    return subprocess.run(
        [sys.executable, str(MIGRATE_SCHEMA_SCRIPT), *map(str, arguments)],
        cwd=cwd,
        capture_output=True,
        text=True,
        check=False,
    )


def _run_conversation_cli(cwd, *arguments):
    return subprocess.run(
        [
            sys.executable, str(MIGRATE_CONVERSATION_SCRIPT),
            *map(str, arguments),
        ],
        cwd=cwd,
        capture_output=True,
        text=True,
        check=False,
    )


def _remove_event_migration_record(path):
    conn = _connect(path)
    conn.execute(
        "DELETE FROM schema_migrations "
        "WHERE migration_id = 'source.001.learner_events.v2'"
    )
    conn.commit()
    conn.close()


def test_fresh_install_creates_approved_schemas_and_registry(tmp_path):
    path = tmp_path / "fresh.db"

    result = migrations.create_fresh_database(path)

    assert result.fresh_install
    assert {
        "source.001.learner_events.v2",
        "source.002.mastery_policy.v1",
        "source.003.mastery_decision.v1",
        migrations.LEARNER_STORE_CORE_MIGRATION_ID,
        migrations.FRESH_INSTALL_PROVENANCE_MIGRATION_ID,
    }.issubset(result.applied_migrations)
    conn = _connect(path)
    try:
        assert conn.execute("PRAGMA foreign_keys").fetchone()[0] == 0
        assert {
            row[0] for row in conn.execute(
                "SELECT name FROM sqlite_schema "
                "WHERE type='table'"
            )
        } >= {"learner", "session", "attempt", "mastery"}
        assert conn.execute(
            "PRAGMA table_xinfo(learner_events)"
        ).fetchall()
        assert conn.execute(
            "PRAGMA foreign_key_list(mastery_decision)"
        ).fetchall()[0][2:5] == (
            "mastery_policy", "policy_version", "version"
        )
        assert {
            row[1] for row in conn.execute(
                "PRAGMA index_list(mastery_decision)"
            )
        } >= set(migrations.MASTERY_DECISION_INDEX_SQL)
        assert conn.execute(
            "SELECT record_kind FROM schema_migrations "
            "WHERE migration_id = 'registry.v1'"
        ).fetchone()[0] == "applied"
        assert conn.execute(
            "SELECT event_kind FROM installation_provenance "
            "WHERE event_id = ?",
            (migrations.FRESH_INSTALL_EVENT_ID,),
        ).fetchone()[0] == "fresh_database"
    finally:
        conn.close()


def test_ordinary_migration_rejects_missing_or_empty_database_without_provenance(
    tmp_path,
):
    missing_path = tmp_path / "not_created.db"
    with pytest.raises(migrations.MigrationError, match="Existing database not found"):
        migrations.apply_schema_migrations(missing_path)
    assert not missing_path.exists()

    empty_path = tmp_path / "existing_empty.db"
    empty_path.touch()
    with pytest.raises(
        migrations.MigrationConflictError,
        match="history is ambiguous",
    ):
        migrations.apply_schema_migrations(empty_path)
    with pytest.raises(
        migrations.MigrationConflictError,
        match="target path that does not already exist",
    ):
        migrations.create_fresh_database(empty_path)

    conn = _connect(empty_path)
    try:
        assert conn.execute(
            "SELECT name FROM sqlite_schema WHERE name NOT LIKE 'sqlite_%'"
        ).fetchall() == []
    finally:
        conn.close()


def test_fully_erased_existing_database_is_not_recreated_as_fresh(tmp_path):
    path = tmp_path / "history_erased.db"
    migrations.create_fresh_database(path)
    conn = _connect(path)
    try:
        conn.execute("PRAGMA foreign_keys = OFF")
        for object_type in ("trigger", "view", "table"):
            names = [
                row[0] for row in conn.execute(
                    "SELECT name FROM sqlite_schema WHERE type = ? "
                    "AND name NOT LIKE 'sqlite_%'",
                    (object_type,),
                )
            ]
            for name in names:
                escaped = name.replace('"', '""')
                conn.execute(f'DROP {object_type.upper()} "{escaped}"')
        conn.commit()
    finally:
        conn.close()

    with pytest.raises(
        migrations.MigrationConflictError,
        match="target path that does not already exist",
    ):
        migrations.create_fresh_database(path)
    with pytest.raises(
        migrations.MigrationConflictError,
        match="history is ambiguous",
    ):
        migrations.apply_schema_migrations(path)


def test_concurrent_fresh_creation_has_one_exclusive_winner(tmp_path):
    path = tmp_path / "concurrent_fresh.db"
    barrier = Barrier(2)

    def create():
        barrier.wait(timeout=10)
        try:
            return migrations.create_fresh_database(path)
        except migrations.MigrationError as exc:
            return exc

    with ThreadPoolExecutor(max_workers=2) as executor:
        results = list(executor.map(lambda _index: create(), range(2)))

    successes = [
        result for result in results
        if isinstance(result, migrations.MigrationResult)
    ]
    failures = [
        result for result in results
        if isinstance(result, migrations.MigrationError)
    ]
    assert len(successes) == 1
    assert len(failures) == 1
    assert "target path that does not already exist" in str(failures[0])
    conn = _connect(path)
    try:
        assert conn.execute(
            "SELECT COUNT(*) FROM installation_provenance "
            "WHERE event_id = ? AND event_kind = 'fresh_database'",
            (migrations.FRESH_INSTALL_EVENT_ID,),
        ).fetchone()[0] == 1
    finally:
        conn.close()


def test_fresh_creation_rechecks_schema_after_acquiring_write_transaction(
    tmp_path,
):
    path = tmp_path / "changed_before_begin.db"

    def create_competing_schema(stage, conn):
        if stage == "before_begin":
            conn.execute("CREATE TABLE competing_writer (value TEXT)")

    with pytest.raises(
        migrations.MigrationConflictError,
        match="acquired schema before its initialization transaction",
    ):
        migrations.create_fresh_database(
            path, fault_injector=create_competing_schema
        )

    conn = _connect(path)
    try:
        assert conn.execute(
            "SELECT name FROM sqlite_schema WHERE name='competing_writer'"
        ).fetchone() == ("competing_writer",)
        assert conn.execute(
            "SELECT name FROM sqlite_schema WHERE name='schema_migrations'"
        ).fetchone() is None
        assert conn.execute(
            "SELECT name FROM sqlite_schema WHERE name='installation_provenance'"
        ).fetchone() is None
    finally:
        conn.close()


def test_interrupted_fresh_creation_leaves_no_reusable_authorization(tmp_path):
    path = tmp_path / "interrupted_create.db"

    def interrupt_after_ddl(stage, conn):
        if stage.startswith("after_migration:"):
            raise RuntimeError("injected creation interruption")

    with pytest.raises(RuntimeError, match="injected creation interruption"):
        migrations.create_fresh_database(
            path, fault_injector=interrupt_after_ddl
        )

    conn = _connect(path)
    try:
        assert conn.execute(
            "SELECT name FROM sqlite_schema WHERE name NOT LIKE 'sqlite_%'"
        ).fetchall() == []
    finally:
        conn.close()
    with pytest.raises(migrations.MigrationConflictError, match="history is ambiguous"):
        migrations.apply_schema_migrations(path)
    with pytest.raises(
        migrations.MigrationConflictError,
        match="target path that does not already exist",
    ):
        migrations.create_fresh_database(path)


def test_existing_install_without_mastery_keeps_mastery_optional(tmp_path):
    path = tmp_path / "existing.db"
    _create_existing_store(path)

    result = migrations.apply_schema_migrations(path)

    assert not result.fresh_install
    assert not {
        "source.002.mastery_policy.v1",
        "source.003.mastery_decision.v1",
    }.intersection(result.applied_migrations)
    conn = _connect(path)
    try:
        assert conn.execute(
            "SELECT type FROM sqlite_schema WHERE name='learner_events'"
        ).fetchone()[0] == "table"
        assert conn.execute(
            "SELECT 1 FROM sqlite_schema WHERE name='mastery_policy'"
        ).fetchone() is None
        assert conn.execute(
            "SELECT 1 FROM sqlite_schema WHERE name='mastery_decision'"
        ).fetchone() is None
        assert conn.execute(
            "SELECT 1 FROM sqlite_schema "
            "WHERE name='installation_provenance'"
        ).fetchone() is None
    finally:
        conn.close()


def test_fresh_install_provenance_is_required_and_not_recreated_after_loss(
    tmp_path,
):
    path = tmp_path / "lost_fresh_provenance.db"
    migrations.create_fresh_database(path)
    conn = _connect(path)
    conn.execute(
        "DELETE FROM installation_provenance WHERE event_id = ?",
        (migrations.FRESH_INSTALL_EVENT_ID,),
    )
    conn.commit()
    conn.close()

    with pytest.raises(
        migrations.MigrationConflictError,
        match="missing or unexpected event rows",
    ):
        migrations.apply_schema_migrations(path)

    conn = _connect(path)
    try:
        assert conn.execute(
            "SELECT COUNT(*) FROM installation_provenance"
        ).fetchone()[0] == 0
    finally:
        conn.close()


def test_existing_mastery_policy_does_not_authorize_decision_migration(tmp_path):
    path = tmp_path / "one_mastery_table.db"
    _create_existing_store(path)
    conn = _connect(path)
    conn.execute(migrations.MASTERY_POLICY_DDL)
    conn.execute(
        "INSERT INTO mastery_policy "
        "(version, threshold_k, threshold_n, sittings_required, "
        "spacing_min_days, spacing_max_days, variant_required, "
        "retention_delay_days, retention_grace_days, retention_threshold_k, "
        "retention_threshold_n, created_at) "
        "VALUES ('legacy-v1', 3, 4, 2, 1, 14, 1, 7, 3, 2, 3, 'created')"
    )
    conn.commit()
    conn.close()

    result = migrations.apply_schema_migrations(path)

    assert not {
        "source.002.mastery_policy.v1",
        "source.003.mastery_decision.v1",
    }.intersection(result.applied_migrations)
    conn = _connect(path)
    try:
        assert conn.execute(
            "SELECT version FROM mastery_policy"
        ).fetchall() == [("legacy-v1",)]
        assert conn.execute(
            "SELECT 1 FROM sqlite_schema WHERE name='mastery_decision'"
        ).fetchone() is None
        assert conn.execute(
            "SELECT 1 FROM schema_migrations "
            "WHERE migration_id LIKE 'source.00%.mastery_%'"
        ).fetchone() is None
    finally:
        conn.close()


def test_partial_mastery_schema_without_authorization_is_left_untouched(
    tmp_path,
):
    path = tmp_path / "partial_mastery.db"
    _create_existing_store(path)
    conn = _connect(path)
    conn.execute(
        "CREATE TABLE mastery_decision "
        "(legacy_id TEXT PRIMARY KEY, legacy_payload TEXT NOT NULL)"
    )
    conn.execute(
        "INSERT INTO mastery_decision VALUES ('decision-1', 'preserve')"
    )
    original_sql = conn.execute(
        "SELECT sql FROM sqlite_schema WHERE name='mastery_decision'"
    ).fetchone()[0]
    conn.commit()
    conn.close()

    result = migrations.apply_schema_migrations(path)

    assert not {
        "source.002.mastery_policy.v1",
        "source.003.mastery_decision.v1",
    }.intersection(result.applied_migrations)
    conn = _connect(path)
    try:
        assert conn.execute(
            "SELECT sql FROM sqlite_schema WHERE name='mastery_decision'"
        ).fetchone()[0] == original_sql
        assert conn.execute(
            "SELECT legacy_id, legacy_payload FROM mastery_decision"
        ).fetchall() == [("decision-1", "preserve")]
        assert conn.execute(
            "SELECT 1 FROM sqlite_schema WHERE name='mastery_policy'"
        ).fetchone() is None
    finally:
        conn.close()


def test_existing_install_can_explicitly_install_mastery(tmp_path):
    path = tmp_path / "existing_mastery.db"
    _create_existing_store(path)

    first = migrations.apply_schema_migrations(path, install_mastery=True)
    second = migrations.apply_schema_migrations(path, install_mastery=True)

    assert {
        "source.002.mastery_policy.v1",
        "source.003.mastery_decision.v1",
    }.issubset(first.applied_migrations)
    assert second.applied_migrations == ()

    conn = _connect(path)
    try:
        assert conn.execute(
            "SELECT type FROM sqlite_schema WHERE name='mastery_policy'"
        ).fetchone()[0] == "table"
        assert conn.execute(
            "SELECT type FROM sqlite_schema WHERE name='mastery_decision'"
        ).fetchone()[0] == "table"
    finally:
        conn.close()


def test_repeat_migration_is_idempotent_and_keeps_rows(tmp_path):
    path = tmp_path / "repeat.db"
    _create_event_baseline(
        path, extension_columns=("question_text", "answer_text"),
        indexes=("idx_events_learner",),
    )
    first = migrations.apply_schema_migrations(path)
    second = migrations.apply_schema_migrations(path)

    assert first.applied_migrations
    assert second.applied_migrations == ()
    conn = _connect(path)
    try:
        row = conn.execute(
            "SELECT event_id, learner_id, event_type, question_text, answer_text "
            "FROM learner_events"
        ).fetchone()
        assert row == ("evt-1", "learner-1", "BASELINE", None, None)
    finally:
        conn.close()


def test_partial_event_schema_adds_only_missing_compatible_objects(tmp_path):
    path = tmp_path / "partial.db"
    _create_event_baseline(
        path,
        extension_columns=(
            "question_text", "answer_text", "answer_source", "lane_key"
        ),
        indexes=("idx_events_learner", "idx_events_type"),
    )

    migrations.apply_schema_migrations(path)

    conn = _connect(path)
    try:
        columns = {
            row[1]: (row[2], row[3], row[4], row[5])
            for row in conn.execute("PRAGMA table_xinfo(learner_events)")
        }
        assert set(columns) == {
            item[0] for item in migrations.LEARNER_EVENT_COLUMNS
        }
        assert columns["question_text"] == ("TEXT", 0, None, 0)
        assert conn.execute(
            "SELECT event_id, learner_id FROM learner_events"
        ).fetchall() == [("evt-1", "learner-1")]
    finally:
        conn.close()


@pytest.mark.parametrize(
    "column_ddl",
    (
        "question_text INTEGER",
        "question_text TEXT NOT NULL",
    ),
)
def test_incompatible_partial_column_rolls_back(tmp_path, column_ddl):
    path = tmp_path / "bad_column.db"
    conn = _connect(path)
    conn.execute(migrations.LEARNER_EVENTS_V1_DDL)
    conn.execute(f"ALTER TABLE learner_events ADD COLUMN {column_ddl}")
    conn.commit()
    conn.close()

    with pytest.raises(
        migrations.MigrationConflictError,
        match="question_text conflicts",
    ):
        migrations.apply_schema_migrations(path)

    conn = _connect(path)
    try:
        assert conn.execute(
            "SELECT name FROM sqlite_schema WHERE name='schema_migrations'"
        ).fetchone() is None
        assert conn.execute(
            "SELECT event_id FROM learner_events"
        ).fetchall() == []
        assert conn.execute(
            "PRAGMA table_xinfo(learner_events)"
        ).fetchall()[-1][2] == (
            "INTEGER" if "INTEGER" in column_ddl else "TEXT"
        )
    finally:
        conn.close()


def test_wrong_same_name_index_is_rejected_without_replacement(tmp_path):
    path = tmp_path / "bad_index.db"
    conn = _connect(path)
    conn.execute(migrations.LEARNER_EVENTS_DDL)
    conn.execute(
        "CREATE INDEX idx_events_lane ON learner_events(intent)"
    )
    conn.commit()
    conn.close()

    with pytest.raises(
        migrations.MigrationConflictError,
        match="idx_events_lane has an incompatible",
    ):
        migrations.apply_schema_migrations(path)

    conn = _connect(path)
    try:
        sql = conn.execute(
            "SELECT sql FROM sqlite_schema WHERE name='idx_events_lane'"
        ).fetchone()[0]
        assert sql == "CREATE INDEX idx_events_lane ON learner_events(intent)"
        assert conn.execute(
            "SELECT name FROM sqlite_schema WHERE name='schema_migrations'"
        ).fetchone() is None
    finally:
        conn.close()


def test_extra_table_constraints_are_rejected(tmp_path):
    path = tmp_path / "extra_constraint.db"
    conn = _connect(path)
    conn.execute(
        "CREATE TABLE learner_events ("
        "event_id TEXT PRIMARY KEY, learner_id TEXT NOT NULL, "
        "skill_id TEXT, question_id TEXT, event_type TEXT NOT NULL, "
        "timestamp TEXT NOT NULL, notes TEXT, session_id TEXT, "
        "question_text TEXT, answer_text TEXT, answer_source TEXT, "
        "lane_key TEXT, intent TEXT, rule_intent TEXT, "
        "classifier_source TEXT, classifier_confidence REAL, "
        "next_attempt_id TEXT, CHECK (length(learner_id) > 0))"
    )
    conn.commit()
    conn.close()

    with pytest.raises(
        migrations.MigrationConflictError,
        match="unapproved table constraints",
    ):
        migrations.apply_schema_migrations(path)


def test_genuine_column_order_mismatch_is_rejected(tmp_path):
    path = tmp_path / "wrong_column_order.db"
    reordered = migrations.LEARNER_EVENTS_DDL.replace(
        "event_id TEXT PRIMARY KEY,\n    learner_id TEXT NOT NULL",
        "learner_id TEXT NOT NULL,\n    event_id TEXT PRIMARY KEY",
        1,
    )
    conn = _connect(path)
    conn.execute(reordered)
    conn.commit()
    conn.close()

    with pytest.raises(
        migrations.MigrationConflictError,
        match="ordered contract",
    ):
        migrations.apply_schema_migrations(path)


def test_descending_event_primary_key_is_rejected(tmp_path):
    path = tmp_path / "descending_primary_key.db"
    ddl = migrations.LEARNER_EVENTS_DDL.replace(
        "event_id TEXT PRIMARY KEY,",
        "event_id TEXT PRIMARY KEY DESC,",
        1,
    )
    conn = _connect(path)
    conn.execute(ddl)
    conn.commit()
    conn.close()

    with pytest.raises(
        migrations.MigrationConflictError,
        match="primary-key index is incompatible",
    ):
        migrations.apply_schema_migrations(path)


def test_migration_graph_rejects_duplicate_missing_and_cyclic_dependencies():
    action = lambda conn: None
    first = migrations.MigrationDefinition(
        "one", (), ("SELECT 1",), "test-v1", action
    )
    second = migrations.MigrationDefinition(
        "two", ("one",), ("SELECT 2",), "test-v1", action
    )
    assert [
        item.migration_id for item in migrations.order_migrations(
            (second, first)
        )
    ] == ["one", "two"]

    with pytest.raises(migrations.MigrationConflictError, match="Duplicate"):
        migrations.order_migrations((first, first))
    with pytest.raises(migrations.MigrationDependencyError, match="unknown"):
        migrations.order_migrations((second,))
    cyclic = migrations.MigrationDefinition(
        "one", ("two",), ("SELECT 1",), "test-v1", action
    )
    with pytest.raises(migrations.MigrationDependencyError, match="cycle"):
        migrations.order_migrations((cyclic, second))


def test_checksum_conflict_is_rejected(tmp_path):
    path = tmp_path / "checksum.db"
    migrations.create_fresh_database(path)
    conn = _connect(path)
    conn.execute(
        "UPDATE schema_migrations SET checksum='bad' "
        "WHERE migration_id='source.001.learner_events.v2'"
    )
    conn.commit()
    conn.close()

    with pytest.raises(
        migrations.MigrationConflictError,
        match="checksum/dependency conflicts",
    ):
        migrations.apply_schema_migrations(path)


def test_foreign_keys_are_enabled_before_begin_and_checked(tmp_path):
    path = tmp_path / "foreign_keys.db"
    seen = []

    def inspect_before_begin(stage, conn):
        if stage == "before_begin":
            seen.append((
                conn.execute("PRAGMA foreign_keys").fetchone()[0],
                conn.in_transaction,
            ))

    migrations.create_fresh_database(
        path, fault_injector=inspect_before_begin
    )

    assert seen == [(1, False)]
    conn = _connect(path)
    try:
        conn.execute("PRAGMA foreign_keys=ON")
        with pytest.raises(sqlite3.IntegrityError):
            conn.execute(
                "INSERT INTO mastery_decision "
                "(decision_id, learner_id, skill_id, policy_version, decided_at, "
                "tier_at_decision, retention_due_at) "
                "VALUES ('d1', 'l1', 's1', 'missing', 'now', 'tier', 'later')"
            )
    finally:
        conn.close()


def test_existing_orphan_foreign_key_stops_without_repair(tmp_path):
    path = tmp_path / "orphan.db"
    conn = _connect(path)
    conn.execute(migrations.MASTERY_POLICY_DDL)
    conn.execute(migrations.MASTERY_DECISION_DDL)
    conn.execute(
        "INSERT INTO mastery_decision "
        "(decision_id, learner_id, skill_id, policy_version, decided_at, "
        "tier_at_decision, retention_due_at) "
        "VALUES ('d1', 'l1', 's1', 'absent-policy', 'now', 'tier', 'later')"
    )
    conn.commit()
    conn.close()

    with pytest.raises(
        migrations.MigrationConflictError,
        match="Existing foreign-key violations",
    ):
        migrations.apply_schema_migrations(path)

    conn = _connect(path)
    try:
        assert conn.execute(
            "SELECT policy_version FROM mastery_decision"
        ).fetchone()[0] == "absent-policy"
        assert conn.execute(
            "SELECT name FROM sqlite_schema WHERE name='schema_migrations'"
        ).fetchone() is None
    finally:
        conn.close()


def test_injected_failure_rolls_back_schema_and_registry(tmp_path):
    path = tmp_path / "rollback.db"

    def fail_after_event(stage, conn):
        if stage == "after_migration:source.001.learner_events.v2":
            raise RuntimeError("injected migration failure")

    with pytest.raises(RuntimeError, match="injected"):
        migrations.create_fresh_database(
            path, fault_injector=fail_after_event
        )

    conn = _connect(path)
    try:
        assert conn.execute(
            "SELECT name FROM sqlite_schema "
            "WHERE name IN ('schema_migrations', 'learner_events')"
        ).fetchall() == []
    finally:
        conn.close()


def test_interruption_after_ddl_preserves_populated_legacy_database(tmp_path):
    path = tmp_path / "populated_interruption.db"
    conn = _connect(path)
    conn.executescript(
        """
        CREATE TABLE learner (
            learner_id TEXT PRIMARY KEY, created_at TEXT, last_seen TEXT
        );
        CREATE TABLE attempt (
            attempt_id TEXT PRIMARY KEY, learner_id TEXT NOT NULL,
            response TEXT
        );
        """
    )
    conn.execute(
        "INSERT INTO learner VALUES ('learner-1', 'created', 'seen')"
    )
    conn.execute(
        "INSERT INTO attempt VALUES ('attempt-1', 'learner-1', 'answer')"
    )
    conn.execute(migrations.LEARNER_EVENTS_V1_DDL)
    conn.execute(
        "INSERT INTO learner_events "
        "(event_id, learner_id, event_type, timestamp) "
        "VALUES ('event-1', 'learner-1', 'BASELINE', 'event-time')"
    )
    conn.commit()
    schema_before = [
        tuple(row) for row in conn.execute(
            "SELECT type, name, tbl_name, sql FROM sqlite_schema "
            "ORDER BY type, name"
        )
    ]
    conn.close()

    def interrupt_after_event_ddl(stage, connection):
        if stage == "after_migration:source.001.learner_events.v2":
            raise RuntimeError("injected interruption after event DDL")

    with pytest.raises(RuntimeError, match="after event DDL"):
        migrations.apply_schema_migrations(
            path, fault_injector=interrupt_after_event_ddl
        )

    conn = _connect(path)
    try:
        schema_after = [
            tuple(row) for row in conn.execute(
                "SELECT type, name, tbl_name, sql FROM sqlite_schema "
                "ORDER BY type, name"
            )
        ]
        assert schema_after == schema_before
        assert conn.execute(
            "SELECT learner_id, created_at, last_seen FROM learner"
        ).fetchall() == [("learner-1", "created", "seen")]
        assert conn.execute(
            "SELECT attempt_id, learner_id, response FROM attempt"
        ).fetchall() == [("attempt-1", "learner-1", "answer")]
        assert conn.execute(
            "SELECT event_id, learner_id, event_type, timestamp "
            "FROM learner_events"
        ).fetchall() == [
            ("event-1", "learner-1", "BASELINE", "event-time")
        ]
        assert conn.execute(
            "SELECT 1 FROM sqlite_schema "
            "WHERE type='table' AND name='schema_migrations'"
        ).fetchone() is None
        assert [
            row[1] for row in conn.execute(
                "PRAGMA table_info(learner_events)"
            )
        ] == [
            "event_id", "learner_id", "skill_id", "question_id",
            "event_type", "timestamp", "notes", "session_id",
        ]
    finally:
        conn.close()


def test_ambiguous_commit_is_reconciled_from_registry_and_schema(tmp_path):
    path = tmp_path / "ambiguous_commit.db"

    def raise_after_commit(stage, conn):
        if stage == "after_commit":
            raise OSError("simulated lost commit response")

    result = migrations.create_fresh_database(
        path, fault_injector=raise_after_commit
    )

    assert result.applied_migrations
    assert _schema_migration_row(
        path, "source.001.learner_events.v2"
    )[2] == "applied"


def test_ambiguous_commit_rollback_is_recognized_from_prestate(
    tmp_path, monkeypatch,
):
    path = tmp_path / "commit_rollback.db"
    real_connect = sqlite3.connect

    class CommitFailure:
        def __init__(self, connection):
            object.__setattr__(self, "_connection", connection)

        def __getattr__(self, name):
            return getattr(self._connection, name)

        def __setattr__(self, name, value):
            setattr(self._connection, name, value)

        def commit(self):
            raise sqlite3.OperationalError("simulated lost commit")

    def connect_with_failed_commit(*args, **kwargs):
        return CommitFailure(real_connect(*args, **kwargs))

    monkeypatch.setattr(migrations.sqlite3, "connect", connect_with_failed_commit)
    with pytest.raises(
        migrations.MigrationNotAppliedError,
        match="matches the pre-migration state",
    ):
        migrations.create_fresh_database(path)
    monkeypatch.setattr(migrations.sqlite3, "connect", real_connect)

    conn = _connect(path)
    try:
        assert conn.execute(
            "SELECT name FROM sqlite_schema "
            "WHERE name IN ('schema_migrations', 'learner_events')"
        ).fetchall() == []
    finally:
        conn.close()


def test_legacy_cohort_history_is_imported_without_fabricated_provenance(tmp_path):
    path = tmp_path / "legacy_history.db"
    conn = _connect(path)
    conn.execute(
        "CREATE TABLE cohort_schema_migration ("
        "version TEXT PRIMARY KEY, applied_at TEXT NOT NULL)"
    )
    conn.execute(
        "INSERT INTO cohort_schema_migration VALUES "
        "('001_global_source_generation', '2026-01-01T00:00:00Z')"
    )
    conn.commit()
    conn.close()

    first = migrations.apply_schema_migrations(path)
    second = migrations.apply_schema_migrations(path)

    assert first.imported_legacy_records == 1
    assert second.imported_legacy_records == 0
    conn = _connect(path)
    try:
        original = conn.execute(
            "SELECT version, applied_at FROM cohort_schema_migration"
        ).fetchall()
        legacy = conn.execute(
            "SELECT checksum, dependencies_json, applied_at, record_kind, "
            "source_registry, source_migration_id FROM schema_migrations "
            "WHERE migration_id = "
            "'legacy:cohort_schema_migration:001_global_source_generation'"
        ).fetchone()
        assert original == [
            ("001_global_source_generation", "2026-01-01T00:00:00Z")
        ]
        assert legacy == (
            None, None, "2026-01-01T00:00:00Z", "legacy_unverified",
            "cohort_schema_migration", "001_global_source_generation",
        )
    finally:
        conn.close()


def test_legacy_history_identity_conflict_is_rejected(tmp_path):
    path = tmp_path / "legacy_conflict.db"
    conn = _connect(path)
    conn.execute(
        "CREATE TABLE cohort_schema_migration ("
        "version TEXT PRIMARY KEY, applied_at TEXT NOT NULL)"
    )
    conn.execute(
        "INSERT INTO cohort_schema_migration VALUES ('v1', 'old-time')"
    )
    conn.commit()
    conn.close()
    migrations.apply_schema_migrations(path)
    conn = _connect(path)
    conn.execute(
        "UPDATE schema_migrations SET applied_at='conflicting-time' "
        "WHERE migration_id='legacy:cohort_schema_migration:v1'"
    )
    conn.commit()
    conn.close()

    with pytest.raises(
        migrations.MigrationConflictError,
        match="Legacy migration identity conflicts",
    ):
        migrations.apply_schema_migrations(path)


def test_malformed_legacy_registry_identity_is_rejected(tmp_path):
    path = tmp_path / "malformed_legacy_registry.db"
    conn = _connect(path)
    conn.execute(
        "CREATE TABLE cohort_schema_migration ("
        "version TEXT PRIMARY KEY, applied_at TEXT NOT NULL)"
    )
    conn.execute(
        "INSERT INTO cohort_schema_migration VALUES ('v1', 'legacy-time')"
    )
    conn.commit()
    conn.close()

    migrations.apply_schema_migrations(path)
    conn = _connect(path)
    conn.execute(
        "UPDATE schema_migrations "
        "SET source_migration_id='different-version' "
        "WHERE migration_id='legacy:cohort_schema_migration:v1'"
    )
    conn.commit()
    conn.close()

    with pytest.raises(
        migrations.MigrationConflictError,
        match="Legacy migration identity conflicts",
    ):
        migrations.apply_schema_migrations(path)


def test_unrecognized_legacy_registry_source_is_rejected(tmp_path):
    path = tmp_path / "unknown_legacy_source.db"
    migrations.create_fresh_database(path)
    conn = _connect(path)
    conn.execute(
        "INSERT INTO schema_migrations "
        "(migration_id, checksum, dependencies_json, applied_at, "
        "record_kind, source_registry, source_migration_id) "
        "VALUES (?, NULL, NULL, ?, 'legacy_unverified', ?, ?)",
        (
            "legacy:unknown_registry:version-1",
            "legacy-time",
            "unknown_registry",
            "version-1",
        ),
    )
    conn.commit()
    conn.close()

    with pytest.raises(
        migrations.MigrationConflictError,
        match="Unrecognized legacy migration source",
    ):
        migrations.apply_schema_migrations(path)


def test_post_commit_verification_checks_legacy_provenance(tmp_path):
    path = tmp_path / "legacy_post_commit.db"
    conn = _connect(path)
    conn.execute(
        "CREATE TABLE cohort_schema_migration ("
        "version TEXT PRIMARY KEY, applied_at TEXT NOT NULL)"
    )
    conn.execute(
        "INSERT INTO cohort_schema_migration VALUES ('v1', 'legacy-time')"
    )
    conn.commit()
    conn.close()

    def alter_legacy_provenance(stage, conn):
        if stage == "after_commit":
            conn.execute(
                "UPDATE schema_migrations SET source_migration_id='altered' "
                "WHERE migration_id='legacy:cohort_schema_migration:v1'"
            )

    with pytest.raises(
        migrations.MigrationOutcomeUnknownError,
        match="Committed migration state failed validation",
    ):
        migrations.apply_schema_migrations(
            path, fault_injector=alter_legacy_provenance
        )


def test_applied_registry_record_with_schema_drift_is_rejected(tmp_path):
    path = tmp_path / "schema_drift.db"
    migrations.create_fresh_database(path)
    conn = _connect(path)
    conn.execute("DROP INDEX idx_events_lane")
    conn.commit()
    conn.close()

    with pytest.raises(
        migrations.MigrationConflictError,
        match="missing idx_events_lane",
    ):
        migrations.apply_schema_migrations(path)


def test_documented_fresh_install_cli_creates_schemas_then_store(tmp_path):
    path = tmp_path / "data" / "learner_store" / "learners.db"

    result = _run_migration_cli(
        tmp_path, "--database", path, "--create-database"
    )

    assert result.returncode == 0, result.stderr
    conn = _connect(path)
    try:
        tables = {
            row[0] for row in conn.execute(
                "SELECT name FROM sqlite_schema WHERE type='table'"
            )
        }
        assert {
            "learner_events", "mastery_policy", "mastery_decision",
            "schema_migrations",
        } <= tables
    finally:
        conn.close()

    store = open_store(path)
    try:
        tables = {
            row[0] for row in store.conn.execute(
                "SELECT name FROM sqlite_schema WHERE type='table'"
            )
        }
        assert {"learner", "session", "attempt"} <= tables
        assert {
            "learner_events", "mastery_policy", "mastery_decision",
            "schema_migrations",
        } <= tables
    finally:
        store.close()


def test_learner_store_does_not_run_versioned_migrations_implicitly(tmp_path):
    path = tmp_path / "store_only.db"
    store = open_store(path)
    try:
        assert store.conn.execute(
            "SELECT 1 FROM sqlite_schema WHERE name='schema_migrations'"
        ).fetchone() is None
    finally:
        store.close()


def test_open_production_store_rejects_unmigrated_database(tmp_path):
    missing = tmp_path / "missing.db"
    with pytest.raises(
        migrations.MigrationError,
        match="Tutor database schema is not initialized",
    ):
        open_production_store(missing)

    existing = tmp_path / "store_only.db"
    store = open_store(existing)
    store.close()
    with pytest.raises(
        migrations.MigrationError,
        match="Tutor database schema is not ready",
    ):
        open_production_store(existing)


def test_core_store_conflicting_question_identity_is_rejected(tmp_path):
    path = tmp_path / "conflicting_attempt_identity.db"
    migrations.create_fresh_database(path)
    conn = _connect(path)
    conn.execute(
        "INSERT INTO learner "
        "(learner_id, created_at, last_seen) VALUES ('l1', 'created', 'seen')"
    )
    conn.execute(
        "INSERT INTO session "
        "(session_id, learner_id, started_at, ended_at, skill_id) "
        "VALUES ('s1', 'l1', 'started', NULL, 'skill')"
    )
    conn.execute(
        "INSERT INTO attempt "
        "(attempt_id, session_id, learner_id, skill_id, timestamp, "
        "evidence_json, question_id) "
        "VALUES ('a1', 's1', 'l1', 'skill', 'now', "
        "'{\"question_id\":\"2025_P1_Q1.1.1\"}', "
        "'2025_P1_Q1.1.2')"
    )
    conn.commit()
    conn.close()

    with pytest.raises(
        migrations.MigrationConflictError,
        match="conflicting question_id",
    ):
        migrations.apply_schema_migrations(path)


def test_retention_update_rejects_missing_decision(tmp_path):
    path = tmp_path / "missing_retention_decision.db"
    migrations.create_fresh_database(path)
    conn = _connect(path)
    try:
        with pytest.raises(
            RuntimeError,
            match="not uniquely persisted",
        ):
            retention_scheduler.log_retention_result(
                conn,
                "missing-d1",
                True,
                ["2025_P1_Q1.1.1"],
                {},
                {"passes": 1},
            )
        with pytest.raises(
            RuntimeError,
            match="not uniquely dismissed",
        ):
            retention_scheduler.dismiss_decision(
                conn, "missing-d1", "test"
            )
    finally:
        conn.close()


def test_plan_runner_outcomes_persist_and_return_results(tmp_path):
    path = tmp_path / "plan_outcomes.db"
    migrations.create_fresh_database(path)
    conn = _connect(path)
    conn.execute(
        "INSERT INTO mastery_policy "
        "(version, threshold_k, threshold_n, sittings_required, "
        "spacing_min_days, spacing_max_days, variant_required, "
        "retention_delay_days, retention_grace_days, "
        "retention_threshold_k, retention_threshold_n, created_at, notes) "
        "VALUES ('v1', 3, 4, 2, 14, 14, 1, 14, 7, 3, 4, 'now', NULL)"
    )
    conn.execute(
        "INSERT INTO mastery_decision "
        "(decision_id, learner_id, skill_id, policy_version, decided_at, "
        "tier_at_decision, evidence_json, retention_due_at, "
        "retention_status) "
        "VALUES ('d1', 'l1', 'skill', 'v1', 'now', 'N08', '{}', 'later', "
        "'pending')"
    )
    conn.commit()

    status = plan_runner.log_retention_result(
        conn, "d1", True, ["2025_P1_Q1.1.1"], {"passes": 1}
    )
    event_id = plan_runner.log_drill_outcome(
        conn, "l1", "s1", "skill", "action-1", True, True,
        misconception_id="mid", evidence_extra={"attempts": 3},
    )
    repeated_event_id = plan_runner.log_drill_outcome(
        conn, "l1", "s1", "skill", "action-1", True, True,
        misconception_id="mid", evidence_extra={"attempts": 3},
    )
    conn.close()

    assert status == "passed"
    assert event_id
    assert repeated_event_id == event_id
    conn = _connect(path)
    try:
        assert conn.execute(
            "SELECT retention_status FROM mastery_decision "
            "WHERE decision_id='d1'"
        ).fetchone()[0] == "passed"
        assert conn.execute(
            "SELECT event_id, event_type FROM learner_events "
            "WHERE event_id=?",
            (event_id,),
        ).fetchone()[0] == event_id
        assert conn.execute(
            "SELECT COUNT(*) FROM learner_events WHERE event_id=?",
            (event_id,),
        ).fetchone()[0] == 1
    finally:
        conn.close()


def test_core_store_migration_preserves_attempt_rows_and_adds_columns(tmp_path):
    path = tmp_path / "legacy_attempt_store.db"
    conn = _connect(path)
    conn.execute(
        "CREATE TABLE learner "
        "(learner_id TEXT PRIMARY KEY, created_at TEXT NOT NULL, "
        "last_seen TEXT NOT NULL)"
    )
    conn.execute(
        "CREATE TABLE session "
        "(session_id TEXT PRIMARY KEY, learner_id TEXT NOT NULL, "
        "started_at TEXT NOT NULL, ended_at TEXT, skill_id TEXT)"
    )
    conn.execute(
        "CREATE TABLE attempt "
        "(attempt_id TEXT PRIMARY KEY, session_id TEXT NOT NULL, "
        "learner_id TEXT NOT NULL, skill_id TEXT NOT NULL, "
        "timestamp TEXT NOT NULL, response TEXT, "
        "diagnosis_rule_id TEXT, misconception_id TEXT, hint_level TEXT, "
        "error_type TEXT, evidence_json TEXT)"
    )
    conn.execute(
        "INSERT INTO learner VALUES ('l1', 'created', 'seen')"
    )
    conn.execute(
        "INSERT INTO session VALUES "
        "('s1', 'l1', 'started', NULL, 'skill')"
    )
    conn.execute(
        "INSERT INTO attempt "
        "(attempt_id, session_id, learner_id, skill_id, timestamp, response, "
        "diagnosis_rule_id, misconception_id, hint_level, error_type, evidence_json) "
        "VALUES ('a1', 's1', 'l1', 'skill', 'now', 'answer', '', NULL, NULL, "
        "'none', '{\"raw\":{\"question_id\":\"2025_P1_Q1.1.1\"}}')"
    )
    conn.commit()
    conn.close()

    migrations.apply_schema_migrations(path)
    conn = _connect(path)
    try:
        assert conn.execute(
            "SELECT attempt_id, response FROM attempt"
        ).fetchall() == [("a1", "answer")]
        assert conn.execute(
            "SELECT question_id FROM attempt WHERE attempt_id='a1'"
        ).fetchone()[0] == "2025_P1_Q1.1.1"
        columns = {row[1] for row in conn.execute("PRAGMA table_info(attempt)")}
        assert {"evidence_json", "question_id"} <= columns
        assert conn.execute(
            "SELECT 1 FROM schema_migrations "
            "WHERE migration_id=?",
            (migrations.LEARNER_STORE_CORE_MIGRATION_ID,),
        ).fetchone()
        open_production_store(path).close()
    finally:
        conn.close()


def test_open_production_store_rejects_missing_core_table(tmp_path):
    path = tmp_path / "missing_core.db"
    migrations.create_fresh_database(path)
    store = open_store(path)
    store.close()
    conn = _connect(path)
    conn.execute("DROP TABLE attempt")
    conn.commit()
    conn.close()

    with pytest.raises(
        migrations.MigrationError,
        match="no matching attempt table",
    ):
        open_production_store(path)


def test_learner_event_write_failure_is_observable(tmp_path):
    path = tmp_path / "storage_failure.db"
    store = open_store(path)
    try:
        store.conn.execute(
            "CREATE TABLE learner_events "
            "(event_id TEXT PRIMARY KEY, learner_id TEXT, skill_id TEXT, "
            "question_id TEXT, event_type TEXT, timestamp TEXT, notes TEXT, "
            "session_id TEXT)"
        )
        store.conn.commit()
        store.conn.execute("DROP TABLE learner_events")
        store.conn.commit()
        with pytest.raises(
            LearnerStoreStorageError,
            match="Could not persist learner event",
        ):
            store.log_event(
                "learner-1",
                "skill-1",
                "question-1",
                "TEST_EVENT",
            )
    finally:
        store.close()


def test_cli_tutor_migration_first_startup_preserves_data_and_logs_event(
    tmp_path, monkeypatch,
):
    database_path = tmp_path / "data" / "learner_store" / "learners.db"
    migration = _run_migration_cli(
        tmp_path, "--database", database_path, "--create-database"
    )
    assert migration.returncode == 0, migration.stderr

    conn = _connect(database_path)
    try:
        tables = {
            row[0] for row in conn.execute(
                "SELECT name FROM sqlite_schema WHERE type='table'"
            )
        }
        assert {
            "learner_events", "mastery_policy", "mastery_decision",
            "schema_migrations",
        } <= tables
    finally:
        conn.close()

    initial_store = open_store(database_path)
    try:
        initial_store.load_learner("returning-learner")
        session_id = initial_store.start_session(
            "returning-learner", "algebra.quadratic.solve",
            session_id="existing-session",
        )
        attempt_id = initial_store.save_attempt(
            session_id=session_id,
            learner_id="returning-learner",
            skill_id="algebra.quadratic.solve",
            response="x = 2",
            diagnosis_rule_id="rule-1",
            misconception_id=None,
            hint_level=None,
            error_type="none",
            question_id="question-1",
        )
        learner_created_at = initial_store.conn.execute(
            "SELECT created_at FROM learner WHERE learner_id=?",
            ("returning-learner",),
        ).fetchone()[0]
        existing_attempt = tuple(initial_store.conn.execute(
            "SELECT attempt_id, session_id, learner_id, response, error_type "
            "FROM attempt WHERE attempt_id=?",
            (attempt_id,),
        ).fetchone())
    finally:
        initial_store.close()

    monkeypatch.setattr(cli_tutor, "ROOT", tmp_path)
    monkeypatch.setattr(cli_tutor, "show_banner", lambda *args: None)
    monkeypatch.setattr(cli_tutor, "warm_open", lambda *args: None)
    monkeypatch.setattr(
        cli_tutor, "_maybe_run_retention_check", lambda *args, **kwargs: None
    )
    opened_stores = []
    actual_open_store = cli_tutor.open_production_store

    def capture_open_store(path):
        store = actual_open_store(path)
        opened_stores.append(store)
        return store

    monkeypatch.setattr(cli_tutor, "open_production_store", capture_open_store)
    answers = iter(("returning-learner", "n"))
    monkeypatch.setattr(
        "builtins.input", lambda *args, **kwargs: next(answers)
    )

    def stop_at_topic_menu():
        raise SystemExit(0)

    monkeypatch.setattr(cli_tutor, "pick_problem", stop_at_topic_menu)
    with pytest.raises(SystemExit) as startup_exit:
        cli_tutor.main()
    assert startup_exit.value.code == 0
    assert len(opened_stores) == 1

    tutor_store = opened_stores[0]
    try:
        assert tutor_store.log_event(
            "returning-learner", "algebra.quadratic.solve", "question-2",
            "TEST_EVENT", "entrypoint integration",
        )
        event_rows = tutor_store.conn.execute(
            "SELECT event_type, notes FROM learner_events "
            "WHERE learner_id=?",
            ("returning-learner",),
        ).fetchall()
        assert [tuple(row) for row in event_rows] == [
            ("TEST_EVENT", "entrypoint integration")
        ]
        assert tutor_store.conn.execute(
            "SELECT created_at FROM learner WHERE learner_id=?",
            ("returning-learner",),
        ).fetchone()[0] == learner_created_at
        assert tuple(tutor_store.conn.execute(
            "SELECT attempt_id, session_id, learner_id, response, error_type "
            "FROM attempt WHERE attempt_id=?",
            (attempt_id,),
        ).fetchone()) == existing_attempt
    finally:
        tutor_store.close()


def test_cli_tutor_fails_clearly_without_migration_prerequisites(
    tmp_path, monkeypatch,
):
    database_path = tmp_path / "data" / "learner_store" / "learners.db"
    monkeypatch.setattr(cli_tutor, "ROOT", tmp_path)
    monkeypatch.setattr(
        "builtins.input",
        lambda *args, **kwargs: pytest.fail("prompted before schema check"),
    )

    with pytest.raises(
        migrations.MigrationError, match="schema is not initialized"
    ):
        cli_tutor.main()

    assert not database_path.exists()


def test_existing_database_upgrade_cli_preserves_learner_and_attempt_rows(
    tmp_path,
):
    path = tmp_path / "existing.db"
    conn = _connect(path)
    conn.executescript(
        """
        CREATE TABLE learner (
            learner_id TEXT PRIMARY KEY,
            created_at TEXT NOT NULL,
            last_seen TEXT NOT NULL
        );
        CREATE TABLE session (
            session_id TEXT PRIMARY KEY,
            learner_id TEXT NOT NULL,
            started_at TEXT NOT NULL,
            ended_at TEXT,
            skill_id TEXT
        );
        CREATE TABLE attempt (
            attempt_id TEXT PRIMARY KEY,
            session_id TEXT NOT NULL,
            learner_id TEXT NOT NULL,
            skill_id TEXT NOT NULL,
            timestamp TEXT NOT NULL,
            response TEXT,
            diagnosis_rule_id TEXT,
            misconception_id TEXT,
            hint_level TEXT,
            error_type TEXT,
            evidence_json TEXT,
            question_id TEXT
        );
        CREATE INDEX idx_attempt_learner_skill
            ON attempt(learner_id, skill_id, timestamp);
        CREATE TABLE mastery (
            learner_id TEXT NOT NULL,
            skill_id TEXT NOT NULL,
            mastery_state TEXT NOT NULL,
            sittings_passed INTEGER NOT NULL DEFAULT 0,
            last_sitting_at TEXT,
            updated_at TEXT NOT NULL,
            PRIMARY KEY (learner_id, skill_id)
        );
        CREATE INDEX idx_mastery_learner ON mastery(learner_id);
        """
    )
    conn.execute(
        "INSERT INTO learner VALUES ('l1', 'created', 'seen')"
    )
    conn.execute(
        "INSERT INTO session "
        "(session_id, learner_id, started_at, ended_at, skill_id) "
        "VALUES ('s1', 'l1', 'started', NULL, 'skill')"
    )
    conn.execute(
        "INSERT INTO attempt "
        "(attempt_id, session_id, learner_id, skill_id, timestamp, response, "
        "diagnosis_rule_id, misconception_id, hint_level, error_type, "
        "evidence_json, question_id) "
        "VALUES ('a1', 's1', 'l1', 'skill', 'now', 'answer', '', NULL, NULL, "
        "'none', NULL, NULL)"
    )
    conn.execute(migrations.LEARNER_EVENTS_V1_DDL)
    conn.execute(
        "INSERT INTO learner_events "
        "(event_id, learner_id, event_type, timestamp) "
        "VALUES ('e1', 'l1', 'BASELINE', 'time')"
    )
    conn.commit()
    conn.close()

    result = _run_migration_cli(
        tmp_path, "--database", path, "--install-mastery"
    )

    assert result.returncode == 0, result.stderr
    conn = _connect(path)
    try:
        assert conn.execute(
            "SELECT * FROM learner"
        ).fetchall() == [("l1", "created", "seen")]
        assert conn.execute(
            "SELECT * FROM attempt"
        ).fetchall() == [
            (
                "a1", "s1", "l1", "skill", "now", "answer", "",
                None, None, "none", None, None,
            )
        ]
        assert conn.execute(
            "SELECT event_id, learner_id FROM learner_events"
        ).fetchall() == [("e1", "l1")]
        assert conn.execute(
            "SELECT record_kind FROM schema_migrations "
            "WHERE migration_id='source.003.mastery_decision.v1'"
        ).fetchone()[0] == "applied"
    finally:
        conn.close()


def test_existing_database_without_registry_gets_registry_and_preserves_rows(
    tmp_path,
):
    path = tmp_path / "missing_registry.db"
    _create_event_baseline(path)

    migrations.apply_schema_migrations(path)

    conn = _connect(path)
    try:
        assert conn.execute(
            "SELECT event_id, learner_id FROM learner_events"
        ).fetchall() == [("evt-1", "learner-1")]
        assert conn.execute(
            "SELECT record_kind FROM schema_migrations "
            "WHERE migration_id='registry.v1'"
        ).fetchone()[0] == "applied"
    finally:
        conn.close()


def test_existing_registry_raise_ignore_trigger_is_rejected(tmp_path):
    path = tmp_path / "registry_trigger.db"
    migrations.create_fresh_database(path)
    conn = _connect(path)
    conn.execute(
        "CREATE TRIGGER ignore_migration_records "
        "BEFORE INSERT ON schema_migrations "
        "WHEN NEW.migration_id LIKE 'source.%' "
        "BEGIN SELECT RAISE(IGNORE); END"
    )
    conn.commit()
    conn.close()

    with pytest.raises(
        migrations.MigrationConflictError,
        match="unexpected triggers",
    ):
        migrations.apply_schema_migrations(path)


def test_registry_insert_suppressed_after_inspection_fails_closed(tmp_path):
    path = tmp_path / "registry_suppressed.db"
    migrations.create_fresh_database(path)
    _remove_event_migration_record(path)

    def install_suppressing_trigger(stage, conn):
        if stage == "after_registry_validation":
            conn.execute(
                "CREATE TRIGGER ignore_event_migration "
                "BEFORE INSERT ON schema_migrations "
                "WHEN NEW.migration_id = "
                "'source.001.learner_events.v2' "
                "BEGIN SELECT RAISE(IGNORE); END"
            )

    with pytest.raises(
        migrations.MigrationConflictError,
        match="affected 0 rows",
    ):
        migrations.apply_schema_migrations(
            path, fault_injector=install_suppressing_trigger
        )

    conn = _connect(path)
    try:
        assert conn.execute(
            "SELECT 1 FROM schema_migrations "
            "WHERE migration_id='source.001.learner_events.v2'"
        ).fetchone() is None
        assert conn.execute(
            "SELECT 1 FROM sqlite_schema "
            "WHERE type='trigger' AND name='ignore_event_migration'"
        ).fetchone() is None
    finally:
        conn.close()


def test_registry_record_altered_by_trigger_fails_closed(tmp_path):
    path = tmp_path / "registry_altered.db"
    migrations.create_fresh_database(path)
    _remove_event_migration_record(path)

    def install_altering_trigger(stage, conn):
        if stage == "after_registry_validation":
            conn.execute(
                "CREATE TRIGGER alter_event_migration "
                "AFTER INSERT ON schema_migrations "
                "WHEN NEW.migration_id = "
                "'source.001.learner_events.v2' "
                "BEGIN UPDATE schema_migrations SET checksum='altered' "
                "WHERE migration_id=NEW.migration_id; END"
            )

    with pytest.raises(
        migrations.MigrationConflictError,
        match="altered or is malformed",
    ):
        migrations.apply_schema_migrations(
            path, fault_injector=install_altering_trigger
        )

    assert _schema_migration_row(
        path, "source.001.learner_events.v2"
    ) is None


def test_applied_mastery_migrations_are_validated_when_tables_are_missing(
    tmp_path,
):
    path = tmp_path / "missing_mastery_tables.db"
    migrations.create_fresh_database(path)
    conn = _connect(path)
    conn.execute("DROP TABLE mastery_decision")
    conn.execute("DROP TABLE mastery_policy")
    conn.commit()
    conn.close()

    with pytest.raises(
        migrations.MigrationConflictError,
        match="mastery_policy.*no matching table",
    ):
        migrations.apply_schema_migrations(path)


def test_generated_column_cannot_satisfy_ordinary_column_contract(tmp_path):
    path = tmp_path / "generated_column.db"
    ddl = migrations.LEARNER_EVENTS_DDL.replace(
        "    notes TEXT,",
        "    notes TEXT GENERATED ALWAYS AS ('x') VIRTUAL,",
        1,
    )
    conn = _connect(path)
    conn.execute(ddl)
    conn.commit()
    conn.close()

    with pytest.raises(
        migrations.MigrationConflictError,
        match="notes conflicts",
    ):
        migrations.apply_schema_migrations(path)


@pytest.mark.parametrize(
    "index_ddl",
    (
        "CREATE UNIQUE INDEX idx_events_lane "
        "ON learner_events(lane_key, timestamp)",
        "CREATE INDEX idx_events_lane "
        "ON learner_events(lane_key, timestamp) "
        "WHERE lane_key IS NOT NULL",
    ),
)
def test_wrong_index_uniqueness_or_partial_definition_is_rejected(
    tmp_path, index_ddl,
):
    path = tmp_path / "wrong_index_options.db"
    conn = _connect(path)
    conn.execute(migrations.LEARNER_EVENTS_DDL)
    conn.execute(index_ddl)
    conn.commit()
    conn.close()

    with pytest.raises(
        migrations.MigrationConflictError,
        match="unapproved unique index|idx_events_lane has an incompatible definition",
    ):
        migrations.apply_schema_migrations(path)


@pytest.mark.parametrize(
    "ddl",
    (
        migrations.LEARNER_EVENTS_DDL.replace(
            "notes TEXT,", "notes TEXT DEFAULT '',", 1
        ),
        migrations.LEARNER_EVENTS_DDL.replace(
            "event_id TEXT PRIMARY KEY,", "event_id TEXT,", 1
        ),
    ),
)
def test_default_and_primary_key_mismatches_are_rejected(tmp_path, ddl):
    path = tmp_path / "column_contract.db"
    conn = _connect(path)
    conn.execute(ddl)
    conn.commit()
    conn.close()

    with pytest.raises(
        migrations.MigrationConflictError,
        match="conflicts with the approved column contract",
    ):
        migrations.apply_schema_migrations(path)


def test_mastery_foreign_key_action_mismatch_is_rejected(tmp_path):
    path = tmp_path / "wrong_foreign_key.db"
    decision_ddl = migrations.MASTERY_DECISION_DDL.replace(
        "REFERENCES mastery_policy(version)",
        "REFERENCES mastery_policy(version) ON DELETE CASCADE",
    )
    conn = _connect(path)
    conn.execute(migrations.MASTERY_POLICY_DDL)
    conn.execute(decision_ddl)
    conn.commit()
    conn.close()

    with pytest.raises(
        migrations.MigrationConflictError,
        match="incompatible table definition",
    ):
        migrations.apply_schema_migrations(path, install_mastery=True)


def test_unexpected_trigger_and_index_are_rejected(tmp_path):
    trigger_path = tmp_path / "unexpected_trigger.db"
    migrations.create_fresh_database(trigger_path)
    conn = _connect(trigger_path)
    conn.execute(
        "CREATE TRIGGER unexpected_event_trigger "
        "AFTER INSERT ON learner_events BEGIN SELECT 1; END"
    )
    conn.commit()
    conn.close()
    with pytest.raises(
        migrations.MigrationConflictError,
        match="unexpected triggers",
    ):
        migrations.apply_schema_migrations(trigger_path)

    index_path = tmp_path / "unexpected_index.db"
    migrations.create_fresh_database(index_path)
    conn = _connect(index_path)
    conn.execute(
        "CREATE INDEX unexpected_event_index ON learner_events(timestamp)"
    )
    conn.commit()
    conn.close()
    with pytest.raises(
        migrations.MigrationConflictError,
        match="unexpected indexes",
    ):
        migrations.apply_schema_migrations(index_path)


def test_central_migration_does_not_own_cohort_trigger_semantics(tmp_path):
    path = tmp_path / "cohort_trigger_owner.db"
    migrations.create_fresh_database(path)
    conn = _connect(path)
    try:
        conn.execute(
            "CREATE TRIGGER cohort_gen_learner_events_insert "
            "AFTER INSERT ON learner_events BEGIN SELECT 1; END"
        )
        conn.commit()
        malformed_sql = conn.execute(
            "SELECT sql FROM sqlite_schema WHERE type='trigger' "
            "AND name='cohort_gen_learner_events_insert'"
        ).fetchone()[0]
    finally:
        conn.close()

    migrations.apply_schema_migrations(path)

    conn = _connect(path)
    try:
        assert conn.execute(
            "SELECT sql FROM sqlite_schema WHERE type='trigger' "
            "AND name='cohort_gen_learner_events_insert'"
        ).fetchone()[0] == malformed_sql
    finally:
        conn.close()
    assert not hasattr(migrations, "LEARNER_EVENT_GENERATION_TRIGGER_SQL")


def test_post_commit_independent_verification_detects_schema_change(tmp_path):
    path = tmp_path / "post_commit_check.db"

    def alter_after_commit(stage, conn):
        if stage == "after_commit":
            conn.execute("DROP INDEX idx_events_lane")

    with pytest.raises(
        migrations.MigrationOutcomeUnknownError,
        match="Committed migration state failed validation",
    ):
        migrations.create_fresh_database(
            path, fault_injector=alter_after_commit
        )


def test_migration_cli_import_and_argument_handling(tmp_path):
    help_result = _run_migration_cli(tmp_path, "--help")
    assert help_result.returncode == 0
    assert "--database" in help_result.stdout

    missing_argument = _run_migration_cli(tmp_path)
    assert missing_argument.returncode == 2
    assert "--database" in missing_argument.stderr


def test_migrate_conversation_preserves_missing_database_behavior(
    tmp_path, capsys,
):
    path = tmp_path / "absent.db"

    assert migrate_conversation.main(path) == 1
    assert not path.exists()
    assert "not found" in capsys.readouterr().out


def test_migrate_conversation_preserves_missing_table_behavior(
    tmp_path, capsys,
):
    path = tmp_path / "without_events.db"
    conn = _connect(path)
    conn.execute(
        "CREATE TABLE learner (learner_id TEXT PRIMARY KEY)"
    )
    conn.execute("INSERT INTO learner VALUES ('l1')")
    conn.commit()
    conn.close()

    assert migrate_conversation.main(path) == 1
    assert "learner_events table not found" in capsys.readouterr().out
    conn = _connect(path)
    try:
        assert conn.execute(
            "SELECT learner_id FROM learner"
        ).fetchall() == [("l1",)]
        assert conn.execute(
            "SELECT 1 FROM sqlite_schema WHERE name='schema_migrations'"
        ).fetchone() is None
    finally:
        conn.close()


def test_migrate_conversation_upgrades_existing_events_without_losing_rows(
    tmp_path, capsys,
):
    path = tmp_path / "existing_events.db"
    _create_event_baseline(path)

    assert migrate_conversation.main(path) == 0
    capsys.readouterr()
    assert migrate_conversation.main(path) == 0

    conn = _connect(path)
    try:
        assert conn.execute(
            "SELECT event_id, learner_id, event_type FROM learner_events"
        ).fetchall() == [("evt-1", "learner-1", "BASELINE")]
        assert conn.execute(
            "SELECT record_kind FROM schema_migrations "
            "WHERE migration_id='source.001.learner_events.v2'"
        ).fetchone()[0] == "applied"
    finally:
        conn.close()


def test_migrate_conversation_cli_preserves_failure_exit_codes(tmp_path):
    missing_path = tmp_path / "missing.db"
    missing = _run_conversation_cli(
        tmp_path, "--database", missing_path
    )
    assert missing.returncode == 1
    assert "not found" in missing.stdout
    assert not missing_path.exists()

    no_events_path = tmp_path / "no_events.db"
    conn = _connect(no_events_path)
    conn.execute("CREATE TABLE learner (learner_id TEXT PRIMARY KEY)")
    conn.commit()
    conn.close()
    no_events = _run_conversation_cli(
        tmp_path, "--database", no_events_path
    )
    assert no_events.returncode == 1
    assert "learner_events table not found" in no_events.stdout
    conn = _connect(no_events_path)
    try:
        assert conn.execute(
            "SELECT 1 FROM sqlite_schema WHERE name='schema_migrations'"
        ).fetchone() is None
    finally:
        conn.close()


def test_migrate_conversation_cli_success_preserves_rows_and_is_idempotent(
    tmp_path,
):
    path = tmp_path / "conversation_cli.db"
    _create_event_baseline(path)

    first = _run_conversation_cli(tmp_path, "--database", path)
    second = _run_conversation_cli(tmp_path, "--database", path)

    assert first.returncode == 0, first.stderr
    assert "learner_events migration complete" in first.stdout
    assert second.returncode == 0, second.stderr
    conn = _connect(path)
    try:
        assert conn.execute(
            "SELECT event_id, learner_id, event_type, timestamp "
            "FROM learner_events"
        ).fetchall() == [
            ("evt-1", "learner-1", "BASELINE", "2026-01-01T00:00:00Z")
        ]
        assert conn.execute(
            "SELECT record_kind FROM schema_migrations "
            "WHERE migration_id='source.001.learner_events.v2'"
        ).fetchone()[0] == "applied"
    finally:
        conn.close()


def test_migrate_conversation_cli_requires_explicit_mastery_authorization(
    tmp_path,
):
    unauthorized_path = tmp_path / "conversation_no_mastery_opt_in.db"
    _create_event_baseline(unauthorized_path)
    conn = _connect(unauthorized_path)
    conn.execute(migrations.MASTERY_POLICY_DDL)
    conn.commit()
    conn.close()

    unauthorized = _run_conversation_cli(
        tmp_path, "--database", unauthorized_path
    )
    assert unauthorized.returncode == 0, unauthorized.stderr
    conn = _connect(unauthorized_path)
    try:
        assert conn.execute(
            "SELECT 1 FROM sqlite_schema WHERE name='mastery_policy'"
        ).fetchone() is not None
        assert conn.execute(
            "SELECT 1 FROM sqlite_schema WHERE name='mastery_decision'"
        ).fetchone() is None
        assert conn.execute(
            "SELECT 1 FROM schema_migrations "
            "WHERE migration_id IN ("
            "'source.002.mastery_policy.v1', "
            "'source.003.mastery_decision.v1')"
        ).fetchone() is None
    finally:
        conn.close()

    authorized_path = tmp_path / "conversation_mastery_opt_in.db"
    _create_event_baseline(authorized_path)
    conn = _connect(authorized_path)
    conn.execute(migrations.MASTERY_POLICY_DDL)
    conn.commit()
    conn.close()

    authorized = _run_conversation_cli(
        tmp_path,
        "--database", authorized_path,
        "--install-mastery",
    )
    assert authorized.returncode == 0, authorized.stderr
    conn = _connect(authorized_path)
    try:
        assert conn.execute(
            "SELECT type FROM sqlite_schema WHERE name='mastery_policy'"
        ).fetchone()[0] == "table"
        assert conn.execute(
            "SELECT type FROM sqlite_schema WHERE name='mastery_decision'"
        ).fetchone()[0] == "table"
        assert conn.execute(
            "SELECT record_kind FROM schema_migrations "
            "WHERE migration_id='source.003.mastery_decision.v1'"
        ).fetchone()[0] == "applied"
    finally:
        conn.close()


def test_failed_migration_preserves_existing_learner_attempt_and_event_data(
    tmp_path,
):
    path = tmp_path / "preserve_failure.db"
    conn = _connect(path)
    conn.execute(
        "CREATE TABLE learner (learner_id TEXT PRIMARY KEY)"
    )
    conn.execute(
        "CREATE TABLE attempt (attempt_id TEXT PRIMARY KEY, learner_id TEXT)"
    )
    conn.execute(migrations.LEARNER_EVENTS_V1_DDL)
    conn.execute("INSERT INTO learner VALUES ('l1')")
    conn.execute("INSERT INTO attempt VALUES ('a1', 'l1')")
    conn.execute(
        "INSERT INTO learner_events "
        "(event_id, learner_id, event_type, timestamp) "
        "VALUES ('e1', 'l1', 'BASELINE', 'time')"
    )
    conn.execute(
        "ALTER TABLE learner_events ADD COLUMN question_text INTEGER"
    )
    conn.commit()
    conn.close()

    with pytest.raises(
        migrations.MigrationConflictError,
        match="question_text conflicts",
    ):
        migrations.apply_schema_migrations(path)

    conn = _connect(path)
    try:
        assert conn.execute("SELECT * FROM learner").fetchall() == [("l1",)]
        assert conn.execute("SELECT * FROM attempt").fetchall() == [
            ("a1", "l1")
        ]
        assert conn.execute(
            "SELECT event_id, learner_id, event_type FROM learner_events"
        ).fetchall() == [("e1", "l1", "BASELINE")]
        assert conn.execute(
            "SELECT 1 FROM sqlite_schema WHERE name='schema_migrations'"
        ).fetchone() is None
    finally:
        conn.close()
