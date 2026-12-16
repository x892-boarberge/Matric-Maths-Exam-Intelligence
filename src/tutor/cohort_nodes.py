"""cohort_nodes.py — precomputed cohort rollups for O(1) queries at any N.

B1: class level, single node, rollup works.
B2: hierarchy (school/district/province/national), cascade rebuild, node-read.

Append-only design: every rebuild inserts a new snapshot row with a new
data_version. Never mutates existing rows.

Levels (top-down):
  national
    province_<id>
      district_<id>
        school_<id>
          class_<id>
"""
import json
import re
import sqlite3
import warnings
from datetime import datetime, timezone, timedelta
from pathlib import Path
from collections import defaultdict, Counter

from .learner_store import SCHEMA as LEARNER_STORE_SCHEMA
from .schema_migrations import (
    LEARNER_EVENT_COLUMNS,
    LEARNER_EVENT_INDEX_SQL,
    MASTERY_DECISION_COLUMNS,
    MASTERY_DECISION_DDL,
    MASTERY_DECISION_INDEX_SQL,
    MASTERY_POLICY_COLUMNS,
    MASTERY_POLICY_DDL,
    MigrationError,
    COHORT_INITIALIZATION_EVENT_ID,
    FRESH_INSTALL_EVENT_ID,
    _canonical_sql,
    _validate_column_contract,
    _validate_index,
    _validate_index_objects,
    _validate_table_constraints,
    _validate_table_definition,
    _validate_trigger_objects,
    inspect_cohort_migration_history,
    inspect_fresh_install_provenance,
    record_cohort_initialization_started,
)


def _find_root():
    r = Path(".").resolve()
    for c in [r, *r.parents]:
        if (c / "src" / "tutor").is_dir():
            return c
    return r


ROOT = _find_root()
DB = ROOT / "data" / "learner_store" / "learners.db"

EVIDENCE_ELIGIBILITY_POLICY_VERSION = "db-c-evidence-eligibility-v1"
_ELIGIBLE_EVIDENCE_PROVENANCE = frozenset({"real_learner"})
_SEPARATE_EVIDENCE_PROVENANCE = frozenset({"development", "synthetic"})


LEVEL_PARENT = {
    "individual": "class",
    "class": "school",
    "school": "district",
    "district": "province",
    "province": "national",
    "national": None,
}

# Mandatory sources are required to establish snapshot completeness. The
# optional mastery source only supplies retention metrics; its absence is
# recorded on the snapshot and must not invalidate otherwise complete general
# cohort evidence.
MANDATORY_SOURCE_TABLES = (
    "learner",
    "attempt",
    "learner_events",
    "cohort_meta",
    "cohort_membership",
    "cohort_source_state",
)
OPTIONAL_SOURCE_TABLES = ("mastery_decision",)
# cohort_source_state is mandatory evidence, but it is the generation counter
# updated by the triggers. It must never receive a recursive generation trigger.
SOURCE_GENERATION_TABLES = (
    *(table for table in MANDATORY_SOURCE_TABLES
      if table != "cohort_source_state"),
    *OPTIONAL_SOURCE_TABLES,
)

# These ordered column contracts mirror LearnerStore and cohort-owned DDL.
# learner_events and mastery contracts are imported from the migration module
# so freshness validation follows the central canonical migration definitions.
MANDATORY_SOURCE_COLUMNS = {
    "learner": (
        ("learner_id", "TEXT", 0, None, 1),
        ("created_at", "TEXT", 1, None, 0),
        ("last_seen", "TEXT", 1, None, 0),
    ),
    "attempt": (
        ("attempt_id", "TEXT", 0, None, 1),
        ("session_id", "TEXT", 1, None, 0),
        ("learner_id", "TEXT", 1, None, 0),
        ("skill_id", "TEXT", 1, None, 0),
        ("timestamp", "TEXT", 1, None, 0),
        ("response", "TEXT", 0, None, 0),
        ("diagnosis_rule_id", "TEXT", 0, None, 0),
        ("misconception_id", "TEXT", 0, None, 0),
        ("hint_level", "TEXT", 0, None, 0),
        ("error_type", "TEXT", 0, None, 0),
        ("evidence_json", "TEXT", 0, None, 0),
        ("question_id", "TEXT", 0, None, 0),
    ),
    "learner_events": LEARNER_EVENT_COLUMNS,
    "cohort_meta": (
        ("node_id", "TEXT", 0, None, 1),
        ("level", "TEXT", 1, None, 0),
        ("parent_id", "TEXT", 0, None, 0),
        ("name", "TEXT", 1, None, 0),
        ("created_at", "TEXT", 1, None, 0),
    ),
    "cohort_membership": (
        ("learner_id", "TEXT", 1, None, 1),
        ("node_id", "TEXT", 1, None, 2),
        ("joined_at", "TEXT", 1, None, 3),
        ("left_at", "TEXT", 0, None, 0),
    ),
    "cohort_source_state": (
        ("singleton_id", "INTEGER", 0, None, 1),
        ("generation", "INTEGER", 1, None, 0),
    ),
}

_COHORT_SOURCE_INDEX_SQL = {
    "attempt": {
        "idx_attempt_learner_skill": (
            "CREATE INDEX idx_attempt_learner_skill "
            "ON attempt (learner_id, skill_id, timestamp)"
        ),
    },
    "learner_events": LEARNER_EVENT_INDEX_SQL,
    "cohort_membership": {
        "idx_membership_learner": (
            "CREATE INDEX idx_membership_learner "
            "ON cohort_membership(learner_id, left_at)"
        ),
        "idx_membership_node": (
            "CREATE INDEX idx_membership_node "
            "ON cohort_membership(node_id, left_at)"
        ),
    },
}

# Preserve the canonical exceptions: LearnerStore's attempt rows have no
# learner FK, and cohort_membership references cohort_meta only. Do not infer
# learner ownership constraints from the column names.
_COHORT_SOURCE_FOREIGN_KEYS = {
    "learner": (),
    "attempt": (),
    "learner_events": (),
    "cohort_meta": ((
        "cohort_meta", "parent_id", "node_id", "NO ACTION", "NO ACTION", "NONE",
    ),),
    "cohort_membership": ((
        "cohort_meta", "node_id", "node_id", "NO ACTION", "NO ACTION", "NONE",
    ),),
}

_COHORT_SOURCE_STATE_DDL = (
    "CREATE TABLE cohort_source_state ("
    "singleton_id INTEGER PRIMARY KEY CHECK (singleton_id = 1), "
    "generation INTEGER NOT NULL)"
)
_COHORT_MIGRATION_DDL = (
    "CREATE TABLE cohort_schema_migration ("
    "version TEXT PRIMARY KEY, applied_at TEXT NOT NULL)"
)
_COHORT_MIGRATION_VERSIONS = (
    "001_global_source_generation",
    "002_cleanup_approval_audit",
    "003_rebuild_status",
    "004_snapshot_source_coverage",
    "005_snapshot_evidence_provenance",
)

# The only schema eligible for the one-time generation bootstrap is the
# canonical pre-generation cohort_node schema from the original implementation.
# Its exact shape is positive legacy evidence; a missing migration ledger alone
# is not.
_LEGACY_COHORT_NODE_COLUMNS = (
    ("node_id", "TEXT", 1, None, 1),
    ("data_version", "TEXT", 1, None, 2),
    ("learner_count", "INTEGER", 1, "0", 0),
    ("active_count", "INTEGER", 1, "0", 0),
    ("attempt_count", "INTEGER", 1, "0", 0),
    ("pass_count", "INTEGER", 1, "0", 0),
    ("state_distribution", "TEXT", 1, "'{}'", 0),
    ("misconception_freq", "TEXT", 1, "'{}'", 0),
    ("threshold_snapshot", "TEXT", 1, "'{}'", 0),
    ("questions_asked", "INTEGER", 0, None, 0),
    ("answers_given", "INTEGER", 0, None, 0),
    ("answer_acceptance", "REAL", 0, None, 0),
    ("improvement_after", "REAL", 0, None, 0),
    ("computed_at", "TEXT", 1, None, 0),
    ("computed_from", "TEXT", 1, None, 0),
    ("notes", "TEXT", 0, None, 0),
)
_LEGACY_COHORT_NODE_FOREIGN_KEYS = ((
    "cohort_meta", "node_id", "node_id", "NO ACTION", "NO ACTION", "NONE",
),)
_LEGACY_COHORT_NODE_INDEX_SQL = {
    "idx_node_latest": (
        "CREATE INDEX idx_node_latest "
        "ON cohort_node(node_id, computed_at DESC)"
    ),
    "idx_node_data_version": (
        "CREATE INDEX idx_node_data_version ON cohort_node(data_version)"
    ),
}


class CohortTriggerIntegrityError(RuntimeError):
    """Raised when cohort source-generation triggers violate their contract."""


class CohortSourceIntegrityError(RuntimeError):
    """Raised when mandatory cohort evidence is absent or malformed."""


def _build_source_generation_trigger_contract():
    contract = {}
    for table in SOURCE_GENERATION_TABLES:
        for operation in ("INSERT", "DELETE", "UPDATE"):
            name = f"cohort_gen_{table}_{operation.lower()}"
            event = (
                "UPDATE OF learner_id ON learner"
                if table == "learner" and operation == "UPDATE"
                else f"{operation} ON {table}"
            )
            contract[name] = (
                table,
                f"CREATE TRIGGER {name} AFTER {event} "
                "BEGIN UPDATE cohort_source_state "
                "SET generation = generation + 1 WHERE singleton_id = 1; END",
            )
    return contract


SOURCE_GENERATION_TRIGGER_CONTRACT = _build_source_generation_trigger_contract()
_TRIGGER_SQL_TOKEN = re.compile(
    r"'(?:''|[^'])*'|\"(?:\"\"|[^\"])*\"|`(?:``|[^`])*`|"
    r"\[[^\]]*\]|[A-Za-z_][A-Za-z0-9_$]*|\d+|<>|!=|<=|>=|==|[^\s]"
)


SCHEMA = """
CREATE TABLE IF NOT EXISTS cohort_meta (
    node_id    TEXT PRIMARY KEY,
    level      TEXT NOT NULL,
    parent_id  TEXT,
    name       TEXT NOT NULL,
    created_at TEXT NOT NULL,
    FOREIGN KEY (parent_id) REFERENCES cohort_meta(node_id)
);

CREATE TABLE IF NOT EXISTS cohort_node (
    node_id            TEXT NOT NULL,
    data_version       TEXT NOT NULL,
    learner_count      INTEGER NOT NULL DEFAULT 0,
    active_count       INTEGER NOT NULL DEFAULT 0,
    attempt_count      INTEGER NOT NULL DEFAULT 0,
    pass_count         INTEGER NOT NULL DEFAULT 0,
    state_distribution TEXT NOT NULL DEFAULT '{}',
    misconception_freq TEXT NOT NULL DEFAULT '{}',
    threshold_snapshot TEXT NOT NULL DEFAULT '{}',
    questions_asked    INTEGER,
    answers_given      INTEGER,
    answer_acceptance  REAL,
    improvement_after  REAL,
    source_generation  INTEGER,
    source_missing     TEXT NOT NULL DEFAULT '[]',
    evidence_provenance TEXT,
    computed_at        TEXT NOT NULL,
    computed_from      TEXT NOT NULL,
    notes              TEXT,
    PRIMARY KEY (node_id, data_version),
    FOREIGN KEY (node_id) REFERENCES cohort_meta(node_id)
);

CREATE INDEX IF NOT EXISTS idx_node_latest ON cohort_node(node_id, computed_at DESC);
CREATE INDEX IF NOT EXISTS idx_node_data_version ON cohort_node(data_version);

CREATE TABLE IF NOT EXISTS cohort_membership (
    learner_id TEXT NOT NULL,
    node_id    TEXT NOT NULL,
    joined_at  TEXT NOT NULL,
    left_at    TEXT,
    PRIMARY KEY (learner_id, node_id, joined_at),
    FOREIGN KEY (node_id) REFERENCES cohort_meta(node_id)
);

CREATE INDEX IF NOT EXISTS idx_membership_learner ON cohort_membership(learner_id, left_at);
CREATE INDEX IF NOT EXISTS idx_membership_node ON cohort_membership(node_id, left_at);
"""


def ensure_schema(
    conn,
    *,
    initialize_cohort=False,
    authorize_legacy_generation_bootstrap=False,
    validate_only=False,
):
    """Validate existing cohort infrastructure or initialize a fresh install.

    The initialization flag is only operator authorization. Initialization
    additionally requires the durable, unused fresh-database record created
    by the central migration runner, no existing application rows, and the
    canonical source schemas. Rebuild and hierarchy paths never provision.
    """
    try:
        existing = _schema_objects(conn)
    except sqlite3.Error as exc:
        raise CohortSourceIntegrityError(
            f"Cannot inspect cohort schema before provisioning: {exc}"
        ) from exc
    cohort_objects = {
        "cohort_meta", "cohort_node", "cohort_membership",
        "cohort_source_state", "cohort_schema_migration",
        "cohort_cleanup_approval", "cohort_rebuild_status",
    }
    if (
        "cohort_source_state" not in existing
        and _has_generation_tracking_trigger_evidence(conn)
    ):
        raise CohortSourceIntegrityError(
            "Cannot establish cohort generation history: source-generation "
            "triggers exist without cohort_source_state"
        )
    has_cohort_objects = bool(
        any(name in existing for name in cohort_objects)
        or any(name.startswith("cohort_") for name in existing)
    )
    initialize_new = not has_cohort_objects
    legacy_bootstrap = False

    if initialize_new:
        if authorize_legacy_generation_bootstrap:
            raise CohortSourceIntegrityError(
                "Legacy generation bootstrap authorization does not apply "
                "when cohort infrastructure is absent"
            )
        if not initialize_cohort:
            raise CohortSourceIntegrityError(
                "Cohort infrastructure is absent. Rebuild and hierarchy "
                "commands do not initialize it; use the explicit "
                "migrate_to_nodes.py --initialize-cohort operation only for "
                "a verified fresh installation. Existing databases require "
                "a separately reviewed adoption or recovery procedure."
            )

        # Lock before checking provenance or source contents so another writer
        # cannot add history between the preflight and the provisioning DDL.
        conn.execute("BEGIN IMMEDIATE")
        try:
            existing = _schema_objects(conn)
            if any(name.startswith("cohort_") for name in existing):
                raise CohortSourceIntegrityError(
                    "Cohort objects appeared during fresh initialization; "
                    "review the database before retrying"
                )
            central_history = _read_central_cohort_history(conn)
            if central_history is None:
                raise CohortSourceIntegrityError(
                    "Fresh cohort initialization requires a validated central "
                    "registry and durable fresh-database provenance. Run the "
                    "fresh-install schema workflow; do not initialize an "
                    "existing database without reviewed adoption."
                )
            if central_history:
                raise CohortSourceIntegrityError(
                    "Cannot initialize cohort infrastructure: surviving "
                    "central history proves a previous cohort initialization; "
                    "use a separately reviewed recovery procedure"
                )
            try:
                provenance = inspect_fresh_install_provenance(conn)
            except MigrationError as exc:
                raise CohortSourceIntegrityError(
                    f"Cannot validate fresh-install provenance: {exc}"
                ) from exc
            if (
                not provenance
                or FRESH_INSTALL_EVENT_ID not in provenance
                or COHORT_INITIALIZATION_EVENT_ID in provenance
            ):
                raise CohortSourceIntegrityError(
                    "Fresh cohort initialization requires an unused, "
                    "validated fresh-database record. This database is "
                    "existing, previously initialized, or has ambiguous "
                    "provenance; use a separately reviewed adoption or "
                    "recovery procedure."
                )

            _validate_fresh_install_contents(conn)
            source_gaps = {
                source: issues
                for source in ("learner", "attempt", "learner_events")
                if (issues := _source_table_schema_issues(conn, source))
            }
            if source_gaps:
                raise CohortSourceIntegrityError(
                    "Cannot initialize a fresh cohort from incomplete "
                    "mandatory sources: "
                    + _format_source_generation_trigger_issues(source_gaps)
                )

            try:
                # Consume the token after read-only preflight but before DDL;
                # both writes remain in this transaction and roll back together.
                record_cohort_initialization_started(conn)
            except MigrationError as exc:
                raise CohortSourceIntegrityError(
                    f"Cannot record fresh cohort initialization provenance: {exc}"
                ) from exc
            _execute_schema_script(conn, SCHEMA)
            _apply_schema_migrations(conn, manage_transaction=False)
            conn.commit()
        except Exception:
            if conn.in_transaction:
                conn.rollback()
            raise
        return

    for source in ("cohort_meta", "cohort_node", "cohort_membership"):
        info = existing.get(source)
        if info is None or info[0] != "table":
            raise CohortSourceIntegrityError(
                f"Cannot use existing cohort infrastructure: mandatory "
                f"table {source} is missing or is not a table; explicit "
                "human-reviewed recovery is required"
            )
    state = existing.get("cohort_source_state")
    if state is not None and state[0] != "table":
        raise CohortSourceIntegrityError(
            "Cannot use existing cohort infrastructure: "
            "cohort_source_state is not a table"
        )
    if state is None:
        if not _legacy_generation_bootstrap_eligible(conn, existing):
            raise CohortSourceIntegrityError(
                "Cannot establish cohort generation history: missing "
                "cohort_source_state is not a positively identified "
                "pre-generation schema with a valid central registry; "
                "explicit human-reviewed recovery is required"
            )
        if not authorize_legacy_generation_bootstrap:
            raise CohortSourceIntegrityError(
                "This is the canonical pre-generation cohort schema, but "
                "automatic generation bootstrap is disabled because "
                "erased history cannot be distinguished from legacy "
                "history; explicitly authorize it with "
                "migrate_to_nodes.py "
                "--authorize-legacy-generation-bootstrap"
            )
        legacy_bootstrap = True
    else:
        local_history = _read_local_cohort_migration_history(conn, existing)
        if local_history is None or not local_history:
            raise CohortSourceIntegrityError(
                "Cannot establish cohort generation history: existing "
                "cohort_source_state has no intact local migration ledger"
            )
        if "001_global_source_generation" not in local_history:
            raise CohortSourceIntegrityError(
                "cohort_source_state exists without its generation "
                "migration record"
            )
        central_history = _read_central_cohort_history(conn)
        if central_history is not None:
            central_versions = set()
            for source_registry, source_migration_id in central_history:
                if (
                    source_registry.casefold() == "installation_provenance"
                    and source_migration_id == COHORT_INITIALIZATION_EVENT_ID
                ):
                    continue
                if source_registry.casefold() != "cohort_schema_migration":
                    raise CohortSourceIntegrityError(
                        "Central registry contains an unrecognized "
                        "cohort-related migration record"
                    )
                central_versions.add(source_migration_id)
            if not central_versions.issubset(local_history):
                raise CohortSourceIntegrityError(
                    "Central cohort migration history is missing from the "
                    "local cohort migration ledger"
                )
        _validate_recorded_cohort_artifacts(conn, existing, local_history)

    sources_to_validate = ["learner", "attempt", "learner_events"]
    if has_cohort_objects:
        sources_to_validate.extend(("cohort_meta", "cohort_membership"))
        if existing.get("cohort_source_state") is not None:
            sources_to_validate.append("cohort_source_state")
    provisioning_gaps = {
        source: issues
        for source in sources_to_validate
        if (issues := _source_table_schema_issues(conn, source))
    }
    if provisioning_gaps:
        raise CohortSourceIntegrityError(
            "Cannot provision cohort schema from incomplete mandatory "
            "sources: "
            + _format_source_generation_trigger_issues(provisioning_gaps)
        )

    if not legacy_bootstrap:
        trigger_gaps = _source_generation_trigger_gaps(conn)
        fatal_trigger_gaps = _mandatory_source_generation_trigger_gaps(
            trigger_gaps
        )
        if fatal_trigger_gaps:
            raise CohortTriggerIntegrityError(
                "Cannot use existing cohort infrastructure with invalid "
                "source-generation triggers: "
                + _format_source_generation_trigger_issues(fatal_trigger_gaps)
            )

        if validate_only:
            return

    _apply_schema_migrations(conn)


def _read_central_cohort_history(conn):
    try:
        return inspect_cohort_migration_history(conn)
    except (sqlite3.Error, MigrationError) as exc:
        raise CohortSourceIntegrityError(
            "Cannot reliably inspect central migration history: "
            "incomplete or incompatible source schema or registry. "
            f"Details: {exc}"
        ) from exc


def _read_local_cohort_migration_history(conn, existing):
    info = existing.get("cohort_schema_migration")
    if info is None:
        return None
    if info[0] != "table":
        raise CohortSourceIntegrityError(
            "cohort_schema_migration exists but is not a table"
        )
    try:
        actual_name = info[1]
        definition = conn.execute(
            "SELECT sql FROM main.sqlite_schema "
            "WHERE type='table' AND name=?", (actual_name,)
        ).fetchone()
        if (
            not definition or not isinstance(definition[0], str)
            or _canonical_sql(definition[0])
            != _canonical_sql(_COHORT_MIGRATION_DDL)
        ):
            raise CohortSourceIntegrityError(
                "cohort_schema_migration has an incompatible definition"
            )
        expected_columns = (
            ("version", "TEXT", 0, None, 1),
            ("applied_at", "TEXT", 1, None, 0),
        )
        _validate_column_contract(conn, actual_name, expected_columns)
        versions = {}
        for version, applied_at in conn.execute(
            f'SELECT version, applied_at FROM main."{actual_name}"'
        ).fetchall():
            if (
                not isinstance(version, str)
                or version not in _COHORT_MIGRATION_VERSIONS
                or not isinstance(applied_at, str)
                or not applied_at
                or version in versions
            ):
                raise CohortSourceIntegrityError(
                    "cohort_schema_migration contains malformed history"
                )
            versions[version] = applied_at
    except (sqlite3.Error, MigrationError) as exc:
        raise CohortSourceIntegrityError(
            f"Cannot inspect cohort_schema_migration: {exc}"
        ) from exc

    ordered = [
        version for version in _COHORT_MIGRATION_VERSIONS if version in versions
    ]
    if tuple(ordered) != _COHORT_MIGRATION_VERSIONS[:len(ordered)]:
        raise CohortSourceIntegrityError(
            "cohort_schema_migration has a non-sequential version history"
        )
    return set(ordered)


def _validate_recorded_cohort_artifacts(conn, existing, applied):
    artifact_versions = {
        "cohort_cleanup_approval": "002_cleanup_approval_audit",
        "cohort_rebuild_status": "003_rebuild_status",
    }
    for object_name, migration_version in artifact_versions.items():
        info = existing.get(object_name)
        recorded = migration_version in applied
        if recorded and (info is None or info[0] != "table"):
            raise CohortSourceIntegrityError(
                f"{object_name} is missing despite recorded "
                f"{migration_version} history"
            )
        if info is not None and not recorded:
            raise CohortSourceIntegrityError(
                f"{object_name} exists without its {migration_version} record"
            )

    node_name = existing["cohort_node"][1]
    escaped_node_name = node_name.replace('"', '""')
    node_columns = {
        row[1] for row in conn.execute(
            f'PRAGMA main.table_info("{escaped_node_name}")'
        )
    }
    if (
        "001_global_source_generation" in applied
        and "source_generation" not in node_columns
    ):
        raise CohortSourceIntegrityError(
            "cohort_source_state exists but cohort_node lacks source_generation"
        )
    has_source_missing = "source_missing" in node_columns
    if ("004_snapshot_source_coverage" in applied) != has_source_missing:
        raise CohortSourceIntegrityError(
            "cohort_node source_missing metadata conflicts with its "
            "recorded coverage migration"
        )
    has_evidence_provenance = "evidence_provenance" in node_columns
    if ("005_snapshot_evidence_provenance" in applied) != has_evidence_provenance:
        raise CohortSourceIntegrityError(
            "cohort_node evidence_provenance metadata conflicts with its "
            "recorded provenance migration"
        )


def _apply_schema_migrations(conn, *, manage_transaction=True):
    """Apply versioned, additive cohort schema migrations."""
    source_state_info = _schema_objects(conn).get("cohort_source_state")
    source_state_preexisted = bool(
        source_state_info and source_state_info[0] == "table"
    )
    if manage_transaction:
        conn.execute("BEGIN IMMEDIATE")
    elif not conn.in_transaction:
        raise CohortSourceIntegrityError(
            "Cohort schema migrations require the caller's active transaction"
        )
    try:
        conn.execute(_COHORT_MIGRATION_DDL.replace(
            "CREATE TABLE cohort_schema_migration",
            "CREATE TABLE IF NOT EXISTS cohort_schema_migration",
        ))
        columns = {
            row[1] for row in conn.execute("PRAGMA table_info(cohort_node)")
        }
        if "source_generation" not in columns:
            conn.execute(
                "ALTER TABLE cohort_node ADD COLUMN source_generation INTEGER"
            )
        if "source_missing" not in columns:
            conn.execute(
                "ALTER TABLE cohort_node ADD COLUMN source_missing "
                "TEXT NOT NULL DEFAULT '[]'"
            )
        if "evidence_provenance" not in columns:
            conn.execute(
                "ALTER TABLE cohort_node ADD COLUMN evidence_provenance TEXT"
            )

        if source_state_preexisted:
            state_issues = _source_table_schema_issues(
                conn, "cohort_source_state"
            )
            if state_issues:
                raise CohortSourceIntegrityError(
                    "Existing cohort_source_state is invalid: "
                    + "; ".join(state_issues)
                )
        else:
            conn.execute(
                "CREATE TABLE IF NOT EXISTS cohort_source_state ("
                "singleton_id INTEGER PRIMARY KEY CHECK (singleton_id = 1), "
                "generation INTEGER NOT NULL)"
            )
            conn.execute(
                "INSERT INTO cohort_source_state (singleton_id, generation) "
                "VALUES (1, 0)"
            )

        applied = {
            row[0] for row in conn.execute(
                "SELECT version FROM cohort_schema_migration"
            )
        }
        if "001_global_source_generation" not in applied:
            conn.execute(
                "INSERT INTO cohort_schema_migration (version, applied_at) "
                "VALUES (?, ?)",
                ("001_global_source_generation", _now_iso()),
            )

        conn.execute(
            "CREATE TABLE IF NOT EXISTS cohort_cleanup_approval ("
            "approval_id TEXT PRIMARY KEY, "
            "node_id TEXT NOT NULL, "
            "learner_id TEXT NOT NULL, "
            "reviewer TEXT NOT NULL, "
            "approved_at TEXT NOT NULL, "
            "approval_reason TEXT NOT NULL, "
            "candidate_signal TEXT NOT NULL, "
            "attempt_count INTEGER NOT NULL, "
            "FOREIGN KEY (node_id) REFERENCES cohort_meta(node_id))"
        )
        if "002_cleanup_approval_audit" not in applied:
            conn.execute(
                "INSERT INTO cohort_schema_migration (version, applied_at) "
                "VALUES (?, ?)",
                ("002_cleanup_approval_audit", _now_iso()),
            )

        conn.execute(
            "CREATE TABLE IF NOT EXISTS cohort_rebuild_status ("
            "node_id TEXT PRIMARY KEY, "
            "source_generation INTEGER, "
            "status TEXT NOT NULL, "
            "attempted_at TEXT NOT NULL, "
            "error TEXT)"
        )
        if "003_rebuild_status" not in applied:
            conn.execute(
                "INSERT INTO cohort_schema_migration (version, applied_at) "
                "VALUES (?, ?)",
                ("003_rebuild_status", _now_iso()),
            )
        if "004_snapshot_source_coverage" not in applied:
            conn.execute(
                "INSERT INTO cohort_schema_migration (version, applied_at) "
                "VALUES (?, ?)",
                ("004_snapshot_source_coverage", _now_iso()),
            )
        if "005_snapshot_evidence_provenance" not in applied:
            conn.execute(
                "INSERT INTO cohort_schema_migration (version, applied_at) "
                "VALUES (?, ?)",
                ("005_snapshot_evidence_provenance", _now_iso()),
            )

        if source_state_preexisted:
            trigger_gaps = _source_generation_trigger_gaps(conn)
            fatal_trigger_gaps = _mandatory_source_generation_trigger_gaps(
                trigger_gaps
            )
            if fatal_trigger_gaps:
                raise CohortTriggerIntegrityError(
                    "Existing source-generation trigger integrity failure: "
                    + _format_source_generation_trigger_issues(
                        fatal_trigger_gaps
                    )
                )
        else:
            _ensure_source_generation_triggers(conn, report_missing=False)
        if manage_transaction:
            conn.commit()
    except Exception:
        if manage_transaction and conn.in_transaction:
            conn.rollback()
        raise


def _canonical_trigger_sql(sql):
    tokens = _TRIGGER_SQL_TOKEN.findall(sql.strip())
    tokens = [
        token if token.startswith("'") else token.casefold()
        for token in tokens
    ]
    if tokens[:5] == ["create", "trigger", "if", "not", "exists"]:
        del tokens[2:5]
    return tuple(tokens)


def _schema_objects(conn, schema="main"):
    return {
        row[0].casefold(): (row[1], row[0])
        for row in conn.execute(
            f"SELECT name, type FROM {schema}.sqlite_schema "
            "WHERE name NOT LIKE 'sqlite_%'"
        )
    }


_FRESH_INSTALL_TABLES = frozenset({
    "schema_migrations", "installation_provenance",
    "learner", "session", "attempt", "mastery", "tutor_discovery",
    "intervention", "outcome", "learner_events", "mastery_policy",
    "mastery_decision",
})
_LEARNER_STORE_TABLES = (
    "learner", "session", "attempt", "mastery", "tutor_discovery",
    "intervention", "outcome",
)
_LEARNER_STORE_CONTRACT_CACHE = None


def _validate_fresh_install_contents(conn):
    """Reject pre-existing user data or objects outside the fresh contract."""
    try:
        objects = conn.execute(
            "SELECT type, name FROM main.sqlite_schema "
            "WHERE name NOT LIKE 'sqlite_%' "
            "AND type IN ('table', 'view', 'trigger') ORDER BY type, name"
        ).fetchall()
        for object_type, name in objects:
            folded = name.casefold()
            if object_type != "table" or folded not in _FRESH_INSTALL_TABLES:
                raise CohortSourceIntegrityError(
                    "Fresh cohort initialization found unexpected pre-existing "
                    f"database object {name!r} ({object_type}); historical "
                    "provenance requires reviewed adoption or recovery"
                )
            if folded in ("schema_migrations", "installation_provenance"):
                continue
            escaped = name.replace('"', '""')
            if conn.execute(
                f'SELECT 1 FROM main."{escaped}" LIMIT 1'
            ).fetchone() is not None:
                raise CohortSourceIntegrityError(
                    "Fresh cohort initialization is unsafe because "
                    f"{name} contains historical rows; use a separately "
                    "reviewed adoption or recovery procedure"
                )
        _validate_fresh_application_schemas(conn)
    except CohortSourceIntegrityError:
        raise
    except MigrationError as exc:
        raise CohortSourceIntegrityError(
            f"Fresh application schema is incomplete or incompatible: {exc}"
        ) from exc
    except sqlite3.Error as exc:
        raise CohortSourceIntegrityError(
            f"Cannot verify that the fresh-install database is empty: {exc}"
        ) from exc


def _execute_schema_script(conn, script):
    """Execute a simple SQL script without executescript's implicit commit."""
    pending = ""
    for line in script.splitlines(keepends=True):
        pending += line
        if sqlite3.complete_statement(pending):
            statement = pending.strip()
            pending = ""
            if statement:
                conn.execute(statement)
    if pending.strip():
        raise CohortSourceIntegrityError(
            "Cohort schema script ended with an incomplete SQL statement"
        )


def _learner_store_schema_contracts():
    """Derive store contracts from LearnerStore's authoritative SCHEMA DDL."""
    global _LEARNER_STORE_CONTRACT_CACHE
    if _LEARNER_STORE_CONTRACT_CACHE is not None:
        return _LEARNER_STORE_CONTRACT_CACHE

    reference = sqlite3.connect(":memory:", isolation_level=None)
    try:
        _execute_schema_script(reference, LEARNER_STORE_SCHEMA)
        names = {
            row[0].casefold(): row[0]
            for row in reference.execute(
                "SELECT name FROM main.sqlite_schema "
                "WHERE type = 'table' AND name NOT LIKE 'sqlite_%'"
            )
        }
        if set(names) != set(_LEARNER_STORE_TABLES):
            raise CohortSourceIntegrityError(
                "LearnerStore's canonical table set changed; update the "
                "fresh-install validation contract explicitly"
            )

        contracts = {}
        for table in _LEARNER_STORE_TABLES:
            actual_name = names[table]
            escaped = actual_name.replace('"', '""')
            ddl_rows = reference.execute(
                "SELECT sql FROM main.sqlite_schema "
                "WHERE type = 'table' AND name = ?",
                (actual_name,),
            ).fetchall()
            columns = reference.execute(
                f'PRAGMA main.table_xinfo("{escaped}")'
            ).fetchall()
            if (
                len(ddl_rows) != 1 or not isinstance(ddl_rows[0][0], str)
                or any(len(row) < 7 for row in columns)
            ):
                raise CohortSourceIntegrityError(
                    f"Cannot derive canonical LearnerStore metadata for {table}"
                )
            foreign_keys = tuple(
                (
                    row[2], row[3], row[4], row[5], row[6], row[7],
                )
                for row in reference.execute(
                    f'PRAGMA main.foreign_key_list("{escaped}")'
                )
            )
            indexes = {}
            index_rows = reference.execute(
                f'PRAGMA main.index_list("{escaped}")'
            ).fetchall()
            if any(len(row) < 5 for row in index_rows):
                raise CohortSourceIntegrityError(
                    f"Cannot derive canonical index metadata for {table}"
                )
            for index in index_rows:
                if index[3] == "pk":
                    continue
                index_sql = reference.execute(
                    "SELECT sql FROM main.sqlite_schema "
                    "WHERE type = 'index' AND name = ?",
                    (index[1],),
                ).fetchall()
                if len(index_sql) != 1 or not isinstance(index_sql[0][0], str):
                    raise CohortSourceIntegrityError(
                        f"Cannot derive canonical index {index[1]} for {table}"
                    )
                indexes[index[1]] = index_sql[0][0]

            contracts[table] = {
                "ddl": ddl_rows[0][0],
                "columns": tuple(
                    (
                        row[1], (row[2] or "").upper(), row[3], row[4], row[5],
                    )
                    for row in columns
                ),
                "foreign_keys": foreign_keys,
                "indexes": indexes,
            }
        _LEARNER_STORE_CONTRACT_CACHE = contracts
        return contracts
    except sqlite3.Error as exc:
        raise CohortSourceIntegrityError(
            f"Cannot derive canonical LearnerStore schema: {exc}"
        ) from exc
    finally:
        reference.close()


def _validate_fresh_application_schemas(conn):
    """Validate every application schema permitted during fresh init.

    LearnerStore's SCHEMA is the single source of truth for its seven tables.
    ``mastery_decision`` and its policy table remain an optional central
    migration pair; if either exists both must match their central contracts.
    """
    objects = _schema_objects(conn)
    store_contracts = _learner_store_schema_contracts()
    for table, contract in store_contracts.items():
        info = objects.get(table)
        if info is None or info[0] != "table":
            raise CohortSourceIntegrityError(
                f"Fresh initialization requires canonical LearnerStore table "
                f"{table}"
            )
        actual_name = info[1]
        _validate_table_definition(conn, actual_name, contract["ddl"])
        _validate_column_contract(conn, actual_name, contract["columns"])
        _validate_table_constraints(
            conn, actual_name, contract["foreign_keys"]
        )
        _validate_index_objects(
            conn, actual_name, contract["indexes"]
        )
        _validate_trigger_objects(conn, actual_name, expected_triggers={})

    mastery_policy = objects.get("mastery_policy")
    mastery_decision = objects.get("mastery_decision")
    if (mastery_policy is None) != (mastery_decision is None):
        raise CohortSourceIntegrityError(
            "Fresh initialization found a partial mastery schema; the policy "
            "and decision tables must both be present or both be absent"
        )
    if mastery_policy is not None:
        for table, expected_ddl, columns, indexes, foreign_keys in (
            (
                "mastery_policy", MASTERY_POLICY_DDL,
                MASTERY_POLICY_COLUMNS, {}, (),
            ),
            (
                "mastery_decision", MASTERY_DECISION_DDL,
                MASTERY_DECISION_COLUMNS, MASTERY_DECISION_INDEX_SQL,
                ((
                    "mastery_policy", "policy_version", "version",
                    "NO ACTION", "NO ACTION", "NONE",
                ),),
            ),
        ):
            info = objects.get(table)
            if info is None or info[0] != "table":
                raise CohortSourceIntegrityError(
                    f"Fresh initialization found malformed optional table {table}"
                )
            actual_name = info[1]
            _validate_table_definition(conn, actual_name, expected_ddl)
            _validate_column_contract(conn, actual_name, columns)
            _validate_table_constraints(conn, actual_name, foreign_keys)
            _validate_index_objects(conn, actual_name, indexes)
            _validate_trigger_objects(conn, actual_name, expected_triggers={})


def _has_generation_tracking_trigger_evidence(conn):
    """Return true if source triggers suggest generation tracking existed."""
    source_tables = {table.casefold() for table in SOURCE_GENERATION_TABLES}
    try:
        for schema in ("main", "temp"):
            rows = conn.execute(
                f"SELECT name, tbl_name, sql FROM {schema}.sqlite_schema "
                "WHERE type = 'trigger'"
            ).fetchall()
            for name, table_name, sql in rows:
                if (
                    table_name.casefold() in source_tables
                    or table_name.casefold() == "cohort_source_state"
                    or name.casefold().startswith("cohort_gen_")
                    or (
                        isinstance(sql, str)
                        and re.search(
                            r"\bcohort_source_state\b", sql, re.IGNORECASE
                        )
                    )
                ):
                    return True
    except sqlite3.Error:
        # An unreadable trigger catalog makes the database history ambiguous.
        return True
    return False


def _legacy_snapshot_index_matches(conn, table, name, expected_sql, expected_order):
    rows = conn.execute(
        "SELECT type, tbl_name, sql FROM main.sqlite_schema WHERE name = ?",
        (name,),
    ).fetchall()
    if (
        len(rows) != 1 or rows[0][0] != "index" or rows[0][1] != table
        or not isinstance(rows[0][2], str)
        or _canonical_sql(rows[0][2]) != _canonical_sql(expected_sql)
    ):
        return False
    escaped_table = table.replace('"', '""')
    index_rows = conn.execute(
        f'PRAGMA main.index_list("{escaped_table}")'
    ).fetchall()
    index = next((row for row in index_rows if row[1] == name), None)
    if (
        index is None or index[2] != 0 or index[3] != "c" or index[4] != 0
    ):
        return False
    escaped_index = name.replace('"', '""')
    xinfo = conn.execute(
        f'PRAGMA main.index_xinfo("{escaped_index}")'
    ).fetchall()
    if any(len(row) < 6 for row in xinfo):
        return False
    actual_order = tuple(
        (row[2], row[3], row[4]) for row in xinfo if row[5] == 1
    )
    return actual_order == expected_order


def _legacy_snapshot_index_set_matches(conn, table):
    """Require the complete legacy snapshot index contract, including its PK."""
    escaped_table = table.replace('"', '""')
    indexes = conn.execute(
        f'PRAGMA main.index_list("{escaped_table}")'
    ).fetchall()
    primary = [row for row in indexes if row[3] == "pk"]
    explicit = [row for row in indexes if row[3] == "c"]
    if (
        len(indexes) != len(_LEGACY_COHORT_NODE_INDEX_SQL) + 1
        or len(primary) != 1
        or {row[1] for row in explicit}
        != set(_LEGACY_COHORT_NODE_INDEX_SQL)
        or any(row[2] != 0 or row[4] != 0 for row in explicit)
        or primary[0][2] != 1
        or primary[0][4] != 0
    ):
        return False

    pk_name = primary[0][1].replace('"', '""')
    pk_xinfo = conn.execute(
        f'PRAGMA main.index_xinfo("{pk_name}")'
    ).fetchall()
    if any(len(row) < 6 for row in pk_xinfo):
        return False
    primary_order = tuple(
        (row[2], row[3], row[4]) for row in pk_xinfo if row[5] == 1
    )
    if primary_order != (
        ("node_id", 0, "BINARY"), ("data_version", 0, "BINARY"),
    ):
        return False

    expected_order = {
        "idx_node_latest": (
            ("node_id", 0, "BINARY"), ("computed_at", 1, "BINARY"),
        ),
        "idx_node_data_version": (("data_version", 0, "BINARY"),),
    }
    return all(
        _legacy_snapshot_index_matches(
            conn, table, name, sql, expected_order[name]
        )
        for name, sql in _LEGACY_COHORT_NODE_INDEX_SQL.items()
    )


def _legacy_generation_bootstrap_eligible(conn, existing):
    """Require positive evidence of the original pre-generation schema."""
    if any(name in existing for name in (
        "cohort_source_state", "cohort_schema_migration",
        "cohort_cleanup_approval", "cohort_rebuild_status",
    )):
        return False
    node_info = existing.get("cohort_node")
    if node_info is None or node_info[0] != "table":
        return False
    if _has_generation_tracking_trigger_evidence(conn):
        return False

    try:
        # An absent registry is not evidence that no cohort migration happened.
        # Only an intact central registry with no cohort-related provenance can
        # establish that this exact old schema predates generation tracking.
        central_history = inspect_cohort_migration_history(conn)
        if central_history is None or central_history:
            return False
        actual_name = node_info[1]
        _validate_column_contract(
            conn, actual_name, _LEGACY_COHORT_NODE_COLUMNS
        )
        _validate_table_constraints(
            conn, actual_name, _LEGACY_COHORT_NODE_FOREIGN_KEYS
        )
        if not _legacy_snapshot_index_set_matches(conn, actual_name):
            return False
    except (sqlite3.Error, MigrationError, ValueError):
        return False
    return True


def _validate_source_table_contract(conn, source, actual_name):
    if source == "cohort_source_state":
        _validate_column_contract(
            conn, actual_name, MANDATORY_SOURCE_COLUMNS[source]
        )
        rows = conn.execute(
            "SELECT sql FROM main.sqlite_schema "
            "WHERE type = 'table' AND name = ?",
            (actual_name,),
        ).fetchall()
        if (
            len(rows) != 1 or not isinstance(rows[0][0], str)
            or _canonical_sql(rows[0][0])
            != _canonical_sql(_COHORT_SOURCE_STATE_DDL)
        ):
            raise MigrationError(
                "cohort_source_state does not match its singleton/check contract"
            )
        return

    _validate_column_contract(
        conn, actual_name, MANDATORY_SOURCE_COLUMNS[source]
    )
    _validate_table_constraints(
        conn,
        actual_name,
        _COHORT_SOURCE_FOREIGN_KEYS.get(source, ()),
    )
    for index_name, index_sql in _COHORT_SOURCE_INDEX_SQL.get(
        source, {}
    ).items():
        if not _validate_index(
            conn, actual_name, index_name, index_sql
        ):
            raise MigrationError(
                f"{source} is missing required index {index_name}"
            )


def _foreign_key_violations(conn, actual_name):
    escaped = actual_name.replace('"', '""')
    return conn.execute(
        f'PRAGMA main.foreign_key_check("{escaped}")'
    ).fetchall()


def _source_table_schema_issues(conn, source):
    """Inspect one mandatory or optional source without modifying the DB."""
    try:
        objects = _schema_objects(conn)
        object_info = objects.get(source.casefold())
        if object_info is None:
            qualifier = "mandatory" if source in MANDATORY_SOURCE_TABLES else "optional"
            return [f"missing {qualifier} source table {source}"]
        if object_info[0] != "table":
            return [
                f"source {source} exists as {object_info[0]}, expected a table"
            ]

        actual_name = object_info[1]
        if source in MANDATORY_SOURCE_TABLES:
            _validate_source_table_contract(conn, source, actual_name)
            violations = _foreign_key_violations(conn, actual_name)
            if violations:
                return [
                    f"{source} has foreign-key violations: "
                    f"{[tuple(row) for row in violations[:5]]}"
                ]
            if source == "cohort_source_state":
                rows = conn.execute(
                    f'SELECT singleton_id, generation FROM main."{actual_name}"'
                ).fetchall()
                if len(rows) != 1:
                    return [
                        "cohort_source_state must contain exactly one "
                        "singleton generation row"
                    ]
                singleton_id, generation = rows[0]
                if type(singleton_id) is not int or singleton_id != 1:
                    return ["cohort_source_state has an invalid singleton_id"]
                if type(generation) is not int or generation < 0:
                    return ["cohort_source_state has an invalid generation value"]
            return []

        # A mastery decision table is usable only with its canonical policy
        # dependency, table definitions, constraints, and indexes.
        policy_info = objects.get("mastery_policy")
        if policy_info is None or policy_info[0] != "table":
            raise MigrationError(
                "mastery_decision requires the canonical mastery_policy table"
            )
        _validate_column_contract(
            conn, policy_info[1], MASTERY_POLICY_COLUMNS
        )
        _validate_table_constraints(conn, policy_info[1], ())
        _validate_table_definition(
            conn, policy_info[1], MASTERY_POLICY_DDL
        )
        _validate_column_contract(
            conn, actual_name, MASTERY_DECISION_COLUMNS
        )
        _validate_table_constraints(
            conn,
            actual_name,
            ((
                "mastery_policy", "policy_version", "version",
                "NO ACTION", "NO ACTION", "NONE",
            ),),
        )
        _validate_table_definition(
            conn, actual_name, MASTERY_DECISION_DDL
        )
        for index_name, index_sql in MASTERY_DECISION_INDEX_SQL.items():
            if not _validate_index(
                conn, actual_name, index_name, index_sql
            ):
                raise MigrationError(
                    f"mastery_decision is missing required index {index_name}"
                )
        violations = _foreign_key_violations(conn, actual_name)
        if violations:
            raise MigrationError(
                "mastery_decision has foreign-key violations: "
                f"{[tuple(row) for row in violations[:5]]}"
            )
        return []
    except (sqlite3.Error, MigrationError, ValueError) as exc:
        return [f"invalid source schema for {source}: {exc}"]


def _mandatory_source_schema_gaps(conn):
    issues = {}
    for source in MANDATORY_SOURCE_TABLES:
        source_issues = _source_table_schema_issues(conn, source)
        if source_issues:
            issues[source] = source_issues
    return issues


def _mandatory_source_generation_trigger_gaps(trigger_gaps):
    """Exclude optional-source trigger installation/definition gaps from freshness."""
    return {
        owner: messages
        for owner, messages in trigger_gaps.items()
        if owner.casefold() != "mastery_decision"
        or any(
            not (
                message.startswith("missing expected trigger ")
                or message.startswith("altered or misattached expected trigger ")
            )
            for message in messages
        )
    }


def _mastery_source_availability(conn, trigger_gaps):
    issues = _source_table_schema_issues(conn, "mastery_decision")
    issues.extend(trigger_gaps.get("mastery_decision", []))
    if not issues:
        try:
            conn.execute(
                'SELECT 1 FROM main."mastery_decision" LIMIT 1'
            ).fetchone()
        except sqlite3.Error as exc:
            issues.append(f"mastery_decision is unreadable: {exc}")
    return not issues, issues


def _source_generation_trigger_gaps(conn):
    """Return source-schema gaps and trigger-contract violations read-only."""
    try:
        objects = _schema_objects(conn)
        tables = {
            folded for folded, (kind, _name) in objects.items()
            if kind == "table"
        }
        rows = []
        for schema in ("main", "temp"):
            rows.extend(
                (schema, *row)
                for row in conn.execute(
                    f"SELECT name, tbl_name, sql FROM {schema}.sqlite_schema "
                    "WHERE type = 'trigger' ORDER BY name"
                ).fetchall()
            )
    except sqlite3.Error as exc:
        return {"cohort_trigger_integrity": [
            f"unable to inspect trigger metadata: {exc}"
        ]}

    issues = _mandatory_source_schema_gaps(conn)

    def add_issue(owner, issue):
        issues.setdefault(owner, []).append(issue)

    actual_main = {
        row[1].casefold(): (row[2].casefold(), row[3])
        for row in rows if row[0] == "main"
    }
    active_contract = {
        name.casefold(): (table, sql)
        for name, (table, sql) in SOURCE_GENERATION_TRIGGER_CONTRACT.items()
        if table.casefold() in tables
    }

    for name, (table, _sql) in active_contract.items():
        if name not in actual_main:
            add_issue(table, f"missing expected trigger {name}")

    for schema, name, table_name, sql in rows:
        name_key = name.casefold()
        table_key = table_name.casefold()
        expected = {
            key.casefold(): value
            for key, value in SOURCE_GENERATION_TRIGGER_CONTRACT.items()
        }.get(name_key)
        if schema == "main" and expected is not None:
            expected_table, expected_sql = expected
            if (
                table_key != expected_table.casefold()
                or table_key not in tables
                or not isinstance(sql, str)
                or _canonical_trigger_sql(sql)
                != _canonical_trigger_sql(expected_sql)
            ):
                issue_owner = (
                    table_key
                    if table_key in {
                        source.casefold() for source in MANDATORY_SOURCE_TABLES
                    }
                    and table_key != expected_table.casefold()
                    else expected_table
                )
                add_issue(
                    issue_owner,
                    f"altered or misattached expected trigger {name}",
                )
            continue

        if schema == "temp" and expected is not None:
            add_issue(
                expected[0], f"unexpected conflicting temp trigger {name}"
            )
            continue

        references_generation_state = bool(
            isinstance(sql, str)
            and re.search(r"\bcohort_source_state\b", sql, re.IGNORECASE)
        )
        if (
            table_key in {item.casefold() for item in SOURCE_GENERATION_TABLES}
            or table_key == "cohort_source_state"
            or name.casefold().startswith("cohort_gen_")
            or references_generation_state
        ):
            owner = (
                table_key
                if table_key in {
                    item.casefold() for item in SOURCE_GENERATION_TABLES
                }
                else "cohort_source_state"
            )
            add_issue(
                owner,
                f"unexpected conflicting {schema} trigger {name}",
            )

    return issues


def _format_source_generation_trigger_issues(issues):
    return "; ".join(
        f"{owner}: {', '.join(messages)}"
        for owner, messages in sorted(issues.items())
    )


def _ensure_source_generation_triggers(conn, *, report_missing=True):
    """Install canonical triggers, rejecting malformed or conflicting ones."""
    issues = _source_generation_trigger_gaps(conn)
    missing = []
    fatal = {}
    for owner, messages in issues.items():
        for message in messages:
            if message.startswith("missing expected trigger "):
                missing.append(message.removeprefix("missing expected trigger "))
            else:
                fatal.setdefault(owner, []).append(message)
    if fatal:
        raise CohortTriggerIntegrityError(
            "Cohort source-generation trigger integrity failure: "
            + _format_source_generation_trigger_issues(fatal)
        )

    if not missing:
        return

    missing = sorted(set(missing))
    if report_missing:
        warnings.warn(
            "Missing cohort-generation triggers detected; installing canonical "
            "triggers: " + ", ".join(missing),
            RuntimeWarning,
            stacklevel=2,
        )
    for name in missing:
        _table, sql = SOURCE_GENERATION_TRIGGER_CONTRACT[name]
        conn.execute(sql)
    conn.execute(
        "UPDATE cohort_source_state SET generation = generation + 1 "
        "WHERE singleton_id = 1"
    )

    remaining = _source_generation_trigger_gaps(conn)
    if remaining:
        raise CohortTriggerIntegrityError(
            "Cohort source-generation trigger integrity failure after install: "
            + _format_source_generation_trigger_issues(remaining)
        )


def _now_iso():
    return datetime.now(timezone.utc).isoformat()


def _data_version():
    return datetime.now(timezone.utc).strftime("%Y%m%dT%H%M%S%fZ")


def current_source_generation(conn):
    try:
        row = conn.execute(
            "SELECT generation FROM cohort_source_state WHERE singleton_id = 1"
        ).fetchone()
    except sqlite3.OperationalError:
        return None
    return row[0] if row else None


def _freshness_status(
    snapshot_generation, current_generation, *, source_tracking_complete=True
):
    if not source_tracking_complete:
        return "stale"
    if snapshot_generation is None or current_generation is None:
        return "unknown"
    return "fresh" if snapshot_generation == current_generation else "stale"


def _journal_freshness_evidence(
    conn, node_id, *, snapshot_data_version=None, snapshot_generation=None,
):
    """Read journal state without creating, repairing, or writing journal files."""
    from . import cohort_rebuild_journal

    def evidence(status, state, *, detail=None, failed_generation=None):
        return {
            "status": status,
            "state": state,
            "detail": detail,
            "failed_generation": failed_generation,
            "failed_at": None,
        }

    try:
        database_path = next(
            (
                row[2] for row in conn.execute("PRAGMA database_list")
                if row[1] == "main"
            ),
            "",
        )
    except (sqlite3.Error, TypeError, IndexError):
        return evidence("unavailable", "unavailable", detail="database path unavailable")
    if not database_path:
        return evidence(
            "unverified", "unverified",
            detail="database has no persistent main-file path",
        )

    try:
        database_uuid = cohort_rebuild_journal.read_database_identity(conn)
    except cohort_rebuild_journal.DatabaseIdentityError as exc:
        if "identity is missing" in str(exc).lower():
            return evidence(
                "disabled",
                "not_configured",
                detail="database identity and journal integration are not configured",
            )
        return evidence("unavailable", "unavailable", detail="database identity could not be verified")
    except Exception:
        return evidence("unavailable", "unavailable", detail="database identity could not be verified")

    journal_path = Path(database_path).resolve().with_name(
        "cohort-rebuild-journal.sqlite3"
    )
    try:
        history = cohort_rebuild_journal.validate_journal(
            journal_path, database_uuid
        )
    except cohort_rebuild_journal.JournalMissingError:
        return evidence("unverified", "unverified", detail="rebuild journal missing")
    except Exception:
        return evidence("unavailable", "unavailable", detail="rebuild journal could not be verified")

    relevant_runs = [
        run for run in history["runs"].values()
        if node_id in run.get("expected_nodes", ())
    ]
    if not relevant_runs:
        return evidence(
            "verified",
            "verified",
            detail="journal has no relevant rebuild run for this node",
        )
    run_with_snapshot_binding = []
    for run in relevant_runs:
        expected_versions = run.get("expected_snapshot_versions")
        run_source_generation = run.get("source_generation")
        if (
            isinstance(expected_versions, dict)
            and snapshot_data_version is not None
            and expected_versions.get(node_id) == snapshot_data_version
            and run_source_generation == snapshot_generation
        ):
            run_with_snapshot_binding.append(run)
    if snapshot_data_version is not None and not run_with_snapshot_binding:
        return evidence(
            "blocked",
            "unresolved",
            detail="snapshot is not bound to a relevant journaled rebuild run",
        )
    run_states = [run.get("state") for run in relevant_runs]
    if snapshot_data_version is not None:
        relevant_runs = run_with_snapshot_binding
        run_states = [run.get("state") for run in relevant_runs]
    if "STARTED" in run_states:
        return evidence(
            "blocked", "pending",
            detail="a journaled rebuild for this node is unresolved",
        )
    if any(state in {"AMBIGUOUS", "ambiguous"} for state in run_states):
        return evidence(
            "blocked", "ambiguous",
            detail="journal reports an ambiguous rebuild outcome",
        )
    if any(state in {"UNRESOLVED", "unresolved"} for state in run_states):
        return evidence(
            "blocked", "unresolved",
            detail="journal reports an unresolved rebuild outcome",
        )
    if any(state not in {"STARTED", "FAILED"} for state in run_states):
        return evidence(
            "blocked", "unresolved",
            detail="journal contains an unrecognized run state",
        )
    failed_runs = [
        run for run in relevant_runs if run.get("state") == "FAILED"
    ]
    latest_failed = failed_runs[-1] if failed_runs else None
    result = evidence(
        "failed" if latest_failed else "verified",
        "failed" if latest_failed else "verified",
        failed_generation=(
            latest_failed.get("source_generation") if latest_failed else None
        ),
    )
    if latest_failed:
        result["failed_at"] = latest_failed["events"][-1].get("recorded_at")
    return result


def _snapshot_freshness_status(
    snapshot_generation, current_generation, *, source_tracking_complete=True,
    rebuild_status=None, journal_evidence=None,
):
    if rebuild_status:
        if rebuild_status["status"] in {"started", "pending"}:
            return "rebuild_pending"
        if rebuild_status["status"] == "unresolved":
            return "rebuild_unresolved"
        if rebuild_status["status"] == "ambiguous":
            return "rebuild_ambiguous"
        if rebuild_status["status"] in {"unavailable", "inaccessible"}:
            return "unavailable"
    if journal_evidence:
        journal_state = journal_evidence.get("state")
        if journal_state == "not_configured":
            pass
        elif journal_state == "pending":
            return "rebuild_pending"
        if journal_state == "unresolved":
            return "rebuild_unresolved"
        if journal_state == "ambiguous":
            return "rebuild_ambiguous"
        if journal_state == "unverified":
            return "unverified"
        if journal_state == "unavailable":
            return "unavailable"
        if (
            journal_state == "failed"
            and journal_evidence.get("failed_generation") == current_generation
        ):
            local_success_after_failure = (
                rebuild_status
                and rebuild_status.get("status") == "succeeded"
                and rebuild_status.get("attempted_at")
                and journal_evidence.get("failed_at")
                and rebuild_status["attempted_at"]
                >= journal_evidence["failed_at"]
            )
            if not local_success_after_failure:
                return "rebuild_failed"
    if rebuild_status:
        if rebuild_status["status"] in {"started", "pending"}:
            return "rebuild_pending"
        if rebuild_status["status"] == "unresolved":
            return "rebuild_unresolved"
        if rebuild_status["status"] == "ambiguous":
            return "rebuild_ambiguous"
        if rebuild_status["status"] in {"unavailable", "inaccessible"}:
            return "unavailable"
    if (
        rebuild_status
        and rebuild_status["status"] == "failed"
        and rebuild_status["source_generation"] == current_generation
    ):
        return "rebuild_failed"
    if rebuild_status and rebuild_status["status"] == "unavailable":
        return "unavailable"
    return _freshness_status(
        snapshot_generation,
        current_generation,
        source_tracking_complete=source_tracking_complete,
    )


_STATE_DISTRIBUTION_BUCKETS = frozenset({
    "needs_human", "urgent", "moderate", "stable", "unclassified",
    "inactive",
})


def _snapshot_state_distribution_issues(
    distribution, learner_count, active_count,
):
    """Validate classification buckets independently of metric freshness."""
    if not isinstance(distribution, dict):
        return ["state_distribution is not a JSON object"]
    if set(distribution) != _STATE_DISTRIBUTION_BUCKETS:
        return ["state_distribution is missing or has unexpected buckets"]
    if (
        type(learner_count) is not int or learner_count < 0
        or type(active_count) is not int or active_count < 0
        or active_count > learner_count
    ):
        return ["snapshot learner counts are invalid"]
    if any(type(value) is not int or value < 0 for value in distribution.values()):
        return ["state_distribution counts must be nonnegative integers"]
    active_total = sum(
        distribution[bucket]
        for bucket in _STATE_DISTRIBUTION_BUCKETS - {"inactive"}
    )
    if active_total != active_count:
        return ["state_distribution active buckets do not match active_count"]
    if distribution["inactive"] != learner_count - active_count:
        return ["state_distribution inactive bucket does not match learner_count"]
    if sum(distribution.values()) != learner_count:
        return ["state_distribution does not match learner_count"]
    return []


def _unique_json_object(pairs):
    result = {}
    for key, value in pairs:
        if key in result:
            raise ValueError(f"duplicate JSON key {key!r}")
        result[key] = value
    return result


def get_rebuild_status(conn, node_id):
    """Return the latest persisted rebuild status for a node, if available."""
    try:
        row = conn.execute(
            "SELECT source_generation, status, attempted_at, error "
            "FROM cohort_rebuild_status WHERE node_id = ?",
            (node_id,),
        ).fetchone()
    except sqlite3.OperationalError as exc:
        if "no such table: cohort_rebuild_status" in str(exc).lower():
            return None
        raise
    if not row:
        return None
    return {
        "source_generation": row[0],
        "status": row[1],
        "attempted_at": row[2],
        "error": row[3],
    }


def _record_rebuild_status(conn, node_id, generation, status, error=None):
    conn.execute(
        "INSERT INTO cohort_rebuild_status "
        "(node_id, source_generation, status, attempted_at, error) "
        "VALUES (?, ?, ?, ?, ?) "
        "ON CONFLICT(node_id) DO UPDATE SET "
        "source_generation = excluded.source_generation, "
        "status = excluded.status, attempted_at = excluded.attempted_at, "
        "error = excluded.error",
        (node_id, generation, status, _now_iso(), error),
    )


def record_rebuild_failure(conn, node_id, error):
    """Persist a failed rebuild after its data transaction has been rolled back."""
    if conn.in_transaction:
        raise RuntimeError(
            "Failed rebuild status must be recorded outside the rolled-back "
            "transaction"
        )
    conn.execute("BEGIN IMMEDIATE")
    try:
        exists = conn.execute(
            "SELECT 1 FROM cohort_meta WHERE node_id = ?", (node_id,)
        ).fetchone()
        if not exists:
            conn.rollback()
            return False
        _record_rebuild_status(
            conn, node_id, current_source_generation(conn), "failed", str(error)
        )
        conn.commit()
        return True
    except Exception:
        if conn.in_transaction:
            conn.rollback()
        raise


def _rows_to_dicts(cur):
    cols = [d[0] for d in cur.description]
    return [dict(zip(cols, row)) for row in cur.fetchall()]


def _table_exists(conn, table_name):
    return conn.execute(
        "SELECT 1 FROM sqlite_master WHERE type = 'table' AND name = ?",
        (table_name,),
    ).fetchone() is not None


def _parameter_batch_size(conn, reserved=0):
    limit = conn.getlimit(sqlite3.SQLITE_LIMIT_VARIABLE_NUMBER)
    available = limit - reserved
    if available < 1:
        raise RuntimeError(
            "SQLite variable limit is too small for the cohort query"
        )
    return min(900, available)


def list_members(node_id, conn=None):
    close_after = False
    if conn is None:
        conn = sqlite3.connect(DB)
        close_after = True
    try:
        return [r[0] for r in conn.execute(
            "SELECT learner_id FROM cohort_membership "
            "WHERE node_id = ? AND left_at IS NULL ORDER BY learner_id",
            (node_id,),
        ).fetchall()]
    finally:
        if close_after:
            conn.close()


def list_descendant_learners(node_id, conn):
    """Return all learners in this node OR any descendant.
    Walks the parent_id tree downward.
    """
    node_ids = [node_id]
    frontier = [node_id]
    visited = {node_id}
    while frontier:
        children = []
        batch_size = _parameter_batch_size(conn)
        for start in range(0, len(frontier), batch_size):
            batch = frontier[start:start + batch_size]
            placeholders = ",".join("?" * len(batch))
            rows = conn.execute(
                f"SELECT node_id FROM cohort_meta WHERE parent_id IN "
                f"({placeholders})",
                tuple(batch),
            ).fetchall()
            children.extend(row[0] for row in rows if row[0] not in visited)
        if not children:
            break
        visited.update(children)
        node_ids.extend(children)
        frontier = children

    learners = set()
    batch_size = _parameter_batch_size(conn)
    for start in range(0, len(node_ids), batch_size):
        batch = node_ids[start:start + batch_size]
        placeholders = ",".join("?" * len(batch))
        for row in conn.execute(
            f"SELECT DISTINCT learner_id FROM cohort_membership "
            f"WHERE node_id IN ({placeholders}) AND left_at IS NULL",
            tuple(batch),
        ).fetchall():
            learners.add(row[0])
    return sorted(learners)


def create_node(
    node_id, level, name, parent_id=None, conn=None, *, commit=True,
    allow_legacy_root=False,
):
    """Create a node's identity row. Idempotent — no-op if exists.
    Validates that parent's level matches the expected level ladder.
    Returns True if created, False if already existed.
    """
    if level not in LEVEL_PARENT:
        raise ValueError(f"Unknown level '{level}'. Expected one of {list(LEVEL_PARENT)}")
    expected_parent_level = LEVEL_PARENT[level]
    if expected_parent_level is None and parent_id is not None:
        raise ValueError(f"Level '{level}' must have parent_id=None, got '{parent_id}'")
    if expected_parent_level is not None and parent_id is None:
        allowed_root = (
            allow_legacy_root and node_id == "default_class"
            and level == "class"
        )
        if not allowed_root:
            raise ValueError(
                f"Level '{level}' must have parent_id at level "
                f"'{expected_parent_level}'"
            )

    close_after = False
    if conn is None:
        conn = sqlite3.connect(DB)
        close_after = True
    try:
        if parent_id is not None:
            parent = conn.execute(
                "SELECT level FROM cohort_meta WHERE node_id = ?", (parent_id,)
            ).fetchone()
            if not parent:
                raise ValueError(f"Parent '{parent_id}' not found")
            if parent[0] != expected_parent_level:
                raise ValueError(
                    f"Parent '{parent_id}' has level '{parent[0]}', "
                    f"but level '{level}' expects parent level "
                    f"'{expected_parent_level}'"
                )

        existing = conn.execute(
            "SELECT level, parent_id, name FROM cohort_meta WHERE node_id = ?",
            (node_id,),
        ).fetchone()
        if existing:
            if tuple(existing) == (level, parent_id, name):
                return False
            if (
                allow_legacy_root and node_id == "default_class"
                and level == "class" and existing[0] == level
                and existing[1] is None and existing[2] == name
            ):
                return False
            raise ValueError(
                f"Node '{node_id}' metadata conflict: found "
                f"(level={existing[0]!r}, parent_id={existing[1]!r}, "
                f"name={existing[2]!r}), expected "
                f"(level={level!r}, parent_id={parent_id!r}, name={name!r})"
            )
        conn.execute(
            "INSERT INTO cohort_meta (node_id, level, parent_id, name, created_at) "
            "VALUES (?, ?, ?, ?, ?)",
            (node_id, level, parent_id, name, _now_iso()),
        )
        if commit:
            conn.commit()
        return True
    finally:
        if close_after:
            conn.close()


def add_member(learner_id, node_id, conn=None, *, commit=True):
    close_after = False
    if conn is None:
        conn = sqlite3.connect(DB)
        close_after = True
    try:
        existing = conn.execute(
            "SELECT 1 FROM cohort_membership "
            "WHERE learner_id = ? AND node_id = ? AND left_at IS NULL",
            (learner_id, node_id),
        ).fetchone()
        if existing:
            return False
        conn.execute(
            "INSERT INTO cohort_membership (learner_id, node_id, joined_at) "
            "VALUES (?, ?, ?)",
            (learner_id, node_id, _now_iso()),
        )
        if commit:
            conn.commit()
        return True
    finally:
        if close_after:
            conn.close()


def _fetch_learner_rows(conn, table, learner_ids, *, timestamp_column=None,
                        since=None, order_column=None, descending=False):
    rows = []
    batch_size = _parameter_batch_size(conn, reserved=1 if since is not None else 0)
    for start in range(0, len(learner_ids), batch_size):
        batch = learner_ids[start:start + batch_size]
        placeholders = ",".join("?" * len(batch))
        query = f"SELECT * FROM {table} WHERE learner_id IN ({placeholders})"
        params = list(batch)
        if since is not None:
            query += f" AND {timestamp_column} >= ?"
            params.append(since)
        if order_column:
            direction = " DESC" if descending else ""
            query += f" ORDER BY learner_id, {order_column}{direction}"
        rows.extend(_rows_to_dicts(conn.execute(query, params)))
    return rows


def rebuild_node(node_id, conn=None, days=30, *, commit=True):
    """Recompute rollup for ANY node level. Aggregates from raw attempts
    for all descendant learners. Inserts a new snapshot. Returns (node_id, data_version).

    Raises ValueError if node doesn't exist.

    Set commit=False only when the caller owns an active IMMEDIATE transaction.
    """
    close_after = False
    if conn is None:
        conn = sqlite3.connect(DB)
        close_after = True
    transaction_started = False
    try:
        source_gaps = _mandatory_source_schema_gaps(conn)
        if source_gaps:
            raise CohortSourceIntegrityError(
                "Cannot rebuild cohort from incomplete mandatory sources: "
                + _format_source_generation_trigger_issues(source_gaps)
            )
        if not conn.in_transaction:
            if not commit:
                raise RuntimeError(
                    "commit=False requires a caller-owned active transaction"
                )
            conn.execute("BEGIN IMMEDIATE")
            transaction_started = True

        source_generation = conn.execute(
            "SELECT generation FROM cohort_source_state WHERE singleton_id = 1"
        ).fetchone()[0]
        _record_rebuild_status(
            conn,
            node_id,
            source_generation,
            "started",
            "Rebuild in progress",
        )

        trigger_gaps = _source_generation_trigger_gaps(conn)
        fatal_trigger_gaps = _mandatory_source_generation_trigger_gaps(
            trigger_gaps
        )
        if fatal_trigger_gaps:
            raise CohortTriggerIntegrityError(
                "Cannot rebuild with invalid source-generation triggers: "
                + _format_source_generation_trigger_issues(fatal_trigger_gaps)
            )
        node_meta = conn.execute(
            "SELECT level, name FROM cohort_meta WHERE node_id = ?", (node_id,)
        ).fetchone()
        if not node_meta:
            raise ValueError(f"Node '{node_id}' not found.")

        members = list_descendant_learners(node_id, conn)
        learner_count = len(members)
        mastery_available, _mastery_issues = _mastery_source_availability(
            conn, trigger_gaps
        )
        missing_sources = [] if mastery_available else ["mastery_decision"]
        evidence_provenance = _evidence_provenance_composition(conn, members)
        dv = _data_version()
        now = _now_iso()

        if learner_count == 0:
            conn.execute(
                "INSERT INTO cohort_node "
                "(node_id, data_version, learner_count, active_count, "
                "attempt_count, pass_count, state_distribution, misconception_freq, "
                "threshold_snapshot, source_generation, source_missing, "
                "evidence_provenance, computed_at, computed_from) "
                "VALUES (?, ?, 0, 0, 0, 0, "
                "'{\"needs_human\":0,\"urgent\":0,\"moderate\":0,"
                "\"stable\":0,\"unclassified\":0,\"inactive\":0}', "
                "'{}', '{}', ?, ?, ?, ?, 'live')",
                (
                    node_id, dv, source_generation,
                    json.dumps(missing_sources),
                    json.dumps(evidence_provenance, sort_keys=True),
                    now,
                ),
            )
            _record_rebuild_status(
                conn, node_id, source_generation, "succeeded"
            )
            if commit:
                conn.commit()
            return (node_id, dv)

        since = (datetime.now(timezone.utc) - timedelta(days=days)).isoformat()
        attempts = _fetch_learner_rows(
            conn, "attempt", members, timestamp_column="timestamp",
            since=since, order_column="timestamp",
        )
        events = _fetch_learner_rows(
            conn, "learner_events", members, timestamp_column="timestamp",
            since=since, order_column="timestamp",
        )

        if mastery_available:
            try:
                decisions = _fetch_learner_rows(
                    conn, "mastery_decision", members,
                    order_column="decided_at", descending=True,
                )
            except sqlite3.Error:
                # Optional evidence can fail independently of general rollups.
                # Record it as unavailable instead of turning a failed read
                # into an observed zero-retention result.
                mastery_available = False
                missing_sources = ["mastery_decision"]
                decisions = None
        else:
            # None means the source itself is unavailable; an empty list means
            # the source was available and contained no matching decisions.
            decisions = None

        import sys as _sys
        if str(ROOT) not in _sys.path:
            _sys.path.insert(0, str(ROOT))
        from scripts.cohort_view import summarize_learner, aggregate_class

        by_learner_attempts = defaultdict(list)
        for a in attempts:
            a2 = dict(a)
            a2["is_pass"] = str(a.get("error_type") or "").lower() in ("none", "match")
            by_learner_attempts[a["learner_id"]].append(a2)

        by_learner_events = defaultdict(list)
        for e in events:
            by_learner_events[e["learner_id"]].append(e)

        by_learner_decisions = defaultdict(list)
        if decisions is not None:
            for d in decisions:
                by_learner_decisions[d["learner_id"]].append(d)

        summaries = [
            summarize_learner(
                lid,
                by_learner_attempts.get(lid, []),
                by_learner_events.get(lid, []),
                (
                    by_learner_decisions.get(lid, [])
                    if decisions is not None else None
                ),
            )
            for lid in members
        ]
        agg = aggregate_class(summaries, days)

        active_count = agg["n_learners_active"]
        attempt_count = len(attempts)
        pass_count = sum(1 for a in attempts
                         if str(a.get("error_type") or "").lower() in ("none", "match"))

        state_dist = {
            "needs_human": len(agg["needs_human_learners"]),
            "urgent": len(agg["urgent_learners"]),
            "moderate": len(agg["moderate_learners"]),
            "stable": len(agg["stable_learners"]),
            "unclassified": len(agg.get("unclassified_learners", [])),
            "inactive": agg["n_learners_inactive"],
        }

        miscon_learners = defaultdict(set)
        miscon_errors = Counter()
        for lid, alist in by_learner_attempts.items():
            for a in alist:
                mid = a.get("misconception_id")
                if mid:
                    miscon_learners[mid].add(lid)
                    miscon_errors[mid] += 1

        miscon_freq = {
            mid: {"learners": len(learners), "errors": miscon_errors[mid]}
            for mid, learners in miscon_learners.items()
        }

        threshold_snapshot = dict(agg["thresholds"])
        threshold_snapshot["window_days"] = days

        conn.execute(
            "INSERT INTO cohort_node "
            "(node_id, data_version, learner_count, active_count, "
            "attempt_count, pass_count, state_distribution, misconception_freq, "
            "threshold_snapshot, source_generation, source_missing, "
            "computed_at, computed_from) "
            "VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, 'live')",
            (
                node_id, dv, learner_count, active_count,
                attempt_count, pass_count,
                json.dumps(state_dist, sort_keys=True),
                json.dumps(miscon_freq, sort_keys=True),
                json.dumps(threshold_snapshot, sort_keys=True),
                source_generation,
                json.dumps(missing_sources),
                now,
            ),
        )
        conn.execute(
            "UPDATE cohort_node SET evidence_provenance = ? "
            "WHERE node_id = ? AND data_version = ?",
            (
                json.dumps(evidence_provenance, sort_keys=True),
                node_id,
                dv,
            ),
        )
        _record_rebuild_status(
            conn, node_id, source_generation, "succeeded"
        )
        if commit:
            conn.commit()
        return (node_id, dv)
    except Exception as exc:
        if transaction_started and conn.in_transaction:
            conn.rollback()
            try:
                record_rebuild_failure(conn, node_id, exc)
            except Exception as status_error:
                raise RuntimeError(
                    f"Rebuild failed for {node_id!r} ({exc}); additionally "
                    f"could not persist failure status ({status_error})"
                ) from exc
        raise
    finally:
        if close_after:
            conn.close()


def rebuild_class_node(node_id, conn=None, days=30, *, commit=True):
    """Backward-compat wrapper. Calls rebuild_node. Level must be 'class'."""
    close_after = False
    if conn is None:
        conn = sqlite3.connect(DB)
        close_after = True
    try:
        source_gaps = _mandatory_source_schema_gaps(conn)
        if source_gaps:
            raise CohortSourceIntegrityError(
                "Cannot rebuild cohort from incomplete mandatory sources: "
                + _format_source_generation_trigger_issues(source_gaps)
            )
        row = conn.execute(
            "SELECT level FROM cohort_meta WHERE node_id = ?", (node_id,)
        ).fetchone()
        if not row:
            raise ValueError(f"Node '{node_id}' not found.")
        if row[0] != "class":
            raise ValueError(f"rebuild_class_node expects level='class', got '{row[0]}'")
        return rebuild_node(node_id, conn=conn, days=days, commit=commit)
    finally:
        if close_after:
            conn.close()


def rebuild_cascade(node_id, conn=None, days=30, *, commit=True):
    """Rebuild node_id, then walk up the parent chain and rebuild each ancestor.
    Returns list of (node_id, data_version) in bottom-up order.
    """
    close_after = False
    if conn is None:
        conn = sqlite3.connect(DB)
        close_after = True
    try:
        results = []
        current = node_id
        while current:
            results.append(
                rebuild_node(current, conn=conn, days=days, commit=commit)
            )
            row = conn.execute(
                "SELECT parent_id FROM cohort_meta WHERE node_id = ?", (current,)
            ).fetchone()
            current = row[0] if row else None
        return results
    finally:
        if close_after:
            conn.close()


def _evidence_eligibility_policy(eligible_attempt_count=None):
    return {
        "policy_version": EVIDENCE_ELIGIBILITY_POLICY_VERSION,
        "eligible_provenance": ["real_learner"],
        "separate_provenance": ["development", "synthetic"],
        "excluded_provenance": [
            "legacy_unverified", "unknown", "malformed",
        ],
        "eligible_attempt_count": eligible_attempt_count,
    }


def _evidence_provenance_composition(conn, learner_ids):
    """Return observed provenance and its versioned eligibility treatment."""
    totals = {
        "real_learner": 0,
        "development": 0,
        "synthetic": 0,
        "legacy_unverified": 0,
        "unknown": 0,
        "malformed": 0,
    }

    def summary(attempt_count):
        return {
            "attempt_count": attempt_count,
            "counts": totals,
            "scope": "recorded_attempt_evidence",
            "eligibility_policy_version": EVIDENCE_ELIGIBILITY_POLICY_VERSION,
            "evidence_eligibility": _evidence_eligibility_policy(
                totals["real_learner"]
            ),
        }
    if not learner_ids:
        return summary(0)
    rows = []
    chunk_size = 10
    for offset in range(0, len(learner_ids), chunk_size):
        chunk = learner_ids[offset:offset + chunk_size]
        placeholders = ", ".join("?" for _ in chunk)
        rows.extend(
            conn.execute(
                f"SELECT evidence_json FROM attempt "
                f"WHERE learner_id IN ({placeholders})",
                tuple(chunk),
            ).fetchall()
        )
    attempt_count = len(rows)
    for row in rows:
        evidence_json = row[0]
        if evidence_json is None or evidence_json == "":
            totals["legacy_unverified"] += 1
            continue
        try:
            evidence = json.loads(
                evidence_json, object_pairs_hook=_unique_json_object
            )
            if not isinstance(evidence, dict):
                totals["malformed"] += 1
                continue
        except (TypeError, json.JSONDecodeError, ValueError):
            totals["malformed"] += 1
            continue
        if "_methodmarker" not in evidence:
            totals["legacy_unverified"] += 1
            continue
        metadata = evidence.get("_methodmarker")
        if not isinstance(metadata, dict):
            totals["malformed"] += 1
            continue
        schema_version = metadata.get("schema_version")
        if type(schema_version) is not int or schema_version != 1:
            totals["malformed"] += 1
            continue
        provenance = metadata.get("source_provenance")
        if not isinstance(provenance, str):
            totals["malformed"] += 1
            continue
        if provenance in _ELIGIBLE_EVIDENCE_PROVENANCE | _SEPARATE_EVIDENCE_PROVENANCE:
            totals[provenance] += 1
        elif provenance == "legacy_unverified":
            totals["legacy_unverified"] += 1
        elif provenance is None or provenance == "unknown":
            totals["unknown"] += 1
        else:
            totals["unknown"] += 1
    return summary(attempt_count)


def get_node(node_id, data_version=None, conn=None):
    """Read the latest (or specific) snapshot. Returns dict with parsed JSON, or None."""
    close_after = False
    if conn is None:
        db_path = Path(DB).resolve()
        if not db_path.is_file():
            return None
        conn = sqlite3.connect(
            db_path.as_uri() + "?mode=ro",
            uri=True,
            isolation_level=None,
        )
        conn.row_factory = sqlite3.Row
        close_after = True
    read_transaction_started = False
    try:
        if not conn.in_transaction:
            conn.execute("BEGIN")
            read_transaction_started = True
        if data_version:
            cur = conn.execute(
                "SELECT * FROM cohort_node WHERE node_id = ? AND data_version = ?",
                (node_id, data_version),
            )
        else:
            cur = conn.execute(
                "SELECT * FROM cohort_node WHERE node_id = ? "
                "ORDER BY computed_at DESC LIMIT 1",
                (node_id,),
            )
        row = cur.fetchone()
        if not row:
            return None
        if hasattr(row, "keys"):
            d = dict(row)
        else:
            cols = [c[0] for c in cur.description]
            d = dict(zip(cols, row))
        current_generation = current_source_generation(conn)
        snapshot_generation = d.get("source_generation")
        trigger_gaps = _source_generation_trigger_gaps(conn)
        mandatory_tracking_gaps = _mandatory_source_generation_trigger_gaps(
            trigger_gaps
        )
        rebuild_status = get_rebuild_status(conn, node_id)
        journal_evidence = _journal_freshness_evidence(
            conn,
            node_id,
            snapshot_data_version=d.get("data_version"),
            snapshot_generation=snapshot_generation,
        )
        d["current_source_generation"] = current_generation
        d["source_tracking_gaps"] = trigger_gaps
        d["journal_freshness"] = journal_evidence
        d["freshness_status"] = _snapshot_freshness_status(
            snapshot_generation, current_generation,
            source_tracking_complete=not mandatory_tracking_gaps,
            rebuild_status=rebuild_status,
            journal_evidence=journal_evidence,
        )


        if rebuild_status:
            d["last_rebuild_status"] = rebuild_status["status"]
            d["last_rebuild_attempted_at"] = rebuild_status["attempted_at"]
            d["last_rebuild_error"] = rebuild_status["error"]
        else:
            d["last_rebuild_status"] = "unknown"
        for col in (
            "state_distribution", "misconception_freq", "threshold_snapshot",
            "source_missing",
        ):
            try:
                default = "[]" if col == "source_missing" else "{}"
                if col == "state_distribution":
                    d[col] = json.loads(
                        d.get(col) or default,
                        object_pairs_hook=_unique_json_object,
                    )
                else:
                    d[col] = json.loads(d.get(col) or default)
            except (json.JSONDecodeError, ValueError):
                d[col] = (
                    None if col in ("source_missing", "state_distribution")
                    else {}
                )
            if col == "source_missing" and not isinstance(d[col], list):
                d[col] = None
        if (
            d.get("source_generation") is None
            or not isinstance(d.get("source_missing"), list)
        ):
            d["source_missing"] = None
        snapshot_missing = (
            None if d["source_missing"] is None
            else list(d["source_missing"])
        )
        mastery_available, mastery_issues = _mastery_source_availability(
            conn, trigger_gaps
        )
        optional_trigger_gaps = trigger_gaps.get("mastery_decision", [])
        mastery_was_captured = (
            snapshot_missing is not None
            and "mastery_decision" not in snapshot_missing
        )
        d["snapshot_source_missing"] = snapshot_missing
        d["snapshot_source_coverage_status"] = (
            "unknown" if snapshot_missing is None else
            "incomplete" if snapshot_missing else "complete"
        )
        d["current_source_availability"] = {
            "mastery_decision": {
                "status": "available" if mastery_available else "unavailable",
                "issues": mastery_issues,
            }
        }
        if snapshot_missing is not None:
            current_missing = [] if mastery_available else ["mastery_decision"]
            d["source_missing"] = sorted(
                set(snapshot_missing) | set(current_missing)
            )
        d["source_coverage_status"] = (
            "unknown" if d["source_missing"] is None else
            "incomplete" if d["source_missing"] else "complete"
        )
        stored_provenance = d.get("evidence_provenance")
        if isinstance(stored_provenance, str) and stored_provenance:
            try:
                parsed_provenance = json.loads(
                    stored_provenance,
                    object_pairs_hook=_unique_json_object,
                )
            except (json.JSONDecodeError, TypeError, ValueError):
                parsed_provenance = None
            if isinstance(parsed_provenance, dict):
                d["evidence_provenance"] = parsed_provenance
            else:
                d["evidence_provenance"] = {
                    "attempt_count": None,
                    "counts": None,
                    "scope": "recorded_attempt_evidence",
                    "status": "unavailable",
                    "detail": "snapshot provenance metadata is malformed",
                }
        elif isinstance(stored_provenance, dict):
            d["evidence_provenance"] = stored_provenance
        else:
            d["evidence_provenance"] = {
                "attempt_count": None,
                "counts": None,
                "scope": "recorded_attempt_evidence",
                "status": "unavailable",
                "detail": "snapshot provenance is unavailable",
            }
        d["evidence_eligibility_policy_version"] = (
            EVIDENCE_ELIGIBILITY_POLICY_VERSION
        )
        d["evidence_eligibility"] = (
            d["evidence_provenance"].get("evidence_eligibility")
            if isinstance(d.get("evidence_provenance"), dict)
            else _evidence_eligibility_policy()
        ) or _evidence_eligibility_policy()

        distribution = d.get("state_distribution")
        distribution_issues = _snapshot_state_distribution_issues(
            distribution, d.get("learner_count"), d.get("active_count")
        )
        d["classification_validation_issues"] = distribution_issues
        distribution_valid = not distribution_issues
        active = d.get("active_count")
        learner_count = d.get("learner_count")
        inactive = (
            learner_count - active
            if type(learner_count) is int and type(active) is int
            and 0 <= active <= learner_count else None
        )
        snapshot_unknown = (
            distribution.get("unclassified")
            if distribution_valid else None
        )
        snapshot_with_evidence = (
            active - snapshot_unknown
            if type(active) is int and type(snapshot_unknown) is int else None
        )
        if not mastery_was_captured or not mastery_available:
            mastery_coverage_status = "unavailable"
        elif not distribution_valid:
            mastery_coverage_status = "unknown"
        elif active == 0 or snapshot_with_evidence == 0:
            mastery_coverage_status = "unavailable"
        elif snapshot_unknown:
            mastery_coverage_status = "partial"
        else:
            mastery_coverage_status = "complete"
        d["mastery_evidence_coverage"] = {
            "status": mastery_coverage_status,
            "active_learners": active if type(active) is int else None,
            "learners_with_qualifying_evidence": (
                snapshot_with_evidence
                if mastery_was_captured and mastery_available
                and distribution_valid else None
            ),
            "learners_without_qualifying_evidence": (
                snapshot_unknown
                if mastery_was_captured and mastery_available
                and distribution_valid else None
            ),
        }
        d["mastery_metric_status"] = {
            "complete": "available",
            "partial": "partial",
        }.get(mastery_coverage_status, "unavailable")
        d["mastery_freshness_status"] = (
            d["freshness_status"]
            if mastery_available and mastery_was_captured
            else "unavailable"
        )

        if not distribution_valid:
            d["state_distribution"] = None
            d["classification_status"] = "unavailable"
            d["classification_unavailable_reason"] = (
                "stored state_distribution is invalid: "
                + "; ".join(distribution_issues)
            )
        elif not mastery_was_captured or not mastery_available:
            d["state_distribution"] = {
                "unclassified": active if type(active) is int else None,
                "inactive": inactive,
            }
            d["classification_status"] = "unavailable"
            d["classification_unavailable_reason"] = (
                "mastery/retention evidence is unavailable for this snapshot"
            )
        elif snapshot_unknown and snapshot_with_evidence:
            d["classification_status"] = "partial"
        elif snapshot_unknown:
            d["classification_status"] = "unavailable"
            d["classification_unavailable_reason"] = (
                "no learners have qualifying mastery/retention evidence"
            )
        else:
            d["classification_status"] = "available"
        return d
    except Exception:
        if read_transaction_started and conn.in_transaction:
            conn.rollback()
        raise
    finally:
        if read_transaction_started and conn.in_transaction:
            conn.commit()
        if close_after:
            conn.close()


def get_ancestors(node_id, conn=None):
    """Return list of ancestor node_ids from immediate parent up to root."""
    close_after = False
    if conn is None:
        db_path = Path(DB).resolve()
        if not db_path.is_file():
            return []
        conn = sqlite3.connect(
            db_path.as_uri() + "?mode=ro",
            uri=True,
            isolation_level=None,
        )
        close_after = True
    try:
        ancestors = []
        current = node_id
        while True:
            row = conn.execute(
                "SELECT parent_id FROM cohort_meta WHERE node_id = ?", (current,)
            ).fetchone()
            if not row or not row[0]:
                break
            ancestors.append(row[0])
            current = row[0]
        return ancestors
    finally:
        if close_after:
            conn.close()
