import http.client
import json
import sqlite3
import subprocess
import sys
import threading
from pathlib import Path

import pytest

from src.tutor import drill_server
from tutor import schema_migrations
from tutor.learner_store import open_store


ROOT = Path(__file__).resolve().parents[1]
MIGRATE_SCHEMA_SCRIPT = ROOT / "scripts" / "migrate_schema.py"


def _run_central_migrations(database_path):
    return subprocess.run(
        [
            sys.executable,
            str(MIGRATE_SCHEMA_SCRIPT),
            "--database",
            str(database_path),
            "--create-database",
        ],
        cwd=ROOT,
        capture_output=True,
        text=True,
        timeout=30,
    )


def test_http_tutor_migration_first_startup_logs_event_and_preserves_data(
    tmp_path,
):
    database_path = tmp_path / "learner_store" / "learners.db"
    migration = _run_central_migrations(database_path)
    assert migration.returncode == 0, migration.stdout + migration.stderr

    initial_store = open_store(database_path)
    try:
        initial_store.load_learner("returning-learner")
        session_id = initial_store.start_session(
            "returning-learner",
            "algebra.quadratic.solve",
            session_id="preserved-session",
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

    server = drill_server.create_server(
        "127.0.0.1",
        0,
        store_path=database_path,
        learner_id="returning-learner",
    )
    thread = threading.Thread(target=server.serve_forever, daemon=True)
    thread_started = False
    try:
        thread.start()
        thread_started = True
        connection = http.client.HTTPConnection(
            "127.0.0.1", server.server_port, timeout=10
        )
        try:
            payload = {
                "learner_lines_latex": ["x = -4 or x = 3"],
                "attempt_id": "att_http_idempotent",
            }
            for _ in range(2):
                connection.request(
                    "POST",
                    "/grade",
                    body=json.dumps(payload),
                    headers={"Content-Type": "application/json"},
                )
                response = connection.getresponse()
                response_body = response.read()
                assert response.status == 200, response_body.decode("utf-8")
        finally:
            connection.close()
    finally:
        if thread_started:
            server.shutdown()
            thread.join(timeout=10)
        server.server_close()
        server.tutor_store.close()

    assert not thread.is_alive()
    conn = sqlite3.connect(database_path)
    try:
        assert conn.execute(
            "SELECT created_at FROM learner WHERE learner_id=?",
            ("returning-learner",),
        ).fetchone()[0] == learner_created_at
        assert tuple(conn.execute(
            "SELECT attempt_id, session_id, learner_id, response, error_type "
            "FROM attempt WHERE attempt_id=?",
            (attempt_id,),
        ).fetchone()) == existing_attempt
        attempts = conn.execute(
            "SELECT COUNT(*) FROM attempt WHERE session_id=?",
            (server.tutor_session["id"],),
        ).fetchone()[0]
        assert attempts == 1
        new_attempt = conn.execute(
            "SELECT attempt_id FROM attempt WHERE session_id=?",
            (server.tutor_session["id"],),
        ).fetchone()
        assert new_attempt == ("att_http_idempotent",)
        events = conn.execute(
            "SELECT event_type, learner_id, question_id, session_id, notes "
            "FROM learner_events WHERE learner_id=? AND session_id=?",
            ("returning-learner", server.tutor_session["id"]),
        ).fetchall()
        assert len(events) == 1
        event = events[0]
        assert event[:4] == (
            "DRILL_OUTCOME",
            "returning-learner",
            "2023_P1_Q1.1.1",
            server.tutor_session["id"],
        )
        assert json.loads(event[4])["drill_attempted"] is True
    finally:
        conn.close()


def test_http_tutor_startup_without_migration_prerequisites_is_read_only(
    tmp_path,
):
    missing_path = tmp_path / "absent" / "learners.db"
    with pytest.raises(
        schema_migrations.MigrationError,
        match="schema is not initialized",
    ):
        drill_server.create_server("127.0.0.1", 0, store_path=missing_path)
    assert not missing_path.exists()
    assert not missing_path.parent.exists()

    uninitialized_path = tmp_path / "uninitialized.db"
    conn = sqlite3.connect(uninitialized_path)
    try:
        conn.execute("CREATE TABLE preserved (value TEXT)")
        conn.execute("INSERT INTO preserved VALUES ('untouched')")
        conn.commit()
    finally:
        conn.close()
    before = uninitialized_path.read_bytes()

    with pytest.raises(schema_migrations.MigrationError):
        drill_server.create_server(
            "127.0.0.1", 0, store_path=uninitialized_path
        )

    assert uninitialized_path.read_bytes() == before
    conn = sqlite3.connect(uninitialized_path)
    try:
        assert conn.execute(
            "SELECT value FROM preserved"
        ).fetchone() == ("untouched",)
        assert conn.execute(
            "SELECT name FROM sqlite_schema WHERE type='table'"
        ).fetchall() == [("preserved",)]
    finally:
        conn.close()
