import json
from pathlib import Path

from scripts.gen_2024_p1_q3_pools import build_pools


ROOT = Path(__file__).resolve().parents[1]
POOL_PATH = ROOT / "data/processed/tutor/variant_pools/2024_P1_Q3.3_pool.json"


def _ordinal(value: int) -> str:
    if 10 <= value % 100 <= 13:
        suffix = "th"
    else:
        suffix = {1: "st", 2: "nd", 3: "rd"}.get(value % 10, "th")
    return f"{value}{suffix}"


def test_q3_3_generator_accepts_correct_ordinal_forms_for_each_official_route():
    variants = build_pools()["3.3"]
    assert len(variants) == 30
    for item in variants:
        number = item["parameters"]["target_circle_index"]
        expected_ordinal = f"The {_ordinal(number)} circle"
        for group in ("A", "B"):
            final_step = next(
                step for step in item["step_scheme"]
                if step["method_group"] == group and step["is_final"]
            )
            assert expected_ordinal in final_step["forms"]


def test_q3_3_active_pool_has_no_tab_corrupted_ordinal_forms():
    pool = json.loads(POOL_PATH.read_text(encoding="utf-8"))
    assert len(pool["variants"]) == 30
    for item in pool["variants"]:
        number = item["parameters"]["target_circle_index"]
        expected_ordinal = f"The {_ordinal(number)} circle"
        final_forms = [
            form
            for step in item["step_scheme"]
            if step["is_final"]
            for form in step["forms"]
        ]
        assert "n=" in " ".join(final_forms)
        assert final_forms.count(expected_ordinal) == 2
        assert all("\t" not in form for form in final_forms)
