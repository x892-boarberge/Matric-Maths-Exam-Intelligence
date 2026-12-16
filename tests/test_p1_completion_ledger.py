from __future__ import annotations

import json
from pathlib import Path

from scripts.update_p1_completion_ledger import assemble_ledger


def _inventory_row(qid: str, *, playbook: bool = False, objective: bool = False, pool: int = 0):
    tail = qid.split("_Q", 1)[1]
    return {
        "question_id": qid,
        "question_number": tail.split(".", 1)[0],
        "subquestion": tail,
        "skill_id": "sequences.gp.term",
        "prompt_loaded": True,
        "expected_answer": "2",
        "expected_answer_source": "memo_answers_2024_P1.csv",
        "ocr_subquestion_reference_status": "OCR_REFERENCE_FOUND",
        "mark_scheme_file": "memo_step_marks_2024_P1.csv",
        "mark_scheme_steps": 1,
        "mark_scheme_total_marks": 1,
        "playbook_file": "2024_P1_Q3.json" if playbook else None,
        "playbook_entry_available": playbook,
        "question_specific_teaching_objective_available": objective,
        "objective_ids": ["TO_2024_P1_Q3_1"] if objective else [],
        "exact_dbe_error_rows": 0,
        "dbe_error_refs": [],
        "diagram": {"declared_status": "not_required", "visual_correspondence_independently_reviewed": False},
        "exact_year_variant_pool": "2024_P1_Q3.1_pool.json" if pool else None,
        "exact_year_variant_count": pool,
        "variant_pool_status": "EXACT_PAPER_POOL" if pool else "NO_POOL",
        "content_blockers": [],
    }


def test_file_presence_never_establishes_end_to_end_readiness():
    inv = {"2024": {"subquestions": [_inventory_row("2024_P1_Q3.1", playbook=True, objective=True, pool=30)]}}
    report = {"years": {"2024": {"per_subquestion_status": [{"question_id": "2024_P1_Q3.1", "status": "CONTENT_BLOCKED", "coverage_stages": {}}]}}}
    ledger = assemble_ledger(inv, report, require_complete=False)
    row = ledger["subquestions"]["2024_P1_Q3.1"]
    assert row["playbook"]["status"] == "PASS"
    assert row["teaching_objectives"]["status"] == "PASS"
    assert row["variants"]["discovered_count"] == 30
    assert row["variants"]["verified_count"] == 0
    assert row["end_to_end_readiness"] == "NOT_VERIFIED"


def test_variant_cases_need_all_five_response_classes_before_counting_verified():
    qid = "2024_P1_Q3.1"
    inv = {"2024": {"subquestions": [_inventory_row(qid, playbook=True, objective=True, pool=30)]}}
    per_question = {qid: {"correct_answer": 30, "correct_answer_math_VALIDATED": 30, "correct_answers_accepted": 30, "correct_answer_not_misdiagnosed": 30, "valid_alternative_cases": 30, "valid_alternatives_accepted": 30, "valid_alternative_full_marks": 30, "valid_alternative_not_misdiagnosed": 30, "partial_method_cases": 30, "partial_method_below_full": 30, "ambiguous": 30, "incorrect_final_only": 29, "incorrect_or_ambiguous_cases": 60, "incorrect_or_ambiguous_rejected": 60, "unsupported_work_not_misdiagnosed": 60, "supported_misconception_cases": 30, "supported_misconceptions_recognized": 30}}
    report = {"years": {"2024": {"variant_inventory": {"variant_validation_failure_total": 0, "mathematics": {"NOT_VERIFIABLE": 0}}, "variant_scenarios": {"per_question": per_question}, "per_subquestion_status": [{"question_id": qid, "status": "CONTENT_BLOCKED", "coverage_stages": {}}]}}}
    row = assemble_ledger(inv, report, require_complete=False)["subquestions"][qid]
    assert row["variants"]["verified_count"] == 0
    assert row["variants"]["mathematical_and_behavioral_validation"] == "NOT_VERIFIED"


def test_only_explicit_per_subquestion_end_to_end_pass_is_accepted():
    qid = "2024_P1_Q3.1"
    inv = {"2024": {"subquestions": [_inventory_row(qid, playbook=True, objective=True)]}}
    report = {"years": {"2024": {"per_subquestion_status": [{"question_id": qid, "status": "PASS", "end_to_end_status": "PASS", "coverage_stages": {}}]}}}
    row = assemble_ledger(inv, report, require_complete=False)["subquestions"][qid]
    assert row["s6_end_to_end_status"] == "PASS"
    assert row["end_to_end_readiness"] == "CONTENT_BLOCKED"


def test_paper_level_holdouts_are_reported_without_promoting_uncovered_subquestions():
    qid = "2024_P1_Q3.1"
    inv = {"2024": {"subquestions": [_inventory_row(qid, playbook=True, objective=True, pool=30)]}}
    report = {
        "years": {"2024": {"per_subquestion_status": [{"question_id": qid, "status": "PASS", "coverage_stages": {}}]}},
        "s4_independent_holdouts": {"source": "hand-authored controls", "years": {"2024": [{"case_id": "S4-2024-control", "status": "PASS"}]}},
        "scenario_target_per_paper": 1000,
    }
    ledger = assemble_ledger(inv, report, require_complete=False)
    row = ledger["subquestions"][qid]
    holdout = ledger["summary_by_year"]["2024"]["independent_holdout_campaign"]
    assert holdout["status"] == "PASS"
    assert holdout["case_ids"] == ["S4-2024-control"]
    assert row["coverage_stages"]["independent_holdout"] == "NOT_VERIFIED"
    assert "subquestion_specific_independent_holdout_not_verified" in row["verification_gaps"]
    assert row["end_to_end_readiness"] == "NOT_VERIFIED"


def test_thirty_variant_cases_are_not_full_s7_readiness_without_per_variant_teaching():
    qid = "2024_P1_Q3.1"
    inv = {"2024": {"subquestions": [_inventory_row(qid, playbook=True, objective=True, pool=30)]}}
    per_question = {qid: {"correct_answer": 30, "correct_answer_math_VALIDATED": 30, "correct_answers_accepted": 30, "correct_answer_not_misdiagnosed": 30, "valid_alternative_cases": 30, "valid_alternatives_accepted": 30, "valid_alternative_full_marks": 30, "valid_alternative_not_misdiagnosed": 30, "partial_method_cases": 30, "partial_method_below_full": 30, "ambiguous": 30, "incorrect_final_only": 30, "incorrect_or_ambiguous_cases": 60, "incorrect_or_ambiguous_rejected": 60, "unsupported_work_not_misdiagnosed": 60, "supported_misconception_cases": 30, "supported_misconceptions_recognized": 30}}
    report = {"years": {"2024": {"variant_inventory": {"variant_validation_failure_total": 0, "mathematics": {"NOT_VERIFIABLE": 0}}, "variant_scenarios": {"per_question": per_question}, "per_subquestion_status": [{"question_id": qid, "status": "CONTENT_BLOCKED", "coverage_stages": {}}]}}}
    row = assemble_ledger(inv, report, require_complete=False)["subquestions"][qid]
    assert row["variants"]["verified_count"] == 30
    assert row["variants"]["teaching_delivery_and_follow_up_per_variant"] == "NOT_VERIFIED"
    assert row["end_to_end_readiness"] == "NOT_VERIFIED"


def test_persisted_ledger_accounts_for_all_98_paper_one_subquestions():
    path = Path(__file__).resolve().parents[1] / "reports" / "quality-gates" / "p1-completion-ledger.json"
    ledger = json.loads(path.read_text(encoding="utf-8"))
    rows = ledger["subquestions"]
    assert ledger["status"] == "IN_PROGRESS"
    assert len(rows) == 98
    assert sum(row["year"] == 2024 for row in rows.values()) == 49
    assert sum(row["year"] == 2025 for row in rows.values()) == 49
    assert all(row["end_to_end_readiness"] != "PASS" or row["coverage_stages"]["independent_holdout"] == "PASS" for row in rows.values())

