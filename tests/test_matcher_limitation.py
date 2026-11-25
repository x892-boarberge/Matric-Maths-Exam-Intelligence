"""Known limitations of the graceful matcher."""
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from src.tutor.answer_matcher import compare, Match


def test_suffix_value_limitation_with_inequality():
    result = compare("8", "y <= 8")
    assert result == Match.NO_MATCH
