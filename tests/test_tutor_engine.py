import json
import sys
import pathlib

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parents[1]))

from src.tutor.schemas import (
    LearnerState,
    Problem,
    ActionType,
    HintLevel,
    ErrorType,
    MasteryState,
)
from src.tutor.tutor_engine import TutorEngine


def _problem(skill_id, prompt, expected, topic="T", sub="S"):
    return Problem(
        problem_id="t1",
        skill_id=skill_id,
        topic=topic,
        subtopic=sub,
        structure_type="routine",
        prompt=prompt,
        expected_answer=expected,
    )


def test_r1_no_worked_solution_on_first_attempt():
    engine = TutorEngine()
    p = _problem("algebra.quadratic.solve", "Solve", "x = 2 or x = 3")
    s = LearnerState(learner_id="L", skill_id=p.skill_id)
    a = engine.step(s, p, "x = 2 or x = -3")
    assert a.action != ActionType.OFFER_WORKED_STEP or a.hint_level != HintLevel.H4
    assert "x = 2 or x = 3" not in a.tutor_message


def test_r2_diagnosis_always_produced():
    engine = TutorEngine()
    p = _problem("algebra.quadratic.solve", "Solve", "x = 2 or x = 3")
    s = LearnerState(learner_id="L", skill_id=p.skill_id)
    a = engine.step(s, p, "garbage")
    assert a.diagnosis is not None
    assert a.diagnosis.rule_id


def test_r3_single_intervention_pattern():
    engine = TutorEngine()
    p = _problem("algebra.quadratic.solve", "Solve", "x = 2 or x = 3")
    s = LearnerState(learner_id="L", skill_id=p.skill_id)
    a = engine.step(s, p, "x = 2 or x = -3")
    assert a.intervention.intervention_pattern


def test_r5_hint_escalation_gradual():
    engine = TutorEngine()
    p = _problem("trig.reduction.simplify", "Simplify", "sin theta")
    s = LearnerState(learner_id="L", skill_id=p.skill_id)
    a1 = engine.step(s, p, "costheta")
    a2 = engine.step(s, p, "costheta")
    assert a1.hint_level is not None and a2.hint_level is not None


def test_r7_no_mastery_from_single_correct():
    engine = TutorEngine()
    p = _problem("algebra.quadratic.solve", "Solve", "x = 2 or x = 3")
    s = LearnerState(learner_id="L", skill_id=p.skill_id)
    a = engine.step(s, p, "x = 2 or x = 3")
    assert a.next_state.mastery_state != MasteryState.MASTERED


def test_r8_mastery_needs_multiple_correct():
    engine = TutorEngine()
    p = _problem("algebra.quadratic.solve", "Solve", "x = 2 or x = 3")
    s = LearnerState(learner_id="L", skill_id=p.skill_id)
    for _ in range(3):
        a = engine.step(s, p, "x = 2 or x = 3")
        s = a.next_state
    assert s.mastery_state == MasteryState.MASTERED


def test_r9_offer_analogue_after_repeated_failure():
    """After 6 failed attempts, the tutor offers a worked analogue.
    It does not end the session and does not label the learner."""
    engine = TutorEngine()
    p = _problem("trig.reduction.simplify", "Simplify", "sin theta")
    s = LearnerState(learner_id="L", skill_id=p.skill_id)
    a = None
    for _ in range(6):
        a = engine.step(s, p, "zzz")
        s = a.next_state
    assert a.action == ActionType.OFFER_WORKED_ANALOGUE
    # The session must not be flagged for human and must not end
    assert a.action != ActionType.FLAG_FOR_HUMAN


def test_r10_provenance_always_set():
    engine = TutorEngine()
    p = _problem("algebra.quadratic.solve", "Solve", "x = 2 or x = 3")
    s = LearnerState(learner_id="L", skill_id=p.skill_id)
    a = engine.step(s, p, "x = 2 or x = -3")
    assert a.intervention.provenance is not None


def test_final_only_sign_mismatch_remains_uncertain():
    engine = TutorEngine()
    p = _problem("algebra.quadratic.solve", "Solve", "x = 2 or x = 3")
    s = LearnerState(learner_id="L", skill_id=p.skill_id)
    a = engine.step(s, p, "x = 2 or x = -3")
    assert a.diagnosis.error_type == ErrorType.UNKNOWN
    assert a.diagnosis.misconception_id is None


def test_engine_diagnoses_sign_error_when_factor_work_is_visible():
    from src.tutor.schemas import WorkingStep, WorkingSubmission

    engine = TutorEngine(use_llm_phraser=False)
    p = _problem("algebra.quadratic.solve", "Solve for x: x(x+7)=0", "x=0 or x=-7")
    s = LearnerState(learner_id="L", skill_id=p.skill_id)
    response = WorkingSubmission(
        steps=[
            WorkingStep(index=1, raw_text="x+7=0", source="synthetic"),
            WorkingStep(index=2, raw_text="x=7", source="synthetic"),
            WorkingStep(index=3, raw_text="x=0 or x=7", source="synthetic"),
        ],
        source="synthetic",
        final_answer="x=0 or x=7",
    )
    action = engine.step(s, p, response)
    assert action.diagnosis.misconception_id == "M_SIGN_ERROR_READING_ROOT"


def test_disengage_no_full_solution():
    engine = TutorEngine()
    p = _problem("algebra.quadratic.solve", "Solve", "x = 2 or x = 3")
    s = LearnerState(learner_id="L", skill_id=p.skill_id)
    a = engine.step(s, p, "just give me the answer")
    assert "x = 2 or x = 3" not in a.tutor_message.lower()


def test_engine_capture_keeps_policy_and_separates_selection_from_delivery(tmp_path):
    from src.tutor.learner_store import open_store

    problem = _problem("algebra.quadratic.solve", "Solve", "x = 2 or x = 3")
    response = "x = 2 or x = -3"
    baseline = TutorEngine(use_llm_phraser=False).step(
        LearnerState(learner_id="L", skill_id=problem.skill_id),
        problem,
        response,
    )

    store = open_store(tmp_path / "engine-evidence.db")
    store.start_session("L", problem.skill_id, session_id="engine-session")
    engine = TutorEngine(
        use_llm_phraser=False, learner_store=store, session_id="engine-session"
    )
    action = engine.step(
        LearnerState(learner_id="L", skill_id=problem.skill_id), problem, response
    )
    assert action.attempt_id
    assert (
        action.action, action.hint_level, action.diagnosis.error_type,
        action.diagnosis.misconception_id, action.tutor_message,
    ) == (
        baseline.action, baseline.hint_level, baseline.diagnosis.error_type,
        baseline.diagnosis.misconception_id, baseline.tutor_message,
    )
    assert store.get_attempt_provenance(action.attempt_id) == "unknown"
    assert store.conn.execute("SELECT COUNT(*) FROM intervention").fetchone()[0] == 0

    intervention_id = engine.record_delivered_action(action)
    assert intervention_id
    context = json.loads(store.interventions.get(intervention_id)["context"])
    assert context["attempt_id"] == action.attempt_id
    assert context["source_provenance"] == "unknown"
    assert context["version"].startswith("sha256:")
    assert store.conn.execute("SELECT COUNT(*) FROM intervention").fetchone()[0] == 1
    store.close()


def test_session_log_does_not_write_learner_answer_or_echoed_message(tmp_path):
    from src.tutor.event_log import SessionLogger

    private_answer = "PRIVATE_LEARNER_ANSWER_MARKER_49"
    log_path = tmp_path / "session.jsonl"
    logger = SessionLogger("session-private", log_path)
    problem = _problem("algebra.quadratic.solve", "Solve", "x = 2 or x = 3")
    engine = TutorEngine(session_logger=logger, use_llm_phraser=False)
    engine.step(
        LearnerState(learner_id="L-private", skill_id=problem.skill_id),
        problem,
        private_answer,
    )
    logger.close()
    log_text = log_path.read_text(encoding="utf-8")
    assert private_answer not in log_text
    assert '"response"' not in log_text
    assert '"message"' not in log_text
