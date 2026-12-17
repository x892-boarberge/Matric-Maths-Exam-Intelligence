import os
import shutil
import sqlite3
import stat
import tempfile
import threading
import uuid
import warnings
from datetime import datetime, timezone
from pathlib import Path
from types import SimpleNamespace

import pytest

from src.tutor import cohort_nodes
from src.tutor import cohort_rebuild_coordinator as coordinator_module
from src.tutor import cohort_rebuild_journal as journal_module
from src.tutor.learner_store import open_store
from src.tutor.schema_migrations import create_fresh_database


def _create_database(path, *, identity=True, journal=True):
    create_fresh_database(path)
    store = open_store(path)
    store.close()
    connection = sqlite3.connect(path)
    try:
        cohort_nodes.ensure_schema(connection, initialize_cohort=True)
        cohort_nodes.create_node(
            "national", "national", "Nation", conn=connection, commit=False
        )
        cohort_nodes.create_node(
            "province", "province", "Province", "national",
            conn=connection, commit=False,
        )
        cohort_nodes.create_node(
            "district", "district", "District", "province",
            conn=connection, commit=False,
        )
        cohort_nodes.create_node(
            "school", "school", "School", "district",
            conn=connection, commit=False,
        )
        for node_id in ("class-a", "class-b"):
            cohort_nodes.create_node(
                node_id, "class", node_id, "school",
                conn=connection, commit=False,
            )
        connection.commit()
        database_uuid = (
            journal_module.provision_database_identity(connection)
            if identity else None
        )
    finally:
        connection.close()

    journal_path = path.with_name("cohort-rebuild-journal.sqlite3")
    journal = (
        journal_module.create_journal(journal_path, database_uuid)
        if journal and database_uuid else None
    )
    return database_uuid, journal_path, journal


def _coordinator(path, journal_path, *, lock_timeout=0):
    return coordinator_module.CohortRebuildCoordinator(
        path, journal_path, lock_timeout=lock_timeout
    )


def _write_planned_snapshots(transaction, plan, *, only_first=False):
    nodes = plan.expected_nodes[:1] if only_first else plan.expected_nodes
    now = datetime.now(timezone.utc).isoformat()
    distribution = (
        '{"needs_human":0,"urgent":0,"moderate":0,"stable":0,'
        '"unclassified":0,"inactive":0}'
    )
    for node_id in nodes:
        transaction.execute(
            "INSERT INTO cohort_node "
            "(node_id, data_version, learner_count, active_count, "
            "attempt_count, pass_count, state_distribution, "
            "misconception_freq, threshold_snapshot, source_generation, "
            "source_missing, computed_at, computed_from) "
            "VALUES (?, ?, 0, 0, 0, 0, ?, '{}', '{}', ?, '[]', ?, ?)" ,
            (
                node_id,
                plan.expected_snapshot_versions[node_id],
                distribution,
                plan.source_generation,
                now,
                "a2-c1-test-only",
            ),
        )
    return dict(plan.expected_snapshot_versions)


def _snapshot_count(path):
    connection = sqlite3.connect(path)
    try:
        return connection.execute(
            "SELECT COUNT(*) FROM cohort_node"
        ).fetchone()[0]
    finally:
        connection.close()


def _source_generation(path):
    connection = sqlite3.connect(path)
    try:
        return cohort_nodes.current_source_generation(connection)
    finally:
        connection.close()


def _hardlink_or_inject_link_count(
    monkeypatch, target, alias, *, checked_path=None,
):
    """Create a disposable hard link, or inject nlink=2 with a warning."""
    target = Path(target)
    alias = Path(alias)
    checked_path = alias if checked_path is None else Path(checked_path)
    try:
        os.link(target, alias)
        return True
    except (OSError, NotImplementedError) as exc:
        alias.write_bytes(target.read_bytes())
        actual_lstat = os.lstat
        checked_key = os.path.normcase(os.path.abspath(checked_path))
        actual = actual_lstat(checked_path)
        injected = SimpleNamespace(
            st_mode=actual.st_mode,
            st_dev=actual.st_dev,
            st_ino=actual.st_ino,
            st_nlink=2,
            st_file_attributes=getattr(actual, "st_file_attributes", 0),
            st_reparse_tag=getattr(actual, "st_reparse_tag", 0),
        )

        def injected_lstat(path, *args, **kwargs):
            path_key = os.path.normcase(os.path.abspath(os.fspath(path)))
            if path_key == checked_key:
                return injected
            return actual_lstat(path, *args, **kwargs)

        monkeypatch.setattr(coordinator_module.os, "lstat", injected_lstat)
        warnings.warn(
            "Actual hard-link creation was unavailable; this test is using "
            f"deterministic link-count fault injection: {exc}",
            RuntimeWarning,
            stacklevel=2,
        )
        return False


def _assert_hardlink_fixture(target, alias, link_created):
    target_info = os.stat(target)
    alias_info = os.stat(alias)
    if link_created:
        assert target_info.st_nlink > 1
        assert (target_info.st_dev, target_info.st_ino) == (
            alias_info.st_dev, alias_info.st_ino
        )
    else:
        assert alias_info.st_nlink == 1


def _seed_existing_snapshot(path, *, node_id="class-a", version="prior-version"):
    connection = sqlite3.connect(path)
    try:
        generation = cohort_nodes.current_source_generation(connection)
        now = datetime.now(timezone.utc).isoformat()
        connection.execute(
            "INSERT INTO cohort_node "
            "(node_id, data_version, learner_count, active_count, attempt_count, "
            "pass_count, state_distribution, misconception_freq, "
            "threshold_snapshot, source_generation, source_missing, computed_at, "
            "computed_from, notes) VALUES (?, ?, 0, 0, 0, 0, '{}', '{}', '{}', "
            "?, '[]', ?, 'prior-test', 'original-note')",
            (node_id, version, generation, now),
        )
        connection.commit()
    finally:
        connection.close()


def test_lock_is_validated_and_exclusive_for_coordinator(tmp_path):
    database_path = tmp_path / "lock.db"
    database_uuid, journal_path, journal = _create_database(database_path)
    assert database_uuid
    coordinator = _coordinator(database_path, journal_path)

    with journal.acquire_lock() as lock:
        assert lock.is_owned
        with pytest.raises(journal_module.JournalLockTimeout):
            coordinator.run_foundation_for_testing(_write_planned_snapshots)

    outcome = coordinator.run_foundation_for_testing(_write_planned_snapshots)
    assert outcome.journal_state == "STARTED"
    assert outcome.freshness_status is None


@pytest.mark.parametrize("missing", ["identity", "journal"])
def test_missing_identity_or_journal_is_rejected_without_provisioning(
    tmp_path, missing,
):
    database_path = tmp_path / f"missing-{missing}.db"
    identity, journal_path, _journal = _create_database(
        database_path,
        identity=(missing != "identity"),
        journal=(missing != "journal"),
    )
    if missing == "identity":
        with pytest.raises(journal_module.DatabaseIdentityError):
            _coordinator(database_path, journal_path).run_foundation_for_testing(
                _write_planned_snapshots
            )
    else:
        assert identity
        with pytest.raises(journal_module.JournalMissingError):
            _coordinator(database_path, journal_path).run_foundation_for_testing(
                _write_planned_snapshots
            )
    assert _snapshot_count(database_path) == 0


def test_unresolved_started_run_blocks_new_coordinator_work(tmp_path):
    database_path = tmp_path / "pending.db"
    _database_uuid, journal_path, journal = _create_database(database_path)
    generation = _source_generation(database_path)
    run_id = str(uuid.uuid4())
    with journal.acquire_lock() as lock:
        journal.append_started(lock, run_id, ["class-a"], generation)

    with pytest.raises(journal_module.UnresolvedRunError):
        _coordinator(database_path, journal_path).run_foundation_for_testing(
            _write_planned_snapshots
        )
    assert _snapshot_count(database_path) == 0
    assert set(journal.pending_runs()) == {run_id}


@pytest.mark.parametrize("damage", ["missing_source", "missing_trigger"])
def test_mandatory_source_or_trigger_failure_prevents_started_and_snapshots(
    tmp_path, damage,
):
    database_path = tmp_path / f"integrity-{damage}.db"
    _database_uuid, journal_path, journal = _create_database(database_path)
    connection = sqlite3.connect(database_path)
    try:
        if damage == "missing_source":
            connection.execute("DROP TABLE attempt")
        else:
            trigger = connection.execute(
                "SELECT name FROM sqlite_schema WHERE type='trigger' "
                "AND tbl_name='attempt' LIMIT 1"
            ).fetchone()[0]
            connection.execute(f'DROP TRIGGER "{trigger}"')
        connection.commit()
    finally:
        connection.close()

    with pytest.raises(coordinator_module.CoordinatorIntegrityError):
        _coordinator(database_path, journal_path).run_foundation_for_testing(
            _write_planned_snapshots
        )
    assert _snapshot_count(database_path) == 0
    assert journal.read_history()["events"] == []


def test_started_is_durable_before_database_commit_and_never_published_fresh(
    tmp_path,
):
    database_path = tmp_path / "started-before-commit.db"
    _database_uuid, journal_path, journal = _create_database(database_path)
    observations = {}

    def snapshot_work(transaction, plan):
        observations["transaction_open"] = transaction.in_transaction
        observations["pending_before_snapshot_write"] = set(
            journal.pending_runs()
        ) == {plan.run_id}
        observations["visible_snapshots_before_commit"] = _snapshot_count(
            database_path
        )
        observations["nodes"] = plan.expected_nodes
        return _write_planned_snapshots(transaction, plan)

    outcome = _coordinator(
        database_path, journal_path
    ).run_foundation_for_testing(snapshot_work)

    assert observations["transaction_open"] is True
    assert observations["pending_before_snapshot_write"] is True
    assert observations["visible_snapshots_before_commit"] == 0
    assert observations["nodes"] == (
        "class-a", "class-b", "district", "national", "province", "school"
    )
    assert outcome.transaction_state == "commit-verified"
    assert outcome.verification_status == "verified"
    assert outcome.journal_state == "STARTED"
    assert outcome.publication_status == "disabled"
    assert outcome.freshness_status is None
    history = journal.read_history()
    assert [event["event_type"] for event in history["events"]] == ["STARTED"]
    run = history["runs"][outcome.plan.run_id]
    assert run["expected_nodes"] == list(outcome.plan.expected_nodes)
    assert run["expected_snapshot_versions"] == dict(
        outcome.plan.expected_snapshot_versions
    )
    assert run["snapshot_baseline_digest"] == outcome.plan.snapshot_baseline_digest
    assert _snapshot_count(database_path) == len(outcome.plan.expected_nodes)


def test_failure_before_commit_rolls_back_and_records_failed_only_after_verification(
    tmp_path,
):
    database_path = tmp_path / "rollback.db"
    _database_uuid, journal_path, journal = _create_database(database_path)
    generation_before = _source_generation(database_path)

    def prepare(transaction):
        now = datetime.now(timezone.utc).isoformat()
        transaction.execute(
            "INSERT INTO learner (learner_id, created_at, last_seen) "
            "VALUES ('temporary-learner', ?, ?)",
            (now, now),
        )

    def fail_after_partial_snapshot_write(transaction, plan):
        _write_planned_snapshots(transaction, plan, only_first=True)
        raise RuntimeError("injected snapshot failure")

    outcome = _coordinator(
        database_path, journal_path
    ).run_foundation_for_testing(
        fail_after_partial_snapshot_write, prepare_work=prepare
    )

    assert outcome.transaction_state == "rollback-verified"
    assert outcome.journal_state == "FAILED"
    assert outcome.freshness_status is None
    assert _snapshot_count(database_path) == 0
    assert _source_generation(database_path) == generation_before
    connection = sqlite3.connect(database_path)
    try:
        assert connection.execute(
            "SELECT COUNT(*) FROM learner WHERE learner_id='temporary-learner'"
        ).fetchone()[0] == 0
    finally:
        connection.close()
    assert journal.read_history()["runs"][outcome.plan.run_id]["state"] == "FAILED"


@pytest.mark.parametrize("escape", ["method", "sql"])
def test_callback_cannot_commit_or_rollback_coordinator_transaction(
    tmp_path, escape,
):
    database_path = tmp_path / f"nested-{escape}.db"
    _database_uuid, journal_path, journal = _create_database(database_path)

    def try_escape(transaction, plan):
        if escape == "method":
            transaction.commit()
        else:
            transaction.execute("COMMIT")
        return dict(plan.expected_snapshot_versions)

    outcome = _coordinator(
        database_path, journal_path
    ).run_foundation_for_testing(try_escape)

    assert outcome.transaction_state == "rollback-verified"
    assert outcome.journal_state == "FAILED"
    assert _snapshot_count(database_path) == 0
    assert journal.read_history()["runs"][outcome.plan.run_id]["state"] == "FAILED"


def test_concurrent_coordinator_attempt_is_rejected_without_partial_snapshots(
    tmp_path,
):
    database_path = tmp_path / "concurrent.db"
    _database_uuid, journal_path, journal = _create_database(database_path)
    first_coordinator = _coordinator(database_path, journal_path, lock_timeout=0)
    second_coordinator = _coordinator(database_path, journal_path, lock_timeout=0)
    callback_entered = threading.Event()
    release_callback = threading.Event()
    first_results = []
    first_errors = []

    def held_work(transaction, plan):
        callback_entered.set()
        assert release_callback.wait(timeout=10)
        return _write_planned_snapshots(transaction, plan)

    def run_first():
        try:
            first_results.append(
                first_coordinator.run_foundation_for_testing(held_work)
            )
        except Exception as exc:  # surfaced in the main test thread
            first_errors.append(exc)

    thread = threading.Thread(target=run_first)
    thread.start()
    try:
        assert callback_entered.wait(timeout=10)
        with pytest.raises(journal_module.JournalLockTimeout):
            second_coordinator.run_foundation_for_testing(_write_planned_snapshots)
        assert _snapshot_count(database_path) == 0
    finally:
        release_callback.set()
        thread.join(timeout=10)

    assert not thread.is_alive()
    assert first_errors == []
    assert len(first_results) == 1
    assert first_results[0].journal_state == "STARTED"
    assert len(journal.pending_runs()) == 1
    assert _snapshot_count(database_path) == 6


def test_ambiguous_commit_exception_keeps_started_unresolved(tmp_path, monkeypatch):
    database_path = tmp_path / "ambiguous.db"
    _database_uuid, journal_path, journal = _create_database(database_path)
    real_open = coordinator_module._open_existing_database

    class CommitThenRaise:
        def __init__(self, connection):
            object.__setattr__(self, "_wrapped", connection)

        def __getattr__(self, name):
            return getattr(self._wrapped, name)

        def commit(self):
            self._wrapped.commit()
            raise sqlite3.OperationalError("injected ambiguous commit outcome")

    monkeypatch.setattr(
        coordinator_module,
        "_open_existing_database",
        lambda path, *, timeout, expected_identity=None: CommitThenRaise(
            real_open(
                path, timeout=timeout, expected_identity=expected_identity
            )
        ),
    )
    monkeypatch.setattr(
        coordinator_module,
        "_verify_committed_state",
        lambda *_args: (False, "injected verifier unavailable"),
    )
    monkeypatch.setattr(
        coordinator_module,
        "_verify_rollback_state",
        lambda *_args: (False, "database state cannot be reconciled"),
    )

    outcome = _coordinator(
        database_path, journal_path
    ).run_foundation_for_testing(_write_planned_snapshots)

    assert outcome.transaction_state == "ambiguous"
    assert outcome.journal_state == "STARTED"
    assert outcome.verification_status == "unresolved"
    assert outcome.freshness_status is None
    assert set(journal.pending_runs()) == {outcome.plan.run_id}
    assert [event["event_type"] for event in journal.read_history()["events"]] == [
        "STARTED"
    ]
    assert _snapshot_count(database_path) == len(outcome.plan.expected_nodes)


def test_started_append_failure_prevents_snapshot_work_or_database_commit(
    tmp_path, monkeypatch,
):
    database_path = tmp_path / "journal-write-failure.db"
    _database_uuid, journal_path, journal = _create_database(database_path)
    generation_before = _source_generation(database_path)
    called = []

    def fail_started(*_args, **_kwargs):
        raise journal_module.JournalWriteError("injected STARTED write failure")

    monkeypatch.setattr(
        coordinator_module.CohortRebuildJournal,
        "append_started",
        fail_started,
    )
    outcome = _coordinator(
        database_path, journal_path
    ).run_foundation_for_testing(lambda *_args: called.append(True))

    assert outcome.transaction_state == "rollback-verified"
    assert outcome.journal_state == "NOT_RECORDED"
    assert "STARTED" in outcome.error
    assert called == []
    assert _snapshot_count(database_path) == 0
    assert _source_generation(database_path) == generation_before
    assert journal.read_history()["events"] == []


@pytest.mark.parametrize(
    "statement",
    [
        "UPDATE cohort_source_state SET generation=900 WHERE singleton_id=1",
        "INSERT INTO cohort_source_state(singleton_id, generation) VALUES (2, 900)",
        "DELETE FROM cohort_source_state WHERE singleton_id=1",
    ],
)
def test_prepare_callback_cannot_directly_write_generation_state(
    tmp_path, statement,
):
    database_path = tmp_path / "direct-generation-write.db"
    _database_uuid, journal_path, journal = _create_database(database_path)
    generation_before = _source_generation(database_path)

    def prepare(transaction):
        transaction.execute(statement)

    with pytest.raises(sqlite3.DatabaseError):
        _coordinator(database_path, journal_path).run_foundation_for_testing(
            _write_planned_snapshots, prepare_work=prepare
        )

    assert _source_generation(database_path) == generation_before
    connection = sqlite3.connect(database_path)
    try:
        assert connection.execute(
            "SELECT singleton_id, generation FROM cohort_source_state"
        ).fetchall() == [(1, generation_before)]
    finally:
        connection.close()
    assert _snapshot_count(database_path) == 0
    assert journal.read_history()["events"] == []


def test_prepare_cannot_change_source_then_restore_generation(tmp_path):
    database_path = tmp_path / "source-then-forge-generation.db"
    _database_uuid, journal_path, journal = _create_database(database_path)
    generation_before = _source_generation(database_path)

    def prepare(transaction):
        transaction.execute(
            "INSERT INTO learner (learner_id, created_at, last_seen) "
            "VALUES ('forged-learner', 't', 't')"
        )
        transaction.execute(
            "UPDATE cohort_source_state SET generation=? WHERE singleton_id=1",
            (generation_before,),
        )

    with pytest.raises(sqlite3.DatabaseError):
        _coordinator(database_path, journal_path).run_foundation_for_testing(
            _write_planned_snapshots, prepare_work=prepare
        )

    assert _source_generation(database_path) == generation_before
    connection = sqlite3.connect(database_path)
    try:
        assert connection.execute(
            "SELECT COUNT(*) FROM learner WHERE learner_id='forged-learner'"
        ).fetchone()[0] == 0
    finally:
        connection.close()
    assert _snapshot_count(database_path) == 0
    assert journal.read_history()["events"] == []


def test_valid_preparation_uses_canonical_trigger_and_started_post_prepare_generation(
    tmp_path,
):
    database_path = tmp_path / "canonical-trigger-preparation.db"
    _database_uuid, journal_path, journal = _create_database(database_path)
    generation_before = _source_generation(database_path)
    observed = {}

    def prepare(transaction):
        transaction.execute(
            "INSERT INTO learner (learner_id, created_at, last_seen) "
            "VALUES ('prepared-learner', 't', 't')"
        )
        observed["generation"] = transaction.execute(
            "SELECT generation FROM cohort_source_state WHERE singleton_id=1"
        ).fetchone()[0]

    def snapshot(transaction, plan):
        observed["plan_generation"] = plan.source_generation
        return _write_planned_snapshots(transaction, plan)

    outcome = _coordinator(
        database_path, journal_path
    ).run_foundation_for_testing(snapshot, prepare_work=prepare)

    assert observed["generation"] == generation_before + 1
    assert observed["plan_generation"] == generation_before + 1
    assert _source_generation(database_path) == generation_before + 1
    history = journal.read_history()
    run = history["runs"][outcome.plan.run_id]
    assert run["source_generation"] == generation_before + 1
    assert run["prior_source_generation"] == generation_before
    assert run["state"] == "STARTED"
    assert _snapshot_count(database_path) == len(outcome.plan.expected_nodes)


@pytest.mark.parametrize(
    "statement",
    [
        "UPDATE cohort_source_state SET generation=900 WHERE singleton_id=1",
        "INSERT INTO cohort_source_state(singleton_id, generation) VALUES (2, 900)",
        "DELETE FROM cohort_source_state WHERE singleton_id=1",
    ],
)
def test_snapshot_callback_cannot_write_generation_state(
    tmp_path, statement,
):
    database_path = tmp_path / "snapshot-generation-write.db"
    _database_uuid, journal_path, journal = _create_database(database_path)
    generation_before = _source_generation(database_path)

    def snapshot(transaction, plan):
        transaction.execute(statement)
        return dict(plan.expected_snapshot_versions)

    outcome = _coordinator(
        database_path, journal_path
    ).run_foundation_for_testing(snapshot)

    assert outcome.transaction_state == "rollback-verified"
    assert outcome.journal_state == "FAILED"
    assert _source_generation(database_path) == generation_before
    assert _snapshot_count(database_path) == 0
    assert journal.read_history()["runs"][outcome.plan.run_id]["state"] == "FAILED"


def test_snapshot_callback_cannot_change_tracked_sources(tmp_path):
    database_path = tmp_path / "snapshot-source-write.db"
    _database_uuid, journal_path, journal = _create_database(database_path)
    generation_before = _source_generation(database_path)

    def snapshot(transaction, plan):
        transaction.execute(
            "INSERT INTO learner (learner_id, created_at, last_seen) "
            "VALUES ('snapshot-illegal-learner', 't', 't')"
        )
        return dict(plan.expected_snapshot_versions)

    outcome = _coordinator(
        database_path, journal_path
    ).run_foundation_for_testing(snapshot)

    assert outcome.transaction_state == "rollback-verified"
    assert outcome.journal_state == "FAILED"
    assert _source_generation(database_path) == generation_before
    assert _snapshot_count(database_path) == 0
    connection = sqlite3.connect(database_path)
    try:
        assert connection.execute(
            "SELECT COUNT(*) FROM learner "
            "WHERE learner_id='snapshot-illegal-learner'"
        ).fetchone()[0] == 0
    finally:
        connection.close()


@pytest.mark.parametrize("operation", ["blobopen", "deserialize"])
def test_callback_cannot_bypass_sql_authorizer_with_database_write_apis(
    tmp_path, operation,
):
    database_path = tmp_path / f"blocked-{operation}.db"
    _database_uuid, journal_path, journal = _create_database(database_path)

    def snapshot(transaction, plan):
        getattr(transaction, operation)
        return dict(plan.expected_snapshot_versions)

    outcome = _coordinator(
        database_path, journal_path
    ).run_foundation_for_testing(snapshot)

    assert outcome.transaction_state == "rollback-verified"
    assert outcome.journal_state == "FAILED"
    assert operation in outcome.error
    assert _snapshot_count(database_path) == 0


def test_preparation_cannot_drop_canonical_generation_trigger(tmp_path):
    database_path = tmp_path / "trigger-ddl-denied.db"
    _database_uuid, journal_path, journal = _create_database(database_path)

    def prepare(transaction):
        transaction.execute("DROP TRIGGER cohort_gen_attempt_insert")

    with pytest.raises(sqlite3.DatabaseError):
        _coordinator(database_path, journal_path).run_foundation_for_testing(
            _write_planned_snapshots, prepare_work=prepare
        )

    assert journal.read_history()["events"] == []
    assert _snapshot_count(database_path) == 0


def test_altered_canonical_trigger_fails_before_started(tmp_path):
    database_path = tmp_path / "altered-trigger-preflight.db"
    _database_uuid, journal_path, journal = _create_database(database_path)
    connection = sqlite3.connect(database_path)
    try:
        connection.execute("DROP TRIGGER cohort_gen_attempt_insert")
        connection.execute(
            "CREATE TRIGGER cohort_gen_attempt_insert AFTER INSERT ON attempt "
            "BEGIN UPDATE cohort_source_state SET generation=generation+2 "
            "WHERE singleton_id=1; END"
        )
        connection.commit()
    finally:
        connection.close()

    with pytest.raises(coordinator_module.CoordinatorIntegrityError):
        _coordinator(database_path, journal_path).run_foundation_for_testing(
            _write_planned_snapshots
        )
    assert journal.read_history()["events"] == []
    assert _snapshot_count(database_path) == 0


def test_unexpected_snapshot_insert_is_rejected_and_rolled_back(tmp_path):
    database_path = tmp_path / "unexpected-snapshot.db"
    _database_uuid, journal_path, journal = _create_database(database_path)

    def snapshot(transaction, plan):
        now = datetime.now(timezone.utc).isoformat()
        transaction.execute(
            "INSERT INTO cohort_node "
            "(node_id, data_version, learner_count, active_count, "
            "attempt_count, pass_count, state_distribution, misconception_freq, "
            "threshold_snapshot, source_generation, source_missing, computed_at, "
            "computed_from) VALUES ('not-planned', 'unexpected', 0, 0, 0, 0, "
            "'{}', '{}', '{}', ?, '[]', ?, 'test')",
            (plan.source_generation, now),
        )
        return dict(plan.expected_snapshot_versions)

    outcome = _coordinator(
        database_path, journal_path
    ).run_foundation_for_testing(snapshot)

    assert outcome.transaction_state == "rollback-verified"
    assert outcome.journal_state == "FAILED"
    assert _snapshot_count(database_path) == 0
    assert journal.read_history()["runs"][outcome.plan.run_id]["state"] == "FAILED"


def test_snapshot_callback_cannot_modify_an_unrelated_existing_snapshot(tmp_path):
    database_path = tmp_path / "unrelated-snapshot-update.db"
    _database_uuid, journal_path, journal = _create_database(database_path)
    _seed_existing_snapshot(database_path)

    def snapshot(transaction, plan):
        transaction.execute(
            "UPDATE cohort_node SET notes='changed' "
            "WHERE node_id='class-a' AND data_version='prior-version'"
        )
        return dict(plan.expected_snapshot_versions)

    outcome = _coordinator(
        database_path, journal_path
    ).run_foundation_for_testing(snapshot)

    assert outcome.transaction_state == "rollback-verified"
    assert outcome.journal_state == "FAILED"
    assert _snapshot_count(database_path) == 1
    connection = sqlite3.connect(database_path)
    try:
        assert connection.execute(
            "SELECT notes FROM cohort_node "
            "WHERE node_id='class-a' AND data_version='prior-version'"
        ).fetchone()[0] == "original-note"
    finally:
        connection.close()


def test_test_only_coordinator_paths_are_confined_to_system_temp(tmp_path):
    journal_path = tmp_path / "path-guard-journal"
    journal_path.write_text("not opened by the path guard", encoding="utf-8")
    coordinator = _coordinator(__file__, journal_path)

    with pytest.raises(
        coordinator_module.CoordinatorIntegrityError,
        match="inside the system temporary directory",
    ):
        coordinator.run_foundation_for_testing(_write_planned_snapshots)


def test_independent_single_link_temp_database_is_accepted(tmp_path):
    database_path = tmp_path / "independent-single-link.db"
    _database_uuid, journal_path, journal = _create_database(database_path)
    identity = coordinator_module._file_identity(
        database_path, "test database"
    )

    outcome = _coordinator(
        database_path, journal_path
    ).run_foundation_for_testing(_write_planned_snapshots)

    assert identity.inode > 0
    assert outcome.transaction_state == "commit-verified"
    assert outcome.journal_state == "STARTED"
    assert _snapshot_count(database_path) == len(outcome.plan.expected_nodes)
    assert [event["event_type"] for event in journal.read_history()["events"]] == [
        "STARTED"
    ]


def test_hardlinked_database_alias_inside_temp_is_rejected_without_writes(
    tmp_path, monkeypatch,
):
    database_path = tmp_path / "original.db"
    _database_uuid, journal_path, journal = _create_database(database_path)
    alias_path = tmp_path / "hardlink-alias.db"
    hardlink_created = _hardlink_or_inject_link_count(
        monkeypatch, database_path, alias_path
    )
    _assert_hardlink_fixture(database_path, alias_path, hardlink_created)
    original_bytes = database_path.read_bytes()
    opened = []

    def forbidden_open(*_args, **_kwargs):
        opened.append(True)
        raise AssertionError("database opened before hard-link rejection")

    monkeypatch.setattr(
        coordinator_module, "_open_existing_database", forbidden_open
    )
    with pytest.raises(
        coordinator_module.CoordinatorIntegrityError,
        match="multiple hard links",
    ):
        _coordinator(alias_path, journal_path).run_foundation_for_testing(
            _write_planned_snapshots
        )

    assert opened == []
    assert database_path.read_bytes() == original_bytes
    assert alias_path.read_bytes() == original_bytes
    assert _snapshot_count(database_path) == 0
    assert journal.read_history()["events"] == []


def test_outside_temp_database_hardlink_alias_is_rejected_and_preserved(
    tmp_path, monkeypatch,
):
    approved_root = Path(tempfile.gettempdir()).resolve()
    outside_parent = approved_root.parent
    try:
        outside_context = tempfile.TemporaryDirectory(
            prefix="methodmarker-a2-c1-r2-outside-",
            dir=outside_parent,
        )
    except OSError as exc:
        warnings.warn(
            "Could not create the owned outside-temp fixture; the temp-root "
            f"boundary is checked directly instead: {exc}",
            RuntimeWarning,
            stacklevel=2,
        )
        outside_path = outside_parent / (
            f"disposable-uncreated-{uuid.uuid4()}.db"
        )
        temporary_database = tmp_path / "fallback-existing-database.db"
        _create_database(temporary_database)
        with pytest.raises(
            coordinator_module.CoordinatorIntegrityError,
            match="inside the system temporary directory",
        ):
            coordinator_module._resolve_test_paths(
                temporary_database, outside_path
            )
        return

    with outside_context as outside_dir:
        outside_database = Path(outside_dir) / "disposable-outside.db"
        database_uuid, _outside_journal_path, _outside_journal = _create_database(
            outside_database
        )
        assert not outside_database.resolve().is_relative_to(approved_root)
        alias_path = tmp_path / "outside-hardlink-alias.db"
        hardlink_created = _hardlink_or_inject_link_count(
            monkeypatch, outside_database, alias_path
        )
        _assert_hardlink_fixture(
            outside_database, alias_path, hardlink_created
        )
        journal_path = tmp_path / "temporary-alias-journal.sqlite3"
        journal = journal_module.create_journal(journal_path, database_uuid)
        original_bytes = outside_database.read_bytes()
        alias_bytes = alias_path.read_bytes()
        opened = []

        def forbidden_open(*_args, **_kwargs):
            opened.append(True)
            raise AssertionError("outside database opened before rejection")

        monkeypatch.setattr(
            coordinator_module, "_open_existing_database", forbidden_open
        )
        with pytest.raises(
            coordinator_module.CoordinatorIntegrityError,
            match="multiple hard links",
        ):
            _coordinator(alias_path, journal_path).run_foundation_for_testing(
                _write_planned_snapshots
            )

        assert opened == []
        assert outside_database.read_bytes() == original_bytes
        assert alias_path.read_bytes() == alias_bytes
        assert journal.read_history()["events"] == []


def test_hardlinked_journal_head_sidecar_is_rejected_before_start(tmp_path, monkeypatch):
    database_path = tmp_path / "sidecar-link-database.db"
    _database_uuid, journal_path, journal = _create_database(database_path)
    head_path = Path(str(journal_path) + journal_module.HEAD_SUFFIX)
    head_alias = tmp_path / "journal-head-hardlink-alias"
    hardlink_created = _hardlink_or_inject_link_count(
        monkeypatch, head_path, head_alias, checked_path=head_path
    )
    _assert_hardlink_fixture(head_path, head_alias, hardlink_created)
    head_bytes = head_path.read_bytes()
    database_bytes = database_path.read_bytes()
    opened = []

    def forbidden_open(*_args, **_kwargs):
        opened.append(True)
        raise AssertionError("database opened before sidecar rejection")

    monkeypatch.setattr(
        coordinator_module, "_open_existing_database", forbidden_open
    )
    with pytest.raises(
        coordinator_module.CoordinatorIntegrityError,
        match="multiple hard links",
    ):
        _coordinator(database_path, journal_path).run_foundation_for_testing(
            _write_planned_snapshots
        )

    assert opened == []
    assert database_path.read_bytes() == database_bytes
    assert head_path.read_bytes() == head_bytes
    assert journal.read_history()["events"] == []


def test_hardlinked_journal_file_is_rejected_before_start(tmp_path, monkeypatch):
    database_path = tmp_path / "journal-main-link-database.db"
    _database_uuid, journal_path, journal = _create_database(database_path)
    alias_path = tmp_path / "journal-main-hardlink-alias.sqlite3"
    hardlink_created = _hardlink_or_inject_link_count(
        monkeypatch, journal_path, alias_path
    )
    _assert_hardlink_fixture(journal_path, alias_path, hardlink_created)
    database_bytes = database_path.read_bytes()
    journal_bytes = journal_path.read_bytes()
    opened = []

    def forbidden_open(*_args, **_kwargs):
        opened.append(True)
        raise AssertionError("database opened before journal-link rejection")

    monkeypatch.setattr(
        coordinator_module, "_open_existing_database", forbidden_open
    )
    with pytest.raises(
        coordinator_module.CoordinatorIntegrityError,
        match="multiple hard links",
    ):
        _coordinator(database_path, alias_path).run_foundation_for_testing(
            _write_planned_snapshots
        )

    assert opened == []
    assert database_path.read_bytes() == database_bytes
    assert journal_path.read_bytes() == journal_bytes
    assert journal.read_history()["events"] == []


@pytest.mark.parametrize("suffix", ("-journal", "-wal", "-shm"))
def test_hardlinked_journal_sqlite_sidecars_are_rejected_before_start(
    tmp_path, monkeypatch, suffix,
):
    database_path = tmp_path / f"journal-sidecar-{suffix[1:]}-database.db"
    _database_uuid, journal_path, journal = _create_database(database_path)
    assert journal.read_history()["events"] == []
    sidecar_path = Path(str(journal_path) + suffix)
    sidecar_path.write_bytes(f"disposable {suffix} evidence".encode("ascii"))
    alias_path = tmp_path / f"external-{suffix[1:]}-alias"
    hardlink_created = _hardlink_or_inject_link_count(
        monkeypatch, sidecar_path, alias_path, checked_path=sidecar_path
    )
    _assert_hardlink_fixture(sidecar_path, alias_path, hardlink_created)

    database_bytes = database_path.read_bytes()
    journal_bytes = journal_path.read_bytes()
    head_path = Path(str(journal_path) + journal_module.HEAD_SUFFIX)
    lock_path = Path(str(journal_path) + journal_module.LOCK_SUFFIX)
    head_bytes = head_path.read_bytes()
    lock_bytes = lock_path.read_bytes()
    sidecar_bytes = sidecar_path.read_bytes()
    alias_bytes = alias_path.read_bytes()

    opened = []
    callback_work = []

    def forbidden_open(*_args, **_kwargs):
        opened.append(True)
        raise AssertionError("cohort database opened before sidecar rejection")

    monkeypatch.setattr(
        coordinator_module, "_open_existing_database", forbidden_open
    )
    with pytest.raises(
        coordinator_module.CoordinatorIntegrityError,
        match="multiple hard links",
    ):
        _coordinator(database_path, journal_path).run_foundation_for_testing(
            lambda *_args: callback_work.append("snapshot"),
            prepare_work=lambda *_args: callback_work.append("prepare"),
        )

    assert opened == []
    assert callback_work == []
    assert database_path.read_bytes() == database_bytes
    assert journal_path.read_bytes() == journal_bytes
    assert head_path.read_bytes() == head_bytes
    assert lock_path.read_bytes() == lock_bytes
    assert sidecar_path.read_bytes() == sidecar_bytes
    assert alias_path.read_bytes() == alias_bytes
    assert _snapshot_count(database_path) == 0


def test_journal_sqlite_sidecar_absence_is_permitted(tmp_path):
    database_path = tmp_path / "journal-sidecars-absent-database.db"
    _database_uuid, journal_path, _journal = _create_database(database_path)

    paths = coordinator_module._resolve_test_paths(database_path, journal_path)

    journal_sidecar_identities = paths[5]
    assert set(journal_sidecar_identities) == {"-journal", "-wal", "-shm"}
    assert journal_sidecar_identities == {
        "-journal": None,
        "-wal": None,
        "-shm": None,
    }


def test_single_link_journal_sqlite_sidecar_is_validated_and_allowed(tmp_path):
    database_path = tmp_path / "single-link-journal-sidecar-database.db"
    _database_uuid, journal_path, _journal = _create_database(database_path)
    sidecar_path = Path(str(journal_path) + "-shm")
    sidecar_path.write_bytes(b"disposable single-link sidecar")

    paths = coordinator_module._resolve_test_paths(database_path, journal_path)

    journal_sidecar_identities = paths[5]
    assert os.stat(sidecar_path).st_nlink == 1
    assert journal_sidecar_identities["-shm"] == (
        coordinator_module._file_identity(sidecar_path, "test sidecar")
    )


def test_journal_sqlite_sidecar_creation_and_removal_are_allowed(tmp_path):
    database_path = tmp_path / "journal-sidecar-lifecycle-database.db"
    _database_uuid, journal_path, journal = _create_database(database_path)
    sidecar_path = Path(str(journal_path) + "-shm")
    paths = coordinator_module._resolve_test_paths(database_path, journal_path)
    journal_sidecar_identities = paths[5]
    journal_identity = paths[3]
    assert journal_sidecar_identities["-shm"] is None

    sidecar_path.write_bytes(b"first disposable sidecar")
    coordinator_module._validate_journal_file_set(
        journal_path,
        journal_identity,
        sidecar_identities=journal_sidecar_identities,
    )
    first_identity = journal_sidecar_identities["-shm"]
    coordinator_module._validate_journal_file_set(
        journal_path,
        journal_identity,
        sidecar_identities=journal_sidecar_identities,
    )
    assert journal_sidecar_identities["-shm"] == first_identity

    sidecar_path.unlink()
    coordinator_module._validate_journal_file_set(
        journal_path,
        journal_identity,
        sidecar_identities=journal_sidecar_identities,
    )
    assert journal_sidecar_identities["-shm"] is None

    sidecar_path.write_bytes(b"replacement after legitimate removal")
    coordinator_module._validate_journal_file_set(
        journal_path,
        journal_identity,
        sidecar_identities=journal_sidecar_identities,
    )
    assert journal_sidecar_identities["-shm"] is not None

    outcome = _coordinator(
        database_path, journal_path
    ).run_foundation_for_testing(_write_planned_snapshots)
    assert outcome.transaction_state == "commit-verified"
    assert [event["event_type"] for event in journal.read_history()["events"]] == [
        "STARTED"
    ]


def test_persistent_journal_sidecar_replacement_is_detected_before_start(
    tmp_path, monkeypatch,
):
    database_path = tmp_path / "journal-sidecar-replacement-database.db"
    _database_uuid, journal_path, journal = _create_database(database_path)
    sidecar_path = Path(str(journal_path) + "-shm")
    sidecar_path.write_bytes(b"original sidecar")
    original_copy = tmp_path / "original-sidecar-copy.bin"
    shutil.copyfile(sidecar_path, original_copy)
    replacement_path = tmp_path / "replacement-sidecar.bin"
    replacement_bytes = b"replacement sidecar"
    replacement_path.write_bytes(replacement_bytes)
    database_bytes = database_path.read_bytes()
    journal_bytes = journal_path.read_bytes()
    head_path = Path(str(journal_path) + journal_module.HEAD_SUFFIX)
    head_bytes = head_path.read_bytes()
    original_open = coordinator_module._open_existing_database
    opened = []
    callback_work = []

    def replace_after_database_open(
        path, *, timeout, expected_identity=None,
    ):
        connection = original_open(
            path, timeout=timeout, expected_identity=expected_identity
        )
        os.replace(replacement_path, sidecar_path)
        opened.append(path)
        return connection

    monkeypatch.setattr(
        coordinator_module,
        "_open_existing_database",
        replace_after_database_open,
    )
    with pytest.raises(
        coordinator_module.CoordinatorIntegrityError,
        match="sidecar identity changed",
    ):
        _coordinator(database_path, journal_path).run_foundation_for_testing(
            lambda *_args: callback_work.append("snapshot"),
            prepare_work=lambda *_args: callback_work.append("prepare"),
        )

    assert opened == [database_path]
    assert callback_work == []
    assert original_copy.read_bytes() == b"original sidecar"
    assert sidecar_path.read_bytes() == replacement_bytes
    assert database_path.read_bytes() == database_bytes
    assert journal_path.read_bytes() == journal_bytes
    assert head_path.read_bytes() == head_bytes
    assert _snapshot_count(database_path) == 0
    assert journal.read_history()["events"] == []


def test_journal_sidecar_replacement_after_started_readback_blocks_snapshot_work(
    tmp_path, monkeypatch,
):
    database_path = tmp_path / "readback-sidecar-replacement-database.db"
    _database_uuid, journal_path, journal = _create_database(database_path)
    sidecar_path = Path(str(journal_path) + "-shm")
    sidecar_path.write_bytes(b"original sidecar")
    original_copy = tmp_path / "readback-original-sidecar.bin"
    shutil.copyfile(sidecar_path, original_copy)
    replacement_path = tmp_path / "readback-replacement-sidecar.bin"
    replacement_bytes = b"replacement after STARTED readback"
    replacement_path.write_bytes(replacement_bytes)
    original_pending_runs = coordinator_module.CohortRebuildJournal.pending_runs
    replaced = []
    callback_work = []

    def replace_after_started_readback(journal_object):
        pending = original_pending_runs(journal_object)
        if pending and not replaced:
            os.replace(sidecar_path, original_copy)
            os.replace(replacement_path, sidecar_path)
            replaced.append(True)
        return pending

    monkeypatch.setattr(
        coordinator_module.CohortRebuildJournal,
        "pending_runs",
        replace_after_started_readback,
    )
    outcome = _coordinator(
        database_path, journal_path
    ).run_foundation_for_testing(
        lambda *_args: callback_work.append("snapshot")
    )

    assert replaced == [True]
    assert callback_work == []
    assert outcome.transaction_state == "rollback-verified"
    assert outcome.journal_state == "UNRESOLVED"
    assert original_copy.read_bytes() == b"original sidecar"
    assert sidecar_path.read_bytes() == replacement_bytes
    assert _snapshot_count(database_path) == 0
    history = journal.read_history()
    assert [event["event_type"] for event in history["events"]] == ["STARTED"]
    assert set(journal.pending_runs()) == {outcome.plan.run_id}


def test_failed_outcome_revalidates_journal_sidecars_before_failed_append(
    tmp_path, monkeypatch,
):
    database_path = tmp_path / "failed-journal-sidecar-database.db"
    _database_uuid, journal_path, journal = _create_database(database_path)
    sidecar_path = Path(str(journal_path) + "-shm")
    sidecar_path.write_bytes(b"original sidecar")
    replacement_path = tmp_path / "failed-replacement-sidecar.bin"
    replacement_path.write_bytes(b"replacement sidecar")
    replacement_bytes = replacement_path.read_bytes()
    original_copy = tmp_path / "failed-original-sidecar-copy.bin"
    shutil.copyfile(sidecar_path, original_copy)
    original_run_state = coordinator_module._journal_run_state
    injected = []

    def replace_after_started_readback(journal_object, run_id):
        state = original_run_state(journal_object, run_id)
        if state[0] == "STARTED" and not injected:
            os.replace(sidecar_path, original_copy)
            os.replace(replacement_path, sidecar_path)
            injected.append(True)
        return state

    monkeypatch.setattr(
        coordinator_module, "_journal_run_state", replace_after_started_readback
    )

    def fail_after_snapshot_write(transaction, plan):
        _write_planned_snapshots(transaction, plan)
        raise RuntimeError("injected snapshot failure")

    outcome = _coordinator(
        database_path, journal_path
    ).run_foundation_for_testing(fail_after_snapshot_write)

    assert injected == [True]
    assert outcome.transaction_state == "rollback-verified"
    assert outcome.verification_status == "rollback-verified-isolation-unresolved"
    assert outcome.journal_state == "UNRESOLVED"
    assert original_copy.read_bytes() == b"original sidecar"
    assert sidecar_path.read_bytes() == replacement_bytes
    assert _snapshot_count(database_path) == 0
    history = journal.read_history()
    assert [event["event_type"] for event in history["events"]] == ["STARTED"]
    assert set(journal.pending_runs()) == {outcome.plan.run_id}


def test_symlink_to_outside_temp_path_is_rejected(tmp_path):
    approved_root = Path(tempfile.gettempdir()).resolve()
    with tempfile.TemporaryDirectory(
        prefix="methodmarker-a2-c1-r2-symlink-",
        dir=approved_root.parent,
    ) as outside_dir:
        outside_file = Path(outside_dir) / "disposable-target.db"
        outside_file.write_bytes(b"temporary test target")
        alias = tmp_path / "outside-symlink.db"
        try:
            alias.symlink_to(outside_file)
        except (OSError, NotImplementedError) as exc:
            warnings.warn(
                "Coordinator symlink fixture could not be created; existing "
                f"journal reparse-point tests cover this platform: {exc}",
                RuntimeWarning,
                stacklevel=2,
            )
            alias = outside_file
        with pytest.raises(
            coordinator_module.CoordinatorIntegrityError,
            match="inside the system temporary directory",
        ):
            coordinator_module._resolve_test_paths(
                alias, tmp_path / "unused-journal"
            )


def test_missing_filesystem_identity_metadata_fails_closed_before_start(
    tmp_path, monkeypatch,
):
    database_path = tmp_path / "missing-link-metadata.db"
    _database_uuid, journal_path, journal = _create_database(database_path)
    original_bytes = database_path.read_bytes()
    actual_lstat = os.lstat
    database_key = os.path.normcase(os.path.abspath(database_path))
    real_info = actual_lstat(database_path)
    incomplete = SimpleNamespace(
        st_mode=real_info.st_mode,
        st_dev=real_info.st_dev,
        st_ino=real_info.st_ino,
        st_file_attributes=getattr(real_info, "st_file_attributes", 0),
    )

    def missing_link_count(path, *args, **kwargs):
        path_key = os.path.normcase(os.path.abspath(os.fspath(path)))
        if path_key == database_key:
            return incomplete
        return actual_lstat(path, *args, **kwargs)

    monkeypatch.setattr(coordinator_module.os, "lstat", missing_link_count)
    with pytest.raises(
        coordinator_module.CoordinatorIntegrityError,
        match="identity or hard-link count is unavailable",
    ):
        _coordinator(database_path, journal_path).run_foundation_for_testing(
            _write_planned_snapshots
        )

    assert database_path.read_bytes() == original_bytes
    assert _snapshot_count(database_path) == 0
    assert journal.read_history()["events"] == []


def test_database_identity_replacement_between_validation_and_open_fails_closed(
    tmp_path, monkeypatch,
):
    original_dir = tmp_path / "original-target"
    replacement_dir = tmp_path / "replacement-target"
    original_dir.mkdir()
    replacement_dir.mkdir()
    database_path = original_dir / "target.db"
    _database_uuid, journal_path, journal = _create_database(database_path)
    replacement_path = replacement_dir / "replacement.db"
    _create_database(replacement_path)
    original_bytes = database_path.read_bytes()
    replacement_bytes = replacement_path.read_bytes()
    original_backup = tmp_path / "original-database-backup.bin"
    shutil.copyfile(database_path, original_backup)
    real_open = coordinator_module._open_existing_database
    opened = []

    def replace_before_sqlite_open(
        path, *, timeout, expected_identity=None,
    ):
        os.replace(replacement_path, path)
        opened.append(path)
        return real_open(
            path, timeout=timeout, expected_identity=expected_identity
        )

    monkeypatch.setattr(
        coordinator_module,
        "_open_existing_database",
        replace_before_sqlite_open,
    )
    with pytest.raises(
        coordinator_module.CoordinatorIntegrityError,
        match="filesystem identity changed",
    ):
        _coordinator(database_path, journal_path).run_foundation_for_testing(
            _write_planned_snapshots
        )

    assert opened == [database_path]
    assert original_backup.read_bytes() == original_bytes
    assert database_path.read_bytes() == replacement_bytes
    assert journal.read_history()["events"] == []


def test_committed_foundation_snapshot_remains_pending_without_terminal_proof(
    tmp_path,
):
    database_path = tmp_path / "reader-publication-limitation.db"
    _database_uuid, journal_path, journal = _create_database(database_path)
    outcome = _coordinator(
        database_path, journal_path
    ).run_foundation_for_testing(_write_planned_snapshots)

    assert outcome.publication_status == "disabled"
    assert outcome.freshness_status is None
    assert outcome.journal_state == "STARTED"
    assert set(journal.pending_runs()) == {outcome.plan.run_id}
    connection = sqlite3.connect(database_path)
    try:
        node = cohort_nodes.get_node("class-a", conn=connection)
    finally:
        connection.close()
    assert node is not None
    assert node["freshness_status"] == "rebuild_pending"
    assert node["journal_freshness"]["operation_state"] == "pending"


def test_start_append_failure_with_rollback_error_is_not_claimed_rolled_back(
    tmp_path, monkeypatch,
):
    database_path = tmp_path / "start-append-rollback-error.db"
    _database_uuid, journal_path, journal = _create_database(database_path)
    real_open = coordinator_module._open_existing_database
    opened = {}

    class RollbackRaises:
        def __init__(self, connection):
            object.__setattr__(self, "_wrapped", connection)
            object.__setattr__(self, "close_called", False)

        def __getattr__(self, name):
            return getattr(self._wrapped, name)

        def rollback(self):
            raise sqlite3.OperationalError("injected rollback failure")

        def close(self):
            object.__setattr__(self, "close_called", True)
            return self._wrapped.close()

    def wrapped_open(path, *, timeout, expected_identity=None):
        connection = RollbackRaises(real_open(
            path, timeout=timeout, expected_identity=expected_identity
        ))
        opened["connection"] = connection
        return connection

    monkeypatch.setattr(coordinator_module, "_open_existing_database", wrapped_open)
    monkeypatch.setattr(
        coordinator_module.CohortRebuildJournal,
        "append_started",
        lambda *_args, **_kwargs: (_ for _ in ()).throw(
            journal_module.JournalWriteError("failed before persistence")
        ),
    )

    outcome = _coordinator(
        database_path, journal_path
    ).run_foundation_for_testing(_write_planned_snapshots)

    assert outcome.transaction_state == "rollback-verified"
    assert outcome.verification_status == "rollback-verified"
    assert outcome.journal_state == "NOT_RECORDED"
    assert "rollback raised" not in outcome.error
    assert opened["connection"].close_called is True
    assert journal.read_history()["events"] == []
    assert _snapshot_count(database_path) == 0


def test_started_append_that_persisted_before_error_is_failed_only_after_rollback(
    tmp_path, monkeypatch,
):
    database_path = tmp_path / "start-append-after-persist.db"
    _database_uuid, journal_path, journal = _create_database(database_path)
    real_append = journal_module.CohortRebuildJournal.append_started

    def persist_then_raise(self, *args, **kwargs):
        real_append(self, *args, **kwargs)
        raise journal_module.JournalWriteError("injected post-persistence error")

    monkeypatch.setattr(
        journal_module.CohortRebuildJournal, "append_started", persist_then_raise
    )
    outcome = _coordinator(
        database_path, journal_path
    ).run_foundation_for_testing(_write_planned_snapshots)

    assert outcome.transaction_state == "rollback-verified"
    assert outcome.journal_state == "FAILED"
    assert _snapshot_count(database_path) == 0
    history = journal.read_history()
    assert [event["event_type"] for event in history["events"]] == [
        "STARTED", "FAILED"
    ]


def test_started_readback_failure_is_reconciled_from_durable_history(
    tmp_path, monkeypatch,
):
    database_path = tmp_path / "started-readback-failure.db"
    _database_uuid, journal_path, journal = _create_database(database_path)
    real_pending = journal_module.CohortRebuildJournal.pending_runs
    calls = {"count": 0}

    def fail_second_pending_read(self):
        calls["count"] += 1
        if calls["count"] == 2:
            raise journal_module.JournalUnreadableError(
                "injected STARTED readback failure"
            )
        return real_pending(self)

    monkeypatch.setattr(
        journal_module.CohortRebuildJournal,
        "pending_runs",
        fail_second_pending_read,
    )
    outcome = _coordinator(
        database_path, journal_path
    ).run_foundation_for_testing(_write_planned_snapshots)

    assert outcome.transaction_state == "rollback-verified"
    assert outcome.journal_state == "FAILED"
    assert _snapshot_count(database_path) == 0
    assert [event["event_type"] for event in journal.read_history()["events"]] == [
        "STARTED", "FAILED"
    ]


def test_unreadable_started_readback_does_not_append_failed_without_proof(
    tmp_path, monkeypatch,
):
    database_path = tmp_path / "unreadable-started-readback.db"
    database_uuid, journal_path, journal = _create_database(database_path)
    real_read_history = journal_module.CohortRebuildJournal.read_history
    calls = {"count": 0}

    def fail_after_initial_pending_read(self):
        calls["count"] += 1
        if calls["count"] >= 2:
            raise journal_module.JournalUnreadableError(
                "injected unreadable STARTED readback"
            )
        return real_read_history(self)

    monkeypatch.setattr(
        journal_module.CohortRebuildJournal,
        "read_history",
        fail_after_initial_pending_read,
    )
    outcome = _coordinator(
        database_path, journal_path
    ).run_foundation_for_testing(_write_planned_snapshots)

    assert outcome.transaction_state == "rollback-verified"
    assert outcome.journal_state == "UNRESOLVED"
    assert "journal state could not be verified" in outcome.error
    assert _snapshot_count(database_path) == 0
    history = journal_module.validate_journal(journal_path, database_uuid)
    assert [event["event_type"] for event in history["events"]] == ["STARTED"]
    assert history["runs"][outcome.plan.run_id]["state"] == "STARTED"


def test_callback_rollback_error_is_resolved_after_connection_close(
    tmp_path, monkeypatch,
):
    database_path = tmp_path / "callback-rollback-error.db"
    _database_uuid, journal_path, journal = _create_database(database_path)
    real_open = coordinator_module._open_existing_database
    opened = {}

    class RollbackRaises:
        def __init__(self, connection):
            object.__setattr__(self, "_wrapped", connection)
            object.__setattr__(self, "close_called", False)

        def __getattr__(self, name):
            return getattr(self._wrapped, name)

        def rollback(self):
            raise sqlite3.OperationalError("injected callback rollback failure")

        def close(self):
            object.__setattr__(self, "close_called", True)
            return self._wrapped.close()

    def wrapped_open(path, *, timeout, expected_identity=None):
        connection = RollbackRaises(real_open(
            path, timeout=timeout, expected_identity=expected_identity
        ))
        opened["connection"] = connection
        return connection

    monkeypatch.setattr(coordinator_module, "_open_existing_database", wrapped_open)

    def fail_snapshot(transaction, plan):
        _write_planned_snapshots(transaction, plan, only_first=True)
        raise RuntimeError("injected callback failure")

    outcome = _coordinator(
        database_path, journal_path
    ).run_foundation_for_testing(fail_snapshot)

    assert outcome.transaction_state == "rollback-verified"
    assert outcome.journal_state == "FAILED"
    assert opened["connection"].close_called is True
    assert _snapshot_count(database_path) == 0
    assert journal.read_history()["runs"][outcome.plan.run_id]["state"] == "FAILED"


def test_final_cleanup_closes_connection_when_rollback_raises(tmp_path, monkeypatch):
    database_path = tmp_path / "final-cleanup-rollback-error.db"
    _database_uuid, journal_path, journal = _create_database(database_path)
    real_open = coordinator_module._open_existing_database
    opened = {}

    class RollbackRaises:
        def __init__(self, connection):
            object.__setattr__(self, "_wrapped", connection)
            object.__setattr__(self, "close_called", False)

        def __getattr__(self, name):
            return getattr(self._wrapped, name)

        def rollback(self):
            raise sqlite3.OperationalError("injected cleanup rollback failure")

        def close(self):
            object.__setattr__(self, "close_called", True)
            return self._wrapped.close()

    def wrapped_open(path, *, timeout, expected_identity=None):
        connection = RollbackRaises(real_open(
            path, timeout=timeout, expected_identity=expected_identity
        ))
        opened["connection"] = connection
        return connection

    monkeypatch.setattr(coordinator_module, "_open_existing_database", wrapped_open)

    def interrupt_snapshot(_transaction, _plan):
        raise KeyboardInterrupt("injected interruption")

    with pytest.raises(KeyboardInterrupt, match="injected interruption"):
        _coordinator(database_path, journal_path).run_foundation_for_testing(
            interrupt_snapshot
        )

    assert opened["connection"].close_called is True
    assert _snapshot_count(database_path) == 0
    assert len(journal.pending_runs()) == 1
    with journal.acquire_lock(timeout=0) as lock:
        assert lock.is_owned


def test_failed_rollback_and_close_remain_ambiguous_without_false_failed_event(
    tmp_path, monkeypatch,
):
    database_path = tmp_path / "unresolved-rollback-and-close.db"
    _database_uuid, journal_path, journal = _create_database(database_path)
    real_open = coordinator_module._open_existing_database
    opened = {}

    class RollbackAndCloseRaise:
        def __init__(self, connection):
            object.__setattr__(self, "_wrapped", connection)

        def __getattr__(self, name):
            return getattr(self._wrapped, name)

        def rollback(self):
            raise sqlite3.OperationalError("injected rollback failure")

        def close(self):
            raise sqlite3.OperationalError("injected close failure")

    def wrapped_open(path, *, timeout, expected_identity=None):
        connection = RollbackAndCloseRaise(real_open(
            path, timeout=timeout, expected_identity=expected_identity
        ))
        opened["connection"] = connection
        return connection

    monkeypatch.setattr(coordinator_module, "_open_existing_database", wrapped_open)

    def fail_snapshot(transaction, plan):
        _write_planned_snapshots(transaction, plan, only_first=True)
        raise RuntimeError("injected callback failure")

    outcome = _coordinator(
        database_path, journal_path
    ).run_foundation_for_testing(fail_snapshot)

    assert outcome.transaction_state == "ambiguous"
    assert outcome.verification_status == "unresolved"
    assert outcome.journal_state == "STARTED"
    assert "rollback error" in outcome.error
    assert "connection close error" in outcome.error
    assert _snapshot_count(database_path) == 0
    assert [event["event_type"] for event in journal.read_history()["events"]] == [
        "STARTED"
    ]
    opened["connection"]._wrapped.rollback()
    opened["connection"]._wrapped.close()


def test_failed_event_write_failure_leaves_verified_rollback_pending(
    tmp_path, monkeypatch,
):
    database_path = tmp_path / "failed-event-write-error.db"
    _database_uuid, journal_path, journal = _create_database(database_path)
    monkeypatch.setattr(
        journal_module.CohortRebuildJournal,
        "append_failed",
        lambda *_args, **_kwargs: (_ for _ in ()).throw(
            journal_module.JournalWriteError("injected FAILED write error")
        ),
    )

    def fail_snapshot(transaction, plan):
        _write_planned_snapshots(transaction, plan, only_first=True)
        raise RuntimeError("injected callback failure")

    outcome = _coordinator(
        database_path, journal_path
    ).run_foundation_for_testing(fail_snapshot)

    assert outcome.transaction_state == "rollback-verified"
    assert outcome.verification_status == "rollback-verified-journal-pending"
    assert outcome.journal_state == "STARTED"
    assert _snapshot_count(database_path) == 0
    assert [event["event_type"] for event in journal.read_history()["events"]] == [
        "STARTED"
    ]


def test_commit_succeeds_then_raises_is_independently_verified_but_unpublished(
    tmp_path, monkeypatch,
):
    database_path = tmp_path / "commit-then-raise.db"
    _database_uuid, journal_path, journal = _create_database(database_path)
    real_open = coordinator_module._open_existing_database

    class CommitThenRaise:
        def __init__(self, connection):
            object.__setattr__(self, "_wrapped", connection)

        def __getattr__(self, name):
            return getattr(self._wrapped, name)

        def commit(self):
            self._wrapped.commit()
            raise sqlite3.OperationalError("commit persisted before exception")

    monkeypatch.setattr(
        coordinator_module,
        "_open_existing_database",
        lambda path, *, timeout, expected_identity=None: CommitThenRaise(
            real_open(
                path, timeout=timeout, expected_identity=expected_identity
            )
        ),
    )

    outcome = _coordinator(
        database_path, journal_path
    ).run_foundation_for_testing(_write_planned_snapshots)

    assert outcome.transaction_state == "commit-verified"
    assert outcome.verification_status == "verified"
    assert outcome.journal_state == "STARTED"
    assert outcome.publication_status == "disabled"
    assert outcome.freshness_status is None
    assert _snapshot_count(database_path) == len(outcome.plan.expected_nodes)
    assert [event["event_type"] for event in journal.read_history()["events"]] == [
        "STARTED"
    ]


def test_normal_commit_with_independent_verification_error_is_not_success(
    tmp_path, monkeypatch,
):
    database_path = tmp_path / "post-commit-verifier-error.db"
    _database_uuid, journal_path, journal = _create_database(database_path)

    def fail_verification(*_args, **_kwargs):
        raise RuntimeError("injected independent verification failure")

    monkeypatch.setattr(
        coordinator_module, "_verify_committed_state", fail_verification
    )
    outcome = _coordinator(
        database_path, journal_path
    ).run_foundation_for_testing(_write_planned_snapshots)

    assert outcome.transaction_state == "ambiguous"
    assert outcome.verification_status == "unresolved"
    assert outcome.journal_state == "STARTED"
    assert outcome.freshness_status is None
    assert _snapshot_count(database_path) == len(outcome.plan.expected_nodes)
    assert [event["event_type"] for event in journal.read_history()["events"]] == [
        "STARTED"
    ]


@pytest.mark.parametrize("mutation, message", [
    ("DROP INDEX idx_node_latest", "index contract"),
    ("CREATE INDEX extra_snapshot ON cohort_node(notes)", "index contract"),
    ("ALTER TABLE cohort_node ADD COLUMN unexpected TEXT", "columns do not match"),
    ("CREATE TRIGGER extra_snapshot_trigger AFTER INSERT ON cohort_node BEGIN SELECT 1; END",
     "Unexpected triggers"),
])
def test_snapshot_exact_schema_rejects_tampering(tmp_path, mutation, message):
    path = tmp_path / "tampered.db"
    _create_database(path)
    with sqlite3.connect(path) as conn:
        coordinator_module._validate_database(conn)
        conn.execute(mutation)
        with pytest.raises(coordinator_module.CoordinatorIntegrityError, match=message):
            coordinator_module._validate_database(conn)


def test_v004_upgrade_preserves_snapshot_without_inventing_provenance(tmp_path):
    path = tmp_path / "upgrade.db"
    _create_database(path)
    with sqlite3.connect(path) as conn:
        cohort_nodes.rebuild_node("class-a", conn=conn)
        before = conn.execute(
            "SELECT node_id, data_version, computed_at, attempt_count FROM cohort_node"
        ).fetchall()
        assert before
        # Simulate the precise pre-005 schema and local migration ledger.
        conn.execute("ALTER TABLE cohort_node DROP COLUMN evidence_provenance")
        conn.execute("DELETE FROM cohort_schema_migration WHERE version = ?",
                     (cohort_nodes.SNAPSHOT_PROVENANCE_MIGRATION,))
        conn.commit()
        with pytest.raises(coordinator_module.CoordinatorIntegrityError, match="005"):
            coordinator_module._validate_database(conn)
        for _ in range(2):
            cohort_nodes.ensure_schema(conn)
            coordinator_module._validate_database(conn)
        assert conn.execute(
            "SELECT node_id, data_version, computed_at, attempt_count FROM cohort_node"
        ).fetchall() == before
        assert conn.execute("SELECT evidence_provenance FROM cohort_node").fetchall() == [(None,)]
