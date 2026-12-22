"""Replace non-diagnostic keyword hits with explicitly evidenced patterns.

A keyword describes topic relevance, not a demonstrated mathematical error.
These catalogue IDs remain registered even when evidence is insufficient.
"""
import re

# Original catalogue includes both presentation-style and mathematical cause
# labels. Do not make any of these authoritative from topic keywords alone.
CONTEXT_REQUIRED = frozenset({
    "M_STAT_CUMULATIVE_AS_FREQ", "M_STAT_MEDIAN_POSITION",
    "M_STAT_SD_INTERVAL", "M_BOXPLOT_RANGE_NOT_IQR", "M_STAT_LEAST_SQUARES_SWAP",
    "M_TRIG_REDUCTION_SIGN", "M_TRIG_AMPLITUDE_PERIOD",
    "M_AGEO_BRACKETS_NEG", "M_AGEO_CIRCLE_FORM",
    "M_EUCL_SIMILARITY_ORDER", "M_TRIG_GENERAL_INCOMPLETE",
})


def _ogive_points(prompt):
    if not re.search(r"\bogive\b|cumulative[- ]frequency", prompt, re.I):
        return []
    return [(int(x), int(y)) for x,y in re.findall(r"\(\s*(-?\d+)\s*[,;]\s*(\d+)\s*\)", prompt)]


def _iqr_range(prompt, expected, working):
    points = _ogive_points(prompt)
    if len(points) < 3 or not re.search(r"\bIQR\b|interquartile range", prompt, re.I):
        return False
    values = [x for x,_ in points]
    lower, upper = min(values), max(values)
    memo = re.search(r"\biqr\s*=\s*(\d+)", expected, re.I)
    if not memo or int(memo[1]) == upper-lower:
        return False
    # Require the incorrect operation and attribution to IQR, not merely a
    # wrong scalar, a mention of range, or an otherwise legitimate IQR line.
    return bool(re.search(
        rf"\bIQR\s*=\s*{upper}\s*[-−]\s*\(?{lower}\)?\s*=\s*{upper-lower}\b",
        working, re.I))


def _cumulative_sum(prompt, expected, working):
    if not re.search(r"cumulative[- ]frequency table", prompt, re.I):
        return False
    counts = [int(x) for x in re.findall(r"\d\s*:\s*(\d+)\b", prompt)]
    if len(counts) < 3 or counts != sorted(counts) or not re.fullmatch(r"\s*\d+\s*(?:people|visitors|learners)?\s*", expected, re.I):
        return False
    memo = int(re.search(r"\d+", expected)[0])
    if memo != counts[-1] or sum(counts) == memo:
        return False
    expression = r"\s*\+\s*".join(map(str, counts))
    return bool(re.search(rf"\btotal\s*=\s*{expression}\s*=\s*{sum(counts)}\b", working, re.I))


def _median_position(prompt, expected, working):
    points = _ogive_points(prompt)
    if len(points) < 3 or not re.search(r"\bmedian\b", prompt, re.I):
        return False
    total = max(y for _,y in points)
    if total % 2:
        return False
    position = total//2
    memo = re.fullmatch(r"\s*(\d+)\s*(?:minutes?|seconds?|units?)?\s*", expected, re.I)
    if not memo or int(memo[1]) == position:
        return False
    return bool(re.search(rf"\bmedian\s*=\s*(?:N|{total})\s*/\s*2\s*=\s*{position}\b", working, re.I))


def _trig_sign(prompt, working):
    if not re.search(r"reduc|simplif", prompt, re.I):
        return False
    # The explicit equations below are incorrect for variable angles, not
    # merely negative answers. Avoid matching legitimate equalities in a
    # special-angle calculation by requiring a symbolic argument.
    compact = re.sub(r"\s+", "", working.lower()).replace("−", "-").replace("θ", "theta")
    return bool(re.search(r"sin\(180°?-(theta|x|a)\)=-sin\(?\1\)?", compact) or
                re.search(r"cos\(180°?-(theta|x|a)\)=\+?cos\(?\1\)?", compact))


def _negative_coordinate(prompt, working):
    coordinates = re.findall(r"\(\s*(-?\d+)\s*;\s*(-?\d+)\s*\)", prompt)
    negatives = {int(x) for pair in coordinates for x in pair if int(x)<0}
    if not negatives:
        return False
    # A demonstrated sign mistake in subtracting a negative coordinate.
    for a,b,c in re.findall(r"(-?\d+)\s*-\s*\(\s*(-\d+)\s*\)\s*=\s*(-?\d+)\b", working):
        a,b,c=map(int,(a,b,c))
        if b in negatives and c==a+b and c!=a-b:
            return True
    return False


def has_contextual_evidence(mid, skill, prompt, expected, response, lines=None):
    working="\n".join(map(str,lines)) if lines else str(response)
    if mid == "M_STAT_LEAST_SQUARES_SWAP":
        from .statistical_work_evidence import swap_evidence
        return swap_evidence(skill, prompt, expected, lines) is not None
    if mid == "M_BOXPLOT_RANGE_NOT_IQR":
        return _iqr_range(str(prompt),str(expected),working)
    if mid == "M_STAT_CUMULATIVE_AS_FREQ":
        return _cumulative_sum(str(prompt),str(expected),working)
    if mid == "M_STAT_MEDIAN_POSITION":
        return _median_position(str(prompt),str(expected),working)
    if mid == "M_TRIG_REDUCTION_SIGN":
        return _trig_sign(str(prompt),working)
    if mid == "M_AGEO_BRACKETS_NEG":
        return _negative_coordinate(str(prompt),working)
    # These require exact diagram correspondence, interpreted circle
    # parameters, full sketch evidence, or validated SD/general-solution
    # calculation. Until reviewed predicates exist, keyword hits abstain.
    return False
