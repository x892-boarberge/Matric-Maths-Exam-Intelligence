"""Assess practice variants with the same evidence-based diagnosis as exams.

This module does not authorize content. A learner-facing caller must obtain
the variant through the exact, hash-bound runtime pool resolver. Research
can assess candidates without activating them.
"""
from __future__ import annotations

from dataclasses import dataclass
from typing import Any

from .diagnosis import diagnose
from .math_grader import GradeResult, MatchKind, grade
from .schemas import DiagnosisResult
from .step_grader import grade_steps_inline
from .presentation_assessment import assess_presentation


@dataclass(frozen=True)
class VariantAssessment:
    answer: GradeResult
    marking: dict[str, Any] | None
    diagnosis: DiagnosisResult
    status: str
    expected_answer: str
    presentation: dict[str, Any]

    @property
    def method_complete(self) -> bool:
        return self.status == "FULL_METHOD"

    @property
    def answer_correct(self) -> bool:
        return self.answer.kind == MatchKind.MATCH

    @property
    def may_return_to_anchor(self) -> bool:
        # Correct numerical answers can return to the anchor, but incomplete
        # methods must never be represented as full marks or mastery.
        return self.status in {"FULL_METHOD", "CORRECT_ANSWER_NO_RUBRIC", "CORRECT_ANSWER_INCOMPLETE_METHOD"}


def _normalize_inline_scheme(scheme: Any) -> list[dict[str, Any]] | None:
    """Accept the lossless legacy description alias without touching pool bytes.

    A missing or conflicting description is still a schema error. Never
    synthesize a criterion, mark allocation, accepted form, or final flag.
    """
    if scheme is None:
        return None
    error = "variant marking scheme is malformed; review the source rubric before use"
    if not isinstance(scheme, list):
        raise ValueError(error)
    normalized = []
    for step in scheme:
        if not isinstance(step, dict) or not {"index", "marks", "forms", "is_final"} <= step.keys():
            raise ValueError(error)
        desc = step.get("desc", step.get("description"))
        if not isinstance(desc, str) or not desc.strip():
            raise ValueError(error)
        if "desc" in step and "description" in step and step["desc"] != step["description"]:
            raise ValueError(error)
        normalized.append({**step, "desc": desc})
    return normalized


def assess_variant(problem: Any, variant: dict[str, Any], learner_lines: list[str]) -> VariantAssessment:
    """One marking and diagnosis pass, on actual variant values and working.

    `problem.problem_id` is the exact *source* exam subquestion, not the
    synthetic attempt ID. This activates the existing scoped rules while
    `prompt` and `expected_answer` always come from the variant. The inline
    marking rubric contains variant-specific numbers and alternative methods.
    Known misconception examples are never supplied to the detector.
    """
    lines = [str(line).strip() for line in learner_lines if str(line).strip()]
    if not lines:
        raise ValueError("variant assessment requires actual learner working")
    prompt = str(variant.get("variant_question") or "").strip()
    expected = str(variant.get("expected_answer") or variant.get("expected") or "").strip()
    if not prompt or not expected:
        raise ValueError("variant is missing its question or expected answer")
    response = "\n".join(lines)
    answer = grade(response, expected)
    scheme = _normalize_inline_scheme(variant.get("step_scheme"))
    marking = grade_steps_inline(scheme, lines) if scheme else None
    total = int(marking.get("total_marks") or 0) if marking else 0
    awarded = int(marking.get("awarded_marks") or 0) if marking else 0
    full = total > 0 and awarded == total
    diagnosis = diagnose(
        problem.skill_id, response, expected, prompt=prompt,
        question_id=problem.problem_id, learner_lines=lines,
        accepted_as_full=full,
    )
    # The existing explicit circular-proof detector intentionally remains
    # independent of a coincidentally correct final answer or full rubric.
    if diagnosis.misconception_id:
        status = "MISCONCEPTION_EVIDENCED"
    elif full:
        status = "FULL_METHOD"
    elif answer.kind == MatchKind.MATCH:
        status = "CORRECT_ANSWER_INCOMPLETE_METHOD" if total else "CORRECT_ANSWER_NO_RUBRIC"
    elif total and awarded:
        status = "PARTIAL_METHOD"
    elif answer.kind == MatchKind.UNCERTAIN:
        status = "UNASSESSABLE_ANSWER"
    else:
        status = "INCORRECT_ANSWER"
    return VariantAssessment(answer, marking, diagnosis, status, expected,
                             assess_presentation(problem.skill_id, prompt, expected, lines))
