"""Typed catalogue cases: positive, corrected and unassessable evidence."""
import pytest
from src.tutor.presentation_assessment import assess_presentation, catalogue
from src.tutor.presentation_batch4 import RULES

CASES=[
 ("PR_ALG_001","algebra.quadratic","Write the quadratic in standard form.","x=-2 or x=-3",["x^2+5x=-6","x=(-b±sqrt(b^2-4ac))/(2a)"],["x^2+5x+6=0","x=(-b±sqrt(b^2-4ac))/(2a)"]),
 ("PR_ALG_002","algebra.quadratic","Solve the quadratic. State a, b and c.","x=-2 or x=-3",["x^2+5x+6=0","a=1","x=(-b±sqrt(b^2-4ac))/(2a)"],["x^2+5x+6=0","a=1","b=5","c=6","x=(-b±sqrt(b^2-4ac))/(2a)"]),
 ("PR_ALG_003","algebra.quadratic","Solve the quadratic.","x=-2 or x=-3",["x=(-b+sqrt(b^2-4ac))/(2a)","x=-2"],["x=(-b±sqrt(b^2-4ac))/(2a)","x=-2 or x=-3"]),
 ("PR_ALG_009","algebra.exponents","Use the k-method. Solve for x.","x=1",["2^(2x)-5*2^x+6=0","k^2-5k+6=0","x=1"],["Let k=2^x","k^2-5k+6=0","x=1"]),
 ("PR_ALG_010","algebra.exponents","Solve for x.","x=1",["Let k=2^x","k=2"],["Let k=2^x","k=2","x=1"]),
 *[(rid,"algebra.rational","Solve rational equation. State excluded values.","x=3; x≠2",["1/(x-2)=1","x=3"],["1/(x-2)=1","x≠2","x=3"]) for rid in ["PR_ALG_014","PR_ALG_017"]],
 ("PR_SEQ_001","sequences.ap","State whether the sequence is arithmetic or geometric.","T_n=2n+1",["T_n=a+(n-1)d","T_n=2n+1"],["arithmetic","T_n=a+(n-1)d","T_n=2n+1"]),
 *[(rid,"sequences.quadratic",f"Show {order} differences.","T_n=n^2",["1;4;9","T_n=n^2"],["1;4;9",f"{order} differences: {values}","T_n=n^2"]) for rid,order,values in [("PR_SEQ_003","first","3;5"),("PR_SEQ_004","second","2")]],
 ("PR_SEQ_005","sequences.ap","Write the sum formula.","S_n=40",["a=2","S_n=5/2(2(2)+(5-1)3)","S_n=40"],["a=2","S_n=n/2(2a+(n-1)d)","S_n=5/2(2(2)+(5-1)3)","S_n=40"]),
 ("PR_SEQ_007","sequences.gp","State a and r before calculating S∞.","S_inf=4",["r=1/2","S_inf=2/(1-1/2)"],["a=2","r=1/2","S_inf=2/(1-1/2)"]),
 ("PR_FUNC_014","functions.inverse","Find the inverse. Show the interchange of x and y.","f^-1=(x-1)/2",["y=2x+1","f^-1=(x-1)/2"],["y=2x+1","x=2y+1","f^-1=(x-1)/2"]),
 ("PR_FIN_001","finance.compound","Write the compound interest formula.","A=121",["P=100","A=100(1+0.1)^2","A=121"],["P=100","A=P(1+i)^n","A=100(1+0.1)^2","A=121"]),
 ("PR_FIN_004","finance.compound","5 years compounded monthly.","n=60",["n=5"],["n=60"]),
 ("PR_FIN_011","finance.compound","Define i and n.","A=112.68",["P=100","A=100(1+0.01)^12"],["P=100","i=r/m","n=mt","A=100(1+0.01)^12"]),
 ("PR_CALC_004","calculus.turning","Find stationary points. State the first derivative condition.","x=2",["f'(x)=2x-4","x=2"],["f'(x)=2x-4","f'(x)=0","x=2"]),
 ("PR_CALC_006","calculus.inflection","Find inflection points. State the second derivative condition.","x=2",["f''(x)=2x-4","x=2"],["f''(x)=2x-4","f''(x)=0","x=2"]),
 ("PR_CALC_009","calculus.tangent","Find tangent. Write m=f'(2).","m=4",["f'(2)=4","m=4"],["m=f'(2)=4","m=4"]),
 ("PR_CALC_013","calculus.optimisation","Find critical points for 0<x<10.","x=2",["x=2 or x=12"],["x=2"]),
 ("PR_CALC_016","calculus.optimisation","Give an exact answer in terms of π.","A=4π",["π=3.14","A=12.56"],["A=πr^2","A=4π"]),
 ("PR_CALC_017","calculus.rate","Give ds/dt.","ds/dt=3",["3"],["ds/dt=3"]),
 ("PR_PROB_004","probability.independence","Justify whether A and B are independent.","independent",["P(A)=1/2","P(B)=1/2","P(A and B)=1/4","independent"],["P(A)=1/2","P(B)=1/2","P(A and B)=1/4","P(A and B)=P(A)*P(B)","independent"]),
 ("PR_PROB_010","probability.counting","Calculate 6!","720",["6!=120"],["6!=720"]),
 ("PR_PROB_015","probability.counting","State whether order matters.","order matters",["order does not matter"],["order matters"]),
 *[(rid,"analytical_geom.line",f"Write the {method} formula.",final,["A(1;2), B(4;6)",numeric,final],["A(1;2), B(4;6)",formula,numeric,final]) for rid,method,formula,numeric,final in [
 ("PR_AGEO_001","distance","d=sqrt((x2-x1)^2+(y2-y1)^2)","d=sqrt((4-1)^2+(6-2)^2)","d=5"),
 ("PR_AGEO_002","midpoint","M=((x1+x2)/2;(y1+y2)/2)","M=((1+4)/2;(2+6)/2)","M=(2.5;4)"),
 ("PR_AGEO_003","gradient","m=(y2-y1)/(x2-x1)","m=(6-2)/(4-1)","m=4/3")]],
 ("PR_AGEO_004","analytical_geom.line","Prove AB and CD are parallel using gradients.","parallel",["mAB=2","mCD=2","AB and CD are parallel"],["mAB=2","mCD=2","mAB=mCD","AB and CD are parallel"]),
 ("PR_AGEO_005","analytical_geom.line","Prove AB and CD are perpendicular using gradients.","perpendicular",["mAB=2","mCD=-1/2","AB and CD are perpendicular"],["mAB=2","mCD=-1/2","mAB*mCD=-1","AB and CD are perpendicular"]),
]

def status(r,rid):
    return next(a["status"] for a in r["assessments"] if a["rule_id"]==rid)

@pytest.mark.parametrize("rid,skill,prompt,memo,bad,good",CASES,ids=[c[0] for c in CASES])
def test_evidence(rid,skill,prompt,memo,bad,good):
    for lines,wanted in [(bad,"triggered"),(good,"not_triggered"),(["unknown"],"not_assessable")]:
        r=assess_presentation(skill,prompt,memo,lines)
        assert status(r,rid)==wanted,(rid,lines,r)
        assert r["marking_effect"]=="none"
    assert status(assess_presentation("unrelated",prompt,memo,bad),rid)=="not_assessable"

def test_inventory():
    assert set(RULES)=={c[0] for c in CASES}
    assert set(RULES)<=set(catalogue())
