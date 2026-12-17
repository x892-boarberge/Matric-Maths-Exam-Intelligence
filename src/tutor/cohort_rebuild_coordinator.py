"""Isolated A2-C1 transaction foundation for cohort rebuild coordination.

This module is deliberately not imported by rebuild APIs, readers, or scripts.
Its only execution entry point is named ``run_foundation_for_testing`` until a
later stage integrates journal-aware freshness and verified SUCCEEDED events.
It never provisions a database identity or journal and never reports freshness.
"""
from __future__ import annotations

from dataclasses import dataclass
from datetime import datetime, timezone
import hashlib
import json
import os
from pathlib import Path
import sqlite3
import stat
import tempfile
import uuid
from types import MappingProxyType
from typing import Callable, Mapping

from . import cohort_nodes
from . import cohort_rebuild_journal as journal_files
from .cohort_rebuild_journal import (
    CohortRebuildJournal,
    CohortJournalError,
    DatabaseIdentityError,
    JournalWriteError,
    UnresolvedRunError,
    read_database_identity,
)


class CoordinatorError(RuntimeError):
    """Base error for the isolated coordinator foundation."""


class CoordinatorIntegrityError(CoordinatorError):
    """The database cannot safely participate in a coordinated run."""


class CoordinatorTransactionError(CoordinatorError):
    """Callback code attempted to control the coordinator-owned transaction."""


@dataclass(frozen=True)
class _FilesystemIdentity:
    device: int
    inode: int


@dataclass(frozen=True)
class RebuildPlan:
    run_id: str
    expected_nodes: tuple[str, ...]
    prior_source_generation: int
    source_generation: int
    expected_snapshot_versions: Mapping[str, str]
    snapshot_baseline_digest: str
    mastery_available: bool
    mastery_issues: tuple[str, ...]


@dataclass(frozen=True)
class CoordinatorOutcome:
    """Internal transaction evidence; deliberately not a success/freshness API."""

    plan: RebuildPlan
    transaction_state: str
    verification_status: str
    journal_state: str
    publication_status: str = "disabled"
    freshness_status: None = None
    error: str | None = None


_SNAPSHOT_COLUMNS = {
    "node_id": ("TEXT", 1, 1),
    "data_version": ("TEXT", 1, 2),
    "learner_count": ("INTEGER", 1, 0),
    "active_count": ("INTEGER", 1, 0),
    "attempt_count": ("INTEGER", 1, 0),
    "pass_count": ("INTEGER", 1, 0),
    "state_distribution": ("TEXT", 1, 0),
    "misconception_freq": ("TEXT", 1, 0),
    "threshold_snapshot": ("TEXT", 1, 0),
    "questions_asked": ("INTEGER", 0, 0),
    "answers_given": ("INTEGER", 0, 0),
    "answer_acceptance": ("REAL", 0, 0),
    "improvement_after": ("REAL", 0, 0),
    "source_generation": ("INTEGER", 0, 0),
    "source_missing": ("TEXT", 1, 0),
    cohort_nodes.SNAPSHOT_PROVENANCE_COLUMN: ("TEXT", 0, 0),
    "computed_at": ("TEXT", 1, 0),
    "computed_from": ("TEXT", 1, 0),
    "notes": ("TEXT", 0, 0),
}
_SNAPSHOT_DEFAULTS = {
    "learner_count": "0",
    "active_count": "0",
    "attempt_count": "0",
    "pass_count": "0",
    "state_distribution": "'{}'",
    "misconception_freq": "'{}'",
    "threshold_snapshot": "'{}'",
    "source_missing": "'[]'",
}


class _CursorView:
    """Do not expose sqlite3.Cursor.connection to callback code."""

    def __init__(self, cursor):
        self.__cursor = cursor

    def execute(self, sql, parameters=()):
        self.__cursor.execute(sql, parameters)
        return self

    def executemany(self, sql, seq_of_parameters):
        self.__cursor.executemany(sql, seq_of_parameters)
        return self

    def fetchone(self):
        return self.__cursor.fetchone()

    def fetchmany(self, size=None):
        return (
            self.__cursor.fetchmany()
            if size is None else self.__cursor.fetchmany(size)
        )

    def fetchall(self):
        return self.__cursor.fetchall()

    def __iter__(self):
        return iter(self.__cursor)

    def __getattr__(self, name):
        if name == "connection":
            raise CoordinatorTransactionError(
                "Callback code cannot access the coordinator connection"
            )
        return getattr(self.__cursor, name)


class _TransactionView:
    """Connection facade that blocks transaction and schema control."""

    _BLOCKED = frozenset({
        "backup", "blobopen", "close", "commit", "deserialize",
        "enable_load_extension", "executescript", "load_extension",
        "rollback", "serialize", "set_authorizer", "set_progress_handler",
        "set_trace_callback",
    })

    def __init__(self, connection):
        object.__setattr__(self, "_TransactionView__connection", connection)

    def execute(self, sql, parameters=()):
        return _CursorView(
            object.__getattribute__(self, "_TransactionView__connection")
            .execute(sql, parameters)
        )

    def executemany(self, sql, seq_of_parameters):
        return _CursorView(
            object.__getattribute__(self, "_TransactionView__connection")
            .executemany(sql, seq_of_parameters)
        )

    def cursor(self, *args, **kwargs):
        return _CursorView(
            object.__getattribute__(self, "_TransactionView__connection")
            .cursor(*args, **kwargs)
        )

    def commit(self):
        raise CoordinatorTransactionError(
            "Only the coordinator may commit the cohort transaction"
        )

    def rollback(self):
        raise CoordinatorTransactionError(
            "Only the coordinator may roll back the cohort transaction"
        )

    def close(self):
        raise CoordinatorTransactionError(
            "Callback code cannot close the coordinator connection"
        )

    def executescript(self, _script):
        raise CoordinatorTransactionError(
            "executescript is forbidden inside a coordinated transaction"
        )

    def __getattr__(self, name):
        if name in self._BLOCKED or name in {"connection", "__connection"}:
            raise CoordinatorTransactionError(
                f"Callback code cannot access connection operation {name!r}"
            )
        return getattr(
            object.__getattribute__(self, "_TransactionView__connection"),
            name,
        )

    def __setattr__(self, name, _value):
        raise CoordinatorTransactionError(
            f"Callback code cannot change connection property {name!r}"
        )


def _validated_generation_trigger_names(connection):
    """Return only exact, active main-schema generation triggers.

    Optional-source trigger gaps are allowed for general cohort work, but an
    unvalidated optional trigger must never be allowed to write the global
    generation row through the callback authorizer.
    """
    objects = cohort_nodes._schema_objects(connection)
    tables = {
        folded for folded, (kind, _name) in objects.items() if kind == "table"
    }
    main_rows = connection.execute(
        "SELECT name, tbl_name, sql FROM main.sqlite_schema "
        "WHERE type='trigger'"
    ).fetchall()
    temp_names = {
        row[0].casefold()
        for row in connection.execute(
            "SELECT name FROM temp.sqlite_schema WHERE type='trigger'"
        ).fetchall()
    }
    actual = {row[0].casefold(): row for row in main_rows}
    valid = set()
    for name, (table, expected_sql) in (
        cohort_nodes.SOURCE_GENERATION_TRIGGER_CONTRACT.items()
    ):
        key = name.casefold()
        if table.casefold() not in tables or key in temp_names:
            continue
        row = actual.get(key)
        if row is None:
            continue
        actual_name, actual_table, actual_sql = row
        if (
            actual_table.casefold() == table.casefold()
            and isinstance(actual_sql, str)
            and cohort_nodes._canonical_trigger_sql(actual_sql)
            == cohort_nodes._canonical_trigger_sql(expected_sql)
        ):
            valid.add(actual_name.casefold())
    return frozenset(valid)


def _transaction_authorizer(phase, validated_trigger_names=()):
    """Build a phase-specific authorizer for trusted coordinator callbacks.

    Preparation may change canonical tracked source tables; source-generation
    state may only be changed by an exact, validated canonical trigger.
    Snapshot work may only insert rows into cohort_node. DDL, attached-schema
    access, PRAGMA writes, and transaction control are denied in both phases.
    """
    if phase not in {"readonly", "prepare", "snapshot"}:
        raise ValueError(f"Unsupported callback authorizer phase: {phase}")
    valid_triggers = {name.casefold() for name in validated_trigger_names}
    preparation_tables = {
        table.casefold() for table in cohort_nodes.SOURCE_GENERATION_TABLES
    }
    read_actions = {
        sqlite3.SQLITE_SELECT,
        sqlite3.SQLITE_READ,
        sqlite3.SQLITE_FUNCTION,
        sqlite3.SQLITE_RECURSIVE,
    }

    def authorize(action, arg1, arg2, database, trigger):
        if action in read_actions:
            return sqlite3.SQLITE_OK
        if action == sqlite3.SQLITE_PRAGMA:
            pragma = (arg1 or "").casefold()
            object_lookups = {
                "foreign_key_check", "foreign_key_list", "index_info",
                "index_list", "index_xinfo", "table_info", "table_xinfo",
            }
            no_argument_reads = {
                "foreign_keys", "integrity_check", "quick_check", "user_version",
            }
            if pragma in object_lookups or (
                pragma in no_argument_reads and arg2 is None
            ):
                return sqlite3.SQLITE_OK
            return sqlite3.SQLITE_DENY

        if (database or "").casefold() != "main":
            return sqlite3.SQLITE_DENY
        table = (arg1 or "").casefold()
        column = (arg2 or "").casefold()

        # The only allowed write to the generation table is the UPDATE emitted
        # by one of the exact canonical triggers validated for this database.
        if (
            phase == "prepare"
            and action == sqlite3.SQLITE_UPDATE
            and table == "cohort_source_state"
            and column == "generation"
            and isinstance(trigger, str)
            and trigger.casefold() in valid_triggers
        ):
            return sqlite3.SQLITE_OK

        if phase == "prepare" and action in {
            sqlite3.SQLITE_INSERT,
            sqlite3.SQLITE_UPDATE,
            sqlite3.SQLITE_DELETE,
        }:
            return (
                sqlite3.SQLITE_OK
                if table in preparation_tables
                else sqlite3.SQLITE_DENY
            )
        if (
            phase == "snapshot"
            and action == sqlite3.SQLITE_INSERT
            and table == "cohort_node"
        ):
            return sqlite3.SQLITE_OK
        return sqlite3.SQLITE_DENY

    return authorize


def _file_identity(path, label, *, missing_ok=False, expected=None):
    """Inspect a regular, non-reparse file and reject hard-link aliases.

    The filesystem must provide a stable device/file identifier and a link
    count. A pathname that cannot provide those facts is not safe for this
    isolated coordinator foundation.
    """
    path = Path(path)
    try:
        info = os.lstat(path)
    except FileNotFoundError as exc:
        if missing_ok:
            return None
        raise CoordinatorIntegrityError(
            f"The {label} does not exist: {path}"
        ) from exc
    except OSError as exc:
        raise CoordinatorIntegrityError(
            f"Cannot inspect the {label} filesystem identity: {exc}"
        ) from exc

    attributes = getattr(info, "st_file_attributes", 0)
    if stat.S_ISLNK(info.st_mode) or attributes & 0x400:
        raise CoordinatorIntegrityError(
            f"The {label} cannot be a symbolic link or reparse point: {path}"
        )
    if not stat.S_ISREG(info.st_mode):
        raise CoordinatorIntegrityError(
            f"The {label} must be a regular file: {path}"
        )

    device = getattr(info, "st_dev", None)
    inode = getattr(info, "st_ino", None)
    links = getattr(info, "st_nlink", None)
    if (
        type(device) is not int
        or device < 0
        or type(inode) is not int
        or inode <= 0
        or type(links) is not int
        or links < 1
    ):
        raise CoordinatorIntegrityError(
            f"The {label} filesystem identity or hard-link count is unavailable: "
            f"{path}"
        )
    if links != 1:
        raise CoordinatorIntegrityError(
            f"The {label} has multiple hard links (link count {links}): {path}"
        )

    identity = _FilesystemIdentity(device, inode)
    if expected is not None and identity != expected:
        raise CoordinatorIntegrityError(
            f"The {label} filesystem identity changed: {path}"
        )
    return identity


_DATABASE_SIDECAR_SUFFIXES = ("-journal", "-wal", "-shm")


def _validate_sqlite_sidecars(sqlite_path, label, *, sidecar_identities=None):
    """Validate SQLite sidecars while allowing legitimate create/remove cycles."""
    current_sidecars = {}
    for suffix in _DATABASE_SIDECAR_SUFFIXES:
        current_sidecars[suffix] = _file_identity(
            Path(str(sqlite_path) + suffix),
            f"{label} sidecar {suffix}",
            missing_ok=True,
        )
    if sidecar_identities is not None:
        for suffix, current in current_sidecars.items():
            previous = sidecar_identities.get(suffix)
            if previous is not None and current is not None and previous != current:
                raise CoordinatorIntegrityError(
                    f"{label.capitalize()} sidecar identity changed: {suffix}"
                )
        # SQLite may create or remove rollback/WAL sidecars at transaction
        # boundaries. While a sidecar remains present, pin its actual file ID.
        sidecar_identities.update(current_sidecars)
    return current_sidecars


def _validate_database_file_set(
    database_path, expected_identity, *, sidecar_identities=None,
):
    identity = _file_identity(
        database_path,
        "cohort database",
        expected=expected_identity,
    )
    _validate_sqlite_sidecars(
        database_path,
        "cohort database",
        sidecar_identities=sidecar_identities,
    )
    return identity


def _validate_journal_file_set(
    journal_path, expected_identity, *, allow_missing=False,
    sidecar_identities=None,
):
    identity = _file_identity(
        journal_path,
        "cohort rebuild journal",
        missing_ok=allow_missing,
        expected=expected_identity,
    )
    if expected_identity is None and not allow_missing and identity is not None:
        raise CoordinatorIntegrityError(
            "A journal appeared after its initial filesystem identity check"
        )
    current_sidecars = _validate_sqlite_sidecars(
        journal_path,
        "cohort rebuild journal",
        sidecar_identities=sidecar_identities,
    )
    if identity is None and any(
        value is not None for value in current_sidecars.values()
    ):
        raise CoordinatorIntegrityError(
            "A journal SQLite sidecar exists without its journal file"
        )
    suffixes = (journal_files.HEAD_SUFFIX, journal_files.LOCK_SUFFIX)
    for suffix in suffixes:
        sidecar_identity = _file_identity(
            Path(str(journal_path) + suffix),
            f"cohort journal sidecar {suffix}",
            missing_ok=True,
        )
        if identity is None and sidecar_identity is not None:
            raise CoordinatorIntegrityError(
                "A journal sidecar exists without its journal file"
            )
    return identity


def _validate_test_storage(
    database_path, database_identity, journal_path, journal_identity,
    *, database_sidecar_identities=None, journal_sidecar_identities=None,
):
    """Recheck pinned main-file identities and single-link sidecars."""
    _validate_database_file_set(
        database_path,
        database_identity,
        sidecar_identities=database_sidecar_identities,
    )
    _validate_journal_file_set(
        journal_path,
        journal_identity,
        sidecar_identities=journal_sidecar_identities,
    )


def _resolve_test_paths(database_path, journal_path):
    """Resolve temp paths and pin single-link filesystem identities.

    This is a path and file-identity guard, not a security sandbox against an
    administrator racing filesystem replacement or a callback bypassing the
    Python facade. Revalidation around SQLite open, transactions, and verify
    boundaries detects ordinary supported-use path replacement.
    """
    try:
        temp_root = Path(tempfile.gettempdir()).resolve(strict=True)
        resolved = []
        for label, path in (
            ("cohort database", database_path), ("journal", journal_path),
        ):
            candidate = Path(path).resolve(strict=False)
            try:
                candidate.relative_to(temp_root)
            except ValueError as exc:
                raise CoordinatorIntegrityError(
                    f"The isolated coordinator test foundation requires the "
                    f"{label} to be inside the system temporary directory"
                ) from exc
            resolved.append(candidate)

        database_identity = _file_identity(
            resolved[0], "cohort database"
        )
        database_sidecar_identities = {}
        _validate_database_file_set(
            resolved[0],
            database_identity,
            sidecar_identities=database_sidecar_identities,
        )
        journal_identity = _file_identity(
            resolved[1], "cohort rebuild journal", missing_ok=True
        )
        journal_sidecar_identities = {}
        _validate_journal_file_set(
            resolved[1],
            journal_identity,
            allow_missing=True,
            sidecar_identities=journal_sidecar_identities,
        )
        return (
            *resolved,
            database_identity,
            journal_identity,
            database_sidecar_identities,
            journal_sidecar_identities,
        )
    except CoordinatorIntegrityError:
        raise
    except (OSError, RuntimeError, ValueError) as exc:
        raise CoordinatorIntegrityError(
            f"Cannot verify temporary coordinator paths: {exc}"
        ) from exc


def _journal_run_state(journal, run_id):
    """Read the durable state of this run without assuming append success."""
    try:
        run = journal.read_history()["runs"].get(run_id)
    except Exception as exc:
        return "UNRESOLVED", f"journal state could not be verified: {exc}"
    if run is None:
        return "NOT_RECORDED", None
    state = run.get("state")
    if state in {"STARTED", "FAILED"}:
        return state, None
    return "UNRESOLVED", f"unexpected journal run state: {state!r}"


def _open_existing_database(path, *, timeout, expected_identity=None):
    path = Path(path)
    connection = None
    try:
        resolved = path.resolve(strict=True)
        before_identity = _file_identity(
            resolved,
            "cohort database before SQLite open",
            expected=expected_identity,
        )
        sidecar_identities = {}
        _validate_database_file_set(
            resolved,
            before_identity,
            sidecar_identities=sidecar_identities,
        )
        connection = sqlite3.connect(
            resolved.as_uri() + "?mode=rw",
            uri=True,
            timeout=timeout,
            isolation_level=None,
        )
        connection.row_factory = sqlite3.Row
        _validate_database_file_set(
            resolved,
            before_identity,
            sidecar_identities=sidecar_identities,
        )
        return connection
    except Exception as exc:
        if connection is not None:
            try:
                connection.close()
            except Exception:
                pass
        if isinstance(exc, CoordinatorIntegrityError):
            raise
        if isinstance(exc, (OSError, sqlite3.Error, RuntimeError, ValueError)):
            raise CoordinatorIntegrityError(
                f"Cannot open existing cohort database without creating it: {exc}"
            ) from exc
        raise


def _snapshot_table_contract(connection):
    objects = cohort_nodes._schema_objects(connection)
    info = objects.get("cohort_node")
    if info is None or info[0] != "table":
        raise CoordinatorIntegrityError(
            "cohort_node snapshot table is missing or is not a table"
        )
    escaped = info[1].replace('"', '""')
    rows = connection.execute(
        f'PRAGMA main.table_xinfo("{escaped}")'
    ).fetchall()
    if any(row[6] != 0 for row in rows):
        raise CoordinatorIntegrityError("cohort_node contains hidden or generated columns")
    actual = {
        row[1]: (str(row[2]).upper(), row[3], row[5], row[4])
        for row in rows
    }
    if set(actual) != set(_SNAPSHOT_COLUMNS):
        raise CoordinatorIntegrityError(
            "cohort_node columns do not match the supported snapshot contract"
        )
    for name, (declared_type, not_null, primary_key_order) in _SNAPSHOT_COLUMNS.items():
        actual_type, actual_not_null, actual_pk_order, actual_default = actual[name]
        if (
            actual_type != declared_type
            or actual_not_null != not_null
            or actual_pk_order != primary_key_order
            or actual_default != _SNAPSHOT_DEFAULTS.get(name)
        ):
            raise CoordinatorIntegrityError(
                f"cohort_node column {name!r} is incompatible with the "
                "snapshot contract"
            )
    if not cohort_nodes._snapshot_index_set_matches(connection, info[1]):
        raise CoordinatorIntegrityError("cohort_node index contract is incompatible")
    foreign_keys = connection.execute(
        f'PRAGMA main.foreign_key_list("{escaped}")'
    ).fetchall()
    expected_foreign_keys = {
        ("cohort_meta", "node_id", "node_id", "NO ACTION", "NO ACTION", "NONE")
    }
    actual_foreign_keys = {
        (row[2], row[3], row[4], row[5], row[6], row[7])
        for row in foreign_keys
    }
    if actual_foreign_keys != expected_foreign_keys:
        raise CoordinatorIntegrityError(
            "cohort_node foreign-key contract is incompatible"
        )
    violations = connection.execute(
        f'PRAGMA main.foreign_key_check("{escaped}")'
    ).fetchall()
    if violations:
        raise CoordinatorIntegrityError(
            "cohort_node contains foreign-key violations"
        )
    triggers = connection.execute(
        "SELECT name FROM main.sqlite_schema WHERE type='trigger' "
        "AND lower(tbl_name) = 'cohort_node'"
    ).fetchall()
    if triggers:
        raise CoordinatorIntegrityError(
            "Unexpected triggers on cohort_node prevent exact snapshot verification"
        )


def _validate_database(connection):
    try:
        source_gaps = cohort_nodes._mandatory_source_schema_gaps(connection)
        if source_gaps:
            raise CoordinatorIntegrityError(
                "Mandatory source integrity failed: "
                + cohort_nodes._format_source_generation_trigger_issues(
                    source_gaps
                )
            )
        trigger_gaps = cohort_nodes._source_generation_trigger_gaps(connection)
        fatal_trigger_gaps = cohort_nodes._mandatory_source_generation_trigger_gaps(
            trigger_gaps
        )
        if fatal_trigger_gaps:
            raise CoordinatorIntegrityError(
                "Mandatory generation-trigger integrity failed: "
                + cohort_nodes._format_source_generation_trigger_issues(
                    fatal_trigger_gaps
                )
            )
        generation = cohort_nodes.current_source_generation(connection)
        if type(generation) is not int or generation < 0:
            raise CoordinatorIntegrityError(
                "Global source generation is unreadable or invalid"
            )
        objects = cohort_nodes._schema_objects(connection)
        local_history = cohort_nodes._read_local_cohort_migration_history(
            connection, objects
        )
        if not local_history or cohort_nodes.SNAPSHOT_PROVENANCE_MIGRATION not in local_history:
            raise CoordinatorIntegrityError(
                "A validated cohort migration 005 ledger is required"
            )
        cohort_nodes._validate_recorded_cohort_artifacts(
            connection, objects, local_history
        )
        _snapshot_table_contract(connection)
        node_rows = connection.execute(
            "SELECT node_id FROM main.cohort_meta ORDER BY node_id"
        ).fetchall()
        nodes = tuple(row[0] for row in node_rows)
        if not nodes or any(not isinstance(node, str) or not node for node in nodes):
            raise CoordinatorIntegrityError(
                "A complete non-empty cohort_meta node set is required"
            )
        mastery_available, mastery_issues = cohort_nodes._mastery_source_availability(
            connection, trigger_gaps
        )
        return generation, nodes, mastery_available, tuple(mastery_issues)
    except CoordinatorIntegrityError:
        raise
    except (sqlite3.Error, cohort_nodes.CohortSourceIntegrityError,
            cohort_nodes.CohortTriggerIntegrityError) as exc:
        raise CoordinatorIntegrityError(
            f"Could not validate cohort transaction prerequisites: {exc}"
        ) from exc


def _snapshot_rows(connection):
    cursor = connection.execute(
        "SELECT * FROM main.cohort_node ORDER BY node_id, data_version"
    )
    return tuple(cursor.description[index][0] for index in range(len(cursor.description))), tuple(
        tuple(row) for row in cursor.fetchall()
    )


def _row_digest(columns, rows):
    digest = hashlib.sha256()
    header = json.dumps(columns, separators=(",", ":"), ensure_ascii=False)
    digest.update(len(header).to_bytes(8, "big"))
    digest.update(header.encode("utf-8"))
    digest.update(len(rows).to_bytes(8, "big"))
    for row in rows:
        encoded = json.dumps(
            row, separators=(",", ":"), ensure_ascii=False, allow_nan=False
        ).encode("utf-8")
        digest.update(len(encoded).to_bytes(8, "big"))
        digest.update(encoded)
    return digest.hexdigest()


def _new_versions(run_id, nodes):
    base = datetime.now(timezone.utc).strftime("%Y%m%dT%H%M%S%fZ")
    return MappingProxyType({
        node: f"{base}-{run_id.replace('-', '')[:12]}-{index:04d}"
        for index, node in enumerate(nodes)
    })


def _normalize_snapshot_versions(value, plan):
    if not isinstance(value, Mapping):
        raise CoordinatorIntegrityError(
            "Snapshot callback must return node_id to data_version mappings"
        )
    normalized = dict(value)
    if normalized != dict(plan.expected_snapshot_versions):
        raise CoordinatorIntegrityError(
            "Snapshot callback output does not match the exact expected-node set "
            "and planned data versions"
        )
    return normalized


def _verify_snapshot_delta(
    connection, baseline_digest, expected_nodes, versions, source_generation,
):
    columns, rows = _snapshot_rows(connection)
    expected_keys = {(node, version) for node, version in versions.items()}
    found = {}
    residual_rows = []
    for row in rows:
        item = dict(zip(columns, row))
        key = (item.get("node_id"), item.get("data_version"))
        if key in expected_keys:
            if key in found:
                return False, "duplicate planned snapshot key"
            found[key] = item
        else:
            residual_rows.append(row)
    if set(found) != expected_keys:
        return False, "committed snapshot rows do not match the expected set"
    if _row_digest(columns, tuple(residual_rows)) != baseline_digest:
        return False, "unexpected snapshot changes occurred during the run"
    if set(versions) != set(expected_nodes):
        return False, "planned snapshot nodes do not match the expected node set"
    if any(
        type(found[(node, version)].get("source_generation")) is not int
        or found[(node, version)]["source_generation"] != source_generation
        for node, version in versions.items()
    ):
        return False, "a planned snapshot has the wrong source generation"
    return True, None


def _readonly_connection(path, expected_identity):
    resolved = Path(path).resolve(strict=True)
    sidecar_identities = {}
    _validate_database_file_set(
        resolved,
        expected_identity,
        sidecar_identities=sidecar_identities,
    )
    connection = sqlite3.connect(
        resolved.as_uri() + "?mode=ro", uri=True, isolation_level=None
    )
    try:
        connection.row_factory = sqlite3.Row
        _validate_database_file_set(
            resolved,
            expected_identity,
            sidecar_identities=sidecar_identities,
        )
        connection.execute("BEGIN")
        _validate_database_file_set(
            resolved,
            expected_identity,
            sidecar_identities=sidecar_identities,
        )
        return connection, sidecar_identities
    except Exception:
        connection.close()
        raise


def _finish_readonly_connection(connection):
    """Always attempt close even when ending the read transaction fails."""
    try:
        if connection.in_transaction:
            try:
                connection.rollback()
            except Exception:
                pass
    finally:
        connection.close()


def _verify_committed_state(
    database_path, database_uuid, plan, expected_file_identity,
):
    connection, sidecar_identities = _readonly_connection(
        database_path, expected_file_identity
    )
    try:
        if read_database_identity(connection) != database_uuid:
            return False, "database identity changed"
        generation, _nodes, _mastery_available, _mastery_issues = (
            _validate_database(connection)
        )
        if generation < plan.source_generation:
            return False, "global source generation regressed"
        verified, reason = _verify_snapshot_delta(
            connection,
            plan.snapshot_baseline_digest,
            plan.expected_nodes,
            plan.expected_snapshot_versions,
            plan.source_generation,
        )
        _validate_database_file_set(
            database_path,
            expected_file_identity,
            sidecar_identities=sidecar_identities,
        )
        return verified, reason
    except (sqlite3.Error, CoordinatorError, CohortJournalError) as exc:
        return False, f"independent committed-state verification failed: {exc}"
    finally:
        _finish_readonly_connection(connection)


def _verify_rollback_state(
    database_path, database_uuid, prior_generation, prior_nodes,
    baseline_digest, expected_file_identity,
):
    connection, sidecar_identities = _readonly_connection(
        database_path, expected_file_identity
    )
    try:
        if read_database_identity(connection) != database_uuid:
            return False, "database identity changed"
        generation, nodes, _mastery_available, _mastery_issues = (
            _validate_database(connection)
        )
        columns, rows = _snapshot_rows(connection)
        if generation != prior_generation:
            return False, "source generation differs from the pre-run value"
        if nodes != prior_nodes:
            return False, "cohort node set differs from the pre-run value"
        if _row_digest(columns, rows) != baseline_digest:
            return False, "snapshot table differs from the pre-run state"
        _validate_database_file_set(
            database_path,
            expected_file_identity,
            sidecar_identities=sidecar_identities,
        )
        return True, None
    except (sqlite3.Error, CoordinatorError, CohortJournalError) as exc:
        return False, f"independent rollback verification failed: {exc}"
    finally:
        _finish_readonly_connection(connection)


class CohortRebuildCoordinator:
    """Internal A2-C1 coordinator contract; not connected to production APIs."""

    def __init__(self, database_path, journal_path, *, lock_timeout=0):
        self.database_path = Path(database_path)
        self.journal_path = Path(journal_path)
        self.lock_timeout = lock_timeout

    def run_foundation_for_testing(
        self,
        snapshot_work: Callable[[_TransactionView, RebuildPlan], Mapping[str, str]],
        *,
        prepare_work: Callable[[_TransactionView], object] | None = None,
        run_id: str | None = None,
    ) -> CoordinatorOutcome:
        """Run isolated transactional work and leave STARTED unresolved.

        Snapshot work must insert exactly one planned row for every node and
        return the exact planned mapping. This method never records SUCCEEDED,
        never publishes freshness, and is not a production rebuild entrypoint.
        Existing cohort_nodes.get_node() does not consult the journal, so a
        committed snapshot can still appear fresh to that legacy reader while
        this method leaves STARTED unresolved. Keep this foundation test-only
        until journal-aware reader freshness is implemented.
        """
        if not callable(snapshot_work):
            raise TypeError("snapshot_work must be callable")
        if prepare_work is not None and not callable(prepare_work):
            raise TypeError("prepare_work must be callable when supplied")
        run_id = str(uuid.uuid4()) if run_id is None else str(uuid.UUID(run_id))
        (
            database_path,
            journal_path,
            database_file_identity,
            journal_file_identity,
            database_sidecar_identities,
            journal_sidecar_identities,
        ) = _resolve_test_paths(
            self.database_path, self.journal_path
        )
        connection = _open_existing_database(
            database_path,
            timeout=self.lock_timeout,
            expected_identity=database_file_identity,
        )
        connection_closed = False
        def validate_storage():
            _validate_test_storage(
                database_path,
                database_file_identity,
                journal_path,
                journal_file_identity,
                database_sidecar_identities=database_sidecar_identities,
                journal_sidecar_identities=journal_sidecar_identities,
            )

        try:
            database_uuid = read_database_identity(connection)
            journal = CohortRebuildJournal(journal_path, database_uuid)
            validate_storage()
            with journal.acquire_lock(timeout=self.lock_timeout) as lock:
                validate_storage()
                if journal.pending_runs():
                    raise UnresolvedRunError(
                        "An unresolved cohort rebuild run blocks a new run"
                    )
                validate_storage()
                if read_database_identity(connection) != database_uuid:
                    raise DatabaseIdentityError(
                        "Database identity changed before coordinator start"
                    )
                connection.execute("BEGIN IMMEDIATE")
                validate_storage()
                connection.set_authorizer(_transaction_authorizer("readonly"))
                transaction = _TransactionView(connection)
                started_attempted = False
                callback_work_started = False
                plan = None
                prior_generation = None
                prior_nodes = None
                baseline_digest = None
                baseline_columns = None
                baseline_rows = None

                try:
                    validate_storage()
                    if read_database_identity(connection) != database_uuid:
                        raise DatabaseIdentityError(
                            "Database identity changed after acquiring the write lock"
                        )
                    prior_generation, prior_nodes, _mastery, _issues = (
                        _validate_database(connection)
                    )
                    baseline_columns, baseline_rows = _snapshot_rows(connection)
                    baseline_digest = _row_digest(
                        baseline_columns, baseline_rows
                    )

                    if prepare_work is not None:
                        validate_storage()
                        connection.set_authorizer(
                            _transaction_authorizer(
                                "prepare",
                                _validated_generation_trigger_names(connection),
                            )
                        )
                        callback_work_started = True
                        prepare_work(transaction)
                        validate_storage()
                        connection.set_authorizer(
                            _transaction_authorizer("readonly")
                        )

                    source_generation, expected_nodes, mastery_available, mastery_issues = (
                        _validate_database(connection)
                    )
                    columns_after_prepare, rows_after_prepare = _snapshot_rows(
                        connection
                    )
                    if _row_digest(columns_after_prepare, rows_after_prepare) != baseline_digest:
                        raise CoordinatorIntegrityError(
                            "prepare_work may change source evidence but cannot "
                            "write cohort snapshots"
                        )
                    versions = _new_versions(run_id, expected_nodes)
                    plan = RebuildPlan(
                        run_id=run_id,
                        expected_nodes=expected_nodes,
                        prior_source_generation=prior_generation,
                        source_generation=source_generation,
                        expected_snapshot_versions=versions,
                        snapshot_baseline_digest=baseline_digest,
                        mastery_available=mastery_available,
                        mastery_issues=mastery_issues,
                    )
                    started_attempted = True
                    validate_storage()
                    journal.append_started(
                        lock,
                        run_id,
                        expected_nodes,
                        source_generation,
                        prior_source_generation=prior_generation,
                        expected_snapshot_versions=dict(versions),
                        snapshot_baseline_digest=baseline_digest,
                    )
                    validate_storage()
                    started = journal.pending_runs().get(run_id)
                    if (
                        not started
                        or started.get("expected_nodes") != list(expected_nodes)
                        or started.get("source_generation") != source_generation
                        or started.get("prior_source_generation") != prior_generation
                        or started.get("expected_snapshot_versions") != dict(versions)
                        or started.get("snapshot_baseline_digest") != baseline_digest
                    ):
                        raise CoordinatorError(
                            "Durable STARTED record did not match the coordinator plan"
                        )
                    validate_storage()
                    connection.set_authorizer(
                        _transaction_authorizer("snapshot")
                    )
                    callback_work_started = True
                    output_versions = _normalize_snapshot_versions(
                        snapshot_work(transaction, plan), plan
                    )
                    validate_storage()
                    connection.set_authorizer(
                        _transaction_authorizer("readonly")
                    )
                    current_generation, current_nodes, _available, _issues = (
                        _validate_database(connection)
                    )
                    if current_generation != source_generation:
                        raise CoordinatorIntegrityError(
                            "Snapshot work changed source generation after STARTED"
                        )
                    if current_nodes != expected_nodes:
                        raise CoordinatorIntegrityError(
                            "Snapshot work changed the expected cohort node set"
                        )
                    verified, reason = _verify_snapshot_delta(
                        connection,
                        baseline_digest,
                        expected_nodes,
                        output_versions,
                        source_generation,
                    )
                    if not verified:
                        raise CoordinatorIntegrityError(
                            f"Pre-commit snapshot verification failed: {reason}"
                        )

                    validate_storage()
                    connection.set_authorizer(None)
                    connection.commit()

                    validate_storage()
                    committed, reason = _verify_committed_state(
                        database_path,
                        database_uuid,
                        plan,
                        database_file_identity,
                    )
                    return CoordinatorOutcome(
                        plan,
                        "commit-verified" if committed else "committed-unverified",
                        "verified" if committed else "unresolved",
                        "STARTED",
                        error=None if committed else reason,
                    )
                except Exception as exc:
                    try:
                        connection.set_authorizer(None)
                    except Exception:
                        pass
                    rollback_error = None
                    try:
                        transaction_open = connection.in_transaction
                    except Exception:
                        transaction_open = True
                    if transaction_open:
                        try:
                            connection.rollback()
                        except Exception as error:
                            rollback_error = error

                    close_error = None
                    if rollback_error is not None:
                        # Do not inspect through a second connection while the
                        # first connection might still hide uncommitted writes.
                        try:
                            connection.close()
                            connection_closed = True
                        except Exception as error:
                            close_error = error

                    rollback_verified = False
                    rollback_reason = "pre-run state was not captured"
                    if (
                        prior_generation is not None
                        and prior_nodes is not None
                        and baseline_digest is not None
                        and (rollback_error is None or connection_closed)
                    ):
                        try:
                            rollback_verified, rollback_reason = (
                                _verify_rollback_state(
                                    database_path,
                                    database_uuid,
                                    prior_generation,
                                    prior_nodes,
                                    baseline_digest,
                                    database_file_identity,
                                )
                            )
                        except Exception as verify_error:
                            rollback_reason = (
                                "independent rollback verification raised: "
                                f"{verify_error}"
                            )

                    journal_state = "NOT_RECORDED"
                    journal_reason = None
                    if started_attempted and plan is not None:
                        try:
                            validate_storage()
                        except Exception as storage_error:
                            journal_state = "UNRESOLVED"
                            journal_reason = (
                                "coordinator file identity is unresolved: "
                                f"{storage_error}"
                            )
                        else:
                            journal_state, journal_reason = _journal_run_state(
                                journal, plan.run_id
                            )

                    if rollback_verified:
                        if started_attempted and plan is not None:
                            if journal_state == "STARTED":
                                return self._append_failed_outcome(
                                    journal,
                                    lock,
                                    plan,
                                    exc,
                                    storage_validator=validate_storage,
                                )
                            return CoordinatorOutcome(
                                plan,
                                "rollback-verified",
                                "rollback-verified",
                                journal_state,
                                error=(
                                    f"{exc}; {journal_reason}"
                                    if journal_reason else str(exc)
                                ),
                            )
                        if rollback_error is not None:
                            raise CoordinatorTransactionError(
                                f"The operation failed ({exc}); persisted "
                                "pre-run state was independently verified after "
                                f"rollback raised {rollback_error}"
                            ) from exc
                        raise

                    if (
                        not started_attempted
                        and not callback_work_started
                        and rollback_error is None
                    ):
                        # Only read-only preflight ran inside this transaction;
                        # preserve its typed integrity exception after the
                        # coordinator-owned rollback succeeded.
                        raise

                    committed = False
                    commit_reason = "commit verification was not applicable"
                    if plan is not None:
                        try:
                            committed, commit_reason = _verify_committed_state(
                                database_path,
                                database_uuid,
                                plan,
                                database_file_identity,
                            )
                        except Exception as verify_error:
                            commit_reason = (
                                "independent commit verification raised: "
                                f"{verify_error}"
                            )
                    if committed and journal_state == "STARTED":
                        return CoordinatorOutcome(
                            plan,
                            "commit-verified",
                            "verified",
                            "STARTED",
                            error=str(exc),
                        )
                    if plan is None:
                        raise CoordinatorTransactionError(
                            "Transaction outcome is unresolved; rollback has "
                            "not been established. "
                            f"operation error={exc}; rollback verification="
                            f"{rollback_reason}; rollback error={rollback_error}; "
                            f"connection close error={close_error}"
                        ) from exc
                    return CoordinatorOutcome(
                        plan,
                        "ambiguous",
                        "unresolved",
                        journal_state,
                        error=(
                            f"{exc}; rollback verification: {rollback_reason}; "
                            f"commit verification: {commit_reason}; "
                            f"rollback error: {rollback_error}; "
                            f"connection close error: {close_error}; "
                            f"journal state detail: {journal_reason}"
                        ),
                    )
        finally:
            if not connection_closed:
                try:
                    try:
                        transaction_open = connection.in_transaction
                    except Exception:
                        transaction_open = True
                    if transaction_open:
                        try:
                            connection.set_authorizer(None)
                        except Exception:
                            pass
                        try:
                            connection.rollback()
                        except Exception:
                            pass
                finally:
                    try:
                        connection.close()
                    except Exception:
                        pass

    @staticmethod
    def _append_failed_outcome(
        journal, lock, plan, error, *, storage_validator=None,
    ):
        if storage_validator is not None:
            try:
                storage_validator()
            except Exception as storage_error:
                return CoordinatorOutcome(
                    plan,
                    "rollback-verified",
                    "rollback-verified-isolation-unresolved",
                    "UNRESOLVED",
                    error=(
                        f"{error}; FAILED was not appended because file "
                        f"identity validation failed: {storage_error}"
                    ),
                )
        state, state_error = _journal_run_state(journal, plan.run_id)
        if state != "STARTED":
            return CoordinatorOutcome(
                plan,
                "rollback-verified",
                "rollback-verified",
                state,
                error=(
                    f"{error}; FAILED was not appended because the durable "
                    f"run state is {state}: {state_error}"
                ),
            )
        try:
            if storage_validator is not None:
                storage_validator()
            journal.append_failed(lock, plan.run_id, str(error) or type(error).__name__)
        except Exception as journal_error:
            write_error = journal_error
        else:
            write_error = None
        try:
            if storage_validator is not None:
                storage_validator()
            state, validation_error = _journal_run_state(journal, plan.run_id)
        except Exception as validation_error:
            state = "UNRESOLVED"
        if state == "UNRESOLVED":
            return CoordinatorOutcome(
                plan,
                "rollback-verified",
                "rollback-verified-journal-unavailable",
                "UNRESOLVED",
                error=(
                    f"{error}; FAILED write error: {write_error}; "
                    f"journal validation error: {validation_error}"
                ),
            )
        if state == "FAILED":
            return CoordinatorOutcome(
                plan,
                "rollback-verified",
                "rollback-verified",
                "FAILED",
                error=str(error),
            )
        return CoordinatorOutcome(
            plan,
            "rollback-verified",
            "rollback-verified-journal-pending",
            state,
            error=(
                str(error) if write_error is None else
                f"{error}; FAILED event write failed: {write_error}"
            ),
        )
