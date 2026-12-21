"""Keyboard and CLI share the canonical exam assessment; no competing grader."""
import json
import pytest
from src.tutor.exam_assessment import assess_exam
from src.tutor import keyboard_assessment
from src.tutor.question_loader import load_year_questions
from src.tutor.whole_paper_quality_gate import create_fresh_database
from src.tutor.learner_store import open_production_store


@pytest.mark.parametrize("qid,lines", [
    ("2025_P1_Q1.1.1", ["x+5=0", "x=5 or x=2"]),
    ("2025_P1_Q9.2", ["f''(x)=6x-16", "f''(x)<0"]),
    ("2024_P1_Q7.1", ["A=R14706.5"]),
])
def test_same_marks_diagnosis_and_presentation_as_exam(tmp_path, monkeypatch, qid, lines):
    year,paper,_ = qid.split("_",2)
    p=next(x for x in load_year_questions(int(year),paper=paper) if x.problem_id==qid)
    db=tmp_path/"learners.sqlite";create_fresh_database(db)
    store=open_production_store(db)
    monkeypatch.setattr(keyboard_assessment.legacy_helpers,"grade_submission",
                       lambda *a,**k: pytest.fail("experimental brain invoked"))
    try:
        store.load_learner("synthetic")
        store.start_session("synthetic",p.skill_id,session_id="s")
        a=assess_exam(p,lines)
        response=keyboard_assessment.grade_submission(store,"synthetic","s",p,lines,attempt_id="test")
        again=keyboard_assessment.grade_submission(store,"synthetic","s",p,lines,attempt_id="test")
        assert response["mark"]=={"awarded":a.awarded,"total":a.total}==again["mark"]
        assert response["misconception_id"]==a.diagnosis.misconception_id
        assert response["presentation"]==a.presentation
        ev=json.loads(store.conn.execute("SELECT evidence_json FROM attempt WHERE attempt_id='test'").fetchone()[0])
        assert ev["interpretation"]["full_method"]==a.full_method
        assert ev["presentation"]==a.presentation
        assert store.conn.execute("SELECT COUNT(*) FROM attempt").fetchone()[0]==1
    finally:
        store.close()


def test_keyboard_does_not_bind_publicly(tmp_path):
    from src.tutor.drill_server import create_server
    with pytest.raises(ValueError,match="loopback-only"):
        create_server("0.0.0.0",0,store_path=tmp_path/"never-created.sqlite")
