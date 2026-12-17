"""Independent original-question holdouts for the 2024/2025 P1 S7 gate.

The cases use the unmodified examination questions and official memorandum
mark rows. They never read or regenerate a variant pool. Hand-authored
educator-error responses come from ``_objective_smoke_cases`` and keep their
question scope and evidence provenance explicit.
"""
from __future__ import annotations

import csv
import hashlib
import json
from collections import Counter, defaultdict
from pathlib import Path
from typing import Any

from . import teaching_objectives
from .diagnosis import diagnose
from .s7_h_graph_checks import evaluate_graph_property_question, graph_property_question_ids
from .math_grader import grade as grade_answer
from .question_loader import load_year_questions
from .step_grader import grade_steps, load_steps
from .whole_paper_quality_gate import (
    MEMO_DIR,
    ROOT,
    STEP_DIR,
    _objective_smoke_cases,
    _perturbed_answer,
    _run_cli_objective_smokes,
    _validate_all_pools,
)

LEDGER_PATH = ROOT / "reports" / "quality-gates" / "p1-completion-ledger.json"
DEFAULT_REPORT_PATH = ROOT / "reports" / "quality-gates" / "p1-independent-holdouts-s7-h.json"

_ALTERNATIVE_METHOD_POLICY = (
    "PASS requires two independently checked, mathematically distinct working methods for the exact task. "
    "NOT_APPLICABLE requires a source-grounded review showing that a distinct method is not meaningful or is "
    "excluded by the task. NOT_VERIFIED means applicability or evidence is unresolved. FAIL is reserved for a "
    "proven mathematical, marking, or validation defect. Equivalent notation is not a distinct method."
)

# PASS is explicit: an OR row is not proof of a second mathematical method.
_VERIFIED_DISTINCT_METHOD_REVIEWS: dict[str, dict[str, Any]] = {
    "2024_P1_Q3.1": {"paper_page": 4, "memo_page": 5, "method_group_count": 2,
                      "method_comparison": "recursive successive radius-halving versus explicit geometric nth-term ratio power"},
    "2024_P1_Q3.3": {"paper_page": 4, "memo_page": 5, "method_group_count": 2,
                      "method_comparison": "solve the exact power equation versus apply logarithms to isolate the index"},
    "2024_P1_Q6.1": {"paper_page": 6, "memo_page": 9, "method_group_count": 2,
                      "method_comparison": "quadratic vertex formula versus stationary point from f'(x)=0"},
    "2024_P1_Q6.3": {"paper_page": 6, "memo_page": 9, "method_group_count": 2,
                      "method_comparison": "differentiate the vertical-gap quadratic versus use its vertex formula"},
    "2024_P1_Q7.3.2": {"paper_page": 7, "memo_page": 12, "method_group_count": 3,
                       "method_comparison": "value the remaining annuity at payment date versus accumulate the loan to that date versus discount all cash flows to time zero"},
    "2025_P1_Q2.2.2": {"paper_page": 3, "memo_page": 6, "method_group_count": 2,
                       "method_comparison": "solve the tail sum directly versus subtract the preceding partial sum from S_117"},
    "2025_P1_Q3.3": {"paper_page": 4, "memo_page": 7, "method_group_count": 2,
                     "method_comparison": "quadratic vertex formula versus differentiate the depth function"},
    "2025_P1_Q3.4": {"paper_page": 4, "memo_page": 7, "method_group_count": 2,
                     "method_comparison": "solve T_n=104 and select the second time versus use symmetry about the vertex"},
    "2025_P1_Q9.2": {"paper_page": 9, "memo_page": 16, "method_group_count": 2,
                     "method_comparison": "solve the second-derivative inequality versus use inflection midpoint then test concavity"},
}

# N/A is exact-source and task-specific. Some memo OR routes are alternate
# answer choices, not methods; first-principles wording excludes other methods.
_ALTERNATIVE_METHOD_NOT_APPLICABLE_REVIEWS: dict[str, dict[str, Any]] = {
    "2024_P1_Q5.5": {
        "expected_method_group_count": 2,
        "determination": "ALTERNATE_OUTCOMES_NOT_ALTERNATE_METHODS",
        "rationale": (
            "The prompt asks for 'a possible transformation' (November 2024 P1, printed page 5), not for a method "
            "of deriving it. The official memo page 8 gives two valid transformation answers. These are alternative "
            "outcomes for the requested construction, not two solution methods; distinct-method comparison is not "
            "meaningful for this response type. Both official chains remain separately tested and marked."
        ),
        "source_reference": {"exam_image": "data/processed/diagrams/pages/2024_P1_p05.png", "paper_page": 5,
                             "memo_file": "data/processed/extracted_text_v2/2024_nov_p1_memo_maths.txt", "memo_page": 8,
                             "memo_rows": ["2024_P1_Q5.5 official memo steps"]},
    },
    "2024_P1_Q8.3.1": {
        "expected_method_group_count": 1,
        "determination": "TASK_EXPLICITLY_CONSTRAINS_METHOD",
        "rationale": (
            "The original task explicitly says to determine f'(x) 'from first principles' (November 2024 P1, "
            "printed page 7). The official memorandum page 14 uses the difference quotient and limit. The ordinary "
            "power-rule route is excluded; changing x+h to x+k or rearranging the same quotient is equivalent "
            "notation, not a distinct method. This is based on the task instruction, not on the absence of another memo group."
        ),
        "source_reference": {"exam_image": "data/processed/diagrams/pages/2024_P1_p07.png", "paper_page": 7,
                             "memo_file": "data/processed/extracted_text_v2/2024_nov_p1_memo_maths.txt", "memo_page": 14,
                             "memo_rows": ["2024_P1_Q8.3.1 official memo steps"]},
    },
    "2025_P1_Q6.3": {
        "expected_method_group_count": 2,
        "determination": "ALTERNATE_OUTCOMES_NOT_ALTERNATE_METHODS",
        "rationale": (
            "The prompt asks for a transformation satisfying a geometric condition (November 2025 P1, printed page 7). "
            "The official memo page 12 accepts translation down or translation right. These are different valid "
            "transformation answers, not methods for deriving one answer; distinct-method applicability is not "
            "meaningful for this response type. Both source-listed answers remain separately tested and marked."
        ),
        "source_reference": {"exam_image": "data/processed/diagrams/pages/2025_P1_p07.png", "paper_page": 7,
                             "memo_file": "data/processed/extracted_text_v2/2025_nov_p1_memo_maths.txt", "memo_page": 12,
                             "memo_rows": ["2025_P1_Q6.3 official hyperbola/translation marking rows"]},
    },
    "2025_P1_Q8.1": {
        "expected_method_group_count": 2,
        "determination": "TASK_EXPLICITLY_CONSTRAINS_METHOD",
        "rationale": (
            "The original task explicitly requires differentiating 'from first principles' (November 2025 P1, printed "
            "page 8). The official memorandum page 15 uses the difference quotient. The two stored routes expand the "
            "same f(x+h)-f(x) expression differently; they are equivalent representations of the same limit method, "
            "while the ordinary power rule is excluded."
        ),
        "source_reference": {"exam_image": "data/processed/diagrams/pages/2025_P1_p08.png", "paper_page": 8,
                             "memo_file": "data/processed/extracted_text_v2/2025_nov_p1_memo_maths.txt", "memo_page": 15,
                             "memo_rows": ["2025_P1_Q8.1 official calculus method and answer"]},
    },
}

_ALTERNATIVE_METHOD_NA_POLICY_VERSION = "s7-h-alternative-method-v1"


def _alternative_method_review(
    question_id: str,
    prompt: str,
    source_reference: dict[str, Any],
    method_group_count: int,
    alternative_method_passed: bool,
    alternative_representation_status: str,
) -> dict[str, Any]:
    """Return the source-cited method-applicability decision for one exact question."""
    base = {
        "question_id": question_id,
        "question_wording_reviewed": prompt,
        "source_reference": source_reference,
        "official_method_group_count": method_group_count,
        "alternative_representation_status": alternative_representation_status,
        "policy_version": _ALTERNATIVE_METHOD_NA_POLICY_VERSION,
        "review_basis": "Exact original question wording and cited official memorandum route reviewed; no variant pool used.",
    }
    approved_na = _ALTERNATIVE_METHOD_NOT_APPLICABLE_REVIEWS.get(question_id)
    if approved_na:
        source = approved_na["source_reference"]
        source_matches = (
            source_reference.get("paper_page") == source["paper_page"]
            and source_reference.get("memo_page") == source["memo_page"]
            and method_group_count == approved_na["expected_method_group_count"]
            and ("first principles" not in approved_na["rationale"] or "first principles" in prompt.casefold())
        )
        if source_matches:
            return {
                **base,
                **approved_na,
                "status": "NOT_APPLICABLE",
                "source_reference": {**source_reference, **source},
                "review_basis": "Exact examination instruction and official memo alternatives reviewed; no generated answer used.",
            }
        return {
            **base,
            "status": "NOT_VERIFIED",
            "determination": "APPROVED_NA_SOURCE_PRECONDITION_NOT_MET",
            "rationale": "The source no longer matches the reviewed task/memo preconditions; retain NOT_VERIFIED.",
        }

    distinct_review = _VERIFIED_DISTINCT_METHOD_REVIEWS.get(question_id)
    if distinct_review:
        source_matches = (
            source_reference.get("paper_page") == distinct_review["paper_page"]
            and source_reference.get("memo_page") == distinct_review["memo_page"]
            and method_group_count == distinct_review["method_group_count"]
        )
        if source_matches and alternative_method_passed:
            return {
                **base,
                "status": "PASS",
                "determination": "TWO_DISTINCT_METHODS_VERIFIED",
                "rationale": "The two source-backed mathematical approaches differ in procedure and each received its official marks.",
                "method_comparison": distinct_review["method_comparison"],
            }
        if source_matches:
            return {
                **base,
                "status": "FAIL",
                "determination": "SOURCE_METHOD_ROUTE_FAILED",
                "rationale": "The independently reviewed distinct method routes are source-required, but a route failed its marking check.",
                "method_comparison": distinct_review["method_comparison"],
            }

    # Every unresolved ID receives its own source citation and wording. A
    # single memo route, a direct-looking command, or equivalent answer forms
    # cannot establish that other valid methods are impossible.
    if alternative_representation_status == "PASS":
        rationale = (
            "The source wording does not exclude another solution method. The independently tested alternate is "
            "only an equivalent representation; no second distinct working trace has been independently marked. "
            "Keep applicability NOT_VERIFIED."
        )
        determination = "EQUIVALENT_REPRESENTATION_ONLY"
    else:
        rationale = (
            "The exact source task and cited official memo route were reviewed. The task does not establish that a "
            "distinct method is meaningless or prohibited, and no second distinct working trace has been independently "
            "derived and marked against the source. Do not infer N/A from the single memo route; keep NOT_VERIFIED."
        )
        determination = "ALTERNATIVE_APPLICABILITY_OR_MARKING_UNRESOLVED"
    return {
        **base,
        "status": "NOT_VERIFIED",
        "determination": determination,
        "rationale": rationale,
    }


def _alternative_method_gate_satisfied(marking_cases: dict[str, Any]) -> bool:
    """N/A can satisfy this criterion only; it never changes any other gate."""
    assessment = (marking_cases.get("alternative_method_assessment") or {}).get("status")
    return assessment in {"PASS", "NOT_APPLICABLE"}


def _alternative_method_applicability_counts(question_rows: dict[str, dict[str, Any]]) -> dict[str, int]:
    return {
        status: sum(
            row["marking_cases"]["alternative_method_assessment"]["status"] == status
            for row in question_rows.values()
        )
        for status in ("PASS", "NOT_APPLICABLE", "NOT_VERIFIED", "FAIL")
    }


def _s7_h_non_alternative_criteria_pass(row: dict[str, Any], cli_status: str) -> bool:
    """Check every non-method gate independently of the applicability decision."""
    error_cases = row["diagnosis_cases"]["visible_error_fixtures"]
    return bool(
        row["answer_reference"]["status"] == "PASS"
        and row["marking_cases"]["status"] == "PASS"
        and row["marking_cases"]["partial_working"]["status"] == "PASS"
        and row["diagnosis_cases"]["status"] == "PASS"
        and error_cases
        and cli_status == "PASS"
        and row["teaching_interactions"]["variant_practice_disabled"]
        and row["variant_validation"]["status"] == "PASS"
        and row["graph_properties"]["independent_property_validation"] in {"PASS", "NOT_REQUIRED"}
    )


def _answer_rows(year: int, paper: str) -> dict[str, dict[str, str]]:
    path = MEMO_DIR / f"memo_answers_{year}_{paper}.csv"
    with path.open(encoding="utf-8-sig", newline="") as handle:
        rows = csv.DictReader(handle)
        return {
            f"{row['year']}_{row['paper']}_Q{row['subquestion']}": row
            for row in rows
            if row.get("year") == str(year) and row.get("paper") == paper
        }


def _method_groups(steps: list[dict[str, Any]]) -> dict[str, list[dict[str, Any]]]:
    groups: dict[str, list[dict[str, Any]]] = defaultdict(list)
    for step in steps:
        groups[str(step.get("method_group") or "A")].append(step)
    return dict(groups)


def _accepted_form_lines(steps: list[dict[str, Any]], form_index: int = 0) -> list[str]:
    lines = []
    for step in steps:
        forms = [str(value).strip() for value in step.get("forms", []) if str(value).strip()]
        if forms:
            lines.append(forms[min(form_index, len(forms) - 1)])
    return lines


def _run_reference_holdouts(year: int, ledger: dict[str, Any]) -> dict[str, Any]:
    """Run original-question answer, memo-marking, diagnosis and ambiguity cases."""
    problems = load_year_questions(year, paper="P1")
    answers = _answer_rows(year, "P1")
    steps_by_question = load_steps(question_id=f"{year}_P1_Q1")
    error_fixtures: dict[str, list[tuple[list[str], str]]] = defaultdict(list)
    for fixture_year, qid, working, expected_mid in _objective_smoke_cases():
        if fixture_year == year:
            error_fixtures[qid].append((list(working), expected_mid))

    rows: dict[str, dict[str, Any]] = {}
    diagnostic_counts = Counter()
    total_method_groups = 0
    method_group_passes = 0
    alternative_method_questions = 0
    alternative_representation_questions = 0
    partial_questions = 0
    partial_not_applicable = 0
    partial_not_verified = 0
    all_question_refs = ledger.get("subquestions", {})

    for problem in problems:
        qid = problem.problem_id
        answer_row = answers.get(qid)
        memo_steps = steps_by_question.get(qid, [])
        groups = _method_groups(memo_steps)
        source_row = all_question_refs.get(qid, {})
        manual_review = (source_row.get("original_content") or {}).get("manual_review") or {}
        diagram = source_row.get("diagram") or {}
        graph_review_required = diagram.get("declared_status") in {"required", "partial"}
        graph_review = evaluate_graph_property_question(qid, source_row)
        graph_status = graph_review.get("independent_property_validation", "NOT_VERIFIED")
        reference_ok = bool(
            answer_row
            and grade_answer(problem.expected_answer, str(answer_row.get("expected_answer") or "")).kind.value == "match"
            and memo_steps
            and manual_review.get("exam_image")
            and manual_review.get("memo_page")
            and (ROOT / str(manual_review.get("exam_image"))).is_file()
        )

        method_results = []
        for method_id, method_steps in sorted(groups.items()):
            lines = _accepted_form_lines(method_steps)
            if qid == "2025_P1_Q4.5":
                # The point-on-curve criterion stores a function predicate,
                # not a learner response. Supply an actual non-intercept point.
                lines = ["decreasing exponential", "(0;1)", "(-1;3)"]
            expected_marks = sum(int(step.get("marks") or 0) for step in method_steps)
            grade = grade_steps(qid, lines)
            final_step_present = bool(method_steps and method_steps[-1].get("is_final"))
            passed = bool(
                expected_marks > 0
                and grade.get("awarded_marks") == expected_marks
                and grade.get("total_marks") == expected_marks
                and final_step_present
            )
            method_results.append({
                "method_group": method_id,
                "response_lines": lines,
                "expected_marks_from_memo": expected_marks,
                "awarded_marks": grade.get("awarded_marks"),
                "total_marks": grade.get("total_marks"),
                "final_answer_reference": "official memorandum final marking step" if final_step_present else "NOT_VERIFIED",
                "status": "PASS" if passed else "FAIL",
            })
            total_method_groups += 1
            method_group_passes += int(passed)
            # Correct answer methods are negative diagnosis controls. These
            # responses are evaluated independently of the expected marker.
            diag = diagnose(
                problem.skill_id, "\n".join(lines), problem.expected_answer,
                prompt=problem.prompt, question_id=qid, learner_lines=lines,
                accepted_as_full=passed,
            )
            if diag.misconception_id is not None:
                diagnostic_counts["false_positive_correct_method"] += 1
            method_results[-1]["correct_work_diagnosis_control"] = {
                "actual_misconception_id": diag.misconception_id,
                "status": "PASS" if diag.misconception_id is None else "FAIL",
            }

        # A second official method group is a true alternative method. When a
        # paper has only one method group, report accepted equivalent forms
        # separately and do not relabel them as a distinct method.
        alt_method_ok = len(groups) > 1 and all(
            item["status"] == "PASS" for item in method_results
        )
        alternative_forms_ok = False
        for method_steps in groups.values():
            if any(len(step.get("forms", [])) > 1 for step in method_steps):
                alternate_lines = _accepted_form_lines(method_steps, form_index=10**6)
                expected_marks = sum(int(step.get("marks") or 0) for step in method_steps)
                alternate_grade = grade_steps(qid, alternate_lines)
                if (
                    alternate_grade.get("awarded_marks") == expected_marks
                    and alternate_grade.get("total_marks") == expected_marks
                ):
                    alternative_forms_ok = True
                    break
        if alternative_forms_ok:
            alternative_representation_questions += 1

        alternative_method_assessment = _alternative_method_review(
            qid,
            problem.prompt,
            manual_review,
            len(groups),
            alt_method_ok,
            "PASS" if alternative_forms_ok else "NOT_VERIFIED",
        )
        if alternative_method_assessment["status"] == "PASS":
            alternative_method_questions += 1

        # A deliberately incomplete response contains one officially accepted
        # first step and stops. Expected marks are read from the memorandum,
        # never inferred from another tutor output.
        partial_lines: list[str] = []
        partial_grade: dict[str, Any] = {}
        for method_steps in groups.values():
            full_marks = sum(int(step.get("marks") or 0) for step in method_steps)
            for length in range(1, len(method_steps)):
                candidate = _accepted_form_lines(method_steps[:length])
                current = grade_steps(qid, candidate) if candidate else {"awarded_marks": 0, "total_marks": full_marks}
                if 0 < int(current.get("awarded_marks") or 0) < full_marks:
                    partial_lines, partial_grade = candidate, current
                    break
            if partial_lines:
                break
            for index, step in enumerate(method_steps):
                candidate = _accepted_form_lines([step])
                current = grade_steps(qid, candidate) if candidate else {"awarded_marks": 0, "total_marks": full_marks}
                if 0 < int(current.get("awarded_marks") or 0) < full_marks:
                    partial_lines, partial_grade = candidate, current
                    break
            if partial_lines:
                break
        partial_ok = bool(
            partial_lines
            and 0 < int(partial_grade.get("awarded_marks") or 0)
            < int(partial_grade.get("total_marks") or 0)
        )
        if partial_ok:
            partial_questions += 1
        else:
            # Reserve N/A for an official one-mark answer with no divisible
            # mark point. A collapsed multi-mark row is NOT_VERIFIED unless
            # the source memo identifies its partial-credit components.
            one_mark_atomic = bool(groups) and all(
                sum(int(step.get("marks") or 0) for step in method_steps) <= 1
                for method_steps in groups.values()
            )
            if one_mark_atomic:
                partial_not_applicable += 1
            else:
                partial_not_verified += 1

        positive_diagnoses = []
        for working, expected_mid in error_fixtures.get(qid, []):
            result = diagnose(
                problem.skill_id, "\n".join(working), problem.expected_answer,
                prompt=problem.prompt, question_id=qid, learner_lines=working,
            )
            error_mark = grade_steps(qid, working)
            error_marking_status = (
                "PASS" if error_mark.get("total_marks", 0) > 0
                and error_mark.get("awarded_marks", 0) < error_mark.get("total_marks", 0)
                else "FAIL" if error_mark.get("total_marks", 0) > 0
                else "NOT_VERIFIED"
            )
            objective = teaching_objectives.find_for(expected_mid, question_id=qid)
            passed = bool(
                result.misconception_id == expected_mid
                and objective and objective.get("question_id") == qid
                and error_marking_status == "PASS"
            )
            positive_diagnoses.append({
                "working": working,
                "expected_misconception_id": expected_mid,
                "actual_misconception_id": result.misconception_id,
                "awarded_marks": error_mark.get("awarded_marks"),
                "total_marks": error_mark.get("total_marks"),
                "error_marking_status": error_marking_status,
                "objective_id": objective.get("objective_id") if objective else None,
                "objective_provenance": (
                    "DBE_DOCUMENTED" if objective and objective.get("dbe_source")
                    else objective.get("authoring_provenance", "NOT_VERIFIED") if objective
                    else "CONTENT_BLOCKED"
                ),
                "status": "PASS" if passed else "FAIL",
            })
            diagnostic_counts["expected_positive"] += 1
            diagnostic_counts["true_positive"] += int(result.misconception_id == expected_mid)
            diagnostic_counts["false_negative"] += int(result.misconception_id != expected_mid)
            diagnostic_counts["false_positive"] += int(
                result.misconception_id is not None and result.misconception_id != expected_mid
            )

        wrong_final = _perturbed_answer(problem.expected_answer)
        if grade_answer(wrong_final, problem.expected_answer).kind.value == "match":
            wrong_final = "999999"
        if grade_answer(wrong_final, problem.expected_answer).kind.value == "match":
            wrong_final = "I computed a different value."
        negative_controls = []
        for kind, response, visible_lines in (
            ("correct_answer", problem.expected_answer, [problem.expected_answer]),
            ("wrong_final_only", wrong_final, [wrong_final]),
            ("ambiguous", "I am not sure how to start.", ["I am not sure how to start."]),
        ):
            result = diagnose(
                problem.skill_id, response, problem.expected_answer,
                prompt=problem.prompt, question_id=qid, learner_lines=visible_lines,
            )
            passed = result.misconception_id is None
            negative_controls.append({
                "kind": kind,
                "response": response,
                "actual_misconception_id": result.misconception_id,
                "status": "PASS" if passed else "FAIL",
            })
            diagnostic_counts["expected_negative"] += 1
            diagnostic_counts["false_positive"] += int(not passed)

        source_status = "PASS" if reference_ok else "NOT_VERIFIED"
        method_status = "PASS" if method_results and all(item["status"] == "PASS" for item in method_results) else "FAIL"
        diagnosis_status = (
            "PASS" if positive_diagnoses and all(item["status"] == "PASS" for item in positive_diagnoses)
            and all(item["status"] == "PASS" for item in negative_controls)
            else "NOT_VERIFIED" if not positive_diagnoses else "FAIL"
        )
        rows[qid] = {
            "year": year,
            "paper": "P1",
            "question_id": qid,
            "skill_id": problem.skill_id,
            "topic": source_row.get("topic"),
            "original_question": problem.prompt,
            "answer_reference": {
                "file": f"data/processed/memo_answers/memo_answers_{year}_P1.csv",
                "answer": answer_row.get("expected_answer") if answer_row else None,
                "manual_source_review": manual_review,
                "status": source_status,
                "basis": "original exam page and official November marking guideline reference; no variant pool used",
            },
            "marking_cases": {
                "methods": method_results,
                "method_group_count": len(method_results),
                "memo_total_marks": max(
                    (sum(int(step.get("marks") or 0) for step in method_steps) for method_steps in groups.values()),
                    default=0,
                ),
                "memo_step_count": max((len(method_steps) for method_steps in groups.values()), default=0),
                "alternative_valid_method_status": (
                    "PASS" if alternative_method_assessment["status"] == "PASS" else "NOT_VERIFIED"
                ),
                "alternative_representation_status": "PASS" if alternative_forms_ok else "NOT_VERIFIED",
                "partial_working": {
                    "response_lines": partial_lines,
                    "awarded_marks": partial_grade.get("awarded_marks"),
                    "total_marks": partial_grade.get("total_marks"),
                    "status": "PASS" if partial_ok else "NOT_APPLICABLE" if one_mark_atomic else "NOT_VERIFIED",
                    "not_applicable_basis": (
                        "The official scheme allocates at most one indivisible mark; the campaign does not invent fractional marks."
                        if not partial_ok and one_mark_atomic else None
                    ),
                },
                "alternative_method_assessment": {
                    **alternative_method_assessment,
                    "basis": alternative_method_assessment["rationale"],
                },
                "status": method_status,
            },
            "diagnosis_cases": {
                "visible_error_fixtures": positive_diagnoses,
                "negative_controls": negative_controls,
                "status": diagnosis_status,
            },
            "graph_properties": {
                "diagram_status": diagram.get("declared_status", "NOT_VERIFIED"),
                **graph_review,
                "independent_property_validation": graph_status,
                "note": (
                    "A required/partial visual has no exact-ID independent source check."
                    if graph_review_required and graph_status == "NOT_VERIFIED" else None
                ),
            },
            "test_independence": {
                "question_values": "original November examination values, not generated variant parameters",
                "mathematical_reference": "official memorandum-grounded; no tutor output used to set expected answer or marks",
                "educator_error_cases": "hand-authored _objective_smoke_cases; DBE and educator provenance retained per objective",
                "variant_pool_read": False,
            },
        }

    return {
        "questions": rows,
        "question_count": len(rows),
        "questions_with_source_reference": sum(r["answer_reference"]["status"] == "PASS" for r in rows.values()),
        "method_groups_tested": total_method_groups,
        "method_groups_passed": method_group_passes,
        "questions_with_independent_alternative_method": alternative_method_questions,
        "alternative_method_applicability_counts": dict(Counter(
            row["marking_cases"]["alternative_method_assessment"]["status"]
            for row in rows.values()
        )),
        "questions_with_alternative_marking_representation": alternative_representation_questions,
        "partial_working_questions_passed": partial_questions,
        "partial_working_not_applicable": partial_not_applicable,
        "partial_working_not_verified": partial_not_verified,
        "diagnosis_counts": dict(diagnostic_counts),
        "limitations": [
            "Alternative accepted forms are reported separately from distinct methods; a question with no separately evidenced alternate method remains NOT_VERIFIED for that criterion.",
            "Mathematical expected values are memorandum-grounded and checked against the original question inventory; graph topology is not independently re-rendered by this runner.",
        ],
    }


def _diagnostic_metrics_for_rows(rows: list[dict[str, Any]]) -> dict[str, Any]:
    positives = [
        case for row in rows
        for case in row.get("diagnosis_cases", {}).get("visible_error_fixtures", [])
    ]
    negatives = [
        case for row in rows
        for case in row.get("diagnosis_cases", {}).get("negative_controls", [])
    ]
    method_controls = [
        method.get("correct_work_diagnosis_control", {})
        for row in rows for method in row.get("marking_cases", {}).get("methods", [])
    ]
    tp = sum(case.get("actual_misconception_id") == case.get("expected_misconception_id") for case in positives)
    fn = len(positives) - tp
    fp = sum(
        case.get("actual_misconception_id") not in (None, case.get("expected_misconception_id"))
        for case in positives
    )
    fp += sum(case.get("status") != "PASS" for case in negatives)
    fp += sum(case.get("status") != "PASS" for case in method_controls)
    return {
        "true_positive": tp,
        "false_positive": fp,
        "false_negative": fn,
        "expected_positive": len(positives),
        "expected_negative": len(negatives) + len(method_controls),
        "precision": tp / (tp + fp) if tp + fp else None,
        "recall": tp / (tp + fn) if tp + fn else None,
    }


def run_s7_h_campaign() -> dict[str, Any]:
    """Run independent original-question cases plus full CLI teaching journeys."""
    if not LEDGER_PATH.is_file():
        raise FileNotFoundError(f"completion ledger is required: {LEDGER_PATH}")
    ledger = json.loads(LEDGER_PATH.read_text(encoding="utf-8"))
    reference = {
        str(year): _run_reference_holdouts(year, ledger)
        for year in (2024, 2025)
    }
    pool_validation = _validate_all_pools([2024, 2025], "P1")
    exact_pool_validation = {}
    for year in (2024, 2025):
        for row in pool_validation.get("pools", []):
            if row.get("year_scope") != year:
                continue
            qid = f"{year}_P1_Q{row.get('subquestion', '')}"
            ledger_variant = (ledger.get("subquestions", {}).get(qid, {}).get("variants") or {})
            expected_count = int(ledger_variant.get("target") or 30)
            math_counts = row.get("math_validation_counts", {})
            artifact_counts = row.get("artifact_validation_counts", {})
            exact_filename = str(ledger_variant.get("exact_pool_file") or "")
            is_exact_file = Path(row.get("pool_file", "")).name == exact_filename
            identity_count = (
                int(artifact_counts.get("identity_YEAR_SCOPED_BY_FILENAME") or 0)
                + int(artifact_counts.get("identity_YEAR_SCOPED_BY_ITEM_METADATA") or 0)
            )
            passed = bool(
                is_exact_file
                and row.get("variant_count") == expected_count == 30
                and math_counts.get("VALIDATED") == expected_count
                and identity_count == expected_count
                and artifact_counts.get("answer_comparator_PASS") == expected_count
                and artifact_counts.get("demonstration_VALIDATED") == expected_count
                and artifact_counts.get("marking_VALIDATED") == expected_count
                and row.get("duplicate_question_entries") == 0
            )
            if is_exact_file:
                exact_pool_validation[qid] = {
                    "pool_file": exact_filename,
                    "variant_count": row.get("variant_count"),
                    "mathematics": math_counts,
                    "artifact_validation": artifact_counts,
                    "duplicate_question_entries": row.get("duplicate_question_entries"),
                    "status": "PASS" if passed else "FAIL",
                    "sha256": hashlib.sha256((ROOT / "data" / "processed" / "tutor" / "variant_pools" / exact_filename).read_bytes()).hexdigest()
                    if passed and (ROOT / "data" / "processed" / "tutor" / "variant_pools" / exact_filename).is_file() else None,
                }
    expected_qids = set(ledger.get("subquestions", {}))
    smoke_qids = {qid for _, qid, _, _ in _objective_smoke_cases()}
    if smoke_qids != expected_qids:
        missing = sorted(expected_qids - smoke_qids)
        extra = sorted(smoke_qids - expected_qids)
        raise ValueError(f"hand-authored diagnostic holdouts must cover exact 98 IDs; missing={missing}, extra={extra}")

    cli_correct = _run_cli_objective_smokes(
        [2024, 2025], "P1", probe_mode="correct", include_variant_practice=False,
    )
    cli_confused = _run_cli_objective_smokes(
        [2024, 2025], "P1", probe_mode="confused", include_variant_practice=False,
    )

    questions = {}
    for year in (2024, 2025):
        correct_rows = {row.get("question_id"): row for row in cli_correct["cases"] if row.get("year") == year}
        confused_rows = {row.get("question_id"): row for row in cli_confused["cases"] if row.get("year") == year}
        for qid, row in reference[str(year)]["questions"].items():
            correct = correct_rows.get(qid)
            confused = confused_rows.get(qid)
            cli_status = (
                "PASS" if correct and correct.get("status") == "PASS"
                and confused and confused.get("status") == "PASS"
                else "FAIL"
            )
            row["teaching_interactions"] = {
                "correct_probe": correct,
                "confused_probe": confused,
                "status": cli_status,
                "variant_practice_disabled": bool(
                    correct and confused
                    and not correct.get("variant_practice_included")
                    and not confused.get("variant_practice_included")
                    and not correct.get("variant_attempt_count")
                    and not confused.get("variant_attempt_count")
                ),
            }
            row["variant_validation"] = exact_pool_validation.get(qid, {
                "status": "NOT_VERIFIED", "reason": "exact canonical pool was not independently validated"
            })
            error_cases = row["diagnosis_cases"]["visible_error_fixtures"]
            all_cases_pass = (
                _alternative_method_gate_satisfied(row["marking_cases"])
                and _s7_h_non_alternative_criteria_pass(row, cli_status)
            )
            row["s7_h_status"] = "PASS" if all_cases_pass else (
                "FAIL" if row["marking_cases"]["status"] == "FAIL"
                or row["diagnosis_cases"]["status"] == "FAIL"
                or cli_status == "FAIL"
                else "NOT_VERIFIED"
            )
            questions[qid] = row

    years = {}
    topics = {}
    for year in (2024, 2025):
        selected = [row for qid, row in questions.items() if qid.startswith(f"{year}_P1_")]
        property_rows = [
            row for row in selected
            if row["graph_properties"].get("diagram_status") in {"required", "partial"}
        ]
        years[str(year)] = {
            "subquestions": len(selected),
            "source_reconciled": sum(row["answer_reference"]["status"] == "PASS" for row in selected),
            "marking_method_groups": sum(len(row["marking_cases"]["methods"]) for row in selected),
            "marking_method_groups_passed": sum(
                sum(method["status"] == "PASS" for method in row["marking_cases"]["methods"])
                for row in selected
            ),
            "partial_working_passed": sum(row["marking_cases"]["partial_working"]["status"] == "PASS" for row in selected),
            "partial_working_not_verified": sum(row["marking_cases"]["partial_working"]["status"] == "NOT_VERIFIED" for row in selected),
            "distinct_alternative_methods_tested": sum(
                row["marking_cases"]["alternative_valid_method_status"] == "PASS" for row in selected
            ),
            "alternative_method_applicability_status_counts": {
                status: sum(row["marking_cases"]["alternative_method_assessment"]["status"] == status for row in selected)
                for status in ("PASS", "NOT_APPLICABLE", "NOT_VERIFIED", "FAIL")
            },
            "required_graph_or_source_property_checks": len(property_rows),
            "graph_or_source_property_checks_passed": sum(
                row["graph_properties"]["independent_property_validation"] == "PASS"
                for row in property_rows
            ),
            "graph_or_source_property_checks_not_verified": sum(
                row["graph_properties"]["independent_property_validation"] == "NOT_VERIFIED"
                for row in property_rows
            ),
            "alternative_representations_tested": sum(
                row["marking_cases"]["alternative_representation_status"] == "PASS" for row in selected
            ),
            "visible_error_cases": sum(len(row["diagnosis_cases"]["visible_error_fixtures"]) for row in selected),
            "diagnosis_negative_controls": sum(len(row["diagnosis_cases"]["negative_controls"]) for row in selected),
            "teaching_interactions_passed": sum(row["teaching_interactions"]["status"] == "PASS" for row in selected),
            "correct_probe_passed": sum(
                bool(row["teaching_interactions"]["correct_probe"] and row["teaching_interactions"]["correct_probe"].get("probe_correct"))
                for row in selected
            ),
            "confused_probe_recovery_passed": sum(
                bool(row["teaching_interactions"]["confused_probe"] and row["teaching_interactions"]["confused_probe"].get("probe_response_handled"))
                for row in selected
            ),
            "retry_passed": sum(
                bool(row["teaching_interactions"]["correct_probe"] and row["teaching_interactions"]["correct_probe"].get("retry_status") == "PASS")
                and bool(row["teaching_interactions"]["confused_probe"] and row["teaching_interactions"]["confused_probe"].get("retry_status") == "PASS")
                for row in selected
            ),
            "s7_h_pass": sum(row["s7_h_status"] == "PASS" for row in selected),
            "s7_h_not_verified": sum(row["s7_h_status"] == "NOT_VERIFIED" for row in selected),
            "s7_h_fail": sum(row["s7_h_status"] == "FAIL" for row in selected),
        }
        by_topic: dict[str, list[dict[str, Any]]] = defaultdict(list)
        for row in selected:
            by_topic[str(row.get("topic") or "UNMAPPED")].append(row)
        topics[str(year)] = {
            topic: {
                "subquestions": len(topic_rows),
                "marking_method_groups": sum(len(row["marking_cases"]["methods"]) for row in topic_rows),
                "marking_method_groups_passed": sum(
                    sum(method["status"] == "PASS" for method in row["marking_cases"]["methods"])
                    for row in topic_rows
                ),
                "partial_working_passed": sum(row["marking_cases"]["partial_working"]["status"] == "PASS" for row in topic_rows),
                "partial_working_not_applicable": sum(row["marking_cases"]["partial_working"]["status"] == "NOT_APPLICABLE" for row in topic_rows),
                "partial_working_not_verified": sum(row["marking_cases"]["partial_working"]["status"] == "NOT_VERIFIED" for row in topic_rows),
                "alternative_methods_passed": sum(row["marking_cases"]["alternative_valid_method_status"] == "PASS" for row in topic_rows),
                "graph_property_checks_passed": sum(row["graph_properties"]["independent_property_validation"] == "PASS" for row in topic_rows),
                "graph_property_reviews_not_verified": sum(row["graph_properties"]["independent_property_validation"] == "NOT_VERIFIED" for row in topic_rows),
                "visible_error_cases": sum(len(row["diagnosis_cases"]["visible_error_fixtures"]) for row in topic_rows),
                "visible_error_cases_below_full_mark": sum(
                    case.get("error_marking_status") == "PASS"
                    for row in topic_rows
                    for case in row["diagnosis_cases"]["visible_error_fixtures"]
                ),
                "diagnosis_metrics": _diagnostic_metrics_for_rows(topic_rows),
                "teaching_interactions_passed": sum(row["teaching_interactions"]["status"] == "PASS" for row in topic_rows),
                "probe_confusion_recovery_passed": sum(
                    bool(row["teaching_interactions"]["confused_probe"] and row["teaching_interactions"]["confused_probe"].get("probe_response_handled"))
                    for row in topic_rows
                ),
                "s7_h_status_counts": dict(Counter(row["s7_h_status"] for row in topic_rows)),
            }
            for topic, topic_rows in sorted(by_topic.items())
        }

    confusion = reference["2024"]["diagnosis_counts"]
    for key, value in reference["2025"]["diagnosis_counts"].items():
        confusion[key] = int(confusion.get(key, 0)) + int(value)
    true_positive = int(confusion.get("true_positive", 0))
    correct_method_false_positive = int(confusion.get("false_positive_correct_method", 0))
    false_positive = int(confusion.get("false_positive", 0)) + correct_method_false_positive
    false_negative = int(confusion.get("false_negative", 0))
    report = {
        "schema_version": 1,
        "campaign": "S7-H independent original-question holdouts",
        "status": "PASS" if all(row["s7_h_status"] == "PASS" for row in questions.values()) else "IN_PROGRESS",
        "seed": None,
        "variant_pools_read_for_holdout_responses": False,
        "variant_validation": {
            "exact_year_pools": exact_pool_validation,
            "exact_pool_count": len(exact_pool_validation),
            "exact_variant_count": sum(int(row.get("variant_count") or 0) for row in exact_pool_validation.values()),
            "exact_pool_failures": sum(row.get("status") == "FAIL" for row in exact_pool_validation.values()),
            "unattributed_or_legacy_unverified_count": int(pool_validation.get("variant_validation_unverified_total") or 0),
            "unverified_pool_samples": pool_validation.get("variant_validation_unverified", [])[:50],
            "failure_count": int(pool_validation.get("variant_validation_failure_total") or 0),
        },
        "database_policy": "temporary LearnerStore files with synthetic provenance; no production learner database or migration used",
        "source_policy": "original 2024/2025 P1 questions and official memo references; hand-authored error fixtures retain DBE-versus-educator provenance",
        "diagnosis_metrics": {
            "true_positive": true_positive,
            "false_positive": false_positive,
            "false_negative": false_negative,
            "expected_positive_cases": int(confusion.get("expected_positive", 0)),
            "expected_negative_cases": int(confusion.get("expected_negative", 0))
            + sum(row.get("marking_cases", {}).get("method_group_count", 0) for row in questions.values()),
            "false_positive_correct_method": correct_method_false_positive,
            "precision": true_positive / (true_positive + false_positive) if true_positive + false_positive else None,
            "recall": true_positive / (true_positive + false_negative) if true_positive + false_negative else None,
        },
        "years": years,
        "topics_by_year": topics,
        "subquestions": questions,
        "source_property_inventory": {
            "required_question_ids": sorted(graph_property_question_ids()),
            "required_count": len(graph_property_question_ids()),
            "validated_count": sum(
                row["graph_properties"]["independent_property_validation"] == "PASS"
                for row in questions.values()
            ),
            "not_verified_ids": sorted(
                qid for qid, row in questions.items()
                if row["graph_properties"]["independent_property_validation"] == "NOT_VERIFIED"
            ),
            "checks_are_pool_independent": all(
                not row["test_independence"]["variant_pool_read"]
                and row["graph_properties"].get("independence_basis", "").startswith("hand-derived")
                for row in questions.values()
                if row["graph_properties"].get("diagram_status") in {"required", "partial"}
                and row["graph_properties"].get("independent_property_validation") == "PASS"
            ),
        },
        "gap_inventory": _build_gap_inventory(questions),
        "partial_working_policy": {
            "not_applicable_policy": "NOT_APPLICABLE is allowed only when the official memo assigns at most one indivisible mark total. A collapsed multi-mark response without an explicit breakdown remains NOT_VERIFIED.",
            "not_applicable_ids": sorted(
                qid for qid, row in questions.items()
                if row["marking_cases"]["partial_working"]["status"] == "NOT_APPLICABLE"
            ),
            "not_verified_ids": sorted(
                qid for qid, row in questions.items()
                if row["marking_cases"]["partial_working"]["status"] == "NOT_VERIFIED"
            ),
            "policy": "N/A is retained only where the memorandum-step transcription provides no separately testable intermediate scoring response; the runner never invents partial marks. An N/A case is distinct from PASS and remains visible in the inventory.",
        },
        "alternative_method_policy": {
            "policy_version": _ALTERNATIVE_METHOD_NA_POLICY_VERSION,
            "policy": _ALTERNATIVE_METHOD_POLICY,
            "not_applicable_policy": "NOT_APPLICABLE is permitted only with an explicit task constraint or source-grounded proof that a distinct method is not meaningful. Absence of a memorandum alternative is insufficient. An approved N/A satisfies only this applicability gate.",
            "approval_required_before_gate_change": False,
            "starting_not_verified_count": 81,
            "reviewed_question_count": len(questions),
            "independently_reviewed_distinct_method_ids": sorted(_VERIFIED_DISTINCT_METHOD_REVIEWS),
            "not_verified_inventory": {
                qid: {
                    "status": "NOT_VERIFIED",
                    "official_method_group_count": row["marking_cases"]["method_group_count"],
                    "alternative_representation_status": row["marking_cases"]["alternative_representation_status"],
                    "source_reference": row["answer_reference"]["manual_source_review"],
                    "review": row["marking_cases"]["alternative_method_assessment"],
                }
                for qid, row in questions.items()
                if row["marking_cases"]["alternative_method_assessment"]["status"] == "NOT_VERIFIED"
            },
            "not_applicable_inventory": {
                qid: row["marking_cases"]["alternative_method_assessment"]
                for qid, row in questions.items()
                if row["marking_cases"]["alternative_method_assessment"]["status"] == "NOT_APPLICABLE"
            },
            "regression_criteria": [
                "Each PASS requires two full, mathematically distinct working traces for the exact original question, independently checked against its source values.",
                "The grader must award the source-backed marks for both traces; negative controls must reject altered or incomplete reasoning.",
                "Re-indexing, algebraic rewriting, or two descriptions that yield the same process do not count as a distinct method.",
                "NOT_APPLICABLE requires an exact task constraint or source-grounded proof, citations, a written rationale, and a test that leaves official-method marking independent.",
                "NOT_APPLICABLE satisfies only the alternative-method applicability gate and cannot satisfy marking, partial-credit, diagnosis, graph, teaching, or variant gates.",
                "Unreviewed or untested alternatives remain NOT_VERIFIED; no absence-of-memo-alternative shortcut is allowed.",
            ],
            "evidence_examples": {
                "source_confirmed_distinct_methods": {
                    "2024_P1_Q3.1": "successive radius-halving versus direct two-step ratio formula (official memo page 5, OR paths)",
                    "2024_P1_Q3.3": "equate the exact powers versus take logarithms after setting the general radius term equal to the target (official memo page 5)",
                    "2024_P1_Q6.1": "vertex formula versus solve f'(x)=0 (official memo page 9)",
                    "2024_P1_Q6.3": "differentiate the vertical-gap quadratic versus use its vertex formula (official memo page 9)",
                    "2024_P1_Q7.3.2": "present-value route versus future-value route using different valuation dates (official memo page 12)",
                    "2025_P1_Q2.2.2": "direct tail sum versus total sum minus preceding partial sum (official memo page 6)",
                    "2025_P1_Q3.3": "vertex formula versus differentiate the depth quadratic (official memo page 7)",
                    "2025_P1_Q3.4": "solve the quadratic term equation versus use symmetry about the vertex (official memo page 7)",
                    "2025_P1_Q9.2": "solve f''(x)<0 versus use the midpoint of the turning points as the inflection abscissa then the concavity sign (official memo page 16)",
                },
                "equivalent_representation_not_distinct": {
                    "2024_P1_Q2.1.2": "re-indexing the same added terms from n=21..75 to k=1..55 is an equivalent representation, not a distinct method",
                    "2025_P1_Q2.1.2": "writing a=8 and r=-1/2 before applying the same T_n formula is the same term-method trace, not a second method",
                    "2025_P1_Q8.1": "the two memo groups expand the same first-principles difference quotient differently; both are the same limit method",
                },
                "approved_not_applicable": {
                    qid: review["rationale"] for qid, review in _ALTERNATIVE_METHOD_NOT_APPLICABLE_REVIEWS.items()
                },
            },
            "pass_ids": sorted(qid for qid, row in questions.items() if row["marking_cases"]["alternative_valid_method_status"] == "PASS"),
            "not_applicable_ids": sorted(qid for qid, row in questions.items() if row["marking_cases"]["alternative_method_assessment"]["status"] == "NOT_APPLICABLE"),
            "not_verified_ids": sorted(qid for qid, row in questions.items() if row["marking_cases"]["alternative_method_assessment"]["status"] == "NOT_VERIFIED"),
            "fail_ids": sorted(qid for qid, row in questions.items() if row["marking_cases"]["alternative_method_assessment"]["status"] == "FAIL"),
            "status_counts": _alternative_method_applicability_counts(questions),
        },
        "cli_correct_probe_campaign": cli_correct,
        "cli_confused_probe_campaign": cli_confused,
        "limitations": [
            "Approved NOT_APPLICABLE cases are limited to 2024_P1_Q5.5, 2024_P1_Q8.3.1, 2025_P1_Q6.3, and 2025_P1_Q8.1; each satisfies only the distinct-method applicability gate.",
            "The 40 visual/context checks were hand-derived from exact question conditions or printed graph labels and cross-checked against official memo properties. They are not pixel-level trace comparisons of every plotted curve.",
            "The 2024 Q9 graph is schematic; no polynomial was inferred from its labeled turning points. Only source-labeled coordinates and memo-stated intervals were checked.",
            "The 2025 Q11.1.2 wording can imply a conditional denominator of 120, while the official memo uses 72/210. Table counts are checked, but the probability wording/denominator needs content review.",
            "Partial-credit review corrected official tick-based groupings for 2024 Q3.1 and Q11.1. Multi-mark answer-only rows without a source breakdown remain NOT_VERIFIED; one-mark atomic questions remain N/A.",
            "Synthetic teaching interactions are quality checks only and are not evidence of real-world effectiveness.",
        ],
    }
    return report


def _build_gap_inventory(questions: dict[str, dict[str, Any]]) -> dict[str, Any]:
    """Expose exact IDs and blockers; do not treat N/A or missing evidence as PASS."""
    categories: dict[str, list[str]] = defaultdict(list)
    rows = {}
    for qid, row in sorted(questions.items()):
        blockers = []
        if row["answer_reference"]["status"] != "PASS":
            blockers.append("original_source_or_answer_not_verified")
        if row["marking_cases"]["status"] != "PASS":
            blockers.append("official_marking_method_not_passed")
        if not _alternative_method_gate_satisfied(row["marking_cases"]):
            blockers.append("distinct_alternative_method_not_verified")
        if row["marking_cases"]["partial_working"]["status"] == "NOT_VERIFIED":
            blockers.append("partial_credit_behavior_not_verified")
        if row["diagnosis_cases"]["status"] != "PASS":
            blockers.append("diagnosis_not_passed")
        if row["graph_properties"]["independent_property_validation"] not in {"PASS", "NOT_REQUIRED"}:
            blockers.append("source_property_check_not_verified")
        if row["teaching_interactions"]["status"] != "PASS":
            blockers.append("teaching_interaction_not_passed")
        if row["variant_validation"]["status"] != "PASS":
            blockers.append("exact_year_pool_not_passed")
        if row["s7_h_status"] != "PASS" and not blockers:
            blockers.append("other_s7_h_gate_not_passed")
        rows[qid] = {
            "s7_h_status": row["s7_h_status"],
            "graph_property_status": row["graph_properties"]["independent_property_validation"],
            "alternative_method_status": row["marking_cases"]["alternative_valid_method_status"],
            "alternative_method_applicability_status": row["marking_cases"]["alternative_method_assessment"]["status"],
            "partial_working_status": row["marking_cases"]["partial_working"]["status"],
            "blockers": blockers,
        }
        for blocker in blockers:
            categories[blocker].append(qid)
    return {
        "question_count": len(rows),
        "question_statuses": rows,
        "blocker_ids": {key: sorted(value) for key, value in sorted(categories.items())},
    }


def update_completion_ledger(report: dict[str, Any]) -> dict[str, Any]:
    """Attach direct S7-H evidence without promoting rows that missed criteria."""
    ledger = json.loads(LEDGER_PATH.read_text(encoding="utf-8"))
    questions = report.get("subquestions", {})
    if set(questions) != set(ledger.get("subquestions", {})):
        raise ValueError("S7-H evidence must match the ledger's exact 98 question IDs")
    for qid, evidence in questions.items():
        row = ledger["subquestions"][qid]
        status = evidence.get("s7_h_status", "NOT_VERIFIED")
        pool_validation = evidence.get("variant_validation") or {}
        if pool_validation.get("status") == "PASS" and pool_validation.get("sha256"):
            row.setdefault("variants", {})["pool_sha256"] = pool_validation["sha256"]
        elif row.get("variants", {}).get("pool_sha256"):
            row["variants"].pop("pool_sha256", None)
        case_types = {
            "official_method_responses": len(evidence.get("marking_cases", {}).get("methods", [])),
            "alternative_representations": int(evidence.get("marking_cases", {}).get("alternative_representation_status") == "PASS"),
            "partial_working": 1,
            "visible_error_workings": len(evidence.get("diagnosis_cases", {}).get("visible_error_fixtures", [])),
            "correct_answer_controls": sum(case.get("kind") == "correct_answer" for case in evidence.get("diagnosis_cases", {}).get("negative_controls", [])),
            "wrong_final_only_controls": sum(case.get("kind") == "wrong_final_only" for case in evidence.get("diagnosis_cases", {}).get("negative_controls", [])),
            "ambiguous_controls": sum(case.get("kind") == "ambiguous" for case in evidence.get("diagnosis_cases", {}).get("negative_controls", [])),
            "correct_probe_interactions": 1,
            "confused_probe_interactions": 1,
        }
        row["s7_h_independent_holdout"] = {
            "status": status,
            "case_count": sum(case_types.values()),
            "case_types": case_types,
            "source_reference": evidence.get("answer_reference"),
            "marking": evidence.get("marking_cases"),
            "diagnosis": evidence.get("diagnosis_cases"),
            "teaching_interactions": evidence.get("teaching_interactions"),
            "independence": evidence.get("test_independence"),
            "variant_validation": pool_validation,
            "graph_properties": evidence.get("graph_properties"),
        }
        row.setdefault("coverage_stages", {})["independent_holdout"] = status
        row.setdefault("marking_scheme", {})["total_marks"] = int(evidence.get("marking_cases", {}).get("memo_total_marks") or 0)
        row["marking_scheme"]["step_count"] = int(evidence.get("marking_cases", {}).get("memo_step_count") or 0)
        gaps = set(row.get("verification_gaps", []))
        if status == "PASS":
            gaps.discard("subquestion_specific_independent_holdout_not_verified")
        else:
            gaps.add("subquestion_specific_independent_holdout_not_verified")
        if not _alternative_method_gate_satisfied(evidence.get("marking_cases", {})):
            gaps.add("independent_alternative_method_not_verified")
        else:
            gaps.discard("independent_alternative_method_not_verified")
        if (evidence.get("graph_properties") or {}).get("independent_property_validation") == "NOT_VERIFIED":
            gaps.add("independent_graph_property_validation_not_verified")
        else:
            gaps.discard("independent_graph_property_validation_not_verified")
        row["verification_gaps"] = sorted(gaps)
        blockers = set(row.get("blockers", []))
        if status == "PASS":
            blockers.discard("subquestion_specific_independent_holdout_not_verified")
        else:
            blockers.add("subquestion_specific_independent_holdout_not_verified")
        if "independent_alternative_method_not_verified" in gaps:
            blockers.add("independent_alternative_method_not_verified")
        else:
            blockers.discard("independent_alternative_method_not_verified")
        if "independent_graph_property_validation_not_verified" in gaps:
            blockers.add("independent_graph_property_validation_not_verified")
        else:
            blockers.discard("independent_graph_property_validation_not_verified")
        row["blockers"] = sorted(blockers)
        if status == "FAIL" or any(stage == "FAIL" for stage in row.get("coverage_stages", {}).values()):
            row["end_to_end_readiness"] = "FAIL"
        elif status == "PASS" and not blockers and all(
            stage == "PASS" for stage in row.get("coverage_stages", {}).values()
        ):
            row["end_to_end_readiness"] = "PASS"
        else:
            row["end_to_end_readiness"] = "NOT_VERIFIED"

    for year in (2024, 2025):
        selected = [row for row in ledger["subquestions"].values() if row.get("year") == year]
        ledger["summary_by_year"][str(year)]["s7_h_independent_holdouts"] = {
            "subquestions": len(selected),
            "pass": sum(row.get("s7_h_independent_holdout", {}).get("status") == "PASS" for row in selected),
            "not_verified": sum(row.get("s7_h_independent_holdout", {}).get("status") == "NOT_VERIFIED" for row in selected),
            "fail": sum(row.get("s7_h_independent_holdout", {}).get("status") == "FAIL" for row in selected),
        }
        ledger["summary_by_year"][str(year)]["s7_end_to_end_pass"] = sum(
            row.get("end_to_end_readiness") == "PASS" for row in selected
        )
        ledger["summary_by_year"][str(year)]["not_verified"] = sum(
            row.get("end_to_end_readiness") == "NOT_VERIFIED" for row in selected
        )
        ledger["summary_by_year"][str(year)]["failed"] = sum(
            row.get("end_to_end_readiness") == "FAIL" for row in selected
        )
    ledger["status"] = "COMPLETE" if all(
        row.get("end_to_end_readiness") == "PASS" for row in ledger["subquestions"].values()
    ) else "IN_PROGRESS"
    ledger.setdefault("s7_h_report", "reports/quality-gates/p1-independent-holdouts-s7-h.json")
    LEDGER_PATH.write_text(json.dumps(ledger, ensure_ascii=False, indent=2, sort_keys=True) + "\n", encoding="utf-8")
    return ledger


def run_and_write_s7_h(report_path: Path | None = None) -> dict[str, Any]:
    report = run_s7_h_campaign()
    report_path = Path(report_path or DEFAULT_REPORT_PATH)
    report_path.parent.mkdir(parents=True, exist_ok=True)
    report_path.write_text(json.dumps(report, ensure_ascii=False, indent=2, sort_keys=True) + "\n", encoding="utf-8")
    report["report_path"] = report_path.relative_to(ROOT).as_posix() if report_path.is_relative_to(ROOT) else str(report_path)
    ledger = update_completion_ledger(report)
    report["ledger_status"] = ledger.get("status")
    report_path.write_text(json.dumps(report, ensure_ascii=False, indent=2, sort_keys=True) + "\n", encoding="utf-8")
    return report
