"""
Learner store (SQLite).

Holds the persistent learner state that survives across sessions:
  learner, session, attempt, mastery

Public:
    open_store(path)                    -> LearnerStore
    LearnerStore.load_learner(id)       -> dict
    LearnerStore.save_attempt(...)      -> None
    LearnerStore.recompute_mastery(id, skill_id) -> str
    LearnerStore.get_mastery(id, skill) -> dict
    LearnerStore.start_session(...)     -> str  (session_id)
    LearnerStore.end_session(session_id) -> None

Mastery criteria (from N08, locked):
  3 correct out of 4 attempts, matching structure type, on two
  separate sittings within 14 days, on unseen items only.
"""
import json
import sqlite3
import threading
_SQLITE_LOCK = threading.RLock()
import uuid
from datetime import datetime, timezone, timedelta
from pathlib import Path
from typing import Optional


LEARNING_PROVENANCE = frozenset({
    "real_learner", "development", "synthetic", "unknown",
})
_ATTEMPT_METADATA_KEY = "_methodmarker"


def _unique_evidence_object(pairs):
    result = {}
    for key, value in pairs:
        if key in result:
            raise ValueError("duplicate evidence key")
        result[key] = value
    return result


def classify_attempt_provenance(evidence_json: Optional[str]) -> str:
    """Classify recorded origin only; this says nothing about assistance or validity."""
    if evidence_json is None or evidence_json == "":
        return "legacy_unverified"
    try:
        evidence = json.loads(evidence_json, object_pairs_hook=_unique_evidence_object)
    except (TypeError, ValueError, RecursionError):
        return "malformed"
    if not isinstance(evidence, dict):
        return "malformed"
    if _ATTEMPT_METADATA_KEY not in evidence:
        return "legacy_unverified"
    metadata = evidence[_ATTEMPT_METADATA_KEY]
    if not isinstance(metadata, dict):
        return "malformed"
    version = metadata.get("schema_version")
    if type(version) is not int or version != 1:
        return "malformed"
    provenance = metadata.get("source_provenance")
    if not isinstance(provenance, str):
        return "malformed"
    if provenance in LEARNING_PROVENANCE or provenance == "legacy_unverified":
        return provenance
    return "unknown"


def provenance_from_evidence_json(evidence_json: Optional[str]) -> str:
    """Return a versioned origin, or unknown on unverified historical data."""
    provenance = classify_attempt_provenance(evidence_json)
    return provenance if provenance in LEARNING_PROVENANCE else "unknown"


SCHEMA = """
CREATE TABLE IF NOT EXISTS learner (
    learner_id TEXT PRIMARY KEY,
    created_at TEXT NOT NULL,
    last_seen TEXT NOT NULL
);

CREATE TABLE IF NOT EXISTS session (
    session_id TEXT PRIMARY KEY,
    learner_id TEXT NOT NULL,
    started_at TEXT NOT NULL,
    ended_at TEXT,
    skill_id TEXT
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

CREATE TABLE IF NOT EXISTS mastery (
    learner_id TEXT NOT NULL,
    skill_id TEXT NOT NULL,
    mastery_state TEXT NOT NULL,
    sittings_passed INTEGER NOT NULL DEFAULT 0,
    last_sitting_at TEXT,
    updated_at TEXT NOT NULL,
    PRIMARY KEY (learner_id, skill_id)
);

CREATE INDEX IF NOT EXISTS idx_attempt_learner_skill
    ON attempt (learner_id, skill_id, timestamp);

CREATE INDEX IF NOT EXISTS idx_mastery_learner
    ON mastery (learner_id);

CREATE TABLE IF NOT EXISTS tutor_discovery (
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
);
CREATE INDEX IF NOT EXISTS idx_discovery_pattern
    ON tutor_discovery(skill_id, pattern_description);
CREATE INDEX IF NOT EXISTS idx_discovery_status
    ON tutor_discovery(status, times_seen DESC);



CREATE TABLE IF NOT EXISTS intervention (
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
);
CREATE INDEX IF NOT EXISTS idx_intervention_learner_skill
    ON intervention (learner_id, skill_id, applied_at DESC);

CREATE TABLE IF NOT EXISTS outcome (
    outcome_id           TEXT PRIMARY KEY,
    intervention_id      TEXT NOT NULL,
    learner_id           TEXT NOT NULL,
    measured_at          TEXT NOT NULL,
    measurement_kind     TEXT NOT NULL,
    result               TEXT NOT NULL,
    days_since           INTEGER,
    evidence             TEXT NOT NULL DEFAULT '{}'
);
CREATE INDEX IF NOT EXISTS idx_outcome_intervention
    ON outcome (intervention_id);
"""


def _now() -> str:
    return datetime.now(timezone.utc).isoformat()


class LearnerStoreStorageError(RuntimeError):
    """A learner-store write failed and must not be reported as successful."""


class LearnerStore:
    def __init__(self, db_path: Path, *, initialize_schema: bool = True):
        self.db_path = Path(db_path)
        self.db_path.parent.mkdir(parents=True, exist_ok=True)
        if initialize_schema:
            self.conn = sqlite3.connect(str(self.db_path), check_same_thread=False)
        else:
            if not self.db_path.is_file():
                raise LearnerStoreStorageError(
                    f"Production LearnerStore database does not exist: {self.db_path}"
                )
            uri = self.db_path.resolve().as_uri() + "?mode=rw"
            try:
                self.conn = sqlite3.connect(
                    uri, uri=True, check_same_thread=False
                )
            except sqlite3.Error as exc:
                raise LearnerStoreStorageError(
                    f"Cannot open production LearnerStore database: {exc}"
                ) from exc
        self.conn.row_factory = sqlite3.Row
        if initialize_schema:
            self.conn.executescript(SCHEMA)
            self.conn.commit()
            cols = {r["name"] for r in self.conn.execute(
                "PRAGMA table_info(attempt)"
            ).fetchall()}
            if "evidence_json" not in cols:
                self.conn.execute(
                    "ALTER TABLE attempt ADD COLUMN evidence_json TEXT"
                )
                self.conn.commit()
                print("[migration] added attempt.evidence_json")
            if "question_id" not in cols:
                self.conn.execute(
                    "ALTER TABLE attempt ADD COLUMN question_id TEXT"
                )
                self.conn.commit()
                print("[migration] added attempt.question_id")
        self.discoveries = DiscoveryStore(self.conn)
        self.interventions = InterventionStore(self.conn, lock=_SQLITE_LOCK)

    # ---------- learner ----------

    def load_learner(self, learner_id: str) -> dict:
        row = self.conn.execute(
            "SELECT * FROM learner WHERE learner_id = ?", (learner_id,)
        ).fetchone()
        now = _now()
        if row is None:
            self.conn.execute(
                "INSERT INTO learner (learner_id, created_at, last_seen) "
                "VALUES (?, ?, ?)", (learner_id, now, now)
            )
            self.conn.commit()
            return {"learner_id": learner_id, "created_at": now,
                    "last_seen": now, "is_new": True}
        self.conn.execute(
            "UPDATE learner SET last_seen = ? WHERE learner_id = ?",
            (now, learner_id)
        )
        self.conn.commit()
        return {**dict(row), "is_new": False}

    # ---------- session ----------

    def start_session(self, learner_id: str, skill_id: str,
                      session_id: Optional[str] = None) -> str:
        if session_id is None:
            session_id = "sess_" + uuid.uuid4().hex[:12]
        self.conn.execute(
            "INSERT INTO session (session_id, learner_id, started_at, skill_id) "
            "VALUES (?, ?, ?, ?)",
            (session_id, learner_id, _now(), skill_id)
        )
        self.conn.commit()
        return session_id

    def end_session(self, session_id: str) -> None:
        self.conn.execute(
            "UPDATE session SET ended_at = ? WHERE session_id = ?",
            (_now(), session_id)
        )
        self.conn.commit()

    # ---------- attempt ----------

    def log_event(self, learner_id, skill_id, question_id, event_type, notes="",
                  session_id=None, event_id=None):
        """Log a behavioral event (manual variant, skip, quit, homework, etc.)."""
        import uuid as _uuid
        from datetime import datetime as _dt, timezone as _tz
        if event_id is None:
            event_id = f"evt_{_uuid.uuid4().hex[:12]}"
        if not isinstance(event_id, str) or not event_id.strip():
            return False
        expected = (learner_id, skill_id, question_id, event_type, notes, session_id)
        with _SQLITE_LOCK:
            if self.conn.in_transaction:
                return False
            try:
                self.conn.execute("BEGIN IMMEDIATE")
                existing = self.conn.execute(
                    "SELECT learner_id, skill_id, question_id, event_type, notes, "
                    "session_id FROM learner_events WHERE event_id = ?",
                    (event_id,),
                ).fetchone()
                if existing is not None:
                    same_event = tuple(existing) == expected
                    self.conn.rollback()
                    return same_event
                self.conn.execute(
                    "INSERT INTO learner_events "
                    "(event_id, learner_id, skill_id, question_id, event_type, "
                    "timestamp, notes, session_id) VALUES (?, ?, ?, ?, ?, ?, ?, ?)",
                    (event_id, learner_id, skill_id, question_id, event_type,
                     _dt.now(_tz.utc).isoformat(), notes, session_id),
                )
                self.conn.commit()
                return True
            except Exception as original_exc:
                if self.conn.in_transaction:
                    self.conn.rollback()
                raise LearnerStoreStorageError(
                    f"Could not persist learner event {event_id}"
                ) from original_exc

    def save_attempt(self, session_id: str, learner_id: str, skill_id: str,
                     response: str, diagnosis_rule_id: str,
                     misconception_id: Optional[str],
                     hint_level: Optional[str],
                     error_type: str,
                     evidence: Optional[dict] = None,
                     question_id: Optional[str] = None,
                     provenance: str = "unknown",
                     attempt_id: Optional[str] = None) -> str:
        """Persist an immutable attempt, idempotently when an ID is supplied.

        Provenance is explicit and defaults to unknown. The CLI does not
        attest that a learner is real. A retry using the same persisted ID and
        identical facts returns that ID; reusing it for different facts fails.
        """
        if not isinstance(provenance, str) or provenance not in LEARNING_PROVENANCE:
            raise ValueError("provenance must be one of the supported tiers")
        if evidence is not None and not isinstance(evidence, dict):
            raise TypeError("evidence must be a dictionary or None")

        if attempt_id is None:
            attempt_id = "att_" + uuid.uuid4().hex
        elif not isinstance(attempt_id, str) or not attempt_id.strip():
            raise ValueError("attempt_id must be a non-empty string")
        payload = dict(evidence or {})
        metadata = payload.get(_ATTEMPT_METADATA_KEY)
        if not isinstance(metadata, dict):
            metadata = {}
        payload[_ATTEMPT_METADATA_KEY] = {
            **metadata,
            "schema_version": 1,
            "source_provenance": provenance,
        }
        evidence_json = json.dumps(
            payload, default=str, ensure_ascii=False, sort_keys=True
        )
        values = (
            session_id, learner_id, skill_id, response, diagnosis_rule_id,
            misconception_id, hint_level, error_type, evidence_json,
            question_id,
        )
        with _SQLITE_LOCK:
            if self.conn.in_transaction:
                raise RuntimeError("cannot save an attempt inside another transaction")
            self.conn.execute("BEGIN IMMEDIATE")
            try:
                existing = self.conn.execute(
                    "SELECT session_id, learner_id, skill_id, response, "
                    "diagnosis_rule_id, misconception_id, hint_level, "
                    "error_type, evidence_json, question_id "
                    "FROM attempt WHERE attempt_id = ?",
                    (attempt_id,),
                ).fetchone()
                if existing is not None:
                    if tuple(existing) != values:
                        raise ValueError(
                            "attempt_id already records different learning evidence"
                        )
                    self.conn.rollback()
                    return attempt_id

                self.conn.execute(
                    "INSERT INTO attempt "
                    "(attempt_id, session_id, learner_id, skill_id, timestamp, "
                    " response, diagnosis_rule_id, misconception_id, hint_level, "
                    " error_type, evidence_json, question_id) "
                    "VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)",
                    (attempt_id, *values[:3], _now(), *values[3:]),
                )
                self.conn.commit()
            except BaseException:
                if self.conn.in_transaction:
                    self.conn.rollback()
                raise
        return attempt_id

    def get_attempt_provenance(self, attempt_id: str) -> str:
        row = self.conn.execute(
            "SELECT evidence_json FROM attempt WHERE attempt_id = ?",
            (attempt_id,),
        ).fetchone()
        if row is None:
            raise ValueError("no such attempt")
        return provenance_from_evidence_json(row[0])

    # ---------- mastery ----------

    def get_mastery(self, learner_id: str, skill_id: str) -> dict:
        row = self.conn.execute(
            "SELECT * FROM mastery WHERE learner_id = ? AND skill_id = ?",
            (learner_id, skill_id)
        ).fetchone()
        if row is None:
            return {"learner_id": learner_id, "skill_id": skill_id,
                    "mastery_state": MasteryState.NOT_STARTED.value,
                    "sittings_passed": 0, "last_sitting_at": None}
        return dict(row)

    def recompute_mastery(self, learner_id: str, skill_id: str) -> str:
        """
        Apply the N08 mastery criteria to the stored attempts.

        3 correct out of 4 within a single sitting (session).
        2 sittings within 14 days.
        """
        # Get all sessions for this learner + skill, ordered by time
        sessions = self.conn.execute(
            "SELECT session_id, started_at FROM session "
            "WHERE learner_id = ? AND skill_id = ? "
            "ORDER BY started_at", (learner_id, skill_id)
        ).fetchall()

        sittings_passed = []
        for s in sessions:
            rows = self.conn.execute(
                "SELECT error_type FROM attempt "
                "WHERE session_id = ? ORDER BY timestamp", (s["session_id"],)
            ).fetchall()
            correct = sum(1 for r in rows if r["error_type"] == "none")
            total = len(rows)
            # A passing sitting requires at least 3 correct out of 4
            # attempts.  The 4-attempt threshold is the stored evidence
            # contract used by the tutor's mastery policy.
            if total >= 4 and correct >= 3:
                sittings_passed.append(s["started_at"])

        # Compute state
        state = MasteryState.NOT_STARTED.value
        last_sitting = None
        if sittings_passed:
            # Check the 14-day window between the two most recent passed sittings
            if len(sittings_passed) >= 2:
                try:
                    t2 = datetime.fromisoformat(sittings_passed[-1])
                    t1 = datetime.fromisoformat(sittings_passed[-2])
                    if (t2 - t1) <= timedelta(days=14):
                        state = MasteryState.MASTERED.value
                    else:
                        state = MasteryState.NEAR_MASTERY.value
                except Exception:
                    state = MasteryState.NEAR_MASTERY.value
            else:
                state = MasteryState.NEAR_MASTERY.value
            last_sitting = sittings_passed[-1]
        else:
            any_attempt = self.conn.execute(
                "SELECT COUNT(*) as n FROM attempt "
                "WHERE learner_id = ? AND skill_id = ?",
                (learner_id, skill_id)
            ).fetchone()
            if any_attempt and any_attempt["n"] > 0:
                state = MasteryState.PRACTISING.value

        self.conn.execute(
            "INSERT INTO mastery "
            "(learner_id, skill_id, mastery_state, sittings_passed, "
            " last_sitting_at, updated_at) "
            "VALUES (?, ?, ?, ?, ?, ?) "
            "ON CONFLICT(learner_id, skill_id) DO UPDATE SET "
            "  mastery_state = excluded.mastery_state, "
            "  sittings_passed = excluded.sittings_passed, "
            "  last_sitting_at = excluded.last_sitting_at, "
            "  updated_at = excluded.updated_at",
            (learner_id, skill_id, state, len(sittings_passed),
             last_sitting, _now())
        )
        self.conn.commit()
        return state

    def has_completed(self, learner_id: str, question_id: str) -> bool:
        """Return True if the learner has ever answered this question
        correctly (error_type = 'none')."""
        try:
            row = self.conn.execute(
                "SELECT COUNT(*) AS n FROM attempt "
                "WHERE learner_id = ? AND question_id = ? "
                "AND error_type = 'none'",
                (learner_id, question_id),
            ).fetchone()
        except sqlite3.Error as exc:
            raise LearnerStoreStorageError(
                "Could not query completed learner attempts"
            ) from exc
        return bool(row and row["n"] > 0)

    def last_correct_answer(self, learner_id: str, question_id: str):
        """Return the learner's own answer to this question, or None."""
        try:
            row = self.conn.execute(
                "SELECT response FROM attempt "
                "WHERE learner_id = ? AND question_id = ? "
                "AND error_type = 'none' "
                "ORDER BY timestamp DESC LIMIT 1",
                (learner_id, question_id),
            ).fetchone()
        except sqlite3.Error as exc:
            raise LearnerStoreStorageError(
                "Could not query the learner's last correct answer"
            ) from exc
        return row["response"] if row else None

    def close(self):
        self.conn.close()


# Import here to avoid circular import in tests
from .schemas import MasteryState
from .discovery_store import DiscoveryStore
from .intervention_store import InterventionStore


def open_store(path: Path) -> LearnerStore:
    """Open the low-level/test LearnerStore fixture.

    This constructor remains available for isolated tests and synthetic fixtures.
    Production entrypoints must use open_production_store(), which verifies the
    central versioned schema before opening the SQLite store.
    """
    from .schema_migrations import apply_schema_migrations

    store = LearnerStore(path)
    if str(store.db_path) == ":memory:":
        return store
    try:
        apply_schema_migrations(store.db_path)
    except Exception:
        store.close()
        raise
    return store


def open_test_store(path: Path) -> LearnerStore:
    """Explicit alias for temporary or synthetic low-level store fixtures."""
    return open_store(path)


def open_production_store(path: Path) -> LearnerStore:
    """Open a supported production store only after schema verification."""
    from .schema_migrations import require_tutor_schema

    require_tutor_schema(path)
    return LearnerStore(path, initialize_schema=False)
