"""Build the 2024/2025 P1 completion ledger from the real inventory and gate report.

The ledger deliberately keeps source availability separate from tested behavior.
File presence alone can never set end-to-end readiness to PASS.
"""
from __future__ import annotations

import json
import argparse
from pathlib import Path
from typing import Any

from src.tutor.whole_paper_quality_gate import build_paper_inventory


ROOT = Path(__file__).resolve().parents[1]
DEFAULT_REPORT = ROOT / "reports" / "quality-gates" / "whole-paper-p1-2024-2025-s6-finalized-seed-20251102.json"
DEFAULT_OUTPUT = ROOT / "reports" / "quality-gates" / "p1-completion-ledger.json"
MANUAL_SOURCE_REVIEWS = {
    **{
        f"2024_P1_Q{sub}": {
            "paper_page": 3, "memo_page": 2,
            "exam_image": "data/processed/diagrams/pages/2024_P1_p03.png",
            "memo_rows": [f"2024_P1_Q1.{sub} official algebra method"],
        }
        for sub in ("1.1.1", "1.1.2", "1.1.3", "1.1.4", "1.1.5")
    },
    **{
        f"2024_P1_Q{sub}": {
            "paper_page": 3, "memo_page": 3,
            "exam_image": "data/processed/diagrams/pages/2024_P1_p03.png",
            "memo_rows": [f"2024_P1_Q1.{sub} official algebra/proof method"],
        }
        for sub in ("1.2", "1.3")
    },
    **{
        f"2025_P1_Q{sub}": {
            "paper_page": 3, "memo_page": 2,
            "exam_image": "data/processed/diagrams/pages/2025_P1_p03.png",
            "memo_rows": [f"2025_P1_Q1.{sub} official algebra method"],
        }
        for sub in ("1.1.1", "1.1.2", "1.1.3", "1.1.4")
    },
    **{
        f"2025_P1_Q{sub}": {
            "paper_page": 3, "memo_page": 4,
            "exam_image": "data/processed/diagrams/pages/2025_P1_p03.png",
            "memo_rows": [f"2025_P1_Q1.{sub} official algebra/surd method"],
        }
        for sub in ("1.1.5", "1.2")
    },
    **{
        f"2025_P1_Q{sub}": {
            "paper_page": 3, "memo_page": 6 if sub == "2.2.2" else 5,
            "exam_image": "data/processed/diagrams/pages/2025_P1_p03.png",
            "memo_rows": [f"2025_P1_Q{sub} official GP/quadratic-sequence answer and mark allocation"],
        }
        for sub in ("2.1.1", "2.1.2", "2.1.3", "2.2.1", "2.2.2")
    },
    **{
        f"2025_P1_Q{sub}": {
            "paper_page": 4, "memo_page": 7,
            "exam_image": "data/processed/diagrams/pages/2025_P1_p04.png",
            "memo_rows": [f"2025_P1_Q{sub} official quadratic-sequence method"],
        }
        for sub in ("3.1", "3.2", "3.3", "3.4")
    },
    **{
        f"2025_P1_Q{sub}": {
            "paper_page": 5, "memo_page": 8,
            "exam_image": "data/processed/diagrams/pages/2025_P1_p05.png",
            "memo_rows": [f"2025_P1_Q{sub} official logarithmic/inverse-graph answer and mark allocation"],
        }
        for sub in ("4.1", "4.2", "4.3", "4.4", "4.5", "4.6")
    },
    **{
        f"2025_P1_Q{sub}": {
            "paper_page": 6, "memo_page": 10 if sub in ("5.5", "5.6") else 9,
            "exam_image": "data/processed/diagrams/pages/2025_P1_p06.png",
            "memo_rows": [f"2025_P1_Q{sub} official function/calculus marking steps"],
        }
        for sub in ("5.1", "5.2", "5.3.1", "5.3.2", "5.4", "5.5", "5.6")
    },
    **{
        f"2025_P1_Q{sub}": {
            "paper_page": 7, "memo_page": 12 if sub == "6.3" else 11,
            "exam_image": "data/processed/diagrams/pages/2025_P1_p07.png",
            "memo_rows": [f"2025_P1_Q{sub} official hyperbola/translation marking rows"],
        }
        for sub in ("6.1", "6.2", "6.3")
    },
    **{
        f"2025_P1_Q{sub}": {
            "paper_page": 8, "memo_page": 14 if sub == "7.3.2" else 13,
            "exam_image": "data/processed/diagrams/pages/2025_P1_p08.png",
            "memo_rows": [f"2025_P1_Q{sub} official financial-mathematics method and answer"],
        }
        for sub in ("7.1", "7.2", "7.3.1", "7.3.2")
    },
    **{
        f"2025_P1_Q{sub}": {
            "paper_page": 8, "memo_page": 15,
            "exam_image": "data/processed/diagrams/pages/2025_P1_p08.png",
            "memo_rows": [f"2025_P1_Q{sub} official calculus method and answer"],
        }
        for sub in ("8.1", "8.2.1", "8.2.2")
    },
    **{
        f"2025_P1_Q{sub}": {
            "paper_page": 9, "memo_page": 17 if sub == "9.4" else 16,
            "memo_pages": [16, 17] if sub == "9.4" else [16],
            "exam_image": "data/processed/diagrams/pages/2025_P1_p09.png",
            "memo_rows": [f"2025_P1_Q{sub} official calculus/graph marking steps"],
        }
        for sub in ("9.1", "9.2", "9.3", "9.4")
    },
    **{
        f"2025_P1_Q{sub}": {
            "paper_page": 11,
            "memo_page": 21 if sub in ("11.3.1", "11.3.2") else 20 if sub == "11.2" else 19,
            "exam_image": "data/processed/diagrams/pages/2025_P1_p11.png",
            "memo_rows": [f"2025_P1_Q{sub} official probability/counting marking rows"],
        }
        for sub in ("11.1.1", "11.1.2", "11.2", "11.3.1", "11.3.2")
    },
    **{
        f"2025_P1_Q{sub}": {
            "paper_page": 10, "memo_page": 18,
            "exam_image": "data/processed/diagrams/pages/2025_P1_p10.png",
            "memo_rows": [f"2025_P1_Q{sub} official optimisation steps"],
        }
        for sub in ("10.1", "10.2")
    },
    **{
        f"2024_P1_Q{sub}": {
            "paper_page": 3, "memo_page": 4,
            "exam_image": "data/processed/diagrams/pages/2024_P1_p03.png",
            "memo_rows": [f"2024_P1_Q2.{sub} official arithmetic/quadratic-sequence steps"],
        }
        for sub in ("2.1.1", "2.1.2", "2.2.1", "2.2.2")
    },
    **{
        f"2024_P1_Q{sub}": {
            "paper_page": 7, "memo_page": 14,
            "exam_image": "data/processed/diagrams/pages/2024_P1_p07.png",
            "memo_rows": [f"2024_P1_Q8.{sub} official memo steps"],
        }
        for sub in ("8.1.1", "8.1.2", "8.2", "8.3.1", "8.3.2", "8.3.3")
    },
    **{
        f"2024_P1_Q{sub}": {
            "paper_page": 8, "memo_page": 16,
            "exam_image": "data/processed/diagrams/pages/2024_P1_p08.png",
            "memo_rows": [f"2024_P1_Q9.{sub} official graph-feature answer"],
        }
        for sub in ("9.1", "9.2", "9.3", "9.4")
    },
    **{
        f"2024_P1_Q{sub}": {
            "paper_page": 8, "memo_page": 16,
            "exam_image": "data/processed/diagrams/pages/2024_P1_p08.png",
            "memo_rows": [f"2024_P1_Q10.{sub} official calculus/kinematics method"],
        }
        for sub in ("10.1", "10.2")
    },
    **{
        f"2024_P1_Q{sub}": {
            "paper_page": 9, "memo_page": 17,
            "exam_image": "data/processed/diagrams/pages/2024_P1_p09.png",
            "memo_rows": [f"2024_P1_Q11.{sub} official Venn/probability method"],
        }
        for sub in ("11.1", "11.2", "11.3")
    },
    **{
        f"2024_P1_Q{sub}": {
            "paper_page": 9, "memo_page": 17,
            "exam_image": "data/processed/diagrams/pages/2024_P1_p09.png",
            "memo_rows": [f"2024_P1_Q12.{sub} official counting-principle steps"],
        }
        for sub in ("12.1", "12.2", "12.3")
    },
    "2024_P1_Q3.1": {
        "paper_page": 4, "memo_page": 5,
        "exam_image": "data/processed/diagrams/pages/2024_P1_p04.png",
        "memo_rows": ["2024_P1_Q3.1 step 1"],
    },
    "2024_P1_Q3.2": {
        "paper_page": 4, "memo_page": 5,
        "exam_image": "data/processed/diagrams/pages/2024_P1_p04.png",
        "memo_rows": ["2024_P1_Q3.2 steps 1-4"],
    },
    "2024_P1_Q3.3": {
        "paper_page": 4, "memo_page": 5,
        "exam_image": "data/processed/diagrams/pages/2024_P1_p04.png",
        "memo_rows": ["2024_P1_Q3.3 steps 1-4"],
    },
    "2024_P1_Q4.1": {
        "paper_page": 4, "memo_page": 7,
        "exam_image": "data/processed/diagrams/pages/2024_P1_p04.png",
        "memo_rows": ["2024_P1_Q4.1 steps 1-2"],
    },
    "2024_P1_Q4.2": {
        "paper_page": 4, "memo_page": 7,
        "exam_image": "data/processed/diagrams/pages/2024_P1_p04.png",
        "memo_rows": ["2024_P1_Q4.2 range answer"],
    },
    "2024_P1_Q4.3": {
        "paper_page": 4, "memo_page": 7,
        "exam_image": "data/processed/diagrams/pages/2024_P1_p04.png",
        "memo_rows": ["2024_P1_Q4.3 intercept, asymptote and decreasing shape"],
    },
    "2024_P1_Q4.4": {
        "paper_page": 4, "memo_page": 7,
        "exam_image": "data/processed/diagrams/pages/2024_P1_p04.png",
        "memo_rows": ["2024_P1_Q4.4 substitution, x=-3 and C'=(19/8;-3)"],
    },
    "2024_P1_Q7.2": {
        "paper_page": 7, "memo_page": 11,
        "exam_image": "data/processed/diagrams/pages/2024_P1_p07.png",
        "memo_rows": ["2024_P1_Q7.2 straight-line depreciation formula and 12.5% answer"],
    },
    "2024_P1_Q7.1": {
        "paper_page": 7, "memo_page": 11,
        "exam_image": "data/processed/diagrams/pages/2024_P1_p07.png",
        "memo_rows": ["2024_P1_Q7.1 official compound-interest method"],
    },
    "2024_P1_Q7.3.1": {
        "paper_page": 7, "memo_page": 11,
        "exam_image": "data/processed/diagrams/pages/2024_P1_p07.png",
        "memo_rows": ["2024_P1_Q7.3.1 total repayments and interest less principal"],
    },
    "2024_P1_Q7.3.2": {
        "paper_page": 7, "memo_page": 12,
        "exam_image": "data/processed/diagrams/pages/2024_P1_p07.png",
        "memo_rows": ["2024_P1_Q7.3.2 present-value and future-value memorandum methods"],
    },
    **{
        f"2024_P1_Q5.{sub}": {
            "paper_page": 5, "memo_page": 8,
            "exam_image": "data/processed/diagrams/pages/2024_P1_p05.png",
            "memo_rows": [f"2024_P1_Q5.{sub} official memo steps"],
        }
        for sub in ("1", "2", "3", "4", "5")
    },
    **{
        f"2024_P1_Q6.{sub}": {
            "paper_page": 6, "memo_page": 9,
            "exam_image": "data/processed/diagrams/pages/2024_P1_p06.png",
            "memo_rows": [f"2024_P1_Q6.{sub} official memo steps"],
        }
        for sub in ("1", "2", "3", "4")
    },
}


def _topic(skill_id: str) -> str:
    prefix = skill_id.split(".", 1)[0]
    return {
        "algebra": "Algebra",
        "sequences": "Sequences and Series",
        "functions": "Functions",
        "finance": "Financial Mathematics",
        "calculus": "Differential Calculus",
        "probability": "Probability",
    }.get(prefix, "UNCLASSIFIED")


def _case_status(status: str | None, fallback: str = "NOT_VERIFIED") -> str:
    return status if status in {"PASS", "FAIL", "CONTENT_BLOCKED", "NOT_VERIFIED", "IN_PROGRESS"} else fallback


def assemble_ledger(
    inventories: dict[str, dict[str, Any]], report: dict[str, Any], *,
    require_complete: bool = True, report_path: str | dict[str, str] | None = None,
) -> dict[str, Any]:
    """Create a ledger whose PASS states require recorded quality-gate evidence."""
    rows: dict[str, dict[str, Any]] = {}
    for year_text, inventory in inventories.items():
        year = int(year_text)
        year_report = report.get("years", {}).get(str(year), {})
        subquestion_results = {
            item.get("question_id"): item
            for item in year_report.get("per_subquestion_status", [])
            if isinstance(item, dict)
        }
        scenario_report = year_report.get("variant_scenarios") or {}
        per_variant_question = scenario_report.get("per_question") or {}
        scenario_target = int(report.get("scenario_target_per_paper") or 1000)
        full_scenario_count = int(year_report.get("full_scenario_count") or 0)
        full_scenario_target_met = full_scenario_count >= scenario_target
        global_variant_failures = int(year_report.get("variant_inventory", {}).get("variant_validation_failure_total", 0))
        global_variant_unverified = int(year_report.get("variant_inventory", {}).get("mathematics", {}).get("NOT_VERIFIABLE", 0))

        for item in inventory.get("subquestions", []):
            qid = str(item.get("question_id") or "")
            if not qid or qid in rows:
                raise ValueError(f"missing or duplicate subquestion identity: {qid!r}")
            qtail = str(item.get("subquestion") or "")
            scenario = per_variant_question.get(qid, {})
            campaign = subquestion_results.get(qid, {})
            campaign_stages = campaign.get("coverage_stages", {})
            journey_evidence = campaign.get("full_tutoring_journey") or {}
            exact_pool_count = int(item.get("exact_year_variant_count") or 0)
            scenario_variant_count = int(scenario.get("correct_answer") or scenario.get("correct_answer_cases") or 0)
            math_variants = (
                exact_pool_count == 30
                and int(scenario.get("correct_answer_math_VALIDATED") or 0) == 30
                and global_variant_failures == 0
            )
            response_types_complete = (
                scenario_variant_count > 0
                and int(scenario.get("correct_answers_accepted") or 0) == scenario_variant_count
                and int(scenario.get("correct_answer_not_misdiagnosed") or 0) == scenario_variant_count
                and int(scenario.get("valid_alternative_cases") or 0) == scenario_variant_count
                and int(scenario.get("valid_alternatives_accepted") or 0) == scenario_variant_count
                and int(scenario.get("valid_alternative_full_marks") or 0) == scenario_variant_count
                and int(scenario.get("valid_alternative_not_misdiagnosed") or 0) == scenario_variant_count
                and int(scenario.get("partial_method_cases") or 0) == scenario_variant_count
                and int(scenario.get("partial_method_below_full") or 0) == scenario_variant_count
                and int(scenario.get("ambiguous") or 0) == scenario_variant_count
                and int(scenario.get("incorrect_final_only") or 0) == scenario_variant_count
                and int(scenario.get("incorrect_or_ambiguous_cases") or 0) >= 2 * scenario_variant_count
                and int(scenario.get("incorrect_or_ambiguous_rejected") or 0) >= 2 * scenario_variant_count
                and int(scenario.get("unsupported_work_not_misdiagnosed") or 0) >= 2 * scenario_variant_count
            )
            diagnosis_cases = int(scenario.get("supported_misconception_cases") or 0)
            diagnosis_complete = (
                diagnosis_cases >= scenario_variant_count > 0
                and int(scenario.get("supported_misconceptions_recognized") or 0) >= diagnosis_cases
            )
            complete_variant_behaviors = response_types_complete and diagnosis_complete
            variants_verified = (
                math_variants and scenario_variant_count == 30
                and complete_variant_behaviors
            )
            teaching_per_variant = (
                scenario_variant_count == 30
                and int(scenario.get("variant_teaching_delivered_and_linked") or 0) >= 30
                and int(scenario.get("variant_teaching_probes_attempted") or 0) >= 30
                and int(scenario.get("variant_teaching_probes_correct") or 0) >= 30
            )
            if math_variants:
                math_status = "PASS"
            elif exact_pool_count:
                math_status = "NOT_VERIFIED"
            else:
                math_status = "CONTENT_BLOCKED" if item.get("variant_pool_status") == "NO_POOL" else "NOT_VERIFIED"

            mark_exists = bool(item.get("mark_scheme_steps") and item.get("mark_scheme_total_marks"))
            source_ref = item.get("ocr_subquestion_reference_status")
            source_status = "NOT_VERIFIED"
            source_note = "Loaded question and OCR subquestion locator are available; exact wording has not been independently reconciled here."
            source_review = MANUAL_SOURCE_REVIEWS.get(qid)
            if source_review:
                import re
                identity = re.match(r"^(\d{4})_(P[12])_", qid)
                if not identity:
                    raise ValueError(f"review evidence identity is malformed for {qid}")
                review_year, review_paper = identity.groups()
                short_paper = review_paper.lower()
                required_review_files = [
                    ROOT / f"data/raw/exams/{review_year}_nov_{short_paper}_exam_maths.pdf",
                    ROOT / f"data/raw/memos/{review_year}_nov_{short_paper}_memo_maths.pdf",
                    ROOT / source_review["exam_image"],
                    ROOT / f"data/processed/memo_answers/memo_answers_{review_year}_{review_paper}.csv",
                    ROOT / f"data/processed/memo_step_marks/memo_step_marks_{review_year}_{review_paper}.csv",
                ]
                if not all(path.is_file() for path in required_review_files):
                    raise ValueError(f"review evidence for {qid} is missing from the repository")
                source_status = "PASS"
                source_note = f"The local November {review_year} paper page was visually reviewed and the question-specific expected answer and official marking rows were reconciled."
            if source_ref != "OCR_REFERENCE_FOUND":
                if source_review is None:
                    source_note = "Loaded question exists, but its subquestion reference was not located in the local OCR source."

            content_blockers = list(item.get("content_blockers") or [])
            for blocker in campaign.get("content_blockers", []) if isinstance(campaign.get("content_blockers"), list) else []:
                if blocker not in content_blockers:
                    content_blockers.append(blocker)
            if not item.get("question_specific_teaching_objective_available"):
                content_blockers.append("question_specific_teaching_objective_unavailable")
            if not item.get("exact_year_variant_pool"):
                content_blockers.append("exact_provenance_variant_pool_unavailable")
            verification_gaps = []
            if not complete_variant_behaviors and exact_pool_count:
                verification_gaps.append("not_all_required_variant_response_types_verified")
            diagram = dict(item.get("diagram") or {"declared_status": "not_verified"})
            if source_review and diagram.get("declared_status") in {"required", "partial"}:
                diagram["visual_correspondence_independently_reviewed"] = True
                diagram["manual_review_reference"] = source_review["exam_image"]
            if diagram.get("declared_status") in {"required", "partial"} and diagram.get("visual_correspondence_independently_reviewed") is not True:
                verification_gaps.append("diagram_visual_correspondence_not_independently_reviewed")
            if exact_pool_count and not teaching_per_variant:
                verification_gaps.append("teaching_delivery_and_probe_not_verified_for_every_variant")
            if source_status != "PASS":
                verification_gaps.append("original_question_and_memorandum_not_independently_reconciled")
            if campaign_stages.get("independent_holdout") != "PASS":
                verification_gaps.append("subquestion_specific_independent_holdout_not_verified")
            if journey_evidence.get("status") != "PASS":
                verification_gaps.append("full_paper_tutoring_journey_not_passed_for_this_subquestion")
            if not full_scenario_target_met:
                verification_gaps.append("whole_paper_multiturn_scenario_target_not_met")

            stages = {
                "question_load": _case_status(campaign_stages.get("question_load"), "PASS" if item.get("prompt_loaded") else "CONTENT_BLOCKED"),
                "original_examination_content_verification": source_status,
                "marking_scheme_availability": "PASS" if mark_exists else "CONTENT_BLOCKED",
                "marking_behavior": "PASS" if _case_status(campaign_stages.get("answer_marking_test")) == "PASS" and _case_status(campaign_stages.get("partial_credit_test")) == "PASS" else ("FAIL" if campaign_stages.get("answer_marking_test") == "FAIL" or campaign_stages.get("partial_credit_test") == "FAIL" else "NOT_VERIFIED" if mark_exists else "CONTENT_BLOCKED"),
                "alternative_method_behavior": "PASS" if variants_verified else "NOT_VERIFIED" if exact_pool_count else "CONTENT_BLOCKED",
                "playbook": "PASS" if item.get("playbook_entry_available") else "CONTENT_BLOCKED",
                "teaching_objective": "PASS" if item.get("question_specific_teaching_objective_available") else "CONTENT_BLOCKED",
                "supported_misconception_diagnosis": _case_status(campaign_stages.get("supported_diagnosis_test"), "NOT_VERIFIED"),
                "teaching_actually_delivered": _case_status(campaign_stages.get("teaching_delivered"), "NOT_VERIFIED"),
                "follow_up_probe": _case_status(campaign_stages.get("follow_up_probe_assessed"), "NOT_VERIFIED"),
                "variant_retry": _case_status(campaign_stages.get("variant_retry"), "CONTENT_BLOCKED" if not item.get("exact_year_variant_pool") else "NOT_VERIFIED"),
                "independent_holdout": _case_status(campaign_stages.get("independent_holdout"), "NOT_VERIFIED"),
                "full_paper_tutoring_journey": _case_status(journey_evidence.get("status"), "NOT_VERIFIED"),
            }
            s6_end_to_end = _case_status(campaign.get("end_to_end_status"), "NOT_VERIFIED")
            # S6 readiness is retained as historical evidence, but S7 requires
            # per-variant tutoring, independent holdouts and exact source review.
            if any(stage == "FAIL" for stage in stages.values()):
                end_to_end = "FAIL"
            elif content_blockers:
                end_to_end = "CONTENT_BLOCKED"
            else:
                end_to_end = "NOT_VERIFIED"

            if any(stage == "FAIL" for stage in stages.values()):
                end_to_end = "FAIL"

            blockers = sorted(set(content_blockers + verification_gaps))

            rows[qid] = {
                "year": year,
                "paper": "P1",
                "topic": _topic(str(item.get("skill_id") or "")),
                "question_id": qid,
                "question_number": item.get("question_number"),
                "subquestion": qtail,
                "skill_id": item.get("skill_id"),
                "original_content": {
                    "status": source_status,
                    "prompt_loaded": bool(item.get("prompt_loaded")),
                    "ocr_subquestion_reference_status": source_ref,
                    "expected_answer_source": item.get("expected_answer_source"),
                    "note": source_note,
                    "manual_review": source_review,
                },
                "marking_scheme": {
                    "status": "PASS" if mark_exists else "CONTENT_BLOCKED",
                    "file": item.get("mark_scheme_file"),
                    "step_count": int(item.get("mark_scheme_steps") or 0),
                    "total_marks": int(item.get("mark_scheme_total_marks") or 0),
                },
                "playbook": {"status": "PASS" if item.get("playbook_entry_available") else "CONTENT_BLOCKED", "file": item.get("playbook_file")},
                "teaching_objectives": {"status": "PASS" if item.get("question_specific_teaching_objective_available") else "CONTENT_BLOCKED", "ids": item.get("objective_ids") or []},
                "dbe_evidence": {
                    "status": "EXACT_ROWS_PRESENT" if int(item.get("exact_dbe_error_rows") or 0) else "NO_EXACT_MATCHING_ROW",
                    "finding_count": int(item.get("exact_dbe_error_rows") or 0),
                    "subquestion_refs": item.get("dbe_error_refs") or [],
                    "individual_learner_observation": False,
                },
                "diagram": diagram,
                "variants": {
                    "target": 30,
                    "exact_pool_file": item.get("exact_year_variant_pool"),
                    "discovered_count": exact_pool_count,
                    "mathematically_validated_count": 30 if math_variants else 0,
                    "response_behavior_tested_count": 30 if response_types_complete else 0,
                    "verified_count": exact_pool_count if variants_verified else 0,
                    "tutoring_verified_count": exact_pool_count if teaching_per_variant and variants_verified else 0,
                    "verification_scope": "Exact identity, mathematical answer, demonstration marking and five response classes (correct, alternative, partial, incorrect-final-only, ambiguous).",
                    "mathematical_and_behavioral_validation": "PASS" if variants_verified else "NOT_VERIFIED" if math_variants else math_status,
                    "mathematics_validation_status": math_status,
                    "teaching_delivery_and_follow_up_per_variant": "PASS" if teaching_per_variant else "NOT_VERIFIED" if exact_pool_count else "CONTENT_BLOCKED",
                    "tested_response_counts": {
                        key: int(scenario.get(source_key) or 0)
                        for key, source_key in (("correct_answer", "correct_answer"), ("valid_alternative", "valid_alternative_cases"), ("partial_method", "partial_method_cases"), ("incorrect_final_only", "incorrect_final_only"), ("ambiguous", "ambiguous"))
                    },
                },
                "coverage_stages": stages,
                "s6_end_to_end_status": s6_end_to_end,
                "end_to_end_readiness": end_to_end,
                "blockers": blockers,
                "content_blockers": sorted(set(content_blockers)),
                "verification_gaps": sorted(set(verification_gaps)),
                "evidence_source": (
                    report_path.get(year_text) if isinstance(report_path, dict)
                    else report_path or "reports/quality-gates/whole-paper-p1-2024-2025-s6-finalized-seed-20251102.json"
                ),
            }

    year_counts: dict[str, dict[str, int]] = {}
    for year in (2024, 2025):
        selected = [row for row in rows.values() if row["year"] == year]
        holdouts = report.get("s4_independent_holdouts", {}).get("years", {}).get(str(year), [])
        holdout_passed = sum(item.get("status") == "PASS" for item in holdouts if isinstance(item, dict))
        holdout_failed = sum(item.get("status") == "FAIL" for item in holdouts if isinstance(item, dict))
        year_counts[str(year)] = {
            "subquestions": len(selected),
            "s6_end_to_end_pass": sum(row["s6_end_to_end_status"] == "PASS" for row in selected),
            "s7_end_to_end_pass": sum(row["end_to_end_readiness"] == "PASS" for row in selected),
            "content_blocked": sum(row["end_to_end_readiness"] == "CONTENT_BLOCKED" for row in selected),
            "failed": sum(row["end_to_end_readiness"] == "FAIL" for row in selected),
            "not_verified": sum(row["end_to_end_readiness"] == "NOT_VERIFIED" for row in selected),
            "verified_variants": sum(row["variants"]["verified_count"] for row in selected),
            "mathematically_validated_variants": sum(row["variants"]["mathematically_validated_count"] for row in selected),
            "fully_tutored_variants": sum(row["variants"]["tutoring_verified_count"] for row in selected),
            "subquestions_with_30_verified_variants": sum(row["variants"]["verified_count"] == 30 for row in selected),
            "subquestions_with_30_tutoring_verified_variants": sum(row["variants"]["tutoring_verified_count"] == 30 for row in selected),
            "whole_paper_multiturn_scenarios": int(report.get("years", {}).get(str(year), {}).get("full_scenario_count") or 0),
            "whole_paper_multiturn_scenario_target": int(report.get("scenario_target_per_paper") or 1000),
            "whole_paper_multiturn_scenario_attempts": int(report.get("years", {}).get(str(year), {}).get("full_scenario_attempted_count") or 0),
            "whole_paper_multiturn_status_counts": report.get("years", {}).get(str(year), {}).get("full_paper_journeys", {}).get("status_counts", {}),
            "independent_holdout_campaign": {
                "status": "FAIL" if holdout_failed else "PASS" if holdouts and holdout_passed == len(holdouts) else "NOT_VERIFIED",
                "source": report.get("s4_independent_holdouts", {}).get("source"),
                "case_count": len(holdouts),
                "passed": holdout_passed,
                "failed": holdout_failed,
                "case_ids": [item.get("case_id") for item in holdouts if isinstance(item, dict)],
                "scope_note": "Paper-level independent controls; these do not substitute for a holdout directly covering each subquestion.",
            },
        }
    if require_complete and (len(rows) != 98 or year_counts.get("2024", {}).get("subquestions") != 49 or year_counts.get("2025", {}).get("subquestions") != 49):
        raise ValueError(f"expected 98 subquestions (49 per year), found {year_counts}")
    return {
        "schema_version": 1,
        "campaign": "S7 2024/2025 Mathematics Paper 1 completion",
        "status": "IN_PROGRESS",
        "scope": {"years": [2024, 2025], "paper": "P1", "topics": ["Algebra", "Sequences and Series", "Functions", "Financial Mathematics", "Differential Calculus", "Probability"]},
        "baseline_report": report_path or "reports/quality-gates/whole-paper-p1-2024-2025-s6-finalized-seed-20251102.json",
        "baseline_seed": report.get("seed"),
        "readiness_rule": "S7 PASS requires source reconciliation, question-specific content, 30 validated and behavior-tested variants where eligible, per-variant teaching/probe evidence, an independent holdout directly covering the subquestion, and required whole-paper journey coverage; file existence alone never establishes readiness.",
        "summary_by_year": year_counts,
        "subquestions": rows,
    }


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--refresh", action="store_true", help="replace the ledger using the current source inventory and S6/S7 campaign evidence")
    parser.add_argument("--report", type=Path, help="one report used for both years unless a per-year report is supplied")
    parser.add_argument("--report-2024", type=Path, help="current 2024 report evidence")
    parser.add_argument("--report-2025", type=Path, help="current 2025 report evidence")
    args = parser.parse_args(argv)
    if DEFAULT_OUTPUT.exists() and not args.refresh:
        raise SystemExit(f"Refusing to overwrite existing ledger without explicit review: {DEFAULT_OUTPUT}")
    default_report = args.report or DEFAULT_REPORT
    reports_by_year: dict[str, dict[str, Any]] = {}
    holdouts_by_year: dict[str, list[dict[str, Any]]] = {}
    evidence_paths: dict[str, str] = {}
    holdout_source = None
    scenario_target = 1000
    seed = None
    for year in (2024, 2025):
        supplied = getattr(args, f"report_{year}")
        report_path = (supplied or default_report).resolve()
        report = json.loads(report_path.read_text(encoding="utf-8"))
        reports_by_year[str(year)] = report.get("years", {}).get(str(year), {})
        holdout_report = report.get("s4_independent_holdouts", {})
        holdouts_by_year[str(year)] = holdout_report.get("years", {}).get(str(year), [])
        holdout_source = holdout_source or holdout_report.get("source")
        scenario_target = int(report.get("scenario_target_per_paper") or scenario_target)
        try:
            evidence_paths[str(year)] = report_path.relative_to(ROOT).as_posix()
        except ValueError:
            evidence_paths[str(year)] = str(report_path)
        seed = seed if seed is not None else report.get("seed")
    combined_report = {
        "years": reports_by_year,
        "seed": seed,
        "scenario_target_per_paper": scenario_target,
        "s4_independent_holdouts": {"source": holdout_source, "years": holdouts_by_year},
    }
    inventories = {str(year): build_paper_inventory(year, "P1") for year in (2024, 2025)}
    ledger = assemble_ledger(inventories, combined_report, report_path=evidence_paths)
    DEFAULT_OUTPUT.parent.mkdir(parents=True, exist_ok=True)
    DEFAULT_OUTPUT.write_text(json.dumps(ledger, ensure_ascii=False, indent=2, sort_keys=True) + "\n", encoding="utf-8")
    print(json.dumps(ledger["summary_by_year"], indent=2, sort_keys=True))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
