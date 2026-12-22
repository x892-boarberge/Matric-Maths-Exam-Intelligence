"""Explicit typed evidence for 30 further catalogue IDs.

Omission predicates need an explicit requested method and observable working.
A final answer alone is not proof that a method was omitted. We abstain for
unparsed working; no marks or mastery decisions depend on these predicates.
"""
from __future__ import annotations

from fractions import Fraction
from math import factorial
import re

from .presentation_batch2 import result
from .presentation_batch3 import NUM, assignments, _roots, _interval

RULES = (
    "PR_ALG_001","PR_ALG_002","PR_ALG_003","PR_ALG_009","PR_ALG_010",
    "PR_ALG_014","PR_ALG_017","PR_SEQ_001","PR_SEQ_003","PR_SEQ_004",
    "PR_SEQ_005","PR_SEQ_007","PR_FUNC_014","PR_FIN_001","PR_FIN_004",
    "PR_FIN_011","PR_CALC_004","PR_CALC_006","PR_CALC_009","PR_CALC_013",
    "PR_CALC_016","PR_CALC_017","PR_PROB_004","PR_PROB_010","PR_PROB_015",
    "PR_AGEO_001","PR_AGEO_002","PR_AGEO_003","PR_AGEO_004","PR_AGEO_005",
)
FEEDBACK_GROUP = {"PR_ALG_017":"PR_ALG_014"}
def compact(s):
    return re.sub(r"\s+","",str(s).lower()).replace("−","-").replace("′","'")
def has(pattern, text):
    return bool(re.search(pattern,text,re.I))
def matched(pattern, text):
    return bool(re.fullmatch(pattern,text,re.I))
def work_before(lines,index):
    return "\n".join(lines[:index])
def formula_index(lines,pattern):
    return next((i for i,line in enumerate(lines) if has(pattern,compact(line))),None)
def final_root(expected,final):
    return bool(_roots(expected) and _roots(final))

QUAD_FORM=r"sqrt\(b\^2-4ac\)|√\(b\^2-4ac\)"
QUAD_SYMBOLIC=r"x=\(?-b(?:±|\+/-|\+|-)\s*(?:sqrt|√)\(b\^2-4ac\)\)?/\(?2a\)?"

def quadratic_standard(prompt,lines):
    if not has(r"standard form",prompt) or "quadratic" not in prompt:
        return None
    i=formula_index(lines,QUAD_SYMBOLIC)
    if i is None or i<1:
        return None
    before=[compact(x) for x in lines[:i]]
    standard=any(matched(r"[+-]?\d*x\^2[+-]\d*x[+-]\d+=0",x) for x in before)
    unstandard=any(matched(r"[+-]?\d*x\^2[+-]\d*x(?:[+-]\d+)?=[+-]?\d+",x) and not x.endswith("=0") for x in before)
    return False if standard else True if unstandard else None

def quadratic_labels(prompt,lines):
    if not has(r"(?:state|identify|write)\s+(?:the\s+)?(?:values\s+of\s+)?a\s*,\s*b\s*(?:,\s*|and\s+)c",prompt):
        return None
    i=formula_index(lines,QUAD_SYMBOLIC)
    if i is None or i<1:
        return None
    before=work_before(lines,i)
    if not has(r"x\s*\^\s*2",before) and not has(r"\b[abc]\s*=",before):
        return None
    return not all(has(r"\b"+k+r"\s*=\s*"+NUM,before) for k in "abc")

def quadratic_pm(prompt,expected,lines,final):
    wanted,given=_roots(expected),_roots(final)
    if not wanted or len(wanted)!=2 or not given or not given<=wanted or "quadratic" not in prompt:
        return None
    i=formula_index(lines,QUAD_SYMBOLIC)
    if i is None:
        return None
    text=compact(lines[i])
    if "±" in text or "+/-" in text:
        return False
    return True if len(given)==1 else None

def k_definition(prompt,lines,final):
    if not has(r"(?:use|make)\s+(?:the\s+)?(?:k[- ]method|substitution)|substitut\w*\s+k",prompt):
        return None
    i=formula_index(lines,r"k\^2[+-].+=0")
    if i is None:
        return None
    before=work_before(lines,i)
    if has(r"\b(?:let\s+)?k\s*=\s*(?:\d+\s*\^|sin|cos|tan|e\s*\^)",before):
        return False
    return True if _roots(final) and i>0 else None

def k_back(prompt,expected,lines,final):
    if not _roots(expected) or not has(r"solve\s+(?:for\s+)?x",prompt):
        return None
    if not any(has(r"\bk\s*=\s*(?:\d+\s*\^|sin|cos|tan|e\s*\^)",x) for x in lines[:-1]):
        return None
    if _roots(final):
        return False
    a=assignments(final)
    return True if a and set(a)=={"k"} else None

def excluded(prompt,expected,lines,final):
    if not has(r"(?:state|give|write|identify)\s+(?:the\s+)?(?:excluded values|domain restrictions?)",prompt):
        return None
    if not has(r"(?:≠|!=|\\ne|not equal|\bx\s*[<>])",expected):
        return None
    work="\n".join(lines)
    if has(r"x\s*(?:≠|!=|\\ne|not equal|[<>])",work):
        return False
    return True if len(lines)>1 and _roots(final) and has(r"/|log",work) else None

def sequence_type(prompt,lines):
    if not has(r"(?:state|identify)\s+whether.*(?:arithmetic|geometric)",prompt):
        return None
    i=formula_index(lines,r"t_?n=a\+(?:\(n-1\)|n-1)d|t_?n=ar\^")
    if i is None:
        return None
    if has(r"\b(?:arithmetic|geometric)\b",work_before(lines,i+1)):
        return False
    return True if i<len(lines)-1 else None

def differences(prompt,lines,order):
    label="first" if order==1 else "second"
    if not has(r"(?:show|write|list)\s+(?:the\s+)?"+label+r" differences",prompt):
        return None
    if any(has(r"\b"+label+r" differences?\s*[:=]",x) for x in lines):
        return False
    return True if len(lines)>1 and any(has(r"t_?n\s*=",x) for x in lines) and any(has(r"\d\s*[,;]\s*\d\s*[,;]\s*\d",x) for x in lines) else None

def ordered_formula(prompt,lines,request,symbolic,numeric):
    if not has(request,prompt):
        return None
    i=formula_index(lines,numeric)
    if i is None:
        return None
    if any(has(symbolic,compact(x)) for x in lines[:i]):
        return False
    return True if i>0 else None

def infinity_parameters(prompt,lines):
    if not has(r"(?:state|write|give)\s+(?:the\s+)?(?:values of\s+)?(?:a\s+and\s+r|r\s+and\s+a)",prompt):
        return None
    i=formula_index(lines,r"s_?(?:∞|inf)=[^=]+")
    if i is None:
        return None
    before=work_before(lines,i)
    return not all(has(r"\b"+k+r"\s*=\s*"+NUM,before) for k in "ar") if i>0 else None

def inverse_swap(prompt,lines):
    if not has(r"(?:show|write)\s+(?:the\s+)?(?:interchange|swap)\s+(?:of\s+)?x\s+and\s+y",prompt) or "inverse" not in prompt:
        return None
    if has(r"\bswap\s+x\s+and\s+y|\binterchange\s+x\s+and\s+y","\n".join(lines)):
        return False
    if len(lines)>1 and has(r"y\s*=",lines[0]) and has(r"(?:f\^-1|f\^\(-1\)|y)\s*=",lines[-1]):
        return not any(has(r"^\s*x\s*=.*y",l) for l in lines[1:-1])
    return None

def finance_periods(prompt,lines):
    m=re.search(r"(\d+)\s+years?\b",prompt)
    if not m or not has(r"compounded monthly|compounded quarterly|compounded half-yearly",prompt):
        return None
    n=next((match for l in reversed(lines) if (match:=re.fullmatch(r"\s*n\s*=\s*(\d+)\s*",l,re.I))),None)
    if not n:
        return None
    years=int(m[1]); periods=12 if "monthly" in prompt else 4 if "quarterly" in prompt else 2
    if years<1:
        return None
    return False if int(n[1])==years*periods else True if int(n[1])==years else None

def finance_definitions(prompt,lines):
    if not has(r"(?:define|state the formulae? for|write the formulae? for)\s+i\s+and\s+n",prompt):
        return None
    i=formula_index(lines,r"[apfv]+=[\d.]+\(1\+[\d.]+\)\^\d+")
    if i is None or i==0:
        return None
    before=compact(work_before(lines,i))
    return not ("i=r/m" in before and ("n=mt" in before or "n=m*t" in before))

def stationary(prompt,expected,lines,final,order):
    feature=r"turning|stationary|critical" if order==1 else r"inflection"
    if not has(feature,prompt) or not final_root(expected,final) or len(lines)<2:
        return None
    derivative="f"+"'"*order+r"\(x\)"
    before=[compact(x) for x in lines[:-1]]
    if any(has(derivative+r"=0",x) for x in before):
        return False
    if any(has(derivative+r"=[^=]+",x) for x in before):
        # Only when the learner was expressly asked for the condition. A
        # legitimate solution by an equivalent factor equation is not flagged.
        if has(r"(?:state|write|show)\s+(?:the\s+)?(?:zero derivative condition|"+("first" if order==1 else "second")+r" derivative condition)",prompt):
            return True
    return None

def tangent_notation(prompt,expected,lines,final):
    if not has(r"tangent",prompt) or not has(r"(?:write|show|state)\s+m\s*=\s*f'\(",prompt):
        return None
    if not has(r"m\s*=",expected):
        return None
    if has(r"m\s*=\s*f['′]\(", "\n".join(lines)):
        return False
    return True if len(lines)>1 and matched(r"m\s*=\s*"+NUM,final) else None

def pi_exact(prompt,expected,lines):
    if not has(r"exact|in terms of (?:pi|π)",prompt) or not has(r"π|\bpi\b",expected):
        return None
    approx=[x for x in lines[:-1] if has(r"(?:π|\bpi)\s*(?:=|≈)\s*3\.14\b",x)]
    if approx:
        return True
    if len(lines)>1 and any(has(r"π|\bpi\b",x) for x in lines):
        return False
    return None

def rate_notation(prompt,expected,final):
    m=re.search(r"(?:give|write|express|state)\s+(?:the\s+)?(?:rate\s+as\s+)?(d[a-z]/d[a-z])",prompt)
    if not m or not has(re.escape(m[1])+r"\s*=",expected):
        return None
    if has(re.escape(m[1])+r"\s*=",final):
        return False
    return True if matched(NUM,final) else None

def independence(prompt,lines,final):
    if not has(r"(?:show|prove|justify|determine).*independen",prompt) or not has(r"\bindependent\b",final):
        return None
    before=work_before(lines,len(lines)-1)
    if has(r"p\([ab]\s*(?:and|∩)\s*[ab]\)\s*(?:=|≠|!=)\s*p\([ab]\)\s*[*×]\s*p\([ab]\)",before):
        return False
    if all(has(p,before) for p in (r"p\(a\)\s*=",r"p\(b\)\s*=",r"p\(a\s*(?:and|∩)\s*b\)\s*=")):
        # Numerical comparison on another line also demonstrates the test.
        if any(has(r"\d\s*[*×]\s*\d",x) for x in lines[:-1]):
            return False
        return True
    return None

def factorial_rule(prompt,lines):
    if not has(r"factorial|\d!",prompt):
        return None
    seen=[]
    for line in lines:
        m=re.fullmatch(r"\s*(\d{1,2})!\s*=\s*(\d{1,20})\s*",line)
        if m and int(m[1])<=20:seen.append(factorial(int(m[1]))!=int(m[2]))
    return seen[-1] if seen else None

def order_matters(prompt,expected,final):
    if not has(r"(?:state|explain|identify)\s+whether\s+order\s+matters",prompt):
        return None
    def state(s):
        text=s.strip().lower().rstrip(".")
        return True if text=="order matters" else False if text in {"order does not matter","order doesn't matter"} else None
    a,b=state(expected),state(final)
    return a!=b if a is not None and b is not None else None

def geo_compare(prompt,lines,final,perp):
    relation="perpendicular" if perp else "parallel"
    if relation not in prompt or not has(r"using\s+(?:the\s+)?gradients",prompt) or relation not in final.lower():
        return None
    before=work_before(lines,len(lines)-1)
    labels=re.findall(r"\bm_?([a-z0-9]+)\s*=\s*"+NUM,before,re.I)
    if len(set(labels))<2:
        return None
    rule=r"m_?\w+\s*[*×]\s*m_?\w+\s*=\s*-1" if perp else r"m_?\w+\s*=\s*m_?\w+"
    if has(rule,before):
        return False
    if perp and any(has(r"\d\s*[*×]\s*\(?-?\d",x) for x in lines[:-1]):
        return False
    if not perp and any(has(r"\d\s*=\s*\d",x) for x in lines[:-1] if not has(r"\bm",x)):
        return False
    return True

def assess_batch4(skill,prompt,expected,lines,final):
    alg="algebra" in skill; seq="seq" in skill; fin="fin" in skill
    calc="calc" in skill; prob="prob" in skill; geo="analytical" in skill or "ageo" in skill
    restriction=excluded(prompt,expected,lines,final) if alg else None
    formula_request=r"(?:state|write|show)\s+(?:the\s+)?(?:general\s+)?sum formula"
    outcomes={
        "PR_ALG_001":quadratic_standard(prompt,lines) if alg else None,
        "PR_ALG_002":quadratic_labels(prompt,lines) if alg else None,
        "PR_ALG_003":quadratic_pm(prompt,expected,lines,final) if alg else None,
        "PR_ALG_009":k_definition(prompt,lines,final) if alg else None,
        "PR_ALG_010":k_back(prompt,expected,lines,final) if alg else None,
        "PR_ALG_014":restriction,"PR_ALG_017":restriction,
        "PR_SEQ_001":sequence_type(prompt,lines) if seq else None,
        "PR_SEQ_003":differences(prompt,lines,1) if seq else None,
        "PR_SEQ_004":differences(prompt,lines,2) if seq else None,
        "PR_SEQ_005":ordered_formula(prompt,lines,formula_request,r"s_?n=n/2\(2a\+\(n-1\)d\)",r"s_?n=\d+/2\(2\(\d+\)") if seq else None,
        "PR_SEQ_007":infinity_parameters(prompt,lines) if seq else None,
        "PR_FUNC_014":inverse_swap(prompt,lines) if "func" in skill else None,
        "PR_FIN_001":ordered_formula(prompt,lines,r"(?:state|write|show)\s+(?:the\s+)?(?:compound interest|future value) formula",r"a=p\(1\+i\)\^n",r"a=\d+\(1\+[\d.]+\)\^\d+") if fin else None,
        "PR_FIN_004":finance_periods(prompt,lines) if fin else None,
        "PR_FIN_011":finance_definitions(prompt,lines) if fin else None,
        "PR_CALC_004":stationary(prompt,expected,lines,final,1) if calc else None,
        "PR_CALC_006":stationary(prompt,expected,lines,final,2) if calc else None,
        "PR_CALC_009":tangent_notation(prompt,expected,lines,final) if calc else None,
        "PR_CALC_013":_interval(prompt,expected,final) if calc and has(r"critical|stationary|optimis",prompt) else None,
        "PR_CALC_016":pi_exact(prompt,expected,lines) if calc else None,
        "PR_CALC_017":rate_notation(prompt,expected,final) if calc else None,
        "PR_PROB_004":independence(prompt,lines,final) if prob else None,
        "PR_PROB_010":factorial_rule(prompt,lines) if prob else None,
        "PR_PROB_015":order_matters(prompt,expected,final) if prob else None,
        "PR_AGEO_001":ordered_formula(prompt,lines,r"(?:state|write|show)\s+(?:the\s+)?distance formula",r"(?:sqrt|√)\(\(x_?2-x_?1\)\^2\+\(y_?2-y_?1\)\^2\)",r"(?:sqrt|√)\(\(-?\d+-\(?-?\d+\)?\)\^2\+\(") if geo else None,
        "PR_AGEO_002":ordered_formula(prompt,lines,r"(?:state|write|show)\s+(?:the\s+)?midpoint formula",r"\(\(x_?1\+x_?2\)/2[;,]\(y_?1\+y_?2\)/2\)",r"\(\(-?\d+\+\(?-?\d+\)?\)/2[;,]\(") if geo else None,
        "PR_AGEO_003":ordered_formula(prompt,lines,r"(?:state|write|show)\s+(?:the\s+)?gradient formula",r"m=\(y_?2-y_?1\)/\(x_?2-x_?1\)",r"m=\(-?\d+-\(?-?\d+\)?\)/\(") if geo else None,
        "PR_AGEO_004":geo_compare(prompt,lines,final,False) if geo else None,
        "PR_AGEO_005":geo_compare(prompt,lines,final,True) if geo else None,
    }
    return tuple(result(rid,outcomes[rid],"\n".join(lines)) for rid in RULES)
