from __future__ import annotations

import json
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
TUTOR = ROOT / "data" / "processed" / "tutor"
EXAM_SHA256 = "4ACCF6359531A294ED93EFD23B6190FD857928CB86FA290543EFD4380C3551BC"
MEMO_SHA256 = "CEEF63FFDD41E709990DF8B81FCAFB4893745A5E7E9F2CA56516D4C72F70AE2A"


def _json(path: Path) -> dict:
    return json.loads(path.read_text(encoding="utf-8"))


def test_2022_p1_q4_q6_assets_are_source_linked_and_not_operationally_active():
    expected = {
        "Q4": (10, 20, [4, 5], [10, 11]),
        "Q5": (5, 13, [6], [12, 13]),
        "Q6": (4, 14, [7], [14, 15]),
    }
    for question, (count, marks, exam_pages, memo_pages) in expected.items():
        template = _json(TUTOR / "question_templates" / f"template_2022_P1_{question}.json")
        playbook = _json(TUTOR / "playbooks" / f"2022_P1_{question}.json")
        assert template["content_state"] == "draft_formative_only"
        assert template["assessment_status"] == "blocked_shared_marking_identity_mismatch"
        assert playbook["content_state"] == "draft_formative_only"
        assert playbook["operational_grading_status"] == "blocked_shared_marking_identity_mismatch"
        assert template["source"]["exam_sha256"] == EXAM_SHA256
        assert template["source"]["memo_sha256"] == MEMO_SHA256
        assert playbook["source"]["exam_sha256"] == EXAM_SHA256
        assert playbook["source"]["memo_sha256"] == MEMO_SHA256
        assert playbook["source"]["exam_pages"] == exam_pages
        assert playbook["source"]["memo_pages"] == memo_pages
        assert len(template["subquestions"]) == count
        assert sum(item["marks"] for item in template["subquestions"]) == marks
        assert set(playbook["subquestions"]) == {item["n"] for item in template["subquestions"]}
        for item in template["subquestions"]:
            subquestion = playbook["subquestions"][item["n"]]
            assert subquestion["question_id"] == f"2022_P1_{question}.{item['n'].split('.', 1)[1]}"
            assert subquestion["skill_id"] == item["skill_id"]
            assert subquestion["expected"]
            assert subquestion["demonstration"]
            assert subquestion["memo_marks"]
            assert item["teaching_objective_ids"] == subquestion["teaching_objective_ids"]
            for objective_id in item["teaching_objective_ids"]:
                objective = _json(TUTOR / "teaching_objectives" / f"{objective_id}.json")
                assert objective["objective_id"] == objective_id
                assert objective["question_id"] == subquestion["question_id"]
                assert objective["skill_id"] == item["skill_id"]
                assert objective["trigger_misconception"] is None or objective["diagnostic_policy"]["population_evidence"]
                assert objective["lesson"]["probe"]["expected"]


def test_2022_p1_q4_q6_key_answers_and_marks_match_official_sources():
    expected = {
        "Q4": {
            "4.1.1": (2, "p=-1; q=2"),
            "4.1.2": (2, "(1/2;0)"),
            "4.1.3": (2, "x=-5/2"),
            "4.1.4": (2, "t=1"),
            "4.1.5": (3, "x<=1/2 or x>1"),
            "4.2.1": (1, "y=-5, so q=-5"),
            "4.2.2": (2, "D=(2;-9)"),
            "4.2.3": (3, "a=-1, q=-5"),
            "4.2.4": (1, "y<-5"),
            "4.2.5": (2, "k<-9"),
        },
        "Q5": {
            "5.1": (1, "y=6; B=(0;6)"),
            "5.2": (2, "g^(-1)(x)=x/2-3"),
            "5.3": (3, "A=(-6;-6)"),
            "5.4": (2, "AB=sqrt(180)=6sqrt(5) approximately 13.42"),
            "5.5": (5, "54 square units"),
        },
        "Q6": {
            "6.1": (4, "m approximately 5.78% p.a."),
            "6.2": (4, "R12 421.22; no, short by R578.78"),
            "6.3.1": (1, "R212 500"),
            "6.3.2": (5, "R4 724.96 per month"),
        },
    }
    for question, values in expected.items():
        template = _json(TUTOR / "question_templates" / f"template_2022_P1_{question}.json")
        observed = {item["n"]: (item["marks"], _json(TUTOR / "playbooks" / f"2022_P1_{question}.json")["subquestions"][item["n"]]["expected"]) for item in template["subquestions"]}
        assert observed == values


def test_q6_deferred_loan_uses_month_five_valuation_and_67_payments():
    playbook = _json(TUTOR / "playbooks" / "2022_P1_Q6.json")
    worked = playbook["subquestions"]["6.3.2"]["demonstration"]
    assert "month 5" in worked
    assert "(1+i)^5" in worked
    assert "month 6 through month 72 inclusive" in worked
    assert "(-67)" in worked
    assert "R4 724.96" in worked
