from src.tutor.learner_store import open_store


def test_open_store_initializes_learner_events(tmp_path):
    path = tmp_path / "learner.sqlite"
    assert not path.exists()
    for _ in range(2):
        store = open_store(path)
        try:
            assert store.conn.execute("SELECT name FROM sqlite_master WHERE type='table' AND name='learner_events'").fetchone() is not None
        finally:
            store.close()
