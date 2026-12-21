"""Evidence-based presentation checks, independent of examination year.

Initial batch: explicit probability bounds and requested decimal precision.
No changes to marks or legacy matcher. Unknown evidence stays unassessed.
"""
from dataclasses import dataclass
from decimal import Decimal
from enum import Enum
import re

class Status(str, Enum):
    TRIGGERED = "triggered"
    NOT_TRIGGERED = "not_triggered"
    NOT_ASSESSABLE = "not_assessable"

@dataclass(frozen=True)
class Assessment:
    rule_id: str
    status: Status
    evidence: str = ""

def assess_probability(final_answer: str, *, is_probability: bool = False) -> Assessment:
    rid = "PR_PROB_014"
    if not is_probability:
        return Assessment(rid, Status.NOT_ASSESSABLE)
    match = re.fullmatch(r"\s*(?:[Pp](?:\([^()]+\))?\s*=\s*)?([+-]?\d+(?:[.,]\d+)?)(\s*%|\s*/\s*\d+)?\s*", final_answer)
    if not match:
        return Assessment(rid, Status.NOT_ASSESSABLE)
    if re.search(r",\d{3}$", match[1]):
        return Assessment(rid, Status.NOT_ASSESSABLE)
    value = Decimal(match[1].replace(",", "."))
    suffix = (match[2] or "").strip()
    if suffix == "%":
        value /= 100
    elif suffix.startswith("/"):
        denominator = Decimal(suffix[1:].strip())
        if not denominator:
            return Assessment(rid, Status.NOT_ASSESSABLE)
        # Compare directly, avoiding rounded division.
        return Assessment(rid, Status.TRIGGERED if value > denominator else Status.NOT_TRIGGERED, final_answer)
    return Assessment(rid, Status.TRIGGERED if value > 1 else Status.NOT_TRIGGERED, final_answer)

def assess_money_precision(final_answer: str, *, requires_two_decimals: bool = False) -> Assessment:
    rid = "PR_FIN_009"
    if not requires_two_decimals:
        return Assessment(rid, Status.NOT_ASSESSABLE)
    match = re.fullmatch(r"\s*(?:[A-Za-z][A-Za-z_0-9]*\s*=\s*)?(?:[Rr]\s*)?[+-]?(?:\d+|\d{1,3}(?:[ \u202f\u00a0]\d{3})+)(?:[.,](\d+))?\s*", final_answer)
    if not match or re.search(r",\d{3}$", final_answer.strip()):
        return Assessment(rid, Status.NOT_ASSESSABLE)
    return Assessment(rid, Status.NOT_TRIGGERED if len(match[1] or "") == 2 else Status.TRIGGERED, final_answer)
