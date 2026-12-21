from src.tutor.learner_store import open_store
from src.tutor.schema_migrations import apply_schema_migrations


def test_explicit_migration_initializes_learner_events_idempotently(tmp_path):
    path = tmp_path / "learner.sqlite"
    assert not path.exists()
    store = open_store(path)
    try:
        assert store.conn.execute("SELECT name FROM sqlite_master WHERE type='table' AND name='schema_migrations'").fetchone() is None
        for _ in range(2):
            apply_schema_migrations(path)
            assert store.conn.execute("SELECT name FROM sqlite_master WHERE type='table' AND name='learner_events'").fetchone() is not None
    finally:
        store.close()
