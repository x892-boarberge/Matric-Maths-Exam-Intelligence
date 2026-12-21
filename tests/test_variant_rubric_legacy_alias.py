"""Legacy rubric field alias must be read without altering authorized bytes."""
from copy import deepcopy
import json
from pathlib import Path
from types import SimpleNamespace

import pytest

from src.tutor.variant_assessment import assess_variant, _normalize_inline_scheme

ROOT = Path(__file__).resolve().parents[1]
POOL = ROOT / "data/processed/tutor/variant_pools/2021_P2_Q3.1.1_pool.json"


def test_actual_legacy_rubrics_preserve_marks_and_criteria():
    raw = POOL.read_bytes()
    payload = json.loads(raw)
    variants = payload["variants"] if isinstance(payload, dict) else payload
    assert len(variants) == 10
    for variant in variants:
        snapshot = deepcopy(variant)
        problem = SimpleNamespace(problem_id="2021_P2_Q3.1.1", skill_id=variant["skill_id"])
        steps = variant["step_scheme"]
        lines = [step["forms"][0] for step in steps]
        result = assess_variant(problem, variant, lines)
        assert result.method_complete, (variant["variant_id"], result)
        assert result.marking["awarded_marks"] == result.marking["total_marks"] == sum(s["marks"] for s in steps)
        assert [s["desc"] for s in result.marking["steps"]] == [s["description"] for s in steps]
        unsupported = assess_variant(problem, variant, ["I don't know yet"])
        assert not unsupported.method_complete
        assert unsupported.diagnosis.misconception_id is None
        assert variant == snapshot
    assert POOL.read_bytes() == raw


@pytest.mark.parametrize("changes", [
    {"description": None},
    {"description": ""},
    {"description": "Different", "desc": "Original"},
])
def test_conflicting_or_missing_criterion_never_normalized(changes):
    step = {"index": 1, "marks": 1, "forms": ["1"], "is_final": True, **changes}
    with pytest.raises(ValueError, match="malformed"):
        _normalize_inline_scheme([step])


def test_canonical_and_identical_alias_are_lossless():
    step = {"index": 1, "desc": "Criterion", "marks": 1, "forms": ["1"], "is_final": True}
    assert _normalize_inline_scheme([step]) == [step]
    assert _normalize_inline_scheme([{**step, "description": "Criterion"}])[0]["desc"] == "Criterion"


def test_missing_required_mark_allocation_rejected():
    with pytest.raises(ValueError, match="malformed"):
        _normalize_inline_scheme([{"index": 1, "forms": ["1"], "is_final": True, "description": "Criterion"}])
