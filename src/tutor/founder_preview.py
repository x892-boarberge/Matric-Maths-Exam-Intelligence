"""Read-only founder catalogue. Recorded pool status is not authorization."""
from collections import Counter
from functools import lru_cache
import json
from pathlib import Path
import re

from . import llm_config
from .question_loader import discover_papers, load_year_questions
from .question_scope import EXACT_QUESTION_RE

ROOT = Path(__file__).resolve().parents[2]
SUMMARY = ROOT / "reports/critical-remediation/all_paper_readiness_summary.json"
CATALOGUE = ROOT / "reports/critical-remediation/founder_research_catalogue.json"


@lru_cache(maxsize=1)
def readiness_snapshot():
    return json.loads(SUMMARY.read_text(encoding="utf-8"))


def papers():
    return [f"{year}_{paper}" for year, paper in discover_papers()]


def questions(paper):
    if not re.fullmatch(r"\d{4}_P[12]", paper) or paper not in papers():
        raise ValueError("Unknown paper")
    year, number = paper.split("_")
    problems = load_year_questions(int(year), paper=number)
    counts = Counter(p.problem_id for p in problems)
    statuses = {qid: status for status, ids in
                readiness_snapshot()["question_ids_by_status"].items() for qid in ids}
    result = []
    for p in problems:
        if counts[p.problem_id] != 1 or not EXACT_QUESTION_RE.fullmatch(p.problem_id):
            continue
        result.append({"question_id": p.problem_id, "topic": p.topic,
                       "skill_id": p.skill_id, "prompt": p.prompt,
                       "variant_snapshot": statuses.get(p.problem_id, "NOT_RECORDED")})
    return result


def research_catalogue():
    return json.loads(CATALOGUE.read_text(encoding="utf-8"))


def status(tier, synthetic):
    with llm_config.provider_scope(tier), llm_config.input_scope(
        "synthetic" if synthetic else "unapproved_learner"
    ):
        enabled = synthetic and llm_config.can_send("conversation")
        details = {"mode": "synthetic-coaching" if synthetic else "deterministic-baseline",
                   "hard_off": llm_config.is_forced_off(),
                   "coaching_configured": bool(enabled),
                   "tier": tier, "provider": llm_config.provider_name() if enabled else None,
                   "network_availability_verified": False,
                   "real_learner_data_allowed": False}
    with llm_config.provider_scope("research"), llm_config.input_scope("synthetic"):
        details["research_configured"] = synthetic and llm_config.can_send("research")
    return details


def historical_anchor(question_id):
    scope = EXACT_QUESTION_RE.fullmatch(question_id)
    if not scope:
        return None
    matches = [p for p in load_year_questions(int(scope["year"]), paper=scope["paper"])
               if p.problem_id == question_id]
    return matches[0] if len(matches) == 1 else None


def selected_variants(anchor):
    """A founder drill subset, never a release or a substitute for runtime approval."""
    import hashlib
    from .variant_pool_identity import verified_pool_path

    from . import founder_candidate_review
    if founder_candidate_review.enabled() and anchor.problem_id in founder_candidate_review.LINKED_REVIEW_SKILLS:
        return founder_candidate_review.linked_candidate_review(anchor)
    if founder_candidate_review.enabled() and anchor.problem_id in founder_candidate_review.EXAMINER_GP_SKILLS:
        return founder_candidate_review.examiner_gp_review(anchor)
    resolved = verified_pool_path(ROOT / "data/processed/tutor/variant_pools", anchor)
    if not resolved:
        from .founder_candidate_review import selected
        return selected(anchor)
    pool_path, items = resolved
    try:
        digest = hashlib.sha256(pool_path.read_bytes()).hexdigest()
        by_id = {item["variant_id"]: item for item in items}
        if len(by_id) != len(items):
            return None, []
        if len(items) == 10:
            return digest, items
        # Select only the already-audited retained IDs, and only from an
        # independently runtime-authorized unchanged pool. No staged bytes used.
        manifest = json.loads((SUMMARY.parent / "ten_variant_selection_manifest.json").read_text(encoding="utf-8"))
        record = manifest["selections"].get(anchor.problem_id, {})
        ids = record.get("retained_variant_ids", [])
        if (record.get("source_sha256") != digest or len(ids) != 10
                or len(set(ids)) != 10 or any(i not in by_id for i in ids)):
            return None, []
        return digest, [by_id[i] for i in ids]
    except (OSError, TypeError, ValueError, KeyError):
        return None, []


def variant_options(question_id):
    anchor = historical_anchor(question_id)
    if anchor is None:
        raise ValueError("unknown historical question")
    _, items = selected_variants(anchor)
    return [{"variant_id": item["variant_id"], "variant_set_id": item.get("variant_set_id"), "prompt": item["variant_question"]} for item in items]


def assess_variant_rehearsal(store, learner_id, session_id, anchor, digest, item, lines, attempt_id):
    """Native variant assessment, recorded as a founder-only audit event.

    No learner attempt, mastery, intervention effectiveness or independent
    assessment is inferred from this rehearsal.
    """
    from . import drill, slash_commands, teaching_objectives
    from .intervention_selector import select_intervention_with_source
    from .variant_assessment import assess_variant
    from .learner_feedback import build_feedback
    import hashlib

    if not isinstance(lines, list) or not 1 <= len(lines) <= 100:
        raise ValueError("a submission requires 1–100 working lines")
    if any(not isinstance(line, str) or len(line) > 4000 for line in lines):
        raise ValueError("invalid working line")
    if not isinstance(attempt_id, str) or not attempt_id.strip():
        raise ValueError("explicit attempt ID required")
    current_digest, items = selected_variants(anchor)
    if current_digest != digest or not any(v == item for v in items):
        raise PermissionError("variant is no longer authorized")
    plain = [drill._latex_to_plain(slash_commands.expand(line)) for line in lines]
    result = assess_variant(anchor, item, plain)
    d = result.diagnosis
    selection = select_intervention_with_source(d)[0] if d.misconception_id else None
    objective = teaching_objectives.find_for(d.misconception_id, question_id=anchor.problem_id) if d.misconception_id else None
    marking = result.marking or {}
    awarded, total = marking.get("awarded_marks", 0), marking.get("total_marks", 0)
    message = d.explanation if d.misconception_id else (
        "Full formative method." if result.method_complete else
        "Correct answer, but the complete method is not established." if result.answer_correct else
        "Check the variant-specific method.")
    feedback = build_feedback(item["variant_question"], result.expected_answer, plain, d, marking,
                              exact_answer=result.answer_correct, complete=result.method_complete,
                              variant=True, info=drill.misconception_info(d.misconception_id),
                              question_id=anchor.problem_id, skill_id=anchor.skill_id)
    from .founder_candidate_review import enabled as candidate_review_enabled
    candidate_review = candidate_review_enabled()
    response = {
        "candidate_review_only": candidate_review,
        "instruction": feedback,
        "step_diagnosis": [feedback] if feedback["line_number"] is not None else [],
        "attempt_id": attempt_id, "match": "MATCH" if result.method_complete else "PARTIAL" if awarded else "NO_MATCH",
        "method_assessed": bool(total), "mark": {"awarded": awarded, "total": total},
        "memo_steps": [{"index": s.get("index"), "desc": s.get("desc"), "marks": s.get("marks"),
                        "status": s.get("match_status")} for s in marking.get("steps", [])],
        "your_working": plain, "misconception_id": d.misconception_id,
        "misconception_info": drill.misconception_info(d.misconception_id),
        "diagnosis": message, "presentation": result.presentation,
        "intervention": {"intervention_pattern": selection.intervention_pattern,
                         "intervention_id": selection.n08_intervention_id,
                         "provenance": selection.provenance.value} if selection else None,
        "teaching_concept": (objective.get("lesson") or {}).get("concept") if objective else None,
        "tanaka_message": "Formative founder rehearsal only. " + message,
        "variant_id": item["variant_id"], "formative_only": True, "assessment_status": result.status,
        "independent_assessment": False,
    }
    audit = {"source_question_id": anchor.problem_id, "variant_id": item["variant_id"],
             "pool_sha256": digest, "prompt": item["variant_question"], "result": response,
             "rule_id": d.rule_id, "error_type": d.error_type.value,
             "synthetic_founder_rehearsal": True}
    event_id = "evt_founder_variant_" + hashlib.sha256(attempt_id.encode()).hexdigest()
    if not store.log_event(learner_id, anchor.skill_id, anchor.problem_id,
                           "FOUNDER_CANDIDATE_REVIEW" if candidate_review else "FOUNDER_VARIANT_REHEARSAL", json.dumps(audit, sort_keys=True),
                           session_id, event_id):
        raise ValueError("conflicting variant rehearsal identity")
    return response
