"""Deterministic synthetic quality gate for November 2025 P1 Question 2.

All learner records are created in a private temporary LearnerStore and are
tagged ``synthetic``. The report is a code-driven comparison against explicit
memo fixtures; it is not learning-effectiveness evidence.
"""
from __future__ import annotations

import builtins
import contextlib
import io
import json
import random
import re
import tempfile
from collections import Counter, defaultdict
from dataclasses import dataclass
from fractions import Fraction
from pathlib import Path

from .diagnosis import diagnose
from .learner_store import open_store, provenance_from_evidence_json
from .math_grader import grade
from .question_loader import load_year_questions
from .schemas import LearnerState, WorkingStep, WorkingSubmission
from .step_grader import first_failed_step_diagnosis, grade_steps
from .tutor_engine import TutorEngine
from . import teaching_objectives


_ROOT = Path(__file__).resolve().parents[2]
_STEP_MARKS_PATH = (
    _ROOT / "data" / "processed" / "memo_step_marks"
    / "memo_step_marks_2025_P1.csv"
)


SEED = 20251102
QUESTION_IDS = (
    "2025_P1_Q2.1.1",
    "2025_P1_Q2.1.2",
    "2025_P1_Q2.1.3",
    "2025_P1_Q2.2.1",
    "2025_P1_Q2.2.2",
)
SKILLS = {
    "2025_P1_Q2.1.1": "sequences.gp.ratio",
    "2025_P1_Q2.1.2": "sequences.gp.term",
    "2025_P1_Q2.1.3": "sequences.gp.sum_infinity",
    "2025_P1_Q2.2.1": "sequences.ap.difference",
    "2025_P1_Q2.2.2": "sequences.ap.sum",
}
EXPECTED_ANSWERS = {
    "2025_P1_Q2.1.1": "t=-2",
    "2025_P1_Q2.1.2": "T_25=(1/2)^21",
    "2025_P1_Q2.1.3": "S_inf=16/3",
    "2025_P1_Q2.2.1": "32",
    "2025_P1_Q2.2.2": "k=21",
}
MARKS = {
    "2025_P1_Q2.1.1": 3,
    "2025_P1_Q2.1.2": 3,
    "2025_P1_Q2.1.3": 2,
    "2025_P1_Q2.2.1": 2,
    "2025_P1_Q2.2.2": 5,
}
MISCONCEPTION_BY_QID = {
    "2025_P1_Q2.1.1": "M_SEQ_TYPE_CONFUSION",
    "2025_P1_Q2.1.3": "M_SEQ_INFINITY",
    "2025_P1_Q2.2.1": "M_SEQ_ARITH_FORMULA",
    "2025_P1_Q2.2.2": "M_SEQ_SIGMA_COUNT",
}
OBJECTIVE_BY_MISCONCEPTION = {
    "M_SEQ_TYPE_CONFUSION": "TO_2025_P1_Q2_211_GP_RATIO_V1",
    "M_SEQ_INFINITY": "TO_2025_P1_Q2_213_INFINITY_V1",
    "M_SEQ_ARITH_FORMULA": "TO_2025_P1_Q2_221_TERM_DIFFERENCE_V1",
    "M_SEQ_SIGMA_COUNT": "TO_2025_P1_Q2_222_SIGMA_COUNT_V1",
}
TARGET_DISTRIBUTION = {
    "correct": 250,
    "known_misconception": 350,
    "partial": 200,
    "ambiguous_or_candidate": 200,
}
KNOWN_PER_QID = {
    "2025_P1_Q2.1.1": 100,
    "2025_P1_Q2.1.3": 100,
    "2025_P1_Q2.2.1": 75,
    "2025_P1_Q2.2.2": 75,
}


@dataclass(frozen=True)
class Scenario:
    scenario_id: str
    learner_id: str
    question_id: str
    category: str
    method_id: str
    learner_lines: tuple[str, ...]
    expected_marks: int
    expected_misconception_id: str | None = None
    candidate_error: str | None = None
    candidate_class: str | None = None
    run_seed: int = SEED

    @property
    def response(self) -> str:
        return self.learner_lines[-1] if self.learner_lines else ""


def _fixture(method_id, lines, marks, *, expected_mid=None,
             candidate_error=None, candidate_class=None):
    return {
        "method_id": method_id,
        "lines": tuple(lines),
        "marks": marks,
        "expected_mid": expected_mid,
        "candidate_error": candidate_error,
        "candidate_class": candidate_class,
    }


def _fixtures(question_id, category):
    if category == "correct":
        return {
            "2025_P1_Q2.1.1": [
                _fixture("ratio_crossmultiply", [
                    "T2/T1 = T3/T2",
                    "(t-2)/(t+10)=(t+4)/(t-2)",
                    "(t-2)^2=(t+4)(t+10)",
                    "t=-2",
                ], 3),
                _fixture("ratio_crossmultiply_reordered", [
                    "(t-2)/(t+10)=(t+4)/(t-2)",
                    "(t-2)^2=(t+10)(t+4)",
                    "-18t=36",
                    "t=-2",
                ], 3),
            ],
            "2025_P1_Q2.1.2": [
                _fixture("term_formula_exponential", [
                    "a=8; r=-1/2",
                    "T25=8(-1/2)^24",
                    "T25=(1/2)^21",
                ], 3),
                _fixture("equivalent_power_of_two", [
                    "T25=8(-1/2)^24",
                    "T25=2^3*2^-24",
                    "T25=2^-21",
                ], 3),
                _fixture("accepted_equivalent_base", [
                    "T25=8(-1/2)^24",
                    "T25=(128)^-3",
                ], 3),
            ],
            "2025_P1_Q2.1.3": [
                _fixture("infinite_sum_exact", [
                    "a=8; r=-1/2",
                    "S_inf=8/(1-(-1/2))",
                    "S_inf=16/3",
                ], 2),
                _fixture("infinite_sum_decimal", [
                    "r=-1/2",
                    "8/(1+1/2)=16/3",
                    "S_inf=5.33",
                ], 2),
            ],
            "2025_P1_Q2.2.1": [
                _fixture("term_gap_shortcut", [
                    "T14-T6=4x8",
                    "T14-T6=32",
                ], 2),
                _fixture("memo_term_substitution", [
                    "T14-T6=(4(14)-1)-(4(6)-1)",
                    "T14-T6=55-23",
                    "T14-T6=32",
                ], 2),
            ],
            "2025_P1_Q2.2.2": [
                _fixture("sigma_count_full_solution", [
                    "n=118-k",
                    "T117=467",
                    "S_(118-k)=(118-k)/2[4k-1+467]",
                    "2k^2-3k-819=0",
                    "(k-21)(2k+39)=0",
                    "k=21",
                ], 5),
                _fixture("sigma_sum_endpoint_form", [
                    "n=118-k",
                    "a=4k-1; l=467",
                    "26675=(118-k)/2[(4k-1)+467]",
                    "2k^2-3k-819=0",
                    "k=21",
                ], 5),
            ],
        }[question_id]

    if category == "partial":
        return {
            "2025_P1_Q2.1.1": [
                _fixture("ratio_equation_only", [
                    "(t-2)/(t+10)=(t+4)/(t-2)",
                ], 1),
                _fixture("ratio_and_crossmultiply", [
                    "(t-2)/(t+10)=(t+4)/(t-2)",
                    "(t-2)^2=(t+4)(t+10)",
                ], 2),
            ],
            "2025_P1_Q2.1.2": [
                _fixture("state_first_term_ratio", ["a=8; r=-1/2"], 1),
                _fixture("state_and_substitution", [
                    "a=8; r=-1/2", "T25=8(-1/2)^24",
                ], 2),
            ],
            "2025_P1_Q2.1.3": [
                _fixture("sum_formula_substitution", [
                    "S_inf=8/(1-(-1/2))",
                ], 1),
            ],
            "2025_P1_Q2.2.1": [
                _fixture("term_gap_method_only", ["T14-T6=4x8"], 1),
            ],
            "2025_P1_Q2.2.2": [
                _fixture("term_count_only", ["n=118-k"], 1),
                _fixture("count_and_last_term", [
                    "n=118-k", "T117=467",
                ], 2),
                _fixture("count_last_term_sum_substitution", [
                    "n=118-k", "T117=467",
                    "S_(118-k)=(118-k)/2[4k-1+467]",
                ], 3),
            ],
        }[question_id]

    if category == "known_misconception":
        expected_mid = MISCONCEPTION_BY_QID[question_id]
        return {
            "2025_P1_Q2.1.1": [
                _fixture("equates_adjacent_differences", [
                    "Equate adjacent differences",
                    "T2-T1=T3-T2",
                    "t=5",
                ], 0, expected_mid=expected_mid),
                _fixture("arith_difference_equation", [
                    "The adjacent differences are equated",
                    "(t-2)-(t+10)=(t+4)-(t-2)",
                    "-12=6",
                    "t=5",
                ], 0, expected_mid=expected_mid),
            ],
            "2025_P1_Q2.1.3": [
                _fixture("ratio_outside_convergence_range", [
                    "a=8; r=2",
                    "S_inf=8/(1-2)",
                    "S_inf=-8",
                ], 0, expected_mid=expected_mid),
                _fixture("finite_sum_formula_for_infinity", [
                    "r=-1/2",
                    "S_n=8(1-(-1/2)^n)/(1-(-1/2))",
                    "I used the finite sum formula for this infinite series",
                ], 0, expected_mid=expected_mid),
            ],
            "2025_P1_Q2.2.1": [
                _fixture("common_difference_instead_of_term_gap", [
                    "d=4", "Therefore answer=4",
                ], 0, expected_mid=expected_mid),
                _fixture("states_common_difference_only", [
                    "Common difference is 4", "The requested difference is 4",
                ], 0, expected_mid=expected_mid),
            ],
            "2025_P1_Q2.2.2": [
                _fixture("omits_inclusive_endpoint", [
                    "n=117-k",
                    "T117=467",
                    "k=22",
                ], 1, expected_mid=expected_mid),
                _fixture("states_wrong_sigma_count", [
                    "Number of terms=117-k",
                    "S_n=n/2[2a+(n-1)d]",
                    "k=22",
                ], 0, expected_mid=expected_mid),
            ],
        }[question_id]

    if category == "ambiguous_or_candidate":
        return {
            "2025_P1_Q2.1.1": [
                _fixture("documented_expansion_slip", [
                    "(t-2)/(t+10)=(t+4)/(t-2)",
                    "(t-2)^2=(t+4)(t+10)",
                    "t^2-4t+4=t^2+14t+4",
                    "t=0",
                ], 2,
                 candidate_error="Expansion error after valid GP ratio setup",
                 candidate_class="documented_dbe_aspect_unimplemented"),
                _fixture("insufficient_answer_only", ["t=5"], 0,
                         candidate_error="Wrong final answer without diagnostic working",
                         candidate_class="insufficient_evidence_not_a_misconception"),
            ],
            "2025_P1_Q2.1.2": [
                # The written substitution explicitly shows exponent 25 for
                # T_25, while the stated formula requires n-1=24.  This is
                # an observed procedural error in a synthetic fixture; its
                # candidate provenance remains non-DBE and makes no claim
                # about the learner's underlying cause or population rate.
                _fixture("candidate_off_by_one_exponent", [
                    "a=8; r=-1/2",
                    "T25=8(-1/2)^25",
                    "T25=-(1/2)^22",
                ], 1, expected_mid="M_2025_P1_Q2_1_2_OFF_BY_ONE_EXPONENT",
                 candidate_error="Off-by-one term exponent",
                 candidate_class="synthetic_candidate_hypothesis"),
                _fixture("unusual_unexplained_answer", ["T25=1/2"], 0,
                         candidate_error="Unexplained T25 answer",
                         candidate_class="insufficient_evidence_not_a_misconception"),
            ],
            "2025_P1_Q2.1.3": [
                _fixture("candidate_arithmetic_simplification", [
                    "r=-1/2",
                    "S_inf=8/(1-(-1/2))",
                    "S_inf=16/2",
                ], 1,
                 candidate_error="Arithmetic simplification after correct convergence setup",
                 candidate_class="synthetic_candidate_hypothesis"),
                _fixture("unexplained_infinite_sum_answer", ["S_inf=10"], 0,
                         candidate_error="Wrong sum without explanatory working",
                         candidate_class="insufficient_evidence_not_a_misconception"),
            ],
            "2025_P1_Q2.2.1": [
                _fixture("candidate_subtraction_slip", [
                    "T14-T6=(4(14)-1)-(4(6)-1)",
                    "T14-T6=55-23",
                    "T14-T6=31",
                ], 1,
                 candidate_error="Subtraction error after correct term evaluation",
                 candidate_class="synthetic_candidate_hypothesis"),
                _fixture("unexplained_term_difference_answer", ["31"], 0,
                         candidate_error="Wrong term difference without working",
                         candidate_class="insufficient_evidence_not_a_misconception"),
            ],
            "2025_P1_Q2.2.2": [
                _fixture("documented_first_term_substitution", [
                    "n=118-k",
                    "T117=467",
                    "T1=4(1)-1",
                    "k=22",
                ], 2,
                 candidate_error="First term substituted at p=1 instead of p=k",
                 candidate_class="documented_dbe_aspect_unimplemented"),
                _fixture("unexplained_sigma_answer", ["k=22"], 0,
                         candidate_error="Wrong k without sigma working",
                         candidate_class="insufficient_evidence_not_a_misconception"),
            ],
        }[question_id]

    raise ValueError(f"unknown scenario category: {category}")


def generate_scenarios(seed=SEED):
    """Build exactly 1,000 deterministic, labelled response scenarios."""
    rng = random.Random(seed)
    planned = []
    for category in ("correct", "partial", "ambiguous_or_candidate"):
        for question_id in QUESTION_IDS:
            planned.extend(
                (question_id, category, fixture)
                for _ in range(40 if category != "correct" else 50)
                for fixture in (rng.choice(_fixtures(question_id, category)),)
            )
    for question_id, count in KNOWN_PER_QID.items():
        planned.extend(
            (question_id, "known_misconception",
             rng.choice(_fixtures(question_id, "known_misconception")))
            for _ in range(count)
        )
    if len(planned) != 1000:
        raise AssertionError(f"scenario distribution produced {len(planned)} cases")
    rng.shuffle(planned)
    return [
        Scenario(
            scenario_id=f"S-{index:04d}",
            learner_id=f"Learner-{index:04d}",
            question_id=question_id,
            category=category,
            method_id=fixture["method_id"],
            learner_lines=fixture["lines"],
            expected_marks=fixture["marks"],
            expected_misconception_id=fixture["expected_mid"],
            candidate_error=fixture["candidate_error"],
            candidate_class=fixture["candidate_class"],
            run_seed=seed,
        )
        for index, (question_id, category, fixture) in enumerate(planned, 1)
    ]


def _independent_expected_values():
    # Recompute the memo answers from the paper's given mathematical data.
    t = Fraction(-2)
    gp_terms = (t + 10, t - 2, t + 4)
    assert gp_terms == (8, -4, 2)
    assert Fraction(gp_terms[1], gp_terms[0]) == Fraction(gp_terms[2], gp_terms[1])
    t25 = Fraction(8) * Fraction(-1, 2) ** 24
    assert t25 == Fraction(1, 2) ** 21
    infinite_sum = Fraction(8, 1) / (1 - Fraction(-1, 2))
    assert infinite_sum == Fraction(16, 3)
    t14, t6 = 4 * 14 - 1, 4 * 6 - 1
    assert (t14, t6, t14 - t6) == (55, 23, 32)
    n, first, last, d = 118 - 21, 4 * 21 - 1, 4 * 117 - 1, 4
    assert (n, first, last) == (97, 83, 467)
    assert Fraction(n, 2) * (first + last) == 26675
    return {
        "2025_P1_Q2.1.1": "t=-2",
        "2025_P1_Q2.1.2": "T_25=(1/2)^21",
        "2025_P1_Q2.1.3": "S_inf=16/3",
        "2025_P1_Q2.2.1": "32",
        "2025_P1_Q2.2.2": "k=21",
    }


def validate_scenario(scenario):
    """Validate every fixture by named arithmetic facts, not model judgment."""
    if not scenario.learner_lines or not all(
        isinstance(line, str) and line.strip() for line in scenario.learner_lines
    ):
        return False, "empty or malformed written response"
    expected = _independent_expected_values()[scenario.question_id]
    lines = "\n".join(scenario.learner_lines).replace("−", "-")
    compact = re.sub(r"\s+", "", lines).lower()
    if scenario.category == "correct":
        if scenario.question_id == "2025_P1_Q2.1.1":
            return (
                "(t-2)/(t+10)=(t+4)/(t-2)" in compact
                and "t=-2" in compact,
                "geometric ratio equation and t=-2",
            )
        if scenario.question_id == "2025_P1_Q2.1.2":
            correct_forms = (
                "t25=(1/2)^21", "t25=2^-21", "t25=(128)^-3",
            )
            return any(form in compact for form in correct_forms), "fractional-power equivalence"
        if scenario.question_id == "2025_P1_Q2.1.3":
            return (
                "16/3" in compact or "5.33" in compact,
                "a/(1-r)=16/3 (5.33 to memo precision)",
            )
        if scenario.question_id == "2025_P1_Q2.2.1":
            return "32" in compact and ("55-23" in compact or "4x8" in compact), "T14-T6=32"
        return "k=21" in compact and "118-k" in compact, "inclusive count and k=21"

    if scenario.category == "partial":
        valid_prefixes = {
            "2025_P1_Q2.1.1": ("(t-2)/(t+10)=(t+4)/(t-2)", "(t-2)^2=(t+4)(t+10)"),
            "2025_P1_Q2.1.2": ("a=8;r=-1/2", "t25=8(-1/2)^24"),
            "2025_P1_Q2.1.3": ("s_inf=8/(1-(-1/2))",),
            "2025_P1_Q2.2.1": ("t14-t6=4x8",),
            "2025_P1_Q2.2.2": ("n=118-k", "t117=467", "s_(118-k)=(118-k)/2[4k-1+467]"),
        }[scenario.question_id]
        allowed = [prefix for prefix in valid_prefixes if prefix in compact]
        return bool(allowed), "valid intermediate step(s) from the official method"

    if scenario.category == "known_misconception":
        expected_mid = MISCONCEPTION_BY_QID[scenario.question_id]
        if scenario.question_id == "2025_P1_Q2.1.1":
            valid = "t2-t1=t3-t2" in compact or (
                "-12=6" in compact and "differencesareequated" in compact
            )
        elif scenario.question_id == "2025_P1_Q2.1.3":
            valid = (
                ("r=2" in compact and "s_inf" in compact)
                or "s_n=8(1-(-1/2)^n)/(1-(-1/2))" in compact
            )
        elif scenario.question_id == "2025_P1_Q2.2.1":
            valid = (
                ("d=4" in compact or "commondifferenceis4" in compact)
                and ("answer=4" in compact or "difference=4" in compact
                     or "requesteddifferenceis4" in compact)
            )
        else:
            valid = "n=117-k" in compact or "numberofterms=117-k" in compact
        return valid and scenario.expected_misconception_id == expected_mid, f"visible {expected_mid} error pattern"

    # Ambiguous scenarios are real calculations with a specific incomplete,
    # unsupported, or documented-but-unimplemented error, verified below.
    candidate_checks = {
        "documented_expansion_slip": "t^2-4t+4=t^2+14t+4" in compact,
        "insufficient_answer_only": len(scenario.learner_lines) == 1 and "t=5" == compact,
        "candidate_off_by_one_exponent": "t25=8(-1/2)^25" in compact,
        "unusual_unexplained_answer": "t25=1/2" in compact,
        "candidate_arithmetic_simplification": "s_inf=16/2" in compact,
        "unexplained_infinite_sum_answer": "s_inf=10" in compact,
        "candidate_subtraction_slip": "55-23" in compact and "=31" in compact,
        "unexplained_term_difference_answer": compact == "31",
        "documented_first_term_substitution": "t1=4(1)-1" in compact,
        "unexplained_sigma_answer": compact == "k=22",
    }
    valid = candidate_checks.get(scenario.method_id, False)
    # A candidate error must not be the memo answer by arithmetic coincidence.
    return bool(valid and scenario.response != expected), scenario.candidate_error or "uncertain working"


def _cli_mark_status(mark_result, answer_result):
    if mark_result["total_marks"] > 0:
        if mark_result["awarded_marks"] == mark_result["total_marks"]:
            return "match"
        if mark_result["awarded_marks"] > 0:
            return "partial"
        return "no_match"
    return answer_result.kind.value


def _cli_diagnosis(problem, lines, answer_result, mark_result):
    text = "\n".join(lines)
    raw = diagnose(
        problem.skill_id,
        text,
        problem.expected_answer,
        prompt=problem.prompt,
        question_id=problem.problem_id,
        learner_lines=list(lines),
    )
    misconception_id = raw.misconception_id
    fallback = None
    if (
        not misconception_id
        and mark_result["total_marks"] > 0
        and answer_result.kind.value != "match"
    ):
        fallback, _description, _rule = first_failed_step_diagnosis(
            mark_result,
            skill_id=problem.skill_id,
            learner_line_count=len(lines),
        )
        if fallback:
            misconception_id = fallback
    return raw, misconception_id, fallback


def _grade_expectation(question_id, category, fixture):
    if category == "correct":
        return MARKS[question_id]
    return fixture["marks"]


def _probe_response(objective, scenario_index):
    probe = objective.get("lesson", {}).get("probe", {})
    expected = str(probe.get("expected", "")).strip()
    if scenario_index % 2 == 0:
        return expected
    return "I am not sure yet"


@contextlib.contextmanager
def _patched_attribute(obj, name, value):
    old = getattr(obj, name)
    setattr(obj, name, value)
    try:
        yield
    finally:
        setattr(obj, name, old)


def run_cli_smoke(seed=SEED):
    """Exercise the CLI paper picker and full five-part Q2 answer-book flow.

    Top-level ``main`` is not invoked because it pins the learner database to
    the project data directory and requires the migration ledger. The actual
    picker and whole-question learner flow run against a temporary store.
    """
    from scripts import cli_tutor

    questions = [
        problem for problem in load_year_questions(2025, paper="P1")
        if problem.problem_id in QUESTION_IDS
    ]
    if {problem.problem_id for problem in questions} != set(QUESTION_IDS):
        raise AssertionError("question loader did not supply all five 2025 P1 Q2 items")
    nav_inputs = iter(("1", "1", "1"))
    with _patched_attribute(builtins, "input", lambda _prompt="": next(nav_inputs)):
        group = cli_tutor._pick_paper_question(questions)
    if not group or {problem.problem_id for problem in group} != set(QUESTION_IDS):
        raise AssertionError("CLI paper picker did not return the selected 2025 Q2 group")
    learner_id = "Learner-CLI-0001"
    work_and_probe = iter((
        "T2/T1=T3/T2", "(t-2)/(t+10)=(t+4)/(t-2)",
        "(t-2)^2=(t+4)(t+10)", "t=-2", "done",
        "a=8; r=-1/2", "T25=8(-1/2)^24", "T25=(1/2)^21", "done",
        "S_inf=8/(1-(-1/2))", "S_inf=16/3", "done",
        "d=4", "Therefore answer=4", "done", "28",
        "T14-T6=4(14-6)", "T14-T6=32", "done", "3",
        "n=118-k", "T117=467",
        "S_(118-k)=(118-k)/2[4k-1+467]",
        "2k^2-3k-819=0", "(k-21)(2k+39)=0", "k=21", "done",
    ))
    output = io.StringIO()
    with tempfile.TemporaryDirectory(prefix="methodmarker-cli-qg-") as temp:
        from src.tutor.schema_migrations import apply_schema_migrations
        store = open_store(Path(temp) / "cli-synthetic.sqlite")
        apply_schema_migrations(store.db_path)
        session_id = "session-cli-synthetic-q2"
        store.load_learner(learner_id)
        store.start_session(learner_id, group[0].skill_id, session_id=session_id)
        engine = TutorEngine(use_llm_phraser=False)
        try:
            with (
                _patched_attribute(builtins, "input", lambda _prompt="": next(work_and_probe)),
                _patched_attribute(cli_tutor, "_PLAN_RUNNER_OK", False),
                _patched_attribute(cli_tutor, "_load_variant_pool_for_problem", lambda *_args, **_kwargs: []),
                contextlib.redirect_stdout(output),
            ):
                result = cli_tutor._run_whole_question(
                    engine,
                    store,
                    learner_id,
                    session_id,
                    group,
                    logger=None,
                    source_provenance="synthetic",
                )
            rows = store.conn.execute(
                "SELECT attempt_id, question_id, response, misconception_id, "
                "evidence_json FROM attempt WHERE learner_id=? ORDER BY rowid",
                (learner_id,),
            ).fetchall()
            attempt_counts = Counter(row[1] for row in rows)
            expected_counts = {question_id: 1 for question_id in QUESTION_IDS}
            expected_counts["2025_P1_Q2.2.1"] = 2  # one diagnosed attempt, then the original-question retry
            if attempt_counts != expected_counts:
                raise AssertionError(f"CLI whole-question flow did not persist the five anchors and one retry: {attempt_counts}")
            q221 = next(row for row in rows if row[1] == "2025_P1_Q2.2.1")
            intervention_rows = store.conn.execute(
                "SELECT action_desc, context FROM intervention "
                "WHERE learner_id=? ORDER BY applied_at, intervention_id",
                (learner_id,),
            ).fetchall()
            contexts = [json.loads(item[1]) for item in intervention_rows]
            objective_context = next(
                (context for context in contexts if context.get("objective_id")), None
            )
            return {
                "ran": True,
                "path": "scripts.cli_tutor._pick_paper_question + _run_whole_question",
                "top_level_main_executed": False,
                "selected_question_ids": sorted(item.problem_id for item in group),
                "learner_id": learner_id,
                "question_id": q221[1],
                "response": q221[2],
                "misconception_id": q221[3],
                "provenance": provenance_from_evidence_json(q221[4]),
                "all_attempts_provenance": [
                    provenance_from_evidence_json(row[4]) for row in rows
                ],
                "attempt_count": len(rows),
                "cli_return": result or "question_complete",
                "displayed_marks": re.findall(r"mark:\s+(\d+/\d+)", output.getvalue()),
                "teaching_displayed": "The common difference is the change between consecutive terms." in output.getvalue(),
                "probe_correct_displayed": "The expected form is: 28" not in output.getvalue(),
                "objective_id": objective_context.get("objective_id") if objective_context else None,
                "objective_version": objective_context.get("version") if objective_context else None,
                "objective_probe_assessment": objective_context.get("post_teaching_assessment") if objective_context else None,
                "interventions_recorded": len(contexts),
                "temporary_store_only": True,
                "startup_limitation": (
                    "Top-level main was not launched: it fixes learners.db under the repository "
                    "and requires central migration readiness. No production path was opened."
                ),
            }
        finally:
            store.close()


def run_quality_gate(seed=SEED, *, include_cli_smoke=True):
    """Run all 1,000 scenarios through grading, diagnosis and Brain recording."""
    scenarios = generate_scenarios(seed)
    problems = {
        problem.problem_id: problem
        for problem in load_year_questions(2025, paper="P1")
        if problem.problem_id in QUESTION_IDS
    }
    if set(problems) != set(QUESTION_IDS):
        raise AssertionError("question loader is missing one or more target subquestions")
    memo_answers = _independent_expected_values()
    for question_id, official_answer in memo_answers.items():
        if not grade(official_answer, problems[question_id].expected_answer).kind.value == "match":
            raise AssertionError(f"loader answer differs from independently checked memo: {question_id}")
        if problems[question_id].skill_id != SKILLS[question_id]:
            raise AssertionError(f"loader skill mismatch for {question_id}")

    category_counts = Counter(scenario.category for scenario in scenarios)
    if dict(category_counts) != TARGET_DISTRIBUTION:
        raise AssertionError(f"unexpected scenario category distribution: {category_counts}")
    mathematical_checks = [validate_scenario(scenario) for scenario in scenarios]
    invalid = [
        (scenario.scenario_id, scenario.method_id, result[1])
        for scenario, result in zip(scenarios, mathematical_checks)
        if not result[0]
    ]
    if invalid:
        raise AssertionError(f"independent fixture validation failed: {invalid[:5]}")

    teaching_objectives._CACHE = None
    attempt_records = []
    expected_by_mid = Counter(
        scenario.expected_misconception_id
        for scenario in scenarios if scenario.expected_misconception_id
    )
    overall = Counter()
    for metric in (
        "true_positive", "false_positive", "false_negative",
        "ambiguous_correctly_uncertain", "partial_left_without_diagnosis",
        "correct_responses_not_diagnosed", "marking_agreements",
        "marking_disagreements", "teaching_selection_correct",
        "teaching_selection_errors", "evidence_integrity_passes",
        "evidence_integrity_failures", "teachings_selected",
        "teachings_delivered_and_recorded", "teaching_delivery_failures",
        "synthetic_probe_correct", "synthetic_probe_incorrect",
        "engine_cli_diagnosis_disagreements",
    ):
        overall[metric] = 0
    per_question = defaultdict(Counter)
    per_misconception = defaultdict(Counter)
    candidate_records = {}
    marking_disagreement_examples = defaultdict(list)
    marking_disagreements_by_method = Counter()
    diagnosis_failure_examples = []
    teaching_selection_failure_examples = []
    temporary_store_audit = {}
    with tempfile.TemporaryDirectory(prefix="methodmarker-brain-qg-") as temp:
        # In-memory SQLite is isolated to this run and avoids leaving learner
        # files or sidecars on disk. The separate CLI smoke uses a temp file.
        store = open_store(":memory:")
        try:
            for index, scenario in enumerate(scenarios, 1):
                problem = problems[scenario.question_id]
                independent_ok, validation_basis = validate_scenario(scenario)
                text = "\n".join(scenario.learner_lines)
                answer_result = grade(text, problem.expected_answer)
                mark_result = grade_steps(
                    problem.problem_id,
                    list(scenario.learner_lines),
                    csv_path=_STEP_MARKS_PATH,
                )
                actual_mark = mark_result["awarded_marks"]
                grade_status = _cli_mark_status(mark_result, answer_result)

                submission = WorkingSubmission(
                    steps=[
                        WorkingStep(step_index, line, source="synthetic")
                        for step_index, line in enumerate(scenario.learner_lines, 1)
                    ],
                    source="synthetic",
                    final_answer=scenario.response,
                )
                action = TutorEngine(use_llm_phraser=False).step(
                    LearnerState(
                        learner_id=scenario.learner_id,
                        skill_id=problem.skill_id,
                    ),
                    problem,
                    submission,
                )
                cli_diagnosis, cli_misconception, step_fallback = _cli_diagnosis(
                    problem, scenario.learner_lines, answer_result, mark_result
                )
                expected_mid = scenario.expected_misconception_id
                true_positive = bool(expected_mid and cli_misconception == expected_mid)
                false_negative = bool(expected_mid and cli_misconception != expected_mid)
                false_positive = bool(cli_misconception and cli_misconception != expected_mid)
                if true_positive:
                    overall["true_positive"] += 1
                    per_misconception[expected_mid]["true_positive"] += 1
                if false_negative:
                    overall["false_negative"] += 1
                    per_misconception[expected_mid]["false_negative"] += 1
                if false_positive:
                    overall["false_positive"] += 1
                    per_misconception[cli_misconception]["false_positive"] += 1
                if scenario.category == "ambiguous_or_candidate" and cli_misconception is None:
                    overall["ambiguous_correctly_uncertain"] += 1
                if scenario.category == "partial" and cli_misconception is None:
                    overall["partial_left_without_diagnosis"] += 1
                if scenario.category == "correct" and cli_misconception is None:
                    overall["correct_responses_not_diagnosed"] += 1

                expected_marks = _grade_expectation(
                    scenario.question_id, scenario.category,
                    next(item for item in _fixtures(scenario.question_id, scenario.category)
                         if item["method_id"] == scenario.method_id),
                )
                marking_agrees = actual_mark == expected_marks
                overall["marking_agreements" if marking_agrees else "marking_disagreements"] += 1
                if not marking_agrees:
                    method_key = "|".join((
                        scenario.question_id, scenario.category, scenario.method_id
                    ))
                    marking_disagreements_by_method[method_key] += 1
                    if len(marking_disagreement_examples[scenario.question_id]) < 3:
                        marking_disagreement_examples[scenario.question_id].append({
                            "scenario_id": scenario.scenario_id,
                            "category": scenario.category,
                            "method_id": scenario.method_id,
                            "working": list(scenario.learner_lines),
                            "expected_mark": expected_marks,
                            "actual_mark": actual_mark,
                        })
                objective = (
                    teaching_objectives.find_for(
                        cli_misconception, question_id=problem.problem_id
                    )
                    if cli_misconception else None
                )
                objective_id = objective.get("objective_id") if objective else None
                expected_objective = (
                    OBJECTIVE_BY_MISCONCEPTION.get(expected_mid)
                    if expected_mid else None
                )
                teaching_expected = expected_mid is not None
                teaching_selection_correct = (
                    objective_id == expected_objective
                    if teaching_expected else objective is None
                )
                if teaching_selection_correct:
                    overall["teaching_selection_correct"] += 1
                else:
                    overall["teaching_selection_errors"] += 1
                probe_response = None
                teaching_completed = False
                delivery_id = None
                content_version = None
                probe_correct = None

                store.load_learner(scenario.learner_id)
                session_id = f"session-{scenario.scenario_id}"
                store.start_session(scenario.learner_id, problem.skill_id, session_id)
                attempt_id = f"qg-2025-p1-q2-{index:04d}"
                evidence = {
                    "quality_gate": {
                        "scenario_id": scenario.scenario_id,
                        "seed": seed,
                        "category": scenario.category,
                        "method_id": scenario.method_id,
                        "independent_validation": validation_basis,
                        "expected_mark": expected_marks,
                        "actual_mark": actual_mark,
                        "expected_misconception_id": expected_mid,
                        "actual_misconception_id": cli_misconception,
                    },
                    "raw": {
                        "question_id": problem.problem_id,
                        "learner_lines": list(scenario.learner_lines),
                        "final_answer": scenario.response,
                        "line_count": len(scenario.learner_lines),
                    },
                }
                stored_attempt_id = store.save_attempt(
                    session_id=session_id,
                    learner_id=scenario.learner_id,
                    skill_id=problem.skill_id,
                    response=text,
                    diagnosis_rule_id=cli_diagnosis.rule_id,
                    misconception_id=cli_misconception,
                    hint_level=None,
                    error_type=cli_diagnosis.error_type.value,
                    evidence=evidence,
                    question_id=problem.problem_id,
                    provenance="synthetic",
                    attempt_id=attempt_id,
                )
                if stored_attempt_id != attempt_id:
                    raise AssertionError("synthetic attempt id was not preserved")

                delivered_context = None
                if objective is not None:
                    teaching_output = io.StringIO()
                    probe_response = _probe_response(objective, index + seed)
                    with contextlib.redirect_stdout(teaching_output):
                        outcome = teaching_objectives.teach(
                            objective,
                            probe_reader=lambda _prompt, answer=probe_response: answer,
                        )
                    teaching_completed = bool(outcome.get("completed"))
                    probe_correct = bool(outcome.get("probe_correct")) if outcome.get("probe_attempt") else None
                    content_version = store.interventions.content_version(objective)
                    # Use the same post-display evidence function as the CLI.
                    from .drill import record_teaching_objective_delivery
                    delivery_id = record_teaching_objective_delivery(
                        store, attempt_id, objective, outcome,
                        delivery_key=f"quality-gate-{scenario.scenario_id}",
                    )
                    if delivery_id:
                        row = store.conn.execute(
                            "SELECT context FROM intervention WHERE intervention_id=?",
                            (delivery_id,),
                        ).fetchone()
                        delivered_context = json.loads(row[0]) if row else None

                provenance = store.get_attempt_provenance(attempt_id)
                evidence_ok = provenance == "synthetic"
                if objective is not None:
                    evidence_ok = bool(
                        evidence_ok
                        and teaching_completed
                        and delivery_id
                        and delivered_context
                        and delivered_context.get("attempt_id") == attempt_id
                        and delivered_context.get("objective_id") == objective_id
                        and delivered_context.get("version") == content_version
                        and delivered_context.get("source_provenance") == "synthetic"
                    )
                overall["evidence_integrity_passes" if evidence_ok else "evidence_integrity_failures"] += 1
                if objective is not None:
                    overall["teachings_selected"] += 1
                    if teaching_completed and delivery_id:
                        overall["teachings_delivered_and_recorded"] += 1
                    else:
                        overall["teaching_delivery_failures"] += 1
                    if probe_correct:
                        overall["synthetic_probe_correct"] += 1
                    elif probe_correct is False:
                        overall["synthetic_probe_incorrect"] += 1

                diagnosis_correct = (
                    cli_misconception == expected_mid
                    if expected_mid else cli_misconception is None
                )
                engine_cli_agrees = action.diagnosis.misconception_id == cli_misconception
                if not engine_cli_agrees:
                    overall["engine_cli_diagnosis_disagreements"] += 1
                if not diagnosis_correct and len(diagnosis_failure_examples) < 12:
                    diagnosis_failure_examples.append({
                        "scenario_id": scenario.scenario_id,
                        "question_id": scenario.question_id,
                        "category": scenario.category,
                        "method_id": scenario.method_id,
                        "working": list(scenario.learner_lines),
                        "expected_misconception_id": expected_mid,
                        "actual_misconception_id": cli_misconception,
                        "diagnosis_rule_id": cli_diagnosis.rule_id,
                    })
                if not teaching_selection_correct and len(teaching_selection_failure_examples) < 12:
                    teaching_selection_failure_examples.append({
                        "scenario_id": scenario.scenario_id,
                        "question_id": scenario.question_id,
                        "expected_objective_id": expected_objective,
                        "actual_objective_id": objective_id,
                        "actual_misconception_id": cli_misconception,
                    })

                pass_reasons = []
                if not marking_agrees:
                    pass_reasons.append(
                        f"mark disagreement: expected {expected_marks}, got {actual_mark}"
                    )
                if not diagnosis_correct:
                    pass_reasons.append(
                        f"diagnosis mismatch: expected {expected_mid}, got {cli_misconception}"
                    )
                if not teaching_selection_correct:
                    pass_reasons.append(
                        f"teaching selection mismatch: expected {expected_objective}, got {objective_id}"
                    )
                if not evidence_ok:
                    pass_reasons.append("synthetic evidence or delivery record integrity failure")
                pass_fail_reason = "; ".join(pass_reasons) if pass_reasons else (
                    "expected mark/diagnosis/teaching/evidence behavior observed"
                )

                per_question[scenario.question_id]["attempts"] += 1
                per_question[scenario.question_id][scenario.category] += 1
                per_question[scenario.question_id]["marking_agreements" if marking_agrees else "marking_disagreements"] += 1
                if true_positive:
                    per_question[scenario.question_id]["true_positive"] += 1
                if false_negative:
                    per_question[scenario.question_id]["false_negative"] += 1
                if false_positive:
                    per_question[scenario.question_id]["false_positive"] += 1
                if scenario.category == "ambiguous_or_candidate" and cli_misconception is None:
                    per_question[scenario.question_id]["ambiguous_correctly_uncertain"] += 1

                if scenario.candidate_error:
                    candidate_key = (scenario.candidate_class, scenario.candidate_error)
                    candidate = candidate_records.setdefault(candidate_key, {
                        "classification": scenario.candidate_class,
                        "description": scenario.candidate_error,
                        "count": 0,
                        "examples": [],
                    })
                    candidate["count"] += 1
                    if len(candidate["examples"]) < 3:
                        candidate["examples"].append({
                            "scenario_id": scenario.scenario_id,
                            "question_id": scenario.question_id,
                            "working": list(scenario.learner_lines),
                            "expected_mark": expected_marks,
                            "actual_mark": actual_mark,
                            "actual_misconception_id": cli_misconception,
                            "diagnosis_rule_id": cli_diagnosis.rule_id,
                        })

                attempt_records.append({
                    "scenario_id": scenario.scenario_id,
                    "learner_id": scenario.learner_id,
                    "attempt_id": attempt_id,
                    "question_id": problem.problem_id,
                    "skill_id": problem.skill_id,
                    "provenance": provenance,
                    "category": scenario.category,
                    "method_id": scenario.method_id,
                    "working": list(scenario.learner_lines),
                    "expected_answer": problem.expected_answer,
                    "answer_match_kind": answer_result.kind.value,
                    "expected_mark": expected_marks,
                    "actual_mark": actual_mark,
                    "marking_agrees": marking_agrees,
                    "grade_status": grade_status,
                    "expected_misconception_id": expected_mid,
                    "actual_misconception_id": cli_misconception,
                    "engine_misconception_id": action.diagnosis.misconception_id,
                    "engine_cli_diagnosis_agrees": engine_cli_agrees,
                    "diagnosis_rule_id": cli_diagnosis.rule_id,
                    "step_fallback_misconception_id": step_fallback,
                    "diagnosis_correct": diagnosis_correct,
                    "visible_work_supports_expected_diagnosis": bool(
                        expected_mid and independent_ok
                    ),
                    "candidate_error": scenario.candidate_error,
                    "candidate_class": scenario.candidate_class,
                    "teaching_selected": objective_id,
                    "teaching_expected": expected_objective,
                    "teaching_selection_correct": teaching_selection_correct,
                    "teaching_delivered": teaching_completed and bool(delivery_id),
                    "teaching_content_version": content_version,
                    "delivery_id": delivery_id,
                    "synthetic_probe_response": probe_response,
                    "synthetic_probe_correct": probe_correct,
                    "follow_up_assessment_kind": (
                        "synthetic_teaching_probe" if probe_response is not None else None
                    ),
                    "evidence_integrity_ok": evidence_ok,
                    "fixture_validation": validation_basis,
                    "pass_fail_reason": pass_fail_reason,
                })

            stored_count = store.conn.execute("SELECT COUNT(*) FROM attempt").fetchone()[0]
            provenance_counts = Counter(
                provenance_from_evidence_json(row[0])
                for row in store.conn.execute("SELECT evidence_json FROM attempt")
            )
            if stored_count != 1000 or provenance_counts != Counter({"synthetic": 1000}):
                raise AssertionError(
                    f"temporary store integrity mismatch: {stored_count} attempts, {provenance_counts}"
                )
            temporary_store_audit = {
                "attempt_count": stored_count,
                "provenance_counts": dict(provenance_counts),
                "temporary_database_path": True,
                "database_mode": "in-memory SQLite",
            }
        finally:
            store.close()

    diagnostic_predictions = overall["true_positive"] + overall["false_positive"]
    known_total = sum(expected_by_mid.values())
    per_mid_report = {}
    for mid in sorted(set(expected_by_mid) | set(per_misconception)):
        counts = per_misconception[mid]
        tp = counts["true_positive"]
        fp = counts["false_positive"]
        fn = counts["false_negative"]
        per_mid_report[mid] = {
            "true_positive": tp,
            "false_positive": fp,
            "false_negative": fn,
            "precision": tp / (tp + fp) if tp + fp else None,
            "recall": tp / (tp + fn) if tp + fn else None,
            "expected_positive_denominator": expected_by_mid[mid],
        }
    q_report = {}
    for question_id, counts in sorted(per_question.items()):
        expected_positive = sum(
            1 for scenario in scenarios
            if scenario.question_id == question_id and scenario.expected_misconception_id
        )
        tp, fp, fn = counts["true_positive"], counts["false_positive"], counts["false_negative"]
        q_report[question_id] = {
            **dict(counts),
            "diagnosis_precision": tp / (tp + fp) if tp + fp else None,
            "diagnosis_recall": tp / (tp + fn) if tp + fn else None,
            "expected_supported_diagnoses": expected_positive,
        }
    overall_report = {
        **dict(overall),
        "known_diagnosis_denominator": known_total,
        "diagnosis_prediction_denominator": diagnostic_predictions,
        "diagnosis_precision": (
            overall["true_positive"] / diagnostic_predictions
            if diagnostic_predictions else None
        ),
        "diagnosis_recall": (
            overall["true_positive"] / known_total if known_total else None
        ),
        "marking_denominator": len(scenarios),
        "marking_accuracy": overall["marking_agreements"] / len(scenarios),
        "marking_disagreement_rate": overall["marking_disagreements"] / len(scenarios),
    }
    teaching_by_objective = defaultdict(Counter)
    for attempt in attempt_records:
        objective_id = attempt["teaching_selected"]
        if not objective_id:
            continue
        teaching_by_objective[objective_id]["selected"] += 1
        if attempt["teaching_delivered"]:
            teaching_by_objective[objective_id]["delivered_and_recorded"] += 1
        if attempt["synthetic_probe_correct"] is True:
            teaching_by_objective[objective_id]["synthetic_probe_correct"] += 1
        elif attempt["synthetic_probe_correct"] is False:
            teaching_by_objective[objective_id]["synthetic_probe_incorrect"] += 1
    result = {
        "suite": "MethodMarker Brain Quality Gate S1 — 2025 P1 Q2",
        "seed": seed,
        "scenario_count": len(scenarios),
        "category_distribution": dict(sorted(category_counts.items())),
        "scenario_math_validations": len(mathematical_checks),
        "all_scenario_fixtures_independently_validated": True,
        "diagnostic_quality": overall_report,
        "diagnostic_by_misconception": per_mid_report,
        "results_by_subquestion": q_report,
        "teaching_by_objective": {
            key: dict(value) for key, value in sorted(teaching_by_objective.items())
        },
        "candidate_errors": list(candidate_records.values()),
        "marking_disagreement_examples": dict(marking_disagreement_examples),
        "marking_disagreements_by_method": dict(marking_disagreements_by_method),
        "diagnosis_failure_examples": diagnosis_failure_examples,
        "teaching_selection_failure_examples": teaching_selection_failure_examples,
        "attempt_records": attempt_records,
        "temporary_store_audit": temporary_store_audit,
        "database_scope": "temporary isolated SQLite; synthetic provenance only",
        "claims_excluded": [
            "No real-learner improvement or teaching effectiveness claim.",
            "No population prevalence, correlation, or root-cause inference.",
            "Candidate errors are not promoted to diagnosis rules or teaching policy.",
        ],
    }
    if include_cli_smoke:
        result["cli_smoke"] = run_cli_smoke(seed)
    return result


def concise_report(result):
    """Return stable JSON-ready summary without the 1,000 individual rows."""
    return {
        key: value for key, value in result.items()
        if key != "attempt_records"
    }
