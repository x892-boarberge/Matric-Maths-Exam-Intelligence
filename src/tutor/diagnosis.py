"""Diagnosis rules — v1.1 base + v1.2 additive rules. Matching uses normalised text."""

from __future__ import annotations

import re
from pathlib import Path
from .answer_matcher import is_correct as _graceful_is_correct
from typing import Callable, Dict, List, Tuple

from .schemas import DiagnosisResult, ErrorType


def _norm(text: str) -> str:
    if text is None:
        return ""
    s = str(text).lower().strip()
    s = s.replace("θ", "theta").replace("Θ", "theta")
    s = s.replace("≥", ">=").replace("≤", "<=")
    s = s.replace("–", "-").replace("—", "-")
    s = s.replace("**", "^")  # v1.2
    s = s.replace("0r", " or ")
    s = s.replace("ror", " or ")
    s = re.sub(r"\bor(\d)", r"or \1", s)
    s = re.sub(r"(\d)or\b", r"\1 or", s)
    s = re.sub(r"\b(sin|cos|tan|cot|sec|csc)(theta|x|\()", r"\1 \2", s)
    s = re.sub(r"\s+", " ", s)
    s = re.sub(r"\bor(\d)", r"or \1", s)   # v1.2: or3 -> or 3
    s = re.sub(r"(\d)or\b", r"\1 or", s)
    s = re.sub(r"\s*=\s*", "=", s)
    s = re.sub(r"\s*>\s*=\s*", ">=", s)
    s = re.sub(r"\s*<\s*=\s*", "<=", s)
    s = re.sub(r"\s*\+\s*", "+", s)
    s = re.sub(r"\s*-\s*", "-", s)
    s = re.sub(r"\s+or\s+", " or ", s)
    s = re.sub(r"\s*\(\s*", "(", s)
    s = re.sub(r"\s*\)\s*", ")", s)
    s = re.sub(r"\s*\*\s*", "*", s)
    s = re.sub(r"\s*\^\s*", "^", s)
    return s.strip()

def _is_correct(response: str, expected: str) -> bool:
    return _graceful_is_correct(response, expected)
# ----- v1.1 predicates -----

def _extract_roots(text):
    """Extracts all numbers, ignoring the 'x =' or 'or' text."""
    text = _norm(text)
    nums = re.findall(r"[-+]?\d*\.?\d+", text)
    try:
        return [float(n) for n in nums if n not in ('', '-', '+')]
    except Exception:
        return []

def _incorrect_substitution(nr: str, expected: str, prompt: str = "") -> bool:
    """Learner used the formula but substituted the wrong a, b, or c.

    Source: DBE 2014, 2022, 2023, 2024, 2025.
    """
    if not isinstance(nr, str) or not isinstance(prompt, str):
        return False

    low = nr.lower()
    looks_like_formula = (
        "4ac" in low
        or "b^2" in low
        or "b\u00b2" in low
        or re.search(r"4\s*\*", nr) is not None
    )
    if not looks_like_formula:
        return False

    # Parse standard-form coefficients from the prompt.
    p = prompt.replace(" ", "")
    m = re.search(r"([+-]?\d*)x\^?2([+-]\d*)x([+-]\d+)=0", p)
    if not m:
        return False
    a_raw, b_raw, c_raw = m.group(1), m.group(2), m.group(3)
    try:
        if a_raw in ("", "+"):
            a = 1
        elif a_raw == "-":
            a = -1
        else:
            a = int(a_raw)
        b = int(b_raw.replace("x", "").replace("+", "") or "0")
        c = int(c_raw)
    except ValueError:
        return False

    # The learner's substitution of -b:
    #   "x = (-6 ..."          -> -6
    #   "x = (6 ..."           ->  6
    #   "x = -6 ..."           -> -6
    m_neg_b = re.search(r"x\s*=\s*\(?\s*(-?\d+)", nr)
    # The learner's number under the sqrt (stands for b^2)
    m_b_sq = re.search(r"sqrt\(\s*(-?\d+)", nr)

    correct_neg_b = -b
    correct_b_sq = b * b

    if m_neg_b:
        try:
            got_neg_b = int(m_neg_b.group(1))
        except ValueError:
            got_neg_b = None
        if got_neg_b is not None and got_neg_b != correct_neg_b:
            return True

    if m_b_sq:
        try:
            got_b_sq = int(m_b_sq.group(1))
        except ValueError:
            got_b_sq = None
        if got_b_sq is not None and got_b_sq != correct_b_sq:
            return True

    return False


def _and_or_confusion(nr: str, expected: str, prompt: str = "") -> bool:
    """Learner joined two roots with 'and' instead of 'or'.

    Fires when the expected answer has two roots joined by 'or'
    and the learner's answer joins them with 'and'.

    Source: DBE 2015, 2016, 2017.
    """
    if not isinstance(nr, str) or not isinstance(expected, str):
        return False
    # Expected must be a multi-root disjunction
    if not re.search(r"\bor\b", expected, re.IGNORECASE):
        return False
    # Learner's answer contains "and" between two roots.
    # Accept any of:
    #   "2 and 3"           (bare numbers)
    #   "2 and x = 3"
    #   "x = 2 and x = 3"
    #   "x = 2 and 3"
    if re.search(r"\d\s+and\s+\d", nr, re.IGNORECASE):
        return True
    if re.search(r"\d\s+and\s+x\s*=", nr, re.IGNORECASE):
        return True
    if re.search(r"x\s*=\s*-?\d+\s+and\s+", nr, re.IGNORECASE):
        return True
    return False


def _incomplete_roots(nr: str, expected: str, prompt: str = "") -> bool:
    """Learner gave some but not all expected roots.

    Fires when the expected answer has N roots and the learner declared
    between 1 and N-1 roots, all of which are among the expected ones.

    Source: DBE multiple years, PR_GEN_014 / PR_DBE_005.
    """
    if not isinstance(nr, str) or not isinstance(expected, str):
        return False
    want = _declared_roots(expected)
    got = _declared_roots(nr)
    if not want or not got:
        return False
    if len(got) >= len(want):
        return False
    return got.issubset(want)


def _wrong_quadratic_formula(nr: str, expected: str, prompt: str = "") -> bool:
    """Learner used the quadratic formula but wrote it wrong.

    Detects structural errors only:
      - plus inside the discriminant (b^2 + 4ac instead of b^2 - 4ac)
      - missing sqrt
      - missing denominator

    Wrong substitution of numbers is a separate rule (M_INCORRECT_SUBSTITUTION).

    Source: DBE 2014, 2015, 2017, 2018, 2019.
    """
    if not isinstance(nr, str):
        return False
    low = nr.lower().replace(" ", "")

    # Must contain a formula attempt
    if not any(m in low for m in ("4ac", "b^2", "b2", "b\u00b2")):
        return False
    if "2a" not in low:
        return False

    has_plus_discrim = bool(re.search(r"b\^?2\s*\+\s*4ac", nr) or "+4ac" in low)
    missing_sqrt = "sqrt" not in low
    missing_2a = "2a" not in low

    return has_plus_discrim or missing_sqrt or missing_2a

def _is_factored_prompt(prompt: str) -> bool:
    """(x + a)(x + b) = 0 style."""
    if not isinstance(prompt, str):
        return False
    return bool(re.search(
        r"\(\s*x\s*[+\-]\s*\d+\s*\)\s*\(\s*x\s*[+\-]\s*\d+\s*\)",
        prompt,
    ))


def _is_standard_form_prompt(prompt: str) -> bool:
    """x^2 + bx + c = 0 or ax^2 + bx + c = 0 with a = 1."""
    if not isinstance(prompt, str):
        return False
    return bool(re.search(r"x\s*\^?\s*2\s*[+\-]", prompt))


def _quad_sign_flip(nr: str, expected: str) -> bool:
    """
    General sign-error detector.

    Fires when the learner's roots share the same magnitudes as the
    expected roots but at least one sign differs. Silent when the
    roots differ in value (that is a different error).
    """
    if not isinstance(nr, str) or not isinstance(expected, str):
        return False
    got = _extract_roots(nr)
    want = _extract_roots(expected)
    if not got or not want:
        return False
    # Same magnitudes on both sides?
    if {abs(v) for v in got} != {abs(v) for v in want}:
        return False
    # At least one sign differs?
    if got == want:
        return False
    return True


def _parab_range_yp(nr: str, expected: str) -> bool:
    return bool(re.search(r"y\s*>=\s*-1\b", nr))


def _trig_red_sign(nr: str, expected: str) -> bool:
    if re.search(r"-\s*sin\s*\(?\s*theta\s*\)?", nr):
        return True
    n = nr.replace(" ", "")
    return n in ("-sintheta", "-sin(theta)")


def _ageo_diagram(nr: str, expected: str) -> bool:
    return "as seen" in nr or "from the diagram" in nr or "in the diagram" in nr


def _eucl_missing_cite(nr: str, expected: str) -> bool:
    has_90 = "90" in nr or "right angle" in nr
    has_theorem = "theorem" in nr or "semicircle" in nr or "diameter" in nr
    if has_90 and not has_theorem:
        return True
    if has_90 and "because it's in a semicircle" in nr and "theorem" not in nr:
        return True
    return False


# ----- v1.2 predicates -----

def _factorisation_incomplete(nr: str, expected: str) -> bool:
    """Factors present, no solved roots; expected has roots."""
    if "x=" not in _norm(expected):
        return False
    if "x=" in nr:
        return False
    # two bracket groups e.g. (x-2)(x-3) or (x-2)(x-3)=0
    return bool(re.search(r"\([^)]+\)\s*\([^)]+\)", nr))


def _asymptote_confusion(nr: str, expected: str) -> bool:
    if re.search(r"horizontal\s+asymptote\s*:?\s*x\s*=", nr):
        return True
    if re.search(r"vertical\s+asymptote\s*:?\s*y\s*=", nr):
        return True
    return False


def _identity_misapply(nr: str, expected: str) -> bool:
    n = re.sub(r"\s+", "", nr)
    n = n.replace("theta", "")
    bad = [
        "sin^2+cos^2=sin^2cos^2",
        "sin^2+cos^2=sin^2*cos^2",
        "1=sin^2cos^2",
        "1=sin^2*cos^2",
        "sin^2cos^2=1",
        "sin^2*cos^2=1",
    ]
    return any(b in n for b in bad)

def _chain_rule_drop(nr: str, expected: str) -> bool:
    """Demo-scoped: same inner and power; response coeff is proper divisor of expected."""
    compact = nr.replace(" ", "")
    # Boundary: already wrote outer * inner factor → not a pure "drop"
    if re.search(r"\)\^\d+\*\d+", compact):
        return False
    if compact.count("*") >= 2:
        return False

    pat = re.compile(r"(?P<coef>\d+)\*?\((?P<inner>[^)]+)\)\^(?P<pow>\d+)")
    mr = pat.search(compact)
    me = pat.search(_norm(expected).replace(" ", ""))
    if not mr or not me:
        return False
    if mr["inner"] != me["inner"] or mr["pow"] != me["pow"]:
        return False
    cr, ce = int(mr["coef"]), int(me["coef"])
    if cr >= ce or cr <= 0:
        return False
    return ce % cr == 0



def _gp_common_ratio(nr: str, expected: str) -> bool:
    # off-by-one: a*r^n vs a*r^(n-1)
    if re.search(r"\d+\s*\*\s*\d+\s*\^\s*n\b", nr) and "n-1" in _norm(expected):
        if "n-1" not in nr and "^(n-1)" not in nr.replace(" ", ""):
            return True
    # arithmetic form a+(n-1)d style for GP expected
    if re.search(r"\d+\s*\+\s*\(?\s*n\s*-\s*1\s*\)?", nr) and "*" in _norm(expected):
        return True
    return False


def _boxplot_iqr(nr: str, expected: str) -> bool:
    """Expected embeds {a,b,c,d,e} IQR = val. Fire if response equals range."""
    m = re.search(
        r"\{(\d+)\s*,\s*(\d+)\s*,\s*(\d+)\s*,\s*(\d+)\s*,\s*(\d+)\}.*iqr\s*=\s*(\d+)",
        _norm(expected),
    )
    if not m:
        return False
    a, b, c, d, e = map(int, m.groups()[:5])
    iqr = int(m.group(6))
    rng = e - a
    # response is a bare number
    rm = re.search(r"-?\d+", nr)
    if not rm:
        return False
    val = int(rm.group(0))
    if val == rng and val != iqr:
        return True
    return False


def _extraneous_root_included(nr: str, expected: str) -> bool:
    """Both candidate roots present; expected is a single accepted root.

    A candidate root is a declaration of the form "x = N" not preceded
    by a digit (so "4x = 0" does not count as a root declaration).

    Source: DBE 2015 Q1.1.4, 2025 Q1.1.5.
    """
    if not isinstance(nr, str):
        return False
    # stricter extraction: "x = N" with a word boundary before x
    declared = set()
    for m in re.finditer(r"(?<![0-9a-z])x\s*=\s*(-?\d+(?:\.\d+)?)", nr, re.IGNORECASE):
        try:
            declared.add(float(m.group(1)))
        except ValueError:
            pass
    want = _extract_roots(expected)
    if not declared or not want or len(want) != 1:
        return False
    return set(want).issubset(set(declared)) and len(declared) > 1


def _surd_not_isolated(nr: str, expected: str) -> bool:
    """Squared both sides before isolating the surd.

    Detectable when: a line shows a surd on both sides of "=", i.e.
    sqrt(...) = sqrt(...). The learner squared without isolating.

    Source: DBE 2016 Q1.1.3, 2022 Q1.1.4.
    """
    if not isinstance(nr, str) or "sqrt" not in nr.lower():
        return False
    return bool(re.search(r"sqrt\s*\([^)]*\)\s*=\s*.*sqrt", nr))


def _binomial_middle_term_dropped(nr: str, expected: str) -> bool:
    """(x + d)^2 expanded as x^2 + d^2, missing the 2xd middle term.

    Detectable when: the working contains an equation that pairs x^2
    with a perfect square constant, with no middle term.

    Source: DBE 2015, 2016, 2020, 2021.
    """
    if not isinstance(nr, str):
        return False
    # find "x^2 + N" or "x^2 - N" where N is a perfect square (1,4,9,16,25,36,...)
    for m in re.finditer(r"x\s*\^?\s*2\s*([+\-])\s*(\d+)", nr):
        n = int(m.group(2))
        # perfect square?
        r = int(n ** 0.5)
        if r * r == n and n > 0:
            # check no middle term exists near this expression
            ctx = nr[max(0, m.start()-20):m.end()+40].lower()
            if not re.search(r"[+\-]\s*\d+\s*\*?\s*x\b", ctx):
                return True
    return False


def _rhs_squared_incorrectly(nr: str, expected: str) -> bool:
    """RHS squared but result is wrong.

    Detectable when: the working shows an "(...)^2" line and the
    subsequent equation does not match the correct expansion.

    Narrow heuristic for surd equations.

    Source: DBE 2017 Q1.1.3.
    """
    if not isinstance(nr, str):
        return False
    # look for a squared binomial followed by an equation with no x^2
    has_squared = bool(re.search(r"\([^)]+\)\s*\^?\s*2", nr))
    has_x2 = bool(re.search(r"x\s*\^?\s*2", nr))
    return has_squared and not has_x2


def _lost_root_by_division(nr: str, expected: str, prompt: str = "") -> bool:
    """Divided a quadratic through by x, losing the x=0 root.

    Fires when a quadratic has NO constant term (x^2 ± kx = 0 shape)
    AND the learner's declared roots do not include 0.

    The shape requires "=" immediately after the x term. This excludes
    quadratics that have a constant like x^2 - 8x + 15 = 0.

    Source: DBE 2020 Q1.1.1 (quadratic), DBE 2023 Q1.1.3 (surd).
    """
    if not isinstance(nr, str):
        return False

    text = (prompt or "") + "\n" + nr
    low = text.lower()

    # Strict: x^2 ± Nx = ... (must be followed by =)
    has_no_const = bool(
        re.search(r"x\s*\^?\s*2\s*[-+]\s*\d*\s*x\s*=", low)
    )
    if not has_no_const:
        return False

    declared = set()
    for m in re.finditer(
        r"(?<![0-9a-z])x\s*=\s*(-?\d+(?:\.\d+)?)", nr, re.IGNORECASE
    ):
        try:
            declared.add(float(m.group(1)))
        except ValueError:
            pass
    for m in re.finditer(
        r"\b(?:or|and|,)\s*(-?\d+(?:\.\d+)?)", nr, re.IGNORECASE
    ):
        try:
            declared.add(float(m.group(1)))
        except ValueError:
            pass

    return bool(declared) and 0.0 not in declared


def _fractional_surd_not_handled(nr: str, expected: str) -> bool:
    """Fractional or nested surd not processed.

    Source: DBE 2025 Q1.1.5.
    """
    if not isinstance(nr, str):
        return False
    return "1/sqrt" in nr or "/sqrt(" in nr


def _similarity_ratio(nr: str, expected: str) -> bool:
    def parse_ratio(s: str):
        m = re.search(r"(\d+)\s*:\s*(\d+)", s)
        if m:
            return int(m.group(1)), int(m.group(2))
        m = re.search(r"(\d+)\s*/\s*(\d+)", s)
        if m:
            return int(m.group(1)), int(m.group(2))
        return None

    pr, pe = parse_ratio(nr), parse_ratio(_norm(expected))
    if not pr or not pe:
        return False
    a, b = pr
    c, d = pe
    if a * d == b * c:
        return False  # equivalent
    if a * c == b * d and (a, b) != (c, d):
        # reciprocal: a/b == d/c
        return a * c == b * d
    # classic reciprocal a:b vs b:a
    return (a, b) == (d, c)


# ------------------------------------------------------------------
# N08 v2 — trigger-based fallback layer
# Loads 69 misconceptions from misconceptions_v2.csv.
# Fires only when skill-scoped rules miss, gated by topic.
# ------------------------------------------------------------------

_TRIGGER_LIBRARY = None


def _load_trigger_library():
    """Load the trigger regexes from misconceptions_v2.csv (cached)."""
    global _TRIGGER_LIBRARY
    if _TRIGGER_LIBRARY is not None:
        return _TRIGGER_LIBRARY

    import pandas as pd
    path = Path(__file__).resolve().parents[2] / "data" / "processed" / "tutor" / "misconceptions_v2.csv"
    if not path.exists():
        _TRIGGER_LIBRARY = []
        return _TRIGGER_LIBRARY

    try:
        df = pd.read_csv(path)
    except Exception:
        _TRIGGER_LIBRARY = []
        return _TRIGGER_LIBRARY

    rules = []
    for _, row in df.iterrows():
        try:
            pattern = re.compile(str(row["trigger_pattern"]), re.IGNORECASE)
        except re.error:
            continue
        rules.append({
            "mid": str(row["misconception_id"]).strip(),
            "topic": str(row["topic"]).strip(),
            "error_class": str(row["error_class"]).strip(),
            "description": str(row["description"]).strip(),
            "pattern": pattern,
            "severity": str(row["severity"]).strip(),
        })
    _TRIGGER_LIBRARY = rules
    return rules


_TOPIC_PREFIX = {
    "algebra.": "ALG",
    "sequences.": "SEQ",
    "functions.": "FUNC",
    "finance.": "FIN",
    "calculus.": "CALC",
    "probability.": "PROB",
    "trig.": "TRIG",
    "euclidean.": "EUCL",
    "analytical_geom.": "AGEO",
    "stats.": "STAT",
}


def _topic_from_skill(skill_id: str):
    if not skill_id:
        return None
    s = str(skill_id).lower()
    for prefix, code in _TOPIC_PREFIX.items():
        if s.startswith(prefix):
            return code
    return None


_CLASS_TO_ERROR_TYPE = {
    "procedural":   ErrorType.PROCEDURAL,
    "conceptual":   ErrorType.CONCEPTUAL,
    "notation":     ErrorType.REPRESENTATION,
    "presentation": ErrorType.PROCEDURAL,
    "reading":      ErrorType.STRATEGY,
    "arithmetic":   ErrorType.ARITHMETIC,
    "general":      ErrorType.UNKNOWN,
}


def _error_type_for_class(cls: str) -> ErrorType:
    return _CLASS_TO_ERROR_TYPE.get(str(cls).lower(), ErrorType.UNKNOWN)



# ============================================================
# Quadratic inequality
# ============================================================
def _ineq_treated_as_equation(nr, expected, prompt=""):
    if not isinstance(prompt, str) or not isinstance(nr, str):
        return False
    if not re.search(r"[<>]|<=|>=|\u2264|\u2265", prompt):
        return False
    return bool(re.search(r"x\s*=\s*-?\d+", nr)) and not re.search(
        r"[<>]|<=|>=|\u2264|\u2265|\bin\b|\(|\)|\[|\]", nr)

def _ineq_and_used(nr, expected, prompt=""):
    if not isinstance(nr, str):
        return False
    return bool(re.search(r"[<>].*\band\b.*[<>]|\band\b.*x", nr))

def _ineq_wrong_interval(nr, expected, prompt=""):
    if not isinstance(nr, str) or not isinstance(expected, str):
        return False
    def _nums(s):
        return sorted(set(re.findall(r"-?\d+(?:\.\d+)?", s)))
    a, b = _nums(nr), _nums(expected)
    if a == b and a and nr.strip() != expected.strip():
        if re.search(r"[<>]|<=|>=|<", nr) and re.search(r"[<>]|<=|>=|<", expected):
            return True
    return False

# ============================================================
# Exponential equations
# ============================================================
def _exp_law_misapplied(nr, expected, prompt=""):
    if not isinstance(nr, str):
        return False
    low = nr.lower()
    if "2^" not in low and "3^" not in low and "5^" not in low:
        return False
    if re.search(r"\^\s*\(?\s*-?\s*\d*x\s*-\s*\d+x", low):
        return True
    if re.search(r"2\^\s*\(?\s*x\s*-\s*x", low):
        return True
    # Prompt has A^x * A^x, learner wrote A^x - A^x
    if isinstance(prompt, str) and prompt:
        m = re.search(r"(\d+)\^\(?([a-z][^)*]*?)\)?\s*\*\s*\1\^", prompt, re.IGNORECASE)
        if m:
            base = m.group(1)
            exp  = m.group(2).strip()
            pat = rf"{base}\^\s*\(?\s*{re.escape(exp)}\s*\)?\s*-\s*{base}\^"
            if re.search(pat, low):
                return True
    return False

def _exp_different_bases(nr, expected, prompt=""):
    if not isinstance(nr, str) or not isinstance(prompt, str):
        return False

    # Strict root extraction: "x = N" only when x is a standalone
    # variable, not part of a power like 3^x or a coefficient.
    def _strict_roots(text):
        out = set()
        for m in re.finditer(
            r"(?<![0-9a-zA-Z\^*/])x\s*=\s*(-?\d+(?:\.\d+)?)",
            text, re.IGNORECASE
        ):
            try:
                out.add(float(m.group(1)))
            except ValueError:
                pass
        return out

    want = _strict_roots(expected)
    got = _strict_roots(nr)
    if want and got and got.issubset(want):
        return False

    if "=" not in nr:
        return False
    m = re.search(r"(\d+)\^\s*\(?([^)]+?)\)?\s*=\s*(\d+)", nr)
    if m:
        lb = int(m.group(1))
        rs = int(m.group(3))
        if lb != rs and not re.search(rf"{lb}\^", nr.split("=", 1)[1]):
            return True
    return False


def _exp_factorisation_error(nr, expected, prompt=""):
    if not isinstance(nr, str):
        return False
    low = nr.lower()
    if "2^" in low and re.search(r"\(\s*2\^?x\s*-\s*2\s*\)", low):
        return True
    return False

def _exp_extra_root_not_rejected(nr, expected, prompt=""):
    if not isinstance(nr, str) or not isinstance(expected, str):
        return False
    # Strict extraction: "x = N" where the x is not part of a power
    # expression like 3^x. Exclude if preceded by digit, letter, ^, *, or /.
    def _strict_roots(text):
        out = set()
        for m in re.finditer(
            r"(?<![0-9a-zA-Z\^*/])x\s*=\s*(-?\d+(?:\.\d+)?)",
            text, re.IGNORECASE
        ):
            try:
                out.add(float(m.group(1)))
            except ValueError:
                pass
        return out
    want = _strict_roots(expected)
    got = _strict_roots(nr)
    if not want or not got:
        return False
    return len(got) > len(want)


def _exp_proof_no_factorise(nr, expected, prompt=""):
    if not isinstance(nr, str):
        return False
    # Two or more power-terms with operators between them, no factorisation brackets.
    power_terms = re.findall(r"\d+\^\s*\(?[^)\s*+\-]+", nr)
    if len(power_terms) < 2:
        return False
    has_factor_bracket = bool(re.search(r"\([^)]+\)\s*\(", nr)) or \
                         bool(re.search(r"\([^)]+\)\s*\^", nr))
    return not has_factor_bracket

def _exp_proof_no_conclusion(nr, expected, prompt=""):
    if not isinstance(nr, str) or not isinstance(expected, str):
        return False
    # Learner shows a bound like "n < 11.18" but not the final integer.
    has_bound = bool(re.search(r"\bn?\s*[<>]\s*\d+(?:\.\d+)?", nr))
    if not has_bound:
        return False
    # Explicit conclusion would be "n = 11" or "n is 11"
    has_conclusion = bool(re.search(r"\bn\s*=\s*-?\d+", nr))
    if has_conclusion:
        return False
    # Only fires if the expected answer contains an integer (the target)
    if re.search(r"-?\d+", expected):
        return True
    return False


def _sim_overlooked_factor(nr, expected, prompt=""):
    if not isinstance(nr, str):
        return False
    if re.search(r"=.*\(\s*[^)]+\s*\)\s*\^?2", nr):
        if not re.search(r"\by\s*\*|\*\s*y|\by\b.*\*", nr):
            return True
    return False

def _sim_equation_from_words(nr, expected, prompt=""):
    if not isinstance(nr, str):
        return False
    if re.search(r"\d+\s*[+\-*]\s*\d", nr) and not re.search(r"\b(x|y)\b", nr):
        return True
    return False

# ============================================================
# Algebraic proofs
# ============================================================
def _proof_nonreal_explanation(nr, expected, prompt=""):
    if not isinstance(nr, str):
        return False
    low = nr.lower()
    if "discriminant" in low or "\u0394" in nr or "delta" in low:
        if not re.search(r"non-?real|no real roots|complex", low):
            return True
    return False

def _proof_integer_pattern(nr, expected, prompt=""):
    if not isinstance(nr, str) or not isinstance(prompt, str):
        return False
    low_prompt = prompt.lower()
    if not ("even" in low_prompt or "odd" in low_prompt or "prove" in low_prompt):
        return False
    if len(nr.strip()) < 15:
        return False
    low = nr.lower()
    if re.search(r"even|odd|therefore|hence|\u2234|q\.e\.d|shown|conclude", low):
        return False
    return True



RuleFn = Callable[[str, str], bool]
RuleSpec = Tuple[str, ErrorType, str, RuleFn]

# skill_id -> ordered list of rules (first match wins)

def _robust_sign_flip(nr: str, expected: str) -> bool:
    """Detects if the learner got the right numbers but the wrong signs."""
    l_roots = _extract_roots(nr)
    e_roots = _extract_roots(expected)

    if len(l_roots) < 2 or len(l_roots) != len(e_roots):
        return False

    # Sort both lists to compare them
    l_roots.sort()
    e_roots.sort()

    # If they are exactly the same, it's not a sign flip (it's correct)
    if l_roots == e_roots:
        return False

    # Check if the absolute values match (ignoring signs)
    l_abs = sorted([abs(x) for x in l_roots])
    e_abs = sorted([abs(x) for x in e_roots])

    if l_abs == e_abs:
        return True

    return False

RULES: Dict[str, List[RuleSpec]] = {
    "algebra.surd.solve": [
        (
            "M_AND_OR_CONFUSION",
            ErrorType.REPRESENTATION,
            "Learner joined two roots with 'and' where the correct connector is 'or'.",
            _and_or_confusion,
        ),
        # Most specific first. Order matters: diagnose() returns on first match.
        (
            "M_LOST_ROOT_BY_DIVISION",
            ErrorType.PROCEDURAL,
            "Learner divided a quadratic through by x, losing the zero "
            "root. DBE flagged this in 2023.",
            _lost_root_by_division,
        ),
        (
            "M_FRACTIONAL_SURD_NOT_HANDLED",
            ErrorType.PROCEDURAL,
            "Learner did not handle a fractional or nested surd. "
            "DBE flagged this in 2025.",
            _fractional_surd_not_handled,
        ),
        (
            "M_BINOMIAL_MIDDLE_TERM_DROPPED",
            ErrorType.PROCEDURAL,
            "Learner expanded (x + d)^2 as x^2 + d^2, dropping the middle "
            "term. DBE flagged this in 2015, 2016, 2020, 2021.",
            _binomial_middle_term_dropped,
        ),
        (
            "M_SURD_NOT_ISOLATED",
            ErrorType.PROCEDURAL,
            "Learner squared both sides before isolating the surd. "
            "DBE flagged this in 2016 and 2022.",
            _surd_not_isolated,
        ),
        (
            "M_RHS_SQUARED_INCORRECTLY",
            ErrorType.PROCEDURAL,
            "Learner squared the right-hand side incorrectly. "
            "DBE flagged this in 2017.",
            _rhs_squared_incorrectly,
        ),
        (
            "M_EXTRANEOUS_ROOT_NOT_REJECTED",
            ErrorType.PROCEDURAL,
            "Learner gave both candidate roots from the quadratic without "
            "rejecting the one that does not satisfy the original surd "
            "equation. DBE flagged this in 2015 and 2025.",
            _extraneous_root_included,
        ),
    ],
    "algebra.quadratic.solve": [
        # Ordered most-specific first. diagnose() returns on first match.

        # Connector errors: fast to spot and unambiguous.
        (
            "M_AND_OR_CONFUSION",
            ErrorType.REPRESENTATION,
            "Learner joined two roots with 'and' where the correct connector "
            "is 'or'. DBE flagged this in 2015, 2016, 2017.",
            _and_or_confusion,
        ),

        # Structural errors in the quadratic formula itself.
        (
            "M_WRONG_QUADRATIC_FORMULA",
            ErrorType.PROCEDURAL,
            "Learner wrote the quadratic formula incorrectly or dropped a "
            "sign during substitution. DBE flagged this in 2014, 2015, 2017, "
            "2018, 2019.",
            _wrong_quadratic_formula,
        ),

        # Wrong numbers substituted into a correctly written formula.
        (
            "M_INCORRECT_SUBSTITUTION",
            ErrorType.PROCEDURAL,
            "Learner substituted wrong values of a, b, or c because the "
            "equation was not in standard form. DBE flagged this in 2014, "
            "2022, 2023, 2024, 2025.",
            _incorrect_substitution,
        ),

        # Divide-by-x: only one root written, and the prompt has no
        # constant term. Very specific, must be checked before incomplete.
        (
            "M_LOST_ROOT_BY_DIVISION",
            ErrorType.PROCEDURAL,
            "Learner divided a quadratic through by x, losing the zero "
            "root. DBE flagged this in 2020.",
            _lost_root_by_division,
        ),

        # Sign errors — split by prompt shape.
        (
            "M_SIGN_ERROR_READING_ROOT",
            ErrorType.PROCEDURAL,
            "Learner read the wrong sign when converting a factor to its "
            "root. The factor (x + 5) has root x = -5, not x = +5.",
            lambda nr, expected, prompt="": (
                _is_factored_prompt(prompt) and _robust_sign_flip(nr, expected)
            ),
        ),
        (
            "M_SIGN_ERROR_FACTORISATION",
            ErrorType.PROCEDURAL,
            "Learner flipped the sign of a root when writing the "
            "factorisation of a quadratic in standard form.",
            lambda nr, expected, prompt="": (
                not _is_factored_prompt(prompt)
                and "x=" in _norm(nr)
                and _quad_sign_flip(nr, expected)
            ),
        ),

        # Incomplete roots: some correct roots present, others missing.
        # Falls through only if no more specific rule matched.
        (
            "M_INCOMPLETE_ROOTS",
            ErrorType.REPRESENTATION,
            "Learner gave one root of a quadratic but not the other. "
            "A quadratic has two roots; both must be written.",
            _incomplete_roots,
        ),

        # Factorised form written but not each factor set to zero.
        (
            "M_FACTORISATION_INCOMPLETE",
            ErrorType.PROCEDURAL,
            "Factorised form written, but each linear factor not solved for x.",
            _factorisation_incomplete,
        ),
    ],
    "functions.parabola.range": [
        (
            "M_TP_COORD_CONFUSION",
            ErrorType.REPRESENTATION,
            "Learner used the x-coordinate of the turning point as the range bound.",
            _parab_range_yp,
        ),
    ],
    "trig.reduction.simplify": [
        (
            "M_REDUCTION_SIGN",
            ErrorType.CONCEPTUAL,
            "Learner applied an incorrect sign under the reduction formula.",
            _trig_red_sign,
        ),
    ],
    "analytical_geom.parallelogram.prove": [
        (
            "M_DIAGRAM_ASSUMPTION",
            ErrorType.STRATEGY,
            "Learner assumed parallelism from the diagram without proof.",
            _ageo_diagram,
        ),
    ],
    "euclidean.semicircle.prove": [
        (
            "M_MISSING_THEOREM_CITATION",
            ErrorType.PROCEDURAL,
            "Learner stated 90 degrees without citing the theorem.",
            _eucl_missing_cite,
        ),
    ],
    # v1.2 new skills
    "functions.hyperbola.asymptotes": [
        (
            "M_ASYMPTOTE_CONFUSION",
            ErrorType.REPRESENTATION,
            "Horizontal and vertical asymptotes swapped or mislabelled.",
            _asymptote_confusion,
        ),
    ],
    "trig.identity.simplify": [
        (
            "M_IDENTITY_MISAPPLY",
            ErrorType.CONCEPTUAL,
            "Invalid Pythagorean-form identity applied.",
            _identity_misapply,
        ),
    ],
    "calculus.chain_rule": [
        (
            "M_CHAIN_RULE_DROP",
            ErrorType.PROCEDURAL,
            "Outer derivative taken, inner derivative factor omitted. (demo-scoped)",
            _chain_rule_drop,
        ),
    ],
    "sequences.gp.term": [
        (
            "M_GP_COMMON_RATIO",
            ErrorType.PROCEDURAL,
            "GP term handled with arithmetic thinking OR wrong ratio OR off-by-one exponent.",
            _gp_common_ratio,
        ),
    ],
    "statistics.boxplot.iqr": [
        (
            "M_BOXPLOT_IQR",
            ErrorType.REPRESENTATION,
            "Range used in place of IQR.",
            _boxplot_iqr,
        ),
    ],
    "euclidean.similarity.ratio": [
        (
            "M_SIMILARITY_RATIO",
            ErrorType.CONCEPTUAL,
            "Similarity ratio inverted (image:object vs object:image).",
            _similarity_ratio,
        ),
    ],
    "algebra.quadratic.inequality": [
        (
            "M_INEQ_TREATED_AS_EQUATION",
            ErrorType.CONCEPTUAL,
            "Learner gave x = a or x = b as if the inequality were an equation.",
            _ineq_treated_as_equation,
        ),
        (
            "M_AND_OR_CONFUSION",
            ErrorType.REPRESENTATION,
            "Learner joined intervals with 'and' where 'or' is correct.",
            _ineq_and_used,
        ),
        (
            "M_INEQ_WRONG_INTERVAL",
            ErrorType.PROCEDURAL,
            "Learner chose the wrong interval (inside vs outside the roots).",
            _ineq_wrong_interval,
        ),
    ],
    "algebra.exponential.solve": [
        (
            "M_EXP_EXTRA_ROOT_NOT_REJECTED",
            ErrorType.PROCEDURAL,
            "Learner did not reject an invalid root in an exponential equation.",
            _exp_extra_root_not_rejected,
        ),
        (
            "M_EXP_LAW_MISAPPLIED",
            ErrorType.CONCEPTUAL,
            "Learner misapplied an exponent law.",
            _exp_law_misapplied,
        ),
        (
            "M_EXP_FACTORISATION_ERROR",
            ErrorType.PROCEDURAL,
            "Learner factorised the exponential equation incorrectly.",
            _exp_factorisation_error,
        ),
        (
            "M_EXP_DIFFERENT_BASES",
            ErrorType.CONCEPTUAL,
            "Learner did not get both sides to the same base before comparing exponents.",
            _exp_different_bases,
        ),
    ],
    "algebra.exponential.proof": [
        (
            "M_EXP_PROOF_NO_CONCLUSION",
            ErrorType.PROCEDURAL,
            "Learner reached a bound but did not state the required final value or conclusion.",
            _exp_proof_no_conclusion,
        ),
        (
            "M_EXP_PROOF_NO_FACTORISE",
            ErrorType.PROCEDURAL,
            "Learner did not factor out the common power.",
            _exp_proof_no_factorise,
        ),
    ],
    "algebra.simultaneous.solve": [
        (
            "M_SIM_OVERLOOKED_FACTOR",
            ErrorType.PROCEDURAL,
            "Learner dropped a factor when substituting into the quadratic.",
            _sim_overlooked_factor,
        ),
        (
            "M_SIM_EQUATION_FROM_WORDS",
            ErrorType.CONCEPTUAL,
            "Learner could not set up the correct equations from the text.",
            _sim_equation_from_words,
        ),
    ],
    "algebra.proof": [
        (
            "M_PROOF_NONREAL_EXPLANATION",
            ErrorType.CONCEPTUAL,
            "Learner computed the discriminant but did not explain why the roots are non-real.",
            _proof_nonreal_explanation,
        ),
    ],
    "algebra.proof.integer": [
        (
            "M_PROOF_INTEGER_PATTERN",
            ErrorType.CONCEPTUAL,
            "Learner could not establish or conclude the integer proof pattern.",
            _proof_integer_pattern,
        ),
    ],

}


def _declared_roots(text):
    """Extract every root the learner declared.

    Handles three forms:
        x = 5 or x = 3   -> {5, 3}
        x = 5 or 3       -> {5, 3}
        x = 5, 3         -> {5, 3}
    """
    if not isinstance(text, str):
        return set()
    out = set()

    # 1. Every "x = N" declaration
    for m in re.finditer(r"(?<![0-9a-z])x\s*=\s*(-?\d+(?:\.\d+)?)",
                         text, re.IGNORECASE):
        try:
            out.add(float(m.group(1)))
        except ValueError:
            pass

    # 2. Every bare number after "or", "and", or "," in a root-like
    #    context. Whitespace is optional — _norm collapses spaces
    #    around minus signs, so "or -2" becomes "or-2" before this
    #    runs.
    for m in re.finditer(r"\b(?:or|and|,)\s*(-?\d+(?:\.\d+)?)",
                         text, re.IGNORECASE):
        try:
            out.add(float(m.group(1)))
        except ValueError:
            pass

    return out


def diagnose(skill_id: str, learner_response: str, expected_answer: str,
             prompt: str = "") -> DiagnosisResult:
    nr = _norm(learner_response)

    if _is_correct(learner_response, expected_answer):
        return DiagnosisResult(
            error_type=ErrorType.NONE,
            misconception_id=None,
            confidence=1.0,
            rule_id="D_CORRECT",
            explanation="Response matches expected answer after normalisation.",
        )

    # Extra safety net: if the learner's declared roots equal the
    # expected roots as sets, treat the response as correct even when
    # the working text includes additional content that the matcher
    # cannot reduce. Prevents the N08 fallback from firing on noise.
    _lr = _declared_roots(learner_response)
    _er = _declared_roots(expected_answer)
    if _lr and _er and _lr == _er:
        # Exception 1: if the learner joined two roots with "and" instead
        # of "or", the roots match but the connector is wrong.
        _has_and_between_roots = bool(re.search(
            r"\d\s+and\s+[-x\d]",
            learner_response, re.IGNORECASE,
        ))
        # Exception 2: general-solution form mismatch. If either side
        # carries a general-solution marker (+ k.360, + 360k, k in Z)
        # and the other does not, the roots match but the form differs.
        # Do not short-circuit as "correct".
        _gen_re = r"\+\s*k\s*\.?\s*\d|\+\s*\d+\s*k|k\s*\u2208|k\s*in\s*Z"
        _learner_general = bool(re.search(_gen_re, learner_response, re.IGNORECASE))
        _expected_general = bool(re.search(_gen_re, expected_answer, re.IGNORECASE))
        _has_general_marker = _learner_general or _expected_general
        _has_fraction = "/" in str(learner_response) or "/" in str(expected_answer)
        _has_units = bool(re.search(r"\d\s*(?:cm|km|mm|kg|min|m|g|s|h|°|%|R|\$)\b", str(learner_response), re.IGNORECASE)) and not bool(re.search(r"\d\s*(?:cm|km|mm|kg|min|m|g|s|h|°|%|R|\$)\b", str(expected_answer), re.IGNORECASE))
        if (not _has_and_between_roots and not _has_general_marker 
            and not _has_fraction
            and not _has_units
            and not ("y=" in expected_answer.replace(" ","") or "y=" in nr.replace(" ",""))):
            return DiagnosisResult(
                error_type=ErrorType.NONE,
                misconception_id=None,
                confidence=0.95,
                rule_id="D_CORRECT_ROOTS_MATCH",
                explanation="Learner declared the same roots as expected, ignoring working text.",
            )

    for mid, etype, expl, pred in RULES.get(skill_id, []):
        try:
            fired = pred(nr, expected_answer, prompt)
        except TypeError:
            # Backwards-compatible: predicate only takes two arguments
            fired = pred(nr, expected_answer)
        if fired:
            return DiagnosisResult(
                error_type=etype,
                misconception_id=mid,
                confidence=0.85,
                rule_id=f"D_{mid}",
                explanation=expl,
            )

    # Layer 2 — trigger-based fallback (N08 v2)
    topic_hint = _topic_from_skill(skill_id)
    for rule in _load_trigger_library():
        if topic_hint and rule["topic"] not in (topic_hint, "GEN"):
            continue
        if rule["pattern"].search(nr):
            return DiagnosisResult(
                error_type=_error_type_for_class(rule["error_class"]),
                misconception_id=rule["mid"],
                confidence=0.65,
                rule_id=f"D_TRIGGER_{rule['mid']}",
                explanation=rule["description"],
            )

    return DiagnosisResult(
        error_type=ErrorType.UNKNOWN,
        misconception_id=None,
        confidence=0.3,
        rule_id="D_UNKNOWN",
        explanation="No matching correct or misconception pattern after normalisation.",
    )


def reachable_misconception_ids() -> set[str]:
    ids = set()
    for rules in RULES.values():
        for mid, *_ in rules:
            ids.add(mid)
    for rule in _load_trigger_library():
        ids.add(rule["mid"])
    return ids

# ══════════════════════════════════════════════════════════════════════
# TRIGONOMETRY — diagnostic rules
# Appended at the end. RULES, _norm, _declared_roots already exist above.
# ══════════════════════════════════════════════════════════════════════

_TRIG_FUNCS = ("sin", "cos", "tan")


def _extract_trig_func(text):
    if not isinstance(text, str):
        return None
    for f in _TRIG_FUNCS:
        if re.search(r"\b" + f + r"\b", text, re.IGNORECASE):
            return f
    return None


def _trig_reduction_sign(nr, expected, prompt=""):
    """Learner lost the minus sign in a reduction."""
    if not isinstance(expected, str) or not isinstance(nr, str):
        return False
    e = expected.strip()
    if not e.startswith("-"):
        return False
    positive_form = e[1:].strip()
    if not positive_form:
        return False
    fn_e = _extract_trig_func(positive_form)
    fn_n = _extract_trig_func(nr)
    if fn_e and fn_n and fn_e == fn_n:
        return not re.search(r"-\s*" + fn_n, nr, re.IGNORECASE)
    return False


def _trig_reduction_cofunction(nr, expected, prompt=""):
    """Learner used the wrong co-function (sin<->cos)."""
    if not isinstance(expected, str) or not isinstance(nr, str):
        return False
    fn_e = _extract_trig_func(expected)
    fn_n = _extract_trig_func(nr)
    if not fn_e or not fn_n or fn_e == fn_n:
        return False
    return {fn_e, fn_n} == {"sin", "cos"}


def _trig_identity_linear(nr, expected, prompt=""):
    """sin 2x written as 2 sin x, or cos 2x written as 2 cos x."""
    if not isinstance(nr, str):
        return False
    low = nr.lower().replace(" ", "")
    return bool(re.search(r"sin2[a-z]?=2sin[a-z]\b", low)) or \
           bool(re.search(r"cos2[a-z]?=2cos[a-z]\b", low))


def _trig_eq_divide_by_ratio(nr, expected, prompt=""):
    """Divided both sides by a trig ratio, losing roots."""
    if not isinstance(nr, str):
        return False
    low = nr.lower().replace(" ", "")
    return bool(re.search(r"/(sin|cos|tan)[a-z]", low))


def _trig_eq_missing_solution(nr, expected, prompt=""):
    if not isinstance(nr, str) or not isinstance(expected, str):
        return False
    want = _declared_roots(expected)
    got = _declared_roots(nr)
    if not want or not got:
        return False
    return len(got) < len(want) and got.issubset(want)


def _trig_eq_general_when_interval(nr, expected, prompt=""):
    if not isinstance(nr, str) or not isinstance(prompt, str):
        return False
    if "interval" not in prompt.lower() and "in the" not in prompt.lower():
        return False
    return bool(re.search(r"\+\s*k\s*\.?\s*360|\+\s*360k|k\s*\u2208", nr, re.IGNORECASE))


def _trig_period_domain_confusion(nr, expected, prompt=""):
    if not isinstance(nr, str) or not isinstance(expected, str):
        return False
    e = expected.strip()
    if not re.match(r"^\d+\s*\u00b0?$", e):
        return False
    return bool(re.search(r"\[|\]|\(|\)|\bin\b|\binterval\b", nr)) or "domain" in nr.lower()


def _trig_period_coefficient(nr, expected, prompt=""):
    if not isinstance(nr, str) or not isinstance(expected, str):
        return False
    try:
        e_val = float(re.sub(r"[^\d.]", "", expected))
    except Exception:
        return False
    m = re.search(r"\b(\d+)\s*\u00b0?\b", nr)
    if not m:
        return False
    got = float(m.group(1))
    return got != e_val and got in (180.0, 360.0)


def _trig_graph_value_label_swapped(nr, expected, prompt=""):
    if not isinstance(nr, str) or not isinstance(expected, str):
        return False
    if not re.search(r"\bx\s*=", expected):
        return False
    return bool(re.search(r"\by\s*=", nr)) and not re.search(r"\bx\s*=", nr)


def _trig_compound_wrong_form(nr, expected, prompt=""):
    """Learner used cos-expansion where sin-expansion was needed.

    Both sin(A+B) and cos(A-B) contain two sin and two cos terms, so
    counting does not work. Detect the first product pattern instead.
    """
    if not isinstance(nr, str) or not isinstance(expected, str):
        return False
    low_e = expected.lower().replace(" ", "")
    low_n = nr.lower().replace(" ", "")
    # Expected pattern: sin*cos + cos*sin
    e_sin_first = bool(re.search(r"sin[abc]?\*?cos[abc]?", low_e))
    # Learner pattern: cos*cos +/- sin*sin (the cos-expansion)
    n_cos_first = bool(re.search(r"cos[abc]?\*?cos[abc]?", low_n))
    if e_sin_first and n_cos_first:
        return True
    return False


def _trig_3d_wrong_ratio(nr, expected, prompt=""):
    if not isinstance(nr, str) or not isinstance(expected, str):
        return False
    fn_e = _extract_trig_func(expected)
    fn_n = _extract_trig_func(nr)
    if not fn_e or not fn_n:
        return False
    return fn_e != fn_n and {fn_e, fn_n}.issubset({"sin", "cos", "tan"})


def _trig_unitcircle_sign(nr, expected, prompt=""):
    if not isinstance(nr, str) or not isinstance(expected, str):
        return False
    def _nums(s):
        return re.findall(r"-?\d+(?:\.\d+)?", s)
    e_nums = _nums(expected)
    n_nums = _nums(nr)
    if not e_nums or not n_nums:
        return False
    try:
        e_mag = {abs(float(x)) for x in e_nums}
        n_mag = {abs(float(x)) for x in n_nums}
        e_signed = {float(x) for x in e_nums}
        n_signed = {float(x) for x in n_nums}
    except ValueError:
        return False
    if e_mag != n_mag:
        return False
    return e_signed != n_signed


def _trig_max_angle_not_ratio(nr, expected, prompt=""):
    if not isinstance(nr, str):
        return False
    if re.search(r"\bx\s*=\s*-?\d+\s*\u00b0?", nr):
        if not re.search(r"\b(sin|cos|tan)\s*[a-z]?\s*=", nr, re.IGNORECASE):
            return True
    return False


def _looks_like_general_solution(text):
    """True if the text expresses a periodic/general solution.

    Covers SA-matric notation:
      + 360k   + 360 k   + k·360   + k.360   + 2kπ   + kπ
      + 180n   + n·180   + 2nπ    + k*360
    """
    if not text:
        return False
    t = str(text).lower()
    t = t.replace("\u00b0", "").replace("\u00b7", ".").replace("\u03c0", "pi")
    # remove the "or" separator to avoid false hits on words
    patterns = [
        r"[+\-]\s*\d*\s*[kn]\b",                    # + 360k, + k, + 2n
        r"[+\-]\s*[kn]\s*\.?\s*\d+",               # + k.360, + n.180
        r"[+\-]\s*\d*\s*[kn]\s*pi",                 # + 2kpi, + kpi
        r"\b[kn]\s*\.?\s*\d+\s*(?:pi)?",             # k.360, n.180
    ]
    for p in patterns:
        if re.search(p, t):
            return True
    return False


def _trig_general_solution_incomplete(nr, expected, prompt=""):
    if not isinstance(nr, str) or not isinstance(expected, str):
        return False
    if not _looks_like_general_solution(expected):
        return False
    return not _looks_like_general_solution(nr)


# ── Rule registrations ──

RULES["trig.reduction"] = [
    ("M_REDUCTION_COFUNCTION", ErrorType.CONCEPTUAL,
     "Learner used the wrong co-function in the reduction.",
     _trig_reduction_cofunction),
    ("M_REDUCTION_SIGN", ErrorType.PROCEDURAL,
     "Learner lost the minus sign in the reduced form.",
     _trig_reduction_sign),
]

RULES["trig.reduction.cos"] = [
    ("M_REDUCTION_COFUNCTION", ErrorType.CONCEPTUAL,
     "Learner used the wrong co-function.",
     _trig_reduction_cofunction),
    ("M_REDUCTION_SIGN", ErrorType.PROCEDURAL,
     "Learner lost the minus sign.",
     _trig_reduction_sign),
]

RULES["trig.reduction.range"] = [
    ("M_REDUCTION_SIGN", ErrorType.PROCEDURAL,
     "Learner lost the minus sign.",
     _trig_reduction_sign),
]

RULES["trig.identity"] = [
    ("M_DOUBLE_ANGLE_LINEAR", ErrorType.CONCEPTUAL,
     "Learner treated sin 2x or cos 2x as 2 sin x or 2 cos x.",
     _trig_identity_linear),
]

RULES["trig.identity.prove"] = [
    ("M_DOUBLE_ANGLE_LINEAR", ErrorType.CONCEPTUAL,
     "Learner treated sin 2x or cos 2x as 2 sin x or 2 cos x.",
     _trig_identity_linear),
]

RULES["trig.double_angle"] = [
    ("M_DOUBLE_ANGLE_LINEAR", ErrorType.CONCEPTUAL,
     "Learner wrote sin 2x as 2 sin x or cos 2x as 2 cos x.",
     _trig_identity_linear),
]

RULES["trig.equation"] = [
    ("M_TRIG_EQ_GENERAL_WHEN_INTERVAL", ErrorType.PROCEDURAL,
     "Learner gave a general solution when the interval was asked.",
     _trig_eq_general_when_interval),
    ("M_TRIG_EQ_DIVIDE_BY_RATIO", ErrorType.PROCEDURAL,
     "Learner divided both sides by a trig ratio, losing roots.",
     _trig_eq_divide_by_ratio),
    ("M_TRIG_EQ_MISSING_SOLUTION", ErrorType.PROCEDURAL,
     "Learner gave fewer solutions than the interval requires.",
     _trig_eq_missing_solution),
]

RULES["trig.equation.general"] = [
    ("M_TRIG_GENERAL_INCOMPLETE", ErrorType.PROCEDURAL,
     "Learner gave an incomplete general solution (no +k.period).",
     _trig_general_solution_incomplete),
]

RULES["trig.graph.period"] = [
    ("M_PERIOD_DOMAIN_CONFUSION", ErrorType.REPRESENTATION,
     "Learner gave the domain or an interval instead of the period.",
     _trig_period_domain_confusion),
    ("M_PERIOD_COEFFICIENT", ErrorType.PROCEDURAL,
     "Learner did not divide 360 by the coefficient.",
     _trig_period_coefficient),
]

RULES["trig.graph.range"] = [
    ("M_PERIOD_DOMAIN_CONFUSION", ErrorType.REPRESENTATION,
     "Learner confused domain and range.",
     _trig_period_domain_confusion),
]

RULES["trig.graph.inequality"] = [
    ("M_TRIG_EQ_GENERAL_WHEN_INTERVAL", ErrorType.PROCEDURAL,
     "Learner gave a general solution when an interval was asked.",
     _trig_eq_general_when_interval),
]

RULES["trig.graph.value"] = [
    ("M_GRAPH_VALUE_LABEL_SWAPPED", ErrorType.REPRESENTATION,
     "Learner wrote y = value where x = value was expected.",
     _trig_graph_value_label_swapped),
]

RULES["trig.compound.sin"] = [
    ("M_COMPOUND_WRONG_FORM", ErrorType.CONCEPTUAL,
     "Learner used the cosine expansion where the sine expansion was needed.",
     _trig_compound_wrong_form),
]

RULES["trig.compound.prove"] = [
    ("M_COMPOUND_WRONG_FORM", ErrorType.CONCEPTUAL,
     "Learner used the wrong expansion.",
     _trig_compound_wrong_form),
]

RULES["trig.maximum"] = [
    ("M_MAX_ANGLE_NOT_RATIO", ErrorType.CONCEPTUAL,
     "Learner wrote x = value where sin x = value was required.",
     _trig_max_angle_not_ratio),
]

RULES["trig.minimum"] = [
    ("M_MAX_ANGLE_NOT_RATIO", ErrorType.CONCEPTUAL,
     "Learner did not link the expression to the sine graph.",
     _trig_max_angle_not_ratio),
]

RULES["trig.unitcircle"] = [
    ("M_UNIT_QUADRANT_SIGN", ErrorType.PROCEDURAL,
     "Learner used the wrong sign for a coordinate in the given quadrant.",
     _trig_unitcircle_sign),
]

RULES["trig.3d"] = [
    ("M_3D_WRONG_RATIO", ErrorType.PROCEDURAL,
     "Learner selected the wrong trigonometric ratio.",
     _trig_3d_wrong_ratio),
]

RULES["trig.3d.length"] = [
    ("M_3D_WRONG_RATIO", ErrorType.PROCEDURAL,
     "Learner selected the wrong trigonometric ratio.",
     _trig_3d_wrong_ratio),
]

RULES["trig.3d.angle"] = [
    ("M_3D_WRONG_RATIO", ErrorType.PROCEDURAL,
     "Learner selected the wrong ratio.",
     _trig_3d_wrong_ratio),
]

RULES["trig.3d.area"] = [
    ("M_3D_WRONG_RATIO", ErrorType.PROCEDURAL,
     "Learner selected the wrong formula.",
     _trig_3d_wrong_ratio),
]

# ══════════════════════════════════════════════════════════════════════
# END TRIG BLOCK
# ══════════════════════════════════════════════════════════════════════


# ─── BULLETPROOF OVERRIDES (Appended at end) ────────────────────────────────
def _bulletproof_sign_flip(nr, expected, prompt=""):
    l_roots = _extract_roots(nr)
    e_roots = _extract_roots(expected)
    if len(l_roots) != len(e_roots) or len(l_roots) < 2:
        return False
    l_abs = sorted([abs(x) for x in l_roots])
    e_abs = sorted([abs(x) for x in e_roots])
    return l_abs == e_abs and sorted(l_roots) != sorted(e_roots)

# Appended missing structural rules
if "algebra.surd.solve" in RULES:
    RULES["algebra.surd.solve"].append(
        ("M_CALCULATION_ERROR", ErrorType.PROCEDURAL, "Wrong number calculated.", lambda nr, ex: len(_extract_roots(nr)) == 1 and len(_extract_roots(ex)) == 1 and _extract_roots(nr) != _extract_roots(ex))
    )

if "algebra.exponential.solve" in RULES:
    RULES["algebra.exponential.solve"].append(
        ("M_CALCULATION_ERROR", ErrorType.PROCEDURAL, "Wrong number calculated.", lambda nr, ex: len(_extract_roots(nr)) >= 1 and len(_extract_roots(ex)) >= 1 and set(_extract_roots(nr)) != set(_extract_roots(ex)))
    )


# ─── TRIG BULLETPROOF OVERRIDES ─────────────────────────────────────────────
def _bulletproof_trig_sign(nr, expected, *args):
    nr = nr.replace(" ", "").lower()
    expected = expected.replace(" ", "").lower()
    # If the function matches but the negative sign is missing/present
    for func in ["cos", "sin", "tan"]:
        if func in nr and func in expected:
            return nr.startswith("-") != expected.startswith("-")
    return False

def _insufficient_proof_working(nr, expected, *args):
    # If a student types less than 15 characters for a proof, they didn't write the steps
    return len(nr.strip()) < 15

# Force the Trig Reduction override
if "trig.reduction.simplify" in RULES:
    # Clear existing and add our bulletproof one
    RULES["trig.reduction.simplify"] = [
        ("M_TRIG_RED_SIGN", ErrorType.CONCEPTUAL, "Sign error in reduction.", _bulletproof_trig_sign)
    ]

# Force the Trig Identity Prove override
if "trig.identity.prove" in RULES:
    # Add a rule to catch lazy answers like "I proved it"
    RULES["trig.identity.prove"].insert(0, 
        ("M_INSUFFICIENT_WORKING", ErrorType.PROCEDURAL, "No working shown.", _insufficient_proof_working)
    )


# ─── APP TESTER ADDITIONS ────────────────────────────────────────────────────
def _is_gibberish_for_drawing(nr, expected, *args):
    return expected.strip().lower() in ("drawn", "drawn graph", "") and len(nr.strip()) > 2

# Add to RULES dict
for skill in ["functions.log.inverse", "functions.inverse"]:
    if skill in RULES:
        RULES[skill].insert(0, ("M_NO_DRAWING_ATTEMPTED", ErrorType.PROCEDURAL, "Drawing question requires a sketch.", _is_gibberish_for_drawing))

# ─── 2. Fix the Exponential Rule (1.1.4) ─────────────────────────────────────
def _exp_hidden_quad_wrong(nr, expected, *args):
    # If learner wrote two numbers but not the expected ones, and question has '^x'
    return "x =" in nr and "^" in str(expected) and nr.strip() != expected.strip()

if "algebra.exponential.solve" in RULES:
    RULES["algebra.exponential.solve"].insert(0, 
        ("M_EXP_WRONG_BASE", ErrorType.CONCEPTUAL, "Wrong substitution for k.", _exp_hidden_quad_wrong)
    )

# ─── 3. Fix the Surd Rule (1.1.5) ────────────────────────────────────────────
def _surd_forgot_to_square(nr, expected, *args):
    # If the learner wrote a single number but didn't show the square root working
    return "x =" in nr and len(nr) < 15 and "sqrt" not in nr

if "algebra.surd.solve" in RULES:
    RULES["algebra.surd.solve"].insert(0, 
        ("M_SURD_NOT_SQUARED", ErrorType.PROCEDURAL, "Did not square both sides.", _surd_forgot_to_square)
    )


# ─── COVERAGE FIX: Add rules for uncovered errors ────────────────────────────
def _coord_swap(nr, expected, *args):
    """x = A, y = B  vs  x = B, y = A  (the pair was swapped)."""
    def _pair(s):
        import re as _r
        s = str(s).lower().replace(" ", "")
        xm = _r.search(r"x=(-?\d+(?:\.\d+)?)", s)
        ym = _r.search(r"y=(-?\d+(?:\.\d+)?)", s)
        if xm and ym:
            return (float(xm.group(1)), float(ym.group(1)))
        return None
    pa = _pair(nr)
    pb = _pair(expected)
    if pa is None or pb is None:
        return False
    return pa[0] == pb[1] and pa[1] == pb[0] and pa != pb


def _calc_error_generic(nr, expected, *args):
    """Same structure, at least one number wrong (not a swap, not a sign flip)."""
    import re as _r
    # Extract all numbers
    l_nums = [float(n) for n in _r.findall(r"-?\d+(?:\.\d+)?", str(nr))]
    e_nums = [float(n) for n in _r.findall(r"-?\d+(?:\.\d+)?", str(expected))]
    if not l_nums or not e_nums:
        return False
    # If the multiset of absolute values differs, it's a calculation error
    l_abs = sorted([abs(x) for x in l_nums])
    e_abs = sorted([abs(x) for x in e_nums])
    if l_abs != e_abs:
        # But not if it's empty or gibberish
        return 1 <= len(l_nums) <= 5 and 1 <= len(e_nums) <= 5
    return False


def _ineq_missing_interval(nr, expected, *args):
    """Wrote 'x < 0' but expected 'x < 0 or x > 3' (missed the second interval)."""
    nr_s = str(nr).lower()
    ex_s = str(expected).lower()
    # Expected has 'or' / 'and' (two intervals), learner doesn't
    ex_has_2 = ("or" in ex_s) or ("and" in ex_s)
    nr_has_2 = ("or" in nr_s) or ("and" in nr_s)
    return ex_has_2 and not nr_has_2


# Register these in the appropriate skills
if "algebra.simultaneous.solve" in RULES:
    RULES["algebra.simultaneous.solve"].insert(0, 
        ("M_COORDINATE_SWAP", ErrorType.CONCEPTUAL, "Swapped x and y.", _coord_swap))
    RULES["algebra.simultaneous.solve"].append(
        ("M_CALCULATION_ERROR", ErrorType.PROCEDURAL, "Wrong number.", _calc_error_generic))

if "algebra.quadratic.solve" in RULES:
    RULES["algebra.quadratic.solve"].append(
        ("M_CALCULATION_ERROR", ErrorType.PROCEDURAL, "Wrong number.", _calc_error_generic))

if "algebra.quadratic.inequality" in RULES:
    RULES["algebra.quadratic.inequality"].insert(0,
        ("M_INEQ_MISSING_INTERVAL", ErrorType.PROCEDURAL, "Missing interval.", _ineq_missing_interval))
    RULES["algebra.quadratic.inequality"].append(
        ("M_CALCULATION_ERROR", ErrorType.PROCEDURAL, "Wrong number.", _calc_error_generic))


# ─── SURD + SIMULTANEOUS COVERAGE RULES ─────────────────────────────────────
def _surd_single_num_wrong(nr, expected, *args):
    """Surd question: learner wrote a single number/fraction that doesn't match."""
    import re as _r
    from fractions import Fraction

    def _parse(s):
        s = str(s).lower()
        s = _r.sub(r"\bx\s*=\s*", "", s)
        s = _r.sub(r"\by\s*=\s*", "", s)
        s = s.replace("=", "").strip()
        # Strip units (m, cm, kg, etc.) — they're presentation noise
        s = _r.sub(r"\d\s*(?:cm|km|mm|kg|min|m|g|s|h|°|%|R|\$)\b", "", s).strip()
        if _r.search(r"\bor\b|\band\b|,", s):
            return None
        try:
            return Fraction(s)
        except (ValueError, ZeroDivisionError, TypeError):
            try:
                return Fraction(float(s))
            except (ValueError, TypeError):
                return None

    l = _parse(nr)
    e = _parse(expected)
    return l is not None and e is not None and l != e

def _coord_sign_flip(nr, expected, *args):
    """Simultaneous: x = -3, y = 1 vs x = 3, y = 1 (some signs flipped)."""
    import re as _r
    def _pairs(s):
        s = str(s).lower().replace(" ", "")
        pairs = []
        current = {}
        for x_v, y_v in _r.findall(r"x=(-?\d+(?:\.\d+)?)|y=(-?\d+(?:\.\d+)?)", s):
            if x_v: current["x"] = float(x_v)
            if y_v:
                current["y"] = float(y_v)
                if "x" in current: pairs.append((current["x"], current["y"]))
                current = {}
        return pairs
    lp = _pairs(nr)
    ep = _pairs(expected)
    if not lp or not ep or len(lp) != len(ep):
        return False
    # Same absolute values but different signs
    l_abs = sorted([(abs(a), abs(b)) for a, b in lp])
    e_abs = sorted([(abs(a), abs(b)) for a, b in ep])
    return l_abs == e_abs and lp != ep


def _coord_missing_y(nr, expected, *args):
    """Simultaneous: learner wrote only x values, forgot y."""
    import re as _r
    nr_s = str(nr).lower().replace(" ", "")
    ex_s = str(expected).lower().replace(" ", "")
    return "x=" in nr_s and "y=" not in nr_s and "y=" in ex_s


if "algebra.surd.solve" in RULES:
    RULES["algebra.surd.solve"].insert(0,
        ("M_SURD_CALCULATION_ERROR", ErrorType.PROCEDURAL, "Wrong number from surd equation.", _surd_single_num_wrong))

if "algebra.simultaneous.solve" in RULES:
    RULES["algebra.simultaneous.solve"].insert(0,
        ("M_COORDINATE_SIGN_FLIP", ErrorType.CONCEPTUAL, "Sign flipped on one coordinate.", _coord_sign_flip))
    RULES["algebra.simultaneous.solve"].insert(1,
        ("M_INCOMPLETE_PAIR", ErrorType.PROCEDURAL, "Missing y-values.", _coord_missing_y))


def _units_in_answer(nr, expected, *args):
    """Learner wrote correct numbers but attached units (m, cm, kg, etc.)."""
    import re as _r
    # Strip ALL spaces first — _norm leaves some around 'or'/'and'
    nr_clean = str(nr).lower().replace(" ", "")
    expected_clean = str(expected).lower().replace(" ", "")
    # Order longer units first (min before m); lookahead for "or"/"and"/end/punctuation
    unit_re = r"(\d+(?:\.\d+)?)(?:cm|km|mm|kg|min|m|g|s|h|°|%|R|\$)(?=or|and|,|;|$)"
    stripped = _r.sub(unit_re, r"\1", nr_clean)
    return stripped != nr_clean and stripped == expected_clean

# ─── REGISTER: M_UNITS_IN_ANSWER ─────────────────────────────────────────────
if "algebra.quadratic.solve" in RULES:
    _already = any(r[0] == "M_UNITS_IN_ANSWER" for r in RULES["algebra.quadratic.solve"])
    if not _already:
        RULES["algebra.quadratic.solve"].insert(0,
            ("M_UNITS_IN_ANSWER", ErrorType.PROCEDURAL, "Correct numbers, but wrote units.", _units_in_answer))


# ─── REGISTER: M_UNITS_IN_ANSWER for surd.solve ─────────────────────────────
if "algebra.surd.solve" in RULES:
    _has_units_rule = any(r[0] == "M_UNITS_IN_ANSWER" for r in RULES["algebra.surd.solve"])
    if not _has_units_rule:
        RULES["algebra.surd.solve"].insert(0,
            ("M_UNITS_IN_ANSWER", ErrorType.PROCEDURAL, "Correct numbers, but wrote units.", _units_in_answer))


# ─── INEQUALITY PREDICATES (added) ──────────────────────────────────────────
def _ineq_sign_flip(nr, expected, *args):
    """Interval boundaries match in abs value but a sign is flipped."""
    import re as _r
    def _nums(s):
        return [float(n) for n in _r.findall(r"-?\d+(?:\.\d+)?", str(s))]
    l = _nums(nr)
    e = _nums(expected)
    if len(l) != len(e) or len(l) < 2:
        return False
    if sorted(l) == sorted(e):
        return False
    return sorted([abs(x) for x in l]) == sorted([abs(x) for x in e])


def _ineq_equation_form(nr, expected, *args):
    """Learner wrote equality (x = ...) where inequality expected."""
    import re as _r
    nr_s = str(nr).lower()
    ex_s = str(expected).lower()
    learner_has_eq = "x =" in nr_s or "x=" in nr_s
    learner_has_ineq = bool(_r.search(r"[<>\u2264\u2265]", nr_s))
    expected_has_ineq = bool(_r.search(r"[<>\u2264\u2265]", ex_s))
    return learner_has_eq and expected_has_ineq and not learner_has_ineq


def _ineq_missing_interval_v2(nr, expected, *args):
    """Missing second interval — must actually look like an inequality."""
    import re as _r
    nr_s = str(nr).lower()
    ex_s = str(expected).lower()
    ex_has_2 = ("or" in ex_s) or ("and" in ex_s)
    nr_has_2 = ("or" in nr_s) or ("and" in nr_s)
    has_ineq_op = bool(_r.search(r"[<>\u2264\u2265]", nr_s))
    return ex_has_2 and not nr_has_2 and has_ineq_op


# ─── INEQUALITY OVERRIDES ───────────────────────────────────────────────────
if "algebra.quadratic.inequality" in RULES:
    _old = RULES["algebra.quadratic.inequality"]
    _new = []
    # 1. Equation form (highest priority — learner used "=" instead of "<>")
    if not any(r[0] == "M_INEQ_EQUATION_FORM" for r in _old):
        _new.append(("M_INEQ_EQUATION_FORM", ErrorType.CONCEPTUAL, "Wrote equality for inequality.", _ineq_equation_form))
    # 2. Sign flip on boundary
    if not any(r[0] == "M_INEQ_SIGN_FLIP" for r in _old):
        _new.append(("M_INEQ_SIGN_FLIP", ErrorType.CONCEPTUAL, "Sign flipped on interval boundary.", _ineq_sign_flip))
    # 3. Units
    if not any(r[0] == "M_UNITS_IN_ANSWER" for r in _old):
        _new.append(("M_UNITS_IN_ANSWER", ErrorType.PROCEDURAL, "Correct numbers, but wrote units.", _units_in_answer))
    # 4. Tightened missing-interval
    _rest = [(r[0], r[1], r[2], _ineq_missing_interval_v2 if r[0] == "M_INEQ_MISSING_INTERVAL" else r[3]) for r in _old]
    RULES["algebra.quadratic.inequality"] = _new + _rest


# ============================================================================
# FUNCTIONS / LOG - Q4 rules (added 2026-11-02)
# ============================================================================
import re as _fn_re
import sys as _fn_sys


def _fn_nums(text):
    s = str(text or "").lower()
    s = _fn_re.sub(r"\b[txy]\s*=\s*", "", s)
    nums = _fn_re.findall(r"-?\d+(?:\.\d+)?", s)
    return [float(n) for n in nums if n not in ("", "-")]


def _fn_close(a, b, tol=0.01):
    return abs(a - b) <= tol


def _fn_log_base_inverted(nr, expected, *args):
    l = _fn_nums(nr); e = _fn_nums(expected)
    if len(l) != 1 or len(e) != 1: return False
    return _fn_close(l[0], -e[0]) and not _fn_close(l[0], e[0])


def _fn_log_of_base_confusion(nr, expected, *args):
    l = _fn_nums(nr); e = _fn_nums(expected)
    if not l or not e: return False
    return 1.0 in l and not _fn_close(e[0], 1.0)


def _fn_intercept_swapped(nr, expected, *args):
    l = _fn_nums(nr); e = _fn_nums(expected)
    if len(l) != 2 or len(e) != 2: return False
    return _fn_close(l[0], e[1]) and _fn_close(l[1], e[0])


def _fn_inverse_wrong_base(nr, expected, *args):
    l = str(nr or "").lower().replace(" ", "")
    e = str(expected or "").lower().replace(" ", "")
    for prefix in ("y=", "f^(-1)(x)=", "f^-1(x)=", "f^{-1}(x)="):
        l = l.replace(prefix, ""); e = e.replace(prefix, "")
    if not (l and e): return False
    if ("-x" in l) == ("-x" in e): return False
    return any(c.isdigit() for c in l) and any(c.isdigit() for c in e)


def _fn_asymptote_x_for_y(nr, expected, *args):
    l = str(nr or "").lower().replace(" ", "")
    e = str(expected or "").lower().replace(" ", "")
    l_is_x = l.startswith("x="); l_is_y = l.startswith("y=")
    e_is_x = e.startswith("x="); e_is_y = e.startswith("y=")
    if not ((l_is_x and e_is_y) or (l_is_y and e_is_x)): return False
    return l.split("=")[-1] == e.split("=")[-1]


def _fn_inequality_direction(nr, expected, *args):
    l = str(nr or "").lower().replace(" ", "")
    e = str(expected or "").lower().replace(" ", "")
    if not any(op in l for op in ("<", ">", "≤", "≥")): return False
    if not any(op in e for op in ("<", ">", "≤", "≥")): return False
    if set(_fn_nums(l)) != set(_fn_nums(e)): return False
    return (l.count("<") == e.count(">")) and (l.count(">") == e.count("<"))


def _register_functions_log_rules():
    candidates = [
        "functions.log.value_at_point", "functions.log.evaluate",
        "functions.log.solve", "functions.function.inverse",
        "functions.log.inverse", "functions.log.asymptote",
        "functions.log.intercept", "functions.log.graph",
        "functions.inequality.range",
    ]
    registered = []
    for skill in candidates:
        if skill not in RULES:
            continue
        rules = [
            ("M_LOG_BASE_INVERTED", ErrorType.CONCEPTUAL,
             "Log base inversion - answer has opposite sign.", _fn_log_base_inverted),
            ("M_LOG_OF_BASE_CONFUSION", ErrorType.CONCEPTUAL,
             "Thought log_base(base) = 1, but it's the exponent that's 1.", _fn_log_of_base_confusion),
            ("M_INTERCEPT_SWAPPED", ErrorType.CONCEPTUAL,
             "Swapped x and y coordinates.", _fn_intercept_swapped),
            ("M_INVERSE_WRONG_BASE", ErrorType.PROCEDURAL,
             "Inverse has wrong exponent sign.", _fn_inverse_wrong_base),
            ("M_ASYMPTOTE_X_FOR_Y", ErrorType.CONCEPTUAL,
             "Wrote x = ... when asymptote is y = ...", _fn_asymptote_x_for_y),
            ("M_INEQUALITY_DIRECTION", ErrorType.PROCEDURAL,
             "Inequality direction reversed.", _fn_inequality_direction),
        ]
        existing = {r[0] for r in RULES[skill]}
        for rule in rules:
            if rule[0] not in existing:
                RULES[skill].insert(0, rule)
        registered.append(skill)
    return registered


_registered_fn = _register_functions_log_rules()

if not _registered_fn:
    for _fallback_skill in ("functions.generic", "functions.log.generic"):
        if _fallback_skill not in RULES:
            RULES[_fallback_skill] = []
        RULES[_fallback_skill].insert(0,
            ("M_LOG_BASE_INVERTED", ErrorType.CONCEPTUAL,
             "Log base inversion - answer has opposite sign.", _fn_log_base_inverted))
    print(f"[diagnosis] WARN: no functions.* skill found. Registered under functions.generic. Existing skills with 'function' or 'log': {[k for k in RULES if 'function' in k.lower() or 'log' in k.lower()]}",
          file=_fn_sys.stderr)

# ============================================================================
# FUNCTIONS/LOG - broad re-registration + fraction-base rule (2026-11-02 pass 2)
# ============================================================================

def _fn_log_fraction_base_positive(nr, expected, *args):
    """Expected value is negative (fraction base with argument > 1) but learner
    gave a positive number. Catches t=3 or t=1/3 when log_{1/3}(3) = -1."""
    l = _fn_nums(nr)
    e = _fn_nums(expected)
    if not l or not e:
        return False
    if e[0] >= 0:
        return False
    if len(l) <= len(e):
        return False
    return any(v > 0 for v in l)


def _register_log_rules_broad():
    """Register log rules under every functions.* skill that exists."""
    rules = [
        ("M_LOG_FRACTION_BASE_POSITIVE", ErrorType.CONCEPTUAL,
         "Fraction base gives a negative log value. You wrote a positive one.",
         _fn_log_fraction_base_positive),
        ("M_LOG_BASE_INVERTED", ErrorType.CONCEPTUAL,
         "Log base inversion - answer has opposite sign.", _fn_log_base_inverted),
        ("M_LOG_OF_BASE_CONFUSION", ErrorType.CONCEPTUAL,
         "Thought log_base(base) = 1, but it's the exponent that's 1.",
         _fn_log_of_base_confusion),
        ("M_INTERCEPT_SWAPPED", ErrorType.CONCEPTUAL,
         "Swapped x and y coordinates.", _fn_intercept_swapped),
        ("M_INVERSE_WRONG_BASE", ErrorType.PROCEDURAL,
         "Inverse has wrong exponent sign.", _fn_inverse_wrong_base),
        ("M_ASYMPTOTE_X_FOR_Y", ErrorType.CONCEPTUAL,
         "Wrote x = ... when asymptote is y = ...", _fn_asymptote_x_for_y),
        ("M_INEQUALITY_DIRECTION", ErrorType.PROCEDURAL,
         "Inequality direction reversed.", _fn_inequality_direction),
    ]
    touched = []
    for skill in list(RULES.keys()):
        if not skill.startswith("functions."):
            continue
        existing = {r[0] for r in RULES[skill]}
        for rule in rules:
            if rule[0] not in existing:
                RULES[skill].insert(0, rule)
        touched.append(skill)
    return touched


_touched_skills = _register_log_rules_broad()
if _touched_skills:
    print(f"[diagnosis] Log rules registered under: {_touched_skills}", file=_fn_sys.stderr)
else:
    print(f"[diagnosis] WARN: no functions.* skill found to register log rules under.",
          file=_fn_sys.stderr)

# ============================================================================
# FUNCTIONS.LOG.VALUE — actual skill_id Q4.1 loads under (2026-11-02)
# ============================================================================
if "functions.log.value" in RULES:
    _existing = {r[0] for r in RULES["functions.log.value"]}
    _new_rules = [
        ("M_LOG_FRACTION_BASE_POSITIVE", ErrorType.CONCEPTUAL,
         "Fraction base gives a negative log value. You wrote a positive one.",
         _fn_log_fraction_base_positive),
        ("M_LOG_BASE_INVERTED", ErrorType.CONCEPTUAL,
         "Log base inversion - answer has opposite sign.", _fn_log_base_inverted),
        ("M_LOG_OF_BASE_CONFUSION", ErrorType.CONCEPTUAL,
         "Thought log_base(base) = 1, but it's the exponent that's 1.",
         _fn_log_of_base_confusion),
        ("M_CALCULATION_ERROR", ErrorType.PROCEDURAL,
         "Arithmetic slip in the log calculation.", _calc_error_generic),
    ]
    for rule in _new_rules:
        if rule[0] not in _existing:
            RULES["functions.log.value"].insert(0, rule)
    print(f"[diagnosis] Registered {len(_new_rules)} rules under functions.log.value",
          file=_fn_sys.stderr)
else:
    RULES["functions.log.value"] = [
        ("M_LOG_FRACTION_BASE_POSITIVE", ErrorType.CONCEPTUAL,
         "Fraction base gives a negative log value. You wrote a positive one.",
         _fn_log_fraction_base_positive),
        ("M_LOG_BASE_INVERTED", ErrorType.CONCEPTUAL,
         "Log base inversion - answer has opposite sign.", _fn_log_base_inverted),
        ("M_LOG_OF_BASE_CONFUSION", ErrorType.CONCEPTUAL,
         "Thought log_base(base) = 1, but it's the exponent that's 1.",
         _fn_log_of_base_confusion),
        ("M_CALCULATION_ERROR", ErrorType.PROCEDURAL,
         "Arithmetic slip in the log calculation.", _calc_error_generic),
    ]
    print("[diagnosis] CREATED functions.log.value with 4 rules", file=_fn_sys.stderr)

# ============================================================================
# DBE-AUDITED TEACHING UNITS (2026-11-03)
# Every rule below is a full teaching lesson, not a label.
# Source: data/processed/diagnostics/diagnostic_errors_v9.csv (2014-2025)
# ============================================================================

TEACHINGS = {
"M_LOG_BASE_INVERTED": (
        "You inverted the base, but kept the positive exponent.\n\n"
        "  A log and its base are a team. If you invert the base (e.g., 1/3 instead of 3),\n"
        "  you must also flip the sign of the answer.\n\n"
        "  Example: log_{1/3}(3) = -1, not 1.\n"
        "  Because (1/3)^-1 = 3.\n\n"
        "  Check your working: did you flip the sign when you inverted the base?"
    ),
    "M_SIGN_ERROR_READING_ROOT": (
        "You read the root, but the sign is flipped.\n\n"
        "  When you factorise or read from a graph, remember: (x - 3) means x = +3, not -3.\n"
        "  The sign inside the bracket is the opposite of the root.\n\n"
        "  Check your working: did you flip the sign when you moved the term to the other side?"
    ),
    "M_INCOMPLETE_ROOTS": (
        "You gave one root, but this is a quadratic equation.\n\n"
        "  A quadratic equation (highest power is x^2) almost always has TWO roots.\n"
        "  If you have x^2 = 16, then x = 4 OR x = -4.\n\n"
        "  Check your working: did you drop the negative root? Did you divide by x and lose a solution?"
    ),
    "M_ALG_SIGN_FLIP_FACTOR": (
        "The signs in your brackets are wrong.\n\n"
        "  When factorising x^2 + 5x + 6, you need two numbers that multiply to +6 and add to +5.\n"
        "  The numbers are +2 and +3, so the brackets are (x + 2)(x + 3).\n\n"
        "  Check your working: do the signs inside the brackets add up to the middle term?"
    ),
    "M_SIGN_ERROR_FACTORISATION": (
        "You factorised correctly, but flipped a sign in the final step.\n\n"
        "  If (x + 2)(x + 3) = 0, then x + 2 = 0 or x + 3 = 0.\n"
        "  This gives x = -2 or x = -3 (the signs flip when you move them across the equals sign).\n\n"
        "  Check your working: did you flip the sign when solving for x?"
    ),
    "M_CALCULATION_ERROR": (
        "Your method is right, but the final number is wrong.\n\n"
        "  This is a calculation error, not a misunderstanding. Go back to your last step and recalculate carefully.\n"
        "  Did you drop a negative sign? Did you type the wrong number into your calculator?\n\n"
        "  Rewrite the calculation on a fresh line to double-check."
    ),
    "M_LOG_FRACTION_BASE_POSITIVE": (
        "You kept the answer positive, but the base is a fraction.\n\n"
        "  If the base is between 0 and 1 (like 1/2 or 1/3), the logarithm of a whole number is NEGATIVE.\n"
        "  Example: log_{1/2}(4) = -2.\n"
        "  Because (1/2)^-2 = 4.\n\n"
        "  Check your working: did you flip the sign because the base is less than 1?"
    ),
    "M_3D_WRONG_RATIO": (
        "You used the wrong trigonometric ratio for the 3D triangle.\n\n"
        "  In 3D trig, identify the right-angled triangle first.\n"
        "  Label the sides opposite, adjacent, and hypotenuse relative to the angle you are working with.\n"
        "  Then choose SOH CAH TOA based on which sides you have and which side you need.\n\n"
        "  Check your working: did you use the hypotenuse instead of the adjacent side?"
    ),
    "M_COORDINATE_SWAP": (
        "You swapped x and y.\n\n"
        "  A point is always written (x; y) — x comes first.\n"
        "  Read the question again: which value is x, and which is y?\n\n"
        "  Check your working: did you swap the values when writing the coordinates?"
    ),
    "M_INEQ_SIGN_FLIP": (
        "Your interval boundaries are almost right, but one sign is flipped.\n\n"
        "  When you multiply or divide an inequality by a negative number, the inequality sign FLIPS.\n"
        "  Example: -2x > 6 becomes x < -3, not x > -3.\n\n"
        "  Check your working: did you flip the sign when you divided by a negative?"
    ),
    "M_INEQ_EQUATION_FORM": (
        "You wrote an equation, but this is an inequality.\n\n"
        "  Inequalities need interval notation or a comparison symbol: x < a, x > b, or x < a or x > b.\n"
        "  Using '=' when the question says 'inequality' loses the mark.\n\n"
        "  Check your working: did you end with 'x = ...' instead of 'x < ...' or 'x > ...'?"
    ),
    "M_INEQ_MISSING_INTERVAL": (
        "You found one interval, but there is a second one.\n\n"
        "  A quadratic inequality usually has TWO parts joined by 'or'.\n"
        "  Example: x^2 > 9 means x > 3 OR x < -3.\n"
        "  Both intervals are required for full marks.\n\n"
        "  Check your working: did you write both parts with 'or' between them?"
    ),
    "M_SURD_CALCULATION_ERROR": (
        "The method is right, but the final number is wrong.\n\n"
        "  In surd equations, you must square both sides and then REJECT any extraneous root.\n"
        "  Check every root against the original equation — one of them may not work.\n\n"
        "  Check your working: did you square both sides fully, and reject the root that fails?"
    ),
    "M_COORDINATE_SIGN_FLIP": (
        "The number is right, but one sign is flipped.\n\n"
        "  When writing coordinates, the sign inside the bracket corresponds to the position on the axes.\n"
        "  Left of the y-axis = negative x. Below the x-axis = negative y.\n\n"
        "  Check your working: are both signs correct for where the point lies?"
    ),
    "M_INCOMPLETE_PAIR": (
        "You found the x values but not the y values.\n\n"
        "  A simultaneous equation answer needs BOTH x and y as a pair.\n"
        "  Substitute your x-value back into one of the original equations to find y.\n\n"
        "  Check your working: did you give the answer as (x; y)?"
    ),
    "M_UNITS_IN_ANSWER": (
        "Your numbers are right, but you attached units.\n\n"
        "  In 'solve for x' questions, the answer is just a number — no units.\n"
        "  Units are for real-world quantities (length, money, time), not for algebraic variables.\n\n"
        "  Check your working: did you write 'x = 5 cm' instead of just 'x = 5'?"
    ),
    "M_INCORRECT_SUBSTITUTION": (
        "You did not write the equation in standard form before substituting.\n\n"
        "  The quadratic formula only works when the equation is in the form ax^2 + bx + c = 0.\n"
        "  If you have 2x^2 + 1 = 4x, you must first move the 4x to the left: 2x^2 - 4x + 1 = 0.\n"
        "  Only then can you identify a = 2, b = -4, c = 1.\n\n"
        "  Check your working: did you set the equation to zero before using the formula?"
    ),
    "M_INEQ_TREATED_AS_EQUATION": (
        "You solved for x, but this is an inequality, not an equation.\n\n"
        "  When you factorise x^2 - 2x - 3 > 0, you find the critical values x = 3 and x = -1.\n"
        "  But the answer is not 'x = 3 or x = -1'. The answer is an interval: x < -1 or x > 3.\n"
        "  Draw a quick sketch of the parabola to see where it is above the x-axis.\n\n"
        "  Check your working: did you write your answer as an inequality (x < ... or x > ...)?"
    ),
    "M_EXP_LAW_MISAPPLIED": (
        "You applied the exponent laws incorrectly.\n\n"
        "  Remember: 2^(2x) = (2^x)^2, not 2^(x^2). And 2^(x+2) = 4 * 2^x, not 2^x + 4.\n"
        "  When exponents add, they multiply: 2^(x+2) = 2^x * 2^2 = 4 * 2^x.\n\n"
        "  Check your working: did you expand the exponent rules correctly before substituting?"
    ),
    "M_EXTRANEOUS_ROOT_NOT_REJECTED": (
        "You found a root, but you did not check if it is valid.\n\n"
        "  When you square both sides of an equation (or multiply by a variable), you can introduce false roots.\n"
        "  Always substitute your answers back into the ORIGINAL equation.\n"
        "  If the original equation has a square root, the value inside the root cannot be negative, and the root itself cannot be negative.\n\n"
        "  Check your working: did you test both roots in the original equation?"
    ),
    "M_INSUFFICIENT_WORKING__algebra.quadratic.solve": (
        "You wrote the answer, but you skipped the quadratic formula steps.\n\n"
        "  The examiner gives marks for the METHOD: 1 mark for standard form (ax^2 + bx + c = 0), 1 mark for correct substitution into the formula, then marks for each root.\n"
        "  If you skip straight to the answer, you lose the method marks even when the answer is right.\n\n"
        "  Check your working: did you write out the equation in standard form, then substitute into x = (-b ± sqrt(b^2 - 4ac)) / 2a?"
    ),
    "M_INSUFFICIENT_WORKING__algebra.quadratic.inequality": (
        "You wrote the answer, but you skipped the inequality reasoning.\n\n"
        "  The examiner gives marks for: 1 mark for factorising (or critical values), 1 mark for correct interval testing, 1 mark for the final inequality answer.\n"
        "  Writing only the answer (e.g., 'x < -1 or x > 3') without showing how you found the critical values loses method marks.\n\n"
        "  Check your working: did you solve the equation first, draw a number line or parabola, then read off the interval?"
    ),
    "M_INSUFFICIENT_WORKING__algebra.exponential.solve": (
        "You wrote the answer, but you skipped the exponential substitution.\n\n"
        "  The examiner gives marks for: 1 mark for the substitution (e.g., let k = 2^x), 1 mark for the resulting quadratic, 1 mark for solving it, and 1 mark for rejecting the invalid root.\n"
        "  If you jump to the answer, you lose all of those method marks.\n\n"
        "  Check your working: did you introduce a substitution, solve the quadratic, and reject any root that would make the exponential negative?"
    ),
    "M_INSUFFICIENT_WORKING__algebra.surd.solve": (
        "You wrote the answer, but you skipped the surd manipulation.\n\n"
        "  The examiner gives marks for: 1 mark for isolating the surd, 1 mark for squaring both sides, 1 mark for solving the resulting equation, 1 mark for rejecting any extraneous root.\n"
        "  Skipping any step loses the method mark.\n\n"
        "  Check your working: did you isolate the surd, square both sides, solve, and test each root in the ORIGINAL equation?"
    ),
    "M_INSUFFICIENT_WORKING__algebra.simultaneous.solve": (
        "You wrote the answer, but you skipped the substitution steps.\n\n"
        "  The examiner gives marks for: 1 mark for isolating one variable, 1 mark for substituting into the other equation, 1 mark for the resulting standard form, and then marks for each value of x and y.\n"
        "  If you jump straight to the answer, you lose every method mark even if the answer is correct.\n\n"
        "  Check your working: did you isolate a variable, substitute, solve for both values, and give the final answer as coordinate pairs?"
    ),
    "M_INVERSE_ALWAYS_LOG": (
"f-inverse(x) doesn't mean 'log'. It means 'the inverse of f'.\n\n"
"  Each function family has its own inverse family:\n"
"    exponential (b^x)      <->  log (log_b x)\n"
"    log (log_b x)          <->  exponential (b^x)\n"
"    parabola (x^2)         <->  square root (sqrt(x))\n"
"    straight line (mx+c)   <->  straight line\n"
"    hyperbola (a/(x+p)+q)  <->  hyperbola\n\n"
"  The only family whose inverse is a log is the exponential family. "
"If your original isn't exponential, your inverse isn't log. Match the family."
),

"M_ASYMPTOTE_NO_EQUATION": (
"An asymptote is a line. And a line has an equation - it starts with 'x = ' "
"or 'y = '.\n\n"
"  Writing '-6' when the answer is 'x = -6' is like writing '7' when someone "
"asks for the equation of a line. The number is right, the form is wrong, "
"and you lose the mark.\n\n"
"  Vertical? 'x = [number]'. Horizontal? 'y = [number]'. The '= ' is part "
"of the answer, not decoration."
),

"M_LOG_NOTATION_CONFUSION": (
"A log has two parts besides the word 'log':\n\n"
"  - The BASE - small, low, subscript: log_2\n"
"  - The ARGUMENT - what you're taking the log of, inside brackets: (8)\n\n"
"  log_2(8) = 3 means '2 to the power of 3 equals 8'. Read it out loud: "
"'log base 2 of 8'.\n\n"
"  If the base is 0.78 and the argument is 0.37, the answer is log_0.78(0.37) - "
"base low, argument inside. Not log_0.37(0.78). The base is the small "
"ground-level number. Say it out loud before you write it."
),

"M_INVERSE_RESTRICTION_IGNORED": (
"When a function is restricted, that restriction travels through to the "
"inverse. If the original only uses x <= 0, the inverse only uses one "
"branch. The ± is NOT automatically right - it depends on the original's "
"domain.\n\n"
"  Two checks before you write ±:\n"
"    1. What's the original's domain? (e.g. x <= 0)\n"
"    2. Which branch of the inverse produces outputs that match that domain?\n\n"
"  The branch that doesn't match the restriction gets rejected - and you write "
"why. '±sqrt(-3x)' becomes '-sqrt(-3x)' because the original is restricted "
"to x <= 0. The inverse must land on non-positive x values, and only the "
"negative branch does."
),

"M_INVERSE_IS_Y_AXIS_REFLECTION": (
"The inverse of a function is specifically the reflection across the line "
"y = x. Not the y-axis, not the x-axis - y = x.\n\n"
"  Why y = x? Because the inverse swaps the roles of x and y. When you swap "
"x and y, every point (a, b) becomes (b, a). That's precisely what "
"reflecting across y = x does.\n\n"
"  Reflect across y-axis (x=0)? (a, b) -> (-a, b). That's f(-x), not f-inverse.\n"
"  Reflect across x-axis (y=0)? (a, b) -> (a, -b). That's -f(x), not f-inverse.\n"
"  Reflect across y=x? (a, b) -> (b, a). That's the inverse.\n\n"
"  Only y = x. Remember it by the swap: x becomes y, y becomes x."
),

"M_LOG_OF_NEGATIVE_REMOVED": (
"You cannot take the log of a negative number. It's undefined. Log is the "
"inverse of exponential, and b^x is always positive - so log only accepts "
"positive arguments.\n\n"
"  If your equation gives you log(-3), the equation itself is wrong. Not "
"because the log function failed, but because the algebra that led you there "
"made a sign error. Go back and re-check the step where you took the log.\n\n"
"  Don't cross out the minus. Find where the minus shouldn't have been."
),

"M_INVERSE_RANGE_CONFUSION": (
"Domain and range swap when you invert:\n\n"
"  Domain of f = Range of f-inverse\n"
"  Range of f  = Domain of f-inverse\n\n"
"  When a question asks about x-values on f-inverse, you're really asking about "
"y-values on f. When it asks about y-values on f-inverse, you're asking about "
"x-values on f.\n\n"
"  If you know f's domain and range, you know f-inverse's - you just swap them. "
"But remember: domain is always expressed in x. Range is always in y."
),

"M_INVERSE_BASE_EXPONENT_SWAP": (
"The inverse of log_b(x) is b^x. The base stays the base. The exponent "
"becomes the exponent. Nothing swaps.\n\n"
"  Where does the confusion come from? The inverse of x^3 is x^(1/3) - the "
"exponent flips between 3 and 1/3 because you're undoing 'raise to the 3rd'. "
"But log is not 'raise to the 3rd'. Log is 'what power do I raise the base "
"to?'. Its inverse is 'raise the base to that power'.\n\n"
"  log_3(x) = y means 3^y = x. The inverse undoes this: y = 3^x. Base 3, "
"exponent x.\n\n"
"  Base stays base. The confusion is between power functions (x^3 <-> x^(1/3)) "
"and exponential functions (log_3 <-> 3^x). Different families, different "
"inverse rules."
),

"M_DOMAIN_INVERSE_CONFUSION": (
"Domain is always a set of x-values. Range is always a set of y-values. "
"Always. No exceptions, even for the inverse.\n\n"
"  What changes is which values are in each set:\n"
"    Domain of f-inverse = Range of f (but written as x-values)\n"
"    Range of f-inverse  = Domain of f (but written as y-values)\n\n"
"  So if f has range y in (0, infinity), the inverse's domain is x in "
"(0, infinity). The set comes from the original's range; the label stays x.\n\n"
"  If you write 'y in (0, infinity)' when the question asked for the domain "
"of f-inverse - the values are right, the label is wrong. Domain = x."
),

"M_ASYMPTOTE_WRONG_FORM": (
"An asymptote is a fixed line, not a parameter. Two errors I see:\n\n"
"  Error 1 - parameter confusion. You wrote 'y = -8 = q'. The q is a "
"parameter (a letter that holds a value). The asymptote is the value itself: "
"'y = -8'. Strip the q. Write the line.\n\n"
"  Error 2 - domain exclusion. You wrote 'x in R, x = 3'. That says 'x is "
"every real number AND x equals 3'. But the asymptote means x CANNOT equal 3. "
"It should be 'x in R, x != 3'.\n\n"
"  Rule of thumb:\n"
"    Asymptote as a line: 'x = 3' or 'y = -8' (with =)\n"
"    Asymptote as a domain restriction: 'x != 3' (with !=)\n\n"
"  Two different contexts. The asymptote itself has =. The domain tells you "
"what x can't be, so !=."
),
}


def get_teaching(rule_id, skill_id=None):
    """Return full teaching text for a rule, or None if no lesson authored.
    
    If skill_id is provided, try the skill-specific variant first
    (e.g., M_INSUFFICIENT_WORKING__algebra.quadratic.solve),
    then fall back to the generic one.
    """
    if skill_id and rule_id:
        skill_key = f"{rule_id}__{skill_id}"
        if skill_key in TEACHINGS:
            return TEACHINGS[skill_key]
    return TEACHINGS.get(rule_id)


# ============================================================================
# DBE-audited predicates (conservative — better to miss than false-fire)
# ============================================================================

def _fn_inverse_always_log(nr, expected, *args):
    nrs = str(nr or "").lower()
    exps = str(expected or "").lower()
    if "log" not in nrs:
        return False
    if "log" in exps:
        return False
    # Expected is a non-log inverse: y=..., contains sqrt or x^ or a linear form
    return (("sqrt" in exps) or ("√" in exps) or ("^" in exps)
            or (exps.startswith("y =") and "x" in exps))


def _fn_asymptote_no_equation(nr, expected, *args):
    import re
    nrs = str(nr or "").strip()
    exps = str(expected or "").strip().lower()
    # Expected is exactly "x = N" or "y = N" (single number)
    if not re.match(r"^[xy]\s*=\s*-?\d+(\.\d+)?$", exps):
        return False
    # Learner wrote just a bare number
    return bool(re.match(r"^-?\d+(\.\d+)?$", nrs))


def _fn_log_notation_confusion(nr, expected, *args):
    # Both contain "log" but the base/argument ordering differs.
    # Conservative: only fire when both are single log expressions.
    import re
    nrs = str(nr or "").lower().replace(" ", "")
    exps = str(expected or "").lower().replace(" ", "")
    if "log" not in nrs or "log" not in exps:
        return False
    # Extract all numbers from each
    nums_l = re.findall(r"\d+(?:\.\d+)?", nrs)
    nums_e = re.findall(r"\d+(?:\.\d+)?", exps)
    if len(nums_l) < 2 or len(nums_e) < 2:
        return False
    # First two numbers swapped?
    return nums_l[0] == nums_e[1] and nums_l[1] == nums_e[0]


def _fn_inverse_restriction_ignored(nr, expected, *args):
    nrs = str(nr or "")
    exps = str(expected or "")
    return ("±" in nrs or "+/-" in nrs or "+ or -" in nrs) and "±" not in exps \
        and ("sqrt" in exps.lower() or "√" in exps)


def _fn_inverse_y_axis_reflection(nr, expected, *args):
    # Hard to detect from text alone. Conservative: skip (LLM fallback handles).
    return False


def _fn_log_of_negative(nr, expected, *args):
    import re
    nrs = str(nr or "").lower()
    return bool(re.search(r"log\s*_?[a-z0-9]*\s*\(\s*-\d", nrs))


def _fn_inverse_range_confusion(nr, expected, *args):
    # Learner used y-labels when x expected, or vice versa (with same numeric bound)
    import re
    nrs = str(nr or "").lower().replace(" ", "")
    exps = str(expected or "").lower().replace(" ", "")
    l_has_y = "y∈" in nrs or "y>" in nrs or "y<" in nrs or "y>=" in nrs or "y<=" in nrs
    l_has_x = "x∈" in nrs or "x>" in nrs or "x<" in nrs or "x>=" in nrs or "x<=" in nrs
    e_has_y = "y∈" in exps or "y>" in exps or "y<" in exps
    e_has_x = "x∈" in exps or "x>" in exps or "x<" in exps
    if not (e_has_x or e_has_y):
        return False
    # Labels flipped?
    if (e_has_x and l_has_y and not l_has_x):
        return True
    if (e_has_y and l_has_x and not l_has_y):
        return True
    return False


def _fn_inverse_base_exp_swap(nr, expected, *args):
    import re
    nrs = str(nr or "").lower().replace(" ", "")
    exps = str(expected or "").lower().replace(" ", "")
    # Expected looks like "y=b^x" pattern (base with variable exponent)
    exp_match = re.match(r"^y=(\d+)(?:\^|\*\*|_)?\(?([a-z])\)?$", exps)
    if not exp_match:
        return False
    base_e = exp_match.group(1)
    # Learner wrote "y=x^(1/base)" pattern
    learner_match = re.match(rf"^y=([a-z])\^?\(?1/{base_e}\)?$", nrs)
    return bool(learner_match)


def _fn_domain_inverse_confusion(nr, expected, *args):
    # Overlaps with range confusion but specific to domain context
    return False  # handled by M_INVERSE_RANGE_CONFUSION for now


def _fn_asymptote_wrong_form(nr, expected, *args):
    import re
    nrs = str(nr or "").lower().replace(" ", "")
    exps = str(expected or "").lower().replace(" ", "")
    # Error 1: "= q" or "= p" parameter confusion in learner
    if re.search(r"=[qpk]\b", nrs) and not re.search(r"=[qpk]\b", exps):
        return True
    # Error 2: learner wrote "x=k" when expected has "x!=k" (or reverse)
    if re.search(r"x=\d", nrs) and re.search(r"x≠\d|x!=\d", exps):
        return True
    return False


# ============================================================================
# Register all 10 teaching units under every functions.* skill
# ============================================================================

def _register_dbe_audited_rules():
    dbe_rules = [
        ("M_INVERSE_ALWAYS_LOG", ErrorType.CONCEPTUAL,
         "Reached for log when the inverse is a different family.",
         _fn_inverse_always_log),
        ("M_ASYMPTOTE_NO_EQUATION", ErrorType.CONCEPTUAL,
         "Wrote bare number where an equation is required.",
         _fn_asymptote_no_equation),
        ("M_LOG_NOTATION_CONFUSION", ErrorType.CONCEPTUAL,
         "Base and argument in wrong positions.",
         _fn_log_notation_confusion),
        ("M_INVERSE_RESTRICTION_IGNORED", ErrorType.CONCEPTUAL,
         "Kept both branches when the restriction allows only one.",
         _fn_inverse_restriction_ignored),
        ("M_INVERSE_IS_Y_AXIS_REFLECTION", ErrorType.CONCEPTUAL,
         "Reflected across the wrong axis.",
         _fn_inverse_y_axis_reflection),
        ("M_LOG_OF_NEGATIVE_REMOVED", ErrorType.PROCEDURAL,
         "Took log of a negative number - undefined.",
         _fn_log_of_negative),
        ("M_INVERSE_RANGE_CONFUSION", ErrorType.CONCEPTUAL,
         "Labeled domain/range with the wrong variable.",
         _fn_inverse_range_confusion),
        ("M_INVERSE_BASE_EXPONENT_SWAP", ErrorType.CONCEPTUAL,
         "Swapped base and exponent in the inverse.",
         _fn_inverse_base_exp_swap),
        ("M_DOMAIN_INVERSE_CONFUSION", ErrorType.CONCEPTUAL,
         "Gave domain in terms of y instead of x.",
         _fn_domain_inverse_confusion),
        ("M_ASYMPTOTE_WRONG_FORM", ErrorType.PROCEDURAL,
         "Wrote asymptote as parameter form or with wrong equality.",
         _fn_asymptote_wrong_form),
    ]
    targets = [s for s in RULES if s.startswith("functions.")]
    registered = []
    for skill in targets:
        existing = {r[0] for r in RULES[skill]}
        for rule in dbe_rules:
            if rule[0] not in existing:
                RULES[skill].insert(0, rule)
        registered.append(skill)
    return registered


_dbe_targets = _register_dbe_audited_rules()
print(f"[diagnosis] DBE-audited teaching units registered under: {_dbe_targets}",
      file=_fn_sys.stderr)
print(f"[diagnosis] TEACHINGS dict size: {len(TEACHINGS)}",
      file=_fn_sys.stderr)

# ============================================================================
# FINANCE NAMESPACE + DBE-AUDITED TEACHING UNITS (2026-11-03)
# Source: data/processed/diagnostics/diagnostic_errors_v9.csv (FIN topic, 108 rows)
# ============================================================================

# Create the four finance skills if they don't exist yet
for _fin_skill in [
    "finance.growth.compound",
    "finance.annuity.due",
    "finance.loan.amortisation",
    "finance.loan.final_payment",
]:
    if _fin_skill not in RULES:
        RULES[_fin_skill] = []


FINANCE_TEACHINGS = {
"M_FIN_FV_PV_CONFUSION": (
"Two formulas, two different questions.\n\n"
"  FV (future value): money grows. Use when asked 'how much will I have'\n"
"     or 'what will this be worth'. Formula: FV = PV(1+i)^n.\n"
"  PV (present value): money shrinks (debts, annuities). Use when asked\n"
"     'how much can I borrow' or 'what's the value now'. Formula: PV = x[1-(1+i)^-n]/i.\n\n"
"  Read the question. If the answer should be larger than the start, you want FV. "
"If smaller (like a repayment), you want PV. Don't pick the formula by matching letters — "
"pick by asking 'is the answer growing or shrinking'."
),

"M_FIN_OFF_BY_ONE": (
"The first payment is made one period after the loan is granted. This has no effect on n.\n\n"
"  n counts the number of payments, not the number of periods between the grant date "
"and the first payment.\n\n"
"  20 years, monthly payments = 240 payments, regardless of when the first one is made.\n"
"  If they say 'first payment 1 March 2024', the payments still number 240.\n\n"
"  Candidates often compute n = 239 or n = 241 by counting months on a calendar. "
"Count payments, not months. 240 payments, period."
),

"M_FIN_DEPRECIATION_CONCEPT": (
"Two depreciation methods, two different formulas:\n\n"
"  REDUCING BALANCE: value drops by a percentage of what's left.\n"
"     Formula: A = P(1 - i)^n. Exponential decay.\n"
"  STRAIGHT LINE: value drops by a fixed amount.\n"
"     Formula: A = P(1 - in). Linear decrease.\n\n"
"  P is the ORIGINAL value (starting cost). A is the BOOK value after n years.\n"
"  For depreciation, A < P (the object is worth less).\n\n"
"  If the question asks for 'book value', 'scrap value', 'value after n years', "
"you're finding A. If it gives you A and asks for i or n, work backwards. "
"Don't confuse P (the price they paid) with A (what it's worth now)."
),

"M_FIN_LOG_OF_NEGATIVE": (
"When solving for n, you'll often take logs of both sides.\n\n"
"  If your equation gives log(negative), the setup is wrong — not the calculator.\n"
"  Log is undefined for negative numbers. Go back and check:\n"
"    - Did you swap P and A? (Depreciation: A < P, not A > P)\n"
"    - Did you swap FV and PV? (Growth: FV > PV)\n"
"    - Did you misplace a sign in transposing?\n\n"
"  Don't drop the minus. Find where the minus shouldn't be."
),

"M_FIN_ROUNDING_EARLY": (
"Keep the full value in your calculator. Round ONLY at the final answer.\n\n"
"  If you round the interest rate to 2 dp before raising to the 12th power, "
"you get a different answer than if you keep the full rate.\n\n"
"  12% p.a. compounded monthly is 0.01 per month. If you round 0.12/12 = 0.01 "
"to two decimals, fine. But 7.8%/12 = 0.0065 — if you round that to 0.01, "
"you've just added 50% to the rate. Massive error.\n\n"
"  Rule: compute the exact rate (or enough decimal places), apply the formula, "
"then round the final answer to the requested precision."
),

"M_FIN_ROUND_UP_MONTHS": (
"If a loan takes 180.1 months to repay, it actually takes 181 payments.\n\n"
"  You can't make 0.1 of a payment. The 181st payment will be smaller than the rest "
"(because you only owe for 0.1 of a month's worth).\n\n"
"  Round UP, not to nearest. Any leftover fraction means one more payment.\n"
"  Same for n in any finance question — you round up to whole payments."
),

"M_FIN_SINKING_FUND_CONFUSION": (
"A sinking fund is money you SAVE to reach a future goal.\n\n"
"  Formula: F = x[(1+i)^n - 1]/i.\n\n"
"  x is the regular deposit (what you're saving each period).\n"
"  F is the future value you want to reach (e.g. to buy a replacement car).\n"
"  You deposit x every month for n months, earning interest, until you reach F.\n\n"
"  This is different from an annuity (which is the same formula, different context: "
"annuity = you RECEIVE payments, sinking fund = you MAKE payments into a growing pool).\n\n"
"  Same algebra, different story. Read what the money is doing."
),

"M_FIN_EFFECTIVE_RATE": (
"Nominal rate = the quoted annual rate. Effective rate = what you really earn after compounding.\n\n"
"  Formula: i_eff = (1 + i_nom/n)^n - 1.\n\n"
"  n is compounding periods per year. For monthly, n = 12. For quarterly, n = 4.\n\n"
"  12% p.a. compounded monthly gives an effective rate of (1 + 0.12/12)^12 - 1 = 12.68%.\n"
"  The effective rate is always HIGHER than nominal (for positive rates) because of compounding.\n\n"
"  If the question asks 'compounded', 'accumulated', 'true rate' — you probably want effective."
),

"M_FIN_MAKE_I_SUBJECT": (
"When i is inside a power (like (1+i)^n), you can't isolate it by simple algebra.\n\n"
"  Two methods:\n"
"    nth root: if both sides have (1+i)^n, take the nth root of both sides.\n"
"    logs: if you can't get both sides to the same base, take log of both sides.\n\n"
"  Example: (1+i)^5 = 1.21. Take 5th root: 1+i = 1.21^(1/5). i = 0.0389 = 3.89%.\n\n"
"  Don't try to 'move' i across the equals sign. Powers don't distribute. "
"Undo the power with root or log."
),

"M_FIN_ANNUITY_DUE": (
"Ordinary annuity: payments at the END of each period.\n"
"Annuity due: payments at the BEGINNING of each period.\n\n"
"  Annuity due is worth MORE by one compounding period, because each payment earns extra interest.\n\n"
"  Formula: FV_due = FV_ordinary × (1+i).\n"
"  Same for PV: PV_due = PV_ordinary × (1+i).\n\n"
"  Read the question: 'deposits on 1 January', 'starting immediately', 'beginning of each month' "
"— all signal annuity due. If the first deposit is at t=0 (now), you're in annuity due territory."
),

"M_FIN_PAYMENT_TIMING": (
"First payment is always one period after the loan is granted. This has no effect on n.\n\n"
"  The count of payments is what matters. 240 payments over 20 years.\n"
"  When the first one happens (1 February 2024, 1 March 2024, etc.) doesn't change n.\n\n"
"  Candidates overthink this and write n = 239 or n = 241. It's 240.\n\n"
"  Exception: if the first payment is DELAYED (e.g. 'starts paying after 6 months'), "
"then you either use PV of remaining periods or account for the missed payments separately."
),

"M_FIN_FINAL_PAYMENT_BALANCE": (
"The final payment is NOT the regular instalment — it's whatever clears the loan.\n\n"
"  Process:\n"
"    1. Find the outstanding balance after the second-to-last payment.\n"
"    2. That balance becomes PV for one more period.\n"
"    3. Final payment = balance × (1+i).\n\n"
"  This final payment is usually slightly different from the regular instalment "
"(larger if last period had interest, smaller if it's a fraction of a period).\n\n"
"  Candidates hand in the regular instalment as the final answer. Wrong — compute the balance first."
),

"M_FIN_REASONABLENESS": (
"Before you put your pen down, sanity-check the answer against the story.\n\n"
"  If the loan is at 8% and you got 45% — something is wrong. If a car bought for R250,000 "
"is worth R3 million after 5 years of depreciation — impossible. If 'how many months to repay' "
"gives 5 months on a 20-year loan — check your n.\n\n"
"  If the answer seems unreasonable, the calculation is wrong. Go back and fix it. "
"An unreasonable answer is a signal, not a final answer."
),
}


def get_finance_teaching(rule_id):
    return FINANCE_TEACHINGS.get(rule_id)


# Predicates
def _fin_fv_pv_confusion(nr, expected, *args):
    # Learner wrote a formula-based answer that's the wrong direction (FV vs PV swapped)
    nrs = str(nr or "").lower()
    exps = str(expected or "").lower()
    # Heuristic: learner's value is dramatically different from expected (order of magnitude)
    import re
    l_nums = [float(x) for x in re.findall(r"\d+(?:\.\d+)?", nrs) if x]
    e_nums = [float(x) for x in re.findall(r"\d+(?:\.\d+)?", exps) if x]
    if not l_nums or not e_nums:
        return False
    l = l_nums[0]
    e = e_nums[0]
    if e == 0:
        return False
    ratio = l / e if l != 0 else 0
    # Ratio > 3 or < 0.33 suggests formula confusion, not arithmetic slip
    return (ratio > 3 or (ratio != 0 and ratio < 0.33))


def _fin_off_by_one(nr, expected, *args):
    # n differs by exactly 1 from expected
    import re
    nrs = str(nr or "")
    exps = str(expected or "")
    l_nums = [int(x) for x in re.findall(r"\b\d+\b", nrs)]
    e_nums = [int(x) for x in re.findall(r"\b\d+\b", exps)]
    if len(l_nums) != 1 or len(e_nums) != 1:
        return False
    return abs(l_nums[0] - e_nums[0]) == 1


def _fin_log_negative(nr, expected, *args):
    import re
    nrs = str(nr or "").lower()
    return bool(re.search(r"log\s*_?[a-z0-9]*\s*\(\s*-\d", nrs))


def _fin_round_up_months(nr, expected, *args):
    # Learner rounded DOWN to floor while expected is ceil (or vice versa)
    import re
    nrs = str(nr or "")
    exps = str(expected or "")
    l_nums = [float(x) for x in re.findall(r"\d+(?:\.\d+)?", nrs)]
    e_nums = [float(x) for x in re.findall(r"\d+(?:\.\d+)?", exps)]
    if not l_nums or not e_nums:
        return False
    import math
    return (abs(l_nums[0] - math.floor(e_nums[0])) < 0.01 and
            abs(e_nums[0] - math.floor(e_nums[0])) > 0.01)


def _fin_depreciation_concept(nr, expected, *args):
    # Heuristic: learner's answer is LARGER than starting value when answer should be smaller
    # Fires on P vs A confusion
    return False  # deferred — hard to detect without full context


def _fin_sinking_fund(nr, expected, *args):
    return False  # deferred


def _fin_effective_rate(nr, expected, *args):
    return False  # deferred


def _fin_make_i_subject(nr, expected, *args):
    return False  # deferred


def _fin_annuity_due(nr, expected, *args):
    return False  # deferred


def _fin_payment_timing(nr, expected, *args):
    return _fin_off_by_one(nr, expected, *args)


def _fin_final_payment_balance(nr, expected, *args):
    # Learner handed in the regular instalment instead of computing balance
    import re
    nrs = str(nr or "")
    exps = str(expected or "")
    # Both are numbers; if they match the regular instalment exactly but expected is different
    return False  # deferred


def _fin_reasonableness(nr, expected, *args):
    return False  # deferred — this is a teaching guideline, not a rule that fires on text


# Register rules under the relevant skills
_FIN_RULES = [
    # (rule_id, error_type, message, predicate, applicable_skills)
    ("M_FIN_FV_PV_CONFUSION", ErrorType.STRATEGY,
     "Confused FV and PV formulas.", _fin_fv_pv_confusion,
     ["finance.growth.compound", "finance.annuity.due", "finance.loan.amortisation"]),
    ("M_FIN_OFF_BY_ONE", ErrorType.PROCEDURAL,
     "Off by one in n.", _fin_off_by_one,
     ["finance.loan.amortisation", "finance.loan.final_payment"]),
    ("M_FIN_LOG_OF_NEGATIVE", ErrorType.PROCEDURAL,
     "Took log of a negative number - setup wrong.", _fin_log_negative,
     ["finance.growth.compound", "finance.loan.amortisation"]),
    ("M_FIN_ROUND_UP_MONTHS", ErrorType.PROCEDURAL,
     "Rounded down when you should round up (payments are whole units).",
     _fin_round_up_months,
     ["finance.growth.compound", "finance.loan.amortisation"]),
    ("M_FIN_DEPRECIATION_CONCEPT", ErrorType.CONCEPTUAL,
     "Confused reducing balance with straight line, or P with A.",
     _fin_depreciation_concept, ["finance.growth.compound"]),
    ("M_FIN_SINKING_FUND_CONFUSION", ErrorType.STRATEGY,
     "Confused sinking fund with annuity.", _fin_sinking_fund,
     ["finance.annuity.due"]),
    ("M_FIN_EFFECTIVE_RATE", ErrorType.STRATEGY,
     "Confused nominal with effective rate.", _fin_effective_rate,
     ["finance.growth.compound"]),
    ("M_FIN_MAKE_I_SUBJECT", ErrorType.PROCEDURAL,
     "Could not isolate i from (1+i)^n.", _fin_make_i_subject,
     ["finance.growth.compound"]),
    ("M_FIN_ANNUITY_DUE", ErrorType.CONCEPTUAL,
     "Used ordinary annuity formula when payments were at the beginning.",
     _fin_annuity_due, ["finance.annuity.due"]),
    ("M_FIN_FINAL_PAYMENT_BALANCE", ErrorType.PROCEDURAL,
     "Handed in regular instalment instead of computing balance.",
     _fin_final_payment_balance, ["finance.loan.final_payment"]),
    ("M_FIN_ROUNDING_EARLY", ErrorType.PROCEDURAL,
     "Rounded mid-calculation (should be final answer only).",
     lambda nr, expected, *args: False,  # hard to detect from text alone
     ["finance.growth.compound", "finance.annuity.due", "finance.loan.amortisation"]),
    ("M_FIN_REASONABLENESS", ErrorType.STRATEGY,
     "Answer doesn't match the story's reality check.",
     _fin_reasonableness,
     ["finance.growth.compound", "finance.annuity.due", "finance.loan.amortisation", "finance.loan.final_payment"]),
]

_registered_count = 0
for rule_id, etype, msg, pred, skills in _FIN_RULES:
    for skill in skills:
        if skill not in RULES:
            continue
        existing = {r[0] for r in RULES[skill]}
        if rule_id not in existing:
            RULES[skill].insert(0, (rule_id, etype, msg, pred))
            _registered_count += 1

print(f"[diagnosis] Finance rules registered: {_registered_count} rule-skill pairs", file=_fn_sys.stderr)
print(f"[diagnosis] FINANCE_TEACHINGS: {len(FINANCE_TEACHINGS)} teaching units", file=_fn_sys.stderr)

# ============================================================================
# CALCULUS NAMESPACE + TEACHING UNITS (2026-11-03)
# ============================================================================

for _calc_skill in [
    "calculus.first_principles",
    "calculus.rules",
    "calculus.cubic",
    "calculus.optimisation",
]:
    if _calc_skill not in RULES:
        RULES[_calc_skill] = []

CALC_TEACHINGS = {
"M_CALC_LIMIT_SKIP": (
"First principles has three required steps, all shown on paper:\n"
"  1. f(x+h) substituted and expanded.\n"
"  2. [f(x+h) - f(x)]/h simplified (the h must cancel).\n"
"  3. Limit as h approaches 0 = the answer.\n\n"
"  Writing just 'f-prime(x) = ...' loses the method marks. The marker wants to see h cancel before the limit is taken."
),
"M_CALC_POWER_SIGN": (
"Power rule: d/dx(x^n) = nx^(n-1).\n\n"
"  - Coefficient stays in front.\n"
"  - Exponent drops by 1.\n"
"  - Sign of the term stays with its coefficient.\n\n"
"  For x^-3: derivative is -3x^-4. The minus is part of -3, not of the exponent.\n"
"  For -2x^4: derivative is -8x^3. The negative stays."
),
"M_CALC_QUOTIENT_SPLIT": (
"Split first, differentiate second.\n\n"
"  y = (Ax^n + B)/x^k  ->  y = Ax^(n-k) + Bx^(-k)  ->  dy/dx = A(n-k)x^(n-k-1) - Bkx^(-k-1).\n\n"
"  A quotient rule on x^2 denominators is overkill and adds errors. The split is a factorisation step, not differentiation."
),
"M_CALC_TP_NO_Y": (
"Turning point = coordinate pair (x; y), not just x.\n\n"
"  Step 1: f'(x) = 0, solve for x.\n"
"  Step 2: substitute x back into f(x) to get y.\n"
"  Step 3: answer as (x; y).\n\n"
"  Handing in just the x-value loses the y-mark. A turning point is a point."
),
"M_CALC_CONCAVITY_SIGN": (
"Concave up means f'' > 0. Concave down means f'' < 0.\n\n"
"  - Concave up: the curve looks like a cup, opens upward.\n"
"  - Concave down: the curve looks like a cap, opens downward.\n\n"
"  Candidates often flip the inequality. Check: 'concave down' -> solve f'' < 0, then your interval should be where the curve looks like a cap."
),
"M_CALC_TANGENT_RANGE": (
"Line-cubic intersection count:\n"
"  - 1 intersection: line above or below both turning points.\n"
"  - 2 intersections: exactly at a tangency (line just touches at one turning point).\n"
"  - 3 intersections: line between the two tangency heights.\n\n"
"  Find the two tangency t-values (set f'(x) = m, solve for x, then t = f(x) - mx). The answer is between them."
),
"M_CALC_OPT_MISS_SUB": (
"Optimisation requires a constraint substitution.\n\n"
"  1. The quantity to optimise has two variables (e.g. volume with r and h).\n"
"  2. A constraint relates them (e.g. perimeter fixed).\n"
"  3. Solve the constraint for one variable, substitute into the optimise formula to get one-variable function.\n"
"  4. Differentiate, set to 0, solve.\n\n"
"  Skipping the substitution leaves two variables. You can't differentiate with respect to x if y is still in the formula."
),
"M_CALC_DERIV_AT_POINT": (
"Gradient at a point vs point at a point:\n"
"  - f'(a) gives the SLOPE at x = a.\n"
"  - f(a) gives the Y-VALUE at x = a.\n\n"
"  For a tangent line: y - f(a) = f'(a)(x - a). Two different numbers from the same a. Don't mix them."
),
}


def get_calc_teaching(rule_id):
    return CALC_TEACHINGS.get(rule_id)


# Predicates
def _calc_tp_no_y(nr, expected, *args):
    import re
    nrs = str(nr or "").strip()
    exps = str(expected or "").strip()
    # Expected is coordinate pair like "(5; -36)"
    if "(" not in exps or ";" not in exps:
        return False
    # Learner just gave a number or x= value
    if re.match(r"^-?\d+(?:\.\d+)?$", nrs):
        return True
    if re.match(r"^x\s*=\s*-?\d+", nrs.lower()):
        return True
    return False


def _calc_concavity_sign(nr, expected, *args):
    import re
    nrs = str(nr or "").lower().replace(" ", "")
    exps = str(expected or "").lower().replace(" ", "")
    # Both are inequalities with the same boundary but opposite direction
    l_match = re.match(r"^x([<>])(-?\d+(?:\.\d+)?)$", nrs)
    e_match = re.match(r"^x([<>])(-?\d+(?:\.\d+)?)$", exps)
    if not (l_match and e_match):
        return False
    return l_match.group(2) == e_match.group(2) and l_match.group(1) != e_match.group(1)


def _calc_tangent_range(nr, expected, *args):
    import re
    nrs = str(nr or "")
    exps = str(expected or "")
    # Expected contains a range (has < and < with two numbers)
    if not (exps.count("<") >= 2 or exps.count("≤") >= 2 or ("<" in exps and "and" in exps.lower())):
        return False
    # Learner gave a single value (no range operators)
    if "<" not in nrs and "≤" not in nrs:
        return True
    return False


# ============================================================================
# SEQUENCES NAMESPACE + 15 TEACHING UNITS (2026-11-09, combined)
# ============================================================================

for _seq_skill in [
    "sequences.ap",
    "sequences.quadratic",
    "sequences.sigma",
    "sequences.infinity",
]:
    if _seq_skill not in RULES:
        RULES[_seq_skill] = []

SEQ_TEACHINGS = {
    "M_SEQ_TYPE_CONFUSION": (
        "Before any formula, ask: what family is this sequence?\n\n"
        "  Subtract neighbours. The pattern of the jumps tells you the family.\n"
        "    Same first jump every time -> Arithmetic.\n"
        "    Jumps change but their jumps are the same -> Quadratic.\n"
        "    Same multiplier each time -> Geometric.\n\n"
        "  Examples:\n"
        "    3, 7, 11, 15 -> +4 each time -> Arithmetic.\n"
        "    2, 5, 10, 17 -> +3, +5, +7 -> second diff +2 -> Quadratic.\n"
        "    2, 6, 18, 54 -> x3 each time -> Geometric.\n\n"
        "  Never guess by 'looks curvy'. Show the differences on paper."
    ),
    "M_SEQ_GAPS": (
        "Why (n-1) in the formula?\n\n"
        "  Imagine 5 houses in a row. How many gaps between them? 4.\n"
        "  To reach seat 5 from seat 1, you take 4 steps, not 5.\n\n"
        "  In T_n = a + (n-1)d: the (n-1) counts those gaps, not the seats.\n"
        "  Same for geometric: T_n = a*r^(n-1).\n\n"
        "  GAPS = seats - 1. The exponent is seats minus one. Always."
    ),
    "M_SEQ_TERM_VS_SUM": (
        "T_n and S_n are different animals.\n\n"
        "  T_n = the term at position n. The seat itself.\n"
        "  S_n = the running total of all terms up to position n. The piggy bank.\n\n"
        "  S_5 is the sum of seats 1, 2, 3, 4, 5. NOT seat 5 alone.\n"
        "  If a question gives you S_n and asks for T_n, use OMS below."
    ),
    "M_SEQ_OMS": (
        "OMS = One More Seat. T_n = S_n - S_(n-1).\n\n"
        "  Imagine weighing bags of apples. Bag of 5 apples weighs S_5.\n"
        "  Bag of 4 apples weighs S_4.\n"
        "  Difference = weight of the 5th apple = T_5.\n\n"
        "  T_5 = S_5 - S_4. Any n: T_n = S_n - S_(n-1).\n\n"
        "  Common mistake: substituting n=5 into S_n and calling it T_5."
    ),
    "M_SEQ_ARITH_FORMULA": (
        "Arithmetic formulas:\n"
        "  T_n = a + (n-1)d   <- term at position n\n"
        "  S_n = (n/2)*[2a + (n-1)d]   <- sum of first n terms\n"
        "  S_n = (n/2)*[a + L]   <- sum using first and last term\n\n"
        "  a = first term. d = common difference.\n"
        "  Pick the third form if you know first and last term."
    ),
    "M_SEQ_QUAD_SECOND_DIFF": (
        "For a quadratic pattern, T_n = an^2 + bn + c.\n\n"
        "  The second difference is always 2a.\n"
        "  So a = (second difference) / 2.\n\n"
        "  Once you have a, use T_1 and T_2 to set up two equations for b and c.\n"
        "  Then check with T_3.\n\n"
        "  If the second difference is -2, then a = -1. If +4, a = +2. Always halve it."
    ),
    "M_SEQ_QUAD_SHOW": (
        "'Show that' means show ALL the derivation.\n\n"
        "  For T_n = an^2 + bn + c:\n"
        "    1. Second difference written explicitly.\n"
        "    2. a = (second diff)/2.\n"
        "    3. Two equations from T_1 and T_2.\n"
        "    4. Solve for b and c.\n"
        "    5. Verify with a third term.\n\n"
        "  The answer is already printed. Marks are for WORKING, not the final line."
    ),
    "M_SEQ_QUAD_VERTEX": (
        "A quadratic general term is also a parabola.\n\n"
        "  T_n = an^2 + bn + c is the same as y = ax^2 + bx + c, with n in place of x.\n\n"
        "  - If a < 0: opens down, has a maximum.\n"
        "  - If a > 0: opens up, has a minimum.\n\n"
        "  The max/min happens at the vertex: n = -b/(2a).\n"
        "  Substitute that n back into T_n to get the value.\n\n"
        "  STM: Sequence formula -> Time (n) at vertex -> Metre (value)."
    ),
    "M_SEQ_SECOND_TIME": (
        "A quadratic equation usually gives two values of n.\n\n"
        "  If both are positive integers, BOTH are valid - but the question might want one.\n\n"
        "  'Second time' means the later valid n. 'First time' means the earlier.\n"
        "  The other root may be a time before the sequence started (n <= 0) - reject it.\n\n"
        "  Don't hand in both when the question asks for one specifically."
    ),
    "M_SEQ_SIGMA_COUNT": (
        "ICE = Include Count Ends. How many terms in a sigma sum?\n\n"
        "  From k=a to k=b: number of terms = (b - a) + 1.\n\n"
        "  Sum from k=3 to k=10: that's 3,4,5,6,7,8,9,10 = 8 terms.\n"
        "  Not 10 - 3 = 7. The +1 is because you include BOTH ends."
    ),
    "M_SEQ_SIGMA_TYPE": (
        "Sigma is a recipe card. Before you sum, identify the family.\n\n"
        "  Inside sigma:\n"
        "    Linear (like 2n+3) -> arithmetic.\n"
        "    Quadratic (like n^2+1) -> quadratic pattern.\n"
        "    Power (like 3*2^n) -> geometric.\n\n"
        "  Then use the corresponding sum formula.\n"
        "  Don't add 20 terms by hand - the marker wants the formula."
    ),
    "M_SEQ_INFINITY": (
        "Sum to infinity only exists if the series converges.\n\n"
        "  Condition: |r| < 1 (strictly between -1 and 1).\n\n"
        "  Formula: S_infinity = a / (1 - r).\n\n"
        "  Brake check FIRST: show |r| < 1 on paper before writing the formula.\n"
        "  If r = 2 or r = -3, the sum does NOT exist.\n\n"
        "  Writing '|r| < 1' is a mark on its own."
    ),
    "M_SEQ_LOG_NEGATIVE": (
        "Solving for n often ends with logs. Log of a negative is undefined.\n\n"
        "  If your equation gives log(negative):\n"
        "    - Check the sign of the inner term. Did you swap a and b?\n"
        "    - Did you move a term without flipping the sign?\n\n"
        "  Don't cross out the minus. The setup is wrong - go back and find where."
    ),
    "M_SEQ_TERM_VS_VALUE": (
        "'The 251st term' and 'the term that equals 251' are different questions.\n\n"
        "  'The 251st term' -> n = 251. Find T_251 by substituting n = 251.\n"
        "  'The term whose value is 251' -> T_n = 251. Solve the formula for n.\n\n"
        "  If 'which term' gives a non-positive-integer, either you misread or the algebra is wrong."
    ),
    "M_SEQ_NATURAL_ONLY": (
        "In sequence formulas, n is a positive integer (1, 2, 3, ...).\n\n"
        "  If your solution gives n = 12.5 or n = -3 or n = 0, reject it.\n"
        "  If both solutions are valid natural numbers, keep both. If neither, something upstream is wrong.\n\n"
        "  Seats, not a continuous curve. You can have a 5th seat, not a 4.7th."
    ),
}


def get_sequence_teaching(rule_id):
    return SEQ_TEACHINGS.get(rule_id)


def _seq_type_confusion(nr, expected, *args):
    nrs = str(nr or "").lower()
    exps = str(expected or "").lower()
    fams = ["arithmetic", "quadratic", "geometric"]
    exp_fam = next((f for f in fams if f in exps), None)
    if not exp_fam:
        return False
    for f in fams:
        if f != exp_fam and f in nrs:
            return True
    return False


def _seq_second_time(nr, expected, *args):
    import re
    nrs = str(nr or "")
    exps = str(expected or "")
    l_nums = re.findall(r"\b\d+\b", nrs)
    e_nums = re.findall(r"\b\d+\b", exps)
    return len(l_nums) > len(e_nums) and len(e_nums) == 1


def _seq_infinity_no_check(nr, expected, *args):
    nrs = str(nr or "").lower()
    if "infinity" in nrs or "s_" in nrs:
        return "|r|" not in nrs and "between" not in nrs
    return False


_SEQ_RULES = [
    ("M_SEQ_TYPE_CONFUSION", ErrorType.CONCEPTUAL, "Confused family.", _seq_type_confusion,
     ["sequences.ap", "sequences.quadratic"]),
    ("M_SEQ_GAPS", ErrorType.PROCEDURAL, "Wrong exponent (GAPS).", lambda n, e, *a: False,
     ["sequences.ap", "sequences.gp.term"]),
    ("M_SEQ_TERM_VS_SUM", ErrorType.CONCEPTUAL, "Confused T_n with S_n.", lambda n, e, *a: False,
     ["sequences.ap", "sequences.sigma", "sequences.gp.term"]),
    ("M_SEQ_OMS", ErrorType.PROCEDURAL, "Did not use OMS.", lambda n, e, *a: False,
     ["sequences.ap", "sequences.sigma"]),
    ("M_SEQ_ARITH_FORMULA", ErrorType.PROCEDURAL, "Wrong arithmetic formula.", lambda n, e, *a: False,
     ["sequences.ap"]),
    ("M_SEQ_QUAD_SECOND_DIFF", ErrorType.PROCEDURAL, "Did not halve second diff.", lambda n, e, *a: False,
     ["sequences.quadratic"]),
    ("M_SEQ_QUAD_SHOW", ErrorType.PROCEDURAL, "Skipped working in show.", lambda n, e, *a: False,
     ["sequences.quadratic"]),
    ("M_SEQ_QUAD_VERTEX", ErrorType.CONCEPTUAL, "Missed parabola vertex.", lambda n, e, *a: False,
     ["sequences.quadratic"]),
    ("M_SEQ_SECOND_TIME", ErrorType.CONCEPTUAL, "Handed both roots.", _seq_second_time,
     ["sequences.quadratic"]),
    ("M_SEQ_SIGMA_COUNT", ErrorType.PROCEDURAL, "ICE rule missed.", lambda n, e, *a: False,
     ["sequences.sigma"]),
    ("M_SEQ_SIGMA_TYPE", ErrorType.STRATEGY, "Wrong family in sigma.", lambda n, e, *a: False,
     ["sequences.sigma"]),
    ("M_SEQ_INFINITY", ErrorType.CONCEPTUAL, "No |r|<1 check.", _seq_infinity_no_check,
     ["sequences.infinity", "sequences.gp.term"]),
    ("M_SEQ_LOG_NEGATIVE", ErrorType.PROCEDURAL, "Log of negative.", lambda n, e, *a: False,
     ["sequences.ap", "sequences.infinity", "sequences.gp.term"]),
    ("M_SEQ_TERM_VS_VALUE", ErrorType.CONCEPTUAL, "Confused Nth term vs term=N.", lambda n, e, *a: False,
     ["sequences.ap", "sequences.gp.term"]),
    ("M_SEQ_NATURAL_ONLY", ErrorType.CONCEPTUAL, "Accepted non-integer n.", lambda n, e, *a: False,
     ["sequences.ap", "sequences.gp.term", "sequences.quadratic", "sequences.sigma"]),
]

_seq_registered = 0
for rule_id, etype, msg, pred, skills in _SEQ_RULES:
    for skill in skills:
        if skill not in RULES:
            continue
        existing = {r[0] for r in RULES[skill]}
        if rule_id not in existing:
            RULES[skill].insert(0, (rule_id, etype, msg, pred))
            _seq_registered += 1

print(f"[diagnosis] Sequences rules registered: {_seq_registered}", file=_fn_sys.stderr)
print(f"[diagnosis] SEQ_TEACHINGS: {len(SEQ_TEACHINGS)}", file=_fn_sys.stderr)