"""Durable journal foundation for cohort rebuild coordination.

The SQLite journal has a separately stored head file. Each event commits before
the head is atomically advanced; a mismatch is an error, never a valid prefix.
The files share a storage failure domain, so correlated rollback or loss of both
files is not detectable. Windows deployments require local fixed NTFS storage
and a parent directory ACL that permits changes only to the service identity
(plus SYSTEM/administrators) and prevents other principals from replacing the
files. This ACL requirement is an operational precondition, not runtime-verified;
Python's 0600 mode is not a Windows ACL. POSIX parent directories that are
group/world writable are rejected; the owner is still trusted.

Journal writers use rollback-journal mode and synchronous=FULL. The default
Windows SQLite VFS uses FlushFileBuffers for SQLite sync requests; guarantees
still depend on the OS, filesystem, controller, and device honoring flushes.
Head updates flush the temporary file before atomic replacement; Windows uses
MOVEFILE_WRITE_THROUGH and POSIX also syncs the containing directory.
Creating a journal or provisioning a database identity is explicit. Readers
never create or repair missing or invalid journal state. SUCCEEDED recording is
disabled until an authorized coordinator can verify committed database rows.
"""
import ctypes
import errno
import hashlib
import json
import os
import sqlite3
import stat
import threading
import time
import uuid
from contextlib import contextmanager
from datetime import datetime, timezone
from pathlib import Path

if os.name == "nt":
    import msvcrt
else:
    import fcntl


JOURNAL_SCHEMA_VERSION = 2
IDENTITY_SCHEMA_VERSION = 1
IDENTITY_TABLE = "mm_cohort_database_identity"
LOCK_SUFFIX = ".lock"
HEAD_SUFFIX = ".head"
_LOCK_BYTE_OFFSET = 512
_LOCK_TOKEN_LENGTH = 37
_GENESIS_CHECKSUM = "0" * 64
_HASH_DOMAIN = b"methodmarker-cohort-rebuild-journal:v1\n"
_HEAD_DOMAIN = b"methodmarker-cohort-rebuild-head:v1\n"
_THREAD_LOCKS = {}
_THREAD_LOCKS_GUARD = threading.Lock()

class CohortJournalError(RuntimeError):
    """Base error for journal setup, validation, and persistence failures."""


class JournalMissingError(CohortJournalError):
    pass


class JournalUnreadableError(CohortJournalError):
    pass


class JournalWriteError(CohortJournalError):
    pass


class JournalRollbackError(JournalWriteError):
    def __init__(self, operation, operation_error, rollback_error):
        self.operation_error = operation_error
        self.rollback_error = rollback_error
        super().__init__(
            f"{operation} failed: {operation_error}; rollback also failed: "
            f"{rollback_error}"
        )


class JournalCorruptError(CohortJournalError):
    pass


class JournalVersionError(CohortJournalError):
    pass


class JournalHeadError(JournalCorruptError):
    pass


class JournalHeadMissingError(JournalHeadError):
    pass


class DatabaseIdentityError(CohortJournalError):
    pass


class JournalLockError(CohortJournalError):
    pass


class JournalLockTimeout(JournalLockError):
    pass


class UnresolvedRunError(CohortJournalError):
    pass


class UnsupportedStorageError(CohortJournalError):
    pass


def _utc_now():
    return datetime.now(timezone.utc).isoformat(timespec="microseconds").replace(
        "+00:00", "Z"
    )


def _canonical_json(value):
    return json.dumps(
        value,
        sort_keys=True,
        separators=(",", ":"),
        ensure_ascii=False,
        allow_nan=False,
    )


def _reject_nonfinite_json(value):
    raise ValueError(f"Non-finite JSON value is forbidden: {value}")


def _canonical_uuid(value, label):
    if not isinstance(value, str):
        raise ValueError(f"{label} must be a UUID string")
    try:
        normalized = str(uuid.UUID(value))
    except (ValueError, AttributeError, TypeError) as exc:
        raise ValueError(f"{label} must be a valid UUID") from exc
    if value != normalized:
        raise ValueError(f"{label} must use canonical lowercase UUID form")
    return normalized


def _path_uri(path, mode):
    return Path(path).resolve().as_uri() + f"?mode={mode}"


def _reject_reparse_components(path):
    path = Path(path).absolute()
    components = list(reversed((path, *path.parents)))
    for component in components:
        try:
            info = os.lstat(component)
        except FileNotFoundError:
            continue
        attributes = getattr(info, "st_file_attributes", 0)
        if stat.S_ISLNK(info.st_mode) or attributes & 0x400:
            raise UnsupportedStorageError(
                f"Journal paths cannot traverse reparse points: {component}"
            )


def _assert_supported_storage(path):
    if os.name != "nt":
        parent = Path(path).absolute().parent
        if parent.exists() and os.stat(parent).st_mode & 0o022:
            raise UnsupportedStorageError(
                "Journal parent directory must not be group/world writable"
            )
        return
    _reject_reparse_components(path)
    resolved = Path(path).resolve()
    root = resolved.anchor
    if not root or root.startswith("\\\\"):
        raise UnsupportedStorageError(
            "The Windows journal must be stored on a local fixed volume"
        )

    kernel32 = ctypes.WinDLL("kernel32", use_last_error=True)
    get_drive_type = kernel32.GetDriveTypeW
    get_drive_type.argtypes = [ctypes.c_wchar_p]
    get_drive_type.restype = ctypes.c_uint
    if get_drive_type(root) != 3:
        raise UnsupportedStorageError(
            "The Windows journal requires a local fixed volume"
        )
    get_volume_information = kernel32.GetVolumeInformationW
    get_volume_information.argtypes = [
        ctypes.c_wchar_p, ctypes.c_wchar_p, ctypes.c_uint,
        ctypes.POINTER(ctypes.c_uint), ctypes.POINTER(ctypes.c_uint),
        ctypes.POINTER(ctypes.c_uint), ctypes.c_wchar_p, ctypes.c_uint,
    ]
    get_volume_information.restype = ctypes.c_int
    filesystem_name = ctypes.create_unicode_buffer(64)
    if not get_volume_information(
        root, None, 0, None, None, None, filesystem_name,
        len(filesystem_name),
    ):
        raise UnsupportedStorageError(
            "Cannot determine the journal volume filesystem"
        )
    if filesystem_name.value.upper() != "NTFS":
        raise UnsupportedStorageError(
            "The Windows journal supports local NTFS volumes only"
        )


def _head_path(journal_path):
    return Path(str(Path(journal_path).absolute()) + HEAD_SUFFIX)


def _head_checksum(head):
    unsigned = {key: value for key, value in head.items() if key != "checksum"}
    return hashlib.sha256(
        _HEAD_DOMAIN + _canonical_json(unsigned).encode("utf-8")
    ).hexdigest()


def _sync_parent_directory(path):
    if os.name == "nt":
        return
    directory_fd = os.open(str(Path(path).parent), os.O_RDONLY)
    try:
        os.fsync(directory_fd)
    finally:
        os.close(directory_fd)


def _replace_head_file(temp_path, head_path):
    if os.name != "nt":
        os.replace(temp_path, head_path)
        _sync_parent_directory(head_path)
        return

    kernel32 = ctypes.WinDLL("kernel32", use_last_error=True)
    move_file = kernel32.MoveFileExW
    move_file.argtypes = [ctypes.c_wchar_p, ctypes.c_wchar_p, ctypes.c_uint]
    move_file.restype = ctypes.c_int
    flags = 0x1 | 0x8  # MOVEFILE_REPLACE_EXISTING | MOVEFILE_WRITE_THROUGH
    if not move_file(str(temp_path), str(head_path), flags):
        error = ctypes.get_last_error()
        raise OSError(error, "Could not durably replace journal head")


def _write_head(journal_path, database_uuid, sequence, event_checksum, *, create=False):
    path = _head_path(journal_path)
    _assert_supported_storage(path)
    head = {
        "format": "methodmarker-cohort-rebuild-head",
        "schema_version": JOURNAL_SCHEMA_VERSION,
        "database_uuid": database_uuid,
        "sequence": sequence,
        "event_checksum": event_checksum,
    }
    head["checksum"] = _head_checksum(head)
    encoded = _canonical_json(head).encode("utf-8")
    if create:
        flags = os.O_CREAT | os.O_EXCL | os.O_WRONLY
        fd = os.open(str(path), flags, 0o600)
        try:
            with os.fdopen(fd, "wb", closefd=False) as stream:
                stream.write(encoded)
                stream.flush()
                os.fsync(fd)
        finally:
            os.close(fd)
        _sync_parent_directory(path)
        return

    temp_path = Path(
        str(path) + f".{uuid.uuid4().hex}.tmp"
    )
    try:
        fd = os.open(
            str(temp_path), os.O_CREAT | os.O_EXCL | os.O_WRONLY, 0o600
        )
        try:
            with os.fdopen(fd, "wb", closefd=False) as stream:
                stream.write(encoded)
                stream.flush()
                os.fsync(fd)
        finally:
            os.close(fd)
        _replace_head_file(temp_path, path)
    finally:
        if temp_path.exists():
            temp_path.unlink()


def _read_head(journal_path, expected_database_uuid):
    path = _head_path(journal_path)
    _assert_supported_storage(path)
    if not path.is_file():
        raise JournalHeadMissingError(f"Journal head is missing: {path}")
    try:
        with _pin_existing_file(path) as head_file:
            raw = head_file.read()
        head = json.loads(
            raw.decode("utf-8"), parse_constant=_reject_nonfinite_json
        )
    except (CohortJournalError, OSError, UnicodeDecodeError, ValueError) as exc:
        raise JournalHeadError(f"Journal head is unreadable: {exc}") from exc
    if not isinstance(head, dict):
        raise JournalHeadError("Journal head must be a JSON object")
    try:
        encoded_head = _canonical_json(head).encode("utf-8")
    except (TypeError, ValueError) as exc:
        raise JournalHeadError(f"Journal head structure is malformed: {exc}") from exc
    if encoded_head != raw:
        raise JournalHeadError("Journal head is not canonical JSON")
    required = {
        "format", "schema_version", "database_uuid", "sequence",
        "event_checksum", "checksum",
    }
    if set(head) != required:
        raise JournalHeadError("Journal head has an unsupported structure")
    if (
        head["format"] != "methodmarker-cohort-rebuild-head"
        or head["schema_version"] != JOURNAL_SCHEMA_VERSION
    ):
        raise JournalHeadError("Journal head format or version is unsupported")
    try:
        actual_uuid = _canonical_uuid(head["database_uuid"], "database_uuid")
        expected_uuid = _canonical_uuid(
            expected_database_uuid, "expected_database_uuid"
        )
    except ValueError as exc:
        raise JournalHeadError(str(exc)) from exc
    if actual_uuid != expected_uuid:
        raise DatabaseIdentityError("Journal head belongs to a different database")
    sequence = head["sequence"]
    if isinstance(sequence, bool) or not isinstance(sequence, int) or sequence < 0:
        raise JournalHeadError("Journal head sequence is invalid")
    event_checksum = head["event_checksum"]
    if (
        not isinstance(event_checksum, str)
        or len(event_checksum) != 64
        or any(char not in "0123456789abcdef" for char in event_checksum)
    ):
        raise JournalHeadError("Journal head event checksum is invalid")
    if head["checksum"] != _head_checksum(head):
        raise JournalHeadError("Journal head checksum mismatch")
    return sequence, event_checksum


def _readonly_connection(path):
    try:
        conn = sqlite3.connect(_path_uri(path, "ro"), uri=True, timeout=0)
    except sqlite3.Error as exc:
        raise JournalUnreadableError(
            f"Cannot open rebuild journal read-only: {path}: {exc}"
        ) from exc
    conn.row_factory = sqlite3.Row
    return conn


def _writable_connection(path, *, initialize=False):
    try:
        conn = sqlite3.connect(_path_uri(path, "rw"), uri=True, timeout=0)
        journal_mode = conn.execute("PRAGMA journal_mode").fetchone()[0].lower()
        if initialize:
            journal_mode = conn.execute(
                "PRAGMA journal_mode = DELETE"
            ).fetchone()[0].lower()
        if journal_mode != "delete":
            conn.close()
            raise JournalCorruptError(
                f"Unsupported journal_mode: {journal_mode}"
            )
        conn.execute("PRAGMA synchronous = FULL")
        synchronous = conn.execute("PRAGMA synchronous").fetchone()[0]
        if synchronous != 2 or journal_mode != "delete":
            conn.close()
            raise JournalUnreadableError(
                "Journal requires synchronous=FULL and journal_mode=DELETE"
            )
        conn.row_factory = sqlite3.Row
        return conn
    except CohortJournalError:
        raise
    except sqlite3.Error as exc:
        raise JournalUnreadableError(
            f"Cannot open rebuild journal for writing: {path}: {exc}"
        ) from exc


def _identity_table_exists(conn):
    return conn.execute(
        "SELECT 1 FROM sqlite_master WHERE type = 'table' AND name = ?",
        (IDENTITY_TABLE,),
    ).fetchone() is not None


def _identity_trigger_definitions():
    return {
        "mm_cohort_database_identity_no_update": (
            f"CREATE TRIGGER mm_cohort_database_identity_no_update "
            f"BEFORE UPDATE ON {IDENTITY_TABLE} BEGIN "
            "SELECT RAISE(ABORT, 'cohort database identity is immutable'); END"
        ),
        "mm_cohort_database_identity_no_delete": (
            f"CREATE TRIGGER mm_cohort_database_identity_no_delete "
            f"BEFORE DELETE ON {IDENTITY_TABLE} BEGIN "
            "SELECT RAISE(ABORT, 'cohort database identity is immutable'); END"
        ),
        "mm_cohort_database_identity_no_replace": (
            f"CREATE TRIGGER mm_cohort_database_identity_no_replace "
            f"BEFORE INSERT ON {IDENTITY_TABLE} "
            f"WHEN EXISTS (SELECT 1 FROM {IDENTITY_TABLE}) BEGIN "
            "SELECT RAISE(ABORT, 'cohort database identity is immutable'); END"
        ),
    }


def _journal_event_trigger_definitions():
    return {
        "journal_event_no_update": (
            "CREATE TRIGGER journal_event_no_update "
            "BEFORE UPDATE ON journal_event BEGIN "
            "SELECT RAISE(ABORT, 'journal events are append-only'); END"
        ),
        "journal_event_no_delete": (
            "CREATE TRIGGER journal_event_no_delete "
            "BEFORE DELETE ON journal_event BEGIN "
            "SELECT RAISE(ABORT, 'journal events are append-only'); END"
        ),
        "journal_event_no_replace": (
            "CREATE TRIGGER journal_event_no_replace "
            "BEFORE INSERT ON journal_event "
            "WHEN EXISTS (SELECT 1 FROM journal_event "
            "WHERE sequence = NEW.sequence OR checksum = NEW.checksum) "
            "BEGIN SELECT RAISE(ABORT, "
            "'journal events are append-only'); END"
        ),
    }


def _validate_trigger_behavior(trigger_sql, expected_triggers, table_sql,
                               seed_sql, seed_values, probes, label,
                               rejection_message):
    if set(trigger_sql) != set(expected_triggers):
        raise JournalCorruptError(f"{label} triggers are missing or unexpected")
    if any(not isinstance(sql, str) or not sql for sql in trigger_sql.values()):
        raise JournalCorruptError(f"{label} trigger definitions are malformed")
    for name, expected_sql in expected_triggers.items():
        if trigger_sql[name].strip() != expected_sql.strip():
            raise JournalCorruptError(
                f"{label} trigger {name} is not the canonical definition"
            )
    probe_conn = sqlite3.connect(":memory:")
    try:
        probe_conn.execute(table_sql)
        probe_conn.execute(seed_sql, seed_values)
        for name in sorted(expected_triggers):
            probe_conn.execute(trigger_sql[name])
        for statement, values in probes:
            try:
                probe_conn.execute(statement, values)
            except sqlite3.IntegrityError as exc:
                if rejection_message not in str(exc):
                    raise JournalCorruptError(
                        f"{label} mutation was rejected for the wrong reason"
                    ) from exc
            else:
                raise JournalCorruptError(
                    f"{label} trigger behavior does not prevent mutation"
                )
    except sqlite3.Error as exc:
        raise JournalCorruptError(
            f"{label} triggers are invalid: {exc}"
        ) from exc
    finally:
        probe_conn.close()


def _identity_trigger_sql(conn):
    return {
        row[0]: row[1] for row in conn.execute(
            "SELECT name, sql FROM sqlite_master WHERE type = 'trigger' "
            "AND tbl_name = ?",
            (IDENTITY_TABLE,),
        )
    }


def _validate_identity_triggers(conn):
    trigger_sql = _identity_trigger_sql(conn)
    seed_uuid = str(uuid.uuid4())
    replacement_uuid = str(uuid.uuid4())
    _validate_trigger_behavior(
        trigger_sql,
        _identity_trigger_definitions(),
        f"CREATE TABLE {IDENTITY_TABLE} ("
        "singleton_id INTEGER PRIMARY KEY CHECK (singleton_id = 1), "
        "schema_version INTEGER NOT NULL, database_uuid TEXT NOT NULL UNIQUE, "
        "created_at TEXT NOT NULL)",
        f"INSERT INTO {IDENTITY_TABLE} VALUES (1, 1, ?, 'test')",
        (seed_uuid,),
        [
            (
                f"UPDATE {IDENTITY_TABLE} SET singleton_id = 2 "
                "WHERE singleton_id = 1",
                (),
            ),
            (
                f"UPDATE {IDENTITY_TABLE} SET schema_version = 2 "
                "WHERE singleton_id = 1",
                (),
            ),
            (
                f"UPDATE {IDENTITY_TABLE} SET database_uuid = ? "
                "WHERE singleton_id = 1",
                (replacement_uuid,),
            ),
            (
                f"UPDATE {IDENTITY_TABLE} SET created_at = 'changed' "
                "WHERE singleton_id = 1",
                (),
            ),
            (f"DELETE FROM {IDENTITY_TABLE} WHERE singleton_id = 1", ()),
            (
                f"INSERT OR REPLACE INTO {IDENTITY_TABLE} "
                "VALUES (1, 1, ?, 'replacement')",
                (replacement_uuid,),
            ),
            (
                f"INSERT OR REPLACE INTO {IDENTITY_TABLE} "
                "VALUES (2, 1, ?, 'replacement')",
                (seed_uuid,),
            ),
        ],
        "Database identity immutability",
        "cohort database identity is immutable",
    )


def _rollback_preserving_error(conn, operation, operation_error):
    if not conn.in_transaction:
        return
    try:
        conn.rollback()
    except Exception as rollback_error:
        raise JournalRollbackError(
            operation, operation_error, rollback_error
        ) from operation_error


def provision_database_identity(conn):
    """Explicitly create and persist an immutable UUID in a database.

    This function owns its transaction and refuses to repair a partially
    provisioned identity table.
    """
    if conn.in_transaction:
        raise DatabaseIdentityError(
            "Database identity provisioning requires no active transaction"
        )
    try:
        conn.execute("PRAGMA synchronous = FULL")
        synchronous = conn.execute("PRAGMA synchronous").fetchone()[0]
    except sqlite3.Error as exc:
        raise DatabaseIdentityError(
            f"Cannot enable durable identity provisioning: {exc}"
        ) from exc
    if synchronous != 2:
        raise DatabaseIdentityError(
            "Database identity provisioning requires synchronous=FULL"
        )
    conn.execute("BEGIN IMMEDIATE")
    try:
        if _identity_table_exists(conn):
            raise DatabaseIdentityError(
                "Database identity table already exists; use "
                "read_database_identity() instead of reprovisioning"
            )
        conn.execute(
            f"CREATE TABLE {IDENTITY_TABLE} ("
            "singleton_id INTEGER PRIMARY KEY CHECK (singleton_id = 1), "
            "schema_version INTEGER NOT NULL, "
            "database_uuid TEXT NOT NULL UNIQUE, "
            "created_at TEXT NOT NULL)"
        )
        for trigger_sql in _identity_trigger_definitions().values():
            conn.execute(trigger_sql)
        database_uuid = str(uuid.uuid4())
        conn.execute(
            f"INSERT INTO {IDENTITY_TABLE} "
            "(singleton_id, schema_version, database_uuid, created_at) "
            "VALUES (1, ?, ?, ?)",
            (IDENTITY_SCHEMA_VERSION, database_uuid, _utc_now()),
        )
        conn.commit()
        return database_uuid
    except Exception as exc:
        _rollback_preserving_error(
            conn, "Database identity provisioning", exc
        )
        raise


def read_database_identity(conn):
    """Read and validate the persistent database UUID without creating it."""
    if not _identity_table_exists(conn):
        raise DatabaseIdentityError("Persistent database identity is missing")
    try:
        rows = conn.execute(
            f"SELECT singleton_id, schema_version, database_uuid "
            f"FROM {IDENTITY_TABLE}"
        ).fetchall()
    except sqlite3.Error as exc:
        raise DatabaseIdentityError(
            f"Persistent database identity is unreadable: {exc}"
        ) from exc
    if len(rows) != 1 or rows[0][0] != 1:
        raise DatabaseIdentityError(
            "Persistent database identity must contain exactly one singleton row"
        )
    row = rows[0]
    try:
        _validate_identity_triggers(conn)
    except JournalCorruptError as exc:
        raise DatabaseIdentityError(
            f"Database identity immutability is not enforced: {exc}"
        ) from exc
    if row[1] != IDENTITY_SCHEMA_VERSION:
        raise JournalVersionError(
            "Unsupported database identity schema version: "
            f"{row[1]}"
        )
    try:
        return _canonical_uuid(row[2], "database_uuid")
    except ValueError as exc:
        raise DatabaseIdentityError(str(exc)) from exc


def create_journal(path, database_uuid):
    """Explicitly create journal, lock, and head files without replacement."""
    _assert_supported_storage(path)
    path = Path(path).resolve()
    database_uuid = _canonical_uuid(database_uuid, "database_uuid")
    if not path.parent.is_dir():
        raise JournalMissingError(
            f"Journal parent directory does not exist: {path.parent}"
        )
    lock_path = Path(str(path) + LOCK_SUFFIX)
    head_path = _head_path(path)
    _assert_supported_storage(lock_path)
    _assert_supported_storage(head_path)
    if path.exists() or lock_path.exists() or head_path.exists():
        raise JournalCorruptError(
            "Journal, lock, or head file already exists; refusing to replace it"
        )

    lock_uuid = str(uuid.uuid4())
    lock_fd = None
    try:
        lock_fd = os.open(
            str(lock_path), os.O_CREAT | os.O_EXCL | os.O_RDWR, 0o600
        )
        lock_record = (lock_uuid + "\n").encode("ascii")
        lock_record += b"\0" * (
            _LOCK_BYTE_OFFSET + 1 - len(lock_record)
        )
        written = 0
        while written < len(lock_record):
            written += os.write(lock_fd, lock_record[written:])
        os.fsync(lock_fd)
        os.close(lock_fd)
        lock_fd = None

        journal_fd = os.open(
            str(path), os.O_CREAT | os.O_EXCL | os.O_RDWR, 0o600
        )
        os.close(journal_fd)

        conn = _writable_connection(path, initialize=True)
        try:
            conn.execute("BEGIN IMMEDIATE")
            conn.execute(
                "CREATE TABLE journal_meta ("
                "singleton_id INTEGER PRIMARY KEY CHECK (singleton_id = 1), "
                "schema_version INTEGER NOT NULL, "
                "database_uuid TEXT NOT NULL, "
                "created_at TEXT NOT NULL, "
                "lock_uuid TEXT NOT NULL)"
            )
            conn.execute(
                "CREATE TABLE journal_event ("
                "sequence INTEGER PRIMARY KEY, "
                "run_id TEXT NOT NULL, "
                "event_type TEXT NOT NULL CHECK "
                "(event_type IN ('STARTED', 'FAILED')), "
                "event_json TEXT NOT NULL, "
                "previous_checksum TEXT NOT NULL, "
                "checksum TEXT NOT NULL UNIQUE)"
            )
            for trigger_sql in _journal_event_trigger_definitions().values():
                conn.execute(trigger_sql)
            conn.execute(
                "INSERT INTO journal_meta "
                "(singleton_id, schema_version, database_uuid, created_at, "
                "lock_uuid) VALUES (1, ?, ?, ?, ?)",
                (
                    JOURNAL_SCHEMA_VERSION, database_uuid, _utc_now(),
                    lock_uuid,
                ),
            )
            conn.execute(f"PRAGMA user_version = {JOURNAL_SCHEMA_VERSION}")
            conn.commit()
        finally:
            conn.close()
        _write_head(
            path, database_uuid, 0, _GENESIS_CHECKSUM, create=True
        )
        validate_journal(path, database_uuid)
        return CohortRebuildJournal(path, database_uuid)
    except Exception:
        if lock_fd is not None:
            os.close(lock_fd)
        raise


def _event_hash(event):
    return hashlib.sha256(
        _HASH_DOMAIN + _canonical_json(event).encode("utf-8")
    ).hexdigest()


def _event_from_row(row):
    try:
        event = json.loads(
            row["event_json"], parse_constant=_reject_nonfinite_json
        )
    except (TypeError, UnicodeDecodeError, ValueError) as exc:
        raise JournalCorruptError(
            f"Invalid event JSON at sequence {row['sequence']}"
        ) from exc
    if not isinstance(event, dict):
        raise JournalCorruptError(
            f"Event at sequence {row['sequence']} must be a JSON object"
        )
    expected_fields = {
        "sequence", "run_id", "database_uuid", "event_type",
        "recorded_at", "previous_checksum", "payload",
    }
    if set(event) != expected_fields:
        raise JournalCorruptError(
            f"Malformed event structure at sequence {row['sequence']}"
        )
    try:
        canonical_event = _canonical_json(event)
    except (TypeError, ValueError) as exc:
        raise JournalCorruptError(
            f"Malformed event at sequence {row['sequence']}: {exc}"
        ) from exc
    if canonical_event != row["event_json"]:
        raise JournalCorruptError(
            f"Non-canonical event JSON at sequence {row['sequence']}"
        )
    if (
        event.get("sequence") != row["sequence"]
        or event.get("run_id") != row["run_id"]
        or event.get("event_type") != row["event_type"]
        or event.get("previous_checksum") != row["previous_checksum"]
    ):
        raise JournalCorruptError(
            f"Event columns disagree with payload at sequence {row['sequence']}"
        )
    try:
        timestamp = datetime.fromisoformat(
            event["recorded_at"].replace("Z", "+00:00")
        )
    except (KeyError, AttributeError, TypeError, ValueError) as exc:
        raise JournalCorruptError(
            f"Invalid timestamp at sequence {row['sequence']}"
        ) from exc
    if timestamp.tzinfo is None or timestamp.utcoffset() != timezone.utc.utcoffset(
        timestamp
    ):
        raise JournalCorruptError(
            f"Timestamp is not UTC at sequence {row['sequence']}"
        )
    if _event_hash(event) != row["checksum"]:
        raise JournalCorruptError(
            f"Checksum mismatch at sequence {row['sequence']}"
        )
    return event


def _validate_event_history(conn, database_uuid):
    rows = conn.execute(
        "SELECT sequence, run_id, event_type, event_json, previous_checksum, "
        "checksum FROM journal_event ORDER BY sequence"
    ).fetchall()
    expected_sequence = 1
    previous_checksum = _GENESIS_CHECKSUM
    runs = {}
    events = []
    for row in rows:
        if row["sequence"] != expected_sequence:
            raise JournalCorruptError(
                f"Journal sequence gap: expected {expected_sequence}, "
                f"found {row['sequence']}"
            )
        if row["previous_checksum"] != previous_checksum:
            raise JournalCorruptError(
                f"Checksum chain mismatch at sequence {row['sequence']}"
            )
        event = _event_from_row(row)
        if event.get("database_uuid") != database_uuid:
            raise DatabaseIdentityError(
                f"Event database identity mismatch at sequence {row['sequence']}"
            )
        _validate_event_transition(event, runs)
        runs[event["run_id"]]["events"].append(event)
        events.append(event)
        expected_sequence += 1
        previous_checksum = row["checksum"]
    return events, runs


def _validate_event_transition(event, runs):
    run_id = event.get("run_id")
    try:
        _canonical_uuid(run_id, "run_id")
    except ValueError as exc:
        raise JournalCorruptError(str(exc)) from exc

    event_type = event.get("event_type")
    payload = event.get("payload")
    if not isinstance(payload, dict):
        raise JournalCorruptError("Event payload must be an object")

    if event_type == "STARTED":
        if run_id in runs:
            raise JournalCorruptError(f"Duplicate STARTED event for run {run_id}")
        nodes = payload.get("expected_nodes")
        generation = payload.get("source_generation")
        if (
            not isinstance(nodes, list)
            or not nodes
            or any(not isinstance(node, str) or not node for node in nodes)
            or nodes != sorted(set(nodes))
        ):
            raise JournalCorruptError(
                f"Invalid expected node set for run {run_id}"
            )
        if isinstance(generation, bool) or not isinstance(generation, int) \
                or generation < 0:
            raise JournalCorruptError(
                f"Invalid source generation for run {run_id}"
            )
        run = {
            "state": "STARTED",
            "expected_nodes": nodes,
            "source_generation": generation,
            "events": [],
        }
        verification_fields = {
            "prior_source_generation",
            "expected_snapshot_versions",
            "snapshot_baseline_digest",
        }
        present_verification_fields = verification_fields.intersection(payload)
        if present_verification_fields:
            if present_verification_fields != verification_fields:
                raise JournalCorruptError(
                    f"Incomplete snapshot verification metadata for run {run_id}"
                )
            prior_generation = payload["prior_source_generation"]
            if (
                isinstance(prior_generation, bool)
                or not isinstance(prior_generation, int)
                or prior_generation < 0
                or generation < prior_generation
            ):
                raise JournalCorruptError(
                    f"Invalid prior source generation for run {run_id}"
                )
            snapshot_versions = payload["expected_snapshot_versions"]
            baseline_digest = payload["snapshot_baseline_digest"]
            if (
                not isinstance(snapshot_versions, dict)
                or set(snapshot_versions) != set(nodes)
                or any(
                    not isinstance(node, str)
                    or not isinstance(version, str)
                    or not version
                    for node, version in snapshot_versions.items()
                )
                or len(set(snapshot_versions.values())) != len(nodes)
            ):
                raise JournalCorruptError(
                    f"Invalid expected snapshot versions for run {run_id}"
                )
            if (
                not isinstance(baseline_digest, str)
                or len(baseline_digest) != 64
                or any(char not in "0123456789abcdef" for char in baseline_digest)
            ):
                raise JournalCorruptError(
                    f"Invalid snapshot baseline digest for run {run_id}"
                )
            run.update({
                "prior_source_generation": prior_generation,
                "expected_snapshot_versions": snapshot_versions,
                "snapshot_baseline_digest": baseline_digest,
            })
        runs[run_id] = run
        return

    if event_type != "FAILED":
        raise JournalCorruptError(f"Unknown event type: {event_type!r}")
    run = runs.get(run_id)
    if not run or run["state"] != "STARTED":
        raise JournalCorruptError(
            f"Terminal event without an unresolved STARTED event: {run_id}"
        )

    if not isinstance(payload.get("error"), str) or not payload["error"]:
        raise JournalCorruptError(f"FAILED event has no error for run {run_id}")
    run["state"] = event_type


def _validate_schema(conn, expected_database_uuid):
    try:
        integrity = conn.execute("PRAGMA integrity_check").fetchone()[0]
        user_version = conn.execute("PRAGMA user_version").fetchone()[0]
        journal_mode = conn.execute("PRAGMA journal_mode").fetchone()[0].lower()
        meta = conn.execute(
            "SELECT schema_version, database_uuid, lock_uuid FROM journal_meta "
            "WHERE singleton_id = 1"
        ).fetchall()
        event_tables = {
            row[0] for row in conn.execute(
                "SELECT name FROM sqlite_master WHERE type = 'table'"
            )
        }
        trigger_sql = {
            row[0]: row[1] for row in conn.execute(
                "SELECT name, sql FROM sqlite_master WHERE type = 'trigger'"
            )
        }
        meta_columns = {
            row[1] for row in conn.execute("PRAGMA table_info(journal_meta)")
        }
        event_columns = {
            row[1] for row in conn.execute("PRAGMA table_info(journal_event)")
        }
    except sqlite3.Error as exc:
        raise JournalCorruptError(f"Journal schema is unreadable: {exc}") from exc

    if integrity != "ok":
        raise JournalCorruptError(f"SQLite integrity check failed: {integrity}")
    if (
        user_version != JOURNAL_SCHEMA_VERSION
        or journal_mode != "delete"
        or event_tables != {"journal_meta", "journal_event"}
        or meta_columns != {
            "singleton_id", "schema_version", "database_uuid", "created_at",
            "lock_uuid",
        }
        or event_columns != {
            "sequence", "run_id", "event_type", "event_json",
            "previous_checksum", "checksum",
        }
    ):
        raise JournalVersionError(
            f"Unsupported or incomplete journal schema version {user_version}"
        )
    _validate_trigger_behavior(
        trigger_sql,
        _journal_event_trigger_definitions(),
        "CREATE TABLE journal_event ("
        "sequence INTEGER PRIMARY KEY, run_id TEXT NOT NULL, "
        "event_type TEXT NOT NULL CHECK "
        "(event_type IN ('STARTED', 'FAILED')), "
        "event_json TEXT NOT NULL, previous_checksum TEXT NOT NULL, "
        "checksum TEXT NOT NULL UNIQUE)",
        "INSERT INTO journal_event VALUES (1, ?, 'STARTED', '{}', ?, ?)",
        (str(uuid.uuid4()), _GENESIS_CHECKSUM, "0" * 64),
        [
            (
                "UPDATE journal_event SET event_type = 'FAILED' "
                "WHERE sequence = 1",
                (),
            ),
            ("UPDATE journal_event SET sequence = 2 WHERE sequence = 1", ()),
            (
                "UPDATE journal_event SET run_id = ? WHERE sequence = 1",
                (str(uuid.uuid4()),),
            ),
            (
                "UPDATE journal_event SET event_json = '{\"changed\":true}' "
                "WHERE sequence = 1",
                (),
            ),
            (
                "UPDATE journal_event SET previous_checksum = ? "
                "WHERE sequence = 1",
                ("1" * 64,),
            ),
            (
                "UPDATE journal_event SET checksum = ? WHERE sequence = 1",
                ("2" * 64,),
            ),
            ("DELETE FROM journal_event WHERE sequence = 1", ()),
            (
                "INSERT OR REPLACE INTO journal_event "
                "VALUES (1, ?, 'FAILED', '{}', ?, ?)",
                (str(uuid.uuid4()), _GENESIS_CHECKSUM, "1" * 64),
            ),
            (
                "INSERT OR REPLACE INTO journal_event "
                "VALUES (2, ?, 'STARTED', '{}', ?, ?)",
                (str(uuid.uuid4()), _GENESIS_CHECKSUM, "0" * 64),
            ),
        ],
        "Journal append-only",
        "journal events are append-only",
    )
    if len(meta) != 1:
        raise JournalCorruptError("Journal metadata must contain one singleton row")
    if meta[0]["schema_version"] != JOURNAL_SCHEMA_VERSION:
        raise JournalVersionError(
            f"Unsupported journal schema version {meta[0]['schema_version']}"
        )
    try:
        journal_uuid = _canonical_uuid(meta[0]["database_uuid"], "database_uuid")
        lock_uuid = _canonical_uuid(meta[0]["lock_uuid"], "lock_uuid")
        expected_uuid = _canonical_uuid(
            expected_database_uuid, "expected_database_uuid"
        )
    except ValueError as exc:
        raise DatabaseIdentityError(str(exc)) from exc
    if journal_uuid != expected_uuid:
        raise DatabaseIdentityError(
            "Journal belongs to a different cohort database"
        )
    return journal_uuid, lock_uuid


def validate_journal(path, expected_database_uuid):
    """Validate schema, identity, SQLite integrity, sequence, and event hashes."""
    _assert_supported_storage(path)
    path = Path(path).resolve()
    if not path.is_file():
        raise JournalMissingError(f"Rebuild journal is missing: {path}")
    with _pin_existing_file(path):
        conn = _readonly_connection(path)
        try:
            database_uuid, lock_uuid = _validate_schema(
                conn, expected_database_uuid
            )
            events, runs = _validate_event_history(conn, database_uuid)
            head_sequence, head_checksum = _read_head(path, database_uuid)
            last_sequence = events[-1]["sequence"] if events else 0
            last_checksum = (
                _event_hash(events[-1]) if events else _GENESIS_CHECKSUM
            )
            if (head_sequence, head_checksum) != (
                last_sequence, last_checksum
            ):
                raise JournalHeadError(
                    "Journal head does not match the final committed event"
                )
            _validate_lock_identity(path, lock_uuid)
            return {
                "database_uuid": database_uuid,
                "lock_uuid": lock_uuid,
                "events": events,
                "runs": runs,
            }
        except CohortJournalError:
            raise
        except sqlite3.Error as exc:
            raise JournalUnreadableError(
                f"Cannot validate journal: {exc}"
            ) from exc
        finally:
            conn.close()


def _validate_lock(journal_path):
    lock_path = Path(str(Path(journal_path).resolve()) + LOCK_SUFFIX)
    try:
        _assert_supported_storage(lock_path)
    except UnsupportedStorageError as exc:
        raise JournalLockError(
            f"Coordinator lock file uses unsupported storage: {lock_path}"
        ) from exc
    if not lock_path.is_file():
        raise JournalLockError(f"Coordinator lock file is missing: {lock_path}")
    return lock_path


def _read_windows_handle(handle, length=256):
    from ctypes import wintypes

    kernel32 = ctypes.WinDLL("kernel32", use_last_error=True)
    set_pointer = kernel32.SetFilePointerEx
    set_pointer.argtypes = [
        wintypes.HANDLE, ctypes.c_longlong,
        ctypes.POINTER(ctypes.c_longlong), wintypes.DWORD,
    ]
    set_pointer.restype = wintypes.BOOL
    new_position = ctypes.c_longlong()
    if not set_pointer(handle, 0, ctypes.byref(new_position), 0):
        raise JournalLockError("Cannot seek in protected file handle")
    read_file = kernel32.ReadFile
    read_file.argtypes = [
        wintypes.HANDLE, wintypes.LPVOID, wintypes.DWORD,
        ctypes.POINTER(wintypes.DWORD), wintypes.LPVOID,
    ]
    read_file.restype = wintypes.BOOL
    buffer = ctypes.create_string_buffer(length)
    bytes_read = wintypes.DWORD()
    if not read_file(
        handle, buffer, len(buffer), ctypes.byref(bytes_read), None
    ):
        error = ctypes.get_last_error()
        raise JournalLockError(
            f"Cannot read protected file handle: {ctypes.WinError(error)}"
        )
    return buffer.raw[:bytes_read.value]


def _open_protected_file(path, *, writable=False, read_contents=False,
                         read_limit=256):
    if os.name == "nt":
        from ctypes import wintypes

        class FileTime(ctypes.Structure):
            _fields_ = [("low", wintypes.DWORD), ("high", wintypes.DWORD)]

        class FileInfo(ctypes.Structure):
            _fields_ = [
                ("attributes", wintypes.DWORD),
                ("creation", FileTime),
                ("access", FileTime),
                ("write", FileTime),
                ("volume", wintypes.DWORD),
                ("size_high", wintypes.DWORD),
                ("size_low", wintypes.DWORD),
                ("links", wintypes.DWORD),
                ("index_high", wintypes.DWORD),
                ("index_low", wintypes.DWORD),
            ]

        kernel32 = ctypes.WinDLL("kernel32", use_last_error=True)
        create_file = kernel32.CreateFileW
        create_file.argtypes = [
            wintypes.LPCWSTR, wintypes.DWORD, wintypes.DWORD,
            wintypes.LPVOID, wintypes.DWORD, wintypes.DWORD, wintypes.HANDLE,
        ]
        create_file.restype = wintypes.HANDLE
        handle = create_file(
            str(path),
            0x80000000 | (0x40000000 if writable else 0),
            0x1 | 0x2,
            None,
            3,
            0x00200000,
            None,
        )
        invalid_handle = ctypes.c_void_p(-1).value
        if handle == invalid_handle:
            error = ctypes.get_last_error()
            raise JournalLockError(
                f"Cannot open coordinator lock safely: {ctypes.WinError(error)}"
            )
        try:
            info = FileInfo()
            get_info = kernel32.GetFileInformationByHandle
            get_info.argtypes = [wintypes.HANDLE, ctypes.POINTER(FileInfo)]
            get_info.restype = wintypes.BOOL
            if not get_info(handle, ctypes.byref(info)):
                raise JournalLockError("Cannot inspect coordinator lock handle")
            if info.attributes & (0x400 | 0x10):
                raise JournalLockError(
                    "Protected journal files must be regular, non-reparse files"
                )
            get_final_path = kernel32.GetFinalPathNameByHandleW
            get_final_path.argtypes = [
                wintypes.HANDLE, wintypes.LPWSTR, wintypes.DWORD,
                wintypes.DWORD,
            ]
            get_final_path.restype = wintypes.DWORD
            final_buffer = ctypes.create_unicode_buffer(32768)
            final_length = get_final_path(
                handle, final_buffer, len(final_buffer), 0
            )
            if not final_length or final_length >= len(final_buffer):
                raise JournalLockError(
                    "Cannot resolve coordinator lock handle location"
                )
            final_path = final_buffer.value
            if final_path.startswith("\\\\?\\UNC\\"):
                final_path = "\\\\" + final_path[8:]
            elif final_path.startswith("\\\\?\\"):
                final_path = final_path[4:]
            _assert_supported_storage(final_path)
            contents = (
                _read_windows_handle(handle, read_limit)
                if read_contents else None
            )
            fd = msvcrt.open_osfhandle(
                int(handle),
                (os.O_RDWR if writable else os.O_RDONLY)
                | getattr(os, "O_BINARY", 0),
            )
            handle = None
            protected_file = os.fdopen(
                fd, "r+b" if writable else "rb", buffering=0
            )
            return (
                (protected_file, contents)
                if read_contents else protected_file
            )
        finally:
            if handle not in (None, invalid_handle):
                kernel32.CloseHandle(handle)

    flags = (os.O_RDWR if writable else os.O_RDONLY)
    flags |= getattr(os, "O_NOFOLLOW", 0)
    fd = os.open(str(path), flags)
    try:
        opened = os.fstat(fd)
        named = os.stat(path, follow_symlinks=False)
        if (
            not stat.S_ISREG(opened.st_mode)
            or stat.S_ISLNK(named.st_mode)
            or opened.st_dev != named.st_dev
            or opened.st_ino != named.st_ino
        ):
            raise JournalLockError(
                "Coordinator lock path changed while it was opened"
            )
        protected_file = os.fdopen(
            fd, "r+b" if writable else "rb", buffering=0
        )
        if read_contents:
            contents = protected_file.read(read_limit)
            protected_file.seek(0)
            return protected_file, contents
        return protected_file
    except Exception:
        os.close(fd)
        raise


@contextmanager
def _pin_existing_file(path, *, writable=False):
    protected_file = _open_protected_file(path, writable=writable)
    try:
        opened = os.fstat(protected_file.fileno())
        named = os.stat(path, follow_symlinks=False)
        if (
            stat.S_ISLNK(named.st_mode)
            or getattr(named, "st_file_attributes", 0) & 0x400
            or opened.st_dev != named.st_dev
            or opened.st_ino != named.st_ino
        ):
            raise JournalLockError(
                f"Protected path changed while opening: {path}"
            )
        yield protected_file
    finally:
        try:
            opened = os.fstat(protected_file.fileno())
            named = os.stat(path, follow_symlinks=False)
            if (
                stat.S_ISLNK(named.st_mode)
                or getattr(named, "st_file_attributes", 0) & 0x400
                or opened.st_dev != named.st_dev
                or opened.st_ino != named.st_ino
            ):
                raise JournalLockError(
                    f"Protected path changed while open: {path}"
                )
        finally:
            protected_file.close()


def _validate_lock_identity(journal_path, lock_uuid):
    lock_path = _validate_lock(journal_path)
    lock_file, contents = _open_protected_file(
        lock_path,
        writable=True,
        read_contents=True,
        read_limit=_LOCK_TOKEN_LENGTH,
    )
    try:
        opened = os.fstat(lock_file.fileno())
        named = os.stat(lock_path, follow_symlinks=False)
        if (
            opened.st_dev != named.st_dev
            or opened.st_ino != named.st_ino
            or stat.S_ISLNK(named.st_mode)
            or getattr(named, "st_file_attributes", 0) & 0x400
        ):
            raise JournalLockError(
                "Coordinator lock path was replaced or redirected"
            )
        try:
            token = contents.decode("ascii").strip()
        except (UnicodeDecodeError, OSError) as exc:
            raise JournalLockError(
                f"Coordinator lock identity is unreadable: {exc}"
            ) from exc
        if token != lock_uuid:
            raise JournalLockError(
                "Coordinator lock file identity does not match the journal"
            )
    finally:
        lock_file.close()


def _thread_lock_for(path):
    key = str(Path(path).resolve())
    with _THREAD_LOCKS_GUARD:
        return _THREAD_LOCKS.setdefault(key, threading.Lock())


class CoordinatorLock:
    """Thread- and process-exclusive lock released by the OS on process exit."""

    def __init__(self, journal_path, timeout=0):
        if timeout < 0:
            raise ValueError("timeout must be non-negative")
        self.journal_path = Path(journal_path).resolve()
        self.timeout = timeout
        self._file = None
        self._owner_pid = None
        self._owner_thread_id = None
        self._thread_lock = _thread_lock_for(
            str(self.journal_path) + LOCK_SUFFIX
        )
        self._thread_lock_held = False
        self._context_entries = 0

    @property
    def is_owned(self):
        return (
            self._file is not None
            and self._owner_pid == os.getpid()
            and self._owner_thread_id == threading.get_ident()
        )

    def acquire(self):
        if self._file is not None:
            raise JournalLockError("Coordinator lock is not re-entrant")
        validate_journal(self.journal_path, self._expected_database_uuid())
        lock_path = _validate_lock(self.journal_path)
        deadline = time.monotonic() + self.timeout
        try:
            if not self._thread_lock.acquire(timeout=self.timeout):
                raise JournalLockTimeout(
                    "Another thread owns the cohort rebuild lock"
                )
            self._thread_lock_held = True
            self._file, contents = _open_protected_file(
                lock_path,
                writable=True,
                read_contents=True,
                read_limit=_LOCK_TOKEN_LENGTH,
            )
            token = contents.decode("ascii").strip()
            if token != self._expected_lock_uuid():
                raise JournalLockError(
                    "Coordinator lock file identity does not match the journal"
                )
            while True:
                try:
                    self._try_lock()
                    self._owner_pid = os.getpid()
                    self._owner_thread_id = threading.get_ident()
                    self._assert_lock_path_unchanged(lock_path)
                    validate_journal(
                        self.journal_path, self._expected_database_uuid()
                    )
                    return self
                except OSError as exc:
                    if not self._is_lock_contention(exc):
                        raise JournalLockError(
                            f"Cannot acquire coordinator lock: {exc}"
                        ) from exc
                    if time.monotonic() >= deadline:
                        raise JournalLockTimeout(
                            "Another process owns the cohort rebuild lock"
                        ) from exc
                    time.sleep(min(0.05, max(0.0, deadline - time.monotonic())))
        except Exception:
            self.release()
            raise

    def _assert_lock_path_unchanged(self, lock_path):
        if self._file is None:
            raise JournalLockError("Coordinator lock handle is not open")
        try:
            opened = os.fstat(self._file.fileno())
            named = os.stat(lock_path, follow_symlinks=False)
        except OSError as exc:
            raise JournalLockError(
                f"Cannot verify coordinator lock path: {exc}"
            ) from exc
        attributes = getattr(named, "st_file_attributes", 0)
        if (
            stat.S_ISLNK(named.st_mode)
            or attributes & 0x400
            or opened.st_dev != named.st_dev
            or opened.st_ino != named.st_ino
        ):
            raise JournalLockError(
                "Coordinator lock file was replaced or redirected"
            )

    def _expected_database_uuid(self):
        if not hasattr(self, "database_uuid"):
            raise JournalLockError(
                "Use journal.acquire_lock() to bind the lock to a database"
            )
        return self.database_uuid

    def _expected_lock_uuid(self):
        if not hasattr(self, "lock_uuid"):
            raise JournalLockError(
                "Use journal.acquire_lock() to bind the lock identity"
            )
        return self.lock_uuid

    @staticmethod
    def _is_lock_contention(exc):
        return exc.errno in (
            errno.EACCES, errno.EAGAIN, errno.EDEADLK, errno.EPERM,
        )

    def _try_lock(self):
        self._file.seek(_LOCK_BYTE_OFFSET)
        if os.name == "nt":
            msvcrt.locking(self._file.fileno(), msvcrt.LK_NBLCK, 1)
        else:
            fcntl.flock(self._file.fileno(), fcntl.LOCK_EX | fcntl.LOCK_NB)

    def release(self):
        if self._file is None and not self._thread_lock_held:
            return
        if self._owner_pid is not None and (
            self._owner_pid != os.getpid()
            or self._owner_thread_id != threading.get_ident()
        ):
            raise JournalLockError(
                "Only the owning process and thread may release the lock"
            )
        try:
            if self._file is not None and self._owner_pid == os.getpid():
                self._file.seek(_LOCK_BYTE_OFFSET)
                if os.name == "nt":
                    msvcrt.locking(self._file.fileno(), msvcrt.LK_UNLCK, 1)
                else:
                    fcntl.flock(self._file.fileno(), fcntl.LOCK_UN)
        finally:
            if self._file is not None:
                self._file.close()
            self._file = None
            self._owner_pid = None
            self._owner_thread_id = None
            self._context_entries = 0
            if self._thread_lock_held:
                self._thread_lock.release()
                self._thread_lock_held = False

    def __enter__(self):
        if self._file is not None:
            if not self.is_owned or self._context_entries:
                raise JournalLockError(
                    "Coordinator lock is not re-entrant"
                )
        else:
            self.acquire()
        self._context_entries = 1
        return self

    def __exit__(self, exc_type, exc_value, traceback):
        if self._context_entries != 1:
            raise JournalLockError("Coordinator lock context is unbalanced")
        self.release()


class CohortRebuildJournal:
    def __init__(self, path, database_uuid):
        _assert_supported_storage(path)
        self.path = Path(path).resolve()
        self.database_uuid = _canonical_uuid(database_uuid, "database_uuid")
        history = validate_journal(self.path, self.database_uuid)
        self.lock_uuid = history["lock_uuid"]

    def acquire_lock(self, timeout=0):
        lock = CoordinatorLock(self.path, timeout=timeout)
        lock.database_uuid = self.database_uuid
        lock.lock_uuid = self.lock_uuid
        return lock.acquire()

    def _require_lock(self, lock):
        if (
            not isinstance(lock, CoordinatorLock)
            or lock.journal_path != self.path
            or lock.database_uuid != self.database_uuid
            or lock.lock_uuid != self.lock_uuid
            or not lock.is_owned
        ):
            raise JournalLockError(
                "A held coordinator lock for this journal is required"
            )
        lock._assert_lock_path_unchanged(_validate_lock(self.path))

    def _append_event(self, lock, run_id, event_type, payload):
        self._require_lock(lock)
        if event_type not in ("STARTED", "FAILED"):
            raise JournalWriteError(
                "Only STARTED and FAILED are available before coordinator integration"
            )
        run_id = _canonical_uuid(run_id, "run_id")
        with _pin_existing_file(self.path, writable=True):
            return self._append_event_pinned(
                lock, run_id, event_type, payload
            )

    def _append_event_pinned(self, lock, run_id, event_type, payload):
        conn = _writable_connection(self.path)
        try:
            _validate_schema(conn, self.database_uuid)
            conn.execute("BEGIN IMMEDIATE")
            _, runs = _validate_event_history(conn, self.database_uuid)
            latest = conn.execute(
                "SELECT sequence, checksum FROM journal_event "
                "ORDER BY sequence DESC LIMIT 1"
            ).fetchone()
            prior_sequence = 0 if latest is None else latest["sequence"]
            prior_checksum = (
                _GENESIS_CHECKSUM if latest is None else latest["checksum"]
            )
            head_sequence, head_checksum = _read_head(
                self.path, self.database_uuid
            )
            if (head_sequence, head_checksum) != (
                prior_sequence, prior_checksum
            ):
                raise JournalHeadError(
                    "Journal head does not match the current event history"
                )
            sequence = 1 if latest is None else latest["sequence"] + 1
            previous_checksum = (
                _GENESIS_CHECKSUM if latest is None else latest["checksum"]
            )
            event = {
                "sequence": sequence,
                "run_id": run_id,
                "database_uuid": self.database_uuid,
                "event_type": event_type,
                "recorded_at": _utc_now(),
                "previous_checksum": previous_checksum,
                "payload": payload,
            }
            encoded = _canonical_json(event)
            checksum = _event_hash(event)
            if event_type == "STARTED":
                _validate_event_transition(event, runs)
            elif event_type == "FAILED":
                _validate_event_transition(event, runs)
            else:
                raise ValueError(f"Unsupported journal event type: {event_type}")
            conn.execute(
                "INSERT INTO journal_event "
                "(sequence, run_id, event_type, event_json, previous_checksum, "
                "checksum) VALUES (?, ?, ?, ?, ?, ?)",
                (
                    sequence, run_id, event_type, encoded,
                    previous_checksum, checksum,
                ),
            )
            conn.commit()
            try:
                _write_head(
                    self.path,
                    self.database_uuid,
                    sequence,
                    checksum,
                )
            except Exception as exc:
                raise JournalWriteError(
                    "Event committed but journal head update failed; "
                    "the journal is unavailable until explicitly reconciled"
                ) from exc
            return event
        except sqlite3.Error as exc:
            if conn.in_transaction:
                _rollback_preserving_error(
                    conn,
                    f"Could not write {event_type} for run {run_id}",
                    exc,
                )
            raise JournalWriteError(
                f"Could not durably append {event_type} for run {run_id}: {exc}"
            ) from exc
        except Exception as exc:
            if conn.in_transaction:
                _rollback_preserving_error(
                    conn,
                    f"Could not write {event_type} for run {run_id}",
                    exc,
                )
            raise
        finally:
            conn.close()

    def append_started(
        self, lock, run_id, expected_nodes, source_generation, *,
        prior_source_generation=None, expected_snapshot_versions=None,
        snapshot_baseline_digest=None,
    ):
        """Durably persist STARTED; no caller should rebuild without its return."""
        self._require_lock(lock)
        run_id = _canonical_uuid(run_id, "run_id")
        if not isinstance(expected_nodes, (list, tuple, set)):
            raise ValueError("expected_nodes must be a collection of node IDs")
        if any(not isinstance(node, str) or not node for node in expected_nodes):
            raise ValueError("expected_nodes must contain non-empty strings")
        if len(set(expected_nodes)) != len(expected_nodes):
            raise ValueError("expected_nodes must not contain duplicates")
        nodes = sorted(set(expected_nodes))
        payload = {
            "expected_nodes": nodes,
            "source_generation": source_generation,
        }
        verification_values = (
            prior_source_generation,
            expected_snapshot_versions,
            snapshot_baseline_digest,
        )
        if any(value is not None for value in verification_values):
            if any(value is None for value in verification_values):
                raise ValueError(
                    "snapshot verification metadata must be supplied together"
                )
            payload.update({
                "prior_source_generation": prior_source_generation,
                "expected_snapshot_versions": expected_snapshot_versions,
                "snapshot_baseline_digest": snapshot_baseline_digest,
            })
        history = validate_journal(self.path, self.database_uuid)
        if any(run["state"] == "STARTED" for run in history["runs"].values()):
            raise UnresolvedRunError(
                "An unresolved rebuild run exists; automatic replacement is forbidden"
            )
        try:
            return self._append_event(lock, run_id, "STARTED", payload)
        except JournalWriteError:
            raise
        except (sqlite3.Error, JournalUnreadableError) as exc:
            try:
                history = validate_journal(self.path, self.database_uuid)
            except CohortJournalError as validation_error:
                raise JournalWriteError(
                    f"Could not persist or verify STARTED for run {run_id}; "
                    f"write error: {exc}; validation error: {validation_error}"
                ) from exc
            run = history["runs"].get(run_id)
            if run and run["state"] == "STARTED":
                return run["events"][0]
            raise JournalWriteError(
                f"Could not durably verify STARTED for run {run_id}: {exc}"
            ) from exc

    def append_succeeded(self, lock, run_id, snapshots):
        """Success recording is disabled until a coordinator verifies commits."""
        raise JournalWriteError(
            "SUCCEEDED recording is disabled until an authorized coordinator "
            "verifies the exact committed snapshot set"
        )

    def append_failed(self, lock, run_id, error):
        """Append an explicit failure; if this write fails STARTED stays pending."""
        if not isinstance(error, str) or not error:
            raise ValueError("error must be a non-empty string")
        return self._append_event(
            lock, run_id, "FAILED", {"error": error}
        )

    def read_history(self):
        return validate_journal(self.path, self.database_uuid)

    def pending_runs(self):
        history = self.read_history()
        return {
            run_id: run for run_id, run in history["runs"].items()
            if run["state"] == "STARTED"
        }

