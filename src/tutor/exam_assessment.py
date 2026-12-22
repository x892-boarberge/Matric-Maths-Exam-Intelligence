"""Canonical historical-exam assessment for Tanaka and keyboard adapters."""
from dataclasses import dataclass
from typing import Any

from .diagnosis import diagnose
from .math_grader import GradeResult, MatchKind, grade
from .presentation_assessment import assess_presentation
from .schemas import DiagnosisResult
from .step_grader import grade_steps, grade_steps_inline


@dataclass(frozen=True)
class ExamAssessment:
    answer: GradeResult
    marking: dict[str, Any] | None
    diagnosis: DiagnosisResult
    presentation: dict[str, Any]

    @property
    def total(self):
        return int((self.marking or {}).get("total_marks") or 0)

    @property
    def awarded(self):
        return int((self.marking or {}).get("awarded_marks") or 0)

    @property
    def full_credit(self):
        return self.total > 0 and self.awarded == self.total

    @property
    def full_method(self):
        return self.full_credit and (self.marking or {}).get("awarded_basis") != "official_answer_only"

    @property
    def exact_answer(self):
        return self.answer.kind == MatchKind.MATCH


def assess_exam(problem, learner_lines, *, allow_trusted_inline=False):
    """Grade only the actual source question; an absent rubric is not full marks."""
    lines = list(map(str, learner_lines))
    response = "\n".join(lines)
    answer = grade(response, problem.expected_answer)
    try:
        marking = grade_steps(problem.problem_id, lines)
    except Exception:
        marking = None
    if allow_trusted_inline and not (marking or {}).get("total_marks") and problem.step_scheme:
        marking = grade_steps_inline(problem.step_scheme, lines)
    # Q1.4 is the mean in the source memo (printed page 3), not a
    # prediction. Keep the frozen rubric matching fields/marks unchanged;
    # reconcile the learner-facing criterion label with the audited source.
    if problem.problem_id == "2024_P2_Q1.4" and problem.skill_id == "stats.mean" and marking:
        marking = {**marking, "steps": [{**step, "desc": "Mean number of push-ups"}
                                       if step["desc"] == "Predicted value" else step
                                       for step in marking["steps"]]}
        marking["feedback"] = marking["feedback"].replace("Predicted value", "Mean number of push-ups")
    total = int((marking or {}).get("total_marks") or 0)
    awarded = int((marking or {}).get("awarded_marks") or 0)
    diagnosis = diagnose(problem.skill_id, response, problem.expected_answer,
                         prompt=problem.prompt, question_id=problem.problem_id,
                         learner_lines=lines, accepted_as_full=total > 0 and awarded == total)
    presentation = assess_presentation(problem.skill_id, problem.prompt,
                                       problem.expected_answer, lines)
    return ExamAssessment(answer, marking, diagnosis, presentation)
