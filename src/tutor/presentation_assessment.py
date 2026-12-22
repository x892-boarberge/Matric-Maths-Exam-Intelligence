"""Catalogue-bound advisory checks. No mathematical marks are changed.

Infers answer type only from the actual assessed prompt, skill and memo,
never the original anchor when assessing a generated variant.
"""
from __future__ import annotations

from csv import DictReader
from dataclasses import asdict
from functools import lru_cache
from pathlib import Path
import re

from .presentation_evidence import Status, assess_probability, assess_money_precision
from .presentation_batch2 import RULES, FEEDBACK_GROUP, assess_batch2

from .presentation_batch3 import RULES as RULES3, FEEDBACK_GROUP as GROUP3, assess_batch3

from .presentation_batch4 import RULES as RULES4, FEEDBACK_GROUP as GROUP4, assess_batch4

SUPPORTED_RULES = ("PR_PROB_014", "PR_FIN_009") + RULES + RULES3 + RULES4
FEEDBACK_GROUP = {**FEEDBACK_GROUP, **GROUP3, **GROUP4}
CATALOGUE = Path(__file__).resolve().parents[2] / "data/processed/tutor/presentation_rules_v1.csv"


@lru_cache(maxsize=1)
def catalogue():
    with CATALOGUE.open(encoding="utf-8-sig", newline="") as stream:
        return {row["rule_id"]: row for row in DictReader(stream)}


def assess_presentation(skill_id: str, prompt: str, expected: str, lines: list[str]) -> dict:
    """Return three-state evidence, with unimplemented rules explicitly counted."""
    final = next((str(line).strip() for line in reversed(lines) if str(line).strip()), "")
    skill = str(skill_id).lower()
    question = str(prompt).lower()
    # Counting and probability frequently share a skill/topic. A mere mention
    # of probability in a scenario does not establish the requested quantity.
    asks_probability = bool(re.search(
        r"\b(?:find|calculate|determine|give|write down|what is|work out)\s+(?:the\s+)?probability\b",
        question,
    ))
    explicit_probability = bool(re.match(r"\s*[Pp](?:\([^()]+\))?\s*=", final))
    memo_probability = bool(re.match(r"\s*[Pp](?:\([^()]+\))?\s*=", str(expected)))
    prob_context = asks_probability or (
        ("prob" in skill) and (explicit_probability or memo_probability)
        and not re.search(r"\b(?:calculate|determine|find)\s+(?:the\s+)?number of\b|\bhow many\b", question)
    )
    # R is memo evidence of a monetary answer. Do not assume every finance
    # task (e.g. interest rates, number of instalments) is a money answer.
    money_context = bool(re.fullmatch(
        r"\s*(?:[A-Za-z][A-Za-z_0-9]*\s*=\s*)?R\s*[+-]?[\d\s.,]+\s*", str(expected), re.IGNORECASE
    )) or bool(re.search(
        r"\b(?:round|give|express|write)\b[^.?!\n]{0,70}\b(?:money|rand|currency)\b[^.?!\n]{0,50}\b(?:two|2) decimal",
        question,
    ))
    results = (
        assess_probability(final, is_probability=prob_context),
        assess_money_precision(final, requires_two_decimals=money_context),
    )
    results += assess_batch2(skill, question, str(expected), list(map(str, lines)), final, prob_context, results[1])
    results += assess_batch3(skill, question, str(expected), list(map(str, lines)), final)
    results += assess_batch4(skill, question, str(expected), list(map(str, lines)), final)
    rows = catalogue()
    assessments = []
    feedback = []
    delivered_groups = set()
    for assessment in results:
        row = asdict(assessment)
        row["status"] = assessment.status.value
        assessments.append(row)
        if assessment.status == Status.TRIGGERED:
            advice = rows[assessment.rule_id]["advice"]
            group = FEEDBACK_GROUP.get(assessment.rule_id, assessment.rule_id)
            if group not in delivered_groups and advice not in feedback:
                feedback.append(advice)
                delivered_groups.add(group)
    return {
        "version": 1,
        "assessments": assessments,
        "feedback": feedback,
        "other_rules_not_assessed": len(rows) - len(results),
        "marking_effect": "none",
    }


def append_feedback(message: str, assessment: dict) -> str:
    """Append each catalogue advice once, separately from mathematical marking."""
    for advice in assessment["feedback"]:
        if advice.casefold() not in message.casefold():
            message += "\nPresentation: " + advice
    return message
