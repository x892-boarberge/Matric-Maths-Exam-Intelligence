from __future__ import annotations

import json
from types import SimpleNamespace

from scripts.cli_tutor import _variant_attempt_identity
from src.tutor.learner_store import open_store


QUESTION_ID = "2025_P1_Q1.1.1"
VERSION_ID = "cv1:sha256:" + "a" * 64
VARIANT = {
    "variant_id": "2025_P1_Q1.1.1_SET_03",
    "source_question_id": QUESTION_ID,
    "variant_question": "Solve the displayed quadratic equation.",
    "step_scheme": [{"index": 1, "marks": 1}],
    "_content_version": {
        "content_version_id": VERSION_ID,
        "pool_sha256": "b" * 64,
        "marking_rule_version": "sha256:" + "c" * 64,
        "use_scope": "FORMATIVE_ONLY",
        "version_source": "append_only_content_registry",
    },
}
PROBLEM = SimpleNamespace(problem_id=QUESTION_ID, skill_id="algebra.quadratic.solve")


def _save_variant_attempt(store, *, learner_id: str, session_id: str, identity=None):
    evidence = {
        "version": 2,
        "raw": {
            "question_id": "VAR_Q1.1.1",
            "is_variant": True,
            "source_question": QUESTION_ID,
            "learner_lines": ["x=2"],
        },
    }
    if identity is not None:
        evidence["variant_identity"] = identity
    store.save_attempt(
        session_id=session_id,
        learner_id=learner_id,
        skill_id=PROBLEM.skill_id,
        response="x=2",
        diagnosis_rule_id="",
        misconception_id=None,
        hint_level=None,
        error_type="match",
        evidence=evidence,
        question_id="VAR_Q1.1.1",
        provenance="synthetic",
    )


def test_variant_identity_tracks_version_prompt_and_repeats_without_backfill(tmp_path):
    store = open_store(tmp_path / "synthetic.sqlite")
    learner_id = "synthetic-variant-evidence"
    session_id = "synthetic-variant-evidence-session"
    store.load_learner(learner_id)
    store.start_session(learner_id, PROBLEM.skill_id, session_id=session_id)
    try:
        first = _variant_attempt_identity(store, learner_id, PROBLEM, VARIANT)
        assert first["identity_status"] == "TRACEABLE"
        assert first["source_question_id"] == QUESTION_ID
        assert first["variant_id"] == VARIANT["variant_id"]
        assert first["content_version_id"] == VERSION_ID
        assert first["pool_sha256"] == "b" * 64
        assert first["prompt_snapshot"] == VARIANT["variant_question"]
        assert first["practice_mode"] == "formative_variant_practice"
        assert first["independent_assessment"] is False
        assert first["exposure"]["state"] == "FIRST_TRACKED_IN_VERSION"
        assert first["exposure"]["exposure_number_in_version"] == 1
        _save_variant_attempt(store, learner_id=learner_id, session_id=session_id, identity=first)

        second = _variant_attempt_identity(store, learner_id, PROBLEM, VARIANT)
        assert second["exposure"]["state"] == "REPEATED_IN_VERSION"
        assert second["exposure"]["prior_exposure_count_in_version"] == 1
        assert second["exposure"]["exposure_number_in_version"] == 2
        _save_variant_attempt(store, learner_id=learner_id, session_id=session_id, identity=second)

        _save_variant_attempt(store, learner_id=learner_id, session_id=session_id)
        before = store.conn.execute(
            "SELECT evidence_json FROM attempt WHERE learner_id=? ORDER BY rowid",
            (learner_id,),
        ).fetchall()
        third = _variant_attempt_identity(store, learner_id, PROBLEM, VARIANT)
        assert third["identity_status"] == "TRACEABLE_WITH_LEGACY_HISTORY_GAP"
        assert third["exposure"]["state"] == "LEGACY_HISTORY_INCOMPLETE"
        assert third["exposure"]["unidentified_legacy_exposure_count"] == 1
        assert third["exposure"]["prior_exposure_count_in_version"] == 2

        # Legacy evidence remains as originally recorded; no identity is inferred or backfilled.
        raw_events = [json.loads(row[0]) for row in before]
        assert "variant_identity" not in raw_events[2]
    finally:
        store.close()
