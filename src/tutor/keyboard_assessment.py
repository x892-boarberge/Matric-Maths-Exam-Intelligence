"""Keyboard transport adapter; Tanaka's canonical exam assessment makes decisions.

Legacy corpus/LaTeX helpers remain temporarily imported as read-only utilities.
The old experimental grader is not called; neither local quadratic heuristics
nor sibling generation may override approved exam marks.
"""
from dataclasses import asdict
from pathlib import Path

from . import drill as legacy_helpers
from . import slash_commands, teaching_objectives
from .exam_assessment import assess_exam
from .learner_feedback import build_feedback
from .intervention_selector import select_intervention_with_source
from .presentation_assessment import append_feedback
from .variant_pool_identity import verified_pool_path

ROOT = Path(__file__).resolve().parents[2]


def grade_submission(store, learner_id, session_id, anchor, learner_lines,
                     sbc_message="", attempt_id=None):
    if not isinstance(learner_lines, list) or not learner_lines or len(learner_lines) > 100:
        raise ValueError("a submission requires 1–100 working lines")
    if any(not isinstance(line, str) or len(line) > 4000 for line in learner_lines):
        raise ValueError("invalid working line")
    expanded = [slash_commands.expand(line) for line in learner_lines]
    plain = [legacy_helpers._latex_to_plain(line) for line in expanded]
    assessment = assess_exam(anchor, plain, allow_trusted_inline=True)
    d = assessment.diagnosis
    selection = select_intervention_with_source(d)[0] if d.misconception_id else None
    if assessment.total:
        match = ("MATCH" if assessment.full_credit and not d.misconception_id
                 else "PARTIAL" if assessment.awarded else "NO_MATCH")
    else:
        match = assessment.answer.kind.value.upper()
    if d.misconception_id:
        message = d.explanation
    elif assessment.full_method:
        message = "Full method. All memo steps shown."
    elif assessment.full_credit:
        message = "Full marks under the official answer-only rule. Intermediate working was not demonstrated."
    elif assessment.exact_answer and assessment.total:
        message = "Answer matches the memo, but the method is incomplete."
    elif assessment.exact_answer:
        message = "Answer matches the memo. Method marks are not assessable."
    else:
        message = "Show the mathematical method so it can be checked."
    # Do not count a coincidentally correct response with incomplete method as
    # mastery. All keyboard submissions retain the honest unknown provenance.
    error_type = d.error_type.value
    if not assessment.full_method and error_type == "none":
        error_type = "unknown"
    evidence = {
        "version": 2,
        "raw": {"question_id": anchor.problem_id, "skill_id": anchor.skill_id,
                "learner_lines": plain, "original_latex": list(learner_lines),
                "final_answer": plain[-1], "line_count": len(plain),
                "sbc_message": str(sbc_message)[:400]},
        "interpretation": {"match_kind": assessment.answer.kind.value,
                           "marking": assessment.marking, "full_method": assessment.full_method},
        "diagnosis": {**asdict(d), "error_type": d.error_type.value},
        "presentation": assessment.presentation,
    }
    recorded = store.save_attempt(session_id, learner_id, anchor.skill_id,
                                  "\n".join(plain)[:500], d.rule_id, d.misconception_id,
                                  None, error_type, evidence=evidence,
                                  question_id=anchor.problem_id, provenance="unknown",
                                  attempt_id=attempt_id)
    mastery = store.recompute_mastery(learner_id, anchor.skill_id)
    info = legacy_helpers.misconception_info(d.misconception_id)
    from .template_router import route_template
    shape = legacy_helpers._shape_for_template(route_template(anchor.skill_id, anchor.prompt))
    corpus = legacy_helpers.corpus_for_skill(anchor.skill_id, shape=shape, anchor_subq=anchor.problem_id.split("_Q", 1)[-1])
    objective = teaching_objectives.find_for(d.misconception_id, question_id=anchor.problem_id) if d.misconception_id else None
    # Former worked-sibling experience remains an authorized formative example.
    # Never generate an unapproved variant for the keyboard.
    sibling = None
    if match != "MATCH":
        pool = verified_pool_path(ROOT / "data/processed/tutor/variant_pools", anchor)
        if pool:
            example = next((v for v in pool[1] if v.get("demonstration")), None)
            if example:
                sibling = {"problem": example["variant_question"],
                           "steps": str(example["demonstration"]).splitlines(),
                           "note": "Worked formative example, not an independent assessment.",
                           "variant_id": example.get("variant_id")}
    memo_steps = [{"index": s.get("index"), "desc": s.get("desc"), "marks": s.get("marks"),
                   "status": s.get("match_status"), "first_form": None}
                  for s in (assessment.marking or {}).get("steps", [])]
    feedback = build_feedback(anchor.prompt, anchor.expected_answer, plain, d, assessment.marking,
                              exact_answer=assessment.exact_answer, complete=assessment.full_credit,
                              info=info, question_id=anchor.problem_id, skill_id=anchor.skill_id)
    return {
        "instruction": feedback,
        "attempt_id": recorded, "match": match, "raw_lines": expanded,
        "your_working": plain, "step_diagnosis": [feedback] if feedback["line_number"] is not None else [], "memo_steps": memo_steps,
        "mark": {"awarded": assessment.awarded, "total": assessment.total},
        "method_assessed": assessment.total > 0,
        "misconception_id": d.misconception_id, "misconception_info": info,
        "diagnosis": message, "tanaka_message": append_feedback(message, assessment.presentation),
        "presentation": assessment.presentation,
        "intervention": ({"intervention_pattern": selection.intervention_pattern,
                          "intervention_id": selection.n08_intervention_id,
                          "provenance": selection.provenance.value} if selection else None),
        "teaching_objective_id": objective.get("objective_id") if objective else None,
        "teaching_concept": (objective.get("lesson") or {}).get("concept") if objective else None,
        "corpus_context": corpus,
        "mastery": {"state": mastery, "passed": store.get_mastery(learner_id, anchor.skill_id).get("sittings_passed", 0)},
        "sibling": sibling,
    }
