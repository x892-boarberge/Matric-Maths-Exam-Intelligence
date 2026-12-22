"""Year-independent, narrowly scoped presentation predicates.

Omission checks require a prompt that actually requests the missing feature
and a memo that demonstrates it. A naked number/prose or an ambiguous
representation abstains. These are learner-facing advisory checks, not
additional mark criteria or new misconception IDs.
"""
from fractions import Fraction
import re

from .presentation_batch2 import result, SCALAR

RULES = (
    "PR_ALG_006", "PR_ALG_012", "PR_ALG_018", "PR_SEQ_006", "PR_SEQ_008",
    "PR_SEQ_011", "PR_SEQ_014", "PR_FUNC_003", "PR_FUNC_013", "PR_FIN_003",
    "PR_CALC_003", "PR_CALC_005", "PR_CALC_007", "PR_PROB_005",
    "PR_AGEO_009", "PR_TRIG_005", "PR_STAT_002", "PR_STAT_003",
    "PR_STAT_004", "PR_CHECK_002", "PR_CHECK_007", "PR_CHECK_010",
    "PR_DBE_004", "PR_DBE_005",
)
FEEDBACK_GROUP = {"PR_CHECK_007": "PR_ALG_012"}

NUM = r"[+-]?\d+(?:\.\d+)?(?:\s*/\s*[1-9]\d*)?"
ASSIGN = re.compile(r"\s*([A-Za-z][A-Za-z_0-9]*)\s*=\s*(" + NUM + r")\s*")
XY = re.compile(r"\(\s*" + NUM + r"\s*[;,]\s*" + NUM + r"\s*\)")


def assignments(text):
    """Only complete numerical assignments, with unambiguous separators."""
    parts = re.split(r"\s*(?:\bor\b|;|,|\band\b)\s*", text.strip(), flags=re.I)
    out = {}
    for part in parts:
        m = ASSIGN.fullmatch(part)
        if not m:
            return None
        try:
            val = Fraction(re.sub(r"\s+", "", m[2]))
        except (ValueError, ZeroDivisionError):
            return None
        out.setdefault(m[1].lower(), set()).add(val)
    return out or None


def _roots(text):
    a = assignments(text)
    return a.get("x") if a and set(a) == {"x"} else None


def _ineq(prompt, expected, final):
    if "inequalit" not in prompt or not re.search(r"[<>≤≥]", expected):
        return None
    if re.search(r"\b(?:set|interval) notation\b", prompt):
        if re.search(r"\binterval notation\b", prompt) and re.fullmatch(r"[\[(].+[,;].+[\])]", final):
            return False
        if re.search(r"\bset notation\b", prompt) and re.fullmatch(r"\{.+[|:].+\}", final):
            return False
        if re.search(r"[<>≤≥]", final) and re.search(r"\bx\b", final, re.I):
            return True
        return None
    if re.search(r"[<>≤≥]", final) and re.search(r"\bx\b", final, re.I):
        return False
    if _roots(final):
        return True
    return None


def _extraneous(prompt, expected, lines, final):
    # Only explicit squaring of an equation and an additional retained root
    # that is not in the memo. Do not infer extraneous roots from a negative
    # number, a square-root symbol alone or an incomplete pair.
    if not re.search(r"\bsolve\b", prompt) or not any(re.search(r"\bsquar(?:e|ed|ing)\s+(?:both\s+sides|the\s+equation)\b", x, re.I) for x in lines):
        return None
    wanted, given = _roots(expected), _roots(final)
    if not wanted or not given or not wanted <= given:
        return None
    return bool(given - wanted)


def _eq_labels(prompt, expected, lines):
    if not re.search(r"\blabel\s+(?:the\s+)?(?:two\s+)?equations\b", prompt):
        return None
    eqs = [x for x in lines if re.search(r"\bx\b",x,re.I) and re.search(r"\by\b",x,re.I) and "=" in x]
    if len(eqs) < 2:
        return None
    labels = [bool(re.search(r"(?:^\s*\([12]\)|\([12]\)\s*$|\bequation\s+[12]\b)",x,re.I)) for x in eqs[:2]]
    return not all(labels)


def _convergence(prompt, expected, final):
    if not re.search(r"\b(?:state|give|write|determine)\b[^.?!]{0,60}\bcondition\b[^.?!]{0,30}\bconverg", prompt):
        return None
    compact = lambda x: re.sub(r"\s+", "", x.lower()).replace("−","-")
    accepted = {"-1<r<1", "|r|<1", "abs(r)<1", "1>r>-1"}
    if compact(expected) not in accepted:
        return None
    value = compact(final)
    if value in accepted:
        return False
    if value in {"r<1", "r>-1", "r<=1", "r≤1", "|r|<=1", "|r|≤1"}:
        return True
    return None


def _sigma_expand(prompt, expected, lines, final):
    if not re.search(r"\bexpand\b[^.?!]{0,60}(?:sigma|summation|series|sum|Σ|∑)", prompt, re.I):
        return None
    if not re.search(r"\d\s*\+\s*\d", expected):
        return None
    if any(re.search(r"\d\s*\+\s*\d", line) for line in lines):
        return False
    if re.search(r"(?:∑|Σ|\bsum\s*[_({])", final,re.I):
        return True
    return None


def _finite_infinite(prompt, expected, final):
    if not re.search(r"sum\s+(?:to\s+)?infinity|infinite\s+(?:geometric\s+)?series", prompt):
        return None
    compact = re.sub(r"\s+", "", final.lower())
    if re.search(r"s_?(?:inf|∞)=a/\(1-r\)",compact):
        return False
    if re.search(r"s_?n=a\(1-r\^\(?n\)?\)/\(1-r\)",compact):
        return True
    return None


def _recursive(prompt, expected, lines):
    if not re.search(r"\b(?:recursive|recurrence)\b", prompt):
        return None
    initial = re.compile(r"\bt_?1\s*=", re.I)
    recurrence = re.compile(r"\bt_?\(?n\s*\+\s*1\)?\s*=|\bt_?n\s*=.*t_?\(?n\s*-\s*1", re.I)
    memo = expected.replace("{","").replace("}","")
    if not initial.search(memo) or not recurrence.search(memo):
        return None
    working = "\n".join(lines).replace("{","").replace("}","")
    return not bool(initial.search(working)) if recurrence.search(working) else None


def _intercepts(prompt, expected, final):
    if not ("intercept" in prompt and re.search(r"\bcoordinates?\b",prompt) and XY.search(expected)):
        return None
    if XY.search(final):
        return False
    if SCALAR.fullmatch(final) or assignments(final):
        return True
    return None


def _asymptote_label(prompt, expected, final):
    if not re.search(r"\b(?:name|identify|label)\b[^.?!]{0,45}\basymptote",prompt):
        return None
    if not re.search(r"\b(?:vertical|horizontal)\b",expected,re.I):
        return None
    if re.search(r"\b(?:vertical|horizontal)\b",final,re.I):
        return False
    if re.fullmatch(r"[xy]\s*=\s*"+NUM, final,re.I):
        return True
    return None


def _periodic_rate(prompt, lines):
    nominal = re.search(r"(\d+(?:\.\d+)?)\s*%\s*(?:per annum|p\.?a\.?|annually)",prompt)
    frequency = next((m for phrase,m in [("compounded monthly",12),("compounded quarterly",4),("compounded half-yearly",2)] if phrase in prompt),None)
    if not nominal or not frequency:
        return None
    rates = []
    for line in lines:
        m=re.fullmatch(r"\s*i\s*=\s*(\d+(?:\.\d+)?)\s*(%)?\s*",line,re.I)
        if m:
            rates.append(Fraction(m[1])/(100 if m[2] else 1))
    if not rates:
        return None
    annual = Fraction(nominal[1])/100
    if rates[-1]==annual/frequency:
        return False
    return True if annual and rates[-1]==annual else None


def _derivative(prompt, expected, final):
    if not re.search(r"\b(?:find|determine|calculate|write down)\b[^.?!]{0,45}(?:derivative|[fg]'\s*\(x\))",prompt):
        return None
    label = re.compile(r"[fg][′']\s*\(x\)\s*=",re.I)
    if not label.search(expected):
        return None
    if label.search(final):
        return False
    if re.fullmatch(r"[0-9x+*/().^\s-]+",final,re.I) and "x" in final.lower():
        return True
    return None


def _nature(prompt, expected, final):
    if not re.search(r"\b(?:nature|classify)\b[^.?!]{0,50}\b(?:turning|stationary|critical)\s+point",prompt):
        return None
    kind = re.compile(r"\b(?:local\s+)?(?:max(?:imum)?|min(?:imum)?|neither|stationary inflection)\b",re.I)
    if not kind.search(expected):
        return None
    if kind.search(final):
        return False
    if XY.search(final) or assignments(final) or re.search(r"[fg][′']{2}\s*\(.*\)\s*[<>]",final):
        return True
    return None


def _concavity(prompt, expected, final):
    if "concav" not in prompt or not re.search(r"concave\s+(?:up|down)|concavity\s+(?:up|down)",expected,re.I):
        return None
    if re.search(r"concave\s+(?:up|down)|concavity\s+(?:up|down)",final,re.I):
        return False
    return True if re.search(r"[fg][′']{2}\s*\(.*\)\s*[<>]", final) else None


def _exclusive(prompt, expected, final):
    # Only affirmative mutual-exclusion tasks with an explicit intersection
    # check in the requested justification; a bare yes/no question is not enough.
    if "mutually exclusive" not in prompt or not re.search(r"\b(?:show|justify|prove|explain)\b", prompt):
        return None
    intersection = re.compile(r"p\s*\([^()]+(?:∩|\band\b)[^()]+\)\s*=\s*0(?:\.0+)?(?![\d.])", re.I)
    if not intersection.search(expected):
        return None
    if intersection.search(final):
        return False
    if re.fullmatch(r"\s*(?:yes[,.; ]*)?(?:the events are )?mutually exclusive[.!]?", final, re.I):
        return True
    return None


def _line_form(prompt, expected, final):
    if not re.search(r"\b(?:equation|line)\b",prompt) or not re.search(r"\b(?:in|the)\s+(?:the\s+)?form\s+y\s*=\s*mx\s*\+\s*c",prompt):
        return None
    if not re.match(r"\s*y\s*=",expected,re.I):
        return None
    if re.fullmatch(r"\s*y\s*=\s*[^=]+",final,re.I):
        return False
    if re.fullmatch(r"[0-9xy+*/().=\s-]+",final,re.I) and re.search(r"\by\b|\dy",final,re.I) and "=" in final:
        return True
    return None


def _interval(prompt, expected, final):
    m=re.search(r"("+NUM+r")\s*°?\s*(≤|<=|<)\s*x\s*(≤|<=|<)\s*("+NUM+r")\s*°?",prompt)
    if not m:
        return None
    def values(s):
        return _roots(re.sub(r"°|\bdeg(?:rees?)?\b","",s,flags=re.I))
    wanted, given=values(expected),values(final)
    if not wanted or not given:
        return None
    lo,hi=Fraction(m[1].replace(" ","")),Fraction(m[4].replace(" ",""))
    if lo>hi or any(v<lo or v>hi or (v==lo and m[2]=="<") or (v==hi and m[3]=="<") for v in wanted):
        return None
    return any(v<lo or v>hi or (v==lo and m[2]=="<") or (v==hi and m[3]=="<") for v in given)


def _reg_round(prompt, expected, lines):
    m=re.search(r"\b(?:correct|round(?:ed)?|giv(?:e|ing)(?:\s+a\s+and\s+b)?)\s+to\s+(\d|two|three|one)\s+decimal places?\b",prompt)
    if not m or not re.search(r"regression|coefficient|least[- ]squares",prompt):
        return None
    def coeff(s):
        return {k.lower(): v for k,v in re.findall(r"\b([ab])\s*=\s*([+-]?\d+(?:\.\d+)?)",s,re.I)}
    from .statistical_work_evidence import coefficients
    if set(coeff(expected))!={"a","b"} and coefficients(expected) is None:
        return None
    observed=coeff("\n".join(lines))
    if set(observed)!={"a","b"}:
        return None
    n={"one":1,"two":2,"three":3}.get(m[1],int(m[1]) if m[1].isdigit() else 0)
    return any(len(v.partition(".")[2])!=n for v in observed.values())


def _reg_form(prompt, expected, final):
    if "regression" not in prompt or not re.search(r"\bform\s+(?:ŷ|y_hat|y)\s*=\s*a\s*\+\s*bx",prompt):
        return None
    if not re.match(r"\s*(?:ŷ|y_hat|y)\s*=",expected,re.I):
        return None
    if re.fullmatch(r"\s*(?:ŷ|y_hat|y)\s*=\s*[+-]?\d+(?:\.\d+)?\s*[+-]\s*\d+(?:\.\d+)?\s*x\s*",final,re.I):
        return False
    if re.fullmatch(r"\s*(?:ŷ|y_hat|y)\s*=\s*[+-]?\d+(?:\.\d+)?\s*x\s*[+-]\s*\d+(?:\.\d+)?\s*",final,re.I):
        return True
    return None


def _correlation(prompt,expected,final):
    if "correlation" not in prompt or not re.search(r"interpret|describe|comment",prompt):
        return None
    strength=re.compile(r"\b(?:strong|weak|moderate|perfect)\b",re.I)
    direction=re.compile(r"\b(?:positive|negative)\b",re.I)
    if not (strength.search(expected) and direction.search(expected)):
        return None
    s,d=bool(strength.search(final)),bool(direction.search(final))
    return not (s and d) if s or d else None


def _show_that(prompt,expected,final):
    if "show that" not in prompt:
        return None
    a,b=assignments(expected),assignments(final)
    if not a or not b or set(a)!=set(b):
        return None
    return a!=b


def _single_root(prompt,expected,final):
    if not re.search(r"\bsolve\s+(?:for\s+)?x\b",prompt):
        return None
    a,b=_roots(expected),_roots(final)
    if not a or len(a)!=2 or not b or not b<=a:
        return None
    return len(b)==1


def assess_batch3(skill,prompt,expected,lines,final):
    from .learner_feedback import arithmetic_feedback, root_feedback
    extraneous=_extraneous(prompt,expected,lines,final)
    arith=arithmetic_feedback(lines)
    from .learner_feedback import _compact
    explicit_integer_calculation = any(re.fullmatch(r"[+-]?\d{1,12}[+*-][+-]?\d{1,12}=[+-]?\d{1,24}", _compact(line)) for line in lines)
    root=root_feedback(prompt,expected,lines)
    # A sign error in a root is not necessarily a sign flip while moving
    # terms. Require the immediately preceding linear isolation step.
    sign_flip = None
    if root and root["heading"] == "Sign error in the root":
        i = root["line_number"]
        if i > 1 and re.fullmatch(r"x[+-]\d+=0", _compact(lines[i-2]), re.I):
            sign_flip = True
    if sign_flip is None and _roots(expected) and _roots(final) == _roots(expected):
        sign_flip = False
    outcomes = {
        "PR_ALG_006": _ineq(prompt,expected,final) if "algebra" in skill else None,
        "PR_ALG_012": extraneous if "algebra" in skill else None,
        "PR_ALG_018": _eq_labels(prompt,expected,lines) if "algebra" in skill else None,
        "PR_SEQ_006": _convergence(prompt,expected,final) if "seq" in skill else None,
        "PR_SEQ_008": _sigma_expand(prompt,expected,lines,final) if "seq" in skill else None,
        "PR_SEQ_011": _finite_infinite(prompt,expected,final) if "seq" in skill else None,
        "PR_SEQ_014": _recursive(prompt,expected,lines) if "seq" in skill else None,
        "PR_FUNC_003": _intercepts(prompt,expected,final) if "func" in skill else None,
        "PR_FUNC_013": _asymptote_label(prompt,expected,final) if "func" in skill else None,
        "PR_FIN_003": _periodic_rate(prompt,lines) if "fin" in skill else None,
        "PR_CALC_003": _derivative(prompt,expected,final) if "calc" in skill else None,
        "PR_CALC_005": _nature(prompt,expected,final) if "calc" in skill else None,
        "PR_CALC_007": _concavity(prompt,expected,final) if "calc" in skill else None,
        "PR_PROB_005": _exclusive(prompt,expected,final) if "prob" in skill else None,
        "PR_AGEO_009": _line_form(prompt,expected,final) if "analytical" in skill or "ageo" in skill else None,
        "PR_TRIG_005": _interval(prompt,expected,final) if "trig" in skill else None,
        "PR_STAT_002": _reg_round(prompt,expected,lines) if "stat" in skill else None,
        "PR_STAT_003": _reg_form(prompt,expected,final) if "stat" in skill else None,
        "PR_STAT_004": _correlation(prompt,expected,final) if "stat" in skill else None,
        "PR_CHECK_002": _show_that(prompt,expected,final),
        "PR_CHECK_007": extraneous,
        "PR_CHECK_010": True if arith else False if explicit_integer_calculation else None,
        "PR_DBE_004": sign_flip,
        "PR_DBE_005": _single_root(prompt,expected,final),
    }
    evidence={"PR_CHECK_010":arith["quote"] if arith else "",
              "PR_DBE_004":root["quote"] if root and root.get("quote") else ""}
    return tuple(result(rid,outcomes[rid],evidence.get(rid,"\n".join(lines) if rid in {"PR_FIN_003","PR_ALG_018","PR_SEQ_014","PR_ALG_012","PR_CHECK_007","PR_STAT_002"} else final)) for rid in RULES)
