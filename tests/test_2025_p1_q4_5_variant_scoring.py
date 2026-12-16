from __future__ import annotations

import json
from fractions import Fraction
from pathlib import Path

from src.tutor import drill
from src.tutor.step_grader import grade_steps_inline

ROOT = Path(__file__).resolve().parents[1]
POOL_PATH = ROOT / "data/processed/tutor/variant_pools/2025_P1_Q4.5_pool.json"
TEMPLATE_PATH = ROOT / "data/processed/tutor/question_templates/template_2025_P1_Q4.json"
POOL_ID = "2025_P1_Q4.5_S7"


def _read(path: Path) -> dict:
    return json.loads(path.read_text(encoding="utf-8"))


def _text_fraction(value: Fraction) -> str:
    return str(value.numerator) if value.denominator == 1 else f"{value.numerator}/{value.denominator}"


def _score(steps: list[dict], lines: list[str]) -> tuple[int, int]:
    result = grade_steps_inline(steps, lines)
    return result["awarded_marks"], result["total_marks"]


def test_q4_5_template_routes_to_the_exact_pool_and_never_supplies_an_answer_graph_for_assessment():
    template = _read(TEMPLATE_PATH)
    row = next(item for item in template["subquestions"] if item["n"] == "4.5")

    assert row["skill_id"] == "functions.log.sketch"
    assert row["expected_fn"] == "y = (1/3)^x"
    assert row["marks"] == 3
    assert row["ranges"] == {}
    assert row["variant_pool_file"] == "data/processed/tutor/variant_pools/2025_P1_Q4.5_pool.json"
    assert row["variant_pool_id"] == POOL_ID
    assert row["steps"] == [
        "1 mark: decreasing exponential shape with horizontal asymptote y = 0.",
        "1 mark: y-intercept (0; 1).",
        "1 mark: one other point on y = (1/3)^x, excluding (0; 1).",
    ]
    assert "diagram_spec" not in row
    assert template["diagram_image"] == "data/processed/diagrams/pages/2025_P1_p05.png"
    assert template["diagram_image"] != "data/processed/tutor/question_diagrams/2025_P1_Q4_5_inverse.png"

    pool = _read(ROOT / row["variant_pool_file"])
    assert pool["pool_id"] == row["variant_pool_id"]
    assert pool["source"]["question_id"] == "2025_P1_Q4"
    assert pool["source"]["subquestion"] == "4.5"
    assert len(pool["variants"]) == 30


def test_drill_variant_adapter_builds_decimal_multidigit_and_nested_question_ids():
    source_cases = (
        ("2025_P1_Q4", "4.5", "drill_2025_P1_Q4.5_"),
        ("2025_P1_Q10", "10.1", "drill_2025_P1_Q10.1_"),
        ("2025_P1_Q2", "2.1.1", "drill_2025_P1_Q2.1.1_"),
    )
    for source_question_id, source_subquestion, expected_prefix in source_cases:
        analogue = {
            "problem": "source-backed test variant",
            "expected_answer": "answer",
            "step_scheme": [{
                "index": 1,
                "desc": "test mark",
                "marks": 1,
                "forms": ["answer"],
                "method_group": "A",
            }],
            "source_question_id": source_question_id,
            "source_subquestion": source_subquestion,
        }
        problem = drill._analogue_to_problem(analogue, "adapter_test", "functions.log.sketch")
        assert problem.problem_id.startswith(expected_prefix)


def test_all_30_pool_variants_score_a_valid_alternate_point_in_both_runtime_method_groups():
    pool = _read(POOL_PATH)
    assert len(pool["variants"]) == 30

    for variant in pool["variants"]:
        assert variant["problem"] == variant["variant_question"]
        runtime_problem = drill._analogue_to_problem(
            variant,
            "functions.log.sketch",
            "functions.log.sketch",
        )
        assert runtime_problem.prompt == variant["variant_question"]
        assert runtime_problem.expected_answer == variant["expected_answer"]
        assert runtime_problem.problem_id.startswith("drill_2025_P1_Q4.5_")

        denominator = variant["parameters"]["base_denominator"]
        ordinate = Fraction(1, denominator)
        wrong_ordinate = Fraction(2, denominator)
        alternate_point = f"other point (1;{_text_fraction(ordinate)})"
        wrong_point = f"other point (1;{_text_fraction(wrong_ordinate)})"
        shape_and_asymptote = "decreasing exponential; horizontal asymptote y=0"
        intercept = "y-intercept (0;1)"
        complete_work = [shape_and_asymptote, intercept, alternate_point]

        assert variant["parameters"]["additional_point"] != [1, ordinate.numerator / ordinate.denominator]
        assert _score(runtime_problem.step_scheme, complete_work) == (3, 3)

        for method_group in ("A", "B"):
            group = [step for step in runtime_problem.step_scheme if step["method_group"] == method_group]
            assert len(group) == 3
            assert sum(step["marks"] for step in group) == 3
            assert group[2]["match_mode"] == "point_on_curve"
            assert group[2]["forms"] == [variant["diagram_spec"]["curve"], "exclude=(0;1)"]
            assert _score(group, complete_work) == (3, 3)
            assert _score(group, ["decreasing exponential; asymptote y=0", intercept, alternate_point]) == (3, 3)
            assert _score(group, [shape_and_asymptote, intercept]) == (2, 3)
            assert _score(group, [shape_and_asymptote, intercept, wrong_point]) == (2, 3)
            assert _score(group, [shape_and_asymptote, intercept, "other point (0;1)"]) == (2, 3)
            assert _score(group, ["decreasing exponential", intercept, alternate_point]) == (2, 3)
            assert _score(group, ["horizontal asymptote y=0", intercept, alternate_point]) == (2, 3)

            wrong_intercept = [shape_and_asymptote, "y-intercept (0;2)", alternate_point]
            assert _score(group, wrong_intercept) == (2, 3)
