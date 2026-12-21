"""Second catalogue-backed typed-evidence batch. No year-specific wiring."""
from __future__ import annotations

from math import gcd, isqrt
import re

from .presentation_evidence import Assessment, Status

RULES = (
    "PR_CHECK_004", "PR_GEN_011", "PR_CALC_014", "PR_CHECK_009",
    "PR_FUNC_002", "PR_TRIG_014", "PR_TRIG_008", "PR_PROB_013",
    "PR_ALG_005", "PR_SEQ_002", "PR_DBE_009", "PR_ALG_013", "PR_AGEO_015",
    "PR_FUNC_001",
)
# These catalogue identities describe the same observed event; deliver one
# learner-facing correction but preserve separate evidence states.
FEEDBACK_GROUP = {
    "PR_CHECK_004": "PR_FIN_009",
    "PR_CALC_014": "PR_GEN_011",
    "PR_CHECK_009": "PR_GEN_011",
    "PR_ALG_013": "simplify_surd",
    "PR_AGEO_015": "simplify_surd",
}

NUMBER = r"[+-]?\d+(?:[.,]\d+)?(?:\s*/\s*[1-9]\d*)?"
LABEL = r"(?:[A-Za-z][A-Za-z_0-9]*\s*=\s*)?"
UNIT = r"(?:mm|cm|km|m|kg|g|s|min|seconds?|minutes?|hours?|units?)(?:(?:\^?[23])|[²³])?(?:\s*/\s*(?:s|h|min))?"
SCALAR = re.compile(r"\s*" + LABEL + NUMBER + r"\s*", re.I)
MEASURE = re.compile(r"\s*" + LABEL + NUMBER + r"\s*(" + UNIT + r")\s*", re.I)
ANGLE = re.compile(r"\s*" + LABEL + NUMBER + r"\s*(?:°|degrees?|deg)\s*", re.I)
ASYMPTOTE = re.compile(r"\s*(?:[xy]\s*=\s*)" + NUMBER + r"\s*", re.I)
SURD = re.compile(r"\s*" + LABEL + r"(?:[+-]?\d+\s*\*?\s*)?(?:sqrt\(\s*(\d+)\s*\)|√\s*(\d+))\s*", re.I)


def result(rule, condition, evidence=""):
    return Assessment(rule, Status.NOT_ASSESSABLE if condition is None else
                      Status.TRIGGERED if condition else Status.NOT_TRIGGERED,
                      evidence if condition is not None else "")


def _units(prompt, expected, final):
    # A scalar with a unit in the indexed memo alone is insufficient when
    # the actual task is a dimensionless equation (or the source is ambiguous).
    if not re.search(r"\b(?:length|distance|area|volume|perimeter|circumference|radius|diameter|height|width|depth|speed|velocity|mass|weight|time|duration|measurement|units?)\b", prompt) and not re.search(r"\b(?:mm|cm|km|kg|seconds?|minutes?|hours?)\b", prompt):
        return None
    if not MEASURE.fullmatch(expected):
        return None
    if MEASURE.fullmatch(final):
        return False  # presence, not mathematical unit correctness
    if SCALAR.fullmatch(final):
        return True
    return None


def _asymptote(prompt, expected, final):
    if "asymptote" not in prompt or not ASYMPTOTE.fullmatch(expected):
        return None
    return False if ASYMPTOTE.fullmatch(final) else True if SCALAR.fullmatch(final) and "=" not in final else None


def _angle(skill, prompt, expected, final):
    if "trig" not in skill or not ANGLE.fullmatch(expected) or not re.search(r"angle|solve|calculate|determine", prompt):
        return None
    return False if ANGLE.fullmatch(final) else True if SCALAR.fullmatch(final) else None


def _period(skill, prompt, expected, final):
    if "trig" not in skill or not re.search(r"\b(?:find|state|determine|write down|calculate|what is)\s+(?:the\s+)?period\b", prompt) or not (SCALAR.fullmatch(expected) or ANGLE.fullmatch(expected)):
        return None
    if SCALAR.fullmatch(final) or ANGLE.fullmatch(final):
        return False
    if re.search(r"\d\s*°?\s*(?:≤|<|<=)\s*x\s*(?:≤|<|<=)\s*[+-]?\d", final, re.I) or re.fullmatch(r"\s*[\[(]\s*[+-]?\d+\s*°?\s*[;,]\s*[+-]?\d+\s*°?\s*[\])]\s*", final):
        return True
    return None


def _prob_form(context, prompt, final):
    if not context:
        return None
    text = re.sub(r"^\s*[Pp](?:\([^()]+\))?\s*=\s*", "", final).strip()
    form = None
    fraction = re.fullmatch(r"([+-]?\d+)\s*/\s*([1-9]\d*)", text)
    if fraction:
        form = "fraction"
    elif re.fullmatch(r"[+-]?\d+(?:[.,]\d+)?\s*%", text):
        form = "percentage"
    elif re.fullmatch(r"[+-]?\d+(?:[.,]\d+)?", text):
        form = "decimal"
    if not form:
        return None
    requirements = []
    if re.search(r"\b(?:as|in)\s+(?:a\s+)?(?:simplified\s+|simplest\s+)?fraction\b", prompt):
        requirements.append("fraction")
    if re.search(r"\b(?:as|in)\s+(?:a\s+)?percentage\b", prompt):
        requirements.append("percentage")
    if re.search(r"\b(?:as|in)\s+(?:a\s+)?decimal\b|\bdecimal places\b", prompt):
        requirements.append("decimal")
    if len(set(requirements)) > 1:
        return None
    if requirements and form != requirements[0]:
        return True
    if fraction:
        return gcd(abs(int(fraction[1])), int(fraction[2])) > 1
    return False if requirements else None


def _connector(prompt, expected, final):
    # Only disjoint inequalities explicitly joined by 'or', not two roots,
    # prose, or a legitimate chained/intersection interval.
    term = r"x\s*(?:<=|>=|≤|≥|<|>)\s*" + NUMBER
    split = re.fullmatch(r"\s*(" + term + r")\s+or\s+(" + term + r")\s*", expected, re.I)
    got = re.fullmatch(r"\s*(" + term + r")\s+(or|and)\s+(" + term + r")\s*", final, re.I)
    if not split or not got:
        return None
    norm = lambda s: re.sub(r"\s+", "", s.lower().replace("≤", "<=").replace("≥", ">="))
    if {norm(split[1]), norm(split[2])} != {norm(got[1]), norm(got[3])}:
        return None
    return got[2].lower() == "and"


def _general_term(skill, prompt, expected, final):
    if "sequence" not in skill or not re.search(r"\bgeneral term\b", prompt) or not re.match(r"\s*T_?n\s*=", expected, re.I):
        return None
    if re.match(r"\s*T_?n\s*=\s*.+", final, re.I):
        return False
    # An alternate named sequence may be legitimate. Only an unlabeled
    # explicit formula in n establishes the omission.
    if re.fullmatch(r"[\dnN+*/^() .\-]+", final) and re.search(r"\bn\b|\dn|n\d|n\^", final, re.I) and "=" not in final:
        return True
    return None


def _explicit_surd(prompt, expected, final):
    if not re.search(r"\b(?:leave|give|express|write)\b[^.?!]{0,50}\b(?:surd|exact) form\b", prompt) or not re.search(r"sqrt\(|√", expected, re.I):
        return None
    if SURD.fullmatch(final):
        return False
    if re.fullmatch(r"\s*" + LABEL + r"[+-]?\d+[.,]\d+\s*", final):
        return True
    return None


def _simplification(topic, prompt, expected, final):
    if not topic or not re.search(r"sqrt\(|√", expected, re.I) or re.search(r"decimal places|round to|nearest", prompt):
        return None
    m = SURD.fullmatch(final)
    if not m:
        return None
    value = int(m[1] or m[2])
    # Bounded exact factorisation to avoid excessive work on arbitrary input.
    if value < 1 or value > 1_000_000:
        return None
    return value == 1 or any(value % (n*n) == 0 for n in range(2, isqrt(value)+1))


def _domain_range(prompt, expected, lines):
    if not ("domain" in prompt and "range" in prompt and re.search(r"\bdomain\b", expected, re.I) and re.search(r"\brange\b", expected, re.I)):
        return None
    labelled_domain = any(re.search(r"\bdomain\s*[:=]", ln, re.I) for ln in lines)
    labelled_range = any(re.search(r"\brange\s*[:=]", ln, re.I) for ln in lines)
    if not (labelled_domain and labelled_range):
        return None
    return any(re.search(r"\bdomain\s*[:=]", ln, re.I) and re.search(r"\brange\s*[:=]", ln, re.I) for ln in lines)


def assess_batch2(skill, prompt, expected, lines, final, probability_context, money):
    unit = _units(prompt, expected, final)
    outcomes = (
        result("PR_CHECK_004", None if money.status == Status.NOT_ASSESSABLE else money.status == Status.TRIGGERED, final),
        result("PR_GEN_011", unit, final),
        result("PR_CALC_014", unit if "calculus" in skill or skill.startswith("calc.") else None, final),
        result("PR_CHECK_009", unit, final),
        result("PR_FUNC_002", _asymptote(prompt, expected, final), final),
        result("PR_TRIG_014", _angle(skill, prompt, expected, final), final),
        result("PR_TRIG_008", _period(skill, prompt, expected, final), final),
        result("PR_PROB_013", _prob_form(probability_context, prompt, final), final),
        result("PR_ALG_005", _connector(prompt, expected, final), final),
        result("PR_SEQ_002", _general_term(skill, prompt, expected, final), final),
        result("PR_DBE_009", _explicit_surd(prompt, expected, final), final),
        result("PR_ALG_013", _simplification("algebra" in skill, prompt, expected, final), final),
        result("PR_AGEO_015", _simplification("analytical_geom" in skill or "ageo" in skill, prompt, expected, final), final),
        result("PR_FUNC_001", _domain_range(prompt, expected, lines), "\n".join(lines)),
    )
    assert tuple(r.rule_id for r in outcomes) == RULES
    return outcomes
