"""
Layered practice-mode grader.

Cascade of matchers. Each returns confidence. Highest wins.
Below threshold → uncertain → caller asks the learner.

Never says "wrong" without confidence.
"""
from __future__ import annotations

import re
from dataclasses import dataclass
from decimal import Decimal, InvalidOperation
from enum import Enum
from fractions import Fraction
from typing import Optional

try:
    import sympy as sp
    _HAS_SYMPY = True
except ImportError:
    _HAS_SYMPY = False


class MatchKind(Enum):
    MATCH = "match"
    NO_MATCH = "no_match"
    UNCERTAIN = "uncertain"


@dataclass
class GradeResult:
    kind: MatchKind
    confidence: float
    matcher: str
    reason: str = ""


# ==================================================================
# NORMALISATION
# ==================================================================

_UNICODE_MAP = [
    ("\u2212", "-"), ("\u2013", "-"), ("\u2014", "-"),
    ("\u00d7", "*"), ("\u00b7", "*"), ("\u22c5", "*"),
    ("\u2264", "<="), ("\u2265", ">="), ("\u2260", "!="),
    ("\u2208", " in "), ("\u2209", " not in "),
    ("\u211d", "R"), ("\u2124", "Z"), ("\u2115", "N"),
    ("\u2220", "angle "), ("\u2221", "angle "),
    ("\u221a", "sqrt"), ("\u221b", "cbrt"),
    ("\u03b8", "theta"), ("\u03c0", "pi"),
    ("\u00b2", "^2"), ("\u00b3", "^3"), ("\u2074", "^4"),
    ("\u2075", "^5"), ("\u2076", "^6"), ("\u2077", "^7"),
    ("\u00b0", "deg"),
    ("\u00b1", "+-"),
    ("\u2192", "->"),
    ("\u21d2", "=>"),
]

_ENGLISH_TO_SYMBOL = [
    (r"\bnot\s+equal\s+to\b", "!="),
    (r"\bis\s+not\s+equal\s+to\b", "!="),
    (r"\bnot\s+in\b", " not in "),
    (r"\bis\s+in\b", " in "),
    (r"\belement\s+of\b", " in "),
    (r"\bin\s+R\b", " in R"),
    (r"\bgreat(?:er)?\s+than\s+or\s+equal\s+to\b", ">="),
    (r"\bless\s+than\s+or\s+equal\s+to\b", "<="),
    (r"\bgreat(?:er)?\s+than\b", ">"),
    (r"\bless\s+than\b", "<"),
    (r"\bequal\s+to\b", "="),
    (r"\bplus\s+or\s+minus\b", "+-"),
    (r"\bsquare\s+root\s+of\b", "sqrt"),
    (r"\bcube\s+root\s+of\b", "cbrt"),
    (r"\bangle\b", "angle"),
    (r"\bdegree[s]?\b", "deg"),
    (r"\btheta\b", "theta"),
    (r"\bpi\b", "pi"),
]


def _normalise(s: str) -> str:
    if s is None:
        return ""
    s = str(s)
    for bad, good in _UNICODE_MAP:
        s = s.replace(bad, good)
    for pattern, repl in _ENGLISH_TO_SYMBOL:
        s = re.sub(pattern, repl, s, flags=re.IGNORECASE)
    # Comma decimal inside a number → dot (SA convention)
    s = re.sub(r"(\d),(\d)", r"\1.\2", s)
    # Insert * for implicit multiplication (2x → 2*x, 5n → 5*n)
    # Only for a single letter not followed by another letter
    s = re.sub(r"(\d)([a-z])(?![a-z])", r"\1*\2", s, flags=re.IGNORECASE)
    # 2(x+1) → 2*(x+1)
    s = re.sub(r"(\d)\(", r"\1*(", s)
    # Collapse whitespace
    s = re.sub(r"\s+", " ", s).strip()
    # Lowercase for comparison stability
    return s.lower()


def _strip_prefix(s: str) -> str:
    """Strip a leading 'x = ' style prefix from a single value."""
    if not s:
        return s
    s = s.strip()
    m = re.match(r"^[a-zA-Z]\s*=\s*(.+)$", s)
    if m:
        return m.group(1).strip()
    return s


def _strip_label(s: str) -> str:
    """Remove 'x = ' or 'mean = ' or 'P(A or B) = ' or 'angle ACB = ' labels."""
    s = s.strip()
    # 'name = value' where name is up to 30 chars of letters/digits/brackets/subscripts
    m = re.match(r"^[a-z_0-9\(\)'∠\s]{1,40}\s*=\s*(.+)$", s)
    if m:
        return m.group(1).strip()
    return s


def _strip_subscripts(s: str) -> str:
    """T_n → T, S_20 → S."""
    return re.sub(r"([a-z])_\{?[a-z0-9]+\}?", r"\1", s)


def _strip_units(s: str) -> str:
    """Remove R prefix, currency symbols, deg suffix."""
    s = re.sub(r"\br\s*(\d)", r"\1", s)  # R58230 → 58230
    s = re.sub(r"\bdeg\b", "", s)         # 30deg → 30
    s = re.sub(r"°", "", s)
    return s.strip()


def _strip_spaces_in_numbers(s: str) -> str:
    """58 230.94 → 58230.94"""
    return re.sub(r"(\d)\s+(\d{3}\b)", r"\1\2", s)


def _canonical(s: str) -> str:
    """Full canonical form for exact comparison."""
    s = _normalise(s)
    s = _strip_spaces_in_numbers(s)
    s = _strip_subscripts(s)
    s = _strip_label(s)
    s = _strip_units(s)
    s = re.sub(r"\s+", "", s)
    return s


def _simple_assignment_label(value: str) -> str | None:
    """Return an explicit one-letter answer label such as ``x`` or ``T_25``.

    Labels are normally removable when a response gives an equivalent scalar
    value, but two different explicit labels are not equivalent: ``x = 0`` is
    not an answer to ``y = 0``.  Keep this guard deliberately narrow so prose
    and function definitions continue through the normal matchers.
    """
    text = _normalise(value)
    match = re.match(
        r"^\s*(?:(?:final\s+)?answer\s*:?\s*)?"
        r"([a-z](?:_\{?[a-z0-9]+\}?)?)\s*=",
        text,
        re.IGNORECASE,
    )
    if not match:
        return None
    return re.sub(r"[{}\s]", "", match.group(1)).lower()


# ==================================================================
# SEGMENTATION
# ==================================================================

# Split on 'or' or 'and' or ';' or ', ' (comma followed by space and NOT digit)
SPLIT_RE = re.compile(r"\s*;\s*|\s+\bor\b\s+|\s*,\s*(?![\d])", re.IGNORECASE)
FRACTION_RE = re.compile(r"^-?\d+\s*/\s*-?\d+$")


def _parts(s: str) -> list:
    s = _normalise(s)
    s = _strip_label(s)
    parts = [p.strip() for p in SPLIT_RE.split(s) if p.strip()]
    # Remove working-text fragments
    clean = []
    for p in parts:
        # Strip any residual 'x = ' style prefix
        p = _strip_prefix(p)
        # Strip trailing parentheses and working fragments
        p = re.sub(r"\(.*?\)", "", p).strip()
        p = re.sub(r"\b(from|see|moved|step|above|below|note)\b.*$", "", p).strip()
        if not p:
            continue
        if len(p) > 60:
            continue
        clean.append(p)
    return clean


# ==================================================================
# MATCHERS  (each returns (matched: bool, confidence: float, reason: str))
# ==================================================================

def m_exact(a: str, b: str):
    if _canonical(a) == _canonical(b):
        return True, 0.99, "exact after normalisation"
    return False, 0.0, ""


def _numeric_math_only(value: str) -> bool:
    """Reject prose and free-variable claims before numeric comparison."""
    text = _strip_subscripts(_strip_units(_strip_label(_normalise(value))).lower())
    text = re.sub(r"\b(?:sqrt|sin|cos|tan|log|ln|pi|e|or|and|x|y)\b", "", text)
    return not re.search(r"[a-z]", text)


def m_numeric(a: str, b: str):
    """Single numeric value."""
    if not _HAS_SYMPY:
        return False, 0.0, ""
    if not _numeric_math_only(a) or not _numeric_math_only(b):
        return False, 0.0, ""
    try:
        av = sp.sympify(_strip_label(_strip_units(_normalise(a))))
        bv = sp.sympify(_strip_label(_strip_units(_normalise(b))))
        if sp.simplify(av - bv) == 0:
            return True, 0.96, "numeric equal"
    except Exception:
        pass
    return False, 0.0, ""


def m_numeric_multi_root(a: str, b: str):
    """Set of numbers — 'x = 2 or x = -5' vs '-5, 2'."""
    if not _HAS_SYMPY:
        return False, 0.0, ""
    if not _numeric_math_only(a) or not _numeric_math_only(b):
        return False, 0.0, ""
    # GUARD: if either side contains labelled pairs (x= and y=), this is a
    # coordinate pair — do NOT use set comparison.
    _a_an = _normalise(a).replace(" ", "")
    _b_an = _normalise(b).replace(" ", "")
    if ("x=" in _a_an and "y=" in _a_an) or ("x=" in _b_an and "y=" in _b_an):
        return False, 0.0, ""
    ap = _parts(a)
    bp = _parts(b)
    # Accept comma-separated root lists such as "1, -6".
    if len(ap) == 1 and "," in a:
        ap = [p.strip() for p in re.split(r",\s*", _strip_label(a)) if p.strip()]
    if len(bp) == 1 and "," in b:
        bp = [p.strip() for p in re.split(r",\s*", _strip_label(b)) if p.strip()]
    if not ap or not bp:
        return False, 0.0, ""
    a_syms, b_syms = set(), set()
    for v in ap:
        try:
            a_syms.add(sp.sympify(_strip_units(v)))
        except Exception:
            pass
    for v in bp:
        try:
            b_syms.add(sp.sympify(_strip_units(v)))
        except Exception:
            pass
    if a_syms and b_syms and a_syms == b_syms:
        return True, 0.95, "multi-root set equal"

    # Pairwise fallback: same count, values equal after simplify
    if a_syms and b_syms and len(a_syms) == len(b_syms):
        remaining = set(b_syms)
        for av in a_syms:
            matched = False
            for bv in list(remaining):
                try:
                    if sp.simplify(av - bv) == 0:
                        remaining.discard(bv)
                        matched = True
                        break
                except Exception:
                    continue
            if not matched:
                return False, 0.0, ""
        if not remaining:
            return True, 0.95, "multi-root set equal (pairwise)"

    return False, 0.0, ""


def m_fraction_decimal(a: str, b: str):
    """3/4 ↔ 0.75, multi-part with tolerance."""
    # GUARD: if either side has labelled pairs (x= AND y=), this isn't a plain fraction/decimal
    _a_an = _normalise(a).replace(" ", "")
    _b_an = _normalise(b).replace(" ", "")
    if ("x=" in _a_an and "y=" in _a_an) or ("x=" in _b_an and "y=" in _b_an):
        return False, 0.0, ""
    if not _HAS_SYMPY:
        return False, 0.0, ""
    if not _numeric_math_only(a) or not _numeric_math_only(b):
        return False, 0.0, ""
    ap = _parts(a)
    bp = _parts(b)
    if not ap or not bp:
        return False, 0.0, ""
    a_vals = []
    b_vals = []
    for p in ap:
        try:
            a_vals.append(sp.sympify(p))
        except Exception:
            return False, 0.0, ""
    for p in bp:
        try:
            b_vals.append(sp.sympify(p))
        except Exception:
            return False, 0.0, ""
    if len(a_vals) != len(b_vals):
        return False, 0.0, ""
    # Try each permutation-free match
    remaining = list(b_vals)
    for av in a_vals:
        matched = False
        for bv in list(remaining):
            try:
                if sp.simplify(av - bv) == 0:
                    remaining.remove(bv)
                    matched = True
                    break
                # Two exact rational answers must agree exactly.  The
                # rounding tolerance below is for a fraction compared with a
                # rounded decimal, not for two distinct fractions such as
                # 1/16 and 1/17.
                if isinstance(av, sp.Rational) and isinstance(bv, sp.Rational):
                    continue
                try:
                    if abs(float(av) - float(bv)) <= 0.005:
                        remaining.remove(bv)
                        matched = True
                        break
                except Exception:
                    pass
            except Exception:
                continue
        if not matched:
            return False, 0.0, ""
    if not remaining:
        return True, 0.88, "fraction/decimal equal"
    return False, 0.0, ""


def m_symbolic(a: str, b: str):
    """Symbolic expression — 'Tn = 2 + 5n' vs 'T_n = 5n + 2'."""
    if not _HAS_SYMPY:
        return False, 0.0, ""
    try:
        a_expr = _strip_label(_strip_subscripts(_normalise(a)))
        b_expr = _strip_label(_strip_subscripts(_normalise(b)))
        # A prime in an unevaluated derivative condition such as f''(x)<0
        # is mathematical notation, not a Python string literal or function
        # call. The symbolic-expression matcher cannot establish equivalence
        # for this intermediate condition; leave it to the method rubric.
        if any(re.search(r"['\"]", expression) for expression in (a_expr, b_expr)):
            return False, 0.0, ""
        # Sequence names T_n and S_n are implicit products in plain text.
        a_expr = re.sub(r"\bt\*?n\b", "n", a_expr)
        b_expr = re.sub(r"\bt\*?n\b", "n", b_expr)
        # Pre-declare single-letter and common variables
        local_dict = {
            "n": sp.Symbol("n"),
            "x": sp.Symbol("x"),
            "y": sp.Symbol("y"),
            "t": sp.Symbol("t"),
            "k": sp.Symbol("k"),
            "a": sp.Symbol("a"),
            "b": sp.Symbol("b"),
            "c": sp.Symbol("c"),
            "d": sp.Symbol("d"),
            "r": sp.Symbol("r"),
            "T": sp.Symbol("T"),
            "S": sp.Symbol("S"),
        }
        av = sp.sympify(a_expr, locals=local_dict)
        bv = sp.sympify(b_expr, locals=local_dict)
        if sp.simplify(av - bv) == 0:
            return True, 0.94, "symbolic equal"
    except Exception:
        pass
    return False, 0.0, ""


def m_currency(a: str, b: str):
    """R58 230.94 ↔ R58230.94 ↔ A = 58230.94."""
    def _money(s):
        s = _normalise(s)
        s = _strip_label(s)
        s = re.sub(r"\br\s*", "", s)
        s = _strip_spaces_in_numbers(s)
        s = re.sub(r"\s+", "", s)
        return s
    if _money(a) == _money(b) and _money(a):
        return True, 0.93, "currency equal"
    return False, 0.0, ""


def m_coordinate_pair(a: str, b: str):
    """Match ordered coordinate solutions in tuples or labelled x/y form.

    Labels may be separated by a comma or whitespace, as in the source
    answer ``x = 7/2 y = -4``. Unlabelled scalar roots are not coordinates.
    """
    decimal_or_integer = r"[+-]?(?:\d+(?:\.\d*)?|\.\d+)"
    rational = rf"(?:{decimal_or_integer}\s*/\s*[+-]?\d+|{decimal_or_integer}|[+-]?\\(?:d)?frac\{{[+-]?\d+\}}\{{[+-]?\d+\}})"
    label_pair = rf"x=({rational}),?y=({rational})"
    tuple_pair = rf"\(({rational})[,;]({rational})\)"

    def _coordinate_number(value: str) -> Fraction:
        """Parse a coordinate scalar, including rational and MathQuill fractions."""
        token = value.strip()
        latex_fraction = re.fullmatch(
            r"([+-]?)\\(?:d)?frac\{([+-]?\d+)\}\{([+-]?\d+)\}",
            token,
        )
        if latex_fraction:
            numerator = int(latex_fraction.group(2))
            if latex_fraction.group(1) == "-":
                numerator = -numerator
            return Fraction(numerator, int(latex_fraction.group(3)))
        return Fraction(token)

    def _coords(value):
        # Do not use _normalise here: its decimal-comma rule would turn the
        # coordinate separator in (2, 3) into a decimal point.
        compact = re.sub(r"\s+", "", str(value).replace("−", "-").replace("–", "-")).lower()
        separators = r"(?:or|and|;|\|)"
        labelled_form = rf"{label_pair}(?:{separators}{label_pair})*"
        tuple_form = rf"(?:\(x,y\)=)?{tuple_pair}(?:{separators}{tuple_pair})*"
        if re.fullmatch(labelled_form, compact):
            raw_pairs = [match.groups() for match in re.finditer(label_pair, compact)]
        elif re.fullmatch(tuple_form, compact):
            raw_pairs = [match.groups() for match in re.finditer(tuple_pair, compact)]
        else:
            return None
        try:
            return tuple(sorted((_coordinate_number(x), _coordinate_number(y)) for x, y in raw_pairs))
        except (ValueError, ZeroDivisionError):
            return None

    ca, cb = _coords(a), _coords(b)
    if ca is not None and cb is not None and ca == cb:
        return True, 0.92, "coordinate pair equal"
    return False, 0.0, ""


def m_interval(a: str, b: str):
    """x < -1 or x > 3 ↔ x ∈ (-∞; -1) ∪ (3; ∞) — light normalisation."""
    def _int(s):
        s = _normalise(s)
        s = re.sub(r"\s+", " ", s).strip()
        s = s.replace(" or ", " | ").replace("union", "|").replace("∪", "|")
        return s

    def _bounded_interval_signature(s):
        """Canonicalize one bounded x interval or its chained inequality form."""
        normalized = _normalise(s)
        number = r"(-?(?:\d+(?:\.\d+)?|\.\d+))"
        unit = r"(?:\s*deg)?"
        interval = re.fullmatch(
            rf"x\s+in\s+(\(|\[)\s*{number}{unit}\s*(?:;|,\s+)\s*"
            rf"{number}{unit}\s*(\)|\]){unit}",
            normalized,
        )
        if interval:
            left, low, high, right = interval.groups()
            lower_open, upper_open = left == "(", right == ")"
        else:
            inequality = re.fullmatch(
                rf"{number}{unit}\s*(<=|<)\s*x\s*(<=|<)\s*{number}{unit}",
                normalized,
            )
            if not inequality:
                return None
            low, left_op, right_op, high = inequality.groups()
            lower_open, upper_open = left_op == "<", right_op == "<"

        try:
            lower, upper = Decimal(low), Decimal(high)
        except InvalidOperation:
            return None
        if not lower < upper:
            return None
        return lower, upper, lower_open, upper_open

    if _int(a) == _int(b):
        return True, 0.91, "interval equal"

    a_signature = _bounded_interval_signature(a)
    b_signature = _bounded_interval_signature(b)
    if a_signature is not None and a_signature == b_signature:
        return True, 0.94, "bounded interval equivalent"

    number = r"[+-]?(?:\d+(?:\.\d*)?|\.\d+)"
    term = re.compile(rf"x(<=|>=|<|>)({number})")

    def _interval(s):
        compact = re.sub(r"\s+", "", _normalise(s)).replace("union", "or").replace("∪", "or")
        matches = list(term.finditer(compact))
        if not matches or len(matches) > 2:
            return None
        operators = []
        endpoints = []
        cursor = 0
        connector = None
        try:
            for index, match in enumerate(matches):
                gap = compact[cursor:match.start()]
                if index == 0:
                    if gap:
                        return None
                elif gap in ("or", "and", "|"):
                    if connector is not None and connector != gap:
                        return None
                    connector = gap
                else:
                    return None
                operators.append(match.group(1))
                endpoints.append(Fraction(match.group(2)))
                cursor = match.end()
            if compact[cursor:]:
                return None
        except (ValueError, ZeroDivisionError):
            return None
        return connector, tuple(sorted(zip(operators, endpoints)))

    interval_a, interval_b = _interval(a), _interval(b)
    if interval_a is not None and interval_a == interval_b:
        return True, 0.91, "interval relation equal"
    return False, 0.0, ""


def m_parity_claim(a: str, b: str):
    """Match equivalent short even/odd claims without dropping the expression."""
    def _claim(value):
        text = _normalise(value)
        match = re.search(r"\b(even|odd)\s*$", text)
        if not match:
            return None
        expression = text[:match.start()].strip()
        expression = re.sub(r"\bis\s*$", "", expression).strip()
        # Restrict parsing to a mathematical expression, not arbitrary prose.
        if not expression or not re.fullmatch(r"[a-z0-9\s()+\-*/^.]+", expression):
            return None
        return expression, match.group(1)

    left, right = _claim(a), _claim(b)
    if left is None or right is None or left[1] != right[1]:
        return False, 0.0, ""
    if re.sub(r"\s+", "", left[0]) == re.sub(r"\s+", "", right[0]):
        return True, 0.92, "parity claim equal"
    if not _HAS_SYMPY:
        return False, 0.0, ""
    try:
        from sympy.parsing.sympy_parser import (
            convert_xor, implicit_multiplication_application, parse_expr,
            standard_transformations,
        )
        locals_map = {name: sp.Symbol(name) for name in "abcdefghijklmnopqrstuvwxyz"}
        transformations = standard_transformations + (
            convert_xor, implicit_multiplication_application,
        )
        left_expr = parse_expr(left[0], local_dict=locals_map, transformations=transformations)
        right_expr = parse_expr(right[0], local_dict=locals_map, transformations=transformations)
        if sp.simplify(left_expr - right_expr) == 0:
            return True, 0.92, "equivalent parity expression"
    except Exception:
        pass
    return False, 0.0, ""


def m_trig_general(a: str, b: str):
    """x = 30 + 360k ↔ x = 30° + k·360°"""
    def _trig(s):
        s = _normalise(s)
        s = s.replace("*", "").replace("·", "")
        s = re.sub(r"k\s*(\d+)", r"\1k", s)
        s = re.sub(r"(\d+)\s*k", r"\1k", s)
        s = s.replace("deg", "")
        s = re.sub(r"\s+", "", s)
        s = _strip_label(s)
        return s
    if _trig(a) == _trig(b):
        return True, 0.90, "trig general equal"
    return False, 0.0, ""


def m_plain_english_symbolic(a: str, b: str):
    """'x in R, x not equal to 3' ↔ 'x ∈ ℝ, x ≠ 3'"""
    if _canonical(a) == _canonical(b):
        return True, 0.90, "plain-english normalised equal"
    return False, 0.0, ""


def m_proof_keywords(a: str, b: str):
    """Proof-style answers — plain English assertions, not numbers.

    Only fires when BOTH sides are predominantly non-numeric.
    Will NOT fire on numeric answers, equation solutions, or short
    symbolic expressions.
    """
    def _is_prose(s):
        # Reject if the answer is a numeric/multi-root type
        if re.search(r"[-+]?\d+\.?\d*", s) and not re.search(
            r"\b(diameter|angle|parallel|perpendicular|bisect|equal|similar|tangent|cyclic|prove|circle|triangle|quadrilateral|midpoint|theorem)\b",
            s, re.IGNORECASE
        ):
            return False
        return True

    if not _is_prose(a) or not _is_prose(b):
        return False, 0.0, ""

    def _toks(s):
        s = _normalise(s)
        s = re.sub(r"[^a-z]+", " ", s)
        return set(s.split()) - {"is", "a", "an", "the", "of", "to", "and", "or", "that"}

    ta, tb = _toks(a), _toks(b)
    if not ta or not tb:
        return False, 0.0, ""

    # Require at least 3 meaningful words
    if len(ta) < 3 or len(tb) < 3:
        return False, 0.0, ""

    overlap = len(ta & tb) / max(len(ta), len(tb))
    if overlap >= 0.8:
        return True, min(0.69, 0.75 + (overlap - 0.8)), "proof keyword overlap; reasoning unverified"
    return False, 0.0, ""


# ==================================================================
# DISPATCH
# ==================================================================

ALL_MATCHERS = [
    ("exact", m_exact),
    ("numeric_multi_root", m_numeric_multi_root),
    ("fraction_decimal", m_fraction_decimal),
    ("trig_general", m_trig_general),
    ("currency", m_currency),
    ("coordinate_pair", m_coordinate_pair),
    ("numeric", m_numeric),
    ("interval", m_interval),
    ("plain_english_symbolic", m_plain_english_symbolic),
    ("symbolic", m_symbolic),
    ("parity_claim", m_parity_claim),
    ("proof_keywords", m_proof_keywords),  # last resort, prose only
]


def _count_expected_parts(text: str) -> int:
    """How many distinct answer parts does the expected text have?"""
    return len(_parts(text))


def _count_learner_parts(text: str) -> int:
    return len(_parts(text))


def grade(learner_text: str, expected_text: str,
          uncertain_threshold: float = 0.70) -> GradeResult:
    """
    Try every matcher. Return the highest-confidence result.

    If the top match is below threshold → UNCERTAIN (caller asks learner).
    If the top match is above threshold → MATCH.
    If no matcher fires and learner text looks empty/very short → NO_MATCH.
    """
    if not isinstance(learner_text, str) or not learner_text.strip():
        return GradeResult(MatchKind.NO_MATCH, 0.0, "empty", "no learner text")
    if not isinstance(expected_text, str) or not expected_text.strip():
        return GradeResult(MatchKind.UNCERTAIN, 0.0, "empty_expected", "no expected")

    # Exam convention: the last line is the answer. Working goes above.
    # If there are multiple non-empty lines, only the last one counts.
    if "\n" in learner_text:
        lines = [l for l in learner_text.splitlines() if l.strip()]
        candidates = [lines[-1]] if lines else [learner_text]
    else:
        candidates = [learner_text]

    learner_label = _simple_assignment_label(candidates[-1])
    expected_label = _simple_assignment_label(expected_text)
    if learner_label and expected_label and learner_label != expected_label:
        return GradeResult(
            MatchKind.NO_MATCH,
            0.0,
            "answer_label_mismatch",
            f"learner labelled the value {learner_label}, expected {expected_label}",
        )

    best = (0.0, None)
    for cand in candidates:
        for name, fn in ALL_MATCHERS:
            try:
                ok, conf, reason = fn(cand, expected_text)
            except Exception:
                continue
            if ok and conf > best[0]:
                best = (conf, (name, reason))

    if best[1] and best[1][0] == "proof_keywords":
        return GradeResult(MatchKind.UNCERTAIN, best[0], best[1][0], best[1][1])

    if best[1] and best[0] >= uncertain_threshold:
        # Partial-answer guard: if expected has N roots and learner has < N,
        # downgrade to UNCERTAIN (so the tutor asks, doesn't fail).
        n_expected = _count_expected_parts(expected_text)
        n_learner = _count_learner_parts(learner_text)
        if (best[1][0] not in {"exact", "interval", "coordinate_pair", "parity_claim"}
                and n_expected >= 2 and n_learner >= 1 and n_learner < n_expected):
            # Confirm it's really a numeric multi-part situation
            if re.search(r"\d", expected_text) and re.search(r"\d", learner_text):
                return GradeResult(
                    MatchKind.UNCERTAIN,
                    min(0.65, best[0]),
                    best[1][0],
                    f"partial answer: learner has {n_learner} of {n_expected} parts",
                )
        return GradeResult(MatchKind.MATCH, min(0.99, best[0]), best[1][0], best[1][1])

    if best[1] and best[0] > 0.0:
        # Something fired but with low confidence
        return GradeResult(MatchKind.UNCERTAIN, best[0], best[1][0], best[1][1])

    # Nothing fired.
    # Both sides are numeric. Distinguish three cases:
    #   same part count, values differ       -> NO_MATCH  (learner wrong)
    #   fewer parts, all learner parts in exp -> UNCERTAIN (partial answer)
    #   fewer parts, some learner part wrong -> NO_MATCH  (learner wrong)
    #   more parts than expected             -> NO_MATCH  (extra values)
    if _all_parts_numeric(learner_text) and _all_parts_numeric(expected_text):
        l_parts = _parts(learner_text)
        e_parts = _parts(expected_text)
        if len(l_parts) == len(e_parts):
            return GradeResult(MatchKind.NO_MATCH, 0.0, "numeric_mismatch",
                               "numeric answers differ")
        if len(l_parts) < len(e_parts):
            try:
                l_syms = {sp.sympify(prt) for prt in l_parts}
                e_syms = {sp.sympify(prt) for prt in e_parts}
                if l_syms and l_syms.issubset(e_syms):
                    # Partial answer: some correct roots present, others missing.
                    # Let the caller ask instead of marking wrong.
                    return GradeResult(
                        MatchKind.UNCERTAIN, 0.0, "partial_numeric",
                        "learner has a subset of the expected values",
                    )
            except Exception:
                pass
            return GradeResult(MatchKind.NO_MATCH, 0.0, "numeric_mismatch",
                               "numeric answers differ")
        # Learner gave more values than expected
        return GradeResult(MatchKind.NO_MATCH, 0.0, "numeric_mismatch",
                           "more numeric values than expected")

    # Connector guard: expected uses "or" between roots, learner used
    # "and". Same values, wrong connector — the answer is wrong.
    if re.search(r"\bor\b", expected_text, re.IGNORECASE) and re.search(
        r"\d\s+and\s+[-x]|x\s*=\s*-?\d+\s+and",
        learner_text, re.IGNORECASE,
    ):
        return GradeResult(MatchKind.NO_MATCH, 0.0, "and_or_connector",
                           "learner used 'and' where 'or' was expected")

    # Single-value guard: when both sides reduce to one number (with
    # or without a unit), and they differ meaningfully, this is a
    # definite mismatch — not an uncertain form.
    def _single_value(text):
        if not isinstance(text, str):
            return None
        t = _strip_label(_normalise(text))
        # strip leading currency symbols
        t = re.sub(r"^[R$\u00a3\u20ac]\s*", "", t, flags=re.IGNORECASE)
        # strip common measurement units around a number
        t = re.sub(r"\s*\b(cm|mm|km|m|kg|g|deg|degree|degrees?|units?)\b\s*",
                   "", t, flags=re.IGNORECASE)
        t = t.strip()
        # accept integer, decimal, or simple fraction like 12/5 or -3/4
        m = re.match(r"^(-?\d+(?:\.\d+)?)(?:\s*/\s*(-?\d+(?:\.\d+)?))?\s*$", t)
        if not m:
            return None
        try:
            num = float(m.group(1))
            den = float(m.group(2)) if m.group(2) else 1.0
            if den == 0:
                return None
            return num / den
        except (ValueError, TypeError):
            return None

    learner_val = _single_value(learner_text.splitlines()[-1]
                                if "\n" in learner_text else learner_text)
    expected_val = _single_value(expected_text)
    if learner_val is not None and expected_val is not None:
        tol = 0.005
        if abs(learner_val - expected_val) > tol:
            return GradeResult(MatchKind.NO_MATCH, 0.0, "single_value_mismatch",
                               "single numeric value differs")
        # values match within tolerance — accept with or without unit
        return GradeResult(MatchKind.MATCH, 0.98, "single_value_match",
                           "single numeric value matches")

    if _looks_like_valid_attempt(learner_text):
        return GradeResult(MatchKind.UNCERTAIN, 0.0, "none", "no matcher fired")

    return GradeResult(MatchKind.NO_MATCH, 0.0, "none", "clearly not the answer")


def _all_parts_numeric(text: str) -> bool:
    """True if every part of the answer parses as a number.

    Used to distinguish 'definitely wrong numbers' from 'unrecognised form'.
    A learner who writes x = 6 or 7 when the answer is x = -5 or x = 2 has
    given a definite numeric mismatch, not an ambiguous form.
    """
    if not _HAS_SYMPY:
        return False
    parts = _parts(text)
    if not parts:
        return False
    for prt in parts:
        try:
            sp.sympify(prt)
        except Exception:
            return False
    return True


def _looks_like_valid_attempt(text: str) -> bool:
    """Heuristic: does this look like a mathematical attempt?"""
    if not text:
        return False
    s = _normalise(text)
    # Has a number, variable, or operator
    return bool(re.search(r"\d|[a-z]=|=|\+|-|\*|/|<|>", s))


# --------------- convenience wrapper ---------------

def equivalent(learner_text: str, expected_text: str) -> bool:
    """Backward-compat: True only on confident MATCH."""
    return grade(learner_text, expected_text).kind == MatchKind.MATCH

# ==================================================================
# diagnose_wrong — warm diagnosis for wrong answers
# ==================================================================

def diagnose_wrong(learner_text: str, expected_text: str) -> Optional[str]:
    """Warm-diagnosis signal for a wrong answer.

    Returns None if it looks correct.
    Returns 'sign_flip' if magnitudes match but signs differ.
    Returns 'partial' if a strict subset of roots is present.
    Returns 'unknown' otherwise.
    """
    if equivalent(learner_text, expected_text):
        return None

    # Best line from learner
    best_got = set()
    lines = learner_text.splitlines() if "\n" in learner_text else [learner_text]
    for line in lines:
        g = set()
        for p in _parts(line):
            try:
                g.add(sp.sympify(p))
            except Exception:
                pass
        if len(g) > len(best_got):
            best_got = g

    want = set()
    for p in _parts(expected_text):
        try:
            want.add(sp.sympify(p))
        except Exception:
            pass

    if best_got and want:
        try:
            if {abs(x) for x in best_got} == {abs(x) for x in want} and best_got != want:
                return "sign_flip"
            if best_got < want and len(best_got) >= 1:
                return "partial"
        except Exception:
            pass

    return "unknown"


def m_coordinate_pair_labelled(a: str, b: str):
    """Matches 'x = A, y = B [or x = C, y = D]' pairs — ALL pairs must align."""
    def _extract(s):
        s = _normalise(s).replace(" ", "")
        # Find all (x, y) pairs using a state machine
        pairs = []
        current = {}
        tokens = re.findall(r"x=(-?\d+(?:\.\d+)?)|y=(-?\d+(?:\.\d+)?)", s)
        for x_val, y_val in tokens:
            if x_val and "x" not in current:
                current["x"] = float(x_val)
            elif y_val and "y" not in current:
                current["y"] = float(y_val)
                if "x" in current:
                    pairs.append((current["x"], current["y"]))
                    current = {}
        return pairs
    pa = _extract(a)
    pb = _extract(b)
    if not pa or not pb:
        return False, 0.0, ""
    if pa == pb:
        return True, 0.95, "all labelled pairs align"
    return False, 0.0, ""
