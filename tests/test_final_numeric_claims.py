"""Contradictory final numerical claims must not inherit full method marks."""
from collections import defaultdict
from fractions import Fraction
from pathlib import Path
import json

import pytest

from src.tutor.step_grader import (
    _grade_group, _numeric_assignments, grade_steps, grade_steps_inline, load_steps,
)
from src.tutor import founder_preview
from src.tutor.question_loader import load_year_questions
from src.tutor.variant_assessment import _normalize_inline_scheme


@pytest.mark.parametrize("working,marks", [
    (["x=-2"], 0),
    (["x=-5 or x=2", "x=-2"], 0),
    (["x=-5 or x=2", "-2"], 0),
    (["x=-5 or x=2 or x=-2"], 0),
    (["x=-5", "x=2"], 2),
    (["x=-2", "x=-5 or x=2"], 2),
    (["x=-5 or x=2"], 2),
    (["x=-5"], 1),
])
def test_2025_p1_q111_contradiction_and_corrections(working, marks):
    result = grade_steps("2025_P1_Q1.1.1", working)
    assert result["awarded_marks"] == marks
    assert result["total_marks"] == 2


def _check_groups(steps):
    groups = defaultdict(list)
    for step in steps:
        groups[step.get("method_group", "A")].append(step)
    checked = 0
    for group in groups.values():
        numeric = defaultdict(set)
        for step in group:
            if not step.get("is_final") or step.get("match_mode", "exact") not in {"exact", "keyword"}:
                continue
            forms = [_numeric_assignments(f) for f in step.get("forms", [])]
            if not forms or any(f is None for f in forms):
                continue
            for form in forms:
                for label, values in form.items():
                    numeric[label].update(values)
        if not numeric or not all(s.get("forms") for s in group):
            continue
        # Use the existing rubric's own forms for structural behavioural
        # verification; this does not independently certify their mathematics.
        correct = [s["forms"][0] for s in group]
        total = sum(s["marks"] for s in group)
        achieved, _, _ = _grade_group(group, correct)
        if achieved != total:
            continue  # incompatible/different alternative route, not a positive fixture
        for label, values in numeric.items():
            wrong = Fraction(123456789)
            while wrong in values:
                wrong += 1
            bad = correct + [f"{label}={wrong}" if label else str(wrong)]
            awarded, _, _ = _grade_group(group, bad)
            assert awarded < total, (group, bad)
            checked += 1
    return checked


@pytest.mark.parametrize("year,paper", [(2024,"P1"),(2024,"P2"),(2025,"P1"),(2025,"P2")])
def test_all_four_paper_numeric_rubrics(year, paper):
    # The year/paper-specific loader retains the native rubric authority.
    by_question = load_steps(question_id=f"{year}_{paper}_Q1")
    count = sum(_check_groups(steps) for qid, steps in by_question.items()
                if qid.startswith(f"{year}_{paper}_Q"))
    assert count > 0
    print(f"{year} {paper}: {count} contradictory final-claim checks")


@pytest.mark.parametrize("year,paper", [(2024,"P1"),(2025,"P1")])
def test_authorized_variant_numeric_rubrics(year,paper):
    checked = pools = variants = 0
    for anchor in load_year_questions(year,paper=paper):
        _, selected = founder_preview.selected_variants(anchor)
        pools += bool(selected)
        for item in selected:
            variants += 1
            scheme = _normalize_inline_scheme(item.get("step_scheme"))
            if scheme:
                checked += _check_groups(scheme)
    assert pools > 0 and variants > 0 and checked > 0
    print(f"{year} {paper}: {pools} available pools, {variants} items, {checked} contradictory final-claim checks")


@pytest.mark.parametrize("year,paper", [(2024,"P2"),(2025,"P2")])
def test_staged_paper2_variant_rubrics_offline_only(year,paper):
    # Reading candidate rubrics in research is not runtime authorization.
    checked = pools = variants = 0
    root = Path(__file__).resolve().parents[1]/"data/processed/tutor/variant_pools"
    for path in sorted(root.glob(f"{year}_{paper}_Q*_pool.json")):
        payload = json.loads(path.read_text(encoding="utf-8"))
        pools += 1
        for item in payload.get("variants", []):
            variants += 1
            scheme = _normalize_inline_scheme(item.get("step_scheme"))
            if scheme:
                checked += _check_groups(scheme)
    assert pools > 0 and variants > 0
    # 2025 P2 staged pools presently contain symbolic/geometry routines,
    # not applicable standalone scalar final criteria.
    if year==2024:
        assert checked > 0
    print(f"{year} {paper}: {pools} staged pools, {variants} items, {checked} contradictory final-claim checks (not authorized)")


def test_variant_separate_and_combined_roots_and_extra_wrong_root():
    anchor = founder_preview.historical_anchor("2025_P1_Q1.1.1")
    _, items = founder_preview.selected_variants(anchor)
    v = items[0]
    scheme = _normalize_inline_scheme(v["step_scheme"])
    roots = [step["forms"][0] for step in scheme]
    assert grade_steps_inline(scheme, roots)["awarded_marks"] == 2
    assert grade_steps_inline(scheme, [" or ".join(roots)])["awarded_marks"] == 2
    assert grade_steps_inline(scheme, [" or ".join(roots), "x=123456789"])["awarded_marks"] < 2
