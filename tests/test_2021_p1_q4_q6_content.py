"""Source and arithmetic integrity checks for the November 2021 P1 Q4-Q6 draft."""

import json
from pathlib import Path


ROOT = Path(__file__).resolve().parents[1]
TUTOR = ROOT / "data" / "processed" / "tutor"
EXAM_SHA = "C8ED5E69B594C2FA82A2F2377BA449BDAB55FDB5CC2401BB02C35A7632B330E5"
MEMO_SHA = "F7200245C6DC0EA0B22489EAC95F2AE7977E55D4877D9788291DA5FF6ECF4610"


def _load_playbook(question_number: int) -> dict:
    path = TUTOR / "playbooks" / f"2021_P1_Q{question_number}.json"
    return json.loads(path.read_text(encoding="utf-8"))


def test_q4_q6_playbooks_match_source_identity_and_official_mark_totals():
    expected_totals = {4: 10, 5: 10, 6: 8}
    for qnum, total in expected_totals.items():
        playbook = _load_playbook(qnum)
        assert playbook["question_id"] == f"2021_P1_Q{qnum}"
        assert playbook["content_status"] == "draft_formative_only"
        assert playbook["assessment_eligibility"] == "formative_only"
        assert playbook["formal_mastery_eligible"] is False
        assert playbook["source"]["exam_sha256"] == EXAM_SHA
        assert playbook["source"]["memo_sha256"] == MEMO_SHA
        assert sum(item["marks"] for item in playbook["subquestions"].values()) == total
        assert playbook["question_marks_source_total"] == total


def test_anchor_answers_and_subquestion_mark_allocations_are_source_grounded():
    expected = {
        4: {
            "4.1": ("T_51=105", 3),
            "4.2": ("S_51=2805", 2),
            "4.3": ("5+7+9+...+10003", 1),
            "4.4": ("20001", 4),
        },
        5: {
            "5.1": ("x=3 and y=2", 2),
            "5.2": ("x in R, x!=3; equivalently (-infinity,3) union (3,infinity)", 1),
            "5.3": ("(7/2,0)", 2),
            "5.4": ("(0,7/3)", 2),
            "5.5": ("A negative reciprocal graph centered at (3,2), with asymptotes x=3 and y=2; left branch above y=2 through (0,7/3), right branch below y=2 through (7/2,0); both branches increase on their own domain intervals.", 3),
        },
        6: {
            "6.1": ("k=16", 2),
            "6.2": ("1/4≤x≤16", 2),
            "6.3": ("y=4^x", 2),
            "6.4": ("x<0", 2),
        },
    }
    for qnum, items in expected.items():
        actual = _load_playbook(qnum)["subquestions"]
        assert set(actual) == set(items)
        for subquestion, (answer, marks) in items.items():
            assert actual[subquestion]["expected"] == answer
            assert actual[subquestion]["marks"] == marks
            assert actual[subquestion]["question_id"] == f"2021_P1_Q{qnum}.{subquestion.split('.')[1]}"


def test_every_referenced_teaching_objective_exists_and_is_question_specific():
    for qnum in (4, 5, 6):
        playbook = _load_playbook(qnum)
        for subquestion in playbook["subquestions"].values():
            for objective_id in subquestion["teaching_objective_ids"]:
                objective_path = TUTOR / "teaching_objectives" / f"{objective_id}.json"
                objective = json.loads(objective_path.read_text(encoding="utf-8"))
                assert objective["objective_id"] == objective_id
                assert objective["question_id"] == subquestion["question_id"]
                assert objective["skill_id"] == subquestion["skill_id"]


def test_q4_1_formative_pool_is_ten_unique_correct_items_with_three_mark_blueprints():
    path = TUTOR / "variant_pools" / "2021_P1_Q4.1_pool.json"
    pool = json.loads(path.read_text(encoding="utf-8"))
    variants = pool["variants"]
    assert pool["content_status"] == "draft_formative_only"
    assert pool["assessment_eligibility"] == "formative_only"
    assert pool["formal_mastery_eligible"] is False
    assert pool["variant_activation"]["active"] is False
    assert pool["independent_math_review_status"] == "pending"
    assert len(variants) == 10
    assert len({item["variant_id"] for item in variants}) == 10

    for item in variants:
        a = item["parameters"]["a"]
        d = item["parameters"]["d"]
        n = item["parameters"]["N"]
        expected = a + (n - 1) * d
        assert item["expected_answer"] == f"T_{n}={expected}"
        assert sum(step["marks"] for step in item["step_scheme"]) == 3
        assert item["source_question_id"] == "2021_P1_Q4"
        assert item["source_subquestion"] == "4.1"
        assert item["skill_id"] == "sequences.ap"
        assert item["teaching_objective_ids"] == ["TO_2021_P1_Q4_4_1_AP_TERM_V1"]
        assert (a, d, n) != (5, 2, 51)


def test_shared_marking_gaps_are_preserved_as_integration_blockers():
    q4 = _load_playbook(4)["integration_blocker"]
    q5 = _load_playbook(5)["integration_blocker"]
    q6 = _load_playbook(6)["integration_blocker"]
    assert "skill identity" in q4["note"]
    assert "Q4.4" in q4["note"] and "{ans}" in q4["note"]
    assert "Q5.5" in q5["note"] and "7 marks" in q5["note"] and "10 marks" in q5["note"]
    assert "Q6.4" in q6["note"] and "2 marks" in q6["note"]


def test_dbe_diagnostic_citations_point_to_the_named_2021_p1_question_rows():
    lines = (ROOT / "data" / "processed" / "diagnostics" / "diagnostic_errors_v9.csv").read_text(encoding="utf-8-sig").splitlines()
    expected_rows = {
        1397: "2021,P1,4,PATTERNS,SEQ,4.1;4.2",
        1398: "2021,P1,4,PATTERNS,SEQ,4.3",
        1399: "2021,P1,4,PATTERNS,SEQ,4.4",
        1402: "2021,P1,5,FUNCTIONS (HYPERBOLA),FUNC,5.1",
        1409: "2021,P1,6,FUNCTIONS (EXPONENTIAL AND INVERSE),FUNC,6.1",
        1410: "2021,P1,6,FUNCTIONS (EXPONENTIAL AND INVERSE),FUNC,6.2",
        1411: "2021,P1,6,FUNCTIONS (EXPONENTIAL AND INVERSE),FUNC,6.3",
        1412: "2021,P1,6,FUNCTIONS (EXPONENTIAL AND INVERSE),FUNC,6.4",
    }
    for line_number, prefix in expected_rows.items():
        assert lines[line_number - 1].startswith(prefix)

