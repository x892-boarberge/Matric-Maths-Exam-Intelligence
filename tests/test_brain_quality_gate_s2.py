"""Regression tests for targeted 2025 P1 Q2 diagnosis and memo marking fixes."""
from __future__ import annotations

import builtins
import contextlib
import csv
import io
import json
import random
from fractions import Fraction

import pytest

from src.tutor.learner_store import open_store
from src.tutor.question_loader import load_year_questions
from src.tutor.tutor_engine import TutorEngine
from src.tutor.brain_quality_gate_2025_p1_q2 import (
    MISCONCEPTION_BY_QID,
    QUESTION_IDS,
    _fixtures,
)
from src.tutor.diagnosis import diagnose
from src.tutor.step_grader import grade_steps


QUESTION_ID = "2025_P1_Q2.1.3"
SKILL_ID = "sequences.gp.sum_infinity"


@pytest.mark.parametrize("formula", [
    "S_n=8(1-(-1/2)^n)/(1-(-1/2))",
    "S_n = a(1-r^n)/(1-r)",
    "S_n=12(((2/5)^n)-1)/((2/5)-1)",
    "Sₙ = 15(1-(-3/7)ⁿ)/(1-(-3/7))",
    r"S_{n}=\frac{9(1-(2/5)^{n})}{1-(2/5)}",
])
def test_explicit_finite_geometric_sum_is_recognized_after_substitution(formula):
    result = diagnose(
        SKILL_ID,
        "not the infinite sum",
        "16/3",
        question_id=QUESTION_ID,
        learner_lines=["The question asks for the sum to infinity.", formula],
    )
    assert result.misconception_id == "M_SEQ_INFINITY"
    assert result.rule_id == "D_2025_P1_Q2_M_SEQ_INFINITY"


def test_infinite_sum_diagnosis_has_negative_controls():
    correct = diagnose(
        SKILL_ID, "16/3", "16/3", question_id=QUESTION_ID,
        learner_lines=["S_inf=8/(1-(-1/2))", "S_inf=16/3"],
    )
    assert correct.error_type.value == "none"
    assert correct.misconception_id is None

    intermediate_finite_sum = diagnose(
        SKILL_ID, "19", "20", question_id=QUESTION_ID,
        learner_lines=[
            "S_5=12(1-(2/5)^5)/(1-2/5)",
            "S_inf=12/(1-2/5)",
        ],
    )
    assert intermediate_finite_sum.misconception_id is None

    finite_formula_with_limit = diagnose(
        SKILL_ID, "19", "20", question_id=QUESTION_ID,
        learner_lines=[
            "S_n=12(1-(2/5)^n)/(1-2/5)",
            "lim_(n->infinity) S_n=20",
        ],
    )
    assert finite_formula_with_limit.misconception_id is None
    assert finite_formula_with_limit.error_type.value == "unknown"

    tex_limit = diagnose(
        SKILL_ID, "19", "20", question_id=QUESTION_ID,
        learner_lines=[
            r"S_n=12(1-(2/5)^n)/(1-2/5)",
            r"\lim_{n\to\infty} S_n=20",
        ],
    )
    assert tex_limit.misconception_id is None
    assert tex_limit.error_type.value == "unknown"

    unrelated_power = diagnose(
        SKILL_ID, "19", "20", question_id=QUESTION_ID,
        learner_lines=["S_n=8r^n", "I do not know the sum"],
    )
    assert unrelated_power.misconception_id is None

    answer_only = diagnose(
        SKILL_ID, "10", "16/3", question_id=QUESTION_ID,
        learner_lines=["10"],
    )
    assert answer_only.error_type.value == "unknown"


def test_deterministic_parameterized_diagnosis_holdout():
    """Changed values and algebraic forms test the pattern, not seed strings."""
    rng = random.Random(20251129)
    ratios = (Fraction(1, 3), Fraction(2, 5), Fraction(3, 7), Fraction(4, 9))
    positive = 0
    negative = 0
    for index in range(24):
        first = rng.randrange(5, 30)
        ratio = ratios[index % len(ratios)]
        p, q = ratio.numerator, ratio.denominator
        exact_sum = Fraction(first, 1) / (1 - ratio)
        if index % 3 == 0:
            formula = f"S_n={first}(1-({p}/{q})^n)/(1-({p}/{q}))"
        elif index % 3 == 1:
            formula = f"S_n={first}((({p}/{q})^n)-1)/(({p}/{q})-1)"
        else:
            formula = "S_n=a(1-r**n)/(1-r)"
        wrong_answer = str(exact_sum + 1)
        detected = diagnose(
            SKILL_ID, wrong_answer, str(exact_sum), question_id=QUESTION_ID,
            learner_lines=[f"a={first}; r={p}/{q}", formula],
        )
        assert detected.misconception_id == "M_SEQ_INFINITY"
        positive += 1

        limit_control = diagnose(
            SKILL_ID, wrong_answer, str(exact_sum), question_id=QUESTION_ID,
            learner_lines=[formula, f"lim_(n->infinity) S_n={exact_sum}"],
        )
        assert limit_control.misconception_id is None
        assert limit_control.error_type.value == "unknown"
        negative += 1

    assert (positive, negative) == (24, 24)


@pytest.mark.parametrize("question_id", QUESTION_IDS)
def test_all_original_seed_marking_fixtures_follow_their_declared_memo_marks(question_id):
    categories = ["correct", "partial", "ambiguous_or_candidate"]
    if question_id in MISCONCEPTION_BY_QID:
        categories.append("known_misconception")
    for category in categories:
        for fixture in _fixtures(question_id, category):
            result = grade_steps(question_id, list(fixture["lines"]))
            assert result["awarded_marks"] == fixture["marks"], (
                question_id, category, fixture["method_id"],
                fixture["marks"], result["awarded_marks"],
            )


def test_alternative_method_groups_do_not_double_count():
    result = grade_steps(
        "2025_P1_Q2.1.2",
        [
            "a=8; r=-1/2",
            "T25=8(-1/2)^24",
            "T25=2^3*2^-24",
            "T25=2^-21",
        ],
    )
    assert result["total_marks"] == 3
    assert result["awarded_marks"] == 3


def test_correct_intermediate_work_does_not_overcredit_wrong_final_answer():
    result = grade_steps(
        "2025_P1_Q2.2.1",
        ["T14-T6=(4(14)-1)-(4(6)-1)", "T14-T6=55-23", "T14-T6=31"],
    )
    assert result["awarded_marks"] == 1
    assert result["awarded_marks"] < result["total_marks"]

    answer_only = grade_steps("2025_P1_Q2.2.1", ["T14-T6=32"])
    assert answer_only["awarded_marks"] == 1
    assert answer_only["total_marks"] == 2

    wrong_cross_product = grade_steps(
        "2025_P1_Q2.1.1",
        ["(t-2)/(t+10)=(t+4)/(t-2)", "(t-2)^2=(t+10)(t+5)", "t=0"],
    )
    assert wrong_cross_product["awarded_marks"] == 1
    assert wrong_cross_product["awarded_marks"] < wrong_cross_product["total_marks"]


def test_official_k_index_term_difference_route_is_accepted():
    result = grade_steps(
        "2025_P1_Q2.2.1",
        [
            "T14-T6=(4(k+13)-1)-(4(k+5)-1)",
            "T14-T6=4k+51-(4k+19)",
            "T14-T6=32",
        ],
    )
    assert result["awarded_marks"] == 2
    assert result["total_marks"] == 2


def test_official_difference_of_sums_route_is_accepted_without_double_counting():
    result = grade_steps(
        "2025_P1_Q2.2.2",
        [
            "S117=117/2[2(3)+116(4)]=27495",
            "S_(k-1)=27495-26675=820",
            "820=(k-1)/2[2(3)+4(k-2)]",
            "2k^2-3k-819=0",
            "k=21",
            # Include correct endpoint-method evidence too: OR methods must
            # still contribute only the maximum single method group.
            "n=118-k",
            "a=4k-1; l=467",
            "26675=(118-k)/2[(4k-1)+467]",
        ],
    )
    assert result["awarded_marks"] == 5
    assert result["total_marks"] == 5


def test_deterministic_independent_arithmetic_marking_holdout(tmp_path):
    """Generated AP values and both equivalent methods, outside paper values."""
    rng = random.Random(9912025)
    path = tmp_path / "holdout_marks.csv"
    fields = [
        "question_id", "method_group", "step_index", "step_description",
        "marks", "memo_line", "acceptable_forms", "skill_id", "method_tag",
        "is_final", "match_mode",
    ]
    cases = []
    with path.open("w", newline="", encoding="utf-8") as handle:
        writer = csv.DictWriter(handle, fieldnames=fields)
        writer.writeheader()
        for index in range(24):
            question_id = f"S2_HOLDOUT_AP_{index:02d}"
            first_index = rng.randrange(2, 11)
            gap = rng.randrange(3, 13)
            last_index = first_index + gap
            difference = rng.randrange(2, 10)
            intercept = rng.randrange(-8, 9)
            first_term = difference * first_index + intercept
            last_term = difference * last_index + intercept
            answer = difference * gap
            assert last_term - first_term == answer
            prefix = f"T{last_index}-T{first_index}"
            gap_form = f"{prefix}={difference}x{gap}"
            substitution = (
                f"{prefix}=({difference}*{last_index}+{intercept})"
                f"-({difference}*{first_index}+{intercept})"
            )
            writer.writerow({
                "question_id": question_id, "method_group": "A", "step_index": 1,
                "step_description": "Use the common difference and index gap",
                "marks": 1, "memo_line": gap_form,
                "acceptable_forms": f"{gap_form}|{prefix}={difference}*{gap}",
                "skill_id": "sequences.ap.difference", "method_tag": "arith",
                "is_final": "false", "match_mode": "exact",
            })
            writer.writerow({
                "question_id": question_id, "method_group": "A", "step_index": 2,
                "step_description": "State the difference", "marks": 1,
                "memo_line": f"{prefix}={answer}",
                "acceptable_forms": f"{prefix}={answer}|{answer}",
                "skill_id": "sequences.ap.difference", "method_tag": "arith",
                "is_final": "true", "match_mode": "exact",
            })
            writer.writerow({
                "question_id": question_id, "method_group": "B", "step_index": 1,
                "step_description": "Substitute the two terms",
                "marks": 1, "memo_line": substitution,
                "acceptable_forms": substitution,
                "skill_id": "sequences.ap.difference", "method_tag": "arith",
                "is_final": "false", "match_mode": "exact",
            })
            writer.writerow({
                "question_id": question_id, "method_group": "B", "step_index": 2,
                "step_description": "State the difference", "marks": 1,
                "memo_line": f"{prefix}={answer}",
                "acceptable_forms": f"{prefix}={answer}|{answer}",
                "skill_id": "sequences.ap.difference", "method_tag": "arith",
                "is_final": "true", "match_mode": "exact",
            })
            cases.append((question_id, gap_form, substitution, prefix, answer))

    correctly_marked = 0
    for question_id, gap_form, substitution, prefix, answer in cases:
        for method_line in (gap_form, substitution):
            result = grade_steps(
                question_id, [method_line, f"{prefix}={answer}"], csv_path=path
            )
            assert result["total_marks"] == 2
            assert result["awarded_marks"] == 2
            correctly_marked += 1
        incorrect = grade_steps(
            question_id, [gap_form, f"{prefix}={answer + 1}"], csv_path=path
        )
        assert incorrect["awarded_marks"] == 1
        assert incorrect["awarded_marks"] < incorrect["total_marks"]

    assert correctly_marked == 48


def test_actual_cli_delivers_and_records_the_2025_infinite_sum_teaching(
    tmp_path, monkeypatch,
):
    from scripts import cli_tutor

    problem = next(
        item for item in load_year_questions(2025, paper="P1")
        if item.problem_id == QUESTION_ID
    )
    from src.tutor.schema_migrations import apply_schema_migrations
    store = open_store(tmp_path / "synthetic-q213.sqlite")
    apply_schema_migrations(store.db_path)
    learner_id = "Learner-S2-CLI-0001"
    session_id = "session-s2-cli-q213"
    store.load_learner(learner_id)
    store.start_session(learner_id, problem.skill_id, session_id=session_id)
    inputs = iter((
        "a=8; r=-1/2",
        "S_n=8(1-(-1/2)^n)/(1-(-1/2))",
        "I used the finite sum formula for this infinite series",
        "done",
        "No. r=2, so |r| is not less than 1.",
        "S_inf=8/(1-(-1/2))",
        "S_inf=16/3",
        "done",
        "3",
    ))
    monkeypatch.setattr(builtins, "input", lambda _prompt="": next(inputs))
    monkeypatch.setattr(cli_tutor, "_PLAN_RUNNER_OK", False)
    monkeypatch.setattr(cli_tutor, "_load_variant_pool_for_problem", lambda *_args, **_kwargs: [])
    output = io.StringIO()
    try:
        with contextlib.redirect_stdout(output):
            cli_tutor._run_single_anchor(
                TutorEngine(use_llm_phraser=False),
                store,
                learner_id,
                session_id,
                problem,
                logger=None,
                skip_diagram=True,
                skip_dependencies=True,
                source_provenance="synthetic",
            )
        attempts = store.conn.execute(
            "SELECT attempt_id, question_id, misconception_id, response, error_type FROM attempt "
            "WHERE learner_id=? ORDER BY timestamp, rowid",
            (learner_id,),
        ).fetchall()
        first = attempts[0]
        assert first[1] == QUESTION_ID
        assert first[2] == "M_SEQ_INFINITY"
        assert store.get_attempt_provenance(first[0]) == "synthetic"
        assert len(attempts) == 2, "the scripted CLI flow must complete the original-question retry"
        retry = attempts[1]
        assert retry[1] == QUESTION_ID
        assert retry[2] is None
        assert retry[3].splitlines() == [
            "S_inf=8/(1-(-1/2))",
            "S_inf=16/3",
        ]
        assert retry[4] == "none"
        assert store.get_attempt_provenance(retry[0]) == "synthetic"

        contexts = [
            json.loads(row[0])
            for row in store.conn.execute(
                "SELECT context FROM intervention WHERE learner_id=?",
                (learner_id,),
            ).fetchall()
        ]
        objective_context = next(
            context for context in contexts
            if context.get("objective_id") == "TO_2025_P1_Q2_213_INFINITY_V1"
        )
        assert objective_context["attempt_id"] == first[0]
        assert objective_context["version"].startswith("sha256:")
        assert objective_context["source_provenance"] == "synthetic"
        assert objective_context["post_teaching_assessment"] == {
            "kind": "teaching_objective_probe",
            "available": True,
            "correct": True,
        }
        displayed = output.getvalue()
        assert "finite-sum formula includes a last term and an exponent n" in displayed
        assert "Now go back and try your original question again." in displayed
    finally:
        store.close()
