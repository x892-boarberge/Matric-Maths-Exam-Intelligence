"""Localize evidence for an already-confirmed native working diagnosis.

These functions do not create misconception IDs or judge marks. A span is
only reported if the same existing explicit-work predicate reproduces the
same rule AND misconception on the original prompt and submitted lines.
A span is an evidence location, not proof of a learner's mental state or
necessarily the earliest mathematical error. No LLM or database is used.
"""
from . import diagnosis as native

# The native detectors already encode source scope and applicability. Keep
# the localization adapter separate from protected assessment logic.
_WORK_DETECTORS = (
    native._diagnose_2024_p1_q1_work, native._diagnose_2024_p1_q2_work,
    native._diagnose_2024_p1_q3_work, native._diagnose_2024_p1_q4_work,
    native._diagnose_2024_p1_q5_work, native._diagnose_2024_p1_q6_work,
    native._diagnose_2024_p1_q7_work, native._diagnose_2024_p1_q8_work,
    native._diagnose_2024_p1_q9_work, native._diagnose_2024_p1_q10_q11_work,
    native._diagnose_2025_p1_q1_work, native._diagnose_2025_p1_q2_work,
    native._diagnose_2025_p1_q3_work, native._diagnose_2025_p1_q4_work,
    native._diagnose_2025_p1_q5_work, native._diagnose_2025_p1_q6_work,
    native._diagnose_2025_p1_q7_finance_work, native._diagnose_2025_p1_q8_work,
    native._diagnose_2025_p1_q9_work, native._diagnose_2025_p1_q10_work,
    native._diagnose_2025_p1_q11_work,
)


def locate(question_id, skill_id, prompt, lines, confirmed, *, expected=""):
    if not confirmed.misconception_id or not question_id or not lines or len(lines) > 100:
        return None

    if confirmed.rule_id == "D_STAT_EXPLICIT_COEFFICIENT_SWAP":
        from .statistical_work_evidence import swap_evidence
        return swap_evidence(skill_id, prompt, expected, lines)

    def same(candidate):
        return (candidate is not None and candidate.misconception_id == confirmed.misconception_id
                and candidate.rule_id == confirmed.rule_id)

    detectors = (*_WORK_DETECTORS,
                 lambda q, work, prompt: native._diagnose_finance_p1_q7_1_work(
                     q, work, prompt, skill_id=skill_id),
                 lambda q, work, prompt: native._diagnose_2024_p1_q12_work(
                     q, "\n".join(work), work, prompt),
                 lambda q, work, prompt: native._diagnose_2025_p1_q8_2_1_work(
                     q, expected, "\n".join(work), work),
                 lambda q, work, prompt: native._diagnose_inverse_visible_work(
                     q, work, prompt, expected_answer=expected, learner_response="\n".join(work)))
    def replay(detector, work):
        try:
            return same(detector(question_id, work, prompt))
        except (ValueError, TypeError, IndexError, ArithmeticError):
            # A narrowed window may not contain all inputs to the original
            # detector. Do not break assessment or invent evidence.
            return False
    for detector in detectors:
        if not replay(detector, lines):
            continue
        # Prefer a small contiguous evidence window; never insert fabricated
        # lines or run the general answer matcher on an incomplete prefix.
        # Bound replay cost; if supporting evidence is farther apart, abstain.
        for width in range(1, min(len(lines), 6) + 1):
            for start in range(len(lines) - width + 1):
                end = start + width
                span = lines[start:end]
                if replay(detector, span):
                    return {"line_number": start + 1, "line_end": end,
                            "quote": "\n".join(span), "location_kind": "confirmed_evidence_span"}
    return None
