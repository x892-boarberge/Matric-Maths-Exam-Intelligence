"""Tests for the SQLite learner store and mastery evaluation."""
import json
import sqlite3
import sys
import tempfile
import pytest
from concurrent.futures import ThreadPoolExecutor
from threading import Barrier
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from src.tutor.learner_store import LearnerStoreStorageError, open_store
from src.tutor.schemas import MasteryState


def _store():
    tmp = Path(tempfile.mkdtemp()) / "test.db"
    return open_store(tmp)


def test_read_queries_raise_storage_error_when_attempt_table_is_missing():
    st = _store()
    try:
        st.conn.execute("DROP TABLE attempt")
        st.conn.commit()
        with pytest.raises(
            LearnerStoreStorageError,
            match="Could not query completed learner attempts",
        ):
            st.has_completed("learner-1", "question-1")
        with pytest.raises(
            LearnerStoreStorageError,
            match="Could not query the learner's last correct answer",
        ):
            st.last_correct_answer("learner-1", "question-1")
    finally:
        st.close()

def test_new_learner_created():
    st = _store()
    l = st.load_learner("L001")
    assert l["is_new"] is True
    l2 = st.load_learner("L001")
    assert l2["is_new"] is False
    st.close()


def test_session_and_attempts_saved():
    st = _store()
    st.load_learner("L001")
    sid = st.start_session("L001", "algebra.quadratic.solve")
    st.save_attempt(sid, "L001", "algebra.quadratic.solve",
                    "x = 2 or x = 3", "D_CORRECT", None, None, "none")
    st.end_session(sid)
    rows = st.conn.execute("SELECT COUNT(*) FROM attempt").fetchone()[0]
    assert rows == 1
    st.close()


def test_mastery_not_started_with_no_attempts():
    st = _store()
    st.load_learner("L001")
    m = st.get_mastery("L001", "algebra.quadratic.solve")
    assert m["mastery_state"] == MasteryState.NOT_STARTED.value
    st.close()


def test_mastery_practising_with_one_wrong_attempt():
    st = _store()
    st.load_learner("L001")
    sid = st.start_session("L001", "algebra.quadratic.solve")
    st.save_attempt(sid, "L001", "algebra.quadratic.solve",
                    "x = 5 or x = 2", "D_QUAD_SIGN_FLIP",
                    "M_SIGN_ERROR_FACTORISATION", "H0", "procedural")
    st.end_session(sid)
    state = st.recompute_mastery("L001", "algebra.quadratic.solve")
    assert state == MasteryState.PRACTISING.value
    st.close()


def test_mastery_near_mastery_after_one_passing_sitting():
    st = _store()
    st.load_learner("L001")
    sid = st.start_session("L001", "algebra.quadratic.solve")
    # 4 attempts, 3 correct
    for i in range(3):
        st.save_attempt(sid, "L001", "algebra.quadratic.solve",
                        "x = -5 or x = 2", "D_CORRECT", None, None, "none")
    st.save_attempt(sid, "L001", "algebra.quadratic.solve",
                    "x = 5 or x = 2", "D_QUAD_SIGN_FLIP",
                    "M_SIGN_ERROR_FACTORISATION", "H1", "procedural")
    st.end_session(sid)
    state = st.recompute_mastery("L001", "algebra.quadratic.solve")
    assert state == MasteryState.NEAR_MASTERY.value
    st.close()


def test_mastery_mastered_after_two_passing_sittings():
    st = _store()
    st.load_learner("L001")
    for s in range(2):
        sid = st.start_session("L001", "algebra.quadratic.solve")
        for i in range(3):
            st.save_attempt(sid, "L001", "algebra.quadratic.solve",
                            "x = -5 or x = 2", "D_CORRECT", None, None, "none")
        st.save_attempt(sid, "L001", "algebra.quadratic.solve",
                        "x = 5 or x = 2", "D_QUAD_SIGN_FLIP",
                        "M_SIGN_ERROR_FACTORISATION", "H1", "procedural")
        st.end_session(sid)
    state = st.recompute_mastery("L001", "algebra.quadratic.solve")
    assert state == MasteryState.MASTERED.value
    st.close()


def test_mastery_persists_across_store_reopen():
    import tempfile
    tmp = Path(tempfile.mkdtemp()) / "test.db"
    st1 = open_store(tmp)
    st1.load_learner("L001")
    sid = st1.start_session("L001", "algebra.quadratic.solve")
    st1.save_attempt(sid, "L001", "algebra.quadratic.solve",
                     "x = -5 or x = 2", "D_CORRECT", None, None, "none")
    st1.end_session(sid)
    st1.recompute_mastery("L001", "algebra.quadratic.solve")
    st1.close()

    st2 = open_store(tmp)
    m = st2.get_mastery("L001", "algebra.quadratic.solve")
    assert m["mastery_state"] in (MasteryState.PRACTISING.value,
                                   MasteryState.NEAR_MASTERY.value)
    st2.close()


def _save_learning_attempt(st, *, attempt_id="att_learning", learner_id="L-E",
                           provenance="unknown", response="x=2", evidence=None,
                           misconception_id="M_SIGN_ERROR_FACTORISATION"):
    return st.save_attempt(
        session_id="session-learning", learner_id=learner_id,
        skill_id="algebra.quadratic.solve", response=response,
        diagnosis_rule_id="D_SIGN_FLIP", misconception_id=misconception_id,
        hint_level="H1", error_type="procedural", evidence=evidence,
        question_id="2023_P1_Q1.1.1", provenance=provenance,
        attempt_id=attempt_id,
    )


def test_attempt_and_delivered_intervention_record_factual_evidence(tmp_path):
    st = open_store(tmp_path / "evidence.db")
    evidence = {
        "raw": {"question_id": "2023_P1_Q1.1.1", "final_answer": "x=2"},
        "interpretation": {"match_kind": "NO_MATCH"},
        "diagnosis": {"misconception_id": "M_SIGN_ERROR_FACTORISATION"},
        "decision": {"action": "teach_and_retry"},
    }
    attempt_id = _save_learning_attempt(
        st, provenance="development", evidence=evidence
    )
    attempt = st.conn.execute(
        "SELECT * FROM attempt WHERE attempt_id = ?", (attempt_id,)
    ).fetchone()
    stored = json.loads(attempt["evidence_json"])
    assert attempt["attempt_id"] == attempt_id
    assert attempt["question_id"] == "2023_P1_Q1.1.1"
    assert attempt["skill_id"] == "algebra.quadratic.solve"
    assert attempt["error_type"] == "procedural"
    assert attempt["misconception_id"] == "M_SIGN_ERROR_FACTORISATION"
    assert attempt["timestamp"]
    assert stored["raw"] == evidence["raw"]
    assert stored["_methodmarker"]["source_provenance"] == "development"
    assert st.get_attempt_provenance(attempt_id) == "development"

    version = st.interventions.content_version({"objective_id": "TO_1"})
    intervention_id = st.interventions.record_delivered_intervention(
        attempt_id, "objective-1", "worked_example", "Objective delivered",
        version,
        assistance={"kind": "teaching_objective", "hint_level": "H1"},
        post_teaching_assessment={
            "kind": "objective_probe", "available": True, "correct": False,
        },
        details={"objective_id": "TO_1"},
    )
    intervention = st.interventions.get(intervention_id)
    context = json.loads(intervention["context"])
    assert intervention["learner_id"] == attempt["learner_id"]
    assert intervention["question_id"] == attempt["question_id"]
    assert intervention["skill_id"] == attempt["skill_id"]
    assert context["attempt_id"] == attempt_id
    assert context["source_provenance"] == "development"
    assert context["version"] == version
    assert context["assistance"]["observed_hint_level"] == "H1"
    assert context["post_teaching_assessment"]["correct"] is False
    assert "probe_attempt" not in context and "response" not in context
    st.close()


def test_attempt_and_delivery_retries_are_idempotent_and_conflicts_fail(tmp_path):
    st = open_store(tmp_path / "idempotency.db")
    evidence = {"raw": {"final_answer": "x=2"}}
    attempt_id = _save_learning_attempt(st, evidence=evidence)
    assert _save_learning_attempt(st, evidence=evidence) == attempt_id
    assert st.conn.execute(
        "SELECT COUNT(*) FROM attempt WHERE attempt_id = ?", (attempt_id,)
    ).fetchone()[0] == 1
    try:
        _save_learning_attempt(st, response="different", evidence=evidence)
    except ValueError as exc:
        assert "different learning evidence" in str(exc)
    else:
        raise AssertionError("attempt ID reuse with different facts must fail")
    assert st.conn.execute(
        "SELECT response FROM attempt WHERE attempt_id = ?", (attempt_id,)
    ).fetchone()[0] == "x=2"

    args = dict(
        attempt_id=attempt_id, delivery_key="objective-1", action_type="hint",
        action_desc="A hint was delivered", version="sha256:" + "1" * 64,
    )
    first = st.interventions.record_delivered_intervention(**args)
    assert st.interventions.record_delivered_intervention(**args) == first
    assert st.conn.execute(
        "SELECT COUNT(*) FROM intervention WHERE intervention_id = ?", (first,)
    ).fetchone()[0] == 1
    st.close()


def test_concurrent_duplicate_attempt_and_delivery_writes_are_safe(tmp_path):
    path = tmp_path / "concurrent.db"
    left, right = open_store(path), open_store(path)
    barriers = (Barrier(2), Barrier(2))

    def record(st):
        barriers[0].wait()
        attempt_id = _save_learning_attempt(
            st, attempt_id="att_concurrent", learner_id="L-concurrent",
            provenance="synthetic", evidence={"raw": {"final_answer": "x"}},
        )
        barriers[1].wait()
        delivery_id = st.interventions.record_delivered_intervention(
            attempt_id, "objective-1", "worked_example", "Example delivered",
            st.interventions.content_version({"lesson": "version-1"}),
        )
        return attempt_id, delivery_id

    with ThreadPoolExecutor(max_workers=2) as pool:
        results = list(pool.map(record, (left, right)))
    assert results[0] == results[1]
    assert left.conn.execute(
        "SELECT COUNT(*) FROM attempt WHERE attempt_id = 'att_concurrent'"
    ).fetchone()[0] == 1
    assert left.conn.execute(
        "SELECT COUNT(*) FROM intervention WHERE intervention_id = ?",
        (results[0][1],),
    ).fetchone()[0] == 1
    assert left.get_attempt_provenance(results[0][0]) == "synthetic"
    left.close()
    right.close()


def test_four_provenance_tiers_and_historical_unknown_are_preserved(tmp_path):
    st = open_store(tmp_path / "provenance.db")
    for index, tier in enumerate(("real_learner", "development", "synthetic", "unknown")):
        attempt_id = _save_learning_attempt(
            st, attempt_id=f"att_tier_{index}", learner_id=f"L-{index}",
            provenance=tier,
        )
        assert st.get_attempt_provenance(attempt_id) == tier

    st.conn.execute(
        "INSERT INTO attempt (attempt_id, session_id, learner_id, skill_id, "
        "timestamp, response, diagnosis_rule_id, error_type, evidence_json) "
        "VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)",
        ("att_historical", "old-session", "old-learner", "skill",
         "2020-01-01T00:00:00Z", "old response", "old-rule", "unknown",
         '{"raw":{"x":1}}'),
    )
    st.conn.commit()
    before = st.conn.execute(
        "SELECT evidence_json FROM attempt WHERE attempt_id='att_historical'"
    ).fetchone()[0]
    assert st.get_attempt_provenance("att_historical") == "unknown"
    assert st.conn.execute(
        "SELECT evidence_json FROM attempt WHERE attempt_id='att_historical'"
    ).fetchone()[0] == before
    try:
        _save_learning_attempt(st, attempt_id="att_bad_tier", provenance="guessed")
    except ValueError:
        pass
    else:
        raise AssertionError("unsupported provenance must fail")
    st.close()


def test_non_real_provenance_never_counts_as_real_teaching_effectiveness(tmp_path):
    st = open_store(tmp_path / "effectiveness-provenance.db")
    for index, tier in enumerate(("real_learner", "development", "synthetic", "unknown")):
        intervention_id = f"inv_effect_{index}"
        context = json.dumps({"source_provenance": tier})
        st.conn.execute(
            "INSERT INTO intervention (intervention_id, learner_id, skill_id, "
            "action_type, action_desc, applied_at, context, discovery_id) "
            "VALUES (?, ?, ?, ?, ?, ?, ?, ?)",
            (intervention_id, f"L-{index}", "skill", "hint", "delivered",
             "2026-01-01T00:00:00Z", context, "disc-learning"),
        )
        st.conn.execute(
            "INSERT INTO outcome (outcome_id, intervention_id, learner_id, "
            "measured_at, measurement_kind, result) VALUES (?, ?, ?, ?, ?, ?)",
            (f"out_effect_{index}", intervention_id, f"L-{index}",
             "2026-01-02T00:00:00Z", "follow_up", "improved"),
        )
    st.conn.execute(
        "INSERT INTO intervention (intervention_id, learner_id, skill_id, "
        "action_type, action_desc, applied_at, context, discovery_id) "
        "VALUES (?, ?, ?, ?, ?, ?, ?, ?)",
        ("inv_historical_unknown", "L-old", "skill", "hint", "legacy",
         "2020-01-01T00:00:00Z", "{}", "disc-learning"),
    )
    st.conn.execute(
        "INSERT INTO outcome (outcome_id, intervention_id, learner_id, "
        "measured_at, measurement_kind, result) VALUES (?, ?, ?, ?, ?, ?)",
        ("out_historical_unknown", "inv_historical_unknown", "L-old",
         "2020-01-02T00:00:00Z", "follow_up", "improved"),
    )
    st.conn.commit()

    effect = st.interventions.effectiveness("disc-learning")
    summary = st.interventions.summary()
    assert effect == {
        "discovery_id": "disc-learning", "available": True,
        "total": 1, "improved": 1, "unchanged": 0,
        "worsened": 0, "rate": 1.0,
    }
    assert summary == {
        "interventions": 1, "outcomes": 1, "improved": 1,
        "available": True, "measured_rate": 1.0,
    }
    st.conn.execute("DELETE FROM outcome WHERE intervention_id='inv_effect_0'")
    st.conn.execute("DELETE FROM intervention WHERE intervention_id='inv_effect_0'")
    st.conn.commit()
    assert st.interventions.effectiveness("disc-learning")["available"] is False
    assert st.interventions.effectiveness("disc-learning")["rate"] is None
    assert st.interventions.summary()["available"] is False
    assert st.interventions.summary()["measured_rate"] is None
    st.close()


def test_discovery_effectiveness_signal_requires_real_provenance():
    from src.tutor.discovery_store import compute_confidence

    assert compute_confidence({"successful_intervention": True}) == 0.0
    assert compute_confidence({
        "successful_intervention": True,
        "successful_intervention_provenance": "development",
    }) == 0.0
    assert compute_confidence({
        "successful_intervention": True,
        "successful_intervention_provenance": "real_learner",
    }) == 0.20


def test_parameterized_attempt_write_keeps_sql_shaped_values_as_data(tmp_path):
    st = open_store(tmp_path / "sql-shaped.db")
    shaped = "x'); DROP TABLE attempt;--"
    attempt_id = st.save_attempt(
        "session-safe", shaped, "algebra.quadratic.solve", shaped,
        "D_SAFE", None, None, "unknown", question_id=shaped,
        attempt_id="att_sql_shaped",
    )
    row = st.conn.execute(
        "SELECT learner_id, response, question_id FROM attempt WHERE attempt_id = ?",
        (attempt_id,),
    ).fetchone()
    assert tuple(row) == (shaped, shaped, shaped)
    assert st.conn.execute(
        "SELECT COUNT(*) FROM sqlite_master WHERE type='table' AND name='attempt'"
    ).fetchone()[0] == 1
    st.close()


def test_attempt_and_delivery_failures_roll_back_without_partial_rows(tmp_path):
    st = open_store(tmp_path / "rollback.db")
    st.conn.execute(
        "CREATE TRIGGER fail_attempt BEFORE INSERT ON attempt "
        "BEGIN SELECT RAISE(ABORT, 'injected attempt failure'); END"
    )
    st.conn.commit()
    try:
        _save_learning_attempt(st, attempt_id="att_failed")
    except sqlite3.IntegrityError:
        pass
    else:
        raise AssertionError("injected attempt write failure must raise")
    assert not st.conn.in_transaction
    assert st.conn.execute(
        "SELECT COUNT(*) FROM attempt WHERE attempt_id='att_failed'"
    ).fetchone()[0] == 0

    st.conn.execute("DROP TRIGGER fail_attempt")
    st.conn.commit()
    attempt_id = _save_learning_attempt(st, attempt_id="att_delivery_failure")
    st.conn.execute(
        "CREATE TRIGGER fail_intervention BEFORE INSERT ON intervention "
        "BEGIN SELECT RAISE(ABORT, 'injected delivery failure'); END"
    )
    st.conn.commit()
    try:
        st.interventions.record_delivered_intervention(
            attempt_id, "delivery-failure", "hint", "Delivered hint",
            "sha256:" + "2" * 64,
        )
    except sqlite3.IntegrityError:
        pass
    else:
        raise AssertionError("injected delivery failure must raise")
    assert not st.conn.in_transaction
    assert st.conn.execute("SELECT COUNT(*) FROM intervention").fetchone()[0] == 0
    assert st.conn.execute(
        "SELECT COUNT(*) FROM attempt WHERE attempt_id = ?", (attempt_id,)
    ).fetchone()[0] == 1
    st.close()


def test_selected_teaching_is_not_recorded_until_delivery_completes(tmp_path):
    from src.tutor.drill import record_teaching_objective_delivery

    st = open_store(tmp_path / "delivery-gate.db")
    attempt_id = _save_learning_attempt(st, attempt_id="att_delivery_gate")
    objective = {
        "objective_id": "TO_TEST",
        "lesson": {
            "example": {"problem": "x+1=2", "work": ["x=1"]},
            "probe": {"problem": "x+2=4", "expected": "x=2"},
        },
    }
    assert record_teaching_objective_delivery(
        st, attempt_id, objective, {"completed": False}
    ) is None
    assert st.conn.execute("SELECT COUNT(*) FROM intervention").fetchone()[0] == 0

    intervention_id = record_teaching_objective_delivery(
        st, attempt_id, objective,
        {"completed": True, "probe_attempt": "x=2", "probe_correct": True},
    )
    context = json.loads(st.interventions.get(intervention_id)["context"])
    assert context["post_teaching_assessment"] == {
        "kind": "teaching_objective_probe", "available": True, "correct": True,
    }
    assert "x=2" not in json.dumps(context)
    st.close()


def test_missing_diagnosis_and_delivery_remain_unavailable(tmp_path):
    st = open_store(tmp_path / "missing-facts.db")
    attempt_id = st.save_attempt(
        "session-missing", "learner-missing", "algebra.quadratic.solve",
        "unclassified response", "", None, None, "unknown",
        attempt_id="att_missing_diagnosis",
    )
    row = st.conn.execute(
        "SELECT diagnosis_rule_id, misconception_id, hint_level FROM attempt WHERE attempt_id = ?",
        (attempt_id,),
    ).fetchone()
    assert row["diagnosis_rule_id"] == ""
    assert row["misconception_id"] is None
    assert row["hint_level"] is None
    assert st.conn.execute("SELECT COUNT(*) FROM intervention").fetchone()[0] == 0
    st.close()




def test_main_drill_saves_wrong_attempt_and_only_the_displayed_sibling(tmp_path, monkeypatch):
    from src.tutor import drill
    from src.tutor.schemas import Problem, WorkingStep, WorkingSubmission

    st = open_store(tmp_path / "main-drill-evidence.db")
    problem = Problem(
        problem_id="test-question-1",
        skill_id="algebra.quadratic.solve",
        topic="Algebra",
        subtopic="Quadratics",
        structure_type="routine",
        prompt="Solve x^2 = 4",
        expected_answer="x = -2 or x = 2",
    )
    submissions = iter((
        WorkingSubmission(
            steps=[WorkingStep(index=1, raw_text="x = 4")], final_answer="x = 4"
        ),
        "NEXT",
    ))
    sibling = {"problem": "x^2 = 9", "steps": ["x = -3 or x = 3"], "note": ""}
    monkeypatch.setattr(drill, "route_template", lambda *_args: "test-template")
    monkeypatch.setattr(drill, "_load_pool", lambda *_args: [{"problem": "unused"}])
    monkeypatch.setattr(drill, "SITTING_SIZE", 1)
    monkeypatch.setattr(drill, "PASS_THRESHOLD", 1)
    monkeypatch.setattr(drill, "_collect_working", lambda *_args: next(submissions))
    monkeypatch.setattr(drill, "_step_feedback", lambda *_args: None)
    monkeypatch.setattr(drill.teaching_objectives, "find_for", lambda *_args: None)
    monkeypatch.setattr(drill, "_show_sibling", lambda *_args: sibling)
    monkeypatch.setattr(drill, "_try_recompute_mastery", lambda *_args: None)
    monkeypatch.setattr("builtins.input", lambda *_args: "n")

    result = drill.run(
        engine=None, store=st, learner_id="learner-drill", session_id="session-drill",
        anchor=problem, interactive_input=True,
    )
    attempt = st.conn.execute(
        "SELECT attempt_id, question_id, skill_id, response, error_type, evidence_json "
        "FROM attempt WHERE learner_id = ?", ("learner-drill",),
    ).fetchone()
    assert result["exit_reason"] == "completed"
    assert attempt is not None
    assert attempt["question_id"] == problem.problem_id
    assert attempt["skill_id"] == problem.skill_id
    assert attempt["response"] == "x = 4"
    assert attempt["error_type"] != "none"
    assert json.loads(attempt["evidence_json"])["_methodmarker"][
        "source_provenance"
    ] == "unknown"
    delivery = st.conn.execute(
        "SELECT * FROM intervention WHERE learner_id = ?", ("learner-drill",)
    ).fetchone()
    assert delivery is not None
    delivery_context = json.loads(delivery["context"])
    assert delivery_context["attempt_id"] == attempt["attempt_id"]
    assert delivery_context["source_provenance"] == "unknown"
    assert delivery["action_type"] == "worked_example"
    assert delivery_context["version"].startswith("sha256:")
    st.close()
