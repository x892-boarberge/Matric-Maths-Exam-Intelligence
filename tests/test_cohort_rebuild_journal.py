import json
import os
import sqlite3
import subprocess
import sys
import threading
import time
import uuid
from pathlib import Path

import pytest

from src.tutor import cohort_rebuild_journal as rebuild_journal


def _create_journal(tmp_path):
    tmp_path.mkdir(parents=True, exist_ok=True)
    database_path = tmp_path / "learners.db"
    conn = sqlite3.connect(database_path)
    database_uuid = rebuild_journal.provision_database_identity(conn)
    conn.close()
    journal_path = tmp_path / "cohort-rebuild-journal.sqlite3"
    journal = rebuild_journal.create_journal(journal_path, database_uuid)
    return database_path, database_uuid, journal_path, journal


def _start(journal, run_id, nodes=("class_a", "class_b"), generation=12):
    with journal.acquire_lock() as lock:
        return journal.append_started(
            lock, run_id, list(nodes), generation
        )


def _head_path(journal_path):
    return Path(str(journal_path) + rebuild_journal.HEAD_SUFFIX)


def _write_consistent_head(
    path, *, sequence=None, event_checksum=None, database_uuid=None,
    schema_version=None
):
    head_path = _head_path(path)
    head = json.loads(head_path.read_text(encoding="utf-8"))
    if sequence is not None:
        head["sequence"] = sequence
    if event_checksum is not None:
        head["event_checksum"] = event_checksum
    if database_uuid is not None:
        head["database_uuid"] = database_uuid
    if schema_version is not None:
        head["schema_version"] = schema_version
    head["checksum"] = rebuild_journal._head_checksum(head)
    head_path.write_text(
        rebuild_journal._canonical_json(head), encoding="utf-8"
    )


class _CommitFailure:
    def __init__(self, connection, *, after_commit=False):
        object.__setattr__(self, "_connection", connection)
        object.__setattr__(self, "_after_commit", after_commit)

    def __getattr__(self, name):
        return getattr(self._connection, name)

    def __setattr__(self, name, value):
        setattr(self._connection, name, value)

    def commit(self):
        if self._after_commit:
            self._connection.commit()
        raise sqlite3.OperationalError("injected commit failure")


class _CommitAndRollbackFailure:
    def __init__(self, connection):
        object.__setattr__(self, "_connection", connection)

    def __getattr__(self, name):
        return getattr(self._connection, name)

    def __setattr__(self, name, value):
        setattr(self._connection, name, value)

    def commit(self):
        raise sqlite3.OperationalError("injected original operation failure")

    def rollback(self):
        raise sqlite3.OperationalError("injected rollback failure")


def test_identity_and_journal_creation_are_versioned_and_bound(tmp_path):
    database_path, database_uuid, journal_path, journal = _create_journal(tmp_path)
    conn = sqlite3.connect(database_path)
    try:
        assert rebuild_journal.read_database_identity(conn) == database_uuid
        with pytest.raises(
            rebuild_journal.DatabaseIdentityError, match="already exists"
        ):
            rebuild_journal.provision_database_identity(conn)
    finally:
        conn.close()

    history = rebuild_journal.validate_journal(journal_path, database_uuid)
    assert history["database_uuid"] == database_uuid
    assert history["events"] == []
    with pytest.raises(rebuild_journal.DatabaseIdentityError, match="different"):
        rebuild_journal.validate_journal(journal_path, str(uuid.uuid4()))
    assert journal.database_uuid == database_uuid

    conn = sqlite3.connect(journal_path)
    try:
        conn.execute(
            "UPDATE journal_meta SET schema_version = ? WHERE singleton_id = 1",
            (rebuild_journal.JOURNAL_SCHEMA_VERSION + 1,),
        )
        conn.commit()
    finally:
        conn.close()
    with pytest.raises(rebuild_journal.JournalVersionError):
        rebuild_journal.validate_journal(journal_path, database_uuid)


def test_journal_creation_never_replaces_existing_file(tmp_path):
    existing_path = tmp_path / "existing.sqlite3"
    original_bytes = b"existing journal data"
    existing_path.write_bytes(original_bytes)
    with pytest.raises(rebuild_journal.JournalCorruptError, match="refusing"):
        rebuild_journal.create_journal(existing_path, str(uuid.uuid4()))
    assert existing_path.read_bytes() == original_bytes


def test_database_identity_is_immutable(tmp_path):
    database_path, database_uuid, _journal_path, _journal = _create_journal(
        tmp_path
    )
    conn = sqlite3.connect(database_path)
    try:
        with pytest.raises(sqlite3.IntegrityError, match="immutable"):
            conn.execute(
                f"UPDATE {rebuild_journal.IDENTITY_TABLE} "
                "SET database_uuid = ?",
                (str(uuid.uuid4()),),
            )
        with pytest.raises(sqlite3.IntegrityError, match="immutable"):
            conn.execute(
                f"DELETE FROM {rebuild_journal.IDENTITY_TABLE}"
            )
        with pytest.raises(sqlite3.IntegrityError, match="immutable"):
            conn.execute(
                f"INSERT OR REPLACE INTO {rebuild_journal.IDENTITY_TABLE} "
                "(singleton_id, schema_version, database_uuid, created_at) "
                "VALUES (1, ?, ?, 'replacement')",
                (rebuild_journal.IDENTITY_SCHEMA_VERSION, str(uuid.uuid4())),
            )
        conn.rollback()
        assert rebuild_journal.read_database_identity(conn) == database_uuid
    finally:
        conn.close()


@pytest.mark.parametrize(
    ("table_kind", "column"),
    [
        ("identity", "singleton_id"),
        ("identity", "schema_version"),
        ("identity", "database_uuid"),
        ("identity", "created_at"),
        ("event", "sequence"),
        ("event", "run_id"),
        ("event", "event_type"),
        ("event", "event_json"),
        ("event", "previous_checksum"),
        ("event", "checksum"),
    ],
)
def test_immutable_triggers_block_updates_to_every_column(
    tmp_path, table_kind, column
):
    database_path, _database_uuid, journal_path, journal = _create_journal(
        tmp_path
    )
    if table_kind == "identity":
        values = {
            "singleton_id": 2,
            "schema_version": 2,
            "database_uuid": str(uuid.uuid4()),
            "created_at": "changed",
        }
        conn = sqlite3.connect(database_path)
        table = rebuild_journal.IDENTITY_TABLE
        expected_message = "cohort database identity is immutable"
        where = " WHERE singleton_id = 1"
    else:
        _start(journal, str(uuid.uuid4()), nodes=("class_a",), generation=1)
        values = {
            "sequence": 2,
            "run_id": str(uuid.uuid4()),
            "event_type": "FAILED",
            "event_json": "{}",
            "previous_checksum": "1" * 64,
            "checksum": "2" * 64,
        }
        conn = sqlite3.connect(journal_path)
        table = "journal_event"
        expected_message = "journal events are append-only"
        where = " WHERE sequence = 1"

    try:
        with pytest.raises(sqlite3.IntegrityError, match=expected_message):
            conn.execute(
                f"UPDATE {table} SET {column} = ?{where}",
                (values[column],),
            )
    finally:
        conn.close()


@pytest.mark.parametrize(
    ("table_kind", "variation", "accept"),
    [
    ("identity", "outer-whitespace", True),
    ("identity", "internal-whitespace", False),
    ("identity", "quoted-trigger", False),
    ("identity", "quoted-table", False),
    ("identity", "renamed-trigger", False),
    ("event", "outer-whitespace", True),
    ("event", "internal-whitespace", False),
    ("event", "quoted-trigger", False),
    ("event", "quoted-table", False),
    ("event", "renamed-trigger", False),
    ],
)
def test_trigger_text_variations_preserve_fail_closed_validation(
    tmp_path, table_kind, variation, accept
):
    database_path, database_uuid, journal_path, journal = _create_journal(
        tmp_path
    )
    if table_kind == "identity":
        conn = sqlite3.connect(database_path)
        definitions = rebuild_journal._identity_trigger_definitions()
        trigger = "mm_cohort_database_identity_no_update"
        table = rebuild_journal.IDENTITY_TABLE
        validate = lambda: rebuild_journal.read_database_identity(conn)
        expected_error = rebuild_journal.DatabaseIdentityError
    else:
        _start(journal, str(uuid.uuid4()), nodes=("class_a",), generation=1)
        conn = sqlite3.connect(journal_path)
        definitions = rebuild_journal._journal_event_trigger_definitions()
        trigger = "journal_event_no_update"
        table = "journal_event"
        validate = lambda: rebuild_journal.validate_journal(
            journal_path, database_uuid
        )
        expected_error = rebuild_journal.JournalCorruptError

    canonical = definitions[trigger]
    if variation == "outer-whitespace":
        replacement = "\n \t" + canonical + "\n \t"
    elif variation == "internal-whitespace":
        replacement = canonical.replace("BEFORE UPDATE", "BEFORE  UPDATE", 1)
    elif variation == "quoted-trigger":
        replacement = canonical.replace(
            f"TRIGGER {trigger}", f'TRIGGER "{trigger}"', 1
        )
    elif variation == "quoted-table":
        replacement = canonical.replace(
            f"ON {table} ", f'ON "{table}" ', 1
        )
    else:
        replacement = canonical.replace(trigger, trigger + "_renamed", 1)

    try:
        conn.execute(f"DROP TRIGGER {trigger}")
        conn.execute(replacement)
        conn.commit()
        if accept:
            validate()
        else:
            with pytest.raises(expected_error):
                validate()
    finally:
        conn.close()


def test_concurrent_identity_provisioning_has_one_winner(tmp_path):
    database_path = tmp_path / "concurrent-identity.db"
    barrier = threading.Barrier(2)
    results = []

    def provision():
        conn = sqlite3.connect(database_path, timeout=5)
        try:
            barrier.wait(timeout=5)
            results.append(
                rebuild_journal.provision_database_identity(conn)
            )
        except rebuild_journal.DatabaseIdentityError as exc:
            results.append(exc)
        finally:
            conn.close()

    threads = [threading.Thread(target=provision) for _ in range(2)]
    for thread in threads:
        thread.start()
    for thread in threads:
        thread.join(timeout=10)
    assert all(not thread.is_alive() for thread in threads)
    assert sum(isinstance(result, str) for result in results) == 1
    assert sum(
        isinstance(result, rebuild_journal.DatabaseIdentityError)
        for result in results
    ) == 1


def test_processes_racing_to_provision_identity_have_one_winner(tmp_path):
    database_path = tmp_path / "process-identity.db"
    start_path = tmp_path / "start-identity-race"
    release_path = tmp_path / "release-identity-race"
    database_lock = sqlite3.connect(database_path, timeout=15)
    database_lock.execute("BEGIN IMMEDIATE")
    children = []
    for index in range(2):
        ready_path = tmp_path / f"identity-ready-{index}"
        blocked_path = tmp_path / f"identity-blocked-{index}"
        result_path = tmp_path / f"identity-result-{index}"
        child_script = (
            "import sqlite3, sys, time\n"
            "from pathlib import Path\n"
            "from src.tutor.cohort_rebuild_journal import "
            "provision_database_identity\n"
            "database, ready, start, blocked, release, result = "
            "map(Path, sys.argv[1:])\n"
            "ready.write_text('ready', encoding='ascii')\n"
            "deadline = time.monotonic() + 10\n"
            "while not start.exists() and time.monotonic() < deadline:\n"
            "    time.sleep(0.01)\n"
            "if not start.exists(): raise TimeoutError('start signal missing')\n"
            "conn = sqlite3.connect(database, timeout=0.35)\n"
            "statements = []\n"
            "conn.set_trace_callback(lambda sql: "
            "statements.append(sql.strip().upper()))\n"
            "try:\n"
            "    try:\n"
            "        provision_database_identity(conn)\n"
            "    except sqlite3.OperationalError as exc:\n"
            "        if ('locked' in str(exc).lower() and "
            "statements and statements[-1] == 'BEGIN IMMEDIATE'):\n"
            "            blocked.write_text('locked at BEGIN IMMEDIATE', "
            "encoding='ascii')\n"
            "        else:\n"
            "            blocked.write_text('unexpected: ' + str(exc), "
            "encoding='utf-8')\n"
            "            raise\n"
            "    else:\n"
            "        blocked.write_text('unexpected success', encoding='ascii')\n"
            "finally:\n"
            "    conn.close()\n"
            "deadline = time.monotonic() + 20\n"
            "while not release.exists() and time.monotonic() < deadline:\n"
            "    time.sleep(0.01)\n"
            "if not release.exists(): "
            "raise TimeoutError('release signal missing')\n"
            "conn = sqlite3.connect(database, timeout=15)\n"
            "try:\n"
            "    value = provision_database_identity(conn)\n"
            "    result.write_text('ok:' + value, encoding='ascii')\n"
            "except Exception as exc:\n"
            "    result.write_text(type(exc).__name__ + ':' + str(exc), "
            "encoding='utf-8')\n"
            "finally:\n"
            "    conn.close()\n"
        )
        try:
            child = subprocess.Popen(
                [
                    sys.executable, "-c", child_script, str(database_path),
                    str(ready_path), str(start_path), str(blocked_path),
                    str(release_path), str(result_path),
                ],
                cwd=Path(__file__).resolve().parents[1],
                stdout=subprocess.DEVNULL,
                stderr=subprocess.PIPE,
                text=True,
            )
        except Exception:
            for existing_child in children:
                if existing_child.poll() is None:
                    existing_child.terminate()
                    existing_child.wait(timeout=10)
                if existing_child.stderr:
                    existing_child.stderr.close()
            if database_lock.in_transaction:
                database_lock.rollback()
            database_lock.close()
            raise
        children.append(child)
    try:
        deadline = time.monotonic() + 10
        while time.monotonic() < deadline:
            if all(
                (tmp_path / f"identity-ready-{index}").exists()
                for index in range(2)
            ):
                break
            time.sleep(0.02)
        assert all(
            (tmp_path / f"identity-ready-{index}").exists()
            for index in range(2)
        )
        start_path.write_text("go", encoding="ascii")
        deadline = time.monotonic() + 10
        while time.monotonic() < deadline:
            if all(
                (tmp_path / f"identity-blocked-{index}").exists()
                for index in range(2)
            ):
                break
            time.sleep(0.02)
        blocked_results = [
            (tmp_path / f"identity-blocked-{index}").read_text(
                encoding="utf-8"
            )
            if (tmp_path / f"identity-blocked-{index}").exists()
            else "missing"
            for index in range(2)
        ]
        assert blocked_results == [
            "locked at BEGIN IMMEDIATE",
            "locked at BEGIN IMMEDIATE",
        ], (
            "each child must receive SQLITE_BUSY at BEGIN IMMEDIATE while "
            "the parent lock is held"
        )
        database_lock.commit()
        release_path.write_text("go", encoding="ascii")
        for child in children:
            child.wait(timeout=20)
            assert child.returncode == 0, child.stderr.read()
        results = [
            (tmp_path / f"identity-result-{index}").read_text(
                encoding="utf-8"
            )
            for index in range(2)
        ]
        assert sum(result.startswith("ok:") for result in results) == 1
        assert sum(
            result.startswith("DatabaseIdentityError:")
            for result in results
        ) == 1
    finally:
        for child in children:
            if child.poll() is None:
                child.terminate()
                child.wait(timeout=10)
            if child.stderr:
                child.stderr.close()
        if database_lock.in_transaction:
            database_lock.rollback()
        database_lock.close()


def test_database_replacement_at_same_path_has_a_new_detectable_identity(
    tmp_path,
):
    original_path = tmp_path / "learners.db"
    conn = sqlite3.connect(original_path)
    original_uuid = rebuild_journal.provision_database_identity(conn)
    conn.close()
    journal_path = tmp_path / "replacement-test.sqlite3"
    rebuild_journal.create_journal(journal_path, original_uuid)

    replacement_path = tmp_path / "replacement.db"
    conn = sqlite3.connect(replacement_path)
    replacement_uuid = rebuild_journal.provision_database_identity(conn)
    conn.close()
    os.replace(replacement_path, original_path)

    conn = sqlite3.connect(original_path)
    try:
        assert rebuild_journal.read_database_identity(conn) == replacement_uuid
    finally:
        conn.close()
    with pytest.raises(rebuild_journal.DatabaseIdentityError, match="different"):
        rebuild_journal.validate_journal(journal_path, replacement_uuid)


def test_identity_provisioning_rolls_back_after_commit_failure(tmp_path):
    database_path = tmp_path / "provision-failure.db"
    conn = sqlite3.connect(database_path)
    failing = _CommitFailure(conn)
    with pytest.raises(sqlite3.OperationalError, match="commit failure"):
        rebuild_journal.provision_database_identity(failing)
    assert not conn.in_transaction
    assert conn.execute(
        "SELECT 1 FROM sqlite_master WHERE type = 'table' AND name = ?",
        (rebuild_journal.IDENTITY_TABLE,),
    ).fetchone() is None
    conn.close()


def test_identity_provisioning_preserves_commit_and_rollback_failures(
    tmp_path,
):
    conn = sqlite3.connect(tmp_path / "provision-rollback-failure.db")
    failing = _CommitAndRollbackFailure(conn)
    with pytest.raises(rebuild_journal.JournalRollbackError) as caught:
        rebuild_journal.provision_database_identity(failing)
    error = caught.value
    assert isinstance(error.operation_error, sqlite3.OperationalError)
    assert str(error.operation_error) == "injected original operation failure"
    assert isinstance(error.rollback_error, sqlite3.OperationalError)
    assert str(error.rollback_error) == "injected rollback failure"
    assert error.__cause__ is error.operation_error
    assert "original operation failure" in str(error)
    assert "rollback failure" in str(error)
    conn.close()


def test_started_event_is_durable_and_pending_after_reopen(tmp_path):
    _database_path, database_uuid, journal_path, journal = _create_journal(
        tmp_path
    )
    run_id = str(uuid.uuid4())
    started = _start(journal, run_id)

    reopened = rebuild_journal.CohortRebuildJournal(
        journal_path, database_uuid
    )
    pending = reopened.pending_runs()
    assert started["event_type"] == "STARTED"
    assert pending[run_id]["state"] == "STARTED"
    assert pending[run_id]["expected_nodes"] == ["class_a", "class_b"]
    assert pending[run_id]["source_generation"] == 12


def test_failed_terminal_event_resolves_its_run(tmp_path):
    _database_path, _database_uuid, _journal_path, journal = _create_journal(
        tmp_path
    )
    failed_id = str(uuid.uuid4())
    _start(journal, failed_id, nodes=("class_b",), generation=6)
    with journal.acquire_lock() as lock:
        failure = journal.append_failed(
            lock, failed_id, "injected rebuild failure"
        )

    history = journal.read_history()
    assert failure["event_type"] == "FAILED"
    assert [event["sequence"] for event in history["events"]] == [1, 2]
    assert history["runs"][failed_id]["state"] == "FAILED"
    assert journal.pending_runs() == {}


def test_failed_without_started_is_rejected(tmp_path):
    _database_path, _database_uuid, _journal_path, journal = _create_journal(
        tmp_path
    )
    run_id = str(uuid.uuid4())
    with journal.acquire_lock() as lock:
        with pytest.raises(
            rebuild_journal.JournalCorruptError,
            match="without an unresolved STARTED",
        ):
            journal.append_failed(lock, run_id, "failure without start")
    assert journal.read_history()["events"] == []


def test_duplicate_terminal_and_started_events_are_rejected(tmp_path):
    _database_path, _database_uuid, _journal_path, journal = _create_journal(
        tmp_path
    )
    run_id = str(uuid.uuid4())
    _start(journal, run_id, nodes=("class_a",), generation=1)
    with journal.acquire_lock() as lock:
        journal.append_failed(lock, run_id, "first failure")
        with pytest.raises(
            rebuild_journal.JournalCorruptError,
            match="without an unresolved STARTED",
        ):
            journal.append_failed(lock, run_id, "duplicate failure")
        with pytest.raises(
            rebuild_journal.JournalCorruptError,
            match="Duplicate STARTED",
        ):
            journal.append_started(lock, run_id, ["class_a"], 1)

    history = journal.read_history()
    assert len(history["events"]) == 2
    assert history["runs"][run_id]["state"] == "FAILED"


def test_append_only_triggers_reject_updates_and_deletes(tmp_path):
    _database_path, _database_uuid, journal_path, journal = _create_journal(
        tmp_path
    )
    _start(journal, str(uuid.uuid4()), nodes=("class_a",), generation=1)
    conn = sqlite3.connect(journal_path)
    try:
        with pytest.raises(sqlite3.IntegrityError, match="append-only"):
            conn.execute("UPDATE journal_event SET event_type = 'FAILED'")
        with pytest.raises(sqlite3.IntegrityError, match="append-only"):
            conn.execute("DELETE FROM journal_event")
        with pytest.raises(sqlite3.IntegrityError, match="append-only"):
            conn.execute(
                "INSERT OR REPLACE INTO journal_event "
                "SELECT sequence, run_id, event_type, event_json, "
                "previous_checksum, checksum FROM journal_event "
                "WHERE sequence = 1"
            )
        with pytest.raises(sqlite3.IntegrityError, match="append-only"):
            conn.execute(
                "INSERT OR REPLACE INTO journal_event "
                "SELECT sequence + 1, run_id, event_type, event_json, "
                "previous_checksum, checksum FROM journal_event "
                "WHERE sequence = 1"
            )
    finally:
        conn.close()
    assert len(journal.read_history()["events"]) == 1


def test_selective_event_trigger_attack_is_rejected(tmp_path):
    _database_path, database_uuid, journal_path, journal = _create_journal(
        tmp_path
    )
    _start(journal, str(uuid.uuid4()), nodes=("class_a",), generation=1)
    conn = sqlite3.connect(journal_path)
    try:
        conn.execute("DROP TRIGGER journal_event_no_update")
        conn.execute(
            "CREATE TRIGGER journal_event_no_update "
            "BEFORE UPDATE ON journal_event "
            "WHEN NEW.event_type != OLD.event_type BEGIN "
            "SELECT RAISE(ABORT, 'journal events are append-only'); END"
        )
        conn.commit()
        conn.execute(
            "UPDATE journal_event SET event_json = event_json || ' ' "
            "WHERE sequence = 1"
        )
        conn.commit()
    finally:
        conn.close()

    with pytest.raises(
        rebuild_journal.JournalCorruptError, match="canonical definition"
    ):
        rebuild_journal.validate_journal(journal_path, database_uuid)


@pytest.mark.parametrize(
    ("table_kind", "column"),
    [
        ("identity", "singleton_id"),
        ("identity", "schema_version"),
        ("identity", "database_uuid"),
        ("identity", "created_at"),
        ("event", "sequence"),
        ("event", "run_id"),
        ("event", "event_type"),
        ("event", "event_json"),
        ("event", "previous_checksum"),
        ("event", "checksum"),
    ],
)
def test_validator_rejects_selective_trigger_for_every_column(
    tmp_path, table_kind, column
):
    database_path, database_uuid, journal_path, journal = _create_journal(
        tmp_path
    )
    if table_kind == "identity":
        conn = sqlite3.connect(database_path)
        trigger = "mm_cohort_database_identity_no_update"
        table = rebuild_journal.IDENTITY_TABLE
        validation = lambda: rebuild_journal.read_database_identity(conn)
        expected_error = rebuild_journal.DatabaseIdentityError
    else:
        _start(journal, str(uuid.uuid4()), nodes=("class_a",), generation=1)
        conn = sqlite3.connect(journal_path)
        trigger = "journal_event_no_update"
        table = "journal_event"
        validation = lambda: rebuild_journal.validate_journal(
            journal_path, database_uuid
        )
        expected_error = rebuild_journal.JournalCorruptError

    try:
        conn.execute(f"DROP TRIGGER {trigger}")
        conn.execute(
            f"CREATE TRIGGER {trigger} BEFORE UPDATE ON {table} "
            f"WHEN NEW.{column} IS NOT OLD.{column} BEGIN "
            "SELECT RAISE(ABORT, 'selective mutation guard'); END"
        )
        conn.commit()
        with pytest.raises(expected_error, match="canonical definition"):
            validation()
    finally:
        conn.close()


def test_success_recording_is_disabled_until_coordinator_verification(tmp_path):
    _database_path, _database_uuid, journal_path, journal = _create_journal(
        tmp_path
    )
    with pytest.raises(rebuild_journal.JournalLockError):
        journal.append_started(
            None, str(uuid.uuid4()), ["class_a"], 1
        )

    run_id = str(uuid.uuid4())
    _start(journal, run_id, nodes=("class_a", "class_b"), generation=4)
    with journal.acquire_lock() as lock:
        with pytest.raises(rebuild_journal.JournalWriteError, match="disabled"):
            journal.append_succeeded(
                lock, run_id,
                {"class_a": {"data_version": "fabricated"}},
            )
        with pytest.raises(
            rebuild_journal.JournalWriteError, match="Only STARTED"
        ):
            journal._append_event(
                lock, run_id, "SUCCEEDED", {"assert_verified": True}
            )
    conn = sqlite3.connect(journal_path)
    try:
        with pytest.raises(sqlite3.IntegrityError, match="CHECK"):
            conn.execute(
                "INSERT INTO journal_event VALUES "
                "(2, ?, 'SUCCEEDED', '{}', ?, ?)",
                (str(uuid.uuid4()), "0" * 64, "1" * 64),
            )
    finally:
        conn.close()
    assert journal.read_history()["runs"][run_id]["state"] == "STARTED"
    assert set(journal.pending_runs()) == {run_id}


def test_started_event_rejects_duplicate_node_ids(tmp_path):
    _database_path, _database_uuid, _journal_path, journal = _create_journal(
        tmp_path
    )
    with journal.acquire_lock() as lock:
        with pytest.raises(ValueError, match="duplicates"):
            journal.append_started(
                lock, str(uuid.uuid4()), ["class_a", "class_a"], 1
            )
    assert journal.read_history()["events"] == []


def test_new_run_cannot_replace_an_unresolved_run(tmp_path):
    _database_path, _database_uuid, _journal_path, journal = _create_journal(
        tmp_path
    )
    pending_id = str(uuid.uuid4())
    _start(journal, pending_id, nodes=("class_a",), generation=1)
    with journal.acquire_lock() as lock:
        with pytest.raises(rebuild_journal.UnresolvedRunError):
            journal.append_started(
                lock, str(uuid.uuid4()), ["class_a"], 1
            )
    assert set(journal.pending_runs()) == {pending_id}


def test_sequence_gaps_and_checksum_tampering_are_rejected(tmp_path):
    _database_path, database_uuid, journal_path, journal = _create_journal(
        tmp_path
    )
    _start(journal, str(uuid.uuid4()), nodes=("class_a",), generation=1)
    conn = sqlite3.connect(journal_path)
    try:
        conn.execute("DROP TRIGGER journal_event_no_update")
        conn.execute("UPDATE journal_event SET sequence = 2")
        conn.execute(
            "CREATE TRIGGER journal_event_no_update "
            "BEFORE UPDATE ON journal_event BEGIN "
            "SELECT RAISE(ABORT, 'journal events are append-only'); END"
        )
        conn.commit()
    finally:
        conn.close()
    with pytest.raises(rebuild_journal.JournalCorruptError, match="sequence gap"):
        rebuild_journal.validate_journal(journal_path, database_uuid)

    _db2, uuid2, path2, journal2 = _create_journal(tmp_path / "checksum")
    _start(journal2, str(uuid.uuid4()), nodes=("class_a",), generation=1)
    conn = sqlite3.connect(path2)
    try:
        conn.execute("DROP TRIGGER journal_event_no_update")
        conn.execute(
            "UPDATE journal_event SET checksum = ?",
            ("0" * 64,),
        )
        conn.execute(
            "CREATE TRIGGER journal_event_no_update "
            "BEFORE UPDATE ON journal_event BEGIN "
            "SELECT RAISE(ABORT, 'journal events are append-only'); END"
        )
        conn.commit()
    finally:
        conn.close()
    with pytest.raises(rebuild_journal.JournalCorruptError, match="Checksum"):
        rebuild_journal.validate_journal(path2, uuid2)


def test_head_detects_truncation_missing_corruption_and_inconsistency(tmp_path):
    database_path, database_uuid, journal_path, journal = _create_journal(
        tmp_path
    )
    run_id = str(uuid.uuid4())
    _start(journal, run_id, nodes=("class_a",), generation=1)
    with journal.acquire_lock() as lock:
        journal.append_failed(lock, run_id, "test failure")

    conn = sqlite3.connect(journal_path)
    try:
        conn.execute("DROP TRIGGER journal_event_no_delete")
        conn.execute("DELETE FROM journal_event WHERE sequence = 2")
        conn.execute(
            "CREATE TRIGGER journal_event_no_delete "
            "BEFORE DELETE ON journal_event BEGIN "
            "SELECT RAISE(ABORT, 'journal events are append-only'); END"
        )
        conn.commit()
    finally:
        conn.close()
    with pytest.raises(rebuild_journal.JournalHeadError, match="head"):
        rebuild_journal.validate_journal(journal_path, database_uuid)

    _db2, uuid2, path2, _journal2 = _create_journal(tmp_path / "missing")
    head2 = _head_path(path2)
    head2.unlink()
    with pytest.raises(rebuild_journal.JournalHeadMissingError):
        rebuild_journal.validate_journal(path2, uuid2)
    assert not head2.exists()

    _db3, uuid3, path3, _journal3 = _create_journal(tmp_path / "corrupt")
    head3 = _head_path(path3)
    head3.write_bytes(b"{broken")
    with pytest.raises(rebuild_journal.JournalHeadError):
        rebuild_journal.validate_journal(path3, uuid3)

    _db4, uuid4, path4, _journal4 = _create_journal(tmp_path / "inconsistent")
    _write_consistent_head(path4, sequence=1)
    with pytest.raises(rebuild_journal.JournalHeadError, match="head"):
        rebuild_journal.validate_journal(path4, uuid4)

    _db5, uuid5, path5, _journal5 = _create_journal(tmp_path / "wrong-identity")
    _write_consistent_head(path5, database_uuid=str(uuid.uuid4()))
    with pytest.raises(rebuild_journal.DatabaseIdentityError, match="head"):
        rebuild_journal.validate_journal(path5, uuid5)

    _db6, uuid6, path6, _journal6 = _create_journal(tmp_path / "wrong-version")
    _write_consistent_head(
        path6, schema_version=rebuild_journal.JOURNAL_SCHEMA_VERSION + 1
    )
    with pytest.raises(rebuild_journal.JournalHeadError, match="version"):
        rebuild_journal.validate_journal(path6, uuid6)


def test_head_update_failure_after_event_commit_fails_closed(
    tmp_path, monkeypatch
):
    _database_path, database_uuid, journal_path, journal = _create_journal(
        tmp_path
    )
    run_id = str(uuid.uuid4())

    def fail_head_replace(*args, **kwargs):
        raise OSError("injected head replacement failure")

    monkeypatch.setattr(
        rebuild_journal, "_replace_head_file", fail_head_replace
    )
    with journal.acquire_lock() as lock:
        with pytest.raises(rebuild_journal.JournalWriteError, match="head"):
            journal.append_started(lock, run_id, ["class_a"], 1)

    conn = sqlite3.connect(journal_path)
    try:
        assert conn.execute(
            "SELECT count(*) FROM journal_event WHERE run_id = ?", (run_id,)
        ).fetchone()[0] == 1
    finally:
        conn.close()
    with pytest.raises(rebuild_journal.JournalHeadError):
        rebuild_journal.validate_journal(journal_path, database_uuid)
    assert list(tmp_path.glob("*.tmp")) == []


def test_head_temp_flush_failure_leaves_an_inconsistent_state_unavailable(
    tmp_path, monkeypatch
):
    _database_path, database_uuid, journal_path, journal = _create_journal(
        tmp_path
    )
    run_id = str(uuid.uuid4())
    original_fsync = rebuild_journal.os.fsync

    def fail_head_temp_flush(fd):
        raise OSError("injected head temp flush failure")

    monkeypatch.setattr(rebuild_journal.os, "fsync", fail_head_temp_flush)
    with journal.acquire_lock() as lock:
        with pytest.raises(rebuild_journal.JournalWriteError, match="head"):
            journal.append_started(lock, run_id, ["class_a"], 1)

    monkeypatch.setattr(rebuild_journal.os, "fsync", original_fsync)
    with pytest.raises(rebuild_journal.JournalHeadError):
        rebuild_journal.validate_journal(journal_path, database_uuid)
    assert list(tmp_path.glob("*.tmp")) == []


def test_failure_reported_after_head_replacement_keeps_matching_head(
    tmp_path, monkeypatch
):
    _database_path, database_uuid, journal_path, journal = _create_journal(
        tmp_path
    )
    run_id = str(uuid.uuid4())
    original_replace = rebuild_journal._replace_head_file

    def replace_then_fail(temp_path, head_path):
        original_replace(temp_path, head_path)
        raise OSError("injected failure after head replacement")

    monkeypatch.setattr(
        rebuild_journal, "_replace_head_file", replace_then_fail
    )
    with journal.acquire_lock() as lock:
        with pytest.raises(rebuild_journal.JournalWriteError, match="head"):
            journal.append_started(lock, run_id, ["class_a"], 1)

    history = rebuild_journal.validate_journal(journal_path, database_uuid)
    assert history["runs"][run_id]["state"] == "STARTED"
    assert history["events"][-1]["event_type"] == "STARTED"


def test_inert_trigger_definitions_fail_semantic_validation(tmp_path):
    database_path, database_uuid, journal_path, _journal = _create_journal(
        tmp_path
    )
    conn = sqlite3.connect(database_path)
    try:
        conn.execute("DROP TRIGGER mm_cohort_database_identity_no_replace")
        conn.execute(
            "CREATE TRIGGER mm_cohort_database_identity_no_replace "
            f"BEFORE INSERT ON {rebuild_journal.IDENTITY_TABLE} "
            f"WHEN 0 BEGIN SELECT RAISE(ABORT, 'cohort database identity "
            "is immutable'); END"
        )
        conn.commit()
        with pytest.raises(
            rebuild_journal.DatabaseIdentityError, match="canonical definition"
        ):
            rebuild_journal.read_database_identity(conn)
    finally:
        conn.close()

    _db2, uuid2, path2, journal2 = _create_journal(tmp_path / "journal")
    _start(journal2, str(uuid.uuid4()), nodes=("class_a",), generation=1)
    conn = sqlite3.connect(path2)
    try:
        conn.execute("DROP TRIGGER journal_event_no_replace")
        conn.execute(
            "CREATE TRIGGER journal_event_no_replace "
            "BEFORE INSERT ON journal_event WHEN 0 BEGIN "
            "SELECT RAISE(ABORT, 'journal events are append-only'); END"
        )
        conn.commit()
    finally:
        conn.close()
    with pytest.raises(
        rebuild_journal.JournalCorruptError, match="canonical definition"
    ):
        rebuild_journal.validate_journal(path2, uuid2)


@pytest.mark.parametrize(
    ("raw_json", "message"),
    [("{", "Invalid event JSON"), ("[]", "JSON object")],
)
def test_malformed_event_json_and_non_object_fail_with_typed_error(
    tmp_path, raw_json, message
):
    _database_path, database_uuid, journal_path, journal = _create_journal(
        tmp_path
    )
    _start(journal, str(uuid.uuid4()), nodes=("class_a",), generation=1)
    conn = sqlite3.connect(journal_path)
    try:
        conn.execute("DROP TRIGGER journal_event_no_update")
        conn.execute(
            "UPDATE journal_event SET event_json = ?", (raw_json,)
        )
        conn.execute(
            "CREATE TRIGGER journal_event_no_update "
            "BEFORE UPDATE ON journal_event BEGIN "
            "SELECT RAISE(ABORT, 'journal events are append-only'); END"
        )
        conn.commit()
    finally:
        conn.close()
    with pytest.raises(rebuild_journal.JournalCorruptError, match=message):
        rebuild_journal.validate_journal(journal_path, database_uuid)


@pytest.mark.parametrize(
    ("mutation", "message"),
    [
        ("missing-field", "Malformed event structure"),
        ("wrong-type", "Unknown event type"),
    ],
)
def test_missing_event_fields_and_wrong_event_types_fail_closed(
    tmp_path, mutation, message
):
    _database_path, database_uuid, journal_path, journal = _create_journal(
        tmp_path
    )
    _start(journal, str(uuid.uuid4()), nodes=("class_a",), generation=1)
    conn = sqlite3.connect(journal_path)
    try:
        event = json.loads(
            conn.execute(
                "SELECT event_json FROM journal_event WHERE sequence = 1"
            ).fetchone()[0]
        )
        conn.execute("DROP TRIGGER journal_event_no_update")
        if mutation == "missing-field":
            del event["payload"]
        else:
            conn.execute("PRAGMA ignore_check_constraints = ON")
            event["event_type"] = "UNSUPPORTED"
            event_checksum = rebuild_journal._event_hash(event)
            conn.execute(
                "UPDATE journal_event SET event_type = 'UNSUPPORTED', "
                "checksum = ? WHERE sequence = 1",
                (event_checksum,),
            )
        conn.execute(
            "UPDATE journal_event SET event_json = ? WHERE sequence = 1",
            (rebuild_journal._canonical_json(event),),
        )
        conn.execute(
            rebuild_journal._journal_event_trigger_definitions()[
                "journal_event_no_update"
            ]
        )
        conn.commit()
    finally:
        conn.close()
    with pytest.raises(rebuild_journal.JournalCorruptError, match=message):
        rebuild_journal.validate_journal(journal_path, database_uuid)


def test_lock_file_identity_replacement_and_symlink_are_rejected(tmp_path):
    _database_path, database_uuid, journal_path, _journal = _create_journal(
        tmp_path
    )
    lock_path = Path(str(journal_path) + rebuild_journal.LOCK_SUFFIX)
    lock_path.write_text(str(uuid.uuid4()) + "\n", encoding="ascii")
    with pytest.raises(rebuild_journal.JournalLockError, match="identity"):
        rebuild_journal.validate_journal(journal_path, database_uuid)

    _db2, uuid2, path2, _journal2 = _create_journal(tmp_path / "symlink")
    alias = tmp_path / "journal-link.sqlite3"
    try:
        alias.symlink_to(path2)
    except (OSError, NotImplementedError) as exc:
        pytest.skip(f"Symlink creation is unavailable: {exc}")
    with pytest.raises(rebuild_journal.UnsupportedStorageError):
        rebuild_journal.validate_journal(alias, uuid2)


def test_missing_unreadable_and_corrupt_journals_are_not_created_or_replaced(
    tmp_path, monkeypatch
):
    missing_path = tmp_path / "missing.sqlite3"
    with pytest.raises(rebuild_journal.JournalMissingError):
        rebuild_journal.validate_journal(missing_path, str(uuid.uuid4()))
    assert not missing_path.exists()

    _database_path, database_uuid, journal_path, _journal = _create_journal(
        tmp_path
    )
    original_connect = rebuild_journal.sqlite3.connect

    def deny_readonly(path, *args, **kwargs):
        if kwargs.get("uri") and "mode=ro" in path:
            raise sqlite3.OperationalError("injected access denied")
        return original_connect(path, *args, **kwargs)

    monkeypatch.setattr(rebuild_journal.sqlite3, "connect", deny_readonly)
    with pytest.raises(rebuild_journal.JournalUnreadableError):
        rebuild_journal.validate_journal(journal_path, database_uuid)
    monkeypatch.setattr(rebuild_journal.sqlite3, "connect", original_connect)

    corrupt_path = tmp_path / "corrupt.sqlite3"
    corrupt_path.write_bytes(b"not a sqlite database")
    with pytest.raises(rebuild_journal.JournalCorruptError):
        rebuild_journal.validate_journal(corrupt_path, database_uuid)


def test_failure_to_persist_started_returns_no_run_token(tmp_path, monkeypatch):
    _database_path, _database_uuid, _journal_path, journal = _create_journal(
        tmp_path
    )
    run_id = str(uuid.uuid4())

    def fail_append(*args, **kwargs):
        raise sqlite3.OperationalError("injected journal write failure")

    monkeypatch.setattr(journal, "_append_event", fail_append)
    with journal.acquire_lock() as lock:
        with pytest.raises(
            rebuild_journal.JournalWriteError, match="Could not durably verify STARTED"
        ):
            journal.append_started(lock, run_id, ["class_a"], 1)
    assert journal.pending_runs() == {}


@pytest.mark.parametrize("after_commit", [False, True])
def test_started_commit_failures_never_advance_or_trust_the_head(
    tmp_path, monkeypatch, after_commit
):
    _database_path, database_uuid, journal_path, journal = _create_journal(
        tmp_path
    )
    run_id = str(uuid.uuid4())
    original_connect = rebuild_journal._writable_connection

    def failing_connection(path, **kwargs):
        return _CommitFailure(
            original_connect(path, **kwargs), after_commit=after_commit
        )

    monkeypatch.setattr(
        rebuild_journal, "_writable_connection", failing_connection
    )
    with journal.acquire_lock() as lock:
        with pytest.raises(rebuild_journal.JournalWriteError):
            journal.append_started(lock, run_id, ["class_a"], 1)

    if after_commit:
        with pytest.raises(rebuild_journal.JournalHeadError):
            rebuild_journal.validate_journal(journal_path, database_uuid)
    else:
        assert journal.read_history()["events"] == []


def test_failed_terminal_commit_failure_leaves_run_unresolved(
    tmp_path, monkeypatch
):
    _database_path, _database_uuid, _journal_path, journal = _create_journal(
        tmp_path
    )
    run_id = str(uuid.uuid4())
    _start(journal, run_id, nodes=("class_a",), generation=1)
    original_connect = rebuild_journal._writable_connection

    def failing_connection(path, **kwargs):
        return _CommitFailure(original_connect(path, **kwargs))

    monkeypatch.setattr(
        rebuild_journal, "_writable_connection", failing_connection
    )
    with journal.acquire_lock() as lock:
        with pytest.raises(rebuild_journal.JournalWriteError, match="FAILED"):
            journal.append_failed(lock, run_id, "injected failure")
    assert set(journal.pending_runs()) == {run_id}
    assert journal.read_history()["runs"][run_id]["state"] == "STARTED"


def test_event_append_preserves_commit_and_rollback_failures(
    tmp_path, monkeypatch
):
    _database_path, _database_uuid, _journal_path, journal = _create_journal(
        tmp_path
    )
    run_id = str(uuid.uuid4())
    original_connect = rebuild_journal._writable_connection

    def failing_connection(path, **kwargs):
        return _CommitAndRollbackFailure(original_connect(path, **kwargs))

    monkeypatch.setattr(
        rebuild_journal, "_writable_connection", failing_connection
    )
    with journal.acquire_lock() as lock:
        with pytest.raises(rebuild_journal.JournalRollbackError) as caught:
            journal.append_started(lock, run_id, ["class_a"], 1)

    error = caught.value
    assert str(error.operation_error) == "injected original operation failure"
    assert str(error.rollback_error) == "injected rollback failure"
    assert error.__cause__ is error.operation_error
    assert "original operation failure" in str(error)
    assert "rollback failure" in str(error)


def test_nested_and_cross_thread_lock_ownership_is_rejected(tmp_path):
    _database_path, _database_uuid, _journal_path, journal = _create_journal(
        tmp_path
    )
    lock = journal.acquire_lock()
    try:
        with lock:
            with pytest.raises(
                rebuild_journal.JournalLockError, match="re-entrant"
            ):
                lock.__enter__()

            errors = []

            def attempt_foreign_release():
                try:
                    lock.release()
                except Exception as exc:
                    errors.append(exc)
                try:
                    journal.acquire_lock(timeout=0)
                except Exception as exc:
                    errors.append(exc)

            thread = threading.Thread(target=attempt_foreign_release)
            thread.start()
            thread.join(timeout=5)
            assert not thread.is_alive()
            assert len(errors) == 2
            assert isinstance(errors[0], rebuild_journal.JournalLockError)
            assert isinstance(errors[1], rebuild_journal.JournalLockTimeout)
            assert lock.is_owned
    finally:
        lock.release()


def test_lock_is_exclusive_across_processes_and_released_on_termination(
    tmp_path
):
    _database_path, database_uuid, journal_path, journal = _create_journal(
        tmp_path
    )
    ready_path = tmp_path / "child-owns-lock"
    child_script = (
        "import sys, time\n"
        "from pathlib import Path\n"
        "from src.tutor.cohort_rebuild_journal import CohortRebuildJournal\n"
        "journal = CohortRebuildJournal(sys.argv[1], sys.argv[2])\n"
        "with journal.acquire_lock(timeout=2):\n"
        "    Path(sys.argv[3]).write_text('locked', encoding='utf-8')\n"
        "    time.sleep(60)\n"
    )
    process = subprocess.Popen(
        [
            sys.executable, "-c", child_script, str(journal_path),
            database_uuid, str(ready_path),
        ],
        cwd=Path(__file__).resolve().parents[1],
        stdout=subprocess.DEVNULL,
        stderr=subprocess.PIPE,
        text=True,
    )
    try:
        deadline = time.monotonic() + 10
        while not ready_path.exists() and time.monotonic() < deadline:
            if process.poll() is not None:
                stderr = process.stderr.read()
                pytest.fail(f"Lock child exited early: {stderr}")
            time.sleep(0.05)
        assert ready_path.exists(), "child did not acquire the lock"
        with pytest.raises(rebuild_journal.JournalLockTimeout):
            journal.acquire_lock(timeout=0)

        process.terminate()
        process.wait(timeout=10)
        with journal.acquire_lock(timeout=1):
            pass
    finally:
        if process.poll() is None:
            process.terminate()
            process.wait(timeout=10)
        if process.stderr:
            process.stderr.close()


def test_two_processes_racing_for_lock_have_one_winner(tmp_path):
    _database_path, database_uuid, journal_path, _journal = _create_journal(
        tmp_path
    )
    start_path = tmp_path / "start-race"
    children = []
    for index in range(2):
        ready_path = tmp_path / f"ready-{index}"
        result_path = tmp_path / f"result-{index}"
        child_script = (
            "import sys, time\n"
            "from pathlib import Path\n"
            "from src.tutor.cohort_rebuild_journal import "
            "CohortRebuildJournal, JournalLockError\n"
            "journal = CohortRebuildJournal(sys.argv[1], sys.argv[2])\n"
            "Path(sys.argv[3]).write_text('ready', encoding='utf-8')\n"
            "while not Path(sys.argv[4]).exists(): time.sleep(0.01)\n"
            "try:\n"
            "  with journal.acquire_lock(timeout=0.25):\n"
            "    Path(sys.argv[5]).write_text('won', encoding='utf-8')\n"
            "    time.sleep(0.5)\n"
            "except JournalLockError:\n"
            "  Path(sys.argv[5]).write_text('blocked', encoding='utf-8')\n"
        )
        children.append(
            subprocess.Popen(
                [
                    sys.executable, "-c", child_script, str(journal_path),
                    database_uuid, str(ready_path), str(start_path),
                    str(result_path),
                ],
                cwd=Path(__file__).resolve().parents[1],
                stdout=subprocess.DEVNULL,
                stderr=subprocess.PIPE,
                text=True,
            )
        )
    try:
        deadline = time.monotonic() + 10
        while time.monotonic() < deadline:
            if all((tmp_path / f"ready-{index}").exists() for index in range(2)):
                break
            time.sleep(0.02)
        assert all((tmp_path / f"ready-{index}").exists() for index in range(2))
        start_path.write_text("go", encoding="ascii")
        for child in children:
            child.wait(timeout=10)
            assert child.returncode == 0, child.stderr.read()
        results = [
            (tmp_path / f"result-{index}").read_text(encoding="utf-8")
            for index in range(2)
        ]
        assert sorted(results) == ["blocked", "won"]
    finally:
        for child in children:
            if child.poll() is None:
                child.terminate()
                child.wait(timeout=10)
            if child.stderr:
                child.stderr.close()


def test_lock_file_cannot_be_replaced_while_owned_on_windows(tmp_path):
    if os.name != "nt":
        pytest.skip("Windows handle sharing is the behavior under test")
    _database_path, _database_uuid, journal_path, journal = _create_journal(
        tmp_path
    )
    lock_path = Path(str(journal_path) + rebuild_journal.LOCK_SUFFIX)
    replacement = tmp_path / "replacement.lock"
    replacement.write_text(str(uuid.uuid4()) + "\n", encoding="ascii")
    with journal.acquire_lock() as lock:
        with pytest.raises(OSError):
            os.replace(replacement, lock_path)
        journal._require_lock(lock)


def test_lock_file_reparse_point_is_rejected_on_windows(tmp_path):
    if os.name != "nt":
        pytest.skip("Windows reparse-point handling is the behavior under test")
    _database_path, database_uuid, journal_path, _journal = _create_journal(
        tmp_path
    )
    lock_path = Path(str(journal_path) + rebuild_journal.LOCK_SUFFIX)
    target_path = tmp_path / "lock-target"
    target_path.write_text(lock_path.read_text(encoding="ascii"), encoding="ascii")
    lock_path.unlink()
    try:
        lock_path.symlink_to(target_path)
    except (OSError, NotImplementedError) as exc:
        pytest.skip(f"Symlink creation is unavailable: {exc}")
    with pytest.raises(rebuild_journal.JournalLockError):
        rebuild_journal.validate_journal(journal_path, database_uuid)

