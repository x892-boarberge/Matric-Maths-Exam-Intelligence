"""Runtime scoring contract for the source-verified 2025 P2 Q5.2.2 answer."""
from __future__ import annotations

import json
from pathlib import Path

from src.tutor.drill import _step_feedback
from src.tutor.math_grader import MatchKind, grade
from src.tutor.question_loader import subquestion_info
from src.tutor.step_grader import _line_matches, grade_steps, load_steps


ROOT = Path(__file__).resolve().parents[1]
QUESTION_ID = "2025_P2_Q5.2.2"
EXPECTED = "x in (180;360) degrees"
EXAM_SHA = "C2328B6C16333A0185DB91DA36A8CA9E36530E02A0F43844D4955B82C56B031A"
MEMO_SHA = "3EF079AF681B149DFFE25FB72393401F8370B3F0952B1AF3F4026920F01B6A4C"


def test_official_answer_forms_reach_runtime_two_mark_route():
    membership = chr(0x2208)
    degree = chr(0x00B0)
    official_forms = (
        "x in (180;360)",
        "180<x<360",
        f"x {membership} (180{degree};360{degree})",
        f"180{degree}<x<360{degree}",
    )

    memo_steps = load_steps()[QUESTION_ID]
    assert len(memo_steps) == 1
    assert memo_steps[0]["marks"] == 2
    assert memo_steps[0]["is_final"] is True
    assert memo_steps[0]["forms"] == ["x in (180;360)", "180<x<360"]

    for answer in official_forms:
        assert grade(answer, EXPECTED).kind is MatchKind.MATCH

        scored = grade_steps(QUESTION_ID, [answer])
        assert (scored["awarded_marks"], scored["total_marks"]) == (2, 2)
        assert scored["steps"][0]["match_status"] == "MATCHED"

        # This is the CLI's shared anchor dispatch path.
        cli_score = _step_feedback(QUESTION_ID, [answer])
        assert cli_score is not None
        assert (cli_score["awarded_marks"], cli_score["total_marks"]) == (2, 2)


def test_nearby_incorrect_domains_are_not_accepted_or_awarded_marks():
    degree = chr(0x00B0)
    membership = chr(0x2208)
    rejected_forms = (
        f"x {membership} [180{degree};360{degree}]",
        f"180{degree}<x<=360{degree}",
        f"180{degree}<=x<360{degree}",
        f"x {membership} (0{degree};180{degree})",
        "x > 180",
    )

    for answer in rejected_forms:
        assert grade(answer, EXPECTED).kind is not MatchKind.MATCH
        scored = grade_steps(QUESTION_ID, [answer])
        assert (scored["awarded_marks"], scored["total_marks"]) == (0, 2)


def test_contradictory_extra_interval_claim_does_not_earn_two_marks():
    answer = "x in (180;360) or x in (0;180)"
    assert grade(answer, EXPECTED).kind is not MatchKind.MATCH

    scored = grade_steps(QUESTION_ID, [answer])
    assert (scored["awarded_marks"], scored["total_marks"]) == (0, 2)

    cli_score = _step_feedback(QUESTION_ID, [answer])
    assert cli_score is not None
    assert (cli_score["awarded_marks"], cli_score["total_marks"]) == (0, 2)


def test_degree_normalization_is_not_applied_to_non_interval_exact_steps():
    assert not _line_matches("30\u00b0", ["30"], is_final=True, mode="exact")

    phase_mark = next(
        step for step in load_steps()["2015_P2_Q6.1"]
        if step["method_group"] == "A" and step["index"] == 3
    )
    assert phase_mark["forms"] == ["p=30"]
    assert _line_matches("p=30", phase_mark["forms"], mode="exact")
    assert not _line_matches("p=30\u00b0", phase_mark["forms"], mode="exact")


def test_runtime_identity_and_draft_pool_gate_are_unchanged():
    info = subquestion_info(QUESTION_ID)
    assert info is not None
    assert info["given_from"] == ["5.2.1"]
    assert info["expected_fn"].replace(" ", "").casefold() in {
        "xin(180;360)",
        "xin(180;360)degrees",
    }

    pool_path = ROOT / "data/processed/tutor/variant_pools/2025_P2_Q5.2.2_pool.json"
    pool = json.loads(pool_path.read_text(encoding="utf-8"))
    assert pool["source"]["exam_printed_page"] == 7
    assert pool["source"]["exam_sha256"] == EXAM_SHA
    assert pool["source"]["memo_printed_pages"] == [14]
    assert pool["source"]["memo_sha256"] == MEMO_SHA
    assert pool["activation_status"] == "draft_only_pending_independent_math_QA"
    assert pool["formal_mastery_eligible"] is False
    assert len(pool["variants"]) == 10
    assert all(v["assessment_use"] == "formative_practice_only_not_mastery"
               for v in pool["variants"])
