import json
import runpy
import sqlite3
import subprocess
import sys
from datetime import datetime, timezone
from pathlib import Path

import pytest

from scripts import (
    cleanup_garbage_learners,
    cohort_view,
    migrate_hierarchy,
    migrate_to_nodes,
)
from scripts import rebuild_all_nodes
from src.tutor import analyst, cohort_nodes
from src.tutor import cohort_rebuild_journal
from src.tutor.schema_migrations import (
    LEARNER_EVENT_INDEX_SQL,
    LEARNER_EVENTS_DDL,
    MASTERY_DECISION_DDL,
    MASTERY_DECISION_INDEX_SQL,
    MASTERY_POLICY_DDL,
    apply_schema_migrations,
    create_fresh_database,
)
from src.tutor.learner_store import open_store


def _now():
    return datetime.now(timezone.utc).isoformat()


def _database(
    path, *, include_mastery=False, initialize_cohort=True,
    reader_journal=True,
):
    # Exercise the same positive fresh-install provenance used by the
    # documented setup: central migrations first, then empty LearnerStore DDL.
    create_fresh_database(path)
    store = open_store(path)
    store.close()
    conn = sqlite3.connect(path)
    conn.row_factory = sqlite3.Row
    conn.executescript(
        """
        CREATE TABLE IF NOT EXISTS learner (
            learner_id TEXT PRIMARY KEY,
            created_at TEXT NOT NULL,
            last_seen TEXT NOT NULL
        );
        CREATE TABLE IF NOT EXISTS attempt (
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
        """
    )
    if not include_mastery:
        # Model a valid existing installation where the optional mastery
        # migrations were never selected; retain the fresh-install token.
        conn.execute(
            "DELETE FROM schema_migrations WHERE migration_id IN (?, ?)",
            (
                "source.002.mastery_policy.v1",
                "source.003.mastery_decision.v1",
            ),
        )
        conn.execute("DROP TABLE mastery_decision")
        conn.execute("DROP TABLE mastery_policy")
    conn.commit()
    if initialize_cohort:
        cohort_nodes.ensure_schema(conn, initialize_cohort=True)
    if include_mastery:
        # Fresh-install migrations provision the optional mastery schema, but
        # a valid decision must reference an actual policy row. Add test data
        # only after the empty-database initialization preflight has completed.
        conn.execute(
            "INSERT INTO mastery_policy "
            "(version, threshold_k, threshold_n, sittings_required, "
            "spacing_min_days, spacing_max_days, variant_required, "
            "retention_delay_days, retention_grace_days, "
            "retention_threshold_k, retention_threshold_n, created_at) "
            "VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)",
            (
                "policy-v1", 3, 4, 2, 1, 14, 1, 7, 7, 3, 5, _now(),
            ),
        )
        conn.commit()
    if initialize_cohort and reader_journal:
        conn.commit()
        database_uuid = cohort_rebuild_journal.provision_database_identity(conn)
        cohort_rebuild_journal.create_journal(
            Path(path).with_name("cohort-rebuild-journal.sqlite3"),
            database_uuid,
        )
    return conn


def _legacy_generation_database(path):
    """Create the exact pre-generation cohort contract on a temp database."""
    conn = _database(path, initialize_cohort=False)
    conn.executescript(
        """
        CREATE TABLE cohort_meta (
            node_id TEXT PRIMARY KEY, level TEXT NOT NULL, parent_id TEXT,
            name TEXT NOT NULL, created_at TEXT NOT NULL,
            FOREIGN KEY (parent_id) REFERENCES cohort_meta(node_id)
        );
        CREATE TABLE cohort_membership (
            learner_id TEXT NOT NULL, node_id TEXT NOT NULL,
            joined_at TEXT NOT NULL, left_at TEXT,
            PRIMARY KEY (learner_id, node_id, joined_at),
            FOREIGN KEY (node_id) REFERENCES cohort_meta(node_id)
        );
        CREATE INDEX idx_membership_learner
            ON cohort_membership(learner_id, left_at);
        CREATE INDEX idx_membership_node
            ON cohort_membership(node_id, left_at);
        CREATE TABLE cohort_node (
            node_id TEXT NOT NULL, data_version TEXT NOT NULL,
            learner_count INTEGER NOT NULL DEFAULT 0,
            active_count INTEGER NOT NULL DEFAULT 0,
            attempt_count INTEGER NOT NULL DEFAULT 0,
            pass_count INTEGER NOT NULL DEFAULT 0,
            state_distribution TEXT NOT NULL DEFAULT '{}',
            misconception_freq TEXT NOT NULL DEFAULT '{}',
            threshold_snapshot TEXT NOT NULL DEFAULT '{}',
            questions_asked INTEGER, answers_given INTEGER,
            answer_acceptance REAL, improvement_after REAL,
            computed_at TEXT NOT NULL, computed_from TEXT NOT NULL, notes TEXT,
            PRIMARY KEY (node_id, data_version),
            FOREIGN KEY (node_id) REFERENCES cohort_meta(node_id)
        );
        CREATE INDEX idx_node_latest
            ON cohort_node(node_id, computed_at DESC);
        CREATE INDEX idx_node_data_version ON cohort_node(data_version);
        INSERT INTO cohort_meta VALUES
            ('default_class', 'class', NULL, 'Default Class', '2026-01-01');
        INSERT INTO cohort_node
            (node_id, data_version, computed_at, computed_from)
        VALUES ('default_class', 'legacy', '2026-01-02', 'live');
        """
    )
    conn.commit()
    return conn


def _create_mastery_source(conn):
    conn.executescript(MASTERY_POLICY_DDL)
    conn.executescript(MASTERY_DECISION_DDL)
    conn.execute(
        "INSERT INTO mastery_policy "
        "(version, threshold_k, threshold_n, sittings_required, "
        "spacing_min_days, spacing_max_days, variant_required, "
        "retention_delay_days, retention_grace_days, retention_threshold_k, "
        "retention_threshold_n, created_at) "
        "VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)",
        (
            "policy-v1", 3, 4, 2, 1, 14, 1, 7, 7, 3, 5, _now(),
        ),
    )
    for index_sql in MASTERY_DECISION_INDEX_SQL.values():
        conn.execute(index_sql)


def _insert_mastery_decision(
    conn, decision_id, learner_id, *, retention_status="pending"
):
    conn.execute(
        "INSERT INTO mastery_decision "
        "(decision_id, learner_id, skill_id, policy_version, decided_at, "
        "tier_at_decision, retention_due_at, retention_status) "
        "VALUES (?, ?, ?, ?, ?, ?, ?, ?)",
        (
            decision_id, learner_id, "algebra.test", "policy-v1", _now(),
            "test", _now(), retention_status,
        ),
    )


def _create_root_class(conn, node_id="default_class"):
    cohort_nodes.create_node(
        node_id, "class", "Default Class", conn=conn,
        allow_legacy_root=True,
    )


def _provision_test_journal(conn, database_path, *, create=True):
    """Provision reader identity/journal only for a disposable test database."""
    conn.commit()
    try:
        database_uuid = cohort_rebuild_journal.read_database_identity(conn)
    except cohort_rebuild_journal.DatabaseIdentityError:
        database_uuid = cohort_rebuild_journal.provision_database_identity(conn)
    journal_path = Path(database_path).with_name(
        "cohort-rebuild-journal.sqlite3"
    )
    if create and not journal_path.exists():
        cohort_rebuild_journal.create_journal(journal_path, database_uuid)
    return database_uuid, journal_path


def _insert_attempt(
    conn, learner_id, attempt_id, error_type="wrong", misconception_id=None
):
    conn.execute(
        "INSERT INTO attempt "
        "(attempt_id, session_id, learner_id, skill_id, timestamp, "
        "misconception_id, error_type) VALUES (?, ?, ?, ?, ?, ?, ?)",
        (
            attempt_id, f"session_{learner_id}", learner_id,
            "algebra.test.skill", _now(), misconception_id, error_type,
        ),
    )


def _drop_source_generation_triggers(conn):
    names = [
        row[0] for row in conn.execute(
            "SELECT name FROM sqlite_schema WHERE type='trigger' "
            "AND lower(name) LIKE 'cohort_gen_%'"
        )
    ]
    for name in names:
        escaped = name.replace('"', '""')
        conn.execute(f'DROP TRIGGER "{escaped}"')


def test_membership_migration_uses_union_and_is_idempotent(tmp_path, capsys):
    conn = _database(tmp_path / "members.db")
    try:
        now = _now()
        conn.executemany(
            "INSERT INTO learner VALUES (?, ?, ?)",
            [("learner_only", now, now), ("shared", now, now)],
        )
        _insert_attempt(conn, "shared", "attempt_shared")
        _insert_attempt(conn, "attempt_only", "attempt_only")
        conn.execute(
            "INSERT INTO cohort_membership VALUES (?, ?, ?, NULL)",
            ("membership_only", "default_class", _now()),
        )
        conn.commit()

        migrate_to_nodes.migrate(conn)
        assert cohort_nodes.list_members("default_class", conn) == [
            "attempt_only", "learner_only", "membership_only", "shared",
        ]
        output = capsys.readouterr().out
        assert "attempt_only" in output
        assert "membership_only" in output

        source_before = (
            conn.execute("SELECT COUNT(*) FROM learner").fetchone()[0],
            conn.execute("SELECT COUNT(*) FROM attempt").fetchone()[0],
        )
        migrate_to_nodes.migrate(conn)
        assert cohort_nodes.list_members("default_class", conn) == [
            "attempt_only", "learner_only", "membership_only", "shared",
        ]
        assert conn.execute(
            "SELECT COUNT(*) FROM cohort_membership "
            "WHERE node_id = 'default_class' AND left_at IS NULL"
        ).fetchone()[0] == 4
        assert source_before == (
            conn.execute("SELECT COUNT(*) FROM learner").fetchone()[0],
            conn.execute("SELECT COUNT(*) FROM attempt").fetchone()[0],
        )
    finally:
        conn.close()


def test_membership_migration_rejects_existing_duplicate_active_members(tmp_path):
    conn = _database(tmp_path / "duplicate_members.db")
    try:
        _create_root_class(conn)
        conn.execute(
            "INSERT INTO cohort_membership VALUES (?, ?, ?, NULL)",
            ("duplicate", "default_class", "2026-01-01T00:00:00+00:00"),
        )
        conn.execute(
            "INSERT INTO cohort_membership VALUES (?, ?, ?, NULL)",
            ("duplicate", "default_class", "2026-01-02T00:00:00+00:00"),
        )
        conn.commit()

        with pytest.raises(RuntimeError, match="Duplicate active memberships"):
            migrate_to_nodes.migrate(conn)
        assert conn.execute(
            "SELECT COUNT(*) FROM cohort_membership "
            "WHERE learner_id = 'duplicate' AND left_at IS NULL"
        ).fetchone()[0] == 2
    finally:
        conn.close()


def test_hierarchy_migration_repairs_only_documented_null_parent(tmp_path):
    conn = _database(tmp_path / "hierarchy.db")
    try:
        _create_root_class(conn)
        migrate_hierarchy.migrate_hierarchy(conn)
        node = conn.execute(
            "SELECT level, parent_id, name FROM cohort_meta "
            "WHERE node_id = 'default_class'"
        ).fetchone()
        assert tuple(node) == ("class", "default_school", "Default Class")
        assert all(
            cohort_nodes.get_node(node_id, conn=conn)["freshness_status"] == "fresh"
            for node_id in (
                "default_class", "default_school", "default_district",
                "default_province", "national",
            )
        )
        snapshots_before = conn.execute(
            "SELECT COUNT(*) FROM cohort_node"
        ).fetchone()[0]
        migrate_hierarchy.migrate_hierarchy(conn)
        assert conn.execute(
            "SELECT COUNT(*) FROM cohort_node"
        ).fetchone()[0] == snapshots_before
    finally:
        conn.close()


@pytest.mark.parametrize(
    ("level", "parent_id", "name"),
    [
        ("class", None, "Unexpected Name"),
        ("school", None, "Default Class"),
        ("class", "unexpected_school", "Default Class"),
    ],
)
def test_hierarchy_conflict_rolls_back_new_nodes(
    tmp_path, level, parent_id, name
):
    conn = _database(tmp_path / f"hierarchy_conflict_{level}_{name.replace(' ', '_')}.db")
    try:
        conn.execute(
            "INSERT INTO cohort_meta VALUES (?, ?, ?, ?, ?)",
            ("default_class", level, parent_id, name, _now()),
        )
        conn.commit()

        with pytest.raises(ValueError, match="metadata conflict"):
            migrate_hierarchy.migrate_hierarchy(conn)
        assert [row[0] for row in conn.execute(
            "SELECT node_id FROM cohort_meta ORDER BY node_id"
        )] == ["default_class"]
        assert conn.execute(
            "SELECT name FROM cohort_meta WHERE node_id = 'default_class'"
        ).fetchone()[0] == name
    finally:
        conn.close()


def test_hierarchy_rebuild_failure_rolls_back_hierarchy_and_snapshots(
    tmp_path, monkeypatch
):
    conn = _database(tmp_path / "hierarchy_failure.db")
    try:
        _create_root_class(conn)

        def fail_rebuild(*args, **kwargs):
            raise RuntimeError("injected rebuild failure")

        monkeypatch.setattr(migrate_hierarchy, "rebuild_cascade", fail_rebuild)
        with pytest.raises(RuntimeError, match="injected"):
            migrate_hierarchy.migrate_hierarchy(conn)
        assert [row[0] for row in conn.execute(
            "SELECT node_id FROM cohort_meta ORDER BY node_id"
        )] == ["default_class"]
        assert conn.execute(
            "SELECT parent_id FROM cohort_meta WHERE node_id = 'default_class'"
        ).fetchone()[0] is None
        assert conn.execute("SELECT COUNT(*) FROM cohort_node").fetchone()[0] == 0
    finally:
        conn.close()


def test_batched_aggregation_matches_raw_counts_below_sqlite_limit(tmp_path):
    conn = _database(tmp_path / "batched.db")
    try:
        _create_root_class(conn)
        conn.execute("BEGIN IMMEDIATE")
        for index in range(43):
            learner_id = f"learner_{index:03d}"
            cohort_nodes.add_member(
                learner_id, "default_class", conn=conn, commit=False
            )
            _insert_attempt(
                conn, learner_id, f"attempt_{index:03d}",
                "none" if index % 3 == 0 else "wrong",
                None if index % 3 == 0 else "M_TEST_SHARED",
            )
        for extra in range(9):
            _insert_attempt(
                conn, "learner_000", f"extra_pass_{extra:02d}", "none"
            )
        conn.commit()

        conn.setlimit(sqlite3.SQLITE_LIMIT_VARIABLE_NUMBER, 12)
        cohort_nodes.rebuild_class_node("default_class", conn=conn)
        node = cohort_nodes.get_node("default_class", conn=conn)
        raw_attempts, raw_passes = conn.execute(
            "SELECT COUNT(*), SUM(CASE WHEN error_type = 'none' THEN 1 ELSE 0 END) "
            "FROM attempt"
        ).fetchone()
        assert node["learner_count"] == 43
        assert node["active_count"] == 43
        assert node["attempt_count"] == raw_attempts == 52
        assert node["pass_count"] == raw_passes == 24
        assert node["pass_count"] / node["attempt_count"] == raw_passes / raw_attempts
        assert node["source_missing"] == ["mastery_decision"]
        assert node["misconception_freq"]["M_TEST_SHARED"] == {
            "learners": 28, "errors": 28,
        }
        assert sum(node["state_distribution"].values()) == 43
        assert node["freshness_status"] == "fresh"
    finally:
        conn.close()


def test_freshness_changes_on_evidence_and_membership_updates(tmp_path):
    conn = _database(tmp_path / "freshness.db", include_mastery=True)
    try:
        _create_root_class(conn)
        now = _now()
        conn.execute("INSERT INTO learner VALUES (?, ?, ?)", ("learner", now, now))
        cohort_nodes.add_member("learner", "default_class", conn=conn)
        _insert_attempt(conn, "learner", "attempt")
        conn.commit()

        _, version = cohort_nodes.rebuild_class_node("default_class", conn=conn)
        assert cohort_nodes.get_node(
            "default_class", version, conn=conn
        )["freshness_status"] == "fresh"
        assert cohort_nodes.get_node(
            "default_class", version, conn=conn
        )["source_missing"] == []

        conn.execute(
            "INSERT INTO learner_events "
            "(event_id, learner_id, event_type, timestamp) "
            "VALUES (?, ?, ?, ?)",
            ("event", "learner", "DRILL_OUTCOME", _now()),
        )
        conn.commit()
        assert cohort_nodes.get_node(
            "default_class", version, conn=conn
        )["freshness_status"] == "stale"

        _, new_version = cohort_nodes.rebuild_class_node(
            "default_class", conn=conn
        )
        assert cohort_nodes.get_node(
            "default_class", new_version, conn=conn
        )["freshness_status"] == "fresh"

        generation = conn.execute(
            "SELECT generation FROM cohort_source_state WHERE singleton_id = 1"
        ).fetchone()[0]
        _insert_mastery_decision(conn, "decision", "learner")
        conn.commit()
        assert conn.execute(
            "SELECT generation FROM cohort_source_state WHERE singleton_id = 1"
        ).fetchone()[0] == generation + 1
        assert cohort_nodes.get_node(
            "default_class", new_version, conn=conn
        )["freshness_status"] == "stale"
    finally:
        conn.close()


def test_source_table_added_after_schema_setup_is_not_silently_current(tmp_path):
    conn = _database(tmp_path / "late_source.db")
    try:
        _create_root_class(conn)
        now = _now()
        conn.execute("INSERT INTO learner VALUES (?, ?, ?)", ("learner", now, now))
        cohort_nodes.add_member("learner", "default_class", conn=conn)
        _insert_attempt(conn, "learner", "attempt")
        conn.commit()
        _, old_version = cohort_nodes.rebuild_class_node(
            "default_class", conn=conn
        )
        assert cohort_nodes.get_node(
            "default_class", old_version, conn=conn
        )["freshness_status"] == "fresh"

        _create_mastery_source(conn)
        _insert_mastery_decision(conn, "decision", "learner")
        conn.commit()

        before_rebuild = cohort_nodes.get_node(
            "default_class", old_version, conn=conn
        )
        assert before_rebuild["freshness_status"] == "fresh"
        assert before_rebuild["mastery_metric_status"] == "unavailable"
        assert "mastery_decision" in before_rebuild["source_tracking_gaps"]

        old_generation = cohort_nodes.current_source_generation(conn)
        _, new_version = cohort_nodes.rebuild_class_node(
            "default_class", conn=conn
        )
        snapshot = cohort_nodes.get_node(
            "default_class", new_version, conn=conn
        )
        assert snapshot["freshness_status"] == "fresh"
        assert snapshot["source_missing"] == ["mastery_decision"]
        assert snapshot["source_tracking_gaps"]["mastery_decision"]
        assert snapshot["mastery_metric_status"] == "unavailable"
        assert snapshot["source_generation"] == old_generation

        generation = cohort_nodes.current_source_generation(conn)
        _insert_mastery_decision(conn, "decision_2", "learner")
        conn.commit()
        assert cohort_nodes.current_source_generation(conn) == generation
        assert cohort_nodes.get_node(
            "default_class", new_version, conn=conn
        )["mastery_metric_status"] == "unavailable"
    finally:
        conn.close()


def _trigger_test_snapshot(conn):
    _create_root_class(conn)
    return cohort_nodes.rebuild_class_node("default_class", conn=conn)[1]


def test_missing_mandatory_source_table_is_reported_and_never_fresh(tmp_path):
    conn = _database(tmp_path / "missing_mandatory_source.db")
    try:
        version = _trigger_test_snapshot(conn)
        generation = cohort_nodes.current_source_generation(conn)

        conn.execute("DROP TABLE attempt")
        conn.commit()

        node = cohort_nodes.get_node("default_class", version, conn=conn)
        assert node["freshness_status"] == "stale"
        assert "attempt" in node["source_tracking_gaps"]
        assert any(
            "missing mandatory source table attempt" in message
            for message in node["source_tracking_gaps"]["attempt"]
        )
        assert cohort_nodes.current_source_generation(conn) == generation
        assert conn.execute(
            "SELECT 1 FROM sqlite_schema "
            "WHERE type='table' AND name='attempt'"
        ).fetchone() is None
    finally:
        conn.close()


def test_malformed_mandatory_source_schema_fails_closed_without_repair(
    tmp_path,
):
    conn = _database(tmp_path / "malformed_mandatory_source.db")
    try:
        version = _trigger_test_snapshot(conn)
        generation = cohort_nodes.current_source_generation(conn)
        conn.execute("DROP TABLE attempt")
        conn.execute(
            "CREATE TABLE attempt ("
            "attempt_id TEXT PRIMARY KEY, learner_id TEXT, "
            "error_type TEXT, misconception_id TEXT)"
        )
        conn.commit()

        node = cohort_nodes.get_node("default_class", version, conn=conn)
        assert node["freshness_status"] == "stale"
        assert any(
            "columns do not match the ordered contract" in message
            for message in node["source_tracking_gaps"]["attempt"]
        )
        assert cohort_nodes.current_source_generation(conn) == generation
        assert conn.execute(
            "SELECT 1 FROM sqlite_schema "
            "WHERE type='trigger' AND name='cohort_gen_attempt_insert'"
        ).fetchone() is None
        assert {
            row[1] for row in conn.execute("PRAGMA table_info(attempt)")
        } == {"attempt_id", "learner_id", "error_type", "misconception_id"}
    finally:
        conn.close()


@pytest.mark.parametrize(
    "missing_tables",
    [
        ("cohort_membership",),
        ("cohort_source_state",),
        ("cohort_membership", "cohort_source_state"),
    ],
)
def test_rebuild_does_not_recreate_missing_membership_or_generation_state(
    tmp_path, missing_tables,
):
    conn = _database(tmp_path / ("missing_" + "_".join(missing_tables) + ".db"))
    try:
        _create_root_class(conn)
        now = _now()
        conn.execute("INSERT INTO learner VALUES (?, ?, ?)", ("learner", now, now))
        cohort_nodes.add_member("learner", "default_class", conn=conn)
        _insert_attempt(conn, "learner", "attempt")
        conn.commit()
        _, version = cohort_nodes.rebuild_class_node("default_class", conn=conn)
        before_count = conn.execute(
            "SELECT COUNT(*) FROM cohort_node WHERE node_id = 'default_class'"
        ).fetchone()[0]

        for table in missing_tables:
            conn.execute(f'DROP TABLE "{table}"')
        conn.commit()

        with pytest.raises(cohort_nodes.CohortSourceIntegrityError) as error:
            cohort_nodes.rebuild_class_node("default_class", conn=conn)
        for table in missing_tables:
            assert table in str(error.value)
            assert conn.execute(
                "SELECT 1 FROM sqlite_schema WHERE type='table' AND lower(name)=?",
                (table.casefold(),),
            ).fetchone() is None
        assert conn.execute(
            "SELECT COUNT(*) FROM cohort_node WHERE node_id = 'default_class'"
        ).fetchone()[0] == before_count
        assert conn.execute(
            "SELECT COUNT(*) FROM learner WHERE learner_id='learner'"
        ).fetchone()[0] == 1
        assert conn.execute(
            "SELECT COUNT(*) FROM attempt WHERE attempt_id='attempt'"
        ).fetchone()[0] == 1
        if "cohort_membership" not in missing_tables:
            assert cohort_nodes.get_node(
                "default_class", version, conn=conn
            )["freshness_status"] != "fresh"
    finally:
        conn.close()


@pytest.mark.parametrize(
    "missing_tables",
    [
        ("cohort_membership",),
        ("cohort_source_state",),
        ("cohort_membership", "cohort_source_state"),
    ],
)
def test_schema_provisioning_does_not_repair_initialized_evidence(
    tmp_path, missing_tables,
):
    conn = _database(tmp_path / ("provision_" + "_".join(missing_tables) + ".db"))
    try:
        for table in missing_tables:
            conn.execute(f'DROP TABLE "{table}"')
        conn.commit()
        before_migrations = conn.execute(
            "SELECT COUNT(*) FROM cohort_schema_migration"
        ).fetchone()[0]

        with pytest.raises(cohort_nodes.CohortSourceIntegrityError):
            cohort_nodes.ensure_schema(conn)

        for table in missing_tables:
            assert conn.execute(
                "SELECT 1 FROM sqlite_schema WHERE type='table' AND lower(name)=?",
                (table.casefold(),),
            ).fetchone() is None
        assert conn.execute(
            "SELECT COUNT(*) FROM cohort_schema_migration"
        ).fetchone()[0] == before_migrations
    finally:
        conn.close()


def test_source_state_check_constraint_is_part_of_mandatory_contract(tmp_path):
    conn = _database(tmp_path / "bad_source_state_contract.db")
    try:
        version = _trigger_test_snapshot(conn)
        generation = cohort_nodes.current_source_generation(conn)
        conn.execute("DROP TABLE cohort_source_state")
        conn.execute(
            "CREATE TABLE cohort_source_state ("
            "singleton_id INTEGER PRIMARY KEY, generation INTEGER NOT NULL)"
        )
        conn.execute(
            "INSERT INTO cohort_source_state VALUES (1, ?)",
            (generation,),
        )
        conn.commit()

        node = cohort_nodes.get_node("default_class", version, conn=conn)
        assert node["freshness_status"] == "stale"
        assert any(
            "singleton/check contract" in issue
            for issue in node["source_tracking_gaps"]["cohort_source_state"]
        )
        with pytest.raises(cohort_nodes.CohortSourceIntegrityError):
            cohort_nodes.rebuild_class_node("default_class", conn=conn)
    finally:
        conn.close()


def test_required_attempt_index_and_primary_key_order_are_validated(tmp_path):
    conn = _database(tmp_path / "attempt_contract.db")
    try:
        version = _trigger_test_snapshot(conn)
        conn.execute("DROP INDEX idx_attempt_learner_skill")
        conn.commit()
        node = cohort_nodes.get_node("default_class", version, conn=conn)
        assert any(
            "missing required index idx_attempt_learner_skill" in issue
            for issue in node["source_tracking_gaps"]["attempt"]
        )
        assert conn.execute(
            "SELECT 1 FROM sqlite_schema WHERE type='index' "
            "AND name='idx_attempt_learner_skill'"
        ).fetchone() is None
        with pytest.raises(cohort_nodes.CohortSourceIntegrityError):
            cohort_nodes.ensure_schema(conn)
        assert conn.execute(
            "SELECT 1 FROM sqlite_schema WHERE type='index' "
            "AND name='idx_attempt_learner_skill'"
        ).fetchone() is None

        conn.execute("DROP TABLE attempt")
        conn.execute(
            "CREATE TABLE attempt ("
            "attempt_id TEXT PRIMARY KEY DESC, session_id TEXT NOT NULL, "
            "learner_id TEXT NOT NULL, skill_id TEXT NOT NULL, "
            "timestamp TEXT NOT NULL, response TEXT, diagnosis_rule_id TEXT, "
            "misconception_id TEXT, hint_level TEXT, error_type TEXT, "
            "evidence_json TEXT, question_id TEXT)"
        )
        conn.execute(
            "CREATE INDEX idx_attempt_learner_skill "
            "ON attempt (learner_id, skill_id, timestamp)"
        )
        conn.commit()
        node = cohort_nodes.get_node("default_class", version, conn=conn)
        assert node["freshness_status"] == "stale"
        assert any(
            "primary-key index is incompatible" in issue
            for issue in node["source_tracking_gaps"]["attempt"]
        )
    finally:
        conn.close()


def test_case_variant_learner_table_uses_same_trigger_contract(tmp_path):
    conn = _database(tmp_path / "case_variant_source.db")
    try:
        version = _trigger_test_snapshot(conn)
        conn.execute("ALTER TABLE learner RENAME TO learner_case_tmp")
        conn.execute("ALTER TABLE learner_case_tmp RENAME TO LEARNER")
        for operation in ("insert", "delete", "update"):
            conn.execute(f"DROP TRIGGER cohort_gen_learner_{operation}")
        conn.commit()
        node = cohort_nodes.get_node("default_class", version, conn=conn)
        assert node["freshness_status"] == "stale"
        assert "missing expected trigger cohort_gen_learner_insert" in (
            node["source_tracking_gaps"]["learner"]
        )
        with pytest.warns(RuntimeWarning, match="cohort_gen_learner_insert"):
            cohort_nodes._ensure_source_generation_triggers(conn)
        assert cohort_nodes._source_generation_trigger_gaps(conn) == {}
        _, version = cohort_nodes.rebuild_class_node(
            "default_class", conn=conn
        )
        assert cohort_nodes.get_node(
            "default_class", version, conn=conn
        )["freshness_status"] == "fresh"

        conn.execute("DROP TRIGGER cohort_gen_learner_insert")
        conn.commit()
        node = cohort_nodes.get_node("default_class", version, conn=conn)
        assert node["freshness_status"] == "stale"
        assert "missing expected trigger cohort_gen_learner_insert" in (
            node["source_tracking_gaps"]["learner"]
        )
        with pytest.warns(RuntimeWarning, match="cohort_gen_learner_insert"):
            cohort_nodes._ensure_source_generation_triggers(conn)
        before = cohort_nodes.current_source_generation(conn)
        conn.execute(
            "INSERT INTO LEARNER VALUES (?, ?, ?)",
            ("case-variant", _now(), _now()),
        )
        conn.commit()
        assert cohort_nodes.current_source_generation(conn) == before + 1

        conn.execute("DROP TRIGGER cohort_gen_learner_update")
        conn.execute(
            "CREATE TRIGGER cohort_gen_learner_update "
            "AFTER UPDATE OF learner_id ON LEARNER "
            "BEGIN UPDATE cohort_source_state SET generation = generation "
            "WHERE singleton_id = 1; END"
        )
        conn.commit()
        node = cohort_nodes.get_node("default_class", version, conn=conn)
        assert node["freshness_status"] == "stale"
        assert (
            "altered or misattached expected trigger "
            "cohort_gen_learner_update"
            in node["source_tracking_gaps"]["learner"]
        )
        with pytest.raises(cohort_nodes.CohortTriggerIntegrityError):
            cohort_nodes._ensure_source_generation_triggers(conn)
    finally:
        conn.close()


def test_mastery_removal_preserves_general_freshness_but_invalidates_metrics(
    tmp_path,
):
    conn = _database(tmp_path / "removed_mastery.db", include_mastery=True)
    try:
        _create_root_class(conn)
        now = _now()
        conn.execute("INSERT INTO learner VALUES (?, ?, ?)", ("learner", now, now))
        cohort_nodes.add_member("learner", "default_class", conn=conn)
        _insert_attempt(conn, "learner", "attempt", error_type="none")
        _insert_mastery_decision(conn, "decision", "learner")
        conn.commit()
        _, version = cohort_nodes.rebuild_class_node("default_class", conn=conn)
        before = cohort_nodes.get_node("default_class", version, conn=conn)
        assert before["mastery_metric_status"] == "available"
        assert before["classification_status"] == "available"
        assert before["snapshot_source_coverage_status"] == "complete"

        conn.execute("DROP TABLE mastery_decision")
        conn.commit()
        after = cohort_nodes.get_node("default_class", version, conn=conn)
        assert after["freshness_status"] == "fresh"
        assert after["source_missing"] == ["mastery_decision"]
        assert after["snapshot_source_missing"] == []
        assert after["snapshot_source_coverage_status"] == "complete"
        assert after["source_coverage_status"] == "incomplete"
        assert after["current_source_availability"]["mastery_decision"][
            "status"
        ] == "unavailable"
        assert after["mastery_metric_status"] == "unavailable"
        assert after["mastery_freshness_status"] == "unavailable"
        assert after["classification_status"] == "unavailable"
        assert after["state_distribution"] == {
            "unclassified": 1, "inactive": 0,
        }
        assert after["attempt_count"] == 1
        assert after["pass_count"] == 1
    finally:
        conn.close()


def test_malformed_optional_mastery_invalidates_only_mastery_metrics(tmp_path):
    conn = _database(tmp_path / "malformed_after_snapshot.db", include_mastery=True)
    try:
        _create_root_class(conn)
        now = _now()
        conn.execute("INSERT INTO learner VALUES (?, ?, ?)", ("learner", now, now))
        cohort_nodes.add_member("learner", "default_class", conn=conn)
        _insert_attempt(conn, "learner", "attempt", error_type="none")
        _insert_mastery_decision(conn, "decision", "learner")
        conn.commit()
        _, version = cohort_nodes.rebuild_class_node("default_class", conn=conn)

        conn.execute("DROP TABLE mastery_decision")
        conn.execute(
            "CREATE TABLE mastery_decision ("
            "decision_id TEXT PRIMARY KEY, learner_id TEXT NOT NULL)"
        )
        conn.commit()
        after = cohort_nodes.get_node("default_class", version, conn=conn)
        assert after["freshness_status"] == "fresh"
        assert after["current_source_availability"]["mastery_decision"][
            "status"
        ] == "unavailable"
        assert after["current_source_availability"]["mastery_decision"][
            "issues"
        ]
        assert after["mastery_metric_status"] == "unavailable"
        assert after["state_distribution"]["unclassified"] == 1
        assert after["state_distribution"].get("stable", 0) == 0
    finally:
        conn.close()


def test_unreadable_optional_mastery_invalidates_only_mastery_classification(
    tmp_path,
):
    conn = _database(
        tmp_path / "unreadable_optional_mastery.db", include_mastery=True
    )
    try:
        _create_root_class(conn)
        now = _now()
        conn.execute("INSERT INTO learner VALUES (?, ?, ?)", ("learner", now, now))
        cohort_nodes.add_member("learner", "default_class", conn=conn)
        _insert_attempt(conn, "learner", "attempt", error_type="none")
        _insert_mastery_decision(
            conn, "decision", "learner", retention_status="passed"
        )
        conn.commit()
        _, version = cohort_nodes.rebuild_class_node("default_class", conn=conn)

        def deny_mastery_read(action, arg1, _arg2, _database, _trigger):
            if action == sqlite3.SQLITE_READ and str(arg1).casefold() == "mastery_decision":
                return sqlite3.SQLITE_DENY
            return sqlite3.SQLITE_OK

        conn.set_authorizer(deny_mastery_read)
        node = cohort_nodes.get_node("default_class", version, conn=conn)
        assert node["freshness_status"] == "fresh"
        assert node["attempt_count"] == 1
        assert node["current_source_availability"]["mastery_decision"][
            "status"
        ] == "unavailable"
        assert node["mastery_metric_status"] == "unavailable"
        assert node["classification_status"] == "unavailable"
        conn.set_authorizer(None)
    finally:
        conn.close()


def test_optional_mastery_source_keeps_general_snapshot_fresh_and_metric_unknown(
    tmp_path, monkeypatch,
):
    conn = _database(tmp_path / "optional_mastery_source.db")
    try:
        _create_root_class(conn)
        now = _now()
        conn.execute(
            "INSERT INTO learner VALUES (?, ?, ?)",
            ("learner", now, now),
        )
        cohort_nodes.add_member("learner", "default_class", conn=conn)
        _insert_attempt(conn, "learner", "attempt", error_type="none")
        conn.commit()

        summaries = []
        original_summarize = cohort_view.summarize_learner

        def capture_summary(learner_id, attempts, events, decisions):
            summary = original_summarize(
                learner_id, attempts, events, decisions
            )
            summaries.append((decisions, summary))
            return summary

        monkeypatch.setattr(cohort_view, "summarize_learner", capture_summary)
        _, version = cohort_nodes.rebuild_class_node(
            "default_class", conn=conn
        )

        node = cohort_nodes.get_node("default_class", version, conn=conn)
        assert node["freshness_status"] == "fresh"
        assert node["attempt_count"] == 1
        assert node["pass_count"] == 1
        assert node["source_missing"] == ["mastery_decision"]
        assert node["source_coverage_status"] == "incomplete"
        assert len(summaries) == 1
        assert summaries[0][0] is None
        assert summaries[0][1]["pending_retention"] is None
        aggregate = cohort_view.aggregate_class([summaries[0][1]], 30)
        assert aggregate["stable_learners"] == []
        assert aggregate["unclassified_learners"][0]["pending_retention"] is None
        plan = cohort_view.build_class_plan([summaries[0][1]], aggregate, 30)
        assert plan["stable_learners"] == []
        assert plan["summary"]["unclassified_learner_count"] == 1
    finally:
        conn.close()


def test_stale_individual_membership_is_closed_and_rebuilt(tmp_path):
    path = tmp_path / "stale_individual.db"
    conn = _database(path)
    now = _now()
    conn.execute(
        "INSERT INTO learner (learner_id, created_at, last_seen) "
        "VALUES (?, ?, ?)",
        ("learner-old", now, now),
    )
    conn.commit()
    conn.close()
    assert migrate_hierarchy.main(["--database", str(path)]) == 0
    conn = sqlite3.connect(path)
    conn.row_factory = sqlite3.Row
    conn.execute("BEGIN IMMEDIATE")
    individual_ids = migrate_hierarchy.reconcile_individual_nodes(conn)
    conn.commit()
    stale_id = "individual:learner-old"
    assert stale_id in individual_ids

    conn.execute("DELETE FROM learner WHERE learner_id='learner-old'")
    conn.commit()
    conn.execute("BEGIN IMMEDIATE")
    remaining = migrate_hierarchy.reconcile_individual_nodes(conn)
    conn.commit()
    assert stale_id in remaining
    membership = conn.execute(
        "SELECT left_at FROM cohort_membership "
        "WHERE node_id=? AND learner_id='learner-old'",
        (stale_id,),
    ).fetchone()
    assert membership is not None
    assert membership[0] is not None
    stale_node = cohort_nodes.get_node(stale_id, conn=conn)
    assert stale_node["learner_count"] == 0
    conn.close()


def test_rebuild_dry_run_is_read_only(tmp_path):
    path = tmp_path / "dry_run.db"
    conn = _database(path)
    conn.close()
    assert migrate_hierarchy.main(["--database", str(path)]) == 0
    conn = sqlite3.connect(path)
    before_schema = tuple(conn.execute(
        "SELECT type, name, sql FROM sqlite_schema "
        "WHERE name NOT LIKE 'sqlite_%' ORDER BY type, name"
    ).fetchall())
    before_status = tuple(conn.execute(
        "SELECT node_id, status FROM cohort_rebuild_status "
        "ORDER BY node_id"
    ).fetchall())
    conn.close()

    assert rebuild_all_nodes.main(["--database", str(path), "--dry-run"]) == 0
    conn = sqlite3.connect(path)
    try:
        after_schema = tuple(conn.execute(
            "SELECT type, name, sql FROM sqlite_schema "
            "WHERE name NOT LIKE 'sqlite_%' ORDER BY type, name"
        ).fetchall())
        after_status = tuple(conn.execute(
            "SELECT node_id, status FROM cohort_rebuild_status "
            "ORDER BY node_id"
        ).fetchall())
        assert after_schema == before_schema
        assert after_status == before_status
    finally:
        conn.close()


def test_individual_level_and_hierarchy_cli_database_target(tmp_path):
    path = tmp_path / "individual_hierarchy.db"
    conn = _database(path)
    now = _now()
    conn.execute(
        "INSERT INTO learner (learner_id, created_at, last_seen) "
        "VALUES (?, ?, ?)",
        ("learner-1", now, now),
    )
    conn.commit()
    conn.close()

    assert migrate_hierarchy.main(["--database", str(path)]) == 0

    verify = sqlite3.connect(path)
    try:
        individual_id = "individual:learner-1"
        row = verify.execute(
            "SELECT level, parent_id FROM cohort_meta WHERE node_id=?",
            (individual_id,),
        ).fetchone()
        assert row == ("individual", "default_class")
        assert verify.execute(
            "SELECT learner_id FROM cohort_membership "
            "WHERE node_id=? AND left_at IS NULL",
            (individual_id,),
        ).fetchall() == [("learner-1",)]

        assert rebuild_all_nodes.main([
            "--database", str(path), "--days", "30",
        ]) == 0
        node = cohort_nodes.get_node(individual_id, conn=verify)
        assert node["freshness_status"] == "fresh"
    finally:
        verify.close()


def test_rebuild_cli_missing_database_and_unexpected_trigger(tmp_path, capsys):
    missing = tmp_path / "missing.db"
    assert rebuild_all_nodes.main(["--database", str(missing)]) == 1
    assert "not found" in capsys.readouterr().out

    path = tmp_path / "unauthorized_rebuild.db"
    conn = _database(path)
    conn.execute(
        "CREATE TRIGGER cohort_generation_reset AFTER INSERT ON learner "
        "BEGIN UPDATE cohort_source_state SET generation = 0 "
        "WHERE singleton_id = 1; END"
    )
    conn.commit()
    conn.close()

    assert rebuild_all_nodes.main(["--database", str(path)]) == 1
    output = capsys.readouterr().out
    assert "unexpected conflicting main trigger" in output


def test_pending_rebuild_state_blocks_freshness_and_is_reported(tmp_path):
    conn = _database(tmp_path / "pending_rebuild.db")
    try:
        cohort_nodes.create_node("national", "national", "Nation", conn=conn)
        cohort_nodes.create_node("province", "province", "Province", "national", conn=conn)
        cohort_nodes.create_node("district", "district", "District", "province", conn=conn)
        cohort_nodes.create_node("school", "school", "School", "district", conn=conn)
        cohort_nodes.create_node("default_class", "class", "Default Class", "school", conn=conn)
        node_id, data_version = cohort_nodes.rebuild_class_node(
            "default_class", conn=conn
        )
        generation = cohort_nodes.current_source_generation(conn)
        cohort_nodes._record_rebuild_status(
            conn,
            node_id,
            generation,
            "started",
            "Rebuild in progress",
        )
        conn.commit()
        node = cohort_nodes.get_node(
            node_id, data_version=data_version, conn=conn
        )
        assert node["freshness_status"] == "rebuild_pending"
        assert node["last_rebuild_status"] == "started"
    finally:
        conn.close()


def test_journal_verified_freshness_and_versioned_evidence_eligibility(
    tmp_path, monkeypatch,
):
    database_path = tmp_path / "db_c_verified.db"
    conn = _database(database_path)
    try:
        _provision_test_journal(conn, database_path)
        _create_root_class(conn)
        now = _now()
        conn.execute(
            "INSERT INTO learner VALUES (?, ?, ?)", ("learner", now, now)
        )
        cohort_nodes.add_member("learner", "default_class", conn=conn)
        records = (
            ("eligible", {"schema_version": 1, "source_provenance": "real_learner"}),
            ("development", {"schema_version": 1, "source_provenance": "development"}),
            ("synthetic", {"schema_version": 1, "source_provenance": "synthetic"}),
            ("legacy", None),
            ("legacy-tagged", {
                "schema_version": 1, "source_provenance": "legacy_unverified",
            }),
            ("unknown", {"schema_version": 1, "source_provenance": "unknown"}),
            ("bad-version", {
                "schema_version": 2, "source_provenance": "real_learner",
            }),
            ("malformed", "not-json"),
        )
        for attempt_id, metadata in records:
            _insert_attempt(conn, "learner", attempt_id)
            if metadata is not None:
                evidence = (
                    metadata if isinstance(metadata, str)
                    else json.dumps({"_methodmarker": metadata})
                )
                conn.execute(
                    "UPDATE attempt SET evidence_json = ? WHERE attempt_id = ?",
                    (evidence, attempt_id),
                )
        conn.commit()
        _, version = cohort_nodes.rebuild_class_node(
            "default_class", conn=conn
        )

        node = cohort_nodes.get_node(
            "default_class", data_version=version, conn=conn
        )
        provenance = node["evidence_provenance"]
        assert node["freshness_status"] == "fresh"
        assert node["journal_freshness"]["state"] == "verified"
        assert provenance["eligibility_policy_version"] == (
            cohort_nodes.EVIDENCE_ELIGIBILITY_POLICY_VERSION
        )
        assert provenance["counts"] == {
            "real_learner": 1,
            "development": 1,
            "synthetic": 1,
            "legacy_unverified": 2,
            "unknown": 1,
            "malformed": 2,
        }
        assert provenance["evidence_eligibility"]["eligible_attempt_count"] == 1
        assert provenance["evidence_eligibility"]["excluded_provenance"] == [
            "legacy_unverified", "unknown", "malformed",
        ]
        monkeypatch.setattr(cohort_view, "PLANS_DIR", tmp_path / "plans")
        monkeypatch.setattr(cohort_view, "REPORTS", tmp_path / "reports")
        _brief, plan_path, _brief_path = cohort_view._render_from_node(
            node, [], 30
        )
        plan = json.loads(plan_path.read_text(encoding="utf-8"))
        assert plan["journal_freshness"]["state"] == "verified"
        assert plan["evidence_eligibility_policy_version"] == (
            cohort_nodes.EVIDENCE_ELIGIBILITY_POLICY_VERSION
        )
        assert plan["evidence_eligibility"]["eligible_provenance"] == [
            "real_learner",
        ]
    finally:
        conn.close()


def test_journal_state_and_generation_share_canonical_reader_freshness(
    tmp_path,
):
    database_path = tmp_path / "db_c_journal_states.db"
    conn = _database(database_path)
    try:
        database_uuid, journal_path = _provision_test_journal(
            conn, database_path
        )
        _create_root_class(conn)
        now = _now()
        conn.execute(
            "INSERT INTO learner VALUES (?, ?, ?)", ("learner", now, now)
        )
        cohort_nodes.add_member("learner", "default_class", conn=conn)
        _insert_attempt(conn, "learner", "attempt")
        conn.commit()
        _, version = cohort_nodes.rebuild_class_node(
            "default_class", conn=conn
        )
        assert cohort_nodes.get_node(
            "default_class", version, conn=conn
        )["freshness_status"] == "fresh"

        _insert_attempt(conn, "learner", "new-attempt")
        conn.commit()
        assert cohort_nodes.get_node(
            "default_class", version, conn=conn
        )["freshness_status"] == "stale"
        _, version = cohort_nodes.rebuild_class_node(
            "default_class", conn=conn
        )
        cohort_nodes.record_rebuild_failure(
            conn, "default_class", "injected failed rebuild"
        )
        assert cohort_nodes.get_node(
            "default_class", version, conn=conn
        )["freshness_status"] == "rebuild_failed"

        journal = cohort_rebuild_journal.CohortRebuildJournal(
            journal_path, database_uuid
        )
        with journal.acquire_lock() as lock:
            journal.append_started(
                lock,
                "00000000-0000-4000-8000-000000000001",
                ["default_class"],
                cohort_nodes.current_source_generation(conn),
            )
        pending = cohort_nodes.get_node(
            "default_class", version, conn=conn
        )
        assert pending["freshness_status"] == "rebuild_unresolved"
        assert pending["journal_freshness"]["operation_state"] == "pending"
        analyst_snapshots = analyst.list_snapshots(
            "default_class", conn=conn
        )
        assert analyst_snapshots[0]["freshness_status"] == "rebuild_unresolved"
        assert analyst_snapshots[0]["journal_freshness"]["operation_state"] == "pending"
        assert analyst_snapshots[0]["journal_freshness"]["state"] == "unresolved"
    finally:
        conn.close()


def test_journal_freshness_applies_to_individual_and_institutional_nodes(
    tmp_path,
):
    database_path = tmp_path / "db_c_hierarchy_journal.db"
    conn = _database(database_path)
    try:
        database_uuid, journal_path = _provision_test_journal(
            conn, database_path
        )
        cohort_nodes.create_node("national", "national", "Nation", conn=conn)
        cohort_nodes.create_node(
            "province", "province", "Province", "national", conn=conn
        )
        cohort_nodes.create_node(
            "district", "district", "District", "province", conn=conn
        )
        cohort_nodes.create_node(
            "school", "school", "School", "district", conn=conn
        )
        cohort_nodes.create_node(
            "default_class", "class", "Class", "school", conn=conn
        )
        individual_id = "individual:learner"
        cohort_nodes.create_node(
            individual_id, "individual", "Learner", "default_class", conn=conn
        )
        now = _now()
        conn.execute(
            "INSERT INTO learner VALUES (?, ?, ?)", ("learner", now, now)
        )
        cohort_nodes.add_member("learner", "default_class", conn=conn)
        cohort_nodes.add_member("learner", individual_id, conn=conn)
        _insert_attempt(conn, "learner", "attempt")
        conn.commit()
        cohort_nodes.rebuild_cascade("default_class", conn=conn)
        cohort_nodes.rebuild_node(individual_id, conn=conn)

        journal = cohort_rebuild_journal.CohortRebuildJournal(
            journal_path, database_uuid
        )
        with journal.acquire_lock() as lock:
            journal.append_started(
                lock,
                "00000000-0000-4000-8000-000000000002",
                ["default_class", "individual:learner", "national"],
                cohort_nodes.current_source_generation(conn),
            )

        for node_id in ("default_class", individual_id, "national"):
            node = cohort_nodes.get_node(node_id, conn=conn)
            assert node["freshness_status"] == "rebuild_unresolved"
            assert node["journal_freshness"]["operation_state"] == "pending"
            assert node["journal_freshness"]["state"] == "unresolved"
    finally:
        conn.close()


def test_missing_or_unreadable_journal_is_not_verified_freshness(tmp_path):
    database_path = tmp_path / "db_c_journal_unavailable.db"
    conn = _database(database_path, reader_journal=False)
    try:
        _provision_test_journal(conn, database_path, create=False)
        _create_root_class(conn)
        now = _now()
        conn.execute(
            "INSERT INTO learner VALUES (?, ?, ?)", ("learner", now, now)
        )
        cohort_nodes.add_member("learner", "default_class", conn=conn)
        _insert_attempt(conn, "learner", "attempt")
        conn.commit()
        _, version = cohort_nodes.rebuild_class_node(
            "default_class", conn=conn
        )
        unverified = cohort_nodes.get_node(
            "default_class", version, conn=conn
        )
        assert unverified["freshness_status"] == "unverified"
        assert unverified["journal_freshness"]["state"] == "unverified"

        journal_path = database_path.with_name(
            "cohort-rebuild-journal.sqlite3"
        )
        journal_path.write_bytes(b"not a sqlite journal")
        unavailable = cohort_nodes.get_node(
            "default_class", version, conn=conn
        )
        assert unavailable["freshness_status"] == "unavailable"
        assert unavailable["journal_freshness"]["state"] == "unavailable"
    finally:
        conn.close()


@pytest.mark.parametrize(
    ("journal_state", "expected_status"),
    (
        ("pending", "rebuild_pending"),
        ("unresolved", "rebuild_unresolved"),
        ("ambiguous", "rebuild_ambiguous"),
        ("unavailable", "unavailable"),
        ("unverified", "unverified"),
    ),
)
def test_canonical_freshness_blocks_unverified_journal_states(
    journal_state, expected_status,
):
    status = cohort_nodes._snapshot_freshness_status(
        7,
        7,
        journal_evidence={"status": "blocked", "state": journal_state},
    )
    assert status == expected_status


def test_evidence_provenance_composition_is_observed_not_inferred(tmp_path):
    conn = _database(tmp_path / "provenance_composition.db")
    try:
        store = open_store(tmp_path / "provenance_composition.db")
        try:
            store.load_learner("learner-1")
            for tier in ("real_learner", "synthetic"):
                attempt_id = store.save_attempt(
                    "session-1", "learner-1", "skill", "x=0", "", None, None,
                    "none", question_id="2025_P1_Q1.1.1", provenance=tier,
                )
                assert store.get_attempt_provenance(attempt_id) == tier
        finally:
            store.close()
        cohort_nodes.create_node("national", "national", "Nation", conn=conn)
        cohort_nodes.create_node("province", "province", "Province", "national", conn=conn)
        cohort_nodes.create_node("district", "district", "District", "province", conn=conn)
        cohort_nodes.create_node("school", "school", "School", "district", conn=conn)
        cohort_nodes.create_node("default_class", "class", "Default Class", "school", conn=conn)
        conn.execute("BEGIN IMMEDIATE")
        from scripts.migrate_hierarchy import reconcile_individual_nodes
        reconcile_individual_nodes(conn)
        conn.commit()
        node = cohort_nodes.get_node(
            "individual:learner-1", conn=conn
        )
        assert node["evidence_provenance"]["attempt_count"] == 2
        assert node["evidence_provenance"]["counts"]["real_learner"] == 1
        assert node["evidence_provenance"]["counts"]["synthetic"] == 1
        assert node["evidence_provenance"]["counts"]["unknown"] == 0
    finally:
        conn.close()


def test_source_generation_trigger_contract_is_installed_exactly(tmp_path):
    conn = _database(tmp_path / "trigger_contract.db")
    try:
        tables = {
            row[0] for row in conn.execute(
                "SELECT name FROM sqlite_schema WHERE type='table'"
            )
        }
        expected = {
            name
            for name, (table, _sql)
            in cohort_nodes.SOURCE_GENERATION_TRIGGER_CONTRACT.items()
            if table in tables
        }
        actual = {
            row[0] for row in conn.execute(
                "SELECT name FROM sqlite_schema WHERE type='trigger' "
                "AND name LIKE 'cohort_gen_%'"
            )
        }

        assert actual == expected
        assert cohort_nodes._source_generation_trigger_gaps(conn) == {}
    finally:
        conn.close()


def test_missing_source_generation_trigger_makes_snapshot_stale_and_is_reported(
    tmp_path,
):
    conn = _database(tmp_path / "missing_trigger.db")
    try:
        version = _trigger_test_snapshot(conn)
        conn.execute("DROP TRIGGER cohort_gen_learner_events_insert")
        conn.commit()

        node = cohort_nodes.get_node("default_class", version, conn=conn)
        assert node["freshness_status"] == "stale"
        assert "missing expected trigger cohort_gen_learner_events_insert" in (
            node["source_tracking_gaps"]["learner_events"]
        )

        with pytest.raises(cohort_nodes.CohortTriggerIntegrityError):
            cohort_nodes.rebuild_class_node("default_class", conn=conn)
        assert conn.execute(
            "SELECT 1 FROM sqlite_schema WHERE type='trigger' "
            "AND name='cohort_gen_learner_events_insert'"
        ).fetchone() is None
    finally:
        conn.close()


def test_altered_source_generation_trigger_is_not_repaired(tmp_path):
    conn = _database(tmp_path / "altered_trigger.db")
    try:
        version = _trigger_test_snapshot(conn)
        conn.execute("DROP TRIGGER cohort_gen_learner_events_insert")
        conn.execute(
            "CREATE TRIGGER cohort_gen_learner_events_insert "
            "AFTER DELETE ON learner_events "
            "BEGIN UPDATE cohort_source_state SET generation = generation + 1 "
            "WHERE singleton_id = 1; END"
        )
        conn.commit()

        node = cohort_nodes.get_node("default_class", version, conn=conn)
        assert node["freshness_status"] == "stale"
        assert "altered or misattached expected trigger " \
            "cohort_gen_learner_events_insert" in (
                node["source_tracking_gaps"]["learner_events"]
            )
        with pytest.raises(cohort_nodes.CohortTriggerIntegrityError):
            cohort_nodes._ensure_source_generation_triggers(conn)
        assert conn.execute(
            "SELECT sql FROM sqlite_schema WHERE type='trigger' "
            "AND name='cohort_gen_learner_events_insert'"
        ).fetchone()[0].lower().find("after delete") >= 0
    finally:
        conn.close()


def test_correctly_named_trigger_with_wrong_generation_semantics_is_rejected(
    tmp_path,
):
    conn = _database(tmp_path / "malformed_trigger.db")
    try:
        version = _trigger_test_snapshot(conn)
        conn.execute("DROP TRIGGER cohort_gen_learner_events_insert")
        conn.execute(
            "CREATE TRIGGER cohort_gen_learner_events_insert "
            "AFTER INSERT ON learner_events "
            "BEGIN UPDATE cohort_source_state SET generation = generation "
            "WHERE singleton_id = 1; END"
        )
        conn.commit()

        node = cohort_nodes.get_node("default_class", version, conn=conn)
        assert node["freshness_status"] == "stale"
        assert node["source_tracking_gaps"]["learner_events"]
        with pytest.raises(cohort_nodes.CohortTriggerIntegrityError):
            cohort_nodes._ensure_source_generation_triggers(conn)
        assert "SET generation = generation WHERE" in conn.execute(
            "SELECT sql FROM sqlite_schema WHERE type='trigger' "
            "AND name='cohort_gen_learner_events_insert'"
        ).fetchone()[0]
    finally:
        conn.close()


def test_unexpected_conflicting_source_trigger_fails_closed(tmp_path):
    conn = _database(tmp_path / "conflicting_trigger.db")
    try:
        version = _trigger_test_snapshot(conn)
        conn.execute(
            "CREATE TRIGGER cohort_generation_reset AFTER INSERT ON learner_events "
            "BEGIN UPDATE cohort_source_state SET generation = 0 "
            "WHERE singleton_id = 1; END"
        )
        conn.commit()

        node = cohort_nodes.get_node("default_class", version, conn=conn)
        assert node["freshness_status"] == "stale"
        assert "unexpected conflicting main trigger cohort_generation_reset" in (
            node["source_tracking_gaps"]["learner_events"]
        )
        with pytest.raises(cohort_nodes.CohortTriggerIntegrityError):
            cohort_nodes._ensure_source_generation_triggers(conn)
    finally:
        conn.close()


def test_optional_source_trigger_cannot_counterfeit_general_freshness(tmp_path):
    conn = _database(tmp_path / "mastery_trigger_counterfeit.db", include_mastery=True)
    try:
        version = _trigger_test_snapshot(conn)
        conn.execute(
            "CREATE TRIGGER cohort_generation_reset AFTER INSERT "
            "ON mastery_decision BEGIN UPDATE cohort_source_state "
            "SET generation = 0 WHERE singleton_id = 1; END"
        )
        conn.commit()

        node = cohort_nodes.get_node("default_class", version, conn=conn)
        assert node["freshness_status"] == "stale"
        assert "unexpected conflicting main trigger cohort_generation_reset" in (
            node["source_tracking_gaps"]["mastery_decision"]
        )
    finally:
        conn.close()


def test_temporary_source_trigger_is_a_conflicting_trigger(tmp_path):
    conn = _database(tmp_path / "temporary_conflicting_trigger.db")
    try:
        version = _trigger_test_snapshot(conn)
        conn.execute(
            "CREATE TEMP TRIGGER cohort_generation_temp_reset "
            "AFTER INSERT ON learner_events "
            "BEGIN UPDATE cohort_source_state SET generation = 0 "
            "WHERE singleton_id = 1; END"
        )

        node = cohort_nodes.get_node("default_class", version, conn=conn)
        assert node["freshness_status"] == "stale"
        assert "unexpected conflicting temp trigger " \
            "cohort_generation_temp_reset" in (
                node["source_tracking_gaps"]["learner_events"]
            )
        with pytest.raises(cohort_nodes.CohortTriggerIntegrityError):
            cohort_nodes._ensure_source_generation_triggers(conn)
    finally:
        conn.close()


def test_generation_triggers_cover_rollup_inputs(tmp_path):
    conn = _database(tmp_path / "source_triggers.db", include_mastery=True)
    try:
        cohort_nodes.create_node(
            "national", "national", "Nation", conn=conn
        )

        def assert_increment(statement, params=()):
            before = cohort_nodes.current_source_generation(conn)
            conn.execute(statement, params)
            conn.commit()
            assert cohort_nodes.current_source_generation(conn) == before + 1

        now = _now()
        assert_increment(
            "INSERT INTO learner VALUES (?, ?, ?)", ("learner", now, now)
        )
        assert_increment(
            "UPDATE learner SET learner_id = ? WHERE learner_id = ?",
            ("renamed", "learner"),
        )
        assert_increment(
            "DELETE FROM learner WHERE learner_id = ?", ("renamed",)
        )

        _insert_attempt(conn, "learner", "attempt")
        conn.commit()
        before = cohort_nodes.current_source_generation(conn)
        conn.execute(
            "UPDATE attempt SET response = ? WHERE attempt_id = ?",
            ("answer", "attempt"),
        )
        conn.commit()
        assert cohort_nodes.current_source_generation(conn) == before + 1
        assert_increment(
            "DELETE FROM attempt WHERE attempt_id = ?", ("attempt",)
        )

        assert_increment(
            "INSERT INTO learner_events "
            "(event_id, learner_id, event_type, timestamp) VALUES (?, ?, ?, ?)",
            ("event", "learner", "TEST", now),
        )
        assert_increment(
            "UPDATE learner_events SET event_type = ? WHERE event_id = ?",
            ("UPDATED", "event"),
        )
        assert_increment(
            "DELETE FROM learner_events WHERE event_id = ?", ("event",)
        )

        assert_increment(
            "INSERT INTO mastery_decision "
            "(decision_id, learner_id, skill_id, policy_version, decided_at, "
            "tier_at_decision, retention_due_at, retention_status) "
            "VALUES (?, ?, ?, ?, ?, ?, ?, ?)",
            (
                "decision", "learner", "algebra.test", "policy-v1", now,
                "test", now, "pending",
            ),
        )
        assert_increment(
            "UPDATE mastery_decision SET tier_at_decision = ? "
            "WHERE decision_id = ?",
            ("test", "decision"),
        )
        assert_increment(
            "DELETE FROM mastery_decision WHERE decision_id = ?", ("decision",)
        )

        assert_increment(
            "UPDATE cohort_meta SET name = ? WHERE node_id = ?",
            ("Nation Updated", "national"),
        )
        assert_increment(
            "INSERT INTO cohort_membership VALUES (?, ?, ?, NULL)",
            ("learner", "national", now),
        )
        assert_increment(
            "UPDATE cohort_membership SET left_at = ? WHERE learner_id = ?",
            (now, "learner"),
        )
        assert_increment(
            "DELETE FROM cohort_membership WHERE learner_id = ?", ("learner",)
        )

        before = cohort_nodes.current_source_generation(conn)
        conn.execute(
            "UPDATE learner SET last_seen = ? WHERE learner_id = ?",
            (now, "missing"),
        )
        conn.commit()
        assert cohort_nodes.current_source_generation(conn) == before
    finally:
        conn.close()


def test_historical_snapshot_without_generation_is_unknown(tmp_path):
    conn = _database(tmp_path / "unknown_snapshot.db")
    try:
        _create_root_class(conn)
        conn.execute(
            "INSERT INTO cohort_node "
            "(node_id, data_version, computed_at, computed_from) "
            "VALUES (?, ?, ?, ?)",
            ("default_class", "legacy", _now(), "legacy"),
        )
        conn.commit()
        node = cohort_nodes.get_node(
            "default_class", "legacy", conn=conn
        )
        assert node["source_generation"] is None
        assert node["freshness_status"] == "unknown"
    finally:
        conn.close()


def test_malformed_optional_mastery_table_keeps_general_snapshot_available(
    tmp_path,
):
    conn = _database(tmp_path / "malformed_mastery.db")
    try:
        _create_root_class(conn)
        now = _now()
        conn.execute("INSERT INTO learner VALUES (?, ?, ?)", ("learner", now, now))
        cohort_nodes.add_member("learner", "default_class", conn=conn)
        _insert_attempt(conn, "learner", "attempt")
        conn.commit()
        cohort_nodes.rebuild_class_node("default_class", conn=conn)

        conn.execute(
            "CREATE TABLE mastery_decision "
            "(decision_id TEXT PRIMARY KEY, decided_at TEXT NOT NULL)"
        )
        conn.commit()
        cohort_nodes.ensure_schema(conn)
        _, version = cohort_nodes.rebuild_class_node("default_class", conn=conn)
        node = cohort_nodes.get_node("default_class", conn=conn)
        assert node["data_version"] == version
        assert node["freshness_status"] == "fresh"
        assert node["mastery_metric_status"] == "unavailable"
        assert node["source_missing"] == ["mastery_decision"]
        assert node["state_distribution"]["unclassified"] == 1
        assert node["state_distribution"].get("stable", 0) == 0
    finally:
        conn.close()


def test_rebuild_blocks_concurrent_source_writes(tmp_path, monkeypatch):
    path = tmp_path / "concurrent.db"
    conn = _database(path)
    writer = sqlite3.connect(path, timeout=0.05)
    try:
        _create_root_class(conn)
        now = _now()
        conn.execute("INSERT INTO learner VALUES (?, ?, ?)", ("learner", now, now))
        cohort_nodes.add_member("learner", "default_class", conn=conn)
        _insert_attempt(conn, "learner", "attempt")
        conn.commit()

        original_fetch = cohort_nodes._fetch_learner_rows
        blocked = []

        def attempt_concurrent_write(*args, **kwargs):
            if not blocked:
                try:
                    writer.execute(
                        "INSERT INTO learner_events "
                        "(event_id, learner_id, event_type, timestamp) "
                        "VALUES (?, ?, ?, ?)",
                        ("concurrent_event", "learner", "TEST", _now()),
                    )
                    writer.commit()
                except sqlite3.OperationalError as exc:
                    blocked.append("locked" in str(exc).lower())
                    writer.rollback()
            return original_fetch(*args, **kwargs)

        monkeypatch.setattr(
            cohort_nodes, "_fetch_learner_rows", attempt_concurrent_write
        )
        _, version = cohort_nodes.rebuild_class_node("default_class", conn=conn)
        assert blocked == [True]
        assert cohort_nodes.get_node(
            "default_class", version, conn=conn
        )["freshness_status"] == "fresh"
    finally:
        writer.close()
        conn.close()


def test_rebuild_all_rolls_back_every_snapshot_on_any_failure(
    tmp_path, monkeypatch, capsys
):
    path = tmp_path / "rebuild_all.db"
    conn = _database(path)
    try:
        cohort_nodes.create_node("national", "national", "Nation", conn=conn)
        cohort_nodes.create_node("province", "province", "Province",
                                 "national", conn=conn)
        cohort_nodes.create_node("district", "district", "District",
                                 "province", conn=conn)
        cohort_nodes.create_node("school", "school", "School",
                                 "district", conn=conn)
        cohort_nodes.create_node("class_a", "class", "Class A", "school",
                                 conn=conn)
        cohort_nodes.create_node("class_b", "class", "Class B", "school",
                                 conn=conn)
        cohort_nodes.rebuild_node("class_a", conn=conn)
        cohort_nodes.rebuild_node("class_b", conn=conn)
        before = [
            tuple(row) for row in conn.execute(
                "SELECT node_id, COUNT(*) FROM cohort_node GROUP BY node_id"
            )
        ]
    finally:
        conn.close()

    original_rebuild = rebuild_all_nodes.rebuild_node
    calls = []

    def fail_second(node_id, **kwargs):
        calls.append(node_id)
        if len(calls) == 2:
            raise RuntimeError("injected node failure")
        return original_rebuild(node_id, **kwargs)

    monkeypatch.setattr(rebuild_all_nodes, "DB", path)
    monkeypatch.setattr(rebuild_all_nodes, "rebuild_node", fail_second)
    assert rebuild_all_nodes.main() == 1
    assert "rolled back" in capsys.readouterr().out

    verify = sqlite3.connect(path)
    try:
        after = [
            tuple(row) for row in verify.execute(
                "SELECT node_id, COUNT(*) FROM cohort_node GROUP BY node_id"
            )
        ]
        assert after == before
        assert verify.execute(
            "SELECT COUNT(*) FROM cohort_rebuild_status "
            "WHERE status = 'failed'"
        ).fetchone()[0] == 6
        assert cohort_nodes.get_node(
            "class_a", conn=verify
        )["freshness_status"] == "rebuild_failed"
    finally:
        verify.close()


def test_rebuild_all_commit_failure_records_failed_status(
    tmp_path, monkeypatch, capsys
):
    path = tmp_path / "rebuild_all_commit_failure.db"
    conn = _database(path)
    try:
        cohort_nodes.create_node("national", "national", "Nation", conn=conn)
        cohort_nodes.create_node("province", "province", "Province",
                                 "national", conn=conn)
        cohort_nodes.create_node("district", "district", "District",
                                 "province", conn=conn)
        cohort_nodes.create_node("school", "school", "School",
                                 "district", conn=conn)
        cohort_nodes.create_node("class_a", "class", "Class A", "school",
                                 conn=conn)
        cohort_nodes.create_node("class_b", "class", "Class B", "school",
                                 conn=conn)
        cohort_nodes.rebuild_node("class_a", conn=conn)
        cohort_nodes.rebuild_node("class_b", conn=conn)
        before = [
            tuple(row) for row in conn.execute(
                "SELECT node_id, data_version FROM cohort_node ORDER BY node_id"
            )
        ]
    finally:
        conn.close()

    original_rebuild = rebuild_all_nodes.rebuild_node
    real_connect = sqlite3.connect
    commit_armed = [False]
    rebuild_calls = []

    class FailingCommitConnection:
        def __init__(self, wrapped):
            object.__setattr__(self, "_wrapped", wrapped)

        def __getattr__(self, name):
            return getattr(self._wrapped, name)

        def __setattr__(self, name, value):
            setattr(self._wrapped, name, value)

        def commit(self):
            if commit_armed[0]:
                commit_armed[0] = False
                raise sqlite3.OperationalError("injected commit failure")
            return self._wrapped.commit()

    def connect_with_commit_failure(*args, **kwargs):
        return FailingCommitConnection(real_connect(*args, **kwargs))

    def arm_after_final_rebuild(node_id, **kwargs):
        result = original_rebuild(node_id, **kwargs)
        rebuild_calls.append(node_id)
        if len(rebuild_calls) == 6:
            commit_armed[0] = True
        return result

    monkeypatch.setattr(rebuild_all_nodes, "DB", path)
    monkeypatch.setattr(rebuild_all_nodes, "rebuild_node", arm_after_final_rebuild)
    monkeypatch.setattr(
        rebuild_all_nodes.sqlite3, "connect", connect_with_commit_failure
    )
    assert rebuild_all_nodes.main() == 1
    assert "could not commit rebuild run" in capsys.readouterr().out

    verify = real_connect(path)
    try:
        after = [
            tuple(row) for row in verify.execute(
                "SELECT node_id, data_version FROM cohort_node ORDER BY node_id"
            )
        ]
        assert after == before
        assert verify.execute(
            "SELECT COUNT(*) FROM cohort_rebuild_status "
            "WHERE status = 'failed'"
        ).fetchone()[0] == 6
        failed = cohort_nodes.get_node("class_a", conn=verify)
        assert failed["freshness_status"] == "rebuild_failed"
        assert "commit failed" in failed["last_rebuild_error"]
    finally:
        verify.close()


def test_rebuild_all_reports_failure_when_status_write_also_fails(
    tmp_path, monkeypatch, capsys
):
    path = tmp_path / "rebuild_status_write_failure.db"
    conn = _database(path)
    try:
        _create_root_class(conn)
        cohort_nodes.rebuild_class_node("default_class", conn=conn)
        before = conn.execute(
            "SELECT node_id, data_version, source_generation FROM cohort_node"
        ).fetchall()
    finally:
        conn.close()

    original_rebuild = rebuild_all_nodes.rebuild_node
    real_connect = sqlite3.connect
    commit_armed = [False]

    class FailingCommitConnection:
        def __init__(self, wrapped):
            object.__setattr__(self, "_wrapped", wrapped)

        def __getattr__(self, name):
            return getattr(self._wrapped, name)

        def __setattr__(self, name, value):
            setattr(self._wrapped, name, value)

        def commit(self):
            if commit_armed[0]:
                commit_armed[0] = False
                raise sqlite3.OperationalError("injected commit failure")
            return self._wrapped.commit()

    def connect_with_commit_failure(*args, **kwargs):
        return FailingCommitConnection(real_connect(*args, **kwargs))

    def arm_after_rebuild(node_id, **kwargs):
        result = original_rebuild(node_id, **kwargs)
        commit_armed[0] = True
        return result

    def reject_status_write(*args, **kwargs):
        raise sqlite3.OperationalError("injected status write failure")

    monkeypatch.setattr(rebuild_all_nodes, "DB", path)
    monkeypatch.setattr(rebuild_all_nodes, "rebuild_node", arm_after_rebuild)
    monkeypatch.setattr(
        rebuild_all_nodes, "record_rebuild_failure", reject_status_write
    )
    monkeypatch.setattr(
        rebuild_all_nodes.sqlite3, "connect", connect_with_commit_failure
    )

    assert rebuild_all_nodes.main() == 1
    output = capsys.readouterr().out
    assert "could not commit rebuild run" in output
    assert "FAILED to record rebuild status" in output
    assert "could not be durably recorded" in output
    assert "Rebuilt:" not in output

    verify = real_connect(path)
    try:
        after = verify.execute(
            "SELECT node_id, data_version, source_generation FROM cohort_node"
        ).fetchall()
        assert [tuple(row) for row in after] == [tuple(row) for row in before]
        # A database refusing the status write cannot persist the failed attempt.
        old_snapshot = cohort_nodes.get_node("default_class", conn=verify)
        assert old_snapshot["freshness_status"] == "fresh"
        assert old_snapshot["last_rebuild_status"] == "succeeded"
    finally:
        verify.close()


def test_rebuild_all_commits_a_consistent_generation(tmp_path, monkeypatch):
    path = tmp_path / "rebuild_all_success.db"
    conn = _database(path)
    try:
        cohort_nodes.create_node("national", "national", "Nation", conn=conn)
        cohort_nodes.create_node("province", "province", "Province",
                                 "national", conn=conn)
        cohort_nodes.create_node("district", "district", "District",
                                 "province", conn=conn)
        cohort_nodes.create_node("school", "school", "School",
                                 "district", conn=conn)
        cohort_nodes.create_node("class_a", "class", "Class A", "school",
                                 conn=conn)
        cohort_nodes.create_node("class_b", "class", "Class B", "school",
                                 conn=conn)
    finally:
        conn.close()

    monkeypatch.setattr(rebuild_all_nodes, "DB", path)
    assert rebuild_all_nodes.main() == 0

    verify = sqlite3.connect(path)
    try:
        current_generation = cohort_nodes.current_source_generation(verify)
        rows = verify.execute(
            "SELECT source_generation, COUNT(*) FROM cohort_node "
            "GROUP BY source_generation"
        ).fetchall()
        assert rows == [(current_generation, 6)]
        for node_id in (
            "national", "province", "district", "school", "class_a", "class_b"
        ):
            assert cohort_nodes.get_node(
                node_id, conn=verify
            )["freshness_status"] == "fresh"
    finally:
        verify.close()


def test_cleanup_dry_run_is_read_only_and_missing_path_is_not_created(
    tmp_path, monkeypatch, capsys
):
    path = tmp_path / "cleanup.db"
    conn = _database(path)
    try:
        _create_root_class(conn)
        now = _now()
        conn.execute("INSERT INTO learner VALUES (?, ?, ?)", ("bad/path", now, now))
        _insert_attempt(conn, "bad/path", "preserved_attempt")
        cohort_nodes.add_member("bad/path", "default_class", conn=conn)
        cohort_nodes.rebuild_class_node("default_class", conn=conn)
        conn.commit()
        before = (
            conn.execute(
                "SELECT generation FROM cohort_source_state WHERE singleton_id = 1"
            ).fetchone()[0],
            conn.execute("SELECT COUNT(*) FROM cohort_node").fetchone()[0],
            conn.execute(
                "SELECT left_at FROM cohort_membership WHERE learner_id = ?",
                ("bad/path",),
            ).fetchone()[0],
        )
    finally:
        conn.close()

    monkeypatch.setattr(cleanup_garbage_learners, "DB", path)
    assert cleanup_garbage_learners.main([]) == 0
    output = capsys.readouterr().out
    assert "bad/path" in output
    assert "review signals only" in output

    verify = sqlite3.connect(path)
    try:
        after = (
            verify.execute(
                "SELECT generation FROM cohort_source_state WHERE singleton_id = 1"
            ).fetchone()[0],
            verify.execute("SELECT COUNT(*) FROM cohort_node").fetchone()[0],
            verify.execute(
                "SELECT left_at FROM cohort_membership WHERE learner_id = ?",
                ("bad/path",),
            ).fetchone()[0],
        )
        assert after == before
    finally:
        verify.close()

    missing = tmp_path / "missing.db"
    monkeypatch.setattr(cleanup_garbage_learners, "DB", missing)
    assert cleanup_garbage_learners.main([]) == 1
    assert not missing.exists()


def test_cleanup_requires_specific_approval_and_is_idempotent(
    tmp_path, monkeypatch
):
    path = tmp_path / "cleanup_approval.db"
    conn = _database(path)
    try:
        _create_root_class(conn)
        now = _now()
        conn.execute("INSERT INTO learner VALUES (?, ?, ?)", ("bad/path", now, now))
        conn.execute(
            "INSERT INTO learner VALUES (?, ?, ?)",
            ("also/bad", now, now),
        )
        conn.execute(
            "INSERT INTO learner_events "
            "(event_id, learner_id, event_type, timestamp, notes) "
            "VALUES (?, ?, ?, ?, ?)",
            ("intervention_event", "bad/path", "DRILL_OUTCOME", now, "kept"),
        )
        _insert_attempt(conn, "bad/path", "attempt_to_preserve")
        _insert_attempt(conn, "also/bad", "second_attempt_to_preserve")
        cohort_nodes.add_member("bad/path", "default_class", conn=conn)
        cohort_nodes.add_member("also/bad", "default_class", conn=conn)
        cohort_nodes.rebuild_class_node("default_class", conn=conn)
        conn.close()

        monkeypatch.setattr(cleanup_garbage_learners, "DB", path)
        assert cleanup_garbage_learners.main([
            "--approve-id", "bad/path",
            "--reviewer", "teacher-1",
            "--reason", "confirmed test identity error",
        ]) == 0
        conn = sqlite3.connect(path)
        conn.row_factory = sqlite3.Row
        assert cohort_nodes.get_node(
            "default_class", conn=conn
        )["freshness_status"] == "fresh"

        assert cleanup_garbage_learners.apply_approvals(
            conn, ["bad/path"], "teacher-1", "confirmed test identity error"
        ) is None
        assert conn.execute(
            "SELECT left_at FROM cohort_membership WHERE learner_id = ?",
            ("bad/path",),
        ).fetchone()[0] is not None
        approval = conn.execute(
            "SELECT reviewer, approved_at, approval_reason, candidate_signal, "
            "attempt_count FROM cohort_cleanup_approval WHERE learner_id = ?",
            ("bad/path",),
        ).fetchone()
        assert approval["reviewer"] == "teacher-1"
        assert approval["approval_reason"] == "confirmed test identity error"
        assert approval["candidate_signal"] == "path-like characters; verify identity"
        assert approval["attempt_count"] == 1
        datetime.fromisoformat(approval["approved_at"])
        assert conn.execute(
            "SELECT COUNT(*) FROM attempt WHERE attempt_id = ?",
            ("attempt_to_preserve",),
        ).fetchone()[0] == 1
        assert conn.execute(
            "SELECT COUNT(*) FROM learner WHERE learner_id = ?",
            ("bad/path",),
        ).fetchone()[0] == 1
        assert tuple(conn.execute(
            "SELECT event_id, learner_id, event_type, timestamp, notes "
            "FROM learner_events WHERE event_id = ?",
            ("intervention_event",),
        ).fetchone()) == (
            "intervention_event", "bad/path", "DRILL_OUTCOME", now, "kept",
        )
        assert conn.execute(
            "SELECT left_at FROM cohort_membership WHERE learner_id = ?",
            ("also/bad",),
        ).fetchone()[0] is None
        assert conn.execute(
            "SELECT COUNT(*) FROM cohort_cleanup_approval WHERE learner_id = ?",
            ("also/bad",),
        ).fetchone()[0] == 0
        assert conn.execute(
            "SELECT COUNT(*) FROM attempt WHERE attempt_id = ?",
            ("second_attempt_to_preserve",),
        ).fetchone()[0] == 1

        snapshots_before = conn.execute(
            "SELECT COUNT(*) FROM cohort_node"
        ).fetchone()[0]
        assert conn.execute(
            "SELECT COUNT(*) FROM cohort_node"
        ).fetchone()[0] == snapshots_before
    finally:
        conn.close()


def test_cleanup_rebuild_failure_rolls_back_approval_membership_and_snapshot(
    tmp_path, monkeypatch
):
    conn = _database(tmp_path / "cleanup_failure.db")
    try:
        _create_root_class(conn)
        now = _now()
        conn.execute("INSERT INTO learner VALUES (?, ?, ?)", ("bad/path", now, now))
        _insert_attempt(conn, "bad/path", "attempt_to_preserve")
        cohort_nodes.add_member("bad/path", "default_class", conn=conn)
        cohort_nodes.rebuild_class_node("default_class", conn=conn)
        snapshot_count = conn.execute(
            "SELECT COUNT(*) FROM cohort_node"
        ).fetchone()[0]

        def fail_rebuild(*args, **kwargs):
            raise RuntimeError("injected rebuild failure")

        monkeypatch.setattr(cohort_nodes, "rebuild_class_node", fail_rebuild)
        with pytest.raises(RuntimeError, match="injected"):
            cleanup_garbage_learners.apply_approvals(
                conn, ["bad/path"], "teacher-1", "approved after review"
            )
        assert conn.execute(
            "SELECT left_at FROM cohort_membership WHERE learner_id = ?",
            ("bad/path",),
        ).fetchone()[0] is None
        assert conn.execute(
            "SELECT COUNT(*) FROM cohort_cleanup_approval"
        ).fetchone()[0] == 0
        assert conn.execute(
            "SELECT COUNT(*) FROM cohort_node"
        ).fetchone()[0] == snapshot_count
        assert conn.execute(
            "SELECT COUNT(*) FROM attempt WHERE attempt_id = ?",
            ("attempt_to_preserve",),
        ).fetchone()[0] == 1
        assert cohort_nodes.get_node(
            "default_class", conn=conn
        )["freshness_status"] == "rebuild_failed"
    finally:
        conn.close()


def test_readers_do_not_present_stale_snapshots_as_current(tmp_path, monkeypatch):
    path = tmp_path / "stale_readers.db"
    conn = _database(path)
    try:
        _create_root_class(conn)
        now = _now()
        conn.execute("INSERT INTO learner VALUES (?, ?, ?)", ("learner", now, now))
        cohort_nodes.add_member("learner", "default_class", conn=conn)
        _insert_attempt(conn, "learner", "attempt")
        conn.commit()

        for _ in range(3):
            cohort_nodes.rebuild_class_node("default_class", conn=conn)
        _insert_attempt(conn, "learner", "new_attempt")
        conn.commit()

        raw_calls = []

        def raw_fallback(*args, **kwargs):
            raw_calls.append(True)
            return [], {}, {}, {}

        monkeypatch.setattr(cohort_nodes, "DB", path)
        monkeypatch.setattr(cohort_view, "DB", path)
        monkeypatch.setattr(cohort_view, "gather_cohort", raw_fallback)
        assert cohort_view.generate_class_view(
            use_node=True, node_id="default_class"
        ) == (None, None, None)
        assert raw_calls

        comparison = analyst.compare(
            "default_class", "default_class", conn=conn
        )
        anomaly = analyst.find_anomaly(
            "default_class", window=3, conn=conn
        )
        assert comparison["error"] == "one or more snapshots are not fresh"
        assert comparison["node_a_freshness"] == "stale"
        assert anomaly["error"] == "latest snapshot is not fresh"
        assert anomaly["freshness_status"] == "stale"
    finally:
        conn.close()


def test_analyst_readers_honor_rebuild_failure_and_propagate_coverage(tmp_path):
    conn = _database(tmp_path / "analyst_rebuild_failure.db")
    try:
        _create_root_class(conn)
        now = _now()
        conn.execute("INSERT INTO learner VALUES (?, ?, ?)", ("learner", now, now))
        cohort_nodes.add_member("learner", "default_class", conn=conn)
        _insert_attempt(conn, "learner", "attempt")
        conn.commit()
        for _ in range(3):
            cohort_nodes.rebuild_class_node("default_class", conn=conn)

        generation = cohort_nodes.current_source_generation(conn)
        snapshots = analyst.list_snapshots("default_class", conn=conn)
        assert snapshots[0]["freshness_status"] == "fresh"
        assert snapshots[0]["source_missing"] == ["mastery_decision"]
        assert snapshots[0]["source_coverage_status"] == "incomplete"
        anomaly = analyst.find_anomaly(
            "default_class", window=2, conn=conn
        )
        comparison = analyst.compare(
            "default_class", "default_class", conn=conn
        )
        assert anomaly["source_missing"] == ["mastery_decision"]
        assert anomaly["source_coverage_by_snapshot"]
        assert comparison["node_a_evidence"]["source_missing"] == [
            "mastery_decision"
        ]
        assert comparison["node_b_evidence"]["source_missing"] == [
            "mastery_decision"
        ]

        cohort_nodes.record_rebuild_failure(
            conn, "default_class", "injected rebuild failure"
        )
        assert cohort_nodes.current_source_generation(conn) == generation

        failed_snapshots = analyst.list_snapshots(
            "default_class", conn=conn
        )
        assert failed_snapshots[0]["freshness_status"] == "rebuild_failed"
        assert failed_snapshots[0]["last_rebuild_status"] == "failed"
        anomaly = analyst.find_anomaly(
            "default_class", window=2, conn=conn
        )
        comparison = analyst.compare(
            "default_class", "default_class", conn=conn
        )
        assert anomaly["freshness_status"] == "rebuild_failed"
        assert anomaly["source_missing"] == ["mastery_decision"]
        assert comparison["node_a_freshness"] == "rebuild_failed"
        assert comparison["node_a_evidence"]["last_rebuild_status"] == "failed"
    finally:
        conn.close()


def _comparison_snapshot(node_id, data_version, **overrides):
    snapshot = {
        "node_id": node_id,
        "data_version": data_version,
        "source_generation": 7,
        "current_source_generation": 7,
        "freshness_status": "fresh",
        "source_missing": [],
        "snapshot_source_missing": [],
        "source_coverage_status": "complete",
        "snapshot_source_coverage_status": "complete",
        "source_tracking_gaps": {},
        "current_source_availability": {
            "mastery_decision": {"status": "available", "issues": []},
        },
        "mastery_metric_status": "available",
        "mastery_freshness_status": "fresh",
        "mastery_evidence_coverage": {
            "status": "complete",
            "active_learners": 2,
            "learners_with_qualifying_evidence": 2,
            "learners_without_qualifying_evidence": 0,
        },
        "classification_status": "available",
        "learner_count": 2,
        "active_count": 2,
        "attempt_count": 2,
        "pass_count": 1,
        "questions_asked": None,
        "answers_given": None,
        "answer_acceptance": None,
        "improvement_after": None,
    }
    snapshot.update(overrides)
    return snapshot


def _compare_analyst_snapshots(
    tmp_path, monkeypatch, snapshot_a, snapshot_b, *, metric=None,
):
    conn = _database(tmp_path / "analyst_compare.db")
    snapshots = {"cohort-a": snapshot_a, "cohort-b": snapshot_b}

    def read_snapshot(node_id, conn=None):
        return snapshots[node_id]

    monkeypatch.setattr(analyst, "get_node", read_snapshot)
    try:
        if metric is None:
            return analyst.compare("cohort-a", "cohort-b", conn=conn)
        return analyst.compare(
            "cohort-a", "cohort-b", metric=metric, conn=conn
        )
    finally:
        conn.close()


@pytest.mark.parametrize(
    ("missing_side", "expected_side"),
    (("a", "node_a"), ("b", "node_b"), ("both", "node_a")),
)
def test_analyst_compare_missing_metric_is_unavailable(
    tmp_path, monkeypatch, missing_side, expected_side,
):
    snapshot_a = _comparison_snapshot("cohort-a", "version-a")
    snapshot_b = _comparison_snapshot("cohort-b", "version-b")
    if missing_side in ("a", "both"):
        snapshot_a.pop("attempt_count")
    if missing_side in ("b", "both"):
        snapshot_b.pop("attempt_count")

    result = _compare_analyst_snapshots(
        tmp_path, monkeypatch, snapshot_a, snapshot_b, metric="attempt_count"
    )

    assert result["comparison_status"] == "unavailable"
    assert "attempt_count" in result["reason"]
    assert expected_side in result["reason"]
    assert "freshness_status" not in result
    assert result["node_a_freshness"] == "fresh"
    assert result["node_b_freshness"] == "fresh"
    assert not {"a", "b", "delta"}.intersection(result)
    assert result["node_a_evidence"]["data_version"] == "version-a"
    assert result["node_b_evidence"]["data_version"] == "version-b"
    assert result["node_a_evidence"]["source_generation"] == 7
    assert result["node_b_evidence"]["source_generation"] == 7


def test_analyst_compare_null_metric_is_unavailable(tmp_path, monkeypatch):
    snapshot_a = _comparison_snapshot("cohort-a", "version-a")
    snapshot_b = _comparison_snapshot("cohort-b", "version-b")

    result = _compare_analyst_snapshots(
        tmp_path, monkeypatch, snapshot_a, snapshot_b,
        metric="questions_asked",
    )

    assert result["comparison_status"] == "unavailable"
    assert "node_a metric 'questions_asked' is unavailable (null)" == result[
        "reason"
    ]
    assert "freshness_status" not in result
    assert not {"a", "b", "delta"}.intersection(result)


@pytest.mark.parametrize(
    ("value_a", "value_b", "expected_delta"),
    ((0, 0, 0), (0, 5, 5), (2, 5, 3)),
)
def test_analyst_compare_preserves_present_numeric_values(
    tmp_path, monkeypatch, value_a, value_b, expected_delta,
):
    snapshot_a = _comparison_snapshot(
        "cohort-a", "version-a", attempt_count=value_a
    )
    snapshot_b = _comparison_snapshot(
        "cohort-b", "version-b", attempt_count=value_b
    )

    result = _compare_analyst_snapshots(
        tmp_path, monkeypatch, snapshot_a, snapshot_b,
        metric="attempt_count",
    )

    assert result["freshness_status"] == "fresh"
    assert result["a"] == value_a
    assert result["b"] == value_b
    assert result["delta"] == expected_delta
    assert result["node_a_evidence"]["data_version"] == "version-a"
    assert result["node_b_evidence"]["data_version"] == "version-b"
    assert result["node_a_evidence"]["source_generation"] == 7
    assert result["node_b_evidence"]["source_generation"] == 7


def test_analyst_compare_rejects_unknown_metric(tmp_path, monkeypatch):
    result = _compare_analyst_snapshots(
        tmp_path, monkeypatch,
        _comparison_snapshot("cohort-a", "version-a"),
        _comparison_snapshot("cohort-b", "version-b"),
        metric="not_a_snapshot_metric",
    )

    assert result["comparison_status"] == "unavailable"
    assert result["reason"] == (
        "unsupported snapshot metric 'not_a_snapshot_metric'"
    )
    assert "freshness_status" not in result
    assert not {"a", "b", "delta"}.intersection(result)


def test_analyst_compare_default_metrics_remain_available_with_mastery_missing(
    tmp_path, monkeypatch,
):
    snapshot_a = _comparison_snapshot(
        "cohort-a", "version-a",
        learner_count=0,
        active_count=0,
        attempt_count=0,
        pass_count=0,
        source_missing=["mastery_decision"],
        snapshot_source_missing=["mastery_decision"],
        source_coverage_status="incomplete",
        snapshot_source_coverage_status="incomplete",
        current_source_availability={
            "mastery_decision": {"status": "unavailable", "issues": ["missing"]},
        },
        mastery_metric_status="unavailable",
        mastery_freshness_status="unavailable",
        mastery_evidence_coverage={"status": "unavailable"},
    )
    snapshot_b = _comparison_snapshot(
        "cohort-b", "version-b",
        learner_count=3,
        active_count=2,
        attempt_count=5,
        pass_count=4,
        source_missing=["mastery_decision"],
        snapshot_source_missing=["mastery_decision"],
        source_coverage_status="incomplete",
        snapshot_source_coverage_status="incomplete",
        current_source_availability={
            "mastery_decision": {"status": "unavailable", "issues": ["missing"]},
        },
        mastery_metric_status="unavailable",
        mastery_freshness_status="unavailable",
        mastery_evidence_coverage={"status": "unavailable"},
    )

    result = _compare_analyst_snapshots(
        tmp_path, monkeypatch, snapshot_a, snapshot_b
    )

    assert result["freshness_status"] == "fresh"
    assert result["diffs"] == {
        "learner_count": {"a": 0, "b": 3, "delta": 3, "pct_change": None},
        "active_count": {"a": 0, "b": 2, "delta": 2, "pct_change": None},
        "attempt_count": {"a": 0, "b": 5, "delta": 5, "pct_change": None},
        "pass_count": {"a": 0, "b": 4, "delta": 4, "pct_change": None},
    }
    assert result["node_a_evidence"]["mastery_metric_status"] == "unavailable"
    assert result["node_b_evidence"]["mastery_metric_status"] == "unavailable"


def test_analyst_compare_pending_retention_is_unavailable_without_mastery_source(
    tmp_path,
):
    conn = _database(tmp_path / "compare_mastery_missing.db")
    try:
        _create_root_class(conn)
        _, version = cohort_nodes.rebuild_class_node(
            "default_class", conn=conn
        )
        snapshot = cohort_nodes.get_node(
            "default_class", version, conn=conn
        )
        assert snapshot["freshness_status"] == "fresh"
        assert snapshot["mastery_metric_status"] == "unavailable"

        result = analyst.compare(
            "default_class", "default_class",
            metric="pending_retention", conn=conn,
        )

        assert result["comparison_status"] == "unavailable"
        assert "node_a mastery metric status is 'unavailable'" == result[
            "reason"
        ]
        assert "freshness_status" not in result
        assert result["node_a_freshness"] == "fresh"
        assert result["node_b_freshness"] == "fresh"
        assert result["node_a_evidence"]["mastery_metric_status"] == "unavailable"
        assert result["node_a_evidence"]["data_version"] == version
        assert not {"a", "b", "delta"}.intersection(result)
    finally:
        conn.close()


def test_analyst_compare_requires_mastery_coverage_in_both_cohorts(tmp_path):
    conn = _database(
        tmp_path / "compare_mixed_mastery_coverage.db", include_mastery=True
    )
    try:
        cohort_nodes.create_node("national", "national", "Nation", conn=conn)
        cohort_nodes.create_node(
            "province", "province", "Province", "national", conn=conn
        )
        cohort_nodes.create_node(
            "district", "district", "District", "province", conn=conn
        )
        cohort_nodes.create_node(
            "school", "school", "School", "district", conn=conn
        )
        cohort_nodes.create_node(
            "class-a", "class", "Class A", "school", conn=conn
        )
        cohort_nodes.create_node(
            "class-b", "class", "Class B", "school", conn=conn
        )
        for learner_id, class_id in (
            ("learner-a", "class-a"), ("learner-b", "class-b"),
        ):
            conn.execute(
                "INSERT INTO learner VALUES (?, ?, ?)",
                (learner_id, _now(), _now()),
            )
            cohort_nodes.add_member(learner_id, class_id, conn=conn)
            _insert_attempt(conn, learner_id, f"attempt-{learner_id}", error_type="none")
        _insert_mastery_decision(
            conn, "decision-a", "learner-a", retention_status="passed"
        )
        conn.commit()
        _, version_a = cohort_nodes.rebuild_class_node("class-a", conn=conn)
        _, version_b = cohort_nodes.rebuild_class_node("class-b", conn=conn)
        snapshot_a = cohort_nodes.get_node("class-a", version_a, conn=conn)
        snapshot_b = cohort_nodes.get_node("class-b", version_b, conn=conn)
        assert snapshot_a["freshness_status"] == "fresh"
        assert snapshot_b["freshness_status"] == "fresh"
        assert snapshot_a["mastery_metric_status"] == "available"
        assert snapshot_b["mastery_metric_status"] == "unavailable"

        result = analyst.compare(
            "class-a", "class-b", metric="pending_retention", conn=conn
        )

        assert result["comparison_status"] == "unavailable"
        assert "node_b mastery metric status is 'unavailable'" == result[
            "reason"
        ]
        assert "freshness_status" not in result
        assert result["node_a_freshness"] == "fresh"
        assert result["node_b_freshness"] == "fresh"
        assert result["node_a_evidence"]["mastery_metric_status"] == "available"
        assert result["node_b_evidence"]["mastery_metric_status"] == "unavailable"
        assert result["node_a_evidence"]["data_version"] == version_a
        assert result["node_b_evidence"]["data_version"] == version_b
        assert not {"a", "b", "delta"}.intersection(result)
    finally:
        conn.close()


def test_cohort_plan_exposes_missing_source_evidence(tmp_path, monkeypatch):
    conn = _database(tmp_path / "missing_source_report.db")
    try:
        _create_root_class(conn)
        _, version = cohort_nodes.rebuild_class_node(
            "default_class", conn=conn
        )
        node = cohort_nodes.get_node("default_class", version, conn=conn)
        assert node["freshness_status"] == "fresh"
        assert node["source_missing"] == ["mastery_decision"]
        node["threshold_snapshot"] = {
            "whole_class_learners": 5,
            "small_group_learners": 5,
            "small_group_cap": 200,
        }
    finally:
        conn.close()

    plans_dir = tmp_path / "plans"
    reports_dir = tmp_path / "reports"
    monkeypatch.setattr(cohort_view, "PLANS_DIR", plans_dir)
    monkeypatch.setattr(cohort_view, "REPORTS", reports_dir)
    brief, plan_path, _ = cohort_view._render_from_node(node, [], 30)
    plan = json.loads(plan_path.read_text(encoding="utf-8"))
    assert plan["source_missing"] == ["mastery_decision"]
    assert plan["source_coverage_status"] == "incomplete"
    assert "Incomplete evidence" in brief
    assert "must not be interpreted as zero observations" in brief

    unknown_node = dict(node)
    unknown_node.pop("source_missing")
    unknown_reports = tmp_path / "unknown_reports"
    unknown_plans = tmp_path / "unknown_plans"
    monkeypatch.setattr(cohort_view, "PLANS_DIR", unknown_plans)
    monkeypatch.setattr(cohort_view, "REPORTS", unknown_reports)
    unknown_brief, unknown_plan_path, _ = cohort_view._render_from_node(
        unknown_node, [], 30
    )
    unknown_plan = json.loads(unknown_plan_path.read_text(encoding="utf-8"))
    assert unknown_plan["source_missing"] is None
    assert unknown_plan["source_coverage_status"] == "unknown"
    assert "Evidence coverage unknown" in unknown_brief


def test_raw_cohort_reader_distinguishes_missing_source_from_zero_rows(
    tmp_path, monkeypatch
):
    missing_path = tmp_path / "raw_missing_source.db"
    conn = _database(missing_path)
    try:
        now = _now()
        conn.execute("INSERT INTO learner VALUES (?, ?, ?)", ("learner", now, now))
        _insert_attempt(conn, "learner", "attempt", error_type="none")
        conn.commit()
    finally:
        conn.close()
    monkeypatch.setattr(cohort_view, "DB", missing_path)
    ids, attempts, _events, decisions = cohort_view.gather_cohort(
        ["learner"], 30
    )
    assert ids == ["learner"]
    assert len(attempts["learner"]) == 1
    assert decisions is None

    zero_path = tmp_path / "zero-case" / "raw_zero_rows.db"
    zero_path.parent.mkdir()
    conn = _database(zero_path, include_mastery=True)
    try:
        now = _now()
        conn.execute("INSERT INTO learner VALUES (?, ?, ?)", ("learner", now, now))
        _insert_attempt(conn, "learner", "attempt")
        conn.commit()
    finally:
        conn.close()
    monkeypatch.setattr(cohort_view, "DB", zero_path)
    ids, _attempts, _events, decisions = cohort_view.gather_cohort(
        ["learner"], 30
    )
    assert ids == ["learner"]
    assert decisions["learner"] == []


def test_raw_cohort_malformed_optional_source_keeps_analysis_available(
    tmp_path, monkeypatch, capsys
):
    path = tmp_path / "raw_query_failure.db"
    conn = _database(path)
    try:
        now = _now()
        conn.execute("INSERT INTO learner VALUES (?, ?, ?)", ("learner", now, now))
        _insert_attempt(conn, "learner", "attempt", error_type="none")
        conn.execute(
            "CREATE TABLE mastery_decision "
            "(decision_id TEXT PRIMARY KEY, learner_id TEXT NOT NULL)"
        )
        conn.commit()
    finally:
        conn.close()

    monkeypatch.setattr(cohort_view, "DB", path)
    monkeypatch.setattr(cohort_view, "PLANS_DIR", tmp_path / "plans")
    monkeypatch.setattr(cohort_view, "REPORTS", tmp_path / "reports")
    monkeypatch.setattr(
        "sys.argv", ["cohort_view.py", "--days", "30", "learner"]
    )
    assert cohort_view.main() == 0
    assert capsys.readouterr().err == ""
    plan_files = list((tmp_path / "plans").glob("class_plan_*.json"))
    assert len(plan_files) == 1
    plan = json.loads(plan_files[0].read_text(encoding="utf-8"))
    assert plan["source_missing"] == ["mastery_decision"]
    assert plan["active_learners"] == 1
    assert plan["summary"]["unclassified_learner_count"] == 1
    assert plan["stable_learners"] == []


def test_cohort_view_patcher_refuses_unprotected_cli(
    tmp_path, monkeypatch, capsys
):
    scripts_dir = tmp_path / "scripts"
    scripts_dir.mkdir()
    cli_path = scripts_dir / "cohort_view.py"
    original = "def gather_cohort():\n    decisions = []\n"
    cli_path.write_text(original, encoding="utf-8")
    monkeypatch.chdir(tmp_path)

    patcher_path = (
        Path(__file__).resolve().parents[1]
        / "scripts"
        / "patch_b2_cohort_view.py"
    )
    with pytest.raises(SystemExit) as error:
        runpy.run_path(str(patcher_path))
    assert error.value.code == 1
    assert "fail-closed evidence handling" in capsys.readouterr().out
    assert cli_path.read_text(encoding="utf-8") == original


def test_cohort_view_patcher_template_preserves_unknown_coverage(tmp_path):
    scripts_dir = tmp_path / "scripts"
    scripts_dir.mkdir()
    cli_path = scripts_dir / "cohort_view.py"
    cli_path.write_text(
        "import sys\n"
        "class EvidenceUnavailableError(Exception):\n    pass\n"
        "def _evidence_query_error(source, error):\n    return error\n"
        "def gather_cohort():\n"
        "    raise _evidence_query_error('source', RuntimeError())\n"
        "def _evidence_coverage_note(source_missing):\n    return ''\n"
        "def generate_class_view(learner_ids=None, days=30):\n"
        "    return None\n"
        "def main():\n    return 0\n",
        encoding="utf-8",
    )
    patcher_path = (
        Path(__file__).resolve().parents[1]
        / "scripts"
        / "patch_b2_cohort_view.py"
    )
    result = subprocess.run(
        [sys.executable, str(patcher_path)],
        cwd=tmp_path,
        capture_output=True,
        text=True,
        check=False,
    )
    assert result.returncode == 0, result.stdout + result.stderr
    patched = cli_path.read_text(encoding="utf-8")
    assert '"source_coverage_status": (' in patched
    assert "**Evidence coverage unknown.**" in patched


def test_source_generation_migration_is_versioned_and_legacy_is_unknown(tmp_path):
    path = tmp_path / "legacy_schema.db"
    conn = sqlite3.connect(path)
    conn.row_factory = sqlite3.Row
    conn.executescript(
        """
        CREATE TABLE learner (
            learner_id TEXT PRIMARY KEY,
            created_at TEXT NOT NULL,
            last_seen TEXT NOT NULL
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
        CREATE TABLE cohort_membership (
            learner_id TEXT NOT NULL,
            node_id TEXT NOT NULL,
            joined_at TEXT NOT NULL,
            left_at TEXT,
            PRIMARY KEY (learner_id, node_id, joined_at),
            FOREIGN KEY (node_id) REFERENCES cohort_meta(node_id)
        );
        CREATE INDEX idx_membership_learner
            ON cohort_membership(learner_id, left_at);
        CREATE INDEX idx_membership_node
            ON cohort_membership(node_id, left_at);
        CREATE TABLE cohort_meta (
            node_id TEXT PRIMARY KEY, level TEXT NOT NULL, parent_id TEXT,
            name TEXT NOT NULL, created_at TEXT NOT NULL,
            FOREIGN KEY (parent_id) REFERENCES cohort_meta(node_id)
        );
        CREATE TABLE cohort_node (
            node_id TEXT NOT NULL, data_version TEXT NOT NULL,
            learner_count INTEGER NOT NULL DEFAULT 0,
            active_count INTEGER NOT NULL DEFAULT 0,
            attempt_count INTEGER NOT NULL DEFAULT 0,
            pass_count INTEGER NOT NULL DEFAULT 0,
            state_distribution TEXT NOT NULL DEFAULT '{}',
            misconception_freq TEXT NOT NULL DEFAULT '{}',
            threshold_snapshot TEXT NOT NULL DEFAULT '{}',
            questions_asked INTEGER, answers_given INTEGER,
            answer_acceptance REAL, improvement_after REAL,
            computed_at TEXT NOT NULL, computed_from TEXT NOT NULL, notes TEXT,
            PRIMARY KEY (node_id, data_version),
            FOREIGN KEY (node_id) REFERENCES cohort_meta(node_id)
        );
        INSERT INTO cohort_meta VALUES
            ('default_class', 'class', NULL, 'Default Class', '2026-01-01');
        INSERT INTO cohort_node
            (node_id, data_version, computed_at, computed_from)
        VALUES ('default_class', 'legacy', '2026-01-02', 'live');
        CREATE INDEX idx_node_latest
            ON cohort_node(node_id, computed_at DESC);
        CREATE INDEX idx_node_data_version ON cohort_node(data_version);
        """
    )
    conn.execute(LEARNER_EVENTS_DDL)
    conn.execute(
        "CREATE INDEX idx_attempt_learner_skill "
        "ON attempt (learner_id, skill_id, timestamp)"
    )
    for index_sql in LEARNER_EVENT_INDEX_SQL.values():
        conn.execute(index_sql)
    conn.commit()
    try:
        apply_schema_migrations(path)
        assert cohort_nodes._legacy_generation_bootstrap_eligible(
            conn, cohort_nodes._schema_objects(conn)
        )
        with pytest.raises(
            cohort_nodes.CohortSourceIntegrityError,
            match="explicitly authorize",
        ):
            cohort_nodes.ensure_schema(conn)
        cohort_nodes.ensure_schema(
            conn, authorize_legacy_generation_bootstrap=True
        )
        columns = {
            row[1] for row in conn.execute("PRAGMA table_info(cohort_node)")
        }
        assert "source_generation" in columns
        assert tuple(row[0] for row in conn.execute(
            "SELECT version FROM cohort_schema_migration ORDER BY version"
        )) == cohort_nodes._COHORT_MIGRATION_VERSIONS
        assert cohort_nodes.get_node(
            "default_class", "legacy", conn=conn
        )["freshness_status"] == "unknown"
        cohort_nodes.ensure_schema(conn)
        assert tuple(row[0] for row in conn.execute(
            "SELECT version FROM cohort_schema_migration ORDER BY version"
        )) == cohort_nodes._COHORT_MIGRATION_VERSIONS
    finally:
        conn.close()


def test_source_generation_migration_rolls_back_on_failure(tmp_path, monkeypatch):
    conn = sqlite3.connect(tmp_path / "migration_rollback.db")
    conn.executescript(
        """
        CREATE TABLE learner (
            learner_id TEXT PRIMARY KEY,
            created_at TEXT NOT NULL,
            last_seen TEXT NOT NULL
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
        CREATE TABLE cohort_meta (
            node_id TEXT PRIMARY KEY, level TEXT NOT NULL, parent_id TEXT,
            name TEXT NOT NULL, created_at TEXT NOT NULL,
            FOREIGN KEY (parent_id) REFERENCES cohort_meta(node_id)
        );
        CREATE TABLE cohort_membership (
            learner_id TEXT NOT NULL, node_id TEXT NOT NULL,
            joined_at TEXT NOT NULL, left_at TEXT,
            PRIMARY KEY (learner_id, node_id, joined_at),
            FOREIGN KEY (node_id) REFERENCES cohort_meta(node_id)
        );
        CREATE INDEX idx_membership_learner
            ON cohort_membership(learner_id, left_at);
        CREATE INDEX idx_membership_node
            ON cohort_membership(node_id, left_at);
        CREATE TABLE cohort_node (
            node_id TEXT NOT NULL, data_version TEXT NOT NULL,
            learner_count INTEGER NOT NULL DEFAULT 0,
            active_count INTEGER NOT NULL DEFAULT 0,
            attempt_count INTEGER NOT NULL DEFAULT 0,
            pass_count INTEGER NOT NULL DEFAULT 0,
            state_distribution TEXT NOT NULL DEFAULT '{}',
            misconception_freq TEXT NOT NULL DEFAULT '{}',
            threshold_snapshot TEXT NOT NULL DEFAULT '{}',
            questions_asked INTEGER, answers_given INTEGER,
            answer_acceptance REAL, improvement_after REAL,
            computed_at TEXT NOT NULL, computed_from TEXT NOT NULL, notes TEXT,
            PRIMARY KEY (node_id, data_version),
            FOREIGN KEY (node_id) REFERENCES cohort_meta(node_id)
        );
        """
    )
    conn.execute(LEARNER_EVENTS_DDL)
    conn.execute(
        "CREATE INDEX idx_attempt_learner_skill "
        "ON attempt (learner_id, skill_id, timestamp)"
    )
    for index_sql in LEARNER_EVENT_INDEX_SQL.values():
        conn.execute(index_sql)
    conn.execute(
        "CREATE INDEX idx_node_latest "
        "ON cohort_node(node_id, computed_at DESC)"
    )
    conn.execute(
        "CREATE INDEX idx_node_data_version ON cohort_node(data_version)"
    )
    conn.commit()
    try:
        def fail_trigger_setup(_conn, **_kwargs):
            raise sqlite3.OperationalError("injected migration failure")

        monkeypatch.setattr(
            cohort_nodes, "_ensure_source_generation_triggers",
            fail_trigger_setup,
        )
        with pytest.raises(sqlite3.OperationalError, match="injected"):
            apply_schema_migrations(tmp_path / "migration_rollback.db")
            cohort_nodes.ensure_schema(
                conn, authorize_legacy_generation_bootstrap=True
            )
        columns = {
            row[1] for row in conn.execute("PRAGMA table_info(cohort_node)")
        }
        assert "source_generation" not in columns
        assert "source_missing" not in columns
        assert conn.execute(
            "SELECT 1 FROM sqlite_master WHERE name = 'cohort_source_state'"
        ).fetchone() is None
        assert conn.execute(
            "SELECT 1 FROM sqlite_master WHERE name = 'cohort_schema_migration'"
        ).fetchone() is None
    finally:
        conn.close()


@pytest.mark.parametrize("drop_generation_triggers", [False, True])
def test_initialized_generation_history_is_never_bootstrapped_from_zero(
    tmp_path, drop_generation_triggers,
):
    conn = _database(tmp_path / f"initialized_history_{drop_generation_triggers}.db")
    try:
        _create_root_class(conn)
        now = _now()
        conn.execute("INSERT INTO learner VALUES (?, ?, ?)", ("learner", now, now))
        cohort_nodes.add_member("learner", "default_class", conn=conn)
        _insert_attempt(conn, "learner", "attempt")
        conn.commit()
        _, version = cohort_nodes.rebuild_class_node("default_class", conn=conn)
        original_generation = cohort_nodes.current_source_generation(conn)
        assert original_generation > 0

        if drop_generation_triggers:
            _drop_source_generation_triggers(conn)
        conn.execute("DROP TABLE cohort_source_state")
        conn.execute("DROP TABLE cohort_schema_migration")
        conn.commit()

        with pytest.raises(
            cohort_nodes.CohortSourceIntegrityError,
            match="Cannot establish cohort generation history",
        ):
            cohort_nodes.ensure_schema(conn)

        assert conn.execute(
            "SELECT 1 FROM sqlite_schema WHERE type='table' "
            "AND name='cohort_source_state'"
        ).fetchone() is None
        assert conn.execute(
            "SELECT source_generation FROM cohort_node "
            "WHERE node_id='default_class' AND data_version=?", (version,)
        ).fetchone()[0] == original_generation
        assert cohort_nodes.get_node(
            "default_class", version, conn=conn
        )["freshness_status"] != "fresh"
    finally:
        conn.close()


def test_generation_aware_snapshot_with_missing_state_is_not_bootstrapped(tmp_path):
    conn = _database(tmp_path / "missing_state_with_ledger.db")
    try:
        _create_root_class(conn)
        _, version = cohort_nodes.rebuild_class_node("default_class", conn=conn)
        original_generation = cohort_nodes.current_source_generation(conn)
        conn.execute("DROP TABLE cohort_source_state")
        conn.commit()

        with pytest.raises(cohort_nodes.CohortSourceIntegrityError):
            cohort_nodes.ensure_schema(conn)
        assert conn.execute(
            "SELECT source_generation FROM cohort_node "
            "WHERE node_id='default_class' AND data_version=?", (version,)
        ).fetchone()[0] == original_generation
        assert conn.execute(
            "SELECT 1 FROM sqlite_schema WHERE type='table' "
            "AND name='cohort_source_state'"
        ).fetchone() is None
    finally:
        conn.close()


def test_ambiguous_partial_cohort_schema_is_not_treated_as_legacy(tmp_path):
    conn = _database(tmp_path / "ambiguous_cohort_history.db")
    try:
        _drop_source_generation_triggers(conn)
        for table in (
            "cohort_source_state", "cohort_schema_migration",
            "cohort_rebuild_status", "cohort_cleanup_approval", "cohort_node",
        ):
            conn.execute(f'DROP TABLE "{table}"')
        conn.commit()

        with pytest.raises(
            cohort_nodes.CohortSourceIntegrityError,
            match="Cannot use existing cohort infrastructure",
        ):
            cohort_nodes.ensure_schema(conn)
        assert conn.execute(
            "SELECT 1 FROM sqlite_schema WHERE type='table' "
            "AND name='cohort_source_state'"
        ).fetchone() is None
        assert conn.execute(
            "SELECT 1 FROM sqlite_schema WHERE type='table' "
            "AND name='cohort_node'"
        ).fetchone() is None
    finally:
        conn.close()


@pytest.mark.parametrize(
    "invalid_state",
    ["missing", "extra_row", "wrong_singleton", "negative", "wrong_type", "null"],
)
def test_source_state_singleton_contents_are_validated(tmp_path, invalid_state):
    conn = _database(tmp_path / f"invalid_source_state_{invalid_state}.db")
    try:
        version = _trigger_test_snapshot(conn)
        if invalid_state == "missing":
            conn.execute("DELETE FROM cohort_source_state WHERE singleton_id=1")
        elif invalid_state == "extra_row":
            conn.execute("PRAGMA ignore_check_constraints=ON")
            conn.execute("INSERT INTO cohort_source_state VALUES (2, 0)")
        elif invalid_state == "wrong_singleton":
            conn.execute("PRAGMA ignore_check_constraints=ON")
            conn.execute("DELETE FROM cohort_source_state")
            conn.execute("INSERT INTO cohort_source_state VALUES (2, 0)")
        elif invalid_state == "negative":
            conn.execute(
                "UPDATE cohort_source_state SET generation=-1 WHERE singleton_id=1"
            )
        elif invalid_state == "wrong_type":
            conn.execute(
                "UPDATE cohort_source_state SET generation='invalid' "
                "WHERE singleton_id=1"
            )
        elif invalid_state == "null":
            conn.execute("DROP TABLE cohort_source_state")
            conn.execute(
                "CREATE TABLE cohort_source_state ("
                "singleton_id INTEGER PRIMARY KEY CHECK (singleton_id=1), "
                "generation INTEGER)"
            )
            conn.execute("INSERT INTO cohort_source_state VALUES (1, NULL)")
        conn.commit()

        issues = cohort_nodes._source_table_schema_issues(
            conn, "cohort_source_state"
        )
        assert issues
        assert cohort_nodes.get_node(
            "default_class", version, conn=conn
        )["freshness_status"] != "fresh"
        with pytest.raises(cohort_nodes.CohortSourceIntegrityError):
            cohort_nodes.rebuild_class_node("default_class", conn=conn)
    finally:
        conn.close()


@pytest.mark.parametrize("malformation", ["wrong_type", "missing_column"])
def test_class_rebuild_preflights_cohort_meta_before_querying_it(
    tmp_path, malformation,
):
    conn = _database(tmp_path / f"class_preflight_{malformation}.db")
    try:
        _create_root_class(conn)
        if malformation == "wrong_type":
            conn.execute("DROP TABLE cohort_meta")
            conn.execute(
                "CREATE TABLE cohort_meta (node_id INTEGER PRIMARY KEY, "
                "level TEXT NOT NULL, parent_id TEXT, name TEXT NOT NULL, "
                "created_at TEXT NOT NULL)"
            )
        else:
            conn.execute("DROP TABLE cohort_meta")
            conn.execute(
                "CREATE TABLE cohort_meta (node_id TEXT PRIMARY KEY, "
                "parent_id TEXT, name TEXT NOT NULL, created_at TEXT NOT NULL)"
            )
        conn.commit()

        with pytest.raises(cohort_nodes.CohortSourceIntegrityError):
            cohort_nodes.rebuild_class_node("default_class", conn=conn)
        assert conn.execute(
            "SELECT type FROM sqlite_schema WHERE name='cohort_meta'"
        ).fetchone()[0] == "table"
        assert conn.execute(
            "SELECT COUNT(*) FROM sqlite_schema WHERE name='cohort_node' "
            "AND type='table'"
        ).fetchone()[0] == 1
    finally:
        conn.close()


def test_class_rebuild_missing_cohort_meta_raises_typed_error_without_repair(tmp_path):
    conn = _database(tmp_path / "class_preflight_missing_meta.db")
    try:
        conn.execute("DROP TABLE cohort_meta")
        conn.commit()
        with pytest.raises(
            cohort_nodes.CohortSourceIntegrityError, match="cohort_meta"
        ):
            cohort_nodes.rebuild_class_node("missing", conn=conn)
        assert conn.execute(
            "SELECT 1 FROM sqlite_schema WHERE type='table' AND name='cohort_meta'"
        ).fetchone() is None
    finally:
        conn.close()


@pytest.mark.parametrize(
    "malformation",
    ["invalid_json", "missing_bucket", "negative_count", "mismatched_total"],
)
def test_invalid_snapshot_classification_is_unavailable_not_zero_buckets(
    tmp_path, monkeypatch, malformation,
):
    conn = _database(
        tmp_path / f"invalid_distribution_{malformation}.db",
        include_mastery=True,
    )
    try:
        _create_root_class(conn)
        now = _now()
        conn.execute("INSERT INTO learner VALUES (?, ?, ?)", ("learner", now, now))
        cohort_nodes.add_member("learner", "default_class", conn=conn)
        _insert_attempt(conn, "learner", "attempt", error_type="none")
        _insert_mastery_decision(
            conn, "decision", "learner", retention_status="passed"
        )
        conn.commit()
        _, version = cohort_nodes.rebuild_class_node("default_class", conn=conn)

        if malformation == "invalid_json":
            payload = "{"
        elif malformation == "missing_bucket":
            payload = json.dumps({
                "needs_human": 0, "moderate": 0, "stable": 1,
                "unclassified": 0, "inactive": 0,
            })
        elif malformation == "negative_count":
            payload = json.dumps({
                "needs_human": 0, "urgent": 0, "moderate": 0,
                "stable": -1, "unclassified": 2, "inactive": 0,
            })
        else:
            payload = json.dumps({
                "needs_human": 0, "urgent": 0, "moderate": 0,
                "stable": 0, "unclassified": 0, "inactive": 0,
            })
        conn.execute(
            "UPDATE cohort_node SET state_distribution=? "
            "WHERE node_id='default_class' AND data_version=?",
            (payload, version),
        )
        conn.commit()

        node = cohort_nodes.get_node("default_class", version, conn=conn)
        assert node["freshness_status"] == "fresh"
        assert node["classification_status"] == "unavailable"
        assert node["state_distribution"] is None
        assert node["classification_validation_issues"]
        assert node["attempt_count"] == 1
    finally:
        conn.close()

    monkeypatch.setattr(cohort_view, "PLANS_DIR", tmp_path / "plans")
    monkeypatch.setattr(cohort_view, "REPORTS", tmp_path / "reports")
    brief, plan_path, _ = cohort_view._render_from_node(node, [], 30)
    plan = json.loads(plan_path.read_text(encoding="utf-8"))
    assert plan["classification_status"] == "unavailable"
    assert plan["summary"]["stable_learner_count"] is None
    assert "| Composite classification | unavailable |" in brief
    assert "| Stable | 0 |" not in brief


@pytest.mark.parametrize("trigger_state", ["missing", "malformed"])
def test_optional_mastery_trigger_gaps_do_not_stale_general_analyst_snapshots(
    tmp_path, trigger_state,
):
    conn = _database(
        tmp_path / f"optional_trigger_{trigger_state}.db", include_mastery=True
    )
    try:
        _create_root_class(conn)
        now = _now()
        conn.execute("INSERT INTO learner VALUES (?, ?, ?)", ("learner", now, now))
        cohort_nodes.add_member("learner", "default_class", conn=conn)
        _insert_attempt(conn, "learner", "attempt", error_type="none")
        _insert_mastery_decision(
            conn, "decision", "learner", retention_status="passed"
        )
        conn.commit()
        _, version = cohort_nodes.rebuild_class_node("default_class", conn=conn)

        trigger_name = "cohort_gen_mastery_decision_insert"
        conn.execute(f'DROP TRIGGER "{trigger_name}"')
        if trigger_state == "malformed":
            conn.execute(
                "CREATE TRIGGER cohort_gen_mastery_decision_insert "
                "AFTER INSERT ON mastery_decision BEGIN UPDATE "
                "cohort_source_state SET generation=generation "
                "WHERE singleton_id=1; END"
            )
        conn.commit()

        node = cohort_nodes.get_node("default_class", version, conn=conn)
        snapshots = analyst.list_snapshots("default_class", conn=conn)
        assert node["freshness_status"] == "fresh"
        assert node["mastery_metric_status"] == "unavailable"
        assert node["source_tracking_gaps"]["mastery_decision"]
        assert snapshots[0]["freshness_status"] == "fresh"
        assert snapshots[0]["mastery_metric_status"] == "unavailable"
    finally:
        conn.close()


def test_missing_mandatory_trigger_still_stales_analyst_snapshots(tmp_path):
    conn = _database(tmp_path / "mandatory_trigger_gap.db")
    try:
        version = _trigger_test_snapshot(conn)
        conn.execute("DROP TRIGGER cohort_gen_attempt_insert")
        conn.commit()
        assert cohort_nodes.get_node(
            "default_class", version, conn=conn
        )["freshness_status"] == "stale"
        assert analyst.list_snapshots(
            "default_class", conn=conn
        )[0]["freshness_status"] == "stale"
    finally:
        conn.close()


@pytest.mark.parametrize("decision_setup", ["empty", "other_learner", "missing_status"])
def test_unqualified_mastery_rows_do_not_become_zero_retention(
    tmp_path, monkeypatch, decision_setup,
):
    path = tmp_path / f"unqualified_mastery_{decision_setup}.db"
    conn = _database(path, include_mastery=True)
    try:
        _create_root_class(conn)
        now = _now()
        conn.execute("INSERT INTO learner VALUES (?, ?, ?)", ("learner", now, now))
        cohort_nodes.add_member("learner", "default_class", conn=conn)
        _insert_attempt(conn, "learner", "attempt", error_type="none")
        if decision_setup == "other_learner":
            conn.execute(
                "INSERT INTO learner VALUES (?, ?, ?)",
                ("other", now, now),
            )
            _insert_mastery_decision(
                conn, "other_decision", "other", retention_status="passed"
            )
        elif decision_setup == "missing_status":
            _insert_mastery_decision(
                conn, "missing_decision", "learner", retention_status="missing"
            )
        conn.commit()

        _, version = cohort_nodes.rebuild_class_node("default_class", conn=conn)
        node = cohort_nodes.get_node("default_class", version, conn=conn)
        assert node["freshness_status"] == "fresh"
        assert node["source_missing"] == []
        assert node["mastery_metric_status"] == "unavailable"
        assert node["classification_status"] == "unavailable"
        assert node["state_distribution"]["unclassified"] == 1

        monkeypatch.setattr(cohort_view, "DB", path)
        ids, attempts, events, decisions = cohort_view.gather_cohort(
            ["learner"], 30
        )
        assert ids == ["learner"]
        summary = cohort_view.summarize_learner(
            "learner", attempts.get("learner", []),
            events.get("learner", []), decisions.get("learner", []),
        )
        assert summary["pending_retention"] is None
        assert cohort_view.aggregate_class([summary], 30)["stable_learners"] == []
    finally:
        conn.close()


def test_mixed_mastery_coverage_matches_snapshot_and_raw_classification(
    tmp_path, monkeypatch,
):
    path = tmp_path / "mixed_mastery_coverage.db"
    conn = _database(path, include_mastery=True)
    try:
        _create_root_class(conn)
        for learner_id in ("known", "unknown"):
            now = _now()
            conn.execute(
                "INSERT INTO learner VALUES (?, ?, ?)",
                (learner_id, now, now),
            )
            cohort_nodes.add_member(learner_id, "default_class", conn=conn)
            _insert_attempt(conn, learner_id, f"attempt_{learner_id}", "none")
        _insert_mastery_decision(
            conn, "known_decision", "known", retention_status="passed"
        )
        conn.commit()

        _, version = cohort_nodes.rebuild_class_node("default_class", conn=conn)
        node = cohort_nodes.get_node("default_class", version, conn=conn)
        assert node["state_distribution"] == {
            "needs_human": 0, "urgent": 0, "moderate": 0, "stable": 1,
            "unclassified": 1, "inactive": 0,
        }
        assert node["mastery_metric_status"] == "partial"
        assert node["mastery_evidence_coverage"] == {
            "status": "partial", "active_learners": 2,
            "learners_with_qualifying_evidence": 1,
            "learners_without_qualifying_evidence": 1,
        }

        monkeypatch.setattr(cohort_view, "DB", path)
        monkeypatch.setattr(cohort_view, "PLANS_DIR", tmp_path / "plans")
        monkeypatch.setattr(cohort_view, "REPORTS", tmp_path / "reports")
        _, plan_path, _ = cohort_view.generate_class_view(
            ["known", "unknown"], use_node=False
        )
        plan = json.loads(plan_path.read_text(encoding="utf-8"))
        assert plan["classification_status"] == "partial"
        assert plan["mastery_metric_status"] == "partial"
        assert plan["summary"]["stable_learner_count"] == 1
        assert plan["summary"]["unclassified_learner_count"] == 1
        assert [
            learner["learner_id"] for learner in plan["unclassified_learners"]
        ] == ["unknown"]
    finally:
        conn.close()


def test_mastery_read_failure_during_rebuild_keeps_general_metrics_only(
    tmp_path, monkeypatch,
):
    conn = _database(
        tmp_path / "mastery_read_failure.db", include_mastery=True
    )
    try:
        _create_root_class(conn)
        now = _now()
        conn.execute("INSERT INTO learner VALUES (?, ?, ?)", ("learner", now, now))
        cohort_nodes.add_member("learner", "default_class", conn=conn)
        _insert_attempt(conn, "learner", "attempt", error_type="none")
        _insert_mastery_decision(
            conn, "decision", "learner", retention_status="passed"
        )
        conn.commit()

        original_fetch = cohort_nodes._fetch_learner_rows

        def fail_optional_read(connection, table, *args, **kwargs):
            if table == "mastery_decision":
                raise sqlite3.OperationalError("injected unreadable mastery source")
            return original_fetch(connection, table, *args, **kwargs)

        monkeypatch.setattr(cohort_nodes, "_fetch_learner_rows", fail_optional_read)
        _, version = cohort_nodes.rebuild_class_node("default_class", conn=conn)
        node = cohort_nodes.get_node("default_class", version, conn=conn)
        assert node["freshness_status"] == "fresh"
        assert node["attempt_count"] == 1
        assert node["pass_count"] == 1
        assert node["snapshot_source_missing"] == ["mastery_decision"]
        assert node["mastery_metric_status"] == "unavailable"
        assert node["classification_status"] == "unavailable"
    finally:
        conn.close()


def test_sqlite_backup_and_restore_validation_uses_separate_files(tmp_path):
    source_path = tmp_path / "source.db"
    backup_path = tmp_path / "backup.db"
    restored_path = tmp_path / "restored.db"
    source = _database(source_path)
    try:
        now = _now()
        source.execute("INSERT INTO learner VALUES (?, ?, ?)", ("learner", now, now))
        _insert_attempt(source, "learner", "attempt")
        source.commit()

        backup = sqlite3.connect(backup_path)
        try:
            source.backup(backup)
            assert backup.execute("PRAGMA integrity_check").fetchone()[0] == "ok"
            assert backup.execute("SELECT COUNT(*) FROM learner").fetchone()[0] == 1
            assert backup.execute("SELECT COUNT(*) FROM attempt").fetchone()[0] == 1
            restored = sqlite3.connect(restored_path)
            try:
                backup.backup(restored)
                assert restored.execute(
                    "PRAGMA integrity_check"
                ).fetchone()[0] == "ok"
                assert restored.execute(
                    "SELECT COUNT(*) FROM learner"
                ).fetchone()[0] == 1
                assert restored.execute(
                    "SELECT COUNT(*) FROM attempt"
                ).fetchone()[0] == 1
            finally:
                restored.close()
        finally:
            backup.close()
    finally:
        source.close()


@pytest.mark.parametrize(
    "mutation",
    [
        "extra_nonunique",
        "extra_unique",
        "altered_columns",
        "partial",
        "missing",
    ],
)
def test_legacy_bootstrap_requires_exact_snapshot_index_set(tmp_path, mutation):
    conn = _legacy_generation_database(tmp_path / f"legacy_index_{mutation}.db")
    try:
        if mutation == "extra_nonunique":
            conn.execute(
                "CREATE INDEX unexpected_node_index ON cohort_node(computed_at)"
            )
        elif mutation == "extra_unique":
            conn.execute(
                "CREATE UNIQUE INDEX unexpected_node_unique "
                "ON cohort_node(data_version, node_id)"
            )
        elif mutation == "altered_columns":
            conn.execute("DROP INDEX idx_node_data_version")
            conn.execute(
                "CREATE INDEX idx_node_data_version ON cohort_node(node_id)"
            )
        elif mutation == "partial":
            conn.execute("DROP INDEX idx_node_data_version")
            conn.execute(
                "CREATE INDEX idx_node_data_version ON cohort_node(data_version) "
                "WHERE data_version <> ''"
            )
        elif mutation == "missing":
            conn.execute("DROP INDEX idx_node_latest")
        conn.commit()

        assert not cohort_nodes._legacy_generation_bootstrap_eligible(
            conn, cohort_nodes._schema_objects(conn)
        )
        with pytest.raises(cohort_nodes.CohortSourceIntegrityError):
            cohort_nodes.ensure_schema(
                conn, authorize_legacy_generation_bootstrap=True
            )
        assert conn.execute(
            "SELECT 1 FROM sqlite_schema WHERE type='table' "
            "AND name='cohort_source_state'"
        ).fetchone() is None
    finally:
        conn.close()


@pytest.mark.parametrize("registry_state", ["absent", "malformed", "view"])
def test_legacy_bootstrap_fails_when_central_registry_is_unavailable(
    tmp_path, registry_state,
):
    conn = _legacy_generation_database(tmp_path / f"legacy_registry_{registry_state}.db")
    try:
        conn.execute("DROP TABLE schema_migrations")
        if registry_state == "malformed":
            conn.execute("CREATE TABLE schema_migrations (migration_id TEXT)")
        elif registry_state == "view":
            conn.execute("CREATE VIEW schema_migrations AS SELECT 1 AS migration_id")
        conn.commit()

        assert not cohort_nodes._legacy_generation_bootstrap_eligible(
            conn, cohort_nodes._schema_objects(conn)
        )
        with pytest.raises(cohort_nodes.CohortSourceIntegrityError):
            cohort_nodes.ensure_schema(
                conn, authorize_legacy_generation_bootstrap=True
            )
        assert conn.execute(
            "SELECT 1 FROM sqlite_schema WHERE type='table' "
            "AND name='cohort_source_state'"
        ).fetchone() is None
    finally:
        conn.close()


@pytest.mark.parametrize(
    "history_version",
    ["001_global_source_generation", "003_rebuild_status"],
)
def test_surviving_central_cohort_history_blocks_legacy_bootstrap(
    tmp_path, history_version,
):
    path = tmp_path / f"central_history_{history_version}.db"
    conn = _legacy_generation_database(path)
    try:
        conn.execute(
            "CREATE TABLE cohort_schema_migration ("
            "version TEXT PRIMARY KEY, applied_at TEXT NOT NULL)"
        )
        conn.execute(
            "INSERT INTO cohort_schema_migration VALUES (?, ?)",
            (history_version, "2026-01-01T00:00:00Z"),
        )
        conn.commit()
        result = apply_schema_migrations(path)
        assert result.imported_legacy_records == 1

        # The cohort-local ledger is lost after import; the central provenance
        # must still prevent a generation-zero bootstrap.
        conn.execute("DROP TABLE cohort_schema_migration")
        conn.commit()
        assert not cohort_nodes._legacy_generation_bootstrap_eligible(
            conn, cohort_nodes._schema_objects(conn)
        )
        with pytest.raises(
            cohort_nodes.CohortSourceIntegrityError,
            match="Cannot establish cohort generation history",
        ):
            cohort_nodes.ensure_schema(
                conn, authorize_legacy_generation_bootstrap=True
            )
        assert conn.execute(
            "SELECT 1 FROM sqlite_schema WHERE type='table' "
            "AND name='cohort_source_state'"
        ).fetchone() is None
    finally:
        conn.close()


def _drop_cohort_infrastructure(conn):
    triggers = conn.execute(
        "SELECT name FROM main.sqlite_schema WHERE type='trigger' "
        "AND (lower(name) LIKE 'cohort_gen_%' "
        "OR lower(COALESCE(sql, '')) LIKE '%cohort_source_state%')"
    ).fetchall()
    for (name,) in triggers:
        escaped = name.replace('"', '""')
        conn.execute(f'DROP TRIGGER "{escaped}"')
    for table in (
        "cohort_cleanup_approval", "cohort_rebuild_status", "cohort_node",
        "cohort_membership", "cohort_meta", "cohort_source_state",
        "cohort_schema_migration",
    ):
        conn.execute(f'DROP TABLE IF EXISTS "{table}"')
    conn.commit()


def test_rebuild_and_hierarchy_entrypoints_do_not_initialize_lost_infrastructure(
    tmp_path, monkeypatch, capsys,
):
    path = tmp_path / "lost_cohort_infrastructure.db"
    conn = _database(path)
    now = _now()
    conn.execute("INSERT INTO learner VALUES (?, ?, ?)", ("learner", now, now))
    _insert_attempt(conn, "learner", "attempt")
    conn.commit()
    _drop_cohort_infrastructure(conn)
    conn.close()

    monkeypatch.setattr(rebuild_all_nodes, "DB", path)
    monkeypatch.setattr(migrate_hierarchy, "DB", path)
    assert rebuild_all_nodes.main() == 1
    assert "explicit" in capsys.readouterr().out.casefold()
    assert migrate_hierarchy.main() == 1
    assert "explicit" in capsys.readouterr().out.casefold()

    verify = sqlite3.connect(path)
    try:
        assert verify.execute("SELECT COUNT(*) FROM learner").fetchone()[0] == 1
        assert verify.execute("SELECT COUNT(*) FROM attempt").fetchone()[0] == 1
        remaining = {
            row[0].casefold() for row in verify.execute(
                "SELECT name FROM main.sqlite_schema "
                "WHERE name NOT LIKE 'sqlite_%'"
            )
        }
        assert not any(name.startswith("cohort_") for name in remaining)
    finally:
        verify.close()


def test_explicit_fresh_cohort_initialization_and_central_history_guard(
    tmp_path, monkeypatch, capsys,
):
    fresh_path = tmp_path / "explicit_fresh_cohort.db"
    conn = _database(fresh_path, initialize_cohort=False)
    conn.close()
    monkeypatch.setattr(migrate_to_nodes, "DB", fresh_path)

    assert migrate_to_nodes.main([]) == 1
    assert "explicit" in capsys.readouterr().out.casefold()
    assert migrate_to_nodes.main(["--initialize-cohort"]) == 0
    initialized = sqlite3.connect(fresh_path)
    try:
        assert initialized.execute(
            "SELECT 1 FROM sqlite_schema WHERE type='table' "
            "AND name='cohort_membership'"
        ).fetchone() is not None
        assert initialized.execute(
            "SELECT COUNT(*) FROM cohort_node"
        ).fetchone()[0] == 1
        assert initialized.execute(
            "SELECT event_kind FROM installation_provenance "
            "WHERE event_id='cohort_initialization_started.v1'"
        ).fetchone()[0] == "cohort_initialization_started"
    finally:
        initialized.close()

    damaged_path = tmp_path / "explicit_init_with_history.db"
    damaged = _database(damaged_path, reader_journal=False)
    now = _now()
    damaged.execute("INSERT INTO learner VALUES (?, ?, ?)", ("learner", now, now))
    _insert_attempt(damaged, "learner", "attempt")
    damaged.commit()
    result = apply_schema_migrations(damaged_path)
    assert result.imported_legacy_records == 5
    _drop_cohort_infrastructure(damaged)
    damaged.close()

    monkeypatch.setattr(migrate_to_nodes, "DB", damaged_path)
    assert migrate_to_nodes.main(["--initialize-cohort"]) == 1
    output = capsys.readouterr().out.casefold()
    assert "surviving central history proves" in output
    verify = sqlite3.connect(damaged_path)
    try:
        assert verify.execute("SELECT COUNT(*) FROM learner").fetchone()[0] == 1
        assert verify.execute("SELECT COUNT(*) FROM attempt").fetchone()[0] == 1
        assert verify.execute(
            "SELECT 1 FROM sqlite_schema WHERE type='table' "
            "AND name='cohort_membership'"
        ).fetchone() is None
        assert verify.execute(
            "SELECT 1 FROM sqlite_schema WHERE type='table' "
            "AND name='cohort_node'"
        ).fetchone() is None
    finally:
        verify.close()


def _assert_no_cohort_infrastructure(conn):
    names = {
        row[0].casefold() for row in conn.execute(
            "SELECT name FROM sqlite_schema WHERE name NOT LIKE 'sqlite_%'"
        )
    }
    assert not any(name.startswith("cohort_") for name in names)


@pytest.mark.parametrize(
    "table",
    (
        "learner", "session", "attempt", "mastery", "tutor_discovery",
        "intervention", "outcome",
    ),
)
def test_empty_malformed_learner_store_tables_block_cohort_initialization(
    tmp_path, table,
):
    path = tmp_path / f"malformed_{table}.db"
    create_fresh_database(path)
    store = open_store(path)
    store.close()
    conn = sqlite3.connect(path)
    conn.execute(f'DROP TABLE "{table}"')
    conn.execute(f'CREATE TABLE "{table}" (unexpected TEXT)')
    conn.commit()

    with pytest.raises(
        cohort_nodes.CohortSourceIntegrityError,
        match="incompatible|incomplete",
    ):
        cohort_nodes.ensure_schema(conn, initialize_cohort=True)

    _assert_no_cohort_infrastructure(conn)
    assert conn.execute(
        "SELECT event_id FROM installation_provenance"
    ).fetchall() == [("fresh_database.v1",)]
    conn.close()


@pytest.mark.parametrize(
    "index_sql",
    (
        "CREATE INDEX idx_discovery_status "
        "ON tutor_discovery(status, times_seen ASC)",
        "CREATE INDEX unexpected_discovery_index "
        "ON tutor_discovery(status)",
    ),
)
def test_malformed_empty_learner_store_index_blocks_cohort_initialization(
    tmp_path, index_sql,
):
    path = tmp_path / "malformed_store_index.db"
    create_fresh_database(path)
    store = open_store(path)
    store.close()
    conn = sqlite3.connect(path)
    if "idx_discovery_status" in index_sql:
        conn.execute("DROP INDEX idx_discovery_status")
    conn.execute(index_sql)
    conn.commit()

    with pytest.raises(
        cohort_nodes.CohortSourceIntegrityError,
        match="incompatible definition|unexpected indexes",
    ):
        cohort_nodes.ensure_schema(conn, initialize_cohort=True)

    _assert_no_cohort_infrastructure(conn)
    assert conn.execute(
        "SELECT event_id FROM installation_provenance"
    ).fetchall() == [("fresh_database.v1",)]
    conn.close()


def test_fresh_cohort_initialization_requires_unused_provenance_and_empty_data(
    tmp_path,
):
    path = tmp_path / "fresh_authorization_with_data.db"
    conn = _database(path, initialize_cohort=False)
    now = _now()
    conn.execute("INSERT INTO learner VALUES (?, ?, ?)", ("learner", now, now))
    _insert_attempt(conn, "learner", "attempt")
    conn.commit()
    learner_before = conn.execute("SELECT * FROM learner").fetchall()
    attempt_before = conn.execute("SELECT * FROM attempt").fetchall()

    with pytest.raises(
        cohort_nodes.CohortSourceIntegrityError,
        match="contains historical rows",
    ):
        cohort_nodes.ensure_schema(conn, initialize_cohort=True)

    assert conn.execute("SELECT * FROM learner").fetchall() == learner_before
    assert conn.execute("SELECT * FROM attempt").fetchall() == attempt_before
    _assert_no_cohort_infrastructure(conn)
    assert conn.execute(
        "SELECT event_id FROM installation_provenance"
    ).fetchall()[0][0] == "fresh_database.v1"
    with pytest.raises(sqlite3.OperationalError, match="no such table"):
        cohort_nodes.get_node("default_class", conn=conn)
    conn.close()


@pytest.mark.parametrize("registry_state", ["empty", "absent"])
def test_damaged_database_without_registry_provenance_cannot_be_initialized(
    tmp_path, registry_state,
):
    path = tmp_path / f"damaged_{registry_state}.db"
    conn = _database(path, initialize_cohort=False)
    now = _now()
    conn.execute("INSERT INTO learner VALUES (?, ?, ?)", ("learner", now, now))
    _insert_attempt(conn, "learner", "attempt")
    if registry_state == "empty":
        conn.execute("DELETE FROM schema_migrations")
    else:
        conn.execute("DROP TABLE schema_migrations")
    conn.commit()
    learner_before = conn.execute("SELECT * FROM learner").fetchall()
    attempt_before = conn.execute("SELECT * FROM attempt").fetchall()

    with pytest.raises(cohort_nodes.CohortSourceIntegrityError):
        cohort_nodes.ensure_schema(conn, initialize_cohort=True)

    assert conn.execute("SELECT * FROM learner").fetchall() == learner_before
    assert conn.execute("SELECT * FROM attempt").fetchall() == attempt_before
    _assert_no_cohort_infrastructure(conn)
    conn.close()


def test_consumed_fresh_provenance_blocks_reinitialization_after_local_erasure(
    tmp_path,
):
    conn = _database(tmp_path / "consumed_provenance.db")
    _drop_cohort_infrastructure(conn)
    with pytest.raises(
        cohort_nodes.CohortSourceIntegrityError,
        match="surviving central history proves",
    ):
        cohort_nodes.ensure_schema(conn, initialize_cohort=True)
    _assert_no_cohort_infrastructure(conn)
    conn.close()


def test_partial_cohort_infrastructure_is_not_repaired_by_init_flag(tmp_path):
    conn = _database(
        tmp_path / "partial_cohort_init.db", initialize_cohort=False
    )
    conn.execute(
        "CREATE TABLE cohort_meta (node_id TEXT PRIMARY KEY)"
    )
    conn.commit()

    with pytest.raises(
        cohort_nodes.CohortSourceIntegrityError,
        match="cohort_node is missing",
    ):
        cohort_nodes.ensure_schema(conn, initialize_cohort=True)

    remaining = {
        row[0].casefold() for row in conn.execute(
            "SELECT name FROM sqlite_schema WHERE name NOT LIKE 'sqlite_%'"
        )
    }
    assert {name for name in remaining if name.startswith("cohort_")} == {
        "cohort_meta"
    }
    conn.close()


def test_fresh_cohort_initialization_rolls_back_schema_and_provenance_on_interrupt(
    tmp_path, monkeypatch,
):
    conn = _database(
        tmp_path / "interrupted_fresh_init.db", initialize_cohort=False
    )
    schema_before = [
        tuple(row) for row in conn.execute(
            "SELECT type, name, tbl_name, sql FROM sqlite_schema "
            "ORDER BY type, name"
        )
    ]
    original_apply = cohort_nodes._apply_schema_migrations

    def fail_after_cohort_ddl(connection, *, manage_transaction=True):
        original_apply(connection, manage_transaction=manage_transaction)
        assert connection.in_transaction
        raise RuntimeError("injected interruption after cohort DDL")

    monkeypatch.setattr(
        cohort_nodes, "_apply_schema_migrations", fail_after_cohort_ddl
    )
    with pytest.raises(RuntimeError, match="after cohort DDL"):
        cohort_nodes.ensure_schema(conn, initialize_cohort=True)

    schema_after = [
        tuple(row) for row in conn.execute(
            "SELECT type, name, tbl_name, sql FROM sqlite_schema "
            "ORDER BY type, name"
        )
    ]
    assert schema_after == schema_before
    assert conn.execute(
        "SELECT event_id FROM installation_provenance"
    ).fetchall()[0][0] == "fresh_database.v1"
    _assert_no_cohort_infrastructure(conn)
    conn.close()


def _brief_for_retention(learner_id, *, known):
    decision = ([{"retention_status": "passed"}] if known else None)
    return cohort_view.summarize_learner(
        learner_id,
        [{"is_pass": True, "misconception_id": None}],
        [],
        decision,
    )


def _render_raw_brief(summaries):
    aggregate = cohort_view.aggregate_class(summaries, 30)
    plan = cohort_view.build_class_plan(summaries, aggregate, 30)
    return plan, cohort_view.render_class_brief(plan)


def test_teacher_brief_reports_every_learner_unclassified():
    plan, brief = _render_raw_brief([
        _brief_for_retention("unknown_a", known=False),
        _brief_for_retention("unknown_b", known=False),
    ])
    assert plan["classification_status"] == "unavailable"
    assert plan["summary"]["classified_learner_count"] == 0
    assert plan["summary"]["unclassified_learner_count"] == 2
    assert "2 active learners could not be classified" in brief
    assert "their intervention needs cannot be determined" in brief
    assert "No learners need individual intervention this cycle" not in brief
    assert "Doing fine" not in brief


def test_teacher_brief_reports_partial_coverage_and_limits_no_priority_claim():
    plan, brief = _render_raw_brief([
        _brief_for_retention("known", known=True),
        _brief_for_retention("unknown", known=False),
    ])
    assert plan["classification_status"] == "partial"
    assert plan["summary"]["classified_learner_count"] == 1
    assert plan["summary"]["unclassified_learner_count"] == 1
    assert plan["active_learners"] == (
        plan["summary"]["classified_learner_count"]
        + plan["summary"]["unclassified_learner_count"]
    )
    assert "1 classified; 1 unclassified" in brief
    assert (
        "No individual priorities were identified among 1 active learner "
        "evaluated with sufficient evidence"
    ) in brief
    assert "1 active learner could not be classified" in brief
    assert "their intervention needs cannot be determined" in brief
    assert "No learners need individual intervention this cycle" not in brief
    assert "Stable among learners with sufficient evidence" in brief
    assert "does not apply to the unclassified learners" in brief
    assert "Doing fine — no action needed" not in brief


def test_teacher_brief_limits_no_priorities_to_fully_evaluated_learners():
    plan, brief = _render_raw_brief([
        _brief_for_retention("known_a", known=True),
        _brief_for_retention("known_b", known=True),
    ])
    assert plan["classification_status"] == "available"
    assert plan["summary"]["classified_learner_count"] == 2
    assert plan["summary"]["unclassified_learner_count"] == 0
    assert (
        "No individual priorities were identified among 2 active learners "
        "evaluated with sufficient evidence this cycle"
    ) in brief
    assert "No learners need individual intervention this cycle" not in brief


def test_teacher_brief_distinguishes_empty_cohort():
    plan, brief = _render_raw_brief([])
    assert plan["classification_status"] == "empty"
    assert plan["class_size"] == 0
    assert plan["summary"]["classified_learner_count"] == 0
    assert plan["summary"]["unclassified_learner_count"] == 0
    assert "No learners are in this cohort" in brief
    assert "No learners need individual intervention this cycle" not in brief


def test_snapshot_brief_keeps_malformed_classification_unavailable(
    tmp_path, monkeypatch,
):
    monkeypatch.setattr(cohort_view, "PLANS_DIR", tmp_path / "plans")
    monkeypatch.setattr(cohort_view, "REPORTS", tmp_path / "reports")
    node = {
        "computed_at": _now(),
        "data_version": "snapshot-v1",
        "source_generation": 2,
        "freshness_status": "fresh",
        "source_missing": [],
        "snapshot_source_missing": [],
        "snapshot_source_coverage_status": "complete",
        "current_source_availability": {},
        "mastery_metric_status": "available",
        "mastery_freshness_status": "fresh",
        "mastery_evidence_coverage": {"status": "complete"},
        "classification_status": "unavailable",
        "classification_validation_issues": ["invalid state distribution"],
        "classification_unavailable_reason": "stored buckets did not reconcile",
        "state_distribution": None,
        "learner_count": 2,
        "active_count": 2,
        "attempt_count": 2,
        "pass_count": 1,
        "threshold_snapshot": {
            "whole_class_learners": 5,
            "small_group_learners": 5,
            "small_group_cap": 200,
        },
        "questions_asked": None,
        "answers_given": None,
        "answer_acceptance": None,
        "improvement_after": None,
    }

    brief, plan_path, _ = cohort_view._render_from_node(node, [], 30)
    plan = json.loads(plan_path.read_text(encoding="utf-8"))
    assert plan["classification_status"] == "unavailable"
    assert plan["summary"]["unclassified_learner_count"] is None
    assert "**Unclassified (required evidence unavailable):** unknown" in brief
    assert "counts could not be validated" in brief
    assert "| Unclassified | unavailable | unavailable |" in brief
    assert "| Stable | 0 |" not in brief
    assert "No learners need individual intervention this cycle" not in brief


@pytest.mark.parametrize(
    ("classification_status", "distribution", "expected_text"),
    [
        (
            "partial",
            {
                "needs_human": 1,
                "urgent": 1,
                "moderate": 1,
                "stable": 0,
                "unclassified": 1,
                "inactive": 1,
            },
            "1 needs-human, 1 urgent, and 1 moderate",
        ),
        (
            "available",
            {
                "needs_human": 0,
                "urgent": 0,
                "moderate": 0,
                "stable": 4,
                "unclassified": 0,
                "inactive": 1,
            },
            "No individual priorities are indicated among 4 classified learners",
        ),
        (
            "unavailable",
            {
                "needs_human": 0,
                "urgent": 0,
                "moderate": 0,
                "stable": 0,
                "unclassified": 4,
                "inactive": 1,
            },
            "Individual priorities cannot be determined",
        ),
    ],
)
def test_snapshot_brief_reports_priority_aggregates_without_reassurance(
    tmp_path, monkeypatch, classification_status, distribution, expected_text,
):
    monkeypatch.setattr(cohort_view, "PLANS_DIR", tmp_path / "plans")
    monkeypatch.setattr(cohort_view, "REPORTS", tmp_path / "reports")
    active_count = sum(
        distribution[bucket]
        for bucket in ("needs_human", "urgent", "moderate", "stable", "unclassified")
    )
    node = {
        "computed_at": _now(),
        "data_version": "snapshot-v1",
        "source_generation": 2,
        "freshness_status": "fresh",
        "source_missing": [],
        "snapshot_source_missing": [],
        "snapshot_source_coverage_status": "complete",
        "current_source_availability": {},
        "mastery_metric_status": "available",
        "mastery_freshness_status": "fresh",
        "mastery_evidence_coverage": {"status": "complete"},
        "classification_status": classification_status,
        "classification_validation_issues": [],
        "classification_unavailable_reason": None,
        "state_distribution": distribution,
        "learner_count": active_count + distribution["inactive"],
        "active_count": active_count,
        "attempt_count": 2,
        "pass_count": 1,
        "threshold_snapshot": {
            "whole_class_learners": 5,
            "small_group_learners": 5,
            "small_group_cap": 200,
        },
        "questions_asked": None,
        "answers_given": None,
        "answer_acceptance": None,
        "improvement_after": None,
    }

    brief, plan_path, _ = cohort_view._render_from_node(node, [], 30)
    plan = json.loads(plan_path.read_text(encoding="utf-8"))

    assert expected_text in brief
    assert plan["classification_status"] == classification_status
    if classification_status == "partial":
        assert "3 classified; 1 unclassified" in brief
        assert "1 active learner remains unclassified" in brief
        assert "their intervention needs cannot be determined" in brief
        assert "No individual priorities are indicated" not in brief
        assert "| Stable | 0 |" in brief
    elif classification_status == "available":
        assert "4 classified; 0 unclassified" not in brief
        assert "No individual priorities were identified among 4 active learners" not in brief
        assert "No learners need individual intervention this cycle" not in brief
    else:
        assert "**Learner classification:** unavailable" in brief
        assert "| Stable | 0 |" not in brief
        assert "No learners need individual intervention this cycle" not in brief


@pytest.mark.parametrize("raw, expected", [
    (None, "legacy_unverified"),
    ("{}", "legacy_unverified"),
    ("{", "malformed"),
    ('{"_methodmarker":{"source_provenance":"real_learner"}}', "malformed"),
    ('{"_methodmarker":{"schema_version":2,"source_provenance":"real_learner"}}', "malformed"),
    ('{"_methodmarker":{"schema_version":1,"source_provenance":"founder"}}', "unknown"),
    ('{"_methodmarker":{"schema_version":1,"source_provenance":"synthetic"}}', "synthetic"),
    ('{"_methodmarker":{"schema_version":1,"source_provenance":"real_learner",'
     '"source_provenance":"synthetic"}}', "malformed"),
])
def test_shared_attempt_origin_parser(raw, expected):
    from src.tutor.learner_store import (
        LEARNING_PROVENANCE, classify_attempt_provenance, provenance_from_evidence_json,
    )
    assert classify_attempt_provenance(raw) == expected
    assert provenance_from_evidence_json(raw) == (
        expected if expected in LEARNING_PROVENANCE else "unknown"
    )


def test_analyst_snapshot_binding_is_per_row_and_preserves_caller_transaction(tmp_path, monkeypatch):
    conn = _database(tmp_path / "history.db")
    try:
        _create_root_class(conn)
        assert analyst.list_snapshots("default_class", conn=conn) == []
        assert analyst.find_anomaly("default_class", conn=conn)["error"] == "insufficient history"
        _insert_attempt(conn, "learner", "attempt-1")
        _, earlier = cohort_nodes.rebuild_class_node("default_class", conn=conn)
        _insert_attempt(conn, "learner", "attempt-2")
        _, later = cohort_nodes.rebuild_class_node("default_class", conn=conn)
        generations = dict(conn.execute(
            "SELECT data_version, source_generation FROM cohort_node"
        ))
        bindings = []

        def journal(_conn, _node, *, snapshot_data_version, snapshot_generation):
            bindings.append((snapshot_data_version, snapshot_generation))
            return {
                "state": "unresolved" if snapshot_data_version == later else "verified",
                "operation_state": "pending",
            }

        monkeypatch.setattr(analyst, "_journal_freshness_evidence", journal)
        conn.execute("BEGIN")
        history = analyst.list_snapshots("default_class", conn=conn)
        assert bindings == [(later, generations[later]), (earlier, generations[earlier])]
        assert history[0]["freshness_status"] == "rebuild_unresolved"
        assert history[1]["journal_freshness"]["state"] == "verified"
        assert history[1]["freshness_status"] != "fresh"
        assert all("evidence_provenance" in row for row in history)
        assert conn.in_transaction
    finally:
        conn.close()
