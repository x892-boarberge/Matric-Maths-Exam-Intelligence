from __future__ import annotations

import json
import re
from collections import defaultdict
from pathlib import Path

from src.tutor.template_jitter import jitter_template

ROOT = Path(__file__).resolve().parents[1]
TEMPLATE_PATH = ROOT / "data/processed/tutor/question_templates/template_2025_P1_Q1.json"
PLAYBOOK_PATH = ROOT / "data/processed/tutor/playbooks/2025_P1_Q1.json"
OBJECTIVES_DIR = ROOT / "data/processed/tutor/teaching_objectives"
POOLS_DIR = ROOT / "data/processed/tutor/variant_pools"

EXPECTED_MARKS = {
    "1.1.1": 2,
    "1.1.2": 4,
    "1.1.3": 4,
    "1.1.4": 4,
    "1.1.5": 5,
    "1.2": 6,
}
EXPECTED_SKILLS = {
    "1.1.1": "algebra.quadratic.solve",
    "1.1.2": "algebra.quadratic.solve",
    "1.1.3": "algebra.quadratic.inequality",
    "1.1.4": "algebra.exponential.solve",
    "1.1.5": "algebra.surd.solve",
    "1.2": "algebra.simultaneous.solve",
}


def _json(path: Path) -> dict:
    return json.loads(path.read_text(encoding="utf-8"))


def _question_id(subquestion: str) -> str:
    return "2025_P1_Q1." + subquestion.split(".", 1)[1]


def test_q1_template_covers_independent_official_subquestions_and_canonical_skills() -> None:
    template = _json(TEMPLATE_PATH)
    playbook = _json(PLAYBOOK_PATH)
    rows = {row["n"]: row for row in template["subquestions"]}

    assert set(rows) == set(EXPECTED_MARKS)
    assert sum(row["marks"] for row in rows.values()) == 25
    assert {subquestion: rows[subquestion]["marks"] for subquestion in rows} == EXPECTED_MARKS

    objective_ids = {
        objective["objective_id"]
        for path in OBJECTIVES_DIR.glob("TO_2025_P1_Q1_*.json")
        for objective in [_json(path)]
    }
    objectives_by_question: dict[str, set[str]] = defaultdict(set)
    for path in OBJECTIVES_DIR.glob("TO_2025_P1_Q1_*.json"):
        objective = _json(path)
        objectives_by_question[objective["question_id"]].add(objective["objective_id"])

    for subquestion, row in rows.items():
        question_id = _question_id(subquestion)
        assert row["skill_id"] == EXPECTED_SKILLS[subquestion]
        assert row["skill_id"] == playbook["subquestions"][subquestion]["skill_id"]
        assert not row.get("given_from")
        assert not row.get("requires_skills")
        assert set(playbook["subquestions"][subquestion]["teaching_objective_ids"]) == objectives_by_question[question_id]
        assert set(playbook["subquestions"][subquestion]["teaching_objective_ids"]) <= objective_ids

        pool_path = POOLS_DIR / f"2025_P1_Q{subquestion}_pool.json"
        pool = _json(pool_path)
        assert pool["source"]["year"] == 2025
        assert pool["source"]["paper"] == "P1"
        assert pool["source"]["question_id"] == "2025_P1_Q1"

        assert all(variant["source_subquestion"] == subquestion for variant in pool["variants"])
        assert {variant["skill_id"] for variant in pool["variants"]} == {row["skill_id"]}
        if row.get("variant_pool_file"):
            assert ROOT / row["variant_pool_file"] == pool_path
            assert row["variant_pool_id"] == pool["pool_id"]
        for variant in pool["variants"]:
            method_totals: dict[str, int] = defaultdict(int)
            for step in variant["step_scheme"]:
                method_totals[step["method_group"]] += step["marks"]
            assert method_totals
            assert all(total == row["marks"] for total in method_totals.values())


def test_q1_114_and_115_use_exact_anchors_and_existing_verified_pool_parameterizations() -> None:
    template = _json(TEMPLATE_PATH)
    rows = {row["n"]: row for row in template["subquestions"]}
    expected = {
        "1.1.4": ("Solve for x: 2(2^(2x)) - 9(2^x) + 4 = 0", "x = -1 or x = 2", 4),
        "1.1.5": ("Solve for x: sqrt(1/sqrt(x) + 2) = 1/sqrt(x)", "x = 1/4", 5),
    }

    for subquestion, (prompt, answer, marks) in expected.items():
        row = rows[subquestion]
        assert row["prompt_template"] == prompt
        assert row["ranges"] == {}  # Preserve the official anchor; variants already live in the pool.
        assert row["expected_fn"] == answer
        assert row["marks"] == marks

        pool_path = ROOT / row["variant_pool_file"]
        pool = _json(pool_path)
        assert pool["pool_id"] == row["variant_pool_id"]

        assert len(pool["variants"]) == 30
        assert all(variant["source_question_id"] == "2025_P1_Q1" for variant in pool["variants"])
        assert {variant["skill_id"] for variant in pool["variants"]} == {row["skill_id"]}

        method_totals: dict[str, int] = defaultdict(int)
        for variant in pool["variants"]:
            per_variant: dict[str, int] = defaultdict(int)
            for step in variant["step_scheme"]:
                per_variant[step["method_group"]] += step["marks"]
            assert per_variant
            assert all(total == marks for total in per_variant.values())
            for method, total in per_variant.items():
                method_totals[method] = total

        filled = jitter_template(
            {"source": template["source"], "stem": template["stem"], "subquestions": [row]},
            seed=20251205,
        )
        generated = filled["subquestions"][0]
        assert generated["n"] == subquestion
        assert generated["prompt"] == prompt
        assert generated["expected"] == answer
        assert generated["marks"] == marks
        assert filled["total_marks"] == marks


def test_full_q1_template_renders_six_canonical_subquestions_without_placeholders() -> None:
    template = _json(TEMPLATE_PATH)
    filled = jitter_template(template, seed=20251205)
    expected_subquestions = {"1.1.1", "1.1.2", "1.1.3", "1.1.4", "1.1.5", "1.2"}
    parts = {part["n"]: part for part in filled["subquestions"]}

    assert filled["stem"] == "Question 1:"
    assert set(parts) == expected_subquestions
    assert len(filled["subquestions"]) == 6
    assert filled["total_marks"] == 25

    source = template["source"]
    qnum = str(source["qnum"])
    rendered_ids = set()
    for subquestion, part in parts.items():
        assert subquestion == qnum or subquestion.startswith(qnum + ".")
        rendered_ids.add(
            f"{source['year']}_{source['paper']}_Q{qnum}{subquestion[len(qnum):]}"
        )
        assert part["skill_id"] == EXPECTED_SKILLS[subquestion]
        assert part["marks"] == EXPECTED_MARKS[subquestion]
        assert part["prompt"]
        assert part["expected"]
        rendered_text = [part["prompt"], part["expected"], *part["steps"]]
        assert all(not re.search(r"\{[^{}]+\}", value) for value in rendered_text)

    assert rendered_ids == {
        "2025_P1_Q1.1.1",
        "2025_P1_Q1.1.2",
        "2025_P1_Q1.1.3",
        "2025_P1_Q1.1.4",
        "2025_P1_Q1.1.5",
        "2025_P1_Q1.2",
    }
    assert parts["1.1.1"]["prompt"].startswith("Solve for x:")
    assert parts["1.1.2"]["prompt"] == "Solve for x: 5x^2 + 2 = -9x (correct to TWO decimal places)"
    assert parts["1.1.3"]["prompt"] == "Solve for x: 8x^2 > 2x"
    assert parts["1.2"]["prompt"].startswith("Calculate the values of x and y if:")
