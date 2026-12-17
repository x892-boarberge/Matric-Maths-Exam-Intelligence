"""Transactional, versioned schema migrations for MethodMarker SQLite stores."""

from __future__ import annotations

import hashlib
import json
import os
import re
import sqlite3
import stat
from dataclasses import dataclass
from datetime import datetime, timezone
from pathlib import Path
from typing import Callable, Iterable


REGISTRY_TABLE = "schema_migrations"
REGISTRY_BOOTSTRAP_ID = "registry.v1"
COHORT_HISTORY_SOURCE = "cohort_schema_migration"
FRESH_INSTALL_PROVENANCE_MIGRATION_ID = (
    "install.001.fresh_database_provenance"
)
FRESH_INSTALL_EVENT_ID = "fresh_database.v1"
COHORT_INITIALIZATION_EVENT_ID = "cohort_initialization_started.v1"
LEARNER_STORE_CORE_MIGRATION_ID = "source.004.learner_store.v1"


class MigrationError(RuntimeError):
    """Base error for migration definition, validation, and execution failures."""


class MigrationConflictError(MigrationError):
    """An existing schema object or migration identity conflicts with its contract."""


class MigrationDependencyError(MigrationError):
    """A migration dependency is missing, cyclic, or not successfully applied."""


class MigrationNotAppliedError(MigrationError):
    """A commit failure was reconciled to the unchanged pre-migration state."""


class MigrationOutcomeUnknownError(MigrationError):
    """A commit outcome could not be reconciled safely."""


@dataclass(frozen=True)
class MigrationDefinition:
    migration_id: str
    dependencies: tuple[str, ...]
    statements: tuple[str, ...]
    reconciliation_version: str
    apply: Callable[[sqlite3.Connection], None]


@dataclass(frozen=True)
class MigrationResult:
    database_path: Path
    applied_migrations: tuple[str, ...]
    imported_legacy_records: int
    fresh_install: bool


LEARNER_EVENTS_DDL = """CREATE TABLE learner_events (
    event_id TEXT PRIMARY KEY,
    learner_id TEXT NOT NULL,
    skill_id TEXT,
    question_id TEXT,
    event_type TEXT NOT NULL,
    timestamp TEXT NOT NULL,
    notes TEXT,
    session_id TEXT,
    question_text TEXT,
    answer_text TEXT,
    answer_source TEXT,
    lane_key TEXT,
    intent TEXT,
    rule_intent TEXT,
    classifier_source TEXT,
    classifier_confidence REAL,
    next_attempt_id TEXT
)"""

LEARNER_EVENTS_V1_DDL = """CREATE TABLE learner_events (
    event_id TEXT PRIMARY KEY,
    learner_id TEXT NOT NULL,
    skill_id TEXT,
    question_id TEXT,
    event_type TEXT NOT NULL,
    timestamp TEXT NOT NULL,
    notes TEXT,
    session_id TEXT
)"""

MASTERY_POLICY_DDL = """CREATE TABLE mastery_policy (
    version TEXT PRIMARY KEY,
    threshold_k INTEGER NOT NULL,
    threshold_n INTEGER NOT NULL,
    sittings_required INTEGER NOT NULL,
    spacing_min_days INTEGER NOT NULL,
    spacing_max_days INTEGER NOT NULL,
    variant_required INTEGER NOT NULL,
    retention_delay_days INTEGER NOT NULL,
    retention_grace_days INTEGER NOT NULL,
    retention_threshold_k INTEGER NOT NULL,
    retention_threshold_n INTEGER NOT NULL,
    created_at TEXT NOT NULL,
    notes TEXT
)"""

MASTERY_DECISION_DDL = """CREATE TABLE mastery_decision (
    decision_id TEXT PRIMARY KEY,
    learner_id TEXT NOT NULL,
    skill_id TEXT NOT NULL,
    policy_version TEXT NOT NULL,
    decided_at TEXT NOT NULL,
    tier_at_decision TEXT NOT NULL,
    evidence_json TEXT,
    question_ids TEXT,
    skill_coverage TEXT,
    retention_due_at TEXT NOT NULL,
    retention_status TEXT NOT NULL DEFAULT 'pending',
    retention_attempted_at TEXT,
    retention_pass_result INTEGER,
    retention_question_ids TEXT,
    retention_evidence_json TEXT,
    notes TEXT,
    FOREIGN KEY (policy_version) REFERENCES mastery_policy(version)
)"""

LEARNER_STORE_LEARNER_DDL = """CREATE TABLE learner (
    learner_id TEXT PRIMARY KEY,
    created_at TEXT NOT NULL,
    last_seen TEXT NOT NULL
)"""

LEARNER_STORE_SESSION_DDL = """CREATE TABLE session (
    session_id TEXT PRIMARY KEY,
    learner_id TEXT NOT NULL,
    started_at TEXT NOT NULL,
    ended_at TEXT,
    skill_id TEXT
)"""

LEARNER_STORE_ATTEMPT_DDL = """CREATE TABLE attempt (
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
)"""

LEARNER_STORE_MASTERY_DDL = """CREATE TABLE mastery (
    learner_id TEXT NOT NULL,
    skill_id TEXT NOT NULL,
    mastery_state TEXT NOT NULL,
    sittings_passed INTEGER NOT NULL DEFAULT 0,
    last_sitting_at TEXT,
    updated_at TEXT NOT NULL,
    PRIMARY KEY (learner_id, skill_id)
)"""

INSTALLATION_PROVENANCE_DDL = """CREATE TABLE installation_provenance (
    event_id TEXT PRIMARY KEY NOT NULL,
    event_kind TEXT NOT NULL,
    recorded_at TEXT NOT NULL
)"""

LEARNER_EVENT_INDEX_SQL = {
    "idx_events_learner": (
        "CREATE INDEX idx_events_learner ON learner_events(learner_id)"
    ),
    "idx_events_type": (
        "CREATE INDEX idx_events_type ON learner_events(event_type)"
    ),
    "idx_events_intent": (
        "CREATE INDEX idx_events_intent ON learner_events(intent, timestamp)"
    ),
    "idx_events_rule_intent": (
        "CREATE INDEX idx_events_rule_intent "
        "ON learner_events(rule_intent, timestamp)"
    ),
    "idx_events_lane": (
        "CREATE INDEX idx_events_lane ON learner_events(lane_key, timestamp)"
    ),
    "idx_events_next_attempt": (
        "CREATE INDEX idx_events_next_attempt "
        "ON learner_events(next_attempt_id)"
    ),
}

MASTERY_DECISION_INDEX_SQL = {
    "idx_md_learner_skill": (
        "CREATE INDEX idx_md_learner_skill "
        "ON mastery_decision(learner_id, skill_id)"
    ),
    "idx_md_status": (
        "CREATE INDEX idx_md_status ON mastery_decision(retention_status)"
    ),
    "idx_md_due": (
        "CREATE INDEX idx_md_due "
        "ON mastery_decision(retention_due_at)"
    ),
}

REGISTRY_DDL = """CREATE TABLE schema_migrations (
    migration_id TEXT PRIMARY KEY NOT NULL,
    checksum TEXT,
    dependencies_json TEXT,
    applied_at TEXT NOT NULL,
    record_kind TEXT NOT NULL
        CHECK (record_kind IN ('applied', 'legacy_unverified')),
    source_registry TEXT,
    source_migration_id TEXT,
    CHECK (
        (record_kind = 'applied'
         AND checksum IS NOT NULL
         AND dependencies_json IS NOT NULL
         AND source_registry IS NULL
         AND source_migration_id IS NULL)
        OR
        (record_kind = 'legacy_unverified'
         AND checksum IS NULL
         AND dependencies_json IS NULL
         AND source_registry IS NOT NULL
         AND source_migration_id IS NOT NULL)
    )
)"""

REGISTRY_LEGACY_INDEX_SQL = (
    "CREATE UNIQUE INDEX schema_migrations_legacy_source "
    "ON schema_migrations(source_registry, source_migration_id)"
)

def _column_contract(names, required, primary_key=()):
    return tuple(
        (
            name,
            declared_type,
            int(name in required),
            default,
            primary_key.index(name) + 1 if name in primary_key else 0,
        )
        for name, declared_type, default in names
    )


REGISTRY_COLUMNS = _column_contract(
    (
        ("migration_id", "TEXT", None),
        ("checksum", "TEXT", None),
        ("dependencies_json", "TEXT", None),
        ("applied_at", "TEXT", None),
        ("record_kind", "TEXT", None),
        ("source_registry", "TEXT", None),
        ("source_migration_id", "TEXT", None),
    ),
    required=("migration_id", "applied_at", "record_kind"),
    primary_key=("migration_id",),
)

LEARNER_EVENT_COLUMNS = _column_contract(
    (
        ("event_id", "TEXT", None),
        ("learner_id", "TEXT", None),
        ("skill_id", "TEXT", None),
        ("question_id", "TEXT", None),
        ("event_type", "TEXT", None),
        ("timestamp", "TEXT", None),
        ("notes", "TEXT", None),
        ("session_id", "TEXT", None),
        ("question_text", "TEXT", None),
        ("answer_text", "TEXT", None),
        ("answer_source", "TEXT", None),
        ("lane_key", "TEXT", None),
        ("intent", "TEXT", None),
        ("rule_intent", "TEXT", None),
        ("classifier_source", "TEXT", None),
        ("classifier_confidence", "REAL", None),
        ("next_attempt_id", "TEXT", None),
    ),
    required=("learner_id", "event_type", "timestamp"),
    primary_key=("event_id",),
)

LEARNER_EVENT_V1_COLUMNS = LEARNER_EVENT_COLUMNS[:8]

MASTERY_POLICY_COLUMNS = _column_contract(
    (
        ("version", "TEXT", None),
        ("threshold_k", "INTEGER", None),
        ("threshold_n", "INTEGER", None),
        ("sittings_required", "INTEGER", None),
        ("spacing_min_days", "INTEGER", None),
        ("spacing_max_days", "INTEGER", None),
        ("variant_required", "INTEGER", None),
        ("retention_delay_days", "INTEGER", None),
        ("retention_grace_days", "INTEGER", None),
        ("retention_threshold_k", "INTEGER", None),
        ("retention_threshold_n", "INTEGER", None),
        ("created_at", "TEXT", None),
        ("notes", "TEXT", None),
    ),
    required=(
        "threshold_k", "threshold_n", "sittings_required",
        "spacing_min_days", "spacing_max_days", "variant_required",
        "retention_delay_days", "retention_grace_days",
        "retention_threshold_k", "retention_threshold_n", "created_at",
    ),
    primary_key=("version",),
)

MASTERY_DECISION_COLUMNS = _column_contract(
    (
        ("decision_id", "TEXT", None),
        ("learner_id", "TEXT", None),
        ("skill_id", "TEXT", None),
        ("policy_version", "TEXT", None),
        ("decided_at", "TEXT", None),
        ("tier_at_decision", "TEXT", None),
        ("evidence_json", "TEXT", None),
        ("question_ids", "TEXT", None),
        ("skill_coverage", "TEXT", None),
        ("retention_due_at", "TEXT", None),
        ("retention_status", "TEXT", "'pending'"),
        ("retention_attempted_at", "TEXT", None),
        ("retention_pass_result", "INTEGER", None),
        ("retention_question_ids", "TEXT", None),
        ("retention_evidence_json", "TEXT", None),
        ("notes", "TEXT", None),
    ),
    required=(
        "learner_id", "skill_id", "policy_version", "decided_at",
        "tier_at_decision", "retention_due_at", "retention_status",
    ),
    primary_key=("decision_id",),
)

LEARNER_STORE_LEARNER_COLUMNS = _column_contract(
    (
        ("learner_id", "TEXT", None),
        ("created_at", "TEXT", None),
        ("last_seen", "TEXT", None),
    ),
    required=("created_at", "last_seen"),
    primary_key=("learner_id",),
)

LEARNER_STORE_SESSION_COLUMNS = _column_contract(
    (
        ("session_id", "TEXT", None),
        ("learner_id", "TEXT", None),
        ("started_at", "TEXT", None),
        ("ended_at", "TEXT", None),
        ("skill_id", "TEXT", None),
    ),
    required=("learner_id", "started_at"),
    primary_key=("session_id",),
)

LEARNER_STORE_ATTEMPT_COLUMNS = _column_contract(
    (
        ("attempt_id", "TEXT", None),
        ("session_id", "TEXT", None),
        ("learner_id", "TEXT", None),
        ("skill_id", "TEXT", None),
        ("timestamp", "TEXT", None),
        ("response", "TEXT", None),
        ("diagnosis_rule_id", "TEXT", None),
        ("misconception_id", "TEXT", None),
        ("hint_level", "TEXT", None),
        ("error_type", "TEXT", None),
        ("evidence_json", "TEXT", None),
        ("question_id", "TEXT", None),
    ),
    required=(
        "session_id", "learner_id", "skill_id", "timestamp",
    ),
    primary_key=("attempt_id",),
)

LEARNER_STORE_MASTERY_COLUMNS = _column_contract(
    (
        ("learner_id", "TEXT", None),
        ("skill_id", "TEXT", None),
        ("mastery_state", "TEXT", None),
        ("sittings_passed", "INTEGER", "0"),
        ("last_sitting_at", "TEXT", None),
        ("updated_at", "TEXT", None),
    ),
    required=("learner_id", "skill_id", "mastery_state", "sittings_passed", "updated_at"),
    primary_key=("learner_id", "skill_id"),
)

LEARNER_STORE_ATTEMPT_INDEX_SQL = {
    "idx_attempt_learner_skill": (
        "CREATE INDEX idx_attempt_learner_skill "
        "ON attempt(learner_id, skill_id, timestamp)"
    ),
}

LEARNER_STORE_MASTERY_INDEX_SQL = {
    "idx_mastery_learner": "CREATE INDEX idx_mastery_learner ON mastery(learner_id)",
}

INSTALLATION_PROVENANCE_COLUMNS = _column_contract(
    (
        ("event_id", "TEXT", None),
        ("event_kind", "TEXT", None),
        ("recorded_at", "TEXT", None),
    ),
    required=("event_id", "event_kind", "recorded_at"),
    primary_key=("event_id",),
)


def _canonical_sql(sql):
    """Normalize DDL tokens without interpreting SQL semantics."""
    tokens = re.findall(
        r"'(?:''|[^'])*'|\"(?:\"\"|[^\"])*\"|`[^`]*`|\[[^\]]*\]|"
        r"[A-Za-z_][A-Za-z0-9_$]*|\d+|[^\s]",
        sql.strip().rstrip(";"),
    )
    normalized = []
    index = 0
    while index < len(tokens):
        token = tokens[index]
        if (
            token.lower() == "if"
            and index + 2 < len(tokens)
            and tokens[index + 1].lower() == "not"
            and tokens[index + 2].lower() == "exists"
        ):
            index += 3
            continue
        if token.startswith("'"):
            normalized.append(token)
        elif token.startswith('"'):
            normalized.append(token[1:-1].replace('""', '"').lower())
        elif token.startswith("`"):
            normalized.append(token[1:-1].lower())
        elif token.startswith("["):
            normalized.append(token[1:-1].lower())
        else:
            normalized.append(token.lower())
        index += 1
    return "".join(normalized)


def _migration_checksum(migration):
    manifest = {
        "format": "methodmarker-schema-migration-v1",
        "migration_id": migration.migration_id,
        "dependencies": list(migration.dependencies),
        "statements": list(migration.statements),
        "reconciliation_version": migration.reconciliation_version,
    }
    encoded = json.dumps(
        manifest, sort_keys=True, separators=(",", ":"), ensure_ascii=False
    ).encode("utf-8")
    return hashlib.sha256(encoded).hexdigest()


def order_migrations(migrations: Iterable[MigrationDefinition]):
    definitions = list(migrations)
    by_id = {}
    for migration in definitions:
        if migration.migration_id in by_id:
            raise MigrationConflictError(
                f"Duplicate migration ID: {migration.migration_id}"
            )
        by_id[migration.migration_id] = migration
    for migration in definitions:
        missing = set(migration.dependencies) - set(by_id)
        if missing:
            raise MigrationDependencyError(
                f"{migration.migration_id} has unknown dependencies: "
                f"{sorted(missing)}"
            )
    ordered = []
    temporary = set()
    permanent = set()

    def visit(migration_id):
        if migration_id in permanent:
            return
        if migration_id in temporary:
            raise MigrationDependencyError(
                f"Migration dependency cycle includes {migration_id}"
            )
        temporary.add(migration_id)
        migration = by_id[migration_id]
        for dependency in sorted(migration.dependencies):
            visit(dependency)
        temporary.remove(migration_id)
        permanent.add(migration_id)
        ordered.append(migration)

    for migration_id in sorted(by_id):
        visit(migration_id)
    return tuple(ordered)


def _utc_now():
    return datetime.now(timezone.utc).isoformat(timespec="microseconds")


def _object_type(conn, name):
    row = conn.execute(
        "SELECT type FROM main.sqlite_schema WHERE name = ?", (name,)
    ).fetchone()
    return row[0] if row else None


def _metadata_rows(conn, statement, description, parameters=()):
    try:
        return conn.execute(statement, parameters).fetchall()
    except sqlite3.DatabaseError as exc:
        raise MigrationConflictError(
            f"Unable to inspect schema metadata for {description}"
        ) from exc


def _table_definition(conn, table):
    rows = _metadata_rows(
        conn,
        "SELECT sql FROM main.sqlite_schema "
        "WHERE type = 'table' AND name = ?",
        table,
        (table,),
    )
    if len(rows) != 1 or not isinstance(rows[0][0], str) or not rows[0][0]:
        raise MigrationConflictError(
            f"{table} has missing or unreadable table-definition metadata"
        )
    return rows[0][0]


def _columns(conn, table):
    escaped = table.replace('"', '""')
    rows = _metadata_rows(
        conn, f'PRAGMA main.table_xinfo("{escaped}")', table
    )
    if any(len(row) < 7 for row in rows):
        raise MigrationConflictError(
            f"SQLite returned malformed column metadata for {table}"
        )
    return rows


def _validate_table(conn, table, expected_columns, expected_fks=()):
    object_type = _object_type(conn, table)
    if object_type is None:
        return False
    if object_type != "table":
        raise MigrationConflictError(
            f"{table} exists as {object_type}, expected a table"
        )
    _validate_column_contract(conn, table, expected_columns)
    _validate_table_constraints(conn, table, expected_fks)
    return True


def _validate_table_definition(conn, table, expected_ddl):
    if _canonical_sql(_table_definition(conn, table)) != _canonical_sql(
        expected_ddl
    ):
        raise MigrationConflictError(
            f"{table} has an incompatible table definition"
        )


def _validate_index(conn, table, name, expected_sql, *, unique=False):
    rows = _metadata_rows(
        conn,
        "SELECT type, tbl_name, sql FROM main.sqlite_schema WHERE name = ?",
        name,
        (name,),
    )
    if not rows:
        return False
    if len(rows) != 1 or len(rows[0]) < 3:
        raise MigrationConflictError(
            f"Index {name} has malformed schema metadata"
        )
    row = rows[0]
    if (
        row[0] != "index"
        or row[1] != table
        or not isinstance(row[2], str)
        or _canonical_sql(row[2]) != _canonical_sql(expected_sql)
    ):
        raise MigrationConflictError(
            f"Index {name} has an incompatible definition"
        )

    escaped = table.replace('"', '""')
    index_rows = _metadata_rows(
        conn, f'PRAGMA main.index_list("{escaped}")', table
    )
    if any(len(item) < 5 for item in index_rows):
        raise MigrationConflictError(
            f"Index list metadata for {table} is malformed"
        )
    listed = next((item for item in index_rows if item[1] == name), None)
    if listed is None or listed[2] != int(unique) or listed[4] != 0:
        raise MigrationConflictError(
            f"Index {name} has incompatible uniqueness or partial semantics"
        )
    index_escaped = name.replace('"', '""')
    xinfo = _metadata_rows(
        conn, f'PRAGMA main.index_xinfo("{index_escaped}")', name
    )
    if any(len(item) < 6 for item in xinfo):
        raise MigrationConflictError(
            f"Index {name} has malformed indexed-column metadata"
        )
    columns = tuple(item[2] for item in xinfo if item[5] == 1)
    expected_columns = _index_columns(expected_sql)
    if columns != expected_columns:
        raise MigrationConflictError(
            f"Index {name} does not cover its declared columns"
        )
    return True


def _validate_index_objects(
    conn, table, expected_indexes, *, unique_indexes=()
):
    escaped = table.replace('"', '""')
    rows = _metadata_rows(
        conn, f'PRAGMA main.index_list("{escaped}")', table
    )
    if any(len(row) < 5 for row in rows):
        raise MigrationConflictError(
            f"SQLite returned malformed index metadata for {table}"
        )

    actual = {row[1]: row for row in rows if row[3] != "pk"}
    expected_names = set(expected_indexes)
    unexpected = set(actual) - expected_names
    missing = expected_names - set(actual)
    if unexpected:
        raise MigrationConflictError(
            f"{table} has unexpected indexes: {sorted(unexpected)}"
        )
    if missing:
        raise MigrationConflictError(
            f"{table} is missing indexes: {sorted(missing)}"
        )

    for name, sql in expected_indexes.items():
        if not _validate_index(
            conn, table, name, sql, unique=name in unique_indexes
        ):
            raise MigrationConflictError(
                f"{table} is missing required index {name}"
            )


def _validate_trigger_objects(
    conn, table, expected_triggers=None, ignored_trigger_prefixes=()
):
    expected_triggers = expected_triggers or {}
    rows = _metadata_rows(
        conn,
        "SELECT name, sql FROM main.sqlite_schema "
        "WHERE type = 'trigger' AND tbl_name = ? ORDER BY name",
        table,
        (table,),
    )
    if any(len(row) < 2 for row in rows):
        raise MigrationConflictError(
            f"SQLite returned malformed trigger metadata for {table}"
        )
    ignored_prefixes = tuple(
        prefix.casefold() for prefix in ignored_trigger_prefixes
    )
    actual = {
        row[0]: row[1]
        for row in rows
        if not row[0].casefold().startswith(ignored_prefixes)
    }
    unexpected = set(actual) - set(expected_triggers)
    if unexpected:
        raise MigrationConflictError(
            f"{table} has unexpected triggers: {sorted(unexpected)}"
        )
    for name, sql in actual.items():
        if (
            not isinstance(sql, str)
            or _canonical_sql(sql) != _canonical_sql(expected_triggers[name])
        ):
            raise MigrationConflictError(
                f"Trigger {name} has an incompatible definition"
            )


def _validate_table_objects(
    conn,
    table,
    expected_indexes,
    *,
    unique_indexes=(),
    expected_triggers=None,
    ignored_trigger_prefixes=(),
):
    _validate_index_objects(
        conn, table, expected_indexes, unique_indexes=unique_indexes
    )
    _validate_trigger_objects(
        conn,
        table,
        expected_triggers=expected_triggers,
        ignored_trigger_prefixes=ignored_trigger_prefixes,
    )


def _index_columns(index_sql):
    match = re.search(r"\bon\s+[^(]+\(([^)]+)\)", index_sql, re.IGNORECASE)
    if not match:
        raise MigrationConflictError(
            f"Unsupported canonical index definition: {index_sql}"
        )
    columns = []
    for part in match.group(1).split(","):
        column = re.sub(r"\s+(?:ASC|DESC)\s*$", "", part.strip(), flags=re.I)
        columns.append(column.strip().strip('"`[]').lower())
    return tuple(columns)


def _ensure_index(conn, table, name, sql, *, unique=False):
    if not _validate_index(conn, table, name, sql, unique=unique):
        conn.execute(sql)
        _validate_index(conn, table, name, sql, unique=unique)


def _ensure_learner_events(conn):
    if _object_type(conn, "learner_events") is None:
        conn.execute(LEARNER_EVENTS_DDL)
    else:
        if _object_type(conn, "learner_events") != "table":
            raise MigrationConflictError(
                "learner_events exists but is not a table"
            )
        columns = _columns(conn, "learner_events")
        known = {row[1]: row for row in columns}
        base_names = [row[0] for row in LEARNER_EVENT_V1_COLUMNS]
        if not set(base_names).issubset(known):
            raise MigrationConflictError(
                "learner_events is missing historical baseline columns"
            )
        unexpected = set(known) - {row[0] for row in LEARNER_EVENT_COLUMNS}
        if unexpected:
            raise MigrationConflictError(
                "learner_events has unrecognized columns: "
                + ", ".join(sorted(unexpected))
            )
        # Validate existing columns before adding any missing extension column.
        for name, declared, not_null, default, pk in LEARNER_EVENT_COLUMNS:
            if name not in known:
                continue
            row = known[name]
            actual = (
                row[1], (row[2] or "").upper(), row[3], row[4], row[5],
                row[6],
            )
            expected = (name, declared, not_null, default, pk, 0)
            if actual != expected:
                raise MigrationConflictError(
                    f"learner_events.{name} conflicts with the approved "
                    "column contract"
                )
        for name, declared, not_null, default, pk in LEARNER_EVENT_COLUMNS:
            if name in known:
                continue
            if name in {row[0] for row in LEARNER_EVENT_V1_COLUMNS}:
                raise MigrationConflictError(
                    f"learner_events baseline column {name} is missing"
                )
            conn.execute(
                f'ALTER TABLE learner_events ADD COLUMN "{name}" {declared}'
            )
        # SQLite ALTER TABLE preserves data but its serialized DDL can retain
        # the historical CREATE statement; column metadata is authoritative
        # for this additive migration. Reject unapproved table constraints.
        _validate_table_constraints(
            conn, "learner_events", expected_fks=()
        )

    for name, sql in LEARNER_EVENT_INDEX_SQL.items():
        _ensure_index(conn, "learner_events", name, sql)
    _validate_column_contract(conn, "learner_events", LEARNER_EVENT_COLUMNS)
    _validate_table_objects(
        conn,
        "learner_events",
        LEARNER_EVENT_INDEX_SQL,
        ignored_trigger_prefixes=("cohort_gen_",),
    )


def _validate_column_contract(conn, table, expected_columns):
    actual = tuple(
        (
            row[1], (row[2] or "").upper(), row[3], row[4], row[5], row[6]
        )
        for row in _columns(conn, table)
    )
    expected = tuple((*column, 0) for column in expected_columns)
    if actual != expected:
        raise MigrationConflictError(
            f"{table} columns do not match the ordered contract "
            "(names, types, nullability, defaults, keys, or hidden status)"
        )


def _validate_table_constraints(conn, table, expected_fks):
    sql = _table_definition(conn, table)
    # The supported contracts declare only their primary key and listed FKs.
    # SQLite metadata verifies the latter; this rejects additional constraints
    # that PRAGMA table_xinfo does not expose.
    constraint_tokens = re.findall(
        r"\b(CHECK|UNIQUE|COLLATE|REFERENCES|FOREIGN\s+KEY)\b",
        sql,
        re.IGNORECASE,
    )
    allowed = (
        ["FOREIGN KEY", "REFERENCES"] * len(expected_fks)
        if expected_fks else []
    )
    normalized = [re.sub(r"\s+", " ", token.upper()) for token in constraint_tokens]
    if normalized != allowed:
        raise MigrationConflictError(
            f"{table} has unapproved table constraints"
        )
    if re.search(r"\bWITHOUT\s+ROWID\b|\bSTRICT\b|\bON\s+CONFLICT\b", sql, re.I):
        raise MigrationConflictError(
            f"{table} has unapproved table options or conflict behavior"
        )
    escaped = table.replace('"', '""')
    primary_key_columns = tuple(
        row[1] for row in sorted(
            (column for column in _columns(conn, table) if column[5]),
            key=lambda column: column[5],
        )
    )
    indexes = _metadata_rows(
        conn, f'PRAGMA main.index_list("{escaped}")', table
    )
    if any(len(index) < 5 for index in indexes):
        raise MigrationConflictError(
            f"{table} has malformed index metadata"
        )
    for index in indexes:
        if index[2] and index[3] != "pk":
            raise MigrationConflictError(
                f"{table} has an unapproved unique index: {index[1]}"
            )
        if index[3] == "pk":
            name = index[1].replace('"', '""')
            pk_columns = _metadata_rows(
                conn, f'PRAGMA main.index_xinfo("{name}")', table
            )
            if any(len(item) < 6 for item in pk_columns):
                raise MigrationConflictError(
                    f"{table} primary-key metadata is malformed"
                )
            actual_pk = tuple(
                (item[2], item[3])
                for item in pk_columns if item[5] == 1
            )
            expected_pk = tuple(
                (column, 0) for column in primary_key_columns
            )
            if actual_pk != expected_pk:
                raise MigrationConflictError(
                    f"{table} primary-key index is incompatible"
                )
    foreign_keys = _metadata_rows(
        conn, f'PRAGMA main.foreign_key_list("{escaped}")', table
    )
    if any(len(item) < 8 for item in foreign_keys):
        raise MigrationConflictError(
            f"{table} has malformed foreign-key metadata"
        )
    actual_fks = tuple(sorted(
        (
            item[2], item[3], item[4], item[5].upper(),
            item[6].upper(), item[7].upper(),
        )
        for item in foreign_keys
    ))
    if actual_fks != tuple(sorted(expected_fks)):
        raise MigrationConflictError(
            f"{table} foreign keys do not match the approved contract"
        )


def _ensure_simple_table(conn, table, ddl, columns, expected_fks=()):
    object_type = _object_type(conn, table)
    if object_type is None:
        conn.execute(ddl)
    elif object_type != "table":
        raise MigrationConflictError(
            f"{table} exists as {object_type}, expected a table"
        )
    else:
        _validate_table_definition(conn, table, ddl)
    _validate_column_contract(conn, table, columns)
    _validate_table_constraints(conn, table, expected_fks)


def _apply_events(conn):
    _ensure_learner_events(conn)


def _apply_policy(conn):
    _ensure_simple_table(
        conn, "mastery_policy", MASTERY_POLICY_DDL,
        MASTERY_POLICY_COLUMNS,
    )
    _validate_table_objects(conn, "mastery_policy", {})


def _apply_decisions(conn):
    _ensure_simple_table(
        conn,
        "mastery_decision",
        MASTERY_DECISION_DDL,
        MASTERY_DECISION_COLUMNS,
        expected_fks=((
            "mastery_policy", "policy_version", "version",
            "NO ACTION", "NO ACTION", "NONE",
        ),),
    )
    for name, sql in MASTERY_DECISION_INDEX_SQL.items():
        _ensure_index(conn, "mastery_decision", name, sql)
    _validate_table_objects(
        conn, "mastery_decision", MASTERY_DECISION_INDEX_SQL
    )


def _ensure_store_core_table(conn, table, ddl, columns, additive_columns=()):
    object_type = _object_type(conn, table)
    if object_type is None:
        conn.execute(ddl)
    elif object_type != "table":
        raise MigrationConflictError(
            f"{table} exists as {object_type}, expected a table"
        )

    known = {row[1]: row for row in _columns(conn, table)}
    expected_names = {column[0] for column in columns}
    unexpected = set(known) - expected_names
    if unexpected:
        raise MigrationConflictError(
            f"{table} has unrecognized columns: {', '.join(sorted(unexpected))}"
        )

    additive_names = set(additive_columns)
    for name, declared, not_null, default, pk in columns:
        if name not in known:
            if name not in additive_names:
                raise MigrationConflictError(
                    f"{table} is missing required baseline column {name}"
                )
            conn.execute(
                f'ALTER TABLE "{table}" ADD COLUMN "{name}" {declared}'
            )
            known = {row[1]: row for row in _columns(conn, table)}

    for name, declared, not_null, default, pk in columns:
        row = known[name]
        actual = (
            row[1], (row[2] or "").upper(), row[3], row[4], row[5], row[6],
        )
        expected = (name, declared, not_null, default, pk, 0)
        if actual != expected:
            raise MigrationConflictError(
                f"{table}.{name} conflicts with the approved LearnerStore "
                "column contract"
            )
    _validate_column_contract(conn, table, columns)


def _reconcile_attempt_question_ids(conn):
    """Resolve nullable attempt.question_id from explicit evidence JSON only.

    Existing populated question IDs are preserved. Matching evidence values
    are accepted. Conflicting values cause a migration failure rather than
    silently choosing or rewriting historical evidence.
    """
    if _object_type(conn, "attempt") != "table":
        raise MigrationConflictError(
            "no matching attempt table"
        )
    rows = conn.execute(
        "SELECT attempt_id, evidence_json, question_id FROM attempt "
        "ORDER BY attempt_id"
    ).fetchall()
    for attempt_id, evidence_json, existing_question_id in rows:
        candidates = set()
        if isinstance(evidence_json, str) and evidence_json.strip():
            try:
                evidence = json.loads(evidence_json)
            except (TypeError, json.JSONDecodeError):
                evidence = None
            if isinstance(evidence, dict):
                for candidate in (
                    evidence.get("question_id"),
                    (
                        evidence.get("_methodmarker", {}).get("question_id")
                        if isinstance(evidence.get("_methodmarker"), dict)
                        else None
                    ),
                    (
                        evidence.get("raw", {}).get("question_id")
                        if isinstance(evidence.get("raw"), dict)
                        else None
                    ),
                ):
                    if isinstance(candidate, str) and candidate.strip():
                        candidates.add(candidate.strip())

        if len(candidates) > 1:
            raise MigrationConflictError(
                f"Attempt {attempt_id} has conflicting evidence_json "
                "question_id values"
            )
        candidate = next(iter(candidates), None)
        if candidate is None:
            continue
        if (
            isinstance(existing_question_id, str)
            and existing_question_id.strip()
            and existing_question_id.strip() != candidate
        ):
            raise MigrationConflictError(
                f"Attempt {attempt_id} has conflicting question_id and "
                "evidence_json question identity"
            )
        if not isinstance(existing_question_id, str) or not existing_question_id.strip():
            conn.execute(
                "UPDATE attempt SET question_id = ? WHERE attempt_id = ?",
                (candidate, attempt_id),
            )


def _apply_store_core(conn):
    _ensure_store_core_table(
        conn,
        "learner",
        LEARNER_STORE_LEARNER_DDL,
        LEARNER_STORE_LEARNER_COLUMNS,
    )
    _ensure_store_core_table(
        conn,
        "session",
        LEARNER_STORE_SESSION_DDL,
        LEARNER_STORE_SESSION_COLUMNS,
    )
    _ensure_store_core_table(
        conn,
        "attempt",
        LEARNER_STORE_ATTEMPT_DDL,
        LEARNER_STORE_ATTEMPT_COLUMNS,
        additive_columns=("evidence_json", "question_id"),
    )
    _ensure_store_core_table(
        conn,
        "mastery",
        LEARNER_STORE_MASTERY_DDL,
        LEARNER_STORE_MASTERY_COLUMNS,
    )
    _reconcile_attempt_question_ids(conn)
    for name, sql in LEARNER_STORE_ATTEMPT_INDEX_SQL.items():
        _ensure_index(conn, "attempt", name, sql)
    for name, sql in LEARNER_STORE_MASTERY_INDEX_SQL.items():
        _ensure_index(conn, "mastery", name, sql)
    _validate_table_objects(
        conn,
        "attempt",
        LEARNER_STORE_ATTEMPT_INDEX_SQL,
        ignored_trigger_prefixes=("cohort_gen_",),
    )
    _validate_table_objects(
        conn, "mastery", LEARNER_STORE_MASTERY_INDEX_SQL
    )


def _apply_fresh_install_provenance(conn):
    """Record that this registry was created from an empty user database."""
    conn.execute(INSTALLATION_PROVENANCE_DDL)
    conn.execute(
        "INSERT INTO installation_provenance "
        "(event_id, event_kind, recorded_at) VALUES (?, ?, ?)",
        (FRESH_INSTALL_EVENT_ID, "fresh_database", _utc_now()),
    )


TUTOR_EVIDENCE_MIGRATION_ID = "source.004.tutor_evidence.v1"

TUTOR_EVIDENCE_TABLES = (
    ("tutor_discovery", """CREATE TABLE tutor_discovery (
    discovery_id        TEXT PRIMARY KEY,
    pattern_description TEXT NOT NULL,
    example_lines       TEXT NOT NULL,
    first_seen_at       TEXT NOT NULL,
    last_seen_at        TEXT NOT NULL,
    times_seen          INTEGER NOT NULL DEFAULT 1,
    learners_affected   TEXT NOT NULL,
    confidence          REAL NOT NULL DEFAULT 0.1,
    skill_id            TEXT,
    question_id         TEXT,
    expected_answer     TEXT,
    session_id          TEXT,
    llm_explanation     TEXT,
    promoted_to_rule    INTEGER NOT NULL DEFAULT 0,
    teacher_notes       TEXT,
    status              TEXT NOT NULL DEFAULT 'open',
    evidence_signals    TEXT NOT NULL DEFAULT '{}',
    tutor_verdict       TEXT NOT NULL DEFAULT '{}'
)""", {
        "idx_discovery_pattern": """CREATE INDEX idx_discovery_pattern
    ON tutor_discovery(skill_id, pattern_description)""",
        "idx_discovery_status": """CREATE INDEX idx_discovery_status
    ON tutor_discovery(status, times_seen DESC)""",
    }),
    ("intervention", """CREATE TABLE intervention (
    intervention_id      TEXT PRIMARY KEY,
    learner_id           TEXT NOT NULL,
    discovery_id         TEXT,
    skill_id             TEXT NOT NULL,
    question_id          TEXT,
    action_type          TEXT NOT NULL,
    action_desc          TEXT NOT NULL,
    applied_at           TEXT NOT NULL,
    session_id           TEXT,
    context              TEXT NOT NULL DEFAULT '{}'
)""", {
        "idx_intervention_learner_skill": """CREATE INDEX idx_intervention_learner_skill
    ON intervention (learner_id, skill_id, applied_at DESC)""",
    }),
    ("outcome", """CREATE TABLE outcome (
    outcome_id           TEXT PRIMARY KEY,
    intervention_id      TEXT NOT NULL,
    learner_id           TEXT NOT NULL,
    measured_at          TEXT NOT NULL,
    measurement_kind     TEXT NOT NULL,
    result               TEXT NOT NULL,
    days_since           INTEGER,
    evidence             TEXT NOT NULL DEFAULT '{}'
)""", {
        "idx_outcome_intervention": """CREATE INDEX idx_outcome_intervention
    ON outcome (intervention_id)""",
    }),
)


def _verify_tutor_evidence(conn):
    for table, ddl, indexes in TUTOR_EVIDENCE_TABLES:
        _validate_table_definition(conn, table, ddl)
        for name, sql in indexes.items():
            if not _validate_index(conn, table, name, sql):
                raise MigrationConflictError(f"Missing tutor evidence index {name}")
        _validate_table_objects(conn, table, indexes)


def _apply_tutor_evidence(conn):
    for table, ddl, indexes in TUTOR_EVIDENCE_TABLES:
        if _object_type(conn, table) is None:
            conn.execute(ddl)
        else:
            _validate_table_definition(conn, table, ddl)
        for name, sql in indexes.items():
            _ensure_index(conn, table, name, sql)
    _verify_tutor_evidence(conn)


MIGRATIONS = (
    MigrationDefinition(
        TUTOR_EVIDENCE_MIGRATION_ID,
        (LEARNER_STORE_CORE_MIGRATION_ID,),
        tuple(sql for _, ddl, indexes in TUTOR_EVIDENCE_TABLES
              for sql in (ddl, *indexes.values())),
        "tutor-evidence-tables-v1",
        _apply_tutor_evidence,
    ),
    MigrationDefinition(
        LEARNER_STORE_CORE_MIGRATION_ID,
        ("registry.v1",),
        (
            LEARNER_STORE_LEARNER_DDL,
            LEARNER_STORE_SESSION_DDL,
            LEARNER_STORE_ATTEMPT_DDL,
            LEARNER_STORE_MASTERY_DDL,
            *LEARNER_STORE_ATTEMPT_INDEX_SQL.values(),
            *LEARNER_STORE_MASTERY_INDEX_SQL.values(),
        ),
        "learner-store-core-v1",
        _apply_store_core,
    ),
    MigrationDefinition(
        "source.001.learner_events.v2",
        ("registry.v1",),
        (LEARNER_EVENTS_DDL, *LEARNER_EVENT_INDEX_SQL.values()),
        "additive-column-reconciliation-v1",
        _apply_events,
    ),
    MigrationDefinition(
        "source.002.mastery_policy.v1",
        ("registry.v1",),
        (MASTERY_POLICY_DDL,),
        "exact-table-contract-v1",
        _apply_policy,
    ),
    MigrationDefinition(
        "source.003.mastery_decision.v1",
        ("source.002.mastery_policy.v1",),
        (MASTERY_DECISION_DDL, *MASTERY_DECISION_INDEX_SQL.values()),
        "exact-table-contract-v1",
        _apply_decisions,
    ),
    MigrationDefinition(
        FRESH_INSTALL_PROVENANCE_MIGRATION_ID,
        ("registry.v1",),
        (INSTALLATION_PROVENANCE_DDL,),
        "empty-database-provenance-v1",
        _apply_fresh_install_provenance,
    ),
)


def _bootstrap_manifest():
    return MigrationDefinition(
        REGISTRY_BOOTSTRAP_ID,
        (),
        (REGISTRY_DDL, REGISTRY_LEGACY_INDEX_SQL),
        "registry-schema-v1",
        lambda conn: None,
    )


def _registry_rows(conn):
    if _object_type(conn, REGISTRY_TABLE) != "table":
        raise MigrationConflictError(
            "schema_migrations is missing or is not a table"
        )
    _ensure_registry_shape(conn)
    return {
        row["migration_id"]: dict(row)
        for row in conn.execute(
            "SELECT migration_id, checksum, dependencies_json, applied_at, "
            "record_kind, source_registry, source_migration_id "
            "FROM schema_migrations"
        ).fetchall()
    }


def _assert_registry_record(
    conn,
    migration_id,
    *,
    checksum,
    dependencies_json,
    applied_at,
    record_kind,
    source_registry=None,
    source_migration_id=None,
):
    rows = conn.execute(
        "SELECT migration_id, checksum, dependencies_json, applied_at, "
        "record_kind, source_registry, source_migration_id "
        "FROM schema_migrations WHERE migration_id = ?",
        (migration_id,),
    ).fetchall()
    if len(rows) != 1:
        raise MigrationConflictError(
            f"Expected exactly one registry record for {migration_id}; "
            f"found {len(rows)}"
        )
    row = rows[0]
    expected = (
        migration_id, checksum, dependencies_json, applied_at, record_kind,
        source_registry, source_migration_id,
    )
    if (
        not isinstance(row[3], str)
        or not row[3]
        or tuple(row) != expected
    ):
        raise MigrationConflictError(
            f"Registry record for {migration_id} was altered or is malformed"
        )
    return row


def _insert_registry_record(
    conn,
    migration_id,
    *,
    checksum,
    dependencies_json,
    applied_at,
    record_kind="applied",
    source_registry=None,
    source_migration_id=None,
):
    cursor = conn.execute(
        "INSERT INTO schema_migrations "
        "(migration_id, checksum, dependencies_json, applied_at, record_kind, "
        "source_registry, source_migration_id) "
        "VALUES (?, ?, ?, ?, ?, ?, ?)",
        (
            migration_id, checksum, dependencies_json, applied_at,
            record_kind, source_registry, source_migration_id,
        ),
    )
    if cursor.rowcount != 1:
        raise MigrationConflictError(
            f"Registry insert for {migration_id} affected "
            f"{cursor.rowcount} rows"
        )
    _assert_registry_record(
        conn,
        migration_id,
        checksum=checksum,
        dependencies_json=dependencies_json,
        applied_at=applied_at,
        record_kind=record_kind,
        source_registry=source_registry,
        source_migration_id=source_migration_id,
    )


def _ensure_registry_shape(conn):
    if _canonical_sql(_table_definition(conn, REGISTRY_TABLE)) != _canonical_sql(
        REGISTRY_DDL
    ):
        raise MigrationConflictError(
            "schema_migrations has an incompatible definition"
        )
    _validate_column_contract(conn, REGISTRY_TABLE, REGISTRY_COLUMNS)
    _validate_table_objects(
        conn,
        REGISTRY_TABLE,
        {"schema_migrations_legacy_source": REGISTRY_LEGACY_INDEX_SQL},
        unique_indexes=("schema_migrations_legacy_source",),
    )


def _create_or_validate_registry(conn):
    existing_type = _object_type(conn, REGISTRY_TABLE)
    bootstrap = _bootstrap_manifest()
    checksum = _migration_checksum(bootstrap)
    if existing_type is None:
        conn.execute(REGISTRY_DDL)
        conn.execute(REGISTRY_LEGACY_INDEX_SQL)
        _ensure_registry_shape(conn)
        _insert_registry_record(
            conn,
            REGISTRY_BOOTSTRAP_ID,
            checksum=checksum,
            dependencies_json="[]",
            applied_at=_utc_now(),
        )
        return
    rows = _registry_rows(conn)
    record = rows.get(REGISTRY_BOOTSTRAP_ID)
    if (
        not record
        or record["record_kind"] != "applied"
        or record["checksum"] != checksum
        or record["dependencies_json"] != "[]"
    ):
        raise MigrationConflictError(
            "schema_migrations bootstrap identity/checksum is missing or conflicts"
        )


def _import_legacy_cohort_history(conn):
    if _object_type(conn, COHORT_HISTORY_SOURCE) is None:
        return 0, ()
    if _object_type(conn, COHORT_HISTORY_SOURCE) != "table":
        raise MigrationConflictError(
            "cohort_schema_migration exists but is not a table"
        )
    columns = _columns(conn, COHORT_HISTORY_SOURCE)
    actual = tuple(
        (row[1], (row[2] or "").upper(), row[3], row[4], row[5])
        for row in columns
    )
    expected = (
        ("version", "TEXT", 0, None, 1),
        ("applied_at", "TEXT", 1, None, 0),
    )
    if actual != expected:
        raise MigrationConflictError(
            "cohort_schema_migration has an incompatible historical schema"
        )
    imported = 0
    expected_records = []
    for version, applied_at in conn.execute(
        "SELECT version, applied_at FROM cohort_schema_migration "
        "ORDER BY version"
    ).fetchall():
        if not isinstance(version, str) or not version:
            raise MigrationConflictError(
                "cohort_schema_migration contains an invalid version"
            )
        migration_id = f"legacy:{COHORT_HISTORY_SOURCE}:{version}"
        existing = conn.execute(
            "SELECT checksum, dependencies_json, applied_at, record_kind, "
            "source_registry, source_migration_id FROM schema_migrations "
            "WHERE migration_id = ?",
            (migration_id,),
        ).fetchone()
        expected_record = (
            None, None, applied_at, "legacy_unverified",
            COHORT_HISTORY_SOURCE, version,
        )
        if existing:
            if tuple(existing) != expected_record:
                raise MigrationConflictError(
                    f"Legacy migration identity conflicts: {version}"
                )
            expected_records.append((migration_id, version, applied_at))
            continue
        _insert_registry_record(
            conn,
            migration_id,
            checksum=None,
            dependencies_json=None,
            applied_at=applied_at,
            record_kind="legacy_unverified",
            source_registry=COHORT_HISTORY_SOURCE,
            source_migration_id=version,
        )
        expected_records.append((migration_id, version, applied_at))
        imported += 1
    return imported, tuple(expected_records)


def _pre_migration_snapshot(conn):
    schema = conn.execute(
        "SELECT type, name, tbl_name, sql FROM main.sqlite_schema "
        "WHERE name NOT LIKE 'sqlite_%' ORDER BY type, name"
    ).fetchall()
    registry = ()
    if _object_type(conn, REGISTRY_TABLE) == "table":
        registry = conn.execute(
            "SELECT migration_id, checksum, dependencies_json, applied_at, "
            "record_kind, source_registry, source_migration_id "
            "FROM schema_migrations ORDER BY migration_id"
        ).fetchall()
    foreign_keys = conn.execute("PRAGMA foreign_key_check").fetchall()
    payload = {
        "schema": [tuple(row) for row in schema],
        "registry": [tuple(row) for row in registry],
        "foreign_keys": [tuple(row) for row in foreign_keys],
    }
    return hashlib.sha256(json.dumps(
        payload, sort_keys=True, separators=(",", ":"), default=str
    ).encode("utf-8")).hexdigest()


def _user_schema_exists(conn):
    return conn.execute(
        "SELECT 1 FROM main.sqlite_schema "
        "WHERE type IN ('table', 'view') AND name NOT LIKE 'sqlite_%' "
        "LIMIT 1"
    ).fetchone() is not None


def _path_has_reparse_component(path):
    """Detect symlink/junction components without resolving through them."""
    reparse_attribute = getattr(stat, "FILE_ATTRIBUTE_REPARSE_POINT", 0x400)
    current = Path(path.anchor)
    for part in path.parts[1:]:
        current = current / part
        try:
            info = os.lstat(current)
        except FileNotFoundError:
            continue
        except OSError as exc:
            raise MigrationConflictError(
                f"Cannot validate new database path component {current}: {exc}"
            ) from exc
        if stat.S_ISLNK(info.st_mode) or (
            getattr(info, "st_file_attributes", 0) & reparse_attribute
        ):
            return True
    return False


def _verify_created_database_file(path, file_descriptor):
    """Ensure SQLite still addresses the regular file created with O_EXCL."""
    try:
        opened = os.fstat(file_descriptor)
        named = os.stat(path, follow_symlinks=False)
    except OSError as exc:
        raise MigrationOutcomeUnknownError(
            f"Cannot verify the exclusively created database file: {exc}"
        ) from exc
    if (
        not stat.S_ISREG(opened.st_mode)
        or not stat.S_ISREG(named.st_mode)
        or stat.S_ISLNK(named.st_mode)
        or (opened.st_dev, opened.st_ino) != (named.st_dev, named.st_ino)
        or getattr(named, "st_nlink", 1) != 1
        or _path_has_reparse_component(Path(path).parent)
    ):
        raise MigrationConflictError(
            "New database path no longer identifies the exclusively created "
            "regular file; refusing initialization"
        )


def _selected_migrations(fresh_install, install_mastery):
    # Existing mastery objects are not authorization. Only a fresh install or
    # the explicit option may select either mastery migration; partial legacy
    # schemas remain untouched unless the caller opts in.
    include_mastery = fresh_install or install_mastery
    selected_ids = {
        "source.001.learner_events.v2",
        LEARNER_STORE_CORE_MIGRATION_ID,
        TUTOR_EVIDENCE_MIGRATION_ID,
    }
    if include_mastery:
        selected_ids.update({
            "source.002.mastery_policy.v1",
            "source.003.mastery_decision.v1",
        })
    if fresh_install:
        selected_ids.add(FRESH_INSTALL_PROVENANCE_MIGRATION_ID)
    all_migrations = (_bootstrap_manifest(), *MIGRATIONS)
    return tuple(
        migration for migration in order_migrations(all_migrations)
        if migration.migration_id in selected_ids
    )


def _verify_applied_schema(conn, migration_id):
    if migration_id == TUTOR_EVIDENCE_MIGRATION_ID:
        _verify_tutor_evidence(conn)
    elif migration_id == LEARNER_STORE_CORE_MIGRATION_ID:
        _reconcile_attempt_question_ids(conn)
        for table, ddl, columns in (
            ("learner", LEARNER_STORE_LEARNER_DDL, LEARNER_STORE_LEARNER_COLUMNS),
            ("session", LEARNER_STORE_SESSION_DDL, LEARNER_STORE_SESSION_COLUMNS),
            ("attempt", LEARNER_STORE_ATTEMPT_DDL, LEARNER_STORE_ATTEMPT_COLUMNS),
            ("mastery", LEARNER_STORE_MASTERY_DDL, LEARNER_STORE_MASTERY_COLUMNS),
        ):
            if not _validate_table(conn, table, columns):
                raise MigrationConflictError(
                    f"Applied LearnerStore migration has no matching {table} table"
                )
            _validate_column_contract(conn, table, columns)
            _validate_table_constraints(conn, table, ())
        for name, sql in LEARNER_STORE_ATTEMPT_INDEX_SQL.items():
            if not _validate_index(conn, "attempt", name, sql):
                raise MigrationConflictError(
                    f"Applied LearnerStore migration is missing {name}"
                )
        for name, sql in LEARNER_STORE_MASTERY_INDEX_SQL.items():
            if not _validate_index(conn, "mastery", name, sql):
                raise MigrationConflictError(
                    f"Applied LearnerStore migration is missing {name}"
                )
        _validate_table_objects(
            conn,
            "attempt",
            LEARNER_STORE_ATTEMPT_INDEX_SQL,
            ignored_trigger_prefixes=("cohort_gen_",),
        )
        _validate_table_objects(
            conn, "mastery", LEARNER_STORE_MASTERY_INDEX_SQL
        )
    elif migration_id == "source.001.learner_events.v2":
        if not _validate_table(
            conn, "learner_events", LEARNER_EVENT_COLUMNS
        ):
            raise MigrationConflictError(
                "Applied learner_events migration has no matching table"
            )
        _validate_table_constraints(conn, "learner_events", ())
        for name, sql in LEARNER_EVENT_INDEX_SQL.items():
            if not _validate_index(conn, "learner_events", name, sql):
                raise MigrationConflictError(
                    f"Applied learner_events migration is missing {name}"
                )
        _validate_table_objects(
            conn,
            "learner_events",
            LEARNER_EVENT_INDEX_SQL,
            ignored_trigger_prefixes=("cohort_gen_",),
        )
    elif migration_id == "source.002.mastery_policy.v1":
        if not _validate_table(
            conn, "mastery_policy", MASTERY_POLICY_COLUMNS
        ):
            raise MigrationConflictError(
                "Applied mastery_policy migration has no matching table"
            )
        _validate_table_definition(conn, "mastery_policy", MASTERY_POLICY_DDL)
        _validate_table_objects(conn, "mastery_policy", {})
    elif migration_id == "source.003.mastery_decision.v1":
        if not _validate_table(
            conn, "mastery_decision", MASTERY_DECISION_COLUMNS,
            expected_fks=((
                "mastery_policy", "policy_version", "version",
                "NO ACTION", "NO ACTION", "NONE",
            ),),
        ):
            raise MigrationConflictError(
                "Applied mastery_decision migration has no matching table"
            )
        _validate_table_definition(
            conn, "mastery_decision", MASTERY_DECISION_DDL
        )
        for name, sql in MASTERY_DECISION_INDEX_SQL.items():
            if not _validate_index(conn, "mastery_decision", name, sql):
                raise MigrationConflictError(
                    f"Applied mastery_decision migration is missing {name}"
                )
        # Cohort provisioning owns these triggers. Accept only exact canonical
        # definitions; a prefix alone is not proof of ownership.
        from .cohort_nodes import SOURCE_GENERATION_TRIGGER_CONTRACT

        present = {
            row[0] for row in conn.execute(
                "SELECT name FROM main.sqlite_schema WHERE type='trigger' "
                "AND tbl_name='mastery_decision'"
            )
        }
        expected = {
            name: sql for name, (table, sql) in SOURCE_GENERATION_TRIGGER_CONTRACT.items()
            if table == "mastery_decision" and name in present
        }
        _validate_table_objects(
            conn, "mastery_decision", MASTERY_DECISION_INDEX_SQL,
            expected_triggers=expected,
        )
    elif migration_id == FRESH_INSTALL_PROVENANCE_MIGRATION_ID:
        if not _validate_table(
            conn, "installation_provenance", INSTALLATION_PROVENANCE_COLUMNS
        ):
            raise MigrationConflictError(
                "Applied fresh-install provenance migration has no matching table"
            )
        _validate_table_definition(
            conn, "installation_provenance", INSTALLATION_PROVENANCE_DDL
        )
        _validate_table_objects(conn, "installation_provenance", {})
        rows = conn.execute(
            "SELECT event_id, event_kind, recorded_at "
            "FROM installation_provenance ORDER BY event_id"
        ).fetchall()
        expected_kinds = {
            FRESH_INSTALL_EVENT_ID: "fresh_database",
            COHORT_INITIALIZATION_EVENT_ID: "cohort_initialization_started",
        }
        if not rows or len(rows) > len(expected_kinds):
            raise MigrationConflictError(
                "installation_provenance has missing or unexpected event rows"
            )
        observed = {}
        for event_id, event_kind, recorded_at in rows:
            if (
                event_id not in expected_kinds
                or event_kind != expected_kinds[event_id]
                or not isinstance(recorded_at, str)
                or not recorded_at
                or event_id in observed
            ):
                raise MigrationConflictError(
                    "installation_provenance contains a malformed event"
                )
            observed[event_id] = (event_kind, recorded_at)
        if FRESH_INSTALL_EVENT_ID not in observed:
            raise MigrationConflictError(
                "installation_provenance is missing its fresh-database record"
            )


def _validate_known_applied_migrations(conn, known_migrations):
    rows = _registry_rows(conn)
    expected_by_id = {
        migration.migration_id: migration
        for migration in known_migrations
    }
    known_ids = set(expected_by_id)
    if REGISTRY_BOOTSTRAP_ID not in rows:
        raise MigrationConflictError(
            "schema_migrations is missing its applied bootstrap record"
        )
    for migration_id, record in rows.items():
        if record["record_kind"] == "legacy_unverified":
            if migration_id in expected_by_id:
                raise MigrationConflictError(
                    f"Known migration ID is marked legacy-unverified: "
                    f"{migration_id}"
                )
            source_registry = record.get("source_registry")
            source_migration_id = record.get("source_migration_id")
            if (
                record.get("checksum") is not None
                or record.get("dependencies_json") is not None
                or not isinstance(record.get("applied_at"), str)
                or not record["applied_at"]
                or not isinstance(source_registry, str)
                or not source_registry
                or not isinstance(source_migration_id, str)
                or not source_migration_id
                or migration_id
                != f"legacy:{source_registry}:{source_migration_id}"
            ):
                raise MigrationConflictError(
                    f"Malformed or conflicting legacy migration record: "
                    f"{migration_id}"
                )
            if source_registry != COHORT_HISTORY_SOURCE:
                raise MigrationConflictError(
                    f"Unrecognized legacy migration source: "
                    f"{source_registry}"
                )
            continue
        if record["record_kind"] != "applied":
            raise MigrationConflictError(
                f"Invalid migration record status: {migration_id}"
            )
        migration = expected_by_id.get(migration_id)
        if migration is None:
            raise MigrationConflictError(
                f"Unknown applied migration ID: {migration_id}"
            )
        expected_dependencies = json.dumps(
            list(migration.dependencies), separators=(",", ":")
        )
        if (
            record["checksum"] != _migration_checksum(migration)
            or record["dependencies_json"] != expected_dependencies
            or not isinstance(record["applied_at"], str)
            or not record["applied_at"]
            or record["source_registry"] is not None
            or record["source_migration_id"] is not None
        ):
            raise MigrationConflictError(
                f"Applied migration checksum/dependency conflicts: "
                f"{migration_id}"
            )
        missing_dependencies = set(migration.dependencies) - set(rows)
        if missing_dependencies:
            raise MigrationDependencyError(
                f"Applied migration {migration_id} has missing dependency "
                f"records: {sorted(missing_dependencies)}"
            )
        for dependency in migration.dependencies:
            if rows[dependency]["record_kind"] != "applied":
                raise MigrationDependencyError(
                    f"Applied migration {migration_id} depends on "
                    f"unverified migration {dependency}"
                )
        if migration_id != REGISTRY_BOOTSTRAP_ID:
            _verify_applied_schema(conn, migration_id)
    return rows


def inspect_cohort_migration_history(conn):
    """Read and validate central cohort provenance without changing the DB.

    ``None`` means the central registry is absent. An empty tuple means the
    registry exists, is structurally and semantically valid, and contains no
    cohort-related migration history. Any unreadable or conflicting registry
    raises MigrationError so callers cannot mistake uncertainty for no history.
    """
    try:
        registry_objects = conn.execute(
            "SELECT type, name FROM main.sqlite_schema "
            "WHERE lower(name) = lower(?)", (REGISTRY_TABLE,)
        ).fetchall()
    except sqlite3.Error as exc:
        raise MigrationConflictError(
            f"schema_migrations could not be inspected: {exc}"
        ) from exc
    if not registry_objects:
        return None
    if (
        len(registry_objects) != 1
        or registry_objects[0][0] != "table"
        or registry_objects[0][1] != REGISTRY_TABLE
    ):
        raise MigrationConflictError(
            "schema_migrations has an unexpected object type or identifier"
        )

    previous_row_factory = conn.row_factory
    try:
        # The migration verifier consumes rows by column name. Callers of this
        # read-only provenance check may pass an ordinary sqlite connection,
        # so set the cursor row shape temporarily and restore it afterwards.
        conn.row_factory = sqlite3.Row
        rows = _validate_known_applied_migrations(
            conn, order_migrations((_bootstrap_manifest(), *MIGRATIONS))
        )
    except sqlite3.Error as exc:
        raise MigrationConflictError(
            f"schema_migrations could not be inspected: {exc}"
        ) from exc
    finally:
        conn.row_factory = previous_row_factory

    cohort_records = []
    for migration_id, record in rows.items():
        if not isinstance(migration_id, str) or not migration_id:
            raise MigrationConflictError(
                "schema_migrations contains an invalid migration identity"
            )
        applied_at = record.get("applied_at")
        if not isinstance(applied_at, str) or not applied_at:
            raise MigrationConflictError(
                f"schema_migrations has an invalid timestamp for {migration_id}"
            )

        if record["record_kind"] == "legacy_unverified":
            source_registry = record.get("source_registry")
            source_migration_id = record.get("source_migration_id")
            if (
                record.get("checksum") is not None
                or record.get("dependencies_json") is not None
                or not isinstance(source_registry, str)
                or not source_registry
                or not isinstance(source_migration_id, str)
                or not source_migration_id
                or migration_id
                != f"legacy:{source_registry}:{source_migration_id}"
            ):
                raise MigrationConflictError(
                    f"Malformed legacy migration record: {migration_id}"
                )
            identity = " ".join(
                (migration_id, source_registry, source_migration_id)
            ).casefold()
            if "cohort" in identity:
                cohort_records.append((source_registry, source_migration_id))
        elif "cohort" in migration_id.casefold():
            # Unknown applied IDs are rejected above; keep this guard so a
            # future known cohort migration also blocks legacy bootstrap.
            cohort_records.append(("applied", migration_id))

    if FRESH_INSTALL_PROVENANCE_MIGRATION_ID in rows:
        provenance_rows = conn.execute(
            "SELECT event_id FROM installation_provenance"
        ).fetchall()
        if any(
            row[0] == COHORT_INITIALIZATION_EVENT_ID
            for row in provenance_rows
        ):
            cohort_records.append((
                "installation_provenance",
                COHORT_INITIALIZATION_EVENT_ID,
            ))

    return tuple(cohort_records)


def inspect_fresh_install_provenance(conn):
    """Return validated fresh-install events without changing the database.

    ``None`` means no trustworthy fresh-install record is available. A
    malformed registry or provenance object raises ``MigrationError`` and
    therefore cannot be mistaken for a fresh database.
    """
    history = inspect_cohort_migration_history(conn)
    registry_exists = _object_type(conn, REGISTRY_TABLE) is not None
    provenance_exists = (
        conn.execute(
            "SELECT 1 FROM main.sqlite_schema "
            "WHERE lower(name) = lower(?) LIMIT 1",
            ("installation_provenance",),
        ).fetchone() is not None
    )
    if not registry_exists:
        if provenance_exists:
            raise MigrationConflictError(
                "installation_provenance exists without a validated central registry"
            )
        return None

    previous_row_factory = conn.row_factory
    try:
        conn.row_factory = sqlite3.Row
        rows = _validate_known_applied_migrations(
            conn, order_migrations((_bootstrap_manifest(), *MIGRATIONS))
        )
        if FRESH_INSTALL_PROVENANCE_MIGRATION_ID not in rows:
            if provenance_exists:
                raise MigrationConflictError(
                    "installation_provenance exists without its applied migration"
                )
            return None
        _verify_applied_schema(
            conn, FRESH_INSTALL_PROVENANCE_MIGRATION_ID
        )
        events = {
            row["event_id"]: {
                "event_kind": row["event_kind"],
                "recorded_at": row["recorded_at"],
            }
            for row in conn.execute(
                "SELECT event_id, event_kind, recorded_at "
                "FROM installation_provenance"
            ).fetchall()
        }
        # The registry validator above checks each event's exact identity and
        # shape. Its second use here returns the status needed by cohort setup.
        if history and not events.get(COHORT_INITIALIZATION_EVENT_ID):
            raise MigrationConflictError(
                "Cohort history conflicts with installation provenance"
            )
        return events
    except sqlite3.Error as exc:
        raise MigrationConflictError(
            f"Fresh-install provenance could not be inspected: {exc}"
        ) from exc
    finally:
        conn.row_factory = previous_row_factory


def record_cohort_initialization_started(conn):
    """Consume fresh-install authorization within the caller's transaction."""
    if not conn.in_transaction:
        raise MigrationConflictError(
            "Cohort initialization provenance must be recorded in a transaction"
        )
    events = inspect_fresh_install_provenance(conn)
    if (
        not events
        or FRESH_INSTALL_EVENT_ID not in events
        or COHORT_INITIALIZATION_EVENT_ID in events
    ):
        raise MigrationConflictError(
            "No unused, validated fresh-install authorization is available"
        )
    history = inspect_cohort_migration_history(conn)
    if history:
        raise MigrationConflictError(
            "Existing cohort history prevents fresh cohort initialization"
        )
    cursor = conn.execute(
        "INSERT INTO installation_provenance "
        "(event_id, event_kind, recorded_at) VALUES (?, ?, ?)",
        (
            COHORT_INITIALIZATION_EVENT_ID,
            "cohort_initialization_started",
            _utc_now(),
        ),
    )
    if cursor.rowcount != 1:
        raise MigrationConflictError(
            "Cohort initialization provenance was not recorded exactly once"
        )
    _verify_applied_schema(conn, FRESH_INSTALL_PROVENANCE_MIGRATION_ID)


def _verify_legacy_registry_records(conn, expected_legacy_records):
    for migration_id, source_version, applied_at in expected_legacy_records:
        _assert_registry_record(
            conn,
            migration_id,
            checksum=None,
            dependencies_json=None,
            applied_at=applied_at,
            record_kind="legacy_unverified",
            source_registry=COHORT_HISTORY_SOURCE,
            source_migration_id=source_version,
        )


def _verify_expected_records(
    conn, known_migrations, required_ids, expected_legacy_records
):
    rows = _validate_known_applied_migrations(conn, known_migrations)
    _verify_legacy_registry_records(conn, expected_legacy_records)
    missing = set(required_ids) - set(rows)
    if missing:
        return False
    for migration_id in required_ids:
        if rows[migration_id]["record_kind"] != "applied":
            return False
    return True


def _reconcile_commit(
    path,
    known_migrations,
    required_ids,
    expected_legacy_records,
    before_snapshot,
    cause,
):
    conn = None
    try:
        conn = sqlite3.connect(
            Path(path).resolve().as_uri() + "?mode=ro", uri=True,
            isolation_level=None,
        )
        conn.row_factory = sqlite3.Row
        try:
            verification_error = None
            try:
                if _verify_expected_records(
                    conn, known_migrations, required_ids,
                    expected_legacy_records,
                ):
                    return True
            except (MigrationError, sqlite3.DatabaseError) as exc:
                verification_error = exc
            current_snapshot = _pre_migration_snapshot(conn)
            if current_snapshot == before_snapshot:
                raise MigrationNotAppliedError(
                    "Migration commit did not persist; database matches the "
                    "pre-migration state"
                ) from cause
            detail = (
                f"; registry/schema validation error: {verification_error}"
                if verification_error else ""
            )
            raise MigrationOutcomeUnknownError(
                "Migration registry and schema do not match either the "
                f"complete committed state or the pre-migration state{detail}"
            ) from cause
        finally:
            conn.close()
    except MigrationNotAppliedError:
        raise
    except MigrationOutcomeUnknownError:
        raise
    except Exception as exc:
        raise MigrationOutcomeUnknownError(
            f"Could not reconcile migration commit outcome: {exc}"
        ) from cause


def _verify_persisted_state(
    path, known_migrations, required_ids, expected_legacy_records
):
    try:
        conn = sqlite3.connect(
            Path(path).resolve().as_uri() + "?mode=ro", uri=True,
            isolation_level=None,
        )
        conn.row_factory = sqlite3.Row
        try:
            if not _verify_expected_records(
                conn, known_migrations, required_ids,
                expected_legacy_records,
            ):
                raise MigrationOutcomeUnknownError(
                    "Committed migration registry records are missing or "
                    "not marked applied"
                )
            fk_errors = conn.execute("PRAGMA foreign_key_check").fetchall()
            if fk_errors:
                raise MigrationOutcomeUnknownError(
                    "Committed database has foreign-key violations "
                    f"({len(fk_errors)} row(s))"
                )
        finally:
            conn.close()
    except MigrationOutcomeUnknownError:
        raise
    except MigrationConflictError as exc:
        raise MigrationOutcomeUnknownError(
            f"Committed migration state failed validation: {exc}"
        ) from exc
    except (sqlite3.DatabaseError, OSError) as exc:
        raise MigrationOutcomeUnknownError(
            f"Unable to verify committed migration state: {exc}"
        ) from exc


def require_tutor_schema(database_path):
    """Require the central learner-events schema without modifying the DB."""
    path = Path(database_path).resolve()
    migration_command = (
        f'py scripts\\migrate_schema.py --database "{path}"'
    )
    if not path.is_file():
        raise MigrationError(
            "Tutor database schema is not initialized; run "
            f"{migration_command} before starting the tutor"
        )

    conn = None
    try:
        conn = sqlite3.connect(
            path.as_uri() + "?mode=ro", uri=True, isolation_level=None
        )
        conn.row_factory = sqlite3.Row
        known_migrations = order_migrations(
            (_bootstrap_manifest(), *MIGRATIONS)
        )
        rows = _validate_known_applied_migrations(conn, known_migrations)
        required_ids = (
            REGISTRY_BOOTSTRAP_ID,
            "source.001.learner_events.v2",
            LEARNER_STORE_CORE_MIGRATION_ID,
            TUTOR_EVIDENCE_MIGRATION_ID,
        )
        missing = [
            migration_id for migration_id in required_ids
            if migration_id not in rows
            or rows[migration_id]["record_kind"] != "applied"
        ]
        if missing:
            raise MigrationDependencyError(
                f"Required tutor migrations are missing: {missing}"
            )
        fk_errors = conn.execute("PRAGMA foreign_key_check").fetchall()
        if fk_errors:
            raise MigrationConflictError(
                "Tutor database has foreign-key violations "
                f"({len(fk_errors)} row(s))"
            )
        for table_name, required_columns in {
            "learner": {"learner_id", "created_at", "last_seen"},
            "session": {
                "session_id", "learner_id", "started_at", "ended_at", "skill_id",
            },
            "attempt": {
                "attempt_id", "session_id", "learner_id", "skill_id",
                "timestamp", "response", "diagnosis_rule_id",
                "misconception_id", "hint_level", "error_type",
                "evidence_json", "question_id",
            },
        }.items():
            escaped = table_name.replace('"', '""')
            table = conn.execute(
                "SELECT type FROM main.sqlite_schema "
                "WHERE lower(name) = lower(?)",
                (table_name,),
            ).fetchone()
            if table is None or table[0] != "table":
                raise MigrationConflictError(
                    f"Tutor database is missing core table {table_name}"
                )
            columns = {
                row[1] for row in conn.execute(
                    f'PRAGMA main.table_xinfo("{escaped}")'
                ).fetchall()
            }
            missing = required_columns - columns
            if missing:
                raise MigrationConflictError(
                    f"Tutor database {table_name} is missing required columns: "
                    f"{sorted(missing)}"
                )
    except MigrationError as exc:
        raise MigrationError(
            "Tutor database schema is not ready; run "
            f"{migration_command} before starting the tutor. Details: {exc}"
        ) from exc
    except (sqlite3.DatabaseError, OSError) as exc:
        raise MigrationError(
            "Tutor database schema is not ready; run "
            f"{migration_command} before starting the tutor. Details: {exc}"
        ) from exc
    finally:
        if conn is not None:
            conn.close()


def _apply_schema_migrations(
    database_path,
    *,
    install_mastery: bool,
    fresh_creation: bool,
    creation_file_descriptor=None,
    fault_injector: Callable[[str, sqlite3.Connection], None] | None = None,
):
    """Apply migrations; fresh status is supplied only by exclusive creation."""
    path = Path(database_path)
    if fresh_creation and creation_file_descriptor is None:
        raise MigrationConflictError(
            "Fresh migrations require an exclusively created database file"
        )
    conn = sqlite3.connect(str(path), isolation_level=None)
    conn.row_factory = sqlite3.Row
    try:
        conn.execute("PRAGMA foreign_keys = ON")
        foreign_keys_enabled = conn.execute(
            "PRAGMA foreign_keys"
        ).fetchone()[0]
        if foreign_keys_enabled != 1:
            raise MigrationError(
                "SQLite foreign-key enforcement could not be enabled"
            )
        if conn.in_transaction:
            raise MigrationError(
                "Migration runner must initialize foreign keys before BEGIN"
            )

        known_migrations = order_migrations(
            (_bootstrap_manifest(), *MIGRATIONS)
        )

        if fault_injector:
            fault_injector("before_begin", conn)
        conn.execute("BEGIN IMMEDIATE")

        if fresh_creation:
            _verify_created_database_file(path, creation_file_descriptor)
        has_user_schema = _user_schema_exists(conn)
        if fresh_creation and has_user_schema:
            raise MigrationConflictError(
                "The exclusively created database acquired schema before its "
                "initialization transaction; refusing fresh provenance"
            )
        if not fresh_creation and not has_user_schema:
            raise MigrationConflictError(
                "Existing database has no user schema, so its history is "
                "ambiguous. Ordinary migrations will not create fresh-install "
                "provenance; existing empty files require separately reviewed "
                "recovery or adoption."
            )

        # Eligibility and migration selection now share the write transaction
        # with the registry, schema, and provenance changes.
        fresh_install = bool(fresh_creation)
        if fresh_install:
            install_mastery = True
        before_snapshot = _pre_migration_snapshot(conn)
        preexisting_fk_errors = conn.execute(
            "PRAGMA foreign_key_check"
        ).fetchall()
        if preexisting_fk_errors:
            raise MigrationConflictError(
                "Existing foreign-key violations detected; migration stopped "
                f"without repair ({len(preexisting_fk_errors)} row(s))"
            )
        migrations = _selected_migrations(fresh_install, install_mastery)
        required_ids = {
            REGISTRY_BOOTSTRAP_ID,
            *(migration.migration_id for migration in migrations),
        }
        _create_or_validate_registry(conn)
        imported_legacy, expected_legacy_records = (
            _import_legacy_cohort_history(conn)
        )
        registry_rows = _registry_rows(conn)
        _validate_known_applied_migrations(conn, known_migrations)
        if fault_injector:
            fault_injector("after_registry_validation", conn)
        applied_now = []
        satisfied = {REGISTRY_BOOTSTRAP_ID}

        for migration in migrations:
            checksum = _migration_checksum(migration)
            existing = registry_rows.get(migration.migration_id)
            if existing:
                if (
                    existing["record_kind"] != "applied"
                    or existing["checksum"] != checksum
                    or existing["dependencies_json"] != json.dumps(
                        list(migration.dependencies),
                        separators=(",", ":"),
                    )
                ):
                    raise MigrationConflictError(
                        f"Migration ID/checksum conflicts: "
                        f"{migration.migration_id}"
                    )
                _verify_applied_schema(conn, migration.migration_id)
                satisfied.add(migration.migration_id)
                continue

            missing_dependencies = (
                set(migration.dependencies) - satisfied
            )
            if missing_dependencies:
                raise MigrationDependencyError(
                    f"{migration.migration_id} has unmet dependencies: "
                    f"{sorted(missing_dependencies)}"
                )

            migration.apply(conn)
            _verify_applied_schema(conn, migration.migration_id)
            if fault_injector:
                fault_injector(
                    f"after_migration:{migration.migration_id}", conn
                )
            dependencies_json = json.dumps(
                list(migration.dependencies), separators=(",", ":")
            )
            _insert_registry_record(
                conn,
                migration.migration_id,
                checksum=checksum,
                dependencies_json=dependencies_json,
                applied_at=_utc_now(),
            )
            applied_now.append(migration.migration_id)
            satisfied.add(migration.migration_id)
            registry_rows[migration.migration_id] = {
                "migration_id": migration.migration_id,
                "checksum": checksum,
                "dependencies_json": json.dumps(
                    list(migration.dependencies), separators=(",", ":")
                ),
                "record_kind": "applied",
            }

        postexisting_fk_errors = conn.execute(
            "PRAGMA foreign_key_check"
        ).fetchall()
        if postexisting_fk_errors:
            raise MigrationConflictError(
                "Foreign-key violations detected after migration; transaction "
                "will be rolled back "
                f"({len(postexisting_fk_errors)} row(s))"
            )
        if fault_injector:
            fault_injector("before_commit", conn)

        try:
            conn.commit()
        except sqlite3.Error as exc:
            conn.close()
            conn = None
            if fresh_creation:
                _verify_created_database_file(path, creation_file_descriptor)
            _reconcile_commit(
                path, known_migrations, required_ids,
                expected_legacy_records, before_snapshot, exc
            )

        if fault_injector and conn is not None:
            try:
                fault_injector("after_commit", conn)
            except Exception as exc:
                conn.close()
                conn = None
                if fresh_creation:
                    _verify_created_database_file(
                        path, creation_file_descriptor
                    )
                _reconcile_commit(
                    path, known_migrations, required_ids,
                    expected_legacy_records, before_snapshot, exc
                )

        if conn is not None:
            conn.close()
            conn = None
        if fresh_creation:
            _verify_created_database_file(path, creation_file_descriptor)
        _verify_persisted_state(
            path, known_migrations, required_ids, expected_legacy_records
        )
        if fresh_creation:
            _verify_created_database_file(path, creation_file_descriptor)

        return MigrationResult(
            path, tuple(applied_now), imported_legacy, fresh_install
        )
    except Exception:
        if conn is not None and conn.in_transaction:
            conn.rollback()
        raise
    finally:
        if conn is not None:
            conn.close()


def apply_schema_migrations(
    database_path,
    *,
    install_mastery: bool = False,
    fault_injector: Callable[[str, sqlite3.Connection], None] | None = None,
):
    """Migrate an existing database without inferring fresh-install status."""
    path = Path(database_path).expanduser().resolve()
    if not path.is_file():
        raise MigrationError(
            f"Existing database not found: {path}. Use the explicit "
            "fresh-database creation workflow only for a new path."
        )
    return _apply_schema_migrations(
        path,
        install_mastery=install_mastery,
        fresh_creation=False,
        fault_injector=fault_injector,
    )


def create_fresh_database(
    database_path,
    *,
    fault_injector: Callable[[str, sqlite3.Connection], None] | None = None,
):
    """Exclusively create a new SQLite file, then install initial schemas.

    O_CREAT|O_EXCL makes new-file creation the authorization evidence. An
    existing empty database, symlink, junction, or redirected parent path is
    rejected and must use a separately reviewed recovery/adoption procedure.
    """
    raw_path = os.fspath(database_path)
    if not isinstance(raw_path, str) or raw_path.startswith("file:"):
        raise MigrationConflictError(
            "Fresh database creation requires a filesystem path, not a SQLite URI"
        )
    path = Path(os.path.abspath(raw_path))
    if not path.name or path.name in (".", ".."):
        raise MigrationConflictError("Fresh database path must name a file")
    try:
        path.parent.mkdir(parents=True, exist_ok=True)
    except OSError as exc:
        raise MigrationError(
            f"Cannot prepare the new database directory {path.parent}: {exc}"
        ) from exc
    if _path_has_reparse_component(path.parent):
        raise MigrationConflictError(
            "Fresh database creation refuses a symlink, junction, or other "
            "redirected parent path"
        )

    flags = os.O_CREAT | os.O_EXCL | os.O_RDWR
    flags |= getattr(os, "O_BINARY", 0)
    flags |= getattr(os, "O_NOFOLLOW", 0)
    try:
        file_descriptor = os.open(path, flags, 0o600)
    except FileExistsError as exc:
        raise MigrationConflictError(
            "Fresh database creation requires a target path that does not "
            "already exist. Existing empty or damaged files need separately "
            "reviewed recovery or adoption."
        ) from exc
    except OSError as exc:
        raise MigrationError(
            f"Cannot exclusively create fresh database {path}: {exc}"
        ) from exc

    try:
        _verify_created_database_file(path, file_descriptor)
        return _apply_schema_migrations(
            path,
            install_mastery=True,
            fresh_creation=True,
            creation_file_descriptor=file_descriptor,
            fault_injector=fault_injector,
        )
    finally:
        os.close(file_descriptor)
