import sqlite3
from contextlib import closing
import pytest
from src.tutor.moap_export_reader import read_history

def test_read_only(tmp_path):
    path=tmp_path/"export.db"
    with closing(sqlite3.connect(path)) as conn:
        conn.execute("CREATE TABLE research_assessment(assessment_id TEXT, learner_id TEXT,timestamp TEXT,origin TEXT,purpose TEXT,assisted INTEGER,previously_exposed INTEGER,mathematically_verified INTEGER,passed INTEGER)")
        conn.execute("INSERT INTO research_assessment VALUES (?,?,?,?,?,?,?,?,?)",("a","l","2026-01-01T00:00:00Z","synthetic","independent_reassessment",0,0,1,1))
        conn.commit()
    before=path.read_bytes()
    assert read_history(path,{"a":"algebra"}).correct.tolist()==[True]
    assert path.read_bytes()==before
    with pytest.raises(ValueError):
        read_history(path,{"unknown":"algebra"})
