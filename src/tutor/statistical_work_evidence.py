"""Observed regression coefficient interchange; year-independent and explicit.

Only diagnose when both distinct coefficients are reversed in the submitted
working and the final fitted equation. No inference from a wrong number,
a keyword, or a partially completed calculation.
"""
from decimal import Decimal
import re

MID = "M_STAT_LEAST_SQUARES_SWAP"
NUM = r"[+-]?\d+(?:\.\d+)?"
LINE = re.compile(r"(?:y_hat|ŷ|y)\s*=\s*("+NUM+r")\s*([+-])\s*(\d+(?:\.\d+)?)\s*\*?\s*x", re.I)
LINE_REVERSED = re.compile(r"(?:y_hat|ŷ|y)\s*=\s*("+NUM+r")\s*\*?\s*x\s*([+-])\s*(\d+(?:\.\d+)?)", re.I)
ASSIGN = re.compile(r"([ab])\s*=\s*("+NUM+r")", re.I)

def coefficients(text):
    s=str(text).strip().replace("−","-")
    m=LINE.fullmatch(s)
    if m:
        return Decimal(m[1]), Decimal(m[2]+m[3])
    m=LINE_REVERSED.fullmatch(s)
    return (Decimal(m[2]+m[3]), Decimal(m[1])) if m else None

def swap_evidence(skill, prompt, expected, lines):
    if not str(skill).startswith("stats.regression") or not re.search(
        r"least[- ]squares|regression (?:line|equation)|regression.*y_hat", str(prompt), re.I):
        return None
    wanted=coefficients(expected)
    if not wanted or wanted[0]==wanted[1] or not lines or len(lines)<3:
        return None
    found={}
    indexes={}
    for i,line in enumerate(lines[:-1]):
        m=ASSIGN.fullmatch(str(line).strip().replace("−","-"))
        if m:
            found[m[1].lower()]=Decimal(m[2])
            indexes[m[1].lower()]=i
    if found!={"a":wanted[1],"b":wanted[0]} or coefficients(lines[-1])!=wanted[::-1]:
        return None
    start=min(indexes.values())
    return {"line_number":start+1,"line_end":len(lines),
            "quote":"\n".join(lines[start:]),"location_kind":"confirmed_evidence_span"}

def diagnose_regression_swap(skill,prompt,expected,lines):
    if swap_evidence(skill,prompt,expected,lines) is None:
        return None
    from .schemas import DiagnosisResult, ErrorType
    return DiagnosisResult(ErrorType.PROCEDURAL,MID,.99,"D_STAT_EXPLICIT_COEFFICIENT_SWAP",
                           "You interchanged a and b: a is the y-intercept, and b is the coefficient of x.")
