"""Diagnosis rules — v1.1 base + v1.2 additive rules. Matching uses normalised text."""

from __future__ import annotations

import os

import re
import math
from fractions import Fraction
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
    # Response length alone is not evidence of a proof error (for example,
    # "I don't know yet"). Require a visible mathematical expression.
    if not re.search(r"[a-z]\s*(?:\^|\*|\+|=|\()|\d\s*[=+*/^]", low):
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


def _diagnose_2024_p1_q2_work(question_id, learner_lines, prompt=""):
    """Name only Q2 errors established by explicit working, never by answer alone."""
    if not question_id or not learner_lines:
        return None
    question_match = re.search(
        r"2024_P1_Q2\.(1\.1|1\.2|2\.1|2\.2)", str(question_id)
    )


    lines = [str(line) for line in learner_lines if str(line).strip()]
    if not question_match or len(lines) < 2:
        return None
    subquestion = "2." + question_match.group(1)
    raw = "\n".join(lines).lower().replace("−", "-").replace("–", "-")
    compact = re.sub(r"\s+", "", raw)

    mid = None
    explanation = ""

    if subquestion == "2.1.1":
        if re.search(r"\bt\s*_?\s*\d+\s*=", raw) and not re.search(r"\bs\s*_?\s*\d+\s*=", raw):
            mid = "M_SEQ_TERM_VS_SUM"
            explanation = "The working labels a single term where the question asks for the series sum."
    elif subquestion == "2.1.2":
        if re.search(r"\bt\s*_?\s*\d+\s*-\s*t\s*_?\s*\d+", raw):
            mid = "M_SEQ_TERM_VS_SUM"
            explanation = "Subtracting two terms does not give the sum of all added terms."
        else:
            a_match = re.search(
                r"first term(?: of an arithmetic series)?\s*(?:is\s*)?(-?\d+)",
                prompt, re.IGNORECASE,
            )
            d_match = re.search(r"common difference(?: is|=)?\s*(-?\d+)", prompt, re.IGNORECASE)
            m_match = re.search(
                r"(?:contains|first)\s*(\d+)\s*terms", prompt, re.IGNORECASE
            )
            n_match = re.search(r"extended to\s*(\d+)\s*terms", prompt, re.IGNORECASE)
            if a_match and d_match and m_match and n_match:
                first_term, common_difference, original_count, final_count = (
                    int(a_match.group(1)), int(d_match.group(1)),
                    int(m_match.group(1)), int(n_match.group(1)),
                )
                added_count = final_count - original_count
                original_intercept = first_term - common_difference
                sign = "+" if original_intercept >= 0 else "-"
                wrong_summand = re.compile(
                    rf"{common_difference}\*?k{re.escape(sign)}{abs(original_intercept)}(?!\d)"
                )
                if ("sum" in raw or "∑" in raw) and "k=1" in compact and wrong_summand.search(compact):
                    mid = "M_2024_P1_Q2_SIGMA_SHIFT"
                    explanation = "After shifting the index to start at 1, the term rule must shift too."
                elif re.search(
                    rf"{final_count}-{original_count}-1={added_count-1}", compact
                ):
                    mid = "M_SEQ_SIGMA_COUNT"
                    explanation = (
                        f"The added terms run from {original_count+1} through "
                        f"{final_count}, so their count is {added_count}."
                    )
    elif subquestion == "2.2.1":
        indices = [int(value) for value in re.findall(r"\bt\s*_?\s*(\d+)\b", str(prompt), re.IGNORECASE)]
        if len(indices) >= 2 and indices[0] == indices[1] + 1:
            given_index, target_index = indices[0], indices[1]
            wrong_difference = 2 * given_index - 1
            uses_given_index = bool(re.search(
                rf"2\s*\(?\s*{given_index}\s*\)?\s*-\s*1", raw
            ))
            uses_wrong_difference = bool(re.search(rf"\b{wrong_difference}\b", raw))
            if uses_given_index or (uses_wrong_difference and "difference" in raw):
                mid = "M_2024_P1_Q2_FIRST_DIFFERENCE_INDEX"
                explanation = (
                    f"The first difference from T_{target_index} to T_{given_index} "
                    f"is indexed {target_index}, not {given_index}."
                )
    elif subquestion == "2.2.2":
        if re.search(r"2\s*a\s*=\s*2", raw) and re.search(r"\ba\s*=\s*2\b", raw):
            mid = "M_SEQ_QUAD_SECOND_DIFF"
            explanation = "The second difference is 2a; a is half of 2, so a = 1."

    if not mid:
        return None
    error_type = (
        ErrorType.CONCEPTUAL
        if mid in {"M_SEQ_TERM_VS_SUM", "M_2024_P1_Q2_SIGMA_SHIFT"}
        else ErrorType.PROCEDURAL
    )
    return DiagnosisResult(
        error_type=error_type,
        misconception_id=mid,
        confidence=0.9,
        rule_id=f"D_{mid}",
        explanation=explanation,
    )


def _diagnose_2024_p1_q3_work(question_id, learner_lines, prompt=""):
    """Name only explicit radius-index, area-ratio, or diameter/radius errors."""
    qid = str(question_id or "")
    if qid not in {"2024_P1_Q3.1", "2024_P1_Q3.2", "2024_P1_Q3.3"}:
        return None
    lines = [str(line).strip() for line in (learner_lines or []) if str(line).strip()]
    if len(lines) < 2:
        return None
    raw = "\n".join(lines).lower().replace("−", "-").replace("×", "*")
    compact = re.sub(r"\s+", "", raw)
    mid = None
    explanation = ""
    if qid == "2024_P1_Q3.1":
        # The visible third-term formula itself must use three halvings.
        if re.search(r"r_?3=[^\n=]*(?:1/2|0\.5)\)?\^\(?3\)?", compact):
            mid = "M_2024_P1_Q3_RADIUS_INDEX"
            explanation = "The first circle is term 1, so reaching circle 3 takes two halvings: the exponent is 3-1."
    elif qid == "2024_P1_Q3.2":
        # Require an explicit area-ratio label; a bare 1/2 may be the correct
        # radius ratio and is not enough evidence for this diagnosis.
        if re.search(r"area(?:_ratio)?(?:ratio)?[^\n]{0,40}(?:=|is)1/2", compact):
            mid = "M_2024_P1_Q3_AREA_RATIO"
            explanation = "The radius ratio is 1/2, but circle area uses r^2, so the area ratio is (1/2)^2=1/4."
    else:
        # Compare an explicitly labelled radius term with the diameter stated
        # in the exact prompt. Correctly halving the target cannot match here.
        target_match = re.search(
            r"diameter(?:\s+of)?\s+([0-9]+(?:\s*/\s*[0-9]+|\.[0-9]+)?)\s*cm",
            str(prompt), re.IGNORECASE,
        )
        radius_matches = re.finditer(
            r"r\s*_?\s*n\s*=\s*([0-9]+(?:\s*/\s*[0-9]+|\.[0-9]+)?)",
            raw, re.IGNORECASE,
        )
        if target_match:
            try:
                target_diameter = Fraction(target_match.group(1).replace(" ", ""))
            except (ValueError, ZeroDivisionError):
                target_diameter = None
            has_radius_equal_to_diameter = False
            for radius_match in radius_matches:
                try:
                    stated_radius = Fraction(radius_match.group(1).replace(" ", ""))
                except (ValueError, ZeroDivisionError):
                    continue
                if target_diameter is not None and stated_radius == target_diameter:
                    has_radius_equal_to_diameter = True
                    break
            if has_radius_equal_to_diameter:
                mid = "M_2024_P1_Q3_DIAMETER_RADIUS"
                explanation = "The sequence gives radii. The given diameter must be halved before equating it to r_n."
    if mid is None:
        return None
    return DiagnosisResult(
        error_type=ErrorType.PROCEDURAL,
        misconception_id=mid,
        confidence=0.88,
        rule_id=f"D_{mid}",
        explanation=explanation,
    )


def _diagnose_2024_p1_q4_work(question_id, learner_lines, prompt=""):
    """Recognize explicit base-sign, range-shift, graph-direction and reflection errors."""
    qid = str(question_id or "")
    if qid not in {"2024_P1_Q4.1", "2024_P1_Q4.2", "2024_P1_Q4.3", "2024_P1_Q4.4"}:
        return None
    lines = [str(line).strip() for line in (learner_lines or []) if str(line).strip()]
    if len(lines) < 2:
        return None
    raw = "\n".join(lines).lower().replace("−", "-").replace("×", "*")
    mid = None
    explanation = ""
    if qid == "2024_P1_Q4.1":
        if "a>0" in str(prompt).replace(" ", "").lower() and re.search(r"\ba\s*=\s*-\s*\d+(?:\s*/\s*\d+)?", raw):
            mid = "M_2024_P1_Q4_NEGATIVE_BASE"
            explanation = "The negative square root violates the stated condition a>0; keep the positive root."
    elif qid == "2024_P1_Q4.2":
        if re.search(r"(?:range\s*(?:is|=|:)?\s*)?y\s*>\s*0\b", raw):
            mid = "M_2024_P1_Q4_RANGE_SHIFT"
            explanation = "The exponential outputs are positive before shifting; subtracting 1 moves the range boundary to -1."
    elif qid == "2024_P1_Q4.3":
        base_match = re.search(r"f\s*\(\s*x\s*\)\s*=\s*\(?\s*(\d+)\s*/\s*(\d+)\s*\)?\s*\^\s*x", str(prompt), re.I)
        if base_match:
            try:
                base = Fraction(int(base_match.group(1)), int(base_match.group(2)))
            except (ValueError, ZeroDivisionError):
                base = None
            if base is not None:
                expected_direction = "decreasing" if 0 < base < 1 else "increasing"
                opposite = "increasing" if expected_direction == "decreasing" else "decreasing"
                if re.search(rf"\b{opposite}\b", raw):
                    mid = "M_2024_P1_Q4_GRAPH_DIRECTION"
                    explanation = f"The base {base} is {'between 0 and 1' if base < 1 else 'greater than 1'}, so the graph is {expected_direction}."
    else:
        points = {"C": [], "C'": []}
        for label, x_value, y_value in re.findall(
            r"\b(c(?:'|′)?)\s*=\s*\(\s*([+-]?\d+(?:\s*/\s*\d+)?)\s*[;,]\s*([+-]?\d+(?:\s*/\s*\d+)?)\s*\)",
            raw,
        ):
            try:
                pair = (Fraction(x_value.replace(" ", "")), Fraction(y_value.replace(" ", "")))
            except (ValueError, ZeroDivisionError):
                continue
            points["C'" if "'" in label or "′" in label else "C"].append(pair)
        if any(source == image for source in points["C"] for image in points["C'"]):
            mid = "M_2024_P1_Q4_REFLECTION_NOT_SWAPPED"
            explanation = "Reflection about y=x swaps the coordinate order; the image C' must be (y;x)."
    if mid is None:
        return None
    return DiagnosisResult(
        error_type=ErrorType.PROCEDURAL,
        misconception_id=mid,
        confidence=0.88,
        rule_id=f"D_{mid}",
        explanation=explanation,
    )


def _diagnose_2024_p1_q7_work(question_id, learner_lines, prompt=""):
    """Recognize explicit straight-line depreciation and loan-balance errors."""
    qid = str(question_id or "")
    if qid not in {"2024_P1_Q7.2", "2024_P1_Q7.3.1", "2024_P1_Q7.3.2"}:
        return None
    lines = [str(line).strip() for line in (learner_lines or []) if str(line).strip()]
    if len(lines) < 2:
        return None
    raw = "\n".join(lines).lower().replace("−", "-").replace("×", "*")
    mid = None
    explanation = ""
    if qid == "2024_P1_Q7.2":
        if "straight-line" in str(prompt).lower() and (
            "compound" in raw
            or re.search(r"\(\s*1\s*[-+]\s*[^)]*\)\s*\^\s*\d+", raw)
        ):
            mid = "M_2024_P1_Q7_SIMPLE_VS_COMPOUND"
            explanation = "Straight-line depreciation uses the same fraction of the original value each year; it is not compounded on the declining balance."
        elif re.search(r"(?:annual\s+)?rate\s*=\s*[\d.]+%\s*/\s*\d+\s*=\s*[\d.]+%", raw):
            return DiagnosisResult(
                error_type=ErrorType.UNKNOWN,
                misconception_id=None,
                confidence=0.3,
                rule_id="D_2024_P1_Q7_2_VISIBLE_SIMPLE_RATE_METHOD",
                explanation="The work uses the straight-line loss-per-year method; verify the arithmetic without assigning a separate misconception.",
            )
    elif qid == "2024_P1_Q7.3.1":
        interest_line = any(re.search(r"interest\s*(?:paid)?\s*(?:=|is)\s*r?\s*[\d ,]+(?:\.\d+)?", line, re.I) for line in lines)
        has_total_paid = bool(re.search(r"total\s+(?:repayments?|paid)|\*\s*\d+", raw))
        principal_match = re.search(r"(?:loan of|borrowed)\s+r?\s*([\d ,]+(?:\.\d+)?)", str(prompt), re.I)
        principal_token = re.sub(r"[, ]", "", principal_match.group(1)) if principal_match else "100000"
        compact = re.sub(r"\s+", "", raw).replace(",", "")
        subtracts_principal = bool(re.search(rf"-\s*r?\s*{re.escape(principal_token)}(?=[^0-9]|$)", compact))
        if interest_line and has_total_paid and not subtracts_principal:
            mid = "M_2024_P1_Q7_INTEREST_INCLUDES_PRINCIPAL"
            explanation = "Total instalments repay both principal and interest. Subtract the original R100 000 to isolate interest paid."
    else:
        before = re.search(r"(?:balance_before|balance before(?: extra)?)\s*=\s*r?\s*([\d,]+(?:\.\d+)?)", raw)
        after = re.search(r"(?:balance_after_extra|balance after (?:the )?(?:extra|additional) payment)\s*=\s*r?\s*([\d,]+(?:\.\d+)?)", raw)
        if before and after and "additional" in str(prompt).lower():
            try:
                before_value = float(before.group(1).replace(",", ""))
                after_value = float(after.group(1).replace(",", ""))
            except ValueError:
                before_value = after_value = None
            if before_value is not None and abs(before_value - after_value) < 0.005:
                mid = "M_2024_P1_Q7_LUMP_SUM_NOT_SUBTRACTED"
                explanation = "The extra payment must reduce the loan balance before solving for the new repayment term."
    if mid is None:
        return None
    return DiagnosisResult(
        error_type=ErrorType.PROCEDURAL,
        misconception_id=mid,
        confidence=0.88,
        rule_id=f"D_{mid}",
        explanation=explanation,
    )


def _diagnose_2024_p1_q5_work(question_id, learner_lines, prompt=""):
    """Match explicit hyperbola asymptote, intercept, interval and transform errors."""
    qid = str(question_id or "")
    if qid not in {f"2024_P1_Q5.{n}" for n in range(1, 6)}:
        return None
    lines = [str(line).strip() for line in (learner_lines or []) if str(line).strip()]
    if len(lines) < 2:
        return None
    raw = "\n".join(lines).lower().replace("−", "-").replace("≤", "<=").replace("≥", ">=")
    compact = re.sub(r"\s+", "", raw)
    mid = None
    explanation = ""
    if qid == "2024_P1_Q5.1":
        pole_match = re.search(
            r"domain[^\n]*(?:x\s*(?:!=|\u2260)\s*|exclud(?:es|ing)\s+x\s*=\s*)(-?\d+)",
            str(prompt), re.I,
        )
        if pole_match:
            pole = int(pole_match.group(1))
            p_assignments = [int(value) for value in re.findall(r"(?<![-\w])p\s*=\s*([+-]?\d+)\b", raw)]
            if pole in p_assignments:
                mid = "M_2024_P1_Q5_POLE_SIGN"
                explanation = f"The denominator x+p vanishes at x=-p. Since x={pole} is excluded, p={-pole}."
    elif qid == "2024_P1_Q5.2":
        line_match = re.search(r"g\s*\(\s*x\s*\)\s*=\s*x\s*([+-])\s*(\d+)", str(prompt), re.I)
        pole_match = re.search(r"vertical\s+asymptote\s+x\s*=\s*(-?\d+)", str(prompt), re.I)
        if line_match and pole_match:
            shift = int(line_match.group(2)) * (1 if line_match.group(1) == "+" else -1)
            pole = int(pole_match.group(1))
            wrong_intercept = shift
            if re.search(rf"\bq\s*=\s*{wrong_intercept}\b", raw):
                mid = "M_2024_P1_Q5_CENTRE_ON_SYMMETRY_LINE"
                explanation = f"Use the centre x-coordinate x={pole} in the symmetry line; q=g({pole}), not g(0)."
            elif re.search(rf"q\s*=\s*g\s*\(\s*{pole}\s*\)\s*=\s*{pole+shift}\b", raw):
                return DiagnosisResult(
                    error_type=ErrorType.UNKNOWN,
                    misconception_id=None,
                    confidence=0.3,
                    rule_id="D_2024_P1_Q5_2_CENTRE_METHOD_SHOWN",
                    explanation="The written method evaluates the symmetry line at the centre's x-coordinate.",
                )
    elif qid == "2024_P1_Q5.3":
        y_intercept = re.search(r"y-intercept\s*\(\s*0\s*[;,]\s*(-?\d+)", str(prompt), re.I)
        pole = re.search(r"f\s*\(\s*x\s*\)\s*=\s*a\s*/\s*\(\s*x\s*-\s*(\d+)\s*\)", str(prompt), re.I)
        wrong_denominator = bool(
            y_intercept and pole and re.search(
                rf"{re.escape(y_intercept.group(1))}=a/\(0\+{re.escape(pole.group(1))}\)",
                compact,
            )
        )
        if wrong_denominator:
            mid = "M_2024_P1_Q5_Y_INTERCEPT_SIGN"
            explanation = f"At x=0 the denominator is 0-{pole.group(1)}, so keep that negative sign when solving for a."
    elif qid == "2024_P1_Q5.4":
        pole_match = re.search(r"f\s*\(\s*x\s*\)\s*=\s*[^/]+/\s*\(\s*x\s*-\s*(\d+)\s*\)", str(prompt), re.I)
        pole = pole_match.group(1) if pole_match else "1"
        includes_pole = bool(
            re.search(rf"\[\s*-?\d+(?:/\d+)?\s*;\s*{pole}\s*\]", raw)
            or re.search(rf"(?:x\s*in\s*)?[\[(]?\s*-?\d+(?:/\d+)?\s*<=\s*x\s*<=\s*{pole}\b", raw)
        )
        if includes_pole:
            mid = "M_2024_P1_Q5_POLE_INCLUDED"
            explanation = "The zero of f is included, but x=1 is a vertical asymptote outside the domain."
    else:
        reflected_x_axis = bool(re.search(r"h\s*\(\s*x\s*\)\s*=\s*-\s*f\s*\(\s*x\s*\)", raw) or "reflect in the x-axis" in raw)
        compensating_translation = bool(re.search(r"\btranslate(?:d)?\s+\d+|\btranslate(?:d)?\s+(?:up|down|left|right)\b", raw))
        if reflected_x_axis and not compensating_translation:
            mid = "M_2024_P1_Q5_TRANSFORM_RANGE_CHANGED"
            explanation = "Reflecting in the x-axis moves the horizontal asymptote; add the vertical translation needed to preserve the range."
    if mid is None:
        return None
    return DiagnosisResult(
        error_type=ErrorType.PROCEDURAL,
        misconception_id=mid,
        confidence=0.88,
        rule_id=f"D_{mid}",
        explanation=explanation,
    )


def _diagnose_2024_p1_q6_work(question_id, learner_lines, prompt=""):
    """Recognize explicit vertex, secant, vertical-distance and tangency errors."""
    qid = str(question_id or "")
    if qid not in {f"2024_P1_Q6.{n}" for n in range(1, 5)}:
        return None
    lines = [str(line).strip() for line in (learner_lines or []) if str(line).strip()]
    if len(lines) < 2:
        return None
    raw = "\n".join(lines).lower().replace("−", "-").replace("×", "*")
    compact = re.sub(r"\s+", "", raw)
    mid = None
    explanation = ""
    if qid == "2024_P1_Q6.1":
        if re.search(r"x\s*=\s*b\s*/\s*\(?2a\)?", compact):
            mid = "M_2024_P1_Q6_VERTEX_SIGN"
            explanation = "The vertex formula is x=-b/(2a); the leading minus cannot be dropped."
    elif qid == "2024_P1_Q6.2":
        if re.search(r"m\s*=\s*\(?x_c\s*-\s*x_a\)?\s*/\s*\(?y_c\s*-\s*y_a\)?", compact):
            mid = "M_2024_P1_Q6_SECANT_SLOPE_REVERSAL"
            explanation = "Gradient is change in y divided by change in x, with the same point order in both differences."
    elif qid == "2024_P1_Q6.3":
        if re.search(r"eh\s*=\s*g\s*\(\s*x\s*\)\s*-\s*f\s*\(\s*x\s*\)", compact):
            mid = "M_2024_P1_Q6_VERTICAL_DISTANCE_ORDER"
            explanation = "f is the upper curve, so the vertical length is f(x)-g(x), not g(x)-f(x)."
    else:
        has_gradient_equation = bool(re.search(r"k'\s*\(\s*x\s*\)\s*=\s*g'|k'\s*=\s*g'", raw))
        checks_point = bool(re.search(r"k\s*\(.*\)\s*=\s*g\s*\(|discriminant|d\s*=\s*0", raw))
        if has_gradient_equation and not checks_point:
            mid = "M_2024_P1_Q6_TANGENCY_POINT_NOT_CHECKED"
            explanation = "Equal gradients identify a candidate tangent point; also require the point to lie on both k and g."
    if mid is None:
        return None
    return DiagnosisResult(
        error_type=ErrorType.PROCEDURAL,
        misconception_id=mid,
        confidence=0.88,
        rule_id=f"D_{mid}",
        explanation=explanation,
    )


def _diagnose_2024_p1_q8_work(question_id, learner_lines, prompt=""):
    """Recognize explicit derivative, tangent, first-principles and inverse-branch errors."""
    qid = str(question_id or "")
    if qid not in {"2024_P1_Q8.1.1", "2024_P1_Q8.1.2", "2024_P1_Q8.2", "2024_P1_Q8.3.1", "2024_P1_Q8.3.2", "2024_P1_Q8.3.3"}:
        return None
    lines = [str(line).strip() for line in (learner_lines or []) if str(line).strip()]
    if len(lines) < 2:
        return None
    raw = "\n".join(lines).lower().replace("−", "-").replace("×", "*")
    compact = re.sub(r"\s+", "", raw)
    mid = None
    explanation = ""
    if qid == "2024_P1_Q8.1.1":
        prompt_compact = re.sub(r"\s+", "", str(prompt).lower()).replace("−", "-")
        coefficient_match = re.search(r"([+-]?\d+)\)?x\^2", prompt_compact)
        coefficient = coefficient_match.group(1) if coefficient_match else None
        wrong_step = bool(
            coefficient
            and any(
                re.search(rf"d/dx\({re.escape(coefficient)}x\^2\)={re.escape(coefficient)}x", re.sub(r"\s+", "", line.lower()))
                for line in lines
            )
        )
        if wrong_step:
            mid = "M_2024_P1_Q8_POWER_RULE_TERM"
            explanation = "For a term bx^2, multiply b by 2 and reduce the power to 1."
    elif qid == "2024_P1_Q8.1.2":
        prompt_compact = re.sub(r"\s+", "", str(prompt).lower())
        root_match = re.search(r"(?:cube_root|cube\s*root)\s*\(\s*x\s*\^\s*(\d+)\s*\)", prompt_compact)
        if root_match:
            root_power = int(root_match.group(1))
            wrong_exponent = f"x^({root_power}/3)"
            derivative_lines = [re.sub(r"\s+", "", line.lower()) for line in raw.splitlines() if "g'" in line or "d/dx" in line or "derivative" in line]
            derivative_results = [line.split("=", 1)[-1] for line in derivative_lines if "=" in line]
            if any(wrong_exponent in line or f"x^{root_power}/3" in line for line in derivative_results):
                mid = "M_2024_P1_Q8_FRACTIONAL_POWER"
                explanation = f"Rewrite the cube root as x^({root_power}/3); the derivative exponent must be reduced by one."
    elif qid == "2024_P1_Q8.2":
        if re.search(r"m\s*=\s*f'\s*\(\s*2\s*\)", raw) and re.search(r"y\s*=\s*f'\s*\(\s*2\s*\)", raw):
            mid = "M_2024_P1_Q8_TANGENT_POINT_VALUE"
            explanation = "f'(2) is the tangent slope. The point's y-coordinate is f(2)."
    elif qid == "2024_P1_Q8.3.1":
        prompt_compact = re.sub(r"\s+", "", str(prompt).lower()).replace("−", "-")
        coefficient_match = re.search(r"f\(x\)=-?(\d+)x\^2", prompt_compact)
        coefficient = coefficient_match.group(1) if coefficient_match else None
        missing_cross_term = bool(
            coefficient and re.search(
                rf"f\(x\+h\)=-{coefficient}x\^2-{coefficient}h\^2",
                compact,
            )
        )
        if missing_cross_term:
            mid = "M_2024_P1_Q8_FIRST_PRINCIPLES_CANCEL"
            explanation = f"Expand (x+h)^2; the cross term -{2*int(coefficient)}xh must appear before subtracting f(x)."
    elif qid == "2024_P1_Q8.3.2":
        both_strict_branches_included = bool(
            re.search(r"\bx\s*(?:<|>)\s*0\b", raw, re.IGNORECASE)
            and re.search(r"\bx\s*<\s*0\b", raw, re.IGNORECASE)
            and re.search(r"\bx\s*>\s*0\b", raw, re.IGNORECASE)
            and re.search(
                r"\b(?:union|both\s+(?:branches|sides)|all\s+non[- ]?zero)\b",
                raw,
                re.IGNORECASE,
            )
        )
        if both_strict_branches_included:
            mid = "M_2024_P1_Q8_INVERSE_DOMAIN_BOTH_BRANCHES"
            explanation = (
                "Your written set includes both sides of the parabola, so opposite inputs "
                "give the same output. Keep one branch only; the full closed branches in "
                "this question are x<=0 or x>=0."
            )
        elif re.search(r"domain\s*(?:is|=|:)\s*(?:all\s+real|r|\(-?infinity;?\s*infinity\))", raw):
            mid = "M_2024_P1_Q8_INVERSE_DOMAIN_UNRESTRICTED"
            explanation = "The full parabola is not one-to-one; restrict to x>=0 or x<=0."
    else:
        if re.search(r"y\s*=\s*\+?sqrt\s*\(\s*-\s*x\s*/\s*\d+\s*\)", raw):
            mid = "M_2024_P1_Q8_INVERSE_BRANCH_SIGN"
            explanation = "The condition f inverse(x)<=0 selects the negative square-root branch."
    if mid is None:
        return None
    return DiagnosisResult(
        error_type=ErrorType.PROCEDURAL,
        misconception_id=mid,
        confidence=0.88,
        rule_id=f"D_{mid}",
        explanation=explanation,
    )


def _diagnose_2024_p1_q9_work(question_id, learner_lines, prompt=""):
    """Recognize explicit cubic interval, derivative-root, inflection and shift-sign errors."""
    qid = str(question_id or "")
    if qid not in {"2024_P1_Q9.1", "2024_P1_Q9.2", "2024_P1_Q9.3", "2024_P1_Q9.4"}:
        return None
    lines = [str(line).strip() for line in (learner_lines or []) if str(line).strip()]
    if len(lines) < 2:
        return None
    raw = "\n".join(lines).lower().replace("−", "-").replace("≤", "<=").replace("≥", ">=")
    compact = re.sub(r"\s+", "", raw)

    def turning_points():
        # OCR prompts may omit graph labels A/B while retaining coordinates.
        pairs = re.findall(
            r"\(\s*(-?\d+(?:/\d+)?)\s*[;,]\s*(-?\d+(?:/\d+)?)\s*\)",
            str(prompt),
        )
        return pairs[:2] if len(pairs) >= 2 else None

    mid = None
    explanation = ""
    if qid == "2024_P1_Q9.1":
        points = turning_points()
        if points:
            left, right = points[0][0], points[1][0]
            if re.search(rf"x\s*<\s*{re.escape(left)}\b|x\s*>\s*{re.escape(right)}\b|increasing", raw):
                mid = "M_2024_P1_Q9_MONOTONIC_INTERVAL"
                explanation = f"The cubic decreases between its local maximum x={left} and local minimum x={right}."
    elif qid == "2024_P1_Q9.2":
        has_function_roots = bool(re.search(r"f\s*\(\s*x\s*\)\s*=\s*0|roots?\s+of\s+f\b", raw))
        identifies_derivative = bool(re.search(r"f\s*'\s*\(\s*x\s*\)|derivative", raw))
        if has_function_roots and not identifies_derivative:
            mid = "M_2024_P1_Q9_FUNCTION_ROOTS_FOR_DERIVATIVE"
            explanation = "The x-intercepts of f' occur at the turning points of f; roots of f solve a different equation."
    elif qid == "2024_P1_Q9.3":
        points = turning_points()
        if points:
            y1, y2 = points[0][1], points[1][1]
            if re.search(rf"x\s*=\s*\(?\s*{re.escape(y1)}\s*\+\s*{re.escape(y2)}\s*\)?\s*/\s*2", compact):
                mid = "M_2024_P1_Q9_INFLECTION_Y_AVERAGE"
                explanation = "The inflection x-coordinate is the midpoint of the turning-point x-values, not their y-values."
    else:
        points = turning_points()
        if points:
            max_y, min_y = sorted([Fraction(points[0][1]), Fraction(points[1][1])], reverse=True)
            wrong_interval = f"{min_y}<k<{max_y}"
            if wrong_interval.replace(" ", "") in compact:
                mid = "M_2024_P1_Q9_VERTICAL_SHIFT_SIGN"
                explanation = "The x-intercepts satisfy f(x)=-k, so the turning-height interval must be negated when solving for k."
    if mid is None:
        return None
    return DiagnosisResult(
        error_type=ErrorType.PROCEDURAL,
        misconception_id=mid,
        confidence=0.88,
        rule_id=f"D_{mid}",
        explanation=explanation,
    )


def _diagnose_2024_p1_q10_q11_work(question_id, learner_lines, prompt=""):
    """Recognize only explicit speed/time or Venn-region reasoning errors."""
    qid = str(question_id or "")
    lines = [str(line).strip() for line in (learner_lines or []) if str(line).strip()]
    if len(lines) < 2:
        return None
    raw = "\n".join(lines).lower()
    compact = re.sub(r"\s+", "", raw)
    source = str(prompt).lower()
    mid = None
    explanation = ""

    if qid in {"2024_P1_Q10.1", "2024_P1_Q10.2"}:
        speed_match = re.search(r"s'\s*\(\s*t\s*\)\s*=\s*-\s*(\d+)\s*t\s*\^\s*2\s*\+\s*(\d+)\s*t", source)
        if not speed_match:
            return None
        a, b = map(int, speed_match.groups())
        duration = b // a
        maximum_speed = b * b // (4 * a)
        if qid == "2024_P1_Q10.1":
            uses_zero_speed = bool(re.search(r"s'\s*\(\s*t\s*\)\s*=\s*0|speed\s*=\s*0", raw))
            selects_stop_time = bool(re.search(rf"(?:maximum|max)[^\n]*t\s*=\s*{duration}\b", raw))
            if uses_zero_speed and selects_stop_time:
                mid = "M_2024_P1_Q10_MAX_SPEED_STOP_TIME"
                explanation = "Setting speed to zero finds a stopping time; the maximum occurs where the derivative of speed is zero."
        else:
            asserts_product = bool(re.search(r"distance\s*=\s*(?:maximum\s*speed|vmax)\s*\*", raw))
            numeric_product = bool(re.search(rf"distance\s*=\s*{maximum_speed}\s*\*\s*{duration}\b", compact))
            if asserts_product or numeric_product:
                mid = "M_2024_P1_Q10_MAX_SPEED_AS_DISTANCE"
                explanation = "Distance is the integral of speed over time, not maximum speed multiplied by the full trip duration."

    elif qid in {"2024_P1_Q11.1", "2024_P1_Q11.2", "2024_P1_Q11.3"}:
        def integer(pattern):
            match = re.search(pattern, source, re.I)
            return int(match.group(1)) if match else None

        m_total = integer(r"\bM\s*=\s*(\d+)")
        t_total = integer(r"\bT\s*=\s*(\d+)")
        g_total = integer(r"\bG\s*=\s*(\d+)")
        mt_only = integer(r"(?:MT|M\s*(?:and|∩)\s*T)\s*(?:but\s+not\s+G|only)?\s*=\s*(\d+)")
        mg_only = integer(r"(?:MG|M\s*(?:and|∩)\s*G)\s*(?:but\s+not\s+T|only)?\s*=\s*(\d+)")
        tg_only = integer(r"(?:TG|T\s*(?:and|∩)\s*G)\s*(?:but\s+not\s+M|only)?\s*=\s*(\d+)")
        t_only = integer(r"only\s*T\s*=\s*(\d+)")
        if None in (m_total, t_total, g_total, mt_only, mg_only, tg_only, t_only):
            return None
        triple = t_total - mt_only - tg_only - t_only
        population = m_total + t_total + g_total - (mt_only + mg_only + tg_only) - 2 * triple
        if triple < 0 or population <= 0:
            return None
        if qid == "2024_P1_Q11.1":
            wrong_triple = re.search(r"\bmtg\s*=\s*(\d+)", raw)
            if wrong_triple and int(wrong_triple.group(1)) == mt_only and mt_only != triple:
                mid = "M_2024_P1_Q11_PAIR_ONLY_AS_TRIPLE"
                explanation = "The count 'M and T but not G' belongs in the pair-only region; the centre is determined separately."
        elif qid == "2024_P1_Q11.2":
            pair_sum = mt_only + mg_only + tg_only
            probability_values = re.findall(r"(?:p\s*(?:\([^)]*\))?\s*=|probability\s*=|numerator\s*=)\s*(\d+)\s*/\s*(\d+)", compact)
            if triple and any(int(num) == pair_sum and int(den) == population for num, den in probability_values):
                mid = "M_2024_P1_Q11_OMIT_TRIPLE_FOR_AT_LEAST_TWO"
                explanation = "At least two subjects includes the triple-intersection region as well as the three pair-only regions."
        else:
            intersection = mt_only + triple
            product_probability = Fraction(m_total * t_total, population * population)
            intersection_probability = Fraction(intersection, population)
            fractions = set()
            for numerator, denominator in re.findall(r"(?<![a-z])(-?\d+)\s*/\s*(\d+)", raw):
                try:
                    fractions.add(Fraction(int(numerator), int(denominator)))
                except ZeroDivisionError:
                    pass
            for decimal in re.findall(r"(?<![a-z])(-?\d+\.\d+)", raw):
                fractions.add(Fraction(decimal))
            shows_product = bool(re.search(r"p\s*\(\s*m\s*\)\s*p\s*\(\s*t\s*\)", raw))
            shows_intersection = bool(re.search(r"p\s*\(\s*m\s*(?:and|∩)\s*t\s*\)", raw))
            conclusion_correct = (
                "independent" in raw and "not independent" not in raw
                if product_probability == intersection_probability
                else "not independent" in raw
            )
            if (
                shows_product and shows_intersection and conclusion_correct
                and product_probability in fractions and intersection_probability in fractions
            ):
                return DiagnosisResult(
                    error_type=ErrorType.NONE,
                    misconception_id=None,
                    confidence=0.98,
                    rule_id="D_2024_P1_Q11_3_CORRECT_INDEPENDENCE_COMPARISON",
                    explanation="The written work compares the product of marginal probabilities with the full intersection.",
                )
            wrong_intersection = re.search(r"p\s*\(\s*m\s*(?:and|∩)\s*t\s*\)\s*=\s*(\d+)\s*/\s*(\d+)", raw)
            if wrong_intersection and int(wrong_intersection.group(1)) == mt_only and int(wrong_intersection.group(2)) == population and intersection != mt_only:
                mid = "M_2024_P1_Q11_PAIR_ONLY_FOR_INTERSECTION"
                explanation = "P(M∩T) includes the MT-only region and the triple intersection."

    if mid is None:
        return None
    return DiagnosisResult(
        error_type=ErrorType.PROCEDURAL,
        misconception_id=mid,
        confidence=0.88,
        rule_id=f"D_{mid}",
        explanation=explanation,
    )


def _diagnose_2024_p1_q1_work(question_id, learner_lines, prompt=""):
    """Identify explicit 2024 Q1 algebra errors without inferring from a wrong answer alone."""
    qid = str(question_id or "")
    lines = [str(line).strip() for line in (learner_lines or []) if str(line).strip()]
    if len(lines) < 2:
        return None
    raw = "\n".join(lines).lower()
    compact = re.sub(r"\s+", "", raw)
    mid = None
    explanation = ""

    if qid == "2024_P1_Q1.1.1":
        factor_match = re.search(r"x\s*\(\s*x\s*-\s*(-?\d+)\s*\)\s*=\s*0", str(prompt), re.I)
        second_root = int(factor_match.group(1)) if factor_match else None
        lists_zero = bool(re.search(r"x\s*=\s*0\b", raw))
        lists_second = bool(second_root is not None and re.search(rf"x\s*=\s*{second_root}\b", raw))
        divides_by_x = bool(re.search(r"divide(?:d)?\s+by\s+x|x\s*/\s*x", raw))
        if second_root is not None and ((lists_zero != lists_second) or divides_by_x):
            mid = "M_2024_P1_Q1_111_MISSING_FACTOR_ROOT"
            explanation = "Set both factors equal to zero; dividing by x can remove the valid zero root."
    elif qid == "2024_P1_Q1.1.2":
        equation_match = re.search(r"2\s*x\s*\^?\s*2\s*\+\s*1\s*=\s*(\d+)\s*x", str(prompt), re.I)
        rhs_coefficient = equation_match.group(1) if equation_match else "4"
        wrong_standard = bool(re.search(rf"2x\^?2\+{re.escape(rhs_coefficient)}x\+1=0", compact))
        wrong_b = bool(re.search(rf"\bb\s*=\s*\+?{re.escape(rhs_coefficient)}\b", raw) and re.search(r"a\s*=\s*2", raw))
        if wrong_standard or wrong_b:
            mid = "M_2024_P1_Q1_112_STANDARD_FORM_SIGN"
            explanation = "Move 4x to the left to get 2x^2-4x+1=0, so the signed coefficient is b=-4."
    elif qid == "2024_P1_Q1.1.3":
        inside_interval = bool(re.search(r"-?\d+(?:\.\d+)?\s*<\s*x\s*<\s*-?\d+(?:\.\d+)?", raw))
        conjunction = bool(re.search(r"x\s*<\s*-?\d+(?:\.\d+)?\s+and\s+x\s*>\s*-?\d+(?:\.\d+)?|x\s*>\s*-?\d+(?:\.\d+)?\s+and\s+x\s*<\s*-?\d+(?:\.\d+)?", raw))
        if inside_interval or conjunction:
            mid = "M_2024_P1_Q1_113_INEQUALITY_AS_EQUATION"
            explanation = "The product is positive outside the critical values, and the two outside intervals are joined by 'or'."
    elif qid == "2024_P1_Q1.1.4":
        wrong_law = bool(re.search(r"2\^\(?2x\)?-2\^x\+2", compact))
        keeps_negative = bool(re.search(r"2\^x\s*=\s*-\d+", raw))
        rejects_negative = bool(re.search(r"reject|no real solution|no solution|invalid", raw))
        if wrong_law or (keeps_negative and not rejects_negative):
            mid = "M_2024_P1_Q1_114_EXPONENT_LAW_OR_INVALID_ROOT"
            explanation = "Use 2^(x+2)=4(2^x), then reject a negative value for 2^x."
    elif qid == "2024_P1_Q1.1.5":
        includes_extraneous = bool(re.search(r"x\s*=\s*-\d+", raw))
        checks_rejection = bool(re.search(r"reject|invalid|does not satisfy|not valid", raw))
        if includes_extraneous and not checks_rejection and re.search(r"square|x\^2|x\s*\(\s*x\s*\+\s*6", raw):
            mid = "M_2024_P1_Q1_115_EXTRANEOUS_SURD_ROOT"
            explanation = "Check each negative candidate in the original radical equation; squaring can introduce an invalid root."
    elif qid == "2024_P1_Q1.2":
        has_x_answers = bool(re.search(r"x\s*=\s*-?\d+(?:\.\d+)?", raw))
        has_y_answers = bool(re.search(r"y\s*=", raw)) or bool(re.search(r"\(\s*-?\d+\s*[,;]\s*-?\d+\s*\)", raw))
        if has_x_answers and not has_y_answers:
            mid = "M_2024_P1_Q1_2_OMIT_COORDINATE"
            explanation = "Substitute each x-value into the linear equation and report its corresponding y-value."
    elif qid == "2024_P1_Q1.3":
        start_match = re.search(r"1\s*\+\s*1\s*/\s*(\d+)", str(prompt))
        denominator = int(start_match.group(1)) if start_match else 2
        has_telescoped_form = bool(re.search(rf"\(n\s*\+\s*1\)\s*/\s*{denominator}|\(n\+1\)/{denominator}", raw))
        wrong_conclusion = bool(
            re.search(r"n\s+is\s+even|n\s*%\s*2\s*=\s*0|all\s+integer\s+n", raw)
            or re.search(rf"n\s+is\s+a\s+multiple\s+of\s+{denominator}\b", raw)
        )
        if has_telescoped_form and wrong_conclusion:
            mid = "M_2024_P1_Q1_3_TELESCOPING_CONCLUSION"
            explanation = "For (n+1)/2 to be an integer, n+1 must be even, so n is odd with n>=3."

    if mid is None and qid == "2024_P1_Q1.1.3":
        # The generic connector rule must not mistake "critical values -1 and 3"
        # for using 'and' between solution intervals. Accept only the exact
        # outside intervals implied by the visible quadratic in the prompt.
        prompt_compact = re.sub(r"\s+", "", str(prompt).lower())
        quadratic = re.search(r"x\^2([+-]\d*)x([+-]\d+)>0", prompt_compact)
        interval = re.search(r"x\s*<\s*(-?\d+(?:/\d+|\.\d+)?)\s+or\s+x\s*>\s*(-?\d+(?:/\d+|\.\d+)?)", raw)
        if quadratic and interval:
            b_text, c_text = quadratic.groups()
            b = int(b_text.replace("+", "1") if b_text == "+" else b_text.replace("-", "-1") if b_text == "-" else b_text)
            c = int(c_text)
            discriminant = b*b - 4*c
            root = math.isqrt(discriminant) if discriminant >= 0 else -1
            if root >= 0 and root*root == discriminant:
                exact_roots = sorted((Fraction(-b-root, 2), Fraction(-b+root, 2)))
                try:
                    response_roots = (Fraction(interval.group(1)), Fraction(interval.group(2)))
                except (ValueError, ZeroDivisionError):
                    response_roots = ()
                if tuple(exact_roots) == response_roots:
                    return DiagnosisResult(
                        error_type=ErrorType.NONE,
                        misconception_id=None,
                        confidence=0.98,
                        rule_id="D_2024_P1_Q1_113_CORRECT_OUTSIDE_INTERVALS",
                        explanation="The written outside intervals match the roots and the positive leading coefficient.",
                    )

    if mid is None and qid == "2024_P1_Q1.1.2":
        equation = re.search(r"2\s*x\s*\^\s*2\s*\+\s*1\s*=\s*(\d+)\s*x", str(prompt), re.I)
        completed_square = re.search(r"\(\s*x\s*-\s*(\d+)\s*/\s*4\s*\)\s*\^\s*2\s*=\s*\(?\s*(\d+)\s*\)?\s*/\s*16", raw)
        final_roots = [float(value) for value in re.findall(r"x\s*=\s*(-?\d+\.\d+)", raw)]
        if equation and completed_square:
            b = int(equation.group(1))
            center_numerator, rhs_numerator = map(int, completed_square.groups())
            discriminant = b*b - 8
            expected_roots = sorted([round((b+math.sqrt(discriminant))/4, 2), round((b-math.sqrt(discriminant))/4, 2)])
            if center_numerator == b and rhs_numerator == discriminant and sorted(final_roots) == expected_roots:
                return DiagnosisResult(
                    error_type=ErrorType.NONE,
                    misconception_id=None,
                    confidence=0.98,
                    rule_id="D_2024_P1_Q1_112_VALID_COMPLETING_SQUARE_METHOD",
                    explanation="The completed-square method and rounded roots are mathematically equivalent to the quadratic formula.",
                )

    if mid is None and qid == "2024_P1_Q1.1.4":
        positive_candidate = re.search(r"2\^x\s*=\s*(\d+)", raw)
        exponent = re.search(r"(?m)^\s*x\s*=\s*(\d+)\b", raw)
        rejected_negative = bool(re.search(r"reject|no real solution|no solution|invalid", raw))
        if positive_candidate and exponent and rejected_negative:
            value, power = int(positive_candidate.group(1)), int(exponent.group(1))
            if value == 2**power:
                return DiagnosisResult(
                    error_type=ErrorType.NONE,
                    misconception_id=None,
                    confidence=0.98,
                    rule_id="D_2024_P1_Q1_114_VALID_POSITIVE_ROOT_AND_REJECTION",
                    explanation="The positive exponential candidate is solved and the impossible negative candidate is rejected.",
                )

    if mid is None and qid == "2024_P1_Q1.1.5":
        rejected_candidate = bool(re.search(r"x\s*=\s*-\d+[^\n]*(?:reject|invalid)|(?:reject|invalid)[^\n]*x\s*=\s*-\d+", raw))
        if rejected_candidate:
            return DiagnosisResult(
                error_type=ErrorType.NONE,
                misconception_id=None,
                confidence=0.98,
                rule_id="D_2024_P1_Q1_115_EXTRANEOUS_ROOT_REJECTED",
                explanation="The learner explicitly rejects the non-solution candidate from the squared equation.",
            )

    if mid is None and qid == "2024_P1_Q1.3":
        start_match = re.search(r"1\s*\+\s*1\s*/\s*(\d+)", str(prompt))
        denominator = int(start_match.group(1)) if start_match else 2
        correct_original = denominator == 2 and bool(re.search(r"n\s+is\s+odd", raw)) and bool(re.search(r"n\s*>=\s*3|n\s*>\s*2", raw))
        correct_general = bool(re.search(rf"n\s*=\s*k\s*\*\s*{denominator}\s*-\s*1", raw)) and bool(re.search(r"k\s*>=\s*2", raw))
        if correct_original or correct_general:
            return DiagnosisResult(
                error_type=ErrorType.NONE,
                misconception_id=None,
                confidence=0.98,
                rule_id="D_2024_P1_Q1_3_VALID_DIVISIBILITY_CONCLUSION",
                explanation="The parity or divisibility conclusion follows from the telescoped product.",
            )

    if mid is None:
        return None
    return DiagnosisResult(
        error_type=ErrorType.PROCEDURAL,
        misconception_id=mid,
        confidence=0.9,
        rule_id=f"D_{mid}",
        explanation=explanation,
    )


def _diagnose_2025_p1_q3_work(question_id, learner_lines, prompt=""):
    """Recognize documented 2025 torpedo-sequence errors from visible working."""
    qid=str(question_id or "")
    if qid not in {"2025_P1_Q3.1","2025_P1_Q3.2","2025_P1_Q3.3","2025_P1_Q3.4"}:
        return None
    lines=[str(line).strip() for line in (learner_lines or []) if str(line).strip()]
    if len(lines)<2:
        return None
    raw="\n".join(lines).lower()
    compact=re.sub(r"\s+","",raw)
    mid=None; explanation=""
    if qid=="2025_P1_Q3.1":
        # The memorandum's required method is a marking constraint. A correct
        # general-term method is not itself evidence of a mathematical
        # misconception, so explicitly keep a formula that reproduces the
        # three supplied terms out of the diagnosis path.
        terms=[int(value) for value in re.findall(r"(-?\d+)\s*m\b",str(prompt),re.I)]
        formula=re.search(
            r"t\s*_?n\s*=\s*-\s*n\s*\^\s*2\s*([+-])\s*(\d+)\s*n\s*([+-])\s*(\d+)",
            raw,
        )
        if len(terms)>=3:
            t1,t2,t3=terms[-3:]
            d1,d2=t2-t1,t3-t2
            second=d2-d1
            d3,d4=d2+second,d2+2*second
            t5=t3+d3+d4
            if formula:
                linear=int(formula.group(2))*(1 if formula.group(1)=="+" else -1)
                constant=int(formula.group(4))*(1 if formula.group(3)=="+" else -1)
                formula_matches=all(-n*n+linear*n+constant==term for n,term in zip((1,2,3),terms[-3:]))
            else:
                formula_matches=False
            has_second=bool(re.search(rf"second\s+difference\s*(?:is\s*)?=\s*{second}\b",raw))
            has_next=bool(re.search(rf"next\s+differences?\s*:?\s*{d3}\s*[,;]\s*{d4}\b",raw))
            has_initial=bool(re.search(rf"first\s+differences?\s*:?\s*{d1}\s*[,;]\s*{d2}\b",raw))
            has_correct_t5=bool(re.search(rf"t\s*_?5\s*=\s*(?:{t3}\s*\+\s*{d3}\s*\+\s*{d4}\s*=\s*)?{t5}\b",raw))
            if formula_matches or (has_second and has_next and has_correct_t5 and (has_initial or d1>0 and d2>0)):
                return DiagnosisResult(
                    error_type=ErrorType.NONE,
                    misconception_id=None,
                    confidence=0.98,
                    rule_id="D_2025_P1_Q3_1_CORRECT_METHOD_NOT_A_MISCONCEPTION",
                    explanation="The written method reproduces the supplied sequence and T5; memo method credit is assessed separately.",
                )

        # Diagnose only the explicitly shown sign reversal in the first
        # differences, and only when the supplied depths themselves increase.
        # An incorrect final value without this working remains uncertain.
        if len(terms)>=3:
            observed=re.search(
                r"first\s+differences?\s*(?:are\s*)?[:=]\s*([−-]?\d+)\s*[,;]\s*([−-]?\d+)",
                raw,
            )
            reversed_steps=bool(
                re.search(r"t\s*_?1\s*-\s*t\s*_?2\s*=\s*\d+\s*-\s*\d+\s*=\s*[−-]\s*\d+",raw)
                and re.search(r"t\s*_?2\s*-\s*t\s*_?3\s*=\s*\d+\s*-\s*\d+\s*=\s*[−-]\s*\d+",raw)
            )
            listed_wrong_sign=bool(
                observed
                and d1>0 and d2>0
                and (int(observed.group(1).replace("−","-")),int(observed.group(2).replace("−","-")))==(-d1,-d2)
            )
            if d1>0 and d2>0 and (listed_wrong_sign or reversed_steps):
                mid="M_2025_P1_Q3_1_DIFFERENCE_SIGN"
                explanation="The depths increase, so the first differences are T2-T1 and T3-T2. Reversing those subtractions changes both signs."
    elif qid=="2025_P1_Q3.2":
        if re.search(r"2\s*a\s*\+\s*b\s*=",raw):
            mid="M_2025_P1_Q3_2_WRONG_FIRST_DIFFERENCE_INDEX"
            explanation="For T_n=an^2+bn+c, T_2-T_1=3a+b, not 2a+b."
    elif qid=="2025_P1_Q3.3":
        formula=re.search(r"t\s*_?n\s*=\s*[-−]\s*n\s*\^\s*2\s*\+\s*(\d+)\s*n\s*([+-]\s*\d+)",str(prompt),re.I)
        if formula:
            b=int(formula.group(1)); vertex=b//2
            finds_vertex=bool(re.search(rf"n\s*=\s*{vertex}\b",raw))
            substitutes_depth=bool(re.search(rf"t\s*_?{vertex}\s*=|depth\s*=|maximum depth\s*=",raw))
            if finds_vertex and not substitutes_depth:
                mid="M_2025_P1_Q3_3_STOPS_AT_TIME"
                explanation=f"n={vertex} is the time of maximum depth; substitute it into T_n to find the depth in metres."
    else:
        formula=re.search(r"t\s*_?n\s*=\s*[-−]\s*n\s*\^\s*2\s*\+\s*(\d+)\s*n\s*([+-]\s*\d+)",str(prompt),re.I)
        if formula:
            b=int(formula.group(1)); second=b-3
            lists_both=bool(re.search(rf"n\s*=\s*3\s+or\s+n\s*=\s*{second}\b|n\s*=\s*{second}\s+or\s+n\s*=\s*3\b",raw))
            selects_second=bool(re.search(rf"second time[^\n]*{second}|{second}[^\n]*second time",raw))
            if lists_both and not selects_second:
                mid="M_2025_P1_Q3_4_BOTH_ROOTS_NOT_SECOND"
                explanation=f"The first time is n=3; the question asks for the second time, n={second}."
    if mid is None and qid=="2025_P1_Q3.2":
        correct_coefficient_steps=bool(
            re.search(r"2a\s*=\s*-2",raw)
            and re.search(r"a\s*=\s*-1",raw)
            and (
                re.search(r"3a\s*\+\s*b\s*=",raw)
                or re.search(r"3\s*\(\s*-1\s*\)\s*\+\s*b\s*=",raw)
            )
        )
        if correct_coefficient_steps:
            return DiagnosisResult(
                error_type=ErrorType.NONE,
                misconception_id=None,
                confidence=0.98,
                rule_id="D_2025_P1_Q3_2_CORRECT_SECOND_DIFFERENCE_METHOD",
                explanation="The second difference and first-difference equation are used correctly.",
            )
    if mid is None:
        return None
    return DiagnosisResult(error_type=ErrorType.PROCEDURAL,misconception_id=mid,confidence=0.9,rule_id=f"D_{mid}",explanation=explanation)


def _diagnose_2025_p1_q4_work(question_id, learner_lines, prompt=""):
    """Recognize visible, question-specific 2025 P1 Q4 conversion errors."""
    qid=str(question_id or "")
    if qid not in {"2025_P1_Q4.1","2025_P1_Q4.2","2025_P1_Q4.4","2025_P1_Q4.6"}:
        return None
    lines=[str(line).strip() for line in (learner_lines or []) if str(line).strip()]
    if len(lines)<2:
        return None
    raw="\n".join(lines).lower()
    prompt_text=str(prompt or "").lower()
    mid=None
    explanation=""
    if qid=="2025_P1_Q4.1":
        base=re.search(r"log\s*_?\s*\(\s*1\s*/\s*(\d+)\s*\)|log\s+base\s+1\s*/\s*(\d+)",prompt_text)
        if base:
            denominator=base.group(1) or base.group(2)
            used_reciprocal_as_base=bool(re.search(rf"{denominator}\s*\^\s*t\s*=",raw))
            correct_log_conversion=bool(re.search(rf"\(\s*1\s*/\s*{denominator}\s*\)\s*\^\s*t",raw))
            if correct_log_conversion:
                final_t=re.findall(r"\bt\s*=\s*([+-]?\d+)",raw)
                if final_t and int(final_t[-1])<0:
                    return DiagnosisResult(
                        error_type=ErrorType.NONE,
                        misconception_id=None,
                        confidence=0.98,
                        rule_id="D_2025_P1_Q4_1_CORRECT_RECIPROCAL_BASE_METHOD",
                        explanation="The reciprocal base is retained and the negative logarithm value is consistent with the work.",
                    )
                return DiagnosisResult(
                    error_type=ErrorType.UNKNOWN,
                    misconception_id=None,
                    confidence=0.3,
                    rule_id="D_2025_P1_Q4_1_CONVERSION_SHOWN_CAUSE_UNCLEAR",
                    explanation="The exponential conversion is correct; the remaining inconsistency does not establish a specific misconception.",
                )
            if used_reciprocal_as_base and not correct_log_conversion:
                mid="M_2025_P1_Q4_1_RECIPROCAL_LOG"
                explanation=f"Keep the reciprocal base 1/{denominator} when rewriting the logarithm exponentially."
    elif qid=="2025_P1_Q4.2":
        if "x-intercept" in prompt_text and re.search(r"(?:a\s*=\s*)?\(\s*0\s*[;,]\s*[1-9]\d*\s*\)",raw):
            mid="M_2025_P1_Q4_2_SWAP_INTERCEPT_COORDINATES"
            explanation="An x-intercept lies on the x-axis, so its second coordinate is zero."
    elif qid=="2025_P1_Q4.4":
        shift=re.search(r"\(\s*x\s*-\s*(\d+)\s*\)",prompt_text)
        expected_y=shift.group(1) if shift else "0"
        if "asymptote" in raw and re.search(rf"\by\s*=\s*{expected_y}\b",raw):
            return DiagnosisResult(
                error_type=ErrorType.NONE,
                misconception_id=None,
                confidence=0.98,
                rule_id="D_2025_P1_Q4_4_CORRECT_INVERSE_ASYMPTOTE",
                explanation="The inverse asymptote is written with the correct horizontal variable and value.",
            )
        inverse_asymptote=bool(re.search(r"asymptote[^\n]*f\s*\^?\s*-\s*1|f\s*\^?\s*-\s*1[^\n]*asymptote",raw))
        wrong_variable=bool(re.search(r"(?:asymptote|inverse)[^\n]*\bx\s*=\s*[+-]?\d+",raw))
        if inverse_asymptote and wrong_variable:
            mid="M_2025_P1_Q4_4_WRONG_ASYMPTOTE_VARIABLE"
            explanation="The inverse reflects x=0 to the horizontal asymptote y=0; use y as the fixed variable."
    else:
        asks_y_values=bool(re.search(r"y\s*-?\s*values|range",prompt_text)) or qid=="2025_P1_Q4.6"
        reports_x_interval=bool(re.search(r"(?:range|y\s*-?\s*values?)[^\n]*\bx\s*(?:>|<|in\b|∈)",raw))
        if asks_y_values and reports_x_interval and not re.search(r"0\s*<\s*y\s*<",raw):
            mid="M_2025_P1_Q4_6_REPORTS_X_INTERVAL"
            explanation="x>... is the input restriction; report the corresponding y-values of h."
    if mid is None:
        return None
    return DiagnosisResult(
        error_type=ErrorType.PROCEDURAL,
        misconception_id=mid,
        confidence=0.9,
        rule_id=f"D_{mid}",
        explanation=explanation,
    )


def _diagnose_2025_p1_q5_work(question_id, learner_lines, prompt=""):
    """Recognize explicit graph, intercept and tangent errors in 2025 P1 Q5."""
    qid=str(question_id or "")
    supported={"2025_P1_Q5.1","2025_P1_Q5.2","2025_P1_Q5.3.1","2025_P1_Q5.3.2","2025_P1_Q5.4","2025_P1_Q5.5","2025_P1_Q5.6"}
    if qid not in supported:
        return None
    lines=[str(line).strip() for line in (learner_lines or []) if str(line).strip()]
    if len(lines)<2:
        return DiagnosisResult(ErrorType.UNKNOWN,None,0.3,"D_2025_P1_Q5_INSUFFICIENT_WORKING","The visible work is not enough to identify a particular graph misconception.")
    raw="\n".join(lines).lower()
    prompt_text=str(prompt or "").lower()
    mid=None
    explanation=""
    if qid=="2025_P1_Q5.1":
        writes_all_real=bool(re.search(r"x\s*(?:in|∈)\s*r|all\s+real\s+x",raw))
        excludes_pole=bool(re.search(r"x\s*(?:!=|≠)\s*3\b",raw))
        if "domain" in raw and writes_all_real and not excludes_pole:
            mid="M_2025_P1_Q5_1_INCLUDES_ASYMPTOTE"
            explanation="The denominator vanishes at x=3, so the vertical asymptote is excluded from the domain."
    elif qid=="2025_P1_Q5.2":
        strict_upper=bool(re.search(r"\by\s*<\s*(?![=≤])\s*[+-]?\d+",raw))
        if "range" in raw and strict_upper:
            mid="M_2025_P1_Q5_2_EXCLUDES_MAXIMUM"
            explanation="The downward parabola reaches its maximum at the turning point, so that y-value is included."
    elif qid=="2025_P1_Q5.3.1":
        lower=re.search(r"vertical\s+asymptote\s+x\s*=\s*([+-]?\d+)",prompt_text)
        point=re.search(r"(?:intersection|intersect)[^\n]*?\(\s*([+-]?\d+)\s*[;,]",prompt_text)
        left=int(lower.group(1)) if lower else 3
        right=int(point.group(1)) if point else 5
        correct_interval=bool(re.search(rf"{left}\s*<\s*x\s*(?:<=|≤)\s*{right}",raw))
        if correct_interval:
            return DiagnosisResult(
                error_type=ErrorType.NONE,
                misconception_id=None,
                confidence=0.98,
                rule_id="D_2025_P1_Q5_3_1_CORRECT_GRAPH_ENDPOINTS",
                explanation="The pole is excluded and the included intersection is retained.",
            )
        closed_left=bool(re.search(rf"{left}\s*(?:<=|≤)\s*x\s*(?:<=|≤)\s*{right}",raw))
        open_right=bool(re.search(rf"{left}\s*<\s*x\s*<\s*{right}",raw))
        if closed_left or open_right:
            mid="M_2025_P1_Q5_3_1_WRONG_INTERVAL_ENDPOINTS"
            explanation=f"Exclude the pole x={left}, but include x={right} where equality g=f is allowed."
    elif qid=="2025_P1_Q5.3.2":
        roots=re.search(r"critical\s+values?\s+x\s*=\s*([+-]?\d+)\s+and\s+x\s*=\s*([+-]?\d+)",prompt_text)
        left,right=(int(roots.group(1)),int(roots.group(2))) if roots else (1,5)
        uses_and=bool(re.search(rf"x\s*<\s*{left}\s+and\s+x\s*>\s*{right}|x\s*>\s*{right}\s+and\s+x\s*<\s*{left}",raw))
        if uses_and:
            mid="M_2025_P1_Q5_3_2_AND_FOR_DISJOINT_INTERVALS"
            explanation="The outside intervals are disjoint alternatives; join them with 'or'."
    elif qid=="2025_P1_Q5.4":
        vertex=re.search(r"p\s*=\s*\(\s*([+-]?\d+)\s*[;,]\s*(-?\d+)\s*\)",prompt_text)
        h=int(vertex.group(1)) if vertex else 3
        wrong_sign=bool(h>0 and re.search(rf"x\s*\+\s*{h}\s*\)\s*\^?\s*2",raw))
        if wrong_sign:
            mid="M_2025_P1_Q5_4_VERTEX_SIGN"
            explanation=f"A vertex at x={h} requires a bracket that vanishes at h: use (x-{h}), not (x+{h})."
    elif qid=="2025_P1_Q5.5":
        if re.search(r"both\s+(?:x-?intercepts|roots)\s+of\s+f[^\n]*(?:m|t)|t\s+is\s+the\s+(?:other|second)\s+root\s+of\s+f",raw):
            mid="M_2025_P1_Q5_5_USES_PARABOLA_ROOT_FOR_T"
            explanation="M is defined from f, but T is the x-intercept of g; solve the two functions separately."
    else:
        secant_used=bool(re.search(r"average\s+(?:gradient|slope)|secant\s+(?:gradient|slope)",raw))
        tangent_claim=bool(re.search(r"tangent[^\n]*(?:gradient|slope)|(?:gradient|slope)[^\n]*tangent",raw))
        if secant_used and tangent_claim:
            mid="M_2025_P1_Q5_6_SECANT_AS_TANGENT_GRADIENT"
            explanation="The derivative at D gives the tangent gradient; the average gradient PD is a secant slope."
    if mid:
        return DiagnosisResult(ErrorType.PROCEDURAL,mid,0.9,f"D_{mid}",explanation)
    return DiagnosisResult(
        error_type=ErrorType.UNKNOWN,
        misconception_id=None,
        confidence=0.3,
        rule_id=f"D_{qid}_NO_SUPPORTED_PATTERN",
        explanation="The visible work does not establish one of the tested 2025 Q5 error patterns.",
    )


def _diagnose_2025_p1_q6_work(question_id, learner_lines, prompt=""):
    """Recognize explicit 2025 Q6 sign, assumption and translation errors."""
    qid=str(question_id or "")
    supported={"2025_P1_Q6.1","2025_P1_Q6.2","2025_P1_Q6.3"}
    if qid not in supported:
        return None
    lines=[str(line).strip() for line in (learner_lines or []) if str(line).strip()]
    if len(lines)<2:
        return DiagnosisResult(ErrorType.UNKNOWN,None,0.3,"D_2025_P1_Q6_INSUFFICIENT_WORKING","The visible steps are insufficient to establish a specific Q6 misconception.")
    raw="\n".join(lines).lower()
    prompt_text=str(prompt or "").lower()
    mid=None
    explanation=""
    if qid=="2025_P1_Q6.1":
        if "x-intercept" in prompt_text and re.search(r"\(\s*p\s*[;,]\s*0\s*\)",raw) and not re.search(r"\(\s*-\s*p\s*[;,]\s*0\s*\)",raw):
            mid="M_2025_P1_Q6_1_WRONG_INTERCEPT_SIGN"
            explanation="The vertical asymptote is x=-p, so its x-axis point has x-coordinate -p, not p."
    elif qid=="2025_P1_Q6.2":
        assumed=bool(re.search(r"assum\w*[^\n]*x\s*=\s*1",raw) and re.search(r"y\s*-?\s*axis|other\s+intersection|other\s+point",raw))
        if assumed:
            mid="M_2025_P1_Q6_2_ASSUMES_OTHER_X_COORDINATE"
            explanation="The condition at x=1 applies to the horizontal asymptote intersection only; use x=0 and x=3 for the other stated points."
    else:
        wrong_move=bool(re.search(r"translate[^\n]*\b(?:up|left)\b",raw))
        if wrong_move:
            mid="M_2025_P1_Q6_3_WRONG_TRANSLATION_DIRECTION"
            explanation="Compare the parallel line g with the slope-1 symmetry axis through the hyperbola centre, then translate in the correct direction."
    if mid:
        return DiagnosisResult(ErrorType.PROCEDURAL,mid,0.9,f"D_{mid}",explanation)
    return DiagnosisResult(ErrorType.UNKNOWN,None,0.3,f"D_{qid}_NO_SUPPORTED_PATTERN","The working does not establish one of the tested 2025 Q6 errors.")


def _diagnose_2025_p1_q7_finance_work(question_id, learner_lines, prompt=""):
    """Recognize explicit annuity-timing and loan-balance errors in 2025 P1 Q7."""
    qid=str(question_id or "")
    supported={"2025_P1_Q7.2","2025_P1_Q7.3.1","2025_P1_Q7.3.2"}
    if qid not in supported:
        return None
    lines=[str(line).strip() for line in (learner_lines or []) if str(line).strip()]
    if len(lines)<2:
        return DiagnosisResult(ErrorType.UNKNOWN,None,0.3,"D_2025_P1_Q7_INSUFFICIENT_WORKING","The written work is not sufficient to identify a specific finance misconception.")
    raw="\n".join(lines).lower()
    prompt_text=str(prompt or "").lower()
    mid=None
    explanation=""
    if qid=="2025_P1_Q7.2":
        count_match=re.search(r"(\d+)\s+deposits?",prompt_text)
        expected_count=int(count_match.group(1)) if count_match else 24
        wrong_count=re.search(r"\bn\s*=\s*(\d+)",raw)
        if wrong_count and int(wrong_count.group(1))!=expected_count and ("deposit" in raw or "quarter" in raw):
            mid="M_2025_P1_Q7_2_WRONG_DEPOSIT_COUNT"
            explanation=f"Count the deposits inclusively; this schedule contains {expected_count} deposits."
        elif "ordinary annuity" in raw or ("last deposit" in raw and "no extra" in raw and "quarter" in raw):
            mid="M_2025_P1_Q7_2_OMITS_FINAL_QUARTER"
            explanation="The last beginning-of-quarter deposit earns one more quarter before withdrawal; multiply by (1+i)."
        elif re.search(r"\bp\s*=\s*\d.*(?:1\s*-\s*\(1\s*\+\s*i|present\s+value)",raw):
            mid="M_2025_P1_Q7_2_USES_PRESENT_VALUE"
            explanation="The question asks for an accumulated future value, so move deposits forward to the withdrawal date."
    elif qid=="2025_P1_Q7.3.1":
        if ("missed" in raw or "defer" in raw) and re.search(r"(?:no|without)\s+(?:interest|growth)|use\s+(?:the\s+)?original\s+principal",raw):
            mid="M_2025_P1_Q7_3_1_OMITS_MISSED_MONTHS"
            explanation="Interest accrues during the three missed monthly payments; grow the loan before valuing repayments."
        elif re.search(r"\bf\s*=.*(?:\(\s*1\s*\+\s*i\s*\)\s*\^\s*n\s*-\s*1|future\s+value)",raw):
            mid="M_2025_P1_Q7_3_1_USES_FUTURE_VALUE"
            explanation="Set the grown loan balance equal to the present value of the repayments."
        elif ("total" in raw or "from the loan date" in raw) and re.search(r"(?:only|just)\s+(?:n|the\s+payment\s+months)|total\s*=\s*(?:ceil\()?n",raw):
            mid="M_2025_P1_Q7_3_1_OMITS_MISSED_MONTHS_FROM_TOTAL"
            explanation="Add the three missed months to the repayment months when measuring from the grant date."
    else:
        if ("balance" in raw and "payment" in raw) and re.search(r"(?:n\s*=\s*\d+\s+months|use\s+total\s+months)",raw):
            mid="M_2025_P1_Q7_3_2_WRONG_BALANCE_PERIODS"
            explanation="Use the number of regular repayments in the balance formula, not elapsed loan months."
        elif "final payment" in raw and ("no extra" in raw or "same as the balance" in raw or "without interest" in raw):
            mid="M_2025_P1_Q7_3_2_OMITS_FINAL_MONTH_INTEREST"
            explanation="The balance earns one more month of interest before the final payment."
    if mid:
        return DiagnosisResult(ErrorType.PROCEDURAL,mid,0.9,f"D_{mid}",explanation)
    return DiagnosisResult(ErrorType.UNKNOWN,None,0.3,f"D_{qid}_NO_SUPPORTED_PATTERN","The written work does not establish a supported 2025 Q7 finance error.")


def _diagnose_2025_p1_q8_work(question_id, learner_lines, prompt=""):
    """Recognize the documented 2025 first-principles and power-rewrite errors."""
    qid=str(question_id or "")
    if qid not in {"2025_P1_Q8.1","2025_P1_Q8.2.2"}:
        return None
    lines=[str(line).strip() for line in (learner_lines or []) if str(line).strip()]
    if len(lines)<2:
        return DiagnosisResult(ErrorType.UNKNOWN,None,0.3,"D_2025_P1_Q8_INSUFFICIENT_WORKING","The visible steps are insufficient to establish a specific calculus error.")
    raw="\n".join(lines).lower()
    prompt_text=str(prompt or "").lower()
    mid=None
    explanation=""
    if qid=="2025_P1_Q8.1":
        missing_h=bool(re.search(r"(?:f\s*\(\s*x\s*\+\s*h\s*\).*?f\s*\(\s*x\s*\)|\]\s*)\s*/\s*x\b",raw,re.S))
        if missing_h:
            mid="M_2025_P1_Q8_1_MISSING_H_DENOMINATOR"
            explanation="The first-principles quotient divides by the input increment h, not by x."
        else:
            quadratic_given=re.search(r"f\s*\(\s*x\s*\)\s*=\s*[-+]?\s*\d*\s*x\s*([+-])\s*\d+",prompt_text)
            changed_degree=bool(quadratic_given and re.search(r"f\s*\(\s*x\s*\+\s*h\s*\).*?\(\s*x\s*\+\s*h\s*\)\s*\^\s*2",raw,re.S))
            if changed_degree:
                mid="M_2025_P1_Q8_1_CHANGES_LINEAR_TO_QUADRATIC"
                explanation="Keep the given f linear when substituting x+h; the expression does not acquire a square."
    else:
        original=re.search(r"\(\s*(\d+)\s*x\s*\^\s*(\d+)\s*\+\s*(\d+)\s*\)\s*/\s*x\s*\^\s*(\d+)",prompt_text)
        if original:
            n,m=int(original.group(2)),int(original.group(4))
            rewrite_lines=[line for line in lines if re.search(r"\by\s*=",line,re.I) and "/" not in line]
            wrong_first=any(re.search(rf"x\s*\^\s*{n}\b",line.lower()) for line in rewrite_lines)
            wrong_constant=any(re.search(r"\+\s*\d+\s*$",line.lower()) for line in rewrite_lines)
            if wrong_first or wrong_constant:
                mid="M_2025_P1_Q8_2_2_INVALID_POWER_REWRITE"
                explanation=f"Divide both numerator terms by x^{m}; subtract exponents before differentiating."
    if mid:
        return DiagnosisResult(ErrorType.PROCEDURAL,mid,0.9,f"D_{mid}",explanation)
    return DiagnosisResult(ErrorType.UNKNOWN,None,0.3,f"D_{qid}_NO_SUPPORTED_PATTERN","The written calculus work does not establish one of the documented error patterns.")


def _diagnose_2025_p1_q9_work(question_id, learner_lines, prompt=""):
    """Recognize visible stationary-point, concavity, sign-chart and tangency errors."""
    qid=str(question_id or "")
    if qid not in {"2025_P1_Q9.1","2025_P1_Q9.2","2025_P1_Q9.3","2025_P1_Q9.4"}:
        return None
    lines=[str(line).strip() for line in (learner_lines or []) if str(line).strip()]
    if len(lines)<2:
        return DiagnosisResult(ErrorType.UNKNOWN,None,0.3,"D_2025_P1_Q9_INSUFFICIENT_WORKING","The visible steps are insufficient to assign a specific cubic-graph error.")
    raw="\n".join(lines).lower()
    mid=None
    explanation=""
    if qid=="2025_P1_Q9.1":
        has_derivative=bool(re.search(r"f\s*'?\s*\(x\)\s*=",raw))
        explicitly_zero=bool(re.search(r"f\s*'?\s*\(x\)\s*=\s*0|f\s*'?\s*\(x\).*?=\s*0",raw))
        has_stationary_values=bool(
            re.search(r"x\s*=\s*[-+]?\d+(?:/\d+)?\s+or\s+x\s*=",raw)
            or re.search(r"stationary\s+x-values?[^\n]*x\s*=\s*[-+]?\d+(?:/\d+)?\s+or\s+x\s*=",raw)
        )
        if has_derivative and has_stationary_values and not explicitly_zero:
            mid="M_2025_P1_Q9_1_OMITS_STATIONARY_CONDITION"
            explanation="Explicitly state f'(x)=0 before solving for turning-point x-values."
    elif qid=="2025_P1_Q9.2":
        solves_second_derivative=bool(re.search(r"f\s*''\s*\(x\)[^\n]*<\s*0",raw))
        wrong_direction=bool(re.search(r"(?:answer|interval|therefore)?[^\n]*x\s*>\s*[-+]?\d+(?:\s*/\s*\d+)?",raw))
        if solves_second_derivative and wrong_direction:
            mid="M_2025_P1_Q9_2_REVERSES_CONCAVITY_INTERVAL"
            explanation="For this cubic f'' is negative to the left of its zero, so the interval points toward smaller x-values."
    elif qid=="2025_P1_Q9.3":
        closed_endpoint=bool(re.search(r"(?:<=|≥|>=)",raw))
        if closed_endpoint and ("interval" in raw or "x-intercepts" in raw or re.search(r"[+-]?\d+\s*<=\s*x",raw)):
            mid="M_2025_P1_Q9_3_INCLUDES_ENDPOINTS"
            explanation="The product inequality is strict; at a root of f or f'' the product is zero, so endpoints are excluded."
        elif "algebra" in raw and re.search(r"f\s*\(x\)\s*\*\s*f\s*''",raw):
            mid="M_2025_P1_Q9_3_USES_UNESTABLISHED_PRODUCT_EQUATION"
            explanation="Use the graph to read f's sign, then combine it with f''; the question directs you to the graph."
    else:
        solves_function_as_line=bool(re.search(r"f\s*\(x\)\s*=\s*[-+]?\d+\s*x\s*\+\s*t|set\s+f\s*\(x\).*line",raw))
        uses_derivative=bool(re.search(r"f\s*'\s*\(x\)",raw))
        if solves_function_as_line and not uses_derivative:
            mid="M_2025_P1_Q9_4_EQUATES_FUNCTION_TO_TANGENT_LINE"
            explanation="At tangency, the line gradient equals f'(x); equate the derivative to the given slope."
    if mid:
        return DiagnosisResult(ErrorType.PROCEDURAL,mid,0.9,f"D_{mid}",explanation)
    return DiagnosisResult(ErrorType.UNKNOWN,None,0.3,f"D_{qid}_NO_SUPPORTED_PATTERN","The working does not establish a documented 2025 Q9 error pattern.")


def _diagnose_2025_p1_q11_work(question_id, learner_lines, prompt=""):
    """Recognize explicit table, weighted-probability and race-counting errors."""
    qid=str(question_id or "")
    supported={"2025_P1_Q11.1.1","2025_P1_Q11.1.2","2025_P1_Q11.2","2025_P1_Q11.3.1","2025_P1_Q11.3.2"}
    if qid not in supported:
        return None
    lines=[str(line).strip() for line in (learner_lines or []) if str(line).strip()]
    if len(lines)<2:
        return DiagnosisResult(ErrorType.UNKNOWN,None,0.3,"D_2025_P1_Q11_INSUFFICIENT_WORKING","The visible steps are insufficient to establish a probability misconception.")
    raw="\n".join(lines).lower()
    mid=None; explanation=""
    if qid=="2025_P1_Q11.1.1":
        assumes=bool(re.search(r"assum\w*[^\n]*\be\s*=\s*\d+",raw) and "independ" in raw)
        if assumes:
            mid="M_2025_P1_Q11_1_1_ASSUMES_TARGET_VALUE"
            explanation="Derive e from P(M and J)=P(M)P(J); do not assume the value you are asked to show."
    elif qid=="2025_P1_Q11.1.2":
        uses_conditional=bool(re.search(r"p\s*\(\s*energy\s*\|\s*female\s*\)|conditional\s+on\s+female|denominator\s*(?:is|=)\s*(?:female|female\s+total)",raw))
        if uses_conditional:
            mid="M_2025_P1_Q11_1_2_USES_CONDITIONAL_DENOMINATOR"
            explanation="This is the joint event female and energy drink from the whole group, not a probability conditional on being female."
    elif qid=="2025_P1_Q11.2":
        reversed_weights=bool(re.search(r"(?:1\s*/\s*4|0\.25)[^\n]*3\s*x[^\n]*(?:3\s*/\s*4|0\.75)[^\n]*x",raw))
        phrase=bool("non-rain" in raw and "rainy" in raw and "reverse" in raw and "p(coffee)" in raw)
        if reversed_weights or phrase:
            mid="M_2025_P1_Q11_2_REVERSES_CONDITIONAL_WEIGHTS"
            explanation="Weight P(coffee|rain) by P(rain), and P(coffee|no rain) by P(no rain)."
    elif qid=="2025_P1_Q11.3.1":
        total_arrangements=bool(re.search(r"\b\d+!",raw) or re.search(r"\bn!",raw))
        no_block=bool("no block" in raw or "without grouping" in raw or "arrange all runners" in raw)
        if total_arrangements and no_block:
            mid="M_2025_P1_Q11_3_1_DOES_NOT_BLOCK_ADJACENT_RUNNERS"
            explanation="Treat Andrew followed by Bongi as one fixed-order block before arranging the remaining runners."
    else:
        only_one_gap=bool(re.search(r"only[^\n]*(?:exactly|one)\s+gap|exactly\s+two\s+runners\s+between",raw))
        if only_one_gap:
            mid="M_2025_P1_Q11_3_2_COUNTS_ONE_GAP_ONLY"
            explanation="The condition is two or more runners between them, so include every larger gap and sum those cases."
    if mid:
        return DiagnosisResult(ErrorType.PROCEDURAL,mid,0.9,f"D_{mid}",explanation)
    return DiagnosisResult(ErrorType.UNKNOWN,None,0.3,f"D_{qid}_NO_SUPPORTED_PATTERN","The written work does not establish a supported 2025 Q11 error pattern.")


def _diagnose_2025_p1_q10_work(question_id, learner_lines, prompt=""):
    """Recognize visible cylinder-setup and optimization errors in 2025 P1 Q10."""
    qid=str(question_id or "")
    if qid not in {"2025_P1_Q10.1","2025_P1_Q10.2"}:
        return None
    lines=[str(line).strip() for line in (learner_lines or []) if str(line).strip()]
    if len(lines)<2:
        return DiagnosisResult(ErrorType.UNKNOWN,None,0.3,"D_2025_P1_Q10_INSUFFICIENT_WORKING","The written steps are insufficient to establish a specific optimization error.")
    raw="\n".join(lines).lower()
    mid=None
    explanation=""
    if qid=="2025_P1_Q10.1":
        if re.search(r"(?:perimeter|p)\s*=\s*x\s*\+\s*h",raw):
            mid="M_2025_P1_Q10_1_OMITS_SECOND_SIDE"
            explanation="The rectangle has two sides of length x and two of length h, so P=2x+2h."
        elif re.search(r"(?:radius|r)\s*=\s*x\b",raw) and not (
            re.search(r"x\s*=\s*2\s*\*?\s*pi\s*\*?\s*r",raw)
            or re.search(r"r\s*=\s*x\s*/\s*\(?\s*2\s*\*?\s*pi",raw)
        ):
            mid="M_2025_P1_Q10_1_USES_CIRCUMFERENCE_AS_RADIUS"
            explanation="The sheet width x is the circumference; use x=2*pi*r and r=x/(2*pi)."
    else:
        sets_volume_zero=bool(re.search(r"\bv\s*\(\s*x\s*\)\s*=\s*0|\bv\s*=\s*0",raw))
        sets_derivative_zero=bool(re.search(r"v\s*'\s*\(x\)\s*=\s*0",raw))
        if sets_volume_zero and not sets_derivative_zero:
            mid="M_2025_P1_Q10_2_SETS_VOLUME_TO_ZERO"
            explanation="An interior maximum is found from V'(x)=0; V(x)=0 is a zero-volume endpoint, not the optimum."
        elif re.search(r"x\s*=\s*0\s+or\s+x\s*=\s*[-+]?\d+(?:/\d+)?",raw) and re.search(r"(?:maximum|choose|select)[^\n]*x\s*=\s*0",raw):
            mid="M_2025_P1_Q10_2_KEEPS_ZERO_CRITICAL_POINT"
            explanation="x=0 is outside the physical domain x>12.5; keep the valid critical point."
    if mid:
        return DiagnosisResult(ErrorType.PROCEDURAL,mid,0.9,f"D_{mid}",explanation)
    return DiagnosisResult(ErrorType.UNKNOWN,None,0.3,f"D_{qid}_NO_SUPPORTED_PATTERN","The work does not show a supported 2025 Q10 error pattern.")


def _diagnose_2025_p1_q1_work(question_id, learner_lines, prompt=""):
    """Recognize explicit 2025 P1 Q1 errors from the original algebra work."""
    qid = str(question_id or "")
    if qid not in {"2025_P1_Q1.1.1", "2025_P1_Q1.1.2", "2025_P1_Q1.1.3", "2025_P1_Q1.1.4", "2025_P1_Q1.1.5", "2025_P1_Q1.2"}:
        return None
    lines = [str(line).strip() for line in (learner_lines or []) if str(line).strip()]
    if len(lines) < 2:
        return None
    raw = "\n".join(lines).lower()
    compact = re.sub(r"\s+", "", raw)
    mid = None
    explanation = ""
    if qid == "2025_P1_Q1.1.1":
        factors = re.findall(r"\(\s*x\s*([+-])\s*(\d+)\s*\)", str(prompt))
        wrong_roots = []
        correct_roots = []
        for sign, magnitude in factors:
            value = int(magnitude)
            wrong_root = value if sign == "+" else -value
            correct_root = -value if sign == "+" else value
            correct_roots.append(correct_root)
            if re.search(rf"x\s*=\s*{wrong_root}\b", raw):
                wrong_roots.append(wrong_root)
        listed_roots = {int(value) for value in re.findall(r"x\s*=\s*(-?\d+)\b", raw)}
        if wrong_roots and not set(correct_roots).issubset(listed_roots):
            mid = "M_SIGN_ERROR_READING_ROOT"
            explanation = "When solving a factor equation, reverse the sign: x+5=0 gives x=-5, while x-2=0 gives x=2."
    elif qid == "2025_P1_Q1.1.2":
        equation = re.search(r"5\s*x\s*\^\s*2\s*\+\s*2\s*=\s*-(\d+)\s*x", str(prompt), re.I)
        rhs = int(equation.group(1)) if equation else 9
        wrong_standard = bool(re.search(rf"5x\^?2-{rhs}x\+2=0", compact))
        wrong_b = bool(re.search(rf"\bb\s*=\s*-{rhs}\b", raw))
        if wrong_standard or wrong_b:
            mid = "M_2025_P1_Q1_112_STANDARD_FORM_ROUNDING"
            explanation = "Moving -9x to the left gives +9x, so b=+9 in 5x^2+9x+2=0."
    elif qid == "2025_P1_Q1.1.3":
        inside_interval = bool(re.search(r"0\s*<\s*x\s*<\s*\d+(?:/\d+|\.\d+)?", raw))
        wrong_and = bool(re.search(r"x\s*<\s*0\s+and\s+x\s*>\s*\d+(?:/\d+|\.\d+)?", raw))
        if inside_interval or wrong_and:
            mid = "M_2025_P1_Q1_113_INTERVALS"
            explanation = "The product 2x(4x-1) is positive outside the critical values 0 and 1/4, and disjoint intervals use 'or'."
    elif qid == "2025_P1_Q1.1.4":
        equation = re.search(r"2\s*\*\s*2\s*\^\s*\(\s*2x\s*\)\s*-\s*(\d+)\s*\*\s*2\s*\^\s*x\s*\+\s*(\d+)", str(prompt), re.I)
        k_roots = []
        if equation:
            middle, constant = map(int, equation.groups())
            discriminant = middle*middle - 8*constant
            if discriminant >= 0 and math.isqrt(discriminant)**2 == discriminant:
                k_roots = [Fraction(middle+math.isqrt(discriminant),4), Fraction(middle-math.isqrt(discriminant),4)]
        candidate_pattern = r"k\s*=\s*([+-]?\d+(?:/\d+)?)"
        listed = [Fraction(value) for value in re.findall(candidate_pattern, raw)]
        k_values = len(k_roots) == 2 and set(listed) >= {Fraction(k_roots[0]), Fraction(k_roots[1])}
        converts_to_x = bool(re.search(r"2\^x\s*=|(?:^|\n)x\s*=", raw))
        if k_values and not converts_to_x:
            mid = "M_2025_P1_Q1_114_BACK_SUBSTITUTION"
            explanation = "k=2^x is an intermediate substitution; convert k=1/2 and k=4 back to x=-1 and x=2."
        elif re.search(r"factor(?:ise|ize)?", raw) and re.search(r"2k\^2-9k\+4", compact) and not re.search(r"\(2k-1\)\(k-4\)", compact):
            mid = "M_2025_P1_Q1_114_FACTORISATION"
            explanation = "Check the factorisation by expanding; (2k-1)(k-4) gives 2k^2-9k+4."
    elif qid == "2025_P1_Q1.1.5":
        c_match = re.search(r"sqrt\s*\(\s*1\s*/\s*sqrt\s*\(\s*x\s*\)\s*\+\s*(\d+)\s*\)", str(prompt), re.I)
        constant = c_match.group(1) if c_match else "2"
        incorrectly_squares_terms = bool(
            re.search(rf"\(\s*1\s*/\s*sqrt\s*\(\s*x\s*\)\s*\+\s*{constant}\s*\)\s*\^\s*2", raw)
            and re.search(r"=\s*\(\s*1\s*/\s*sqrt\s*\(\s*x\s*\)\s*\)\s*\^\s*2", raw)
        )
        if incorrectly_squares_terms:
            mid = "M_2025_P1_Q1_115_SURD_SQUARING"
            explanation = "Square the isolated outer radical equation once; do not square individual terms again to remove the remaining 1/sqrt(x)."
    else:
        required_addend = re.search(r"5\s*x\s*y\s*=\s*x\s*\^\s*2\s*\+\s*(\d+)", str(prompt), re.I)
        addend = required_addend.group(1) if required_addend else "6"
        incorrect_equation = bool(
            re.search(rf"5\s*\(\s*x\s*\+\s*y\s*\)\s*=\s*x\^2\+{addend}", raw)
            or re.search(rf"5x\+y\s*=\s*x\^2\+{addend}", raw)
            or re.search(rf"5xy\s*=\s*x\^2(?!\s*\+\s*{addend}\b)", raw)
        )
        if incorrect_equation:
            mid = "M_2025_P1_Q1_2_WORD_RELATIONS"
            explanation = "'x is the sum of 2 and y' gives x=y+2; '6 more than x squared' means 5xy=x^2+6."

    if mid is None and qid == "2025_P1_Q1.1.3":
        prompt_roots = re.search(r"8\s*x\s*\^\s*2\s*>\s*(\d+)\s*x", str(prompt), re.I)
        interval = re.search(r"x\s*<\s*0\s+or\s+x\s*>\s*(\d+(?:/\d+|\.\d+)?)", raw)
        if prompt_roots and interval:
            expected_root = Fraction(int(prompt_roots.group(1)), 8)
            try:
                shown_root = Fraction(interval.group(1))
            except (ValueError, ZeroDivisionError):
                shown_root = None
            if shown_root == expected_root:
                return DiagnosisResult(
                    error_type=ErrorType.NONE,
                    misconception_id=None,
                    confidence=0.98,
                    rule_id="D_2025_P1_Q1_113_CORRECT_OUTSIDE_INTERVALS",
                    explanation="The outside intervals match the roots of the positive-leading quadratic.",
                )

    if mid is None and qid == "2025_P1_Q1.1.4" and k_values:
        expected_exponents = set()
        for kval in k_roots:
            if kval > 0:
                exponent_value = round(math.log2(float(kval)))
                if Fraction(2) ** exponent_value == kval:
                    expected_exponents.add(exponent_value)
        reported_exponents = {int(value) for value in re.findall(r"(?:gives|so|thus|therefore|substitute back:?)[^\n]*?x\s*=\s*(-?\d+)", raw)}
        if expected_exponents and expected_exponents.issubset(reported_exponents):
            return DiagnosisResult(
                error_type=ErrorType.NONE,
                misconception_id=None,
                confidence=0.98,
                rule_id="D_2025_P1_Q1_114_VALID_BACK_SUBSTITUTION",
                explanation="Each positive k-value has been converted back to its exponent x.",
            )

    if mid is None and qid == "2025_P1_Q1.1.5":
        c_match = re.search(r"sqrt\s*\(\s*1\s*/\s*sqrt\s*\(\s*x\s*\)\s*\+\s*(\d+)\s*\)", str(prompt), re.I)
        if c_match:
            c = int(c_match.group(1))
            disc = 1 + 4*c
            square = math.isqrt(disc)
            if square*square == disc and (1+square) % 2 == 0:
                kval = (1+square)//2
                expected_answer = f"x=1/{kval*kval}"
                if re.search(rf"k\s*=\s*{kval}\b", raw) and re.search(r"reject[^\n]*-\d+|reject\s+k=-\d+", raw) and re.sub(r"\s+", "", expected_answer) in re.sub(r"\s+", "", raw):
                    return DiagnosisResult(
                        error_type=ErrorType.NONE,
                        misconception_id=None,
                        confidence=0.98,
                        rule_id="D_2025_P1_Q1_115_VALID_SURD_SELECTION",
                        explanation="The positive substitution is selected and converted back to x correctly.",
                    )

    if mid is None:
        return None
    return DiagnosisResult(
        error_type=ErrorType.PROCEDURAL,
        misconception_id=mid,
        confidence=0.9,
        rule_id=f"D_{mid}",
        explanation=explanation,
    )


def _diagnose_2025_p1_q2_work(question_id, learner_lines, prompt=""):
    """Recognise only explicit 2025 P1 Q2 working supported by DBE v9.

    The returned diagnosis describes the observed mathematical step. It does
    not assert why the learner made that step; possible causes are separate,
    unestablished hypotheses in the diagnostic evidence bridge.
    """
    if not question_id or not learner_lines:
        return None
    question_match = re.search(
        r"2025_P1_Q2\.(1\.1|1\.2|1\.3|2\.1|2\.2)(?:_|$)",
        str(question_id),
    )
    if not question_match:
        return None
    subquestion = "2." + question_match.group(1)
    lines = [str(line).strip() for line in learner_lines if str(line).strip()]
    if len(lines) < 2:
        return None
    raw = "\n".join(lines).lower().replace("−", "-").replace("–", "-")
    compact = re.sub(r"\s+", "", raw)
    mid = None
    explanation = ""

    if subquestion == "2.1.1":
        # The DBE describes candidates treating this stated GP as an AP.
        # Require an explicit adjacent-difference equation, not a wrong t alone.
        has_difference_language = bool(re.search(
            r"\b(?:common\s+)?differences?\b|\bd\b", raw
        ))
        has_equal_differences = bool(re.search(
            r"(?:t\s*_?\s*2\s*-\s*t\s*_?\s*1|second\s+term\s*-\s*first\s+term)"
            r".{0,50}=(?:.{0,50})(?:t\s*_?\s*3\s*-\s*t\s*_?\s*2|third\s+term\s*-\s*second\s+term)",
            raw,
        ))
        has_linearized_difference_equation = (
            "t-2-(t+10)" in compact and "(t+4)-(t-2)" in compact
        ) or ("-12" in compact and "=6" in compact and has_difference_language)
        if has_difference_language and (
            has_equal_differences or has_linearized_difference_equation
        ):
            mid = "M_SEQ_TYPE_CONFUSION"
            explanation = (
                "Your written step equates adjacent differences. The prompt gives a geometric series, "
                "so compare consecutive ratios instead."
            )

    elif subquestion == "2.1.2":
        term_match=re.search(r"\bt\s*_?\s*(\d+)\b",str(prompt),re.I)
        term_index=int(term_match.group(1)) if term_match else 25
        expected_power=term_index-1
        wrong_power=bool(
            re.search(rf"r\s*\^\s*{term_index}\b",raw)
            or re.search(rf"\(\s*-?\s*\d+\s*/\s*\d+\s*\)\s*\^\s*{term_index}\b",raw)
        )
        if wrong_power and expected_power!=term_index:
            mid="M_2025_P1_Q2_1_2_OFF_BY_ONE_EXPONENT"
            explanation=f"The GP term formula uses n-1, so T_{term_index} has exponent {expected_power}, not {term_index}."

    elif subquestion == "2.1.3":
        # Accept both the symbolic formula and its numeric substitution (for
        # example, S_n=8(1-(-1/2)^n)/(1-(-1/2))). Require an S_n label, an
        # n-dependent power, and a quotient so an unrelated power is not
        # enough evidence. A displayed limit to infinity means the finite
        # formula is being used as an intermediate expression, not as the
        # infinite sum formula.
        formula_lines = []
        for line in raw.splitlines():
            line = line.replace("ₙ", "n").replace("ⁿ", "^n")
            line = re.sub(r"s\s*_\s*\{\s*n\s*\}", "s_n", line)
            formula_lines.append(line)
        finite_sum_formula = any(
            re.search(r"\bs\s*_?\s*n\s*=", line)
            and re.search(r"(?:\^|\*\*)\s*[\{(]?\s*n\s*[\})]?", line)
            and (
                "/" in line
                or "÷" in line
                or re.search(r"\\(?:d?frac|tfrac)\b", line)
            )
            for line in formula_lines
        )
        limit_text = (
            raw.replace("\\rightarrow", "->")
            .replace("\\to", "->")
            .replace("\\infty", "infinity")
            .replace("→", "->")
            .replace("∞", "infinity")
        )
        limit_to_infinity = bool(re.search(
            r"(?:\blim\b.{0,80}n\s*(?:->|to)\s*infinity"
            r"|n\s*(?:->|tends?\s+to)\s*infinity"
            r"|as\s+n\s+(?:goes|tends)\s+to\s+infinity"
            r"|limit\s+as\s+n\s+(?:approaches|tends\s+to)\s+infinity)",
            limit_text,
        ))
        ratio_matches = re.findall(
            r"\br\s*=\s*(-?\d+(?:\.\d+)?(?:\s*/\s*\d+(?:\.\d+)?)?)", raw
        )
        invalid_ratio = False
        if ratio_matches:
            try:
                token = ratio_matches[-1].replace(" ", "")
                if "/" in token:
                    numerator, denominator = token.split("/", 1)
                    ratio = float(numerator) / float(denominator)
                else:
                    ratio = float(token)
                invalid_ratio = abs(ratio) >= 1
            except (ValueError, ZeroDivisionError):
                invalid_ratio = False
        infinite_context = bool(re.search(r"s\s*_?\s*(?:infinity|inf|∞)|sum\s+to\s+infinity", raw))
        if (finite_sum_formula and not limit_to_infinity) or (invalid_ratio and infinite_context):
            mid = "M_SEQ_INFINITY"
            explanation = (
                "The written work uses a finite-sum expression or a ratio outside the convergence range "
                "for an infinite geometric sum. Check |r| < 1 before using S∞ = a/(1-r)."
            )

    elif subquestion == "2.2.1":
        term_rule = re.search(r"\(\s*(-?\d+)\s*p\s*([+-]\s*\d+)\s*\)", str(prompt), re.I)
        common_difference = abs(int(term_rule.group(1))) if term_rule else 4
        has_common_difference = bool(re.search(
            rf"\bd\s*=\s*{common_difference}\b|common\s+difference\s*(?:is|=)\s*{common_difference}\b",
            raw,
        ))
        compares_requested_terms = bool(re.search(
            r"t\s*_?\s*14\s*-\s*t\s*_?\s*6|t\s*_?\s*6\s*-\s*t\s*_?\s*14",
            raw,
        ))
        concludes_common_difference = bool(re.search(
            rf"(?:answer|difference)\s*(?:is|=|:)?\s*{common_difference}\b|therefore\s*{common_difference}\b", raw
        ))
        if has_common_difference and concludes_common_difference and not compares_requested_terms:
            mid = "M_SEQ_ARITH_FORMULA"
            explanation = (
                f"Your working reports the common difference {common_difference}, but the question asks for the difference between the two specified terms. "
                "Evaluate both terms and subtract."
            )

    elif subquestion == "2.2.2":
        # Read the active upper index, not the historical 117. Both the
        # examination transcription and the variant's sigma notation are valid.
        upper = re.search(r"(?:sum|[Σ∑])\s*_?\s*\(p\s*=\s*k\)\s*\^\s*\(?(\d+)\)?|"
                          r"sum\s+from\s+p\s*=\s*k\s+to\s+(\d+)", str(prompt), re.I)
        # Legacy callers supply the exact historical question ID but omit
        # its prompt. Preserve that protected fixture; do not guess the
        # upper bound from any unknown nonempty prompt or variant ID.
        historical_without_prompt = (str(question_id) == "2025_P1_Q2.2.2"
                                     and not str(prompt or "").strip())
        if upper or historical_without_prompt:
            u = int(upper.group(1) or upper.group(2)) if upper else 117
            states_term_count = bool(re.search(
                rf"(?:\bn\b|number\s+of\s+terms|terms)\s*=\s*{u}\s*-\s*k\b", raw
            ))
            includes_endpoint = bool(re.search(rf"{u}\s*-\s*k\s*\+\s*1|{u+1}\s*-\s*k", compact))
            if states_term_count and not includes_endpoint:
                mid = "M_SEQ_SIGMA_COUNT"
                explanation = (
                    f"Your term count leaves out one endpoint. From p=k through p={u} inclusive, "
                    f"the number of terms is {u}-k+1 = {u+1}-k."
                )

    if not mid:
        return None
    return DiagnosisResult(
        error_type=ErrorType.CONCEPTUAL if mid == "M_SEQ_TYPE_CONFUSION" else ErrorType.PROCEDURAL,
        misconception_id=mid,
        confidence=0.88,
        rule_id=f"D_2025_P1_Q2_{mid}",
        explanation=explanation,
    )


def _has_visible_intermediate_work(learner_response, learner_lines=None, prompt=""):
    """Require a mathematical derivation before inferring a calculation cause.

    A wrong final value, repeated root, or bare parity assertion is not by
    itself evidence of the process that produced it. A response may place
    multiple steps on separate lines or separate them with semicolons/arrows.
    At least one non-final fragment must show an equation using a binary
    operation.
    """
    supplied = [str(line).strip() for line in (learner_lines or []) if str(line).strip()]
    text = "\n".join(supplied) if supplied else str(learner_response or "")
    fragments = [part.strip() for part in re.split(r"\n|;|->|=>|→|⇒", text) if part.strip()]
    prompt_compact = re.sub(r"\s+", "", _norm(str(prompt or "")))
    if len(fragments) < 2:
        return False
    for fragment in fragments[:-1]:
        fragment_compact = re.sub(r"\s+", "", _norm(fragment))
        if fragment_compact and fragment_compact in prompt_compact:
            continue
        has_relation = bool(re.search(r"(?<![<>])=(?!=)|(?:->|=>|→|⇒)", fragment))
        has_binary_operation = bool(re.search(
            r"(?:[a-z0-9)]\s*[+*/^]\s*[a-z0-9(]|[a-z0-9)]\s*-\s*[a-z0-9(])",
            fragment,
            re.IGNORECASE,
        ))
        if has_relation and has_binary_operation:
            return True
    return False


def _requires_working_for_diagnosis(misconception_id):
    """Broad cause labels require visible working; observable answer forms do not."""
    mid = str(misconception_id or "").upper()
    return (
        mid in {
            "M_CALCULATION_ERROR",
            "M_SURD_CALCULATION_ERROR",
            "M_INCOMPLETE_ROOTS",
            "M_LOST_ROOT_BY_DIVISION",
            "M_SURD_NOT_SQUARED",
            "M_ALG_SIGN_FLIP_FACTOR",
            "M_INVERSE_WRONG_BASE",
        }
        or mid.startswith("M_PROOF_")
    )


def _has_explicit_factor_sign_flip(learner_response, learner_lines=None):
    """Require the factor equation and the incorrectly signed root together."""
    text = _norm("\n".join(str(line) for line in (learner_lines or [])) or str(learner_response or ""))
    factor_pattern = re.compile(r"x\s*([+-])\s*(\d+(?:\.\d+)?)\s*=\s*0")
    assignment_pattern = re.compile(r"x\s*=\s*([+-]?\d+(?:\.\d+)?)")
    for factor in factor_pattern.finditer(text):
        magnitude = float(factor.group(2))
        wrong_root = magnitude if factor.group(1) == "+" else -magnitude
        for assignment in assignment_pattern.finditer(text, factor.end()):
            try:
                if float(assignment.group(1)) == wrong_root:
                    return True
            except ValueError:
                continue
    return False


def _has_explicit_factorisation(learner_response, learner_lines=None):
    text = "\n".join(str(line) for line in (learner_lines or [])) or str(learner_response or "")
    return bool(re.search(
        r"\(\s*x\s*[+-]\s*[^)]+\)\s*\(\s*x\s*[+-]\s*[^)]+\)",
        text,
        re.IGNORECASE,
    ))


def _diagnose_finance_p1_q7_1_work(question_id, learner_lines, prompt="", *, skill_id=None):
    """Recognise evidenced compounding errors, including other annual growth questions.

    Historical Q7.1 contracts retain their rule IDs. For other examination
    years the annual-growth context must be present in the actual prompt,
    never inferred merely from a wrong numerical answer.
    """
    match = re.fullmatch(r"(2024|2025)_P1_Q7\.1", str(question_id or ""))
    lines = [str(line).strip() for line in (learner_lines or []) if str(line).strip()]
    annual_cost_context = bool(
        skill_id == "finance.compound"
        and re.search(r"costs?\s+R\s*[\d][\d ,.]*\s+now", str(prompt), re.I)
        and re.search(r"increase\s+by\s*\d+(?:[.,]\d+)?\s*%", str(prompt), re.I)
        and re.search(r"in\s+\d+\s+years?", str(prompt), re.I)
        and re.search(r"per\s+annum|per\s+year|annually", str(prompt), re.I)
        and not re.search(r"monthly|quarterly|daily|semi-annually", str(prompt), re.I)
    )
    if (not match and not annual_cost_context) or len(lines) < 2:
        return None
    year = int(match.group(1)) if match else None
    raw = "\n".join(lines).lower().replace("−", "-").replace("×", "*")
    compact = re.sub(r"\s+", "", raw)
    mid = None
    explanation = ""

    if year == 2024 and "quarterly" in str(prompt).lower():
        duration = re.search(
            r"(\d+)\s*(?:st|nd|rd|th|[\"'])?\s*birthday",
            str(prompt), re.I,
        )
        if not duration:
            duration = re.search(r"(\d+)\s*years?", str(prompt), re.I)
        if duration:
            years = int(duration.group(1))
            stated_rate = re.search(r"(\d+(?:[.,]\d+)?)\s*%", str(prompt))
            rate_pattern = (
                re.escape(stated_rate.group(1).replace(",", "."))
                .replace(r"\.", r"[.,]")
                if stated_rate else r"\d+(?:[.,]\d+)?"
            )
            wrong_annual_rate = bool(re.search(
                rf"{rate_pattern}/100\b", compact
            ))
            quarterly_rate = bool(re.search(
                rf"{rate_pattern}/400\b", compact
            ))
            annual_exponent = bool(re.search(
                rf"\^\s*\(?\s*{years}\s*\)?(?:\b|$)", compact
            ))
            states_annual_periods = bool(re.search(
                rf"\bn\s*=\s*{years}\b(?!\s*(?:[x×*]\s*\d+|=\s*\d+))",
                raw,
                re.IGNORECASE,
            ))
            has_growth_formula = bool(re.search(
                r"(?:a|fv)\s*=\s*\d+(?:[.,]\d+)?\s*\(", compact
            ))
            quarterly_setup_present = bool(re.search(r"(?:\ba\s*=|\bi\s*=|\^)", raw))
            if quarterly_setup_present and (
                (wrong_annual_rate and has_growth_formula)
                or (quarterly_rate and annual_exponent)
                or states_annual_periods
            ):
                mid = "M_FIN_COMPOUND_FREQUENCY"
                explanation = (
                    f"The account compounds quarterly, so use four periods per year: "
                    f"i = annual rate / 4 and n = {years} × 4."
                )

    elif year == 2025 or annual_cost_context:
        simple_formula = bool(re.search(
            r"(?:a|fv)\s*=\s*(?:p\s*)?\(?\s*1\s*\+\s*i\s*\*?\s*(?:n|\d+)\s*\)?"
            r"|(?:a|fv)\s*=\s*\d+(?:\.\d+)?\s*\(\s*1\s*\+\s*0?\.\d+\s*\*\s*\d+",
            compact,
        ))
        if simple_formula:
            mid = "M_FIN_SIMPLE_VS_COMPOUND"
            explanation = (
                "The question describes compound growth. Apply the growth factor once per year: "
                "A = P(1 + r)^n, not P(1 + rn)."
            )
        else:
            principal_match = re.search(
                r"costs?\s+R\s*([\d][\d ,]*(?:[.,]\d+)?)\s+now",
                str(prompt), re.I,
            )
            rate_match = re.search(
                r"increase\s+by\s*(\d+(?:[.,]\d+)?)\s*%",
                str(prompt), re.I,
            )
            years_match = re.search(r"in\s+(\d+)\s+years?", str(prompt), re.I)
            if principal_match and rate_match and years_match:
                principal_text = re.sub(r"[ ,]", "", principal_match.group(1))
                rate_text = rate_match.group(1).replace(",", ".")
                principal = None
                rate = None
                years = None
                try:
                    principal = float(principal_text)
                    rate = float(rate_text)
                    years = int(years_match.group(1))
                    future_amount = round(principal * (1 + rate / 100) ** years, 2)
                except (TypeError, ValueError, OverflowError):
                    future_amount = None
                assignments = {}
                for variable, token in re.findall(
                    r"\b([ap])\s*=\s*(?:r\s*)?([\d][\d ,]*(?:[.,]\d+)?)",
                    raw, re.I,
                ):
                    normalized = re.sub(r"[ ,]", "", token)
                    if "." not in normalized and normalized.count(",") == 1:
                        normalized = normalized.replace(",", ".")
                    else:
                        normalized = normalized.replace(",", "")
                    try:
                        assignments[variable.lower()] = float(normalized)
                    except ValueError:
                        continue
                decimal_rate = (
                    format(rate / 100, ".10f").rstrip("0").rstrip(".")
                    if rate is not None else ""
                )
                decimal_rate_pattern = re.escape(decimal_rate).replace(r"\.", r"[.,]")
                reversed_growth_formula = bool(
                    decimal_rate_pattern
                    and re.search(
                        rf"\bp\s*=\s*a\s*\(\s*1\s*\+\s*{decimal_rate_pattern}\s*\)\s*\^\s*{years}\b",
                        raw,
                    )
                    and abs(assignments.get("a", float("nan")) - principal) < 0.005
                )
                if reversed_growth_formula or (
                    future_amount is not None
                    and len(lines) >= 2
                    and abs(assignments.get("a", float("nan")) - principal) < 0.005
                    and abs(assignments.get("p", float("nan")) - future_amount) < 0.005
                ):
                    mid = "M_FIN_AMOUNT_ROLE_SWAP"
                    explanation = (
                        "P is the amount today and A is the accumulated amount in the future. "
                        "Keep those roles fixed in A = P(1 + r)^n."
                    )

    if not mid:
        return None
    return DiagnosisResult(
        error_type=ErrorType.PROCEDURAL,
        misconception_id=mid,
        confidence=0.9,
        rule_id=f"D_{year}_P1_Q7_1_{mid}" if match else f"D_CONTEXT_FINANCE_{mid}",
        explanation=explanation,
    )


def _diagnose_inverse_visible_work(question_id, learner_lines, prompt="", *, expected_answer="", learner_response=""):
    """Shared explicit inverse evidence; no marking, fallback model or persistence."""
    nr = _norm(learner_response)
    if (
        str(question_id or "") == "2025_P1_Q4.3"
        and len([line for line in (learner_lines or []) if str(line).strip()]) >= 2
        and _fn_inverse_wrong_base(nr, expected_answer, prompt)
    ):
        return DiagnosisResult(
            error_type=ErrorType.PROCEDURAL,
            misconception_id="M_INVERSE_WRONG_BASE",
            confidence=0.85,
            rule_id="D_2025_P1_Q4_3_VISIBLE_WRONG_EXPONENT",
            explanation="The written inverse has the wrong exponent sign after the variables were swapped.",
        )
    if str(question_id or "") == "2025_P1_Q4.5":
        graph_lines = [str(line).strip() for line in (learner_lines or []) if str(line).strip()]
        graph_work = "\n".join(graph_lines).lower()
        wrong_direction = bool(re.search(r"increas|rises? (?:to|from) the right|curve goes up", graph_work))
        shape_evidence = bool(re.search(r"\(\s*0\s*[;,]\s*1\s*\)|y\s*[- ]?intercept", graph_work))
        if len(graph_lines) >= 2 and wrong_direction and shape_evidence:
            return DiagnosisResult(
                error_type=ErrorType.PROCEDURAL,
                misconception_id="M_2025_P1_Q4_5_GRAPH_SHAPE",
                confidence=0.88,
                rule_id="D_2025_P1_Q4_5_VISIBLE_WRONG_EXPONENTIAL_SHAPE",
                explanation="The points are consistent with the inverse, but a base between 0 and 1 gives a decreasing exponential curve.",
            )
    return None


def diagnose(skill_id: str, learner_response: str, expected_answer: str,
             prompt: str = "", *, question_id=None, learner_lines=None,
             accepted_as_full: bool = False) -> DiagnosisResult:
    nr = _norm(learner_response)

    # A circular proof can state the correct table value while its working
    # still shows the DBE-documented method error. Check this one explicit
    # working pattern before the final-answer match short-circuit.
    q11_method_diagnosis = _diagnose_2025_p1_q11_work(
        question_id, learner_lines, prompt=prompt
    )
    if q11_method_diagnosis is not None and q11_method_diagnosis.misconception_id is not None:
        return q11_method_diagnosis

    # If the official step marker has already established a full-credit
    # method, don't let a text-pattern rule reinterpret an equivalent method
    # as a misconception. The one explicit 2025 Q11 circular-proof rule above
    # remains available because it describes a demonstrated method error even
    # when a coincidental final value matches.
    if accepted_as_full:
        return DiagnosisResult(
            error_type=ErrorType.NONE,
            misconception_id=None,
            confidence=1.0,
            rule_id="D_FULL_MEMO_MARK",
            explanation="The submitted working earns full marks under the question-specific memorandum rubric.",
        )

    if _is_correct(learner_response, expected_answer):
        return DiagnosisResult(
            error_type=ErrorType.NONE,
            misconception_id=None,
            confidence=1.0,
            rule_id="D_CORRECT",
            explanation="Response matches expected answer after normalisation.",
        )

    from .statistical_work_evidence import diagnose_regression_swap
    regression_diagnosis = diagnose_regression_swap(skill_id, prompt, expected_answer, learner_lines)
    if regression_diagnosis is not None:
        return regression_diagnosis

    question_diagnosis = _diagnose_2025_p1_q1_work(
        question_id, learner_lines, prompt=prompt
    )
    if question_diagnosis is not None:
        return question_diagnosis

    question_diagnosis = _diagnose_2025_p1_q3_work(
        question_id, learner_lines, prompt=prompt
    )
    if question_diagnosis is not None:
        return question_diagnosis

    question_diagnosis = _diagnose_2025_p1_q4_work(
        question_id, learner_lines, prompt=prompt
    )
    if question_diagnosis is not None:
        return question_diagnosis

    question_diagnosis = _diagnose_2025_p1_q5_work(
        question_id, learner_lines, prompt=prompt
    )
    if question_diagnosis is not None:
        return question_diagnosis

    question_diagnosis = _diagnose_2025_p1_q6_work(
        question_id, learner_lines, prompt=prompt
    )
    if question_diagnosis is not None:
        return question_diagnosis

    question_diagnosis = _diagnose_2025_p1_q7_finance_work(
        question_id, learner_lines, prompt=prompt
    )
    if question_diagnosis is not None:
        return question_diagnosis

    question_diagnosis = _diagnose_2025_p1_q8_work(
        question_id, learner_lines, prompt=prompt
    )
    if question_diagnosis is not None:
        return question_diagnosis

    question_diagnosis = _diagnose_2025_p1_q9_work(
        question_id, learner_lines, prompt=prompt
    )
    if question_diagnosis is not None:
        return question_diagnosis

    question_diagnosis = _diagnose_2025_p1_q11_work(
        question_id, learner_lines, prompt=prompt
    )
    if question_diagnosis is not None:
        return question_diagnosis

    question_diagnosis = _diagnose_2025_p1_q10_work(
        question_id, learner_lines, prompt=prompt
    )
    if question_diagnosis is not None:
        return question_diagnosis

    question_diagnosis = _diagnose_2024_p1_q1_work(
        question_id, learner_lines, prompt=prompt
    )
    if question_diagnosis is not None:
        return question_diagnosis

    question_diagnosis = _diagnose_2024_p1_q2_work(
        question_id, learner_lines, prompt=prompt
    )
    if question_diagnosis is not None:
        return question_diagnosis

    question_diagnosis = _diagnose_2024_p1_q3_work(
        question_id, learner_lines, prompt=prompt
    )
    if question_diagnosis is not None:
        return question_diagnosis

    question_diagnosis = _diagnose_2024_p1_q4_work(
        question_id, learner_lines, prompt=prompt
    )
    if question_diagnosis is not None:
        return question_diagnosis

    question_diagnosis = _diagnose_2024_p1_q5_work(
        question_id, learner_lines, prompt=prompt
    )
    if question_diagnosis is not None:
        return question_diagnosis

    question_diagnosis = _diagnose_2024_p1_q6_work(
        question_id, learner_lines, prompt=prompt
    )
    if question_diagnosis is not None:
        return question_diagnosis

    question_diagnosis = _diagnose_2024_p1_q8_work(
        question_id, learner_lines, prompt=prompt
    )
    if question_diagnosis is not None:
        return question_diagnosis

    question_diagnosis = _diagnose_2024_p1_q9_work(
        question_id, learner_lines, prompt=prompt
    )
    if question_diagnosis is not None:
        return question_diagnosis

    question_diagnosis = _diagnose_2024_p1_q10_q11_work(
        question_id, learner_lines, prompt=prompt
    )
    if question_diagnosis is not None:
        return question_diagnosis
    if str(question_id or "") == "2024_P1_Q5.1":
        return DiagnosisResult(
            error_type=ErrorType.UNKNOWN,
            misconception_id=None,
            confidence=0.3,
            rule_id="D_2024_P1_Q5_1_NO_EXPLICIT_POLE_ERROR",
            explanation="Only an explicit sign error in matching the excluded x-value to x=-p supports that diagnosis.",
        )

    question_diagnosis = _diagnose_2024_p1_q7_work(
        question_id, learner_lines, prompt=prompt
    )
    if question_diagnosis is not None:
        return question_diagnosis
    if str(question_id or "") == "2024_P1_Q7.2":
        return DiagnosisResult(
            error_type=ErrorType.UNKNOWN,
            misconception_id=None,
            confidence=0.3,
            rule_id="D_2024_P1_Q7_2_NO_EXPLICIT_SUPPORTED_PATTERN",
            explanation="The answer or visible work does not establish the specific straight-line versus compound-depreciation error.",
        )

    # The generic quadratic trigger treats any mention of 2a as an error.
    # For the 2024 Q2.2.2 alternatives, 2a=2 followed by a=1 is correct; honor
    # a mathematically correct final general term before consulting that broad
    # trigger. Marking still evaluates the intermediate steps separately.
    if str(question_id or "") == "2024_P1_Q2.2.2":
        q2_lines = [str(line).strip() for line in (learner_lines or []) if str(line).strip()]
        if q2_lines:
            from .math_grader import grade as _grade_q2_final
            if _grade_q2_final(q2_lines[-1], expected_answer).kind.value == "match":
                return DiagnosisResult(
                    error_type=ErrorType.NONE,
                    misconception_id=None,
                    confidence=0.95,
                    rule_id="D_2024_P1_Q2_2_2_CORRECT_GENERAL_TERM",
                    explanation="The final general term is equivalent to the expected formula.",
                )

    q2025 = re.search(
        r"2025_P1_Q2\.(1\.1|1\.2|1\.3|2\.1|2\.2)(?:_|$)",
        str(question_id or ""),
    )
    if q2025:
        working_lines = [
            str(line).strip() for line in (learner_lines or []) if str(line).strip()
        ]
        question_diagnosis = _diagnose_2025_p1_q2_work(
            question_id, working_lines, prompt=prompt
        )
        if question_diagnosis is not None:
            return question_diagnosis
        return DiagnosisResult(
            error_type=ErrorType.UNKNOWN,
            misconception_id=None,
            confidence=0.3,
            rule_id=(
                "D_2025_P1_Q2_INSUFFICIENT_WORKING"
                if len(working_lines) < 2
                else "D_2025_P1_Q2_NO_SUPPORTED_PATTERN"
            ),
            explanation=(
                "The incorrect answer does not show enough working to identify a misconception."
                if len(working_lines) < 2 else
                "The written steps do not establish one of the currently supported 2025 P1 Q2 error patterns."
            ),
        )

    finance_question_diagnosis = _diagnose_finance_p1_q7_1_work(
        question_id, learner_lines, prompt=prompt, skill_id=skill_id
    )
    if finance_question_diagnosis is not None:
        return finance_question_diagnosis
    if re.fullmatch(r"(?:2024|2025)_P1_Q7\.1", str(question_id or "")):
        working_lines = [
            str(line).strip() for line in (learner_lines or []) if str(line).strip()
        ]
        return DiagnosisResult(
            error_type=ErrorType.UNKNOWN,
            misconception_id=None,
            confidence=0.3,
            rule_id=(
                "D_FIN_P1_Q7_1_INSUFFICIENT_WORKING"
                if len(working_lines) < 2
                else "D_FIN_P1_Q7_1_NO_SUPPORTED_PATTERN"
            ),
            explanation=(
                "The incorrect response does not show enough working to identify a finance misconception."
                if len(working_lines) < 2 else
                "The written steps do not establish either documented Q7.1 finance error pattern."
            ),
        )

    question_diagnosis = _diagnose_2024_p1_q12_work(
        question_id, learner_response, learner_lines, prompt=prompt
    )
    if question_diagnosis is not None:
        return question_diagnosis

    question_diagnosis = _diagnose_2025_p1_q8_2_1_work(
        question_id, expected_answer, learner_response, learner_lines
    )
    if question_diagnosis is not None:
        return question_diagnosis

    # In Q4.3 the correct inverse derivation necessarily contains an
    # intermediate logarithm. Give a visible wrong exponent-sign step priority
    # over the generic "always log" trigger, which would otherwise misread that
    # correct intermediate step as the learner's final method.
    if str(question_id or "") == "2025_P1_Q4.3":
        q4_lines = [str(line).strip() for line in (learner_lines or []) if str(line).strip()]
        from .math_grader import grade as _grade_q4_final
        if q4_lines and _grade_q4_final(q4_lines[-1], expected_answer).kind.value == "match":
            return DiagnosisResult(
                error_type=ErrorType.NONE,
                misconception_id=None,
                confidence=0.95,
                rule_id="D_2025_P1_Q4_3_EQUIVALENT_FINAL_FORM",
                explanation="The final inverse is mathematically equivalent to the expected exponential form.",
            )
    if str(question_id or "") == "2025_P1_Q4.3":
        supported = _diagnose_inverse_visible_work(question_id, learner_lines, prompt,
                                                   expected_answer=expected_answer, learner_response=learner_response)
        if supported is not None:
            return supported
    if str(question_id or "") == "2025_P1_Q4.3":
        lines = [str(line).strip() for line in (learner_lines or []) if str(line).strip()]
        if (
            any(re.search(r"\bx\s*=\s*log", line, re.I) for line in lines)
            and not any("^" in line for line in lines)
        ):
            return DiagnosisResult(
                error_type=ErrorType.UNKNOWN,
                misconception_id=None,
                confidence=0.3,
                rule_id="D_2025_P1_Q4_3_INCOMPLETE_CONVERSION",
                explanation="The swap is shown, but the exponential conversion is not yet complete. Continue the working before assigning a cause.",
            )

    if str(question_id or "") == "2025_P1_Q4.5":
        supported = _diagnose_inverse_visible_work(question_id, learner_lines, prompt,
                                                   expected_answer=expected_answer, learner_response=learner_response)
        if supported is not None:
            return supported
        return DiagnosisResult(
            error_type=ErrorType.UNKNOWN,
            misconception_id=None,
            confidence=0.3,
            rule_id="D_2025_P1_Q4_5_SHAPE_NOT_ESTABLISHED",
            explanation="The written response does not establish whether the inverse graph's exponential shape is correct.",
        )

    if _has_explicit_factor_sign_flip(learner_response, learner_lines):
        return DiagnosisResult(
            error_type=ErrorType.PROCEDURAL,
            misconception_id="M_SIGN_ERROR_READING_ROOT",
            confidence=0.9,
            rule_id="D_EXPLICIT_FACTOR_ROOT_SIGN",
            explanation=(
                "Your working shows a factor equation and then keeps its sign: "
                "for example, x + a = 0 gives x = -a."
            ),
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

    insufficient_working_match = False
    has_working = _has_visible_intermediate_work(learner_response, learner_lines, prompt)
    for mid, etype, expl, pred in RULES.get(skill_id, []):
        try:
            fired = pred(nr, expected_answer, prompt)
        except TypeError:
            # Backwards-compatible: predicate only takes two arguments
            fired = pred(nr, expected_answer)
        if fired:
            if (mid == "M_SIGN_ERROR_FACTORISATION"
                    and not _has_explicit_factorisation(learner_response, learner_lines)):
                insufficient_working_match = True
                continue
            if (mid == "M_SIGN_ERROR_READING_ROOT"
                    and not _has_explicit_factor_sign_flip(learner_response, learner_lines)):
                insufficient_working_match = True
                continue
            if (mid == "M_ALG_SIGN_FLIP_FACTOR"
                    and not _has_explicit_factor_sign_flip(learner_response, learner_lines)):
                insufficient_working_match = True
                continue
            if _requires_working_for_diagnosis(mid) and not has_working:
                insufficient_working_match = True
                continue
            return DiagnosisResult(
                error_type=etype,
                misconception_id=mid,
                confidence=0.85,
                rule_id=f"D_{mid}",
                explanation=expl,
            )

    # Layer 2 — trigger-based fallback (N08 v2)
    from .misconception_evidence import CONTEXT_REQUIRED, has_contextual_evidence
    topic_hint = _topic_from_skill(skill_id)
    for rule in _load_trigger_library():
        if topic_hint and rule["topic"] not in (topic_hint, "GEN"):
            continue
        # Legacy regexes for these IDs are only topic hints. A wrong
        # final answer or matching keyword cannot prove the stated cause.
        if rule["mid"] in CONTEXT_REQUIRED:
            if not has_contextual_evidence(rule["mid"], skill_id, prompt, expected_answer,
                                           learner_response, learner_lines):
                if rule["pattern"].search(nr):
                    insufficient_working_match = True
                continue
        elif not rule["pattern"].search(nr):
            continue
        if rule["pattern"].search(nr) or rule["mid"] in CONTEXT_REQUIRED:
            if rule["mid"] == "M_CALC_FPRIME_ZERO" and str(question_id or "") in {
                "2024_P1_Q8.1.1", "2024_P1_Q8.1.2", "2024_P1_Q8.2", "2024_P1_Q8.3.1"
            }:
                continue
            # In loan-repayment questions, n is the solved remaining number of
            # instalments, not a period count to multiply by 12. The generic
            # frequency trigger was matching any numeric n= expression here.
            if rule["mid"] == "M_FIN_COMPOUND_FREQUENCY" and str(question_id or "") == "2024_P1_Q7.3.2":
                continue
            if (
                rule["mid"] == "M_FIN_LOG_FOR_N"
                and str(question_id or "") == "2024_P1_Q7.3.2"
                and re.search(r"\blog\s*[_({]", nr, re.IGNORECASE)
                and not re.search(r"round(?:ed)?\s+down|\bfloor\b", nr, re.IGNORECASE)
            ):
                continue
            # The legacy unit rule is a positive regex over unit tokens, so it
            # also matched correctly unit-labelled answers. Do not diagnose an
            # omission when the learner explicitly supplied a measurement unit.
            if rule["mid"] == "M_PRES_NO_UNITS" and re.search(
                r"\b(?:mm|cm|km|m|km/h|cm\^2|m\^2|units?(?:\^2)?)\b|\br\s*\d",
                nr,
                re.IGNORECASE,
            ):
                continue
            # This legacy trigger also matches the word "asymptote" itself.
            # An explicit equation for the asymptote is evidence it was stated,
            # not evidence that it was omitted.
            if rule["mid"] == "M_FUNC_ASYMPTOTE_MISSING" and re.search(
                r"(?:asymptote[^\n]{0,30}y\s*=\s*[-+]?\d|y\s*=\s*[-+]?\d[^\n]{0,30}asymptote)",
                nr,
                re.IGNORECASE,
            ):
                continue
            if (rule["mid"] == "M_ALG_SIGN_FLIP_FACTOR"
                    and not _has_explicit_factor_sign_flip(learner_response, learner_lines)):
                insufficient_working_match = True
                continue
            if _requires_working_for_diagnosis(rule["mid"]) and not has_working:
                insufficient_working_match = True
                continue
            return DiagnosisResult(
                error_type=_error_type_for_class(rule["error_class"]),
                misconception_id=rule["mid"],
                confidence=0.65,
                rule_id=f"D_TRIGGER_{rule['mid']}",
                explanation=rule["description"],
            )

    if insufficient_working_match:
        return DiagnosisResult(
            error_type=ErrorType.UNKNOWN,
            misconception_id=None,
            confidence=0.3,
            rule_id="D_INSUFFICIENT_WORKING",
            explanation=(
                "The answer is incorrect, but the written steps do not establish a specific cause. "
                "Please show the method used."
            ),
        )

    # --- LLM FALLBACK ---
    # If we reach here, the deterministic rules failed.
    # If the feature flag is on, ask the LLM.
    from .llm_config import is_forced_off
    if not is_forced_off() and os.getenv("USE_LLM_FALLBACK", "true").lower() == "true":
        try:
            from src.tutor.llm_diagnoser import diagnose_unknown
            suggestion = diagnose_unknown(
                skill_id, learner_response, expected_answer,
                prompt=prompt, learner_lines=learner_lines,
            )
            if suggestion:
                # Even an allowlisted model suggestion with an exact quote
                # is not a validated mathematical detector. It may guide a
                # clarification, never a confirmed diagnosis or mastery.
                return DiagnosisResult(
                    error_type=ErrorType.UNKNOWN,
                    misconception_id=None,
                    confidence=0.3,
                    rule_id="D_LLM_UNVERIFIED",
                    explanation="The working needs clarification before a specific misconception can be confirmed.",
                )
        except Exception:
            pass  # deterministically abstain if the provider fails

    # --- DEFAULT UNKNOWN ---
    return DiagnosisResult(
        error_type=ErrorType.UNKNOWN,
        misconception_id=None,
        confidence=0.3,
        rule_id="D_UNKNOWN",
        explanation="No matching correct or misconception pattern after normalisation.",
    )


def _diagnose_2024_p1_q12_work(question_id, learner_response, learner_lines, prompt=""):
    """Match only the explicit Q12 counting errors recorded in the 2024 DBE row."""
    qid = str(question_id or "")
    if qid not in {"2024_P1_Q12.1", "2024_P1_Q12.2", "2024_P1_Q12.3"}:
        return None
    lines = [str(line).strip() for line in (learner_lines or []) if str(line).strip()]
    visible = "\n".join(lines) if lines else str(learner_response or "")
    compact = re.sub(r"\s+", "", visible.lower())
    compact = compact.replace("×", "*").replace("·", "*").replace("✕", "*")
    compact = re.sub(r"(?<=\d)x(?=\d)", "*", compact)
    if qid.endswith("12.1") and re.search(r"\b\d+!", compact):
        return DiagnosisResult(
            error_type=ErrorType.PROCEDURAL,
            misconception_id="M_2024_P1_Q12_FACTORIAL_FOR_CHOICES",
            confidence=0.9,
            rule_id="D_2024_P1_Q12_1_EXPLICIT_FACTORIAL",
            explanation=(
                "Your working applies factorial notation to the choices for individual code positions. "
                "Count the available choices in each position and multiply those counts."
            ),
        )
    if qid.endswith("12.2"):
        # This is one of the concrete incorrect products quoted in the DBE
        # diagnostic. A wrong final count alone does not satisfy this match.
        documented = (
            re.search(r"26\*10\*19\*5", compact),
            re.search(r"26\*26\*26\*10\*10\*10", compact),
            re.search(r"26\*10\*26\*10", compact),
        )
        variant_pattern = False
        letter_match = re.search(r"code uses\s*(\d+)\s*letters", str(prompt), re.I)
        digit_match = re.search(r"digits\s+0\s+to\s+(\d+)", str(prompt), re.I)
        excluded_match = re.search(r"the letters\s+(.+?)\s+may not be used", str(prompt), re.I)
        if letter_match and digit_match and excluded_match:
            letters = int(letter_match.group(1))
            digits = int(digit_match.group(1)) + 1
            excluded_letters = re.findall(r"\b[A-Z]\b", excluded_match.group(1))
            second_letters = letters - len(excluded_letters) - 1
            odd_digits = digits // 2
            pattern = f"{letters}*{digits}*{second_letters}*{odd_digits}"
            variant_pattern = pattern in compact
        if any(documented) or variant_pattern:
            documented_pattern = any(documented)
            return DiagnosisResult(
                error_type=ErrorType.PROCEDURAL,
                misconception_id="M_2024_P1_Q12_COUNTING_CONSTRAINTS",
                confidence=0.9,
                rule_id=("D_2024_P1_Q12_2_DOCUMENTED_PRODUCT" if documented_pattern else "D_2024_P1_Q12_2_VARIANT_CHOICE_COUNT"),
                explanation=(
                    "This product matches an incorrect Q12.2 response recorded in the 2024 DBE diagnostic. Recount each restricted position."
                    if documented_pattern else
                    "This product does not apply every position restriction. Recount the allowed choices for each slot."
                ),
            )
    if qid.endswith("12.3"):
        denominator_error = re.search(
            r"\((\d+)-(\d+)\)/\1(?:\*100|x100)", compact
        )
        if denominator_error:
            return DiagnosisResult(
                error_type=ErrorType.PROCEDURAL,
                misconception_id="M_2024_P1_Q12_PERCENT_DENOMINATOR",
                confidence=0.85,
                rule_id="D_2024_P1_Q12_3_VISIBLE_PERCENT_BASE",
                explanation=(
                    "Your written formula divides the increase by the new count. "
                    "Percentage increase uses the old count as the base."
                ),
            )
    return None


def _diagnose_2025_p1_q8_2_1_work(question_id, expected_answer, learner_response, learner_lines):
    """Working-dependent educator hypotheses for the 2025 Q8.2.1 power rule."""
    if str(question_id or "") != "2025_P1_Q8.2.1":
        return None
    lines = [str(line).strip() for line in (learner_lines or []) if str(line).strip()]
    if len(lines) < 2:
        return None
    text = " ".join(lines).lower()
    if not any(token in text for token in ("d/dx", "derivative", "g'(x)", "g′(x)")):
        return None
    expected = str(expected_answer or "")
    coefficient = re.search(r"(-?\d+)\s*x\s*\^\s*3", expected, re.I)
    if not coefficient:
        return None
    derivative_coefficient = int(coefficient.group(1))
    if derivative_coefficient % 4:
        return None
    original_coefficient = derivative_coefficient // 4
    compact_lines = [
        re.sub(r"\s+", "", line.lower()).replace("×", "*")
        for line in lines
    ]
    missing_coefficient_step = f"d/dx({original_coefficient}x^4)={original_coefficient}x^3".replace("+-", "-")
    wrong_exponent_step = f"d/dx({original_coefficient}x^4)={derivative_coefficient}x^4".replace("+-", "-")
    if missing_coefficient_step in compact_lines and derivative_coefficient != original_coefficient:
        return DiagnosisResult(
            error_type=ErrorType.PROCEDURAL,
            misconception_id="M_2025_P1_Q8_POWER_COEFFICIENT",
            confidence=0.85,
            rule_id="D_2025_P1_Q8_2_1_OMITTED_EXPONENT_MULTIPLIER",
            explanation=(
                "Your working keeps the original coefficient on the fourth-power term. "
                "The power rule also multiplies that coefficient by 4."
            ),
        )
    if wrong_exponent_step in compact_lines:
        return DiagnosisResult(
            error_type=ErrorType.PROCEDURAL,
            misconception_id="M_2025_P1_Q8_POWER_EXPONENT_NOT_REDUCED",
            confidence=0.85,
            rule_id="D_2025_P1_Q8_2_1_EXPONENT_NOT_REDUCED",
            explanation=(
                "Your written derivative leaves the exponent at 4. "
                "After multiplying by 4, reduce the exponent by one."
            ),
        )
    return None


def reachable_misconception_ids() -> set[str]:
    ids = set()
    for rules in RULES.values():
        for mid, *_ in rules:
            ids.add(mid)
    for rule in _load_trigger_library():
        ids.add(rule["mid"])
    ids.update({
        "M_FIN_AMOUNT_ROLE_SWAP",
        "M_2024_P1_Q2_SIGMA_SHIFT",
        "M_SIGN_ERROR_READING_ROOT",
        "M_2025_P1_Q1_112_STANDARD_FORM_ROUNDING",
        "M_2025_P1_Q1_113_INTERVALS",
        "M_2025_P1_Q1_114_FACTORISATION",
        "M_2025_P1_Q1_114_BACK_SUBSTITUTION",
        "M_2025_P1_Q1_115_SURD_SQUARING",
        "M_2025_P1_Q1_2_WORD_RELATIONS",
        "M_2025_P1_Q2_1_2_OFF_BY_ONE_EXPONENT",
        "M_2025_P1_Q3_1_DIFFERENCE_SIGN",
        "M_2025_P1_Q3_2_WRONG_FIRST_DIFFERENCE_INDEX",
        "M_2025_P1_Q3_3_STOPS_AT_TIME",
        "M_2025_P1_Q3_4_BOTH_ROOTS_NOT_SECOND",
        "M_2025_P1_Q4_1_RECIPROCAL_LOG",
        "M_2025_P1_Q4_2_SWAP_INTERCEPT_COORDINATES",
        "M_2025_P1_Q4_4_WRONG_ASYMPTOTE_VARIABLE",
        "M_2025_P1_Q4_6_REPORTS_X_INTERVAL",
        "M_2025_P1_Q5_1_INCLUDES_ASYMPTOTE",
        "M_2025_P1_Q5_2_EXCLUDES_MAXIMUM",
        "M_2025_P1_Q5_3_1_WRONG_INTERVAL_ENDPOINTS",
        "M_2025_P1_Q5_3_2_AND_FOR_DISJOINT_INTERVALS",
        "M_2025_P1_Q5_4_VERTEX_SIGN",
        "M_2025_P1_Q5_5_USES_PARABOLA_ROOT_FOR_T",
        "M_2025_P1_Q5_6_SECANT_AS_TANGENT_GRADIENT",
        "M_2025_P1_Q6_1_WRONG_INTERCEPT_SIGN",
        "M_2025_P1_Q6_2_ASSUMES_OTHER_X_COORDINATE",
        "M_2025_P1_Q6_3_WRONG_TRANSLATION_DIRECTION",
        "M_2025_P1_Q7_2_WRONG_DEPOSIT_COUNT",
        "M_2025_P1_Q7_2_OMITS_FINAL_QUARTER",
        "M_2025_P1_Q7_2_USES_PRESENT_VALUE",
        "M_2025_P1_Q7_3_1_OMITS_MISSED_MONTHS",
        "M_2025_P1_Q7_3_1_USES_FUTURE_VALUE",
        "M_2025_P1_Q7_3_1_OMITS_MISSED_MONTHS_FROM_TOTAL",
        "M_2025_P1_Q7_3_2_WRONG_BALANCE_PERIODS",
        "M_2025_P1_Q7_3_2_OMITS_FINAL_MONTH_INTEREST",
        "M_2025_P1_Q8_1_MISSING_H_DENOMINATOR",
        "M_2025_P1_Q8_1_CHANGES_LINEAR_TO_QUADRATIC",
        "M_2025_P1_Q8_2_2_INVALID_POWER_REWRITE",
        "M_2025_P1_Q9_1_OMITS_STATIONARY_CONDITION",
        "M_2025_P1_Q9_2_REVERSES_CONCAVITY_INTERVAL",
        "M_2025_P1_Q9_3_INCLUDES_ENDPOINTS",
        "M_2025_P1_Q9_3_USES_UNESTABLISHED_PRODUCT_EQUATION",
        "M_2025_P1_Q9_4_EQUATES_FUNCTION_TO_TANGENT_LINE",
        "M_2025_P1_Q11_1_1_ASSUMES_TARGET_VALUE",
        "M_2025_P1_Q11_1_2_USES_CONDITIONAL_DENOMINATOR",
        "M_2025_P1_Q11_2_REVERSES_CONDITIONAL_WEIGHTS",
        "M_2025_P1_Q11_3_1_DOES_NOT_BLOCK_ADJACENT_RUNNERS",
        "M_2025_P1_Q11_3_2_COUNTS_ONE_GAP_ONLY",
        "M_2025_P1_Q10_1_OMITS_SECOND_SIDE",
        "M_2025_P1_Q10_1_USES_CIRCUMFERENCE_AS_RADIUS",
        "M_2025_P1_Q10_2_SETS_VOLUME_TO_ZERO",
        "M_2025_P1_Q10_2_KEEPS_ZERO_CRITICAL_POINT",
        "M_2024_P1_Q1_111_MISSING_FACTOR_ROOT",
        "M_2024_P1_Q1_112_STANDARD_FORM_SIGN",
        "M_2024_P1_Q1_113_INEQUALITY_AS_EQUATION",
        "M_2024_P1_Q1_114_EXPONENT_LAW_OR_INVALID_ROOT",
        "M_2024_P1_Q1_115_EXTRANEOUS_SURD_ROOT",
        "M_2024_P1_Q1_2_OMIT_COORDINATE",
        "M_2024_P1_Q1_3_TELESCOPING_CONCLUSION",
        "M_2024_P1_Q2_FIRST_DIFFERENCE_INDEX",
        "M_2024_P1_Q12_FACTORIAL_FOR_CHOICES",
        "M_2024_P1_Q12_COUNTING_CONSTRAINTS",
        "M_2024_P1_Q12_PERCENT_DENOMINATOR",
        "M_2024_P1_Q3_RADIUS_INDEX",
        "M_2024_P1_Q3_AREA_RATIO",
        "M_2024_P1_Q3_DIAMETER_RADIUS",
        "M_2024_P1_Q4_NEGATIVE_BASE",
        "M_2024_P1_Q4_RANGE_SHIFT",
        "M_2024_P1_Q4_GRAPH_DIRECTION",
        "M_2024_P1_Q4_REFLECTION_NOT_SWAPPED",
        "M_2024_P1_Q5_POLE_SIGN",
        "M_2024_P1_Q5_CENTRE_ON_SYMMETRY_LINE",
        "M_2024_P1_Q5_Y_INTERCEPT_SIGN",
        "M_2024_P1_Q5_POLE_INCLUDED",
        "M_2024_P1_Q5_TRANSFORM_RANGE_CHANGED",
        "M_2024_P1_Q6_VERTEX_SIGN",
        "M_2024_P1_Q6_SECANT_SLOPE_REVERSAL",
        "M_2024_P1_Q6_VERTICAL_DISTANCE_ORDER",
        "M_2024_P1_Q6_TANGENCY_POINT_NOT_CHECKED",
        "M_2024_P1_Q8_POWER_RULE_TERM",
        "M_2024_P1_Q8_FRACTIONAL_POWER",
        "M_2024_P1_Q8_TANGENT_POINT_VALUE",
        "M_2024_P1_Q8_FIRST_PRINCIPLES_CANCEL",
        "M_2024_P1_Q8_INVERSE_DOMAIN_UNRESTRICTED",
        "M_2024_P1_Q8_INVERSE_DOMAIN_BOTH_BRANCHES",
        "M_2024_P1_Q8_INVERSE_BRANCH_SIGN",
        "M_2024_P1_Q9_MONOTONIC_INTERVAL",
        "M_2024_P1_Q9_FUNCTION_ROOTS_FOR_DERIVATIVE",
        "M_2024_P1_Q9_INFLECTION_Y_AVERAGE",
        "M_2024_P1_Q9_VERTICAL_SHIFT_SIGN",
        "M_2024_P1_Q10_MAX_SPEED_STOP_TIME",
        "M_2024_P1_Q10_MAX_SPEED_AS_DISTANCE",
        "M_2024_P1_Q11_PAIR_ONLY_AS_TRIPLE",
        "M_2024_P1_Q11_OMIT_TRIPLE_FOR_AT_LEAST_TWO",
        "M_2024_P1_Q11_PAIR_ONLY_FOR_INTERSECTION",
        "M_2024_P1_Q7_SIMPLE_VS_COMPOUND",
        "M_2024_P1_Q7_INTEREST_INCLUDES_PRINCIPAL",
        "M_2024_P1_Q7_LUMP_SUM_NOT_SUBTRACTED",
        "M_2025_P1_Q8_POWER_COEFFICIENT",
        "M_2025_P1_Q8_POWER_EXPONENT_NOT_REDUCED",
        "M_2025_P1_Q4_5_GRAPH_SHAPE",
    })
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
    # The learner must have actually supplied an angle solution. "I don't
    # know yet", an arbitrary bare number, or a question is not evidence of
    # omitting a periodic term. A written x=45 is an observable incomplete
    # solution even when there is no preceding derivation.
    if not re.search(r"\b(?:x|theta)\s*=\s*[-+]?\s*\d", nr, re.I):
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

# The loaded 2025 P1 Q4.3 skill is a specific inverse-function skill. Keep the
# existing narrowly observable inverse-exponent rule reachable for that skill
# instead of leaving it only on the generic log buckets.
_inverse_skill = "functions.log.inverse"
_inverse_rules = RULES.setdefault(_inverse_skill, [])
if not any(rule[0] == "M_INVERSE_WRONG_BASE" for rule in _inverse_rules):
    _inverse_rules.append((
        "M_INVERSE_WRONG_BASE", ErrorType.PROCEDURAL,
        "The written inverse has the wrong exponent sign.", _fn_inverse_wrong_base,
    ))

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
