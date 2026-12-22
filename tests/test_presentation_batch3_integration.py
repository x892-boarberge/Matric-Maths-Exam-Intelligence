"""Catalogue-specific observable evidence and controls, independent of exam year."""
import pytest
from src.tutor.presentation_assessment import assess_presentation, catalogue, SUPPORTED_RULES
from src.tutor.presentation_batch3 import RULES

CASES = [
    ("PR_ALG_006","algebra.inequality","Solve the inequality in interval notation.","x<2",["x<2"],["(-inf;2)"]),
    ("PR_ALG_012","algebra.equation","Solve for x.","x=3",["Square both sides","x=3 or x=-3"],["Square both sides","x=3"]),
    ("PR_ALG_018","algebra.simultaneous","Solve simultaneously. Label the equations.","x=2;y=3",["x+y=5","x-y=-1"],["(1) x+y=5","(2) x-y=-1"]),
    ("PR_SEQ_006","sequences.gp","State the condition for convergence.","-1<r<1",["r<1"],["|r|<1"]),
    ("PR_SEQ_008","sequences.sigma","Expand the sigma sum.","2+4+6",["Σ"],["2+4+6"]),
    ("PR_SEQ_011","sequences.gp","Calculate the sum to infinity.","S_inf=a/(1-r)",["S_n=a(1-r^n)/(1-r)"],["S_inf=a/(1-r)"]),
    ("PR_SEQ_014","sequences.recursive","Find the recursive formula.","T_1=2; T_(n+1)=T_n+3",["T_(n+1)=T_n+3"],["T_1=2","T_(n+1)=T_n+3"]),
    ("PR_FUNC_003","functions.generic","Give the coordinates of the intercept.","(0;3)",["3"],["(0;3)"]),
    ("PR_FUNC_013","functions.hyperbola","Name the asymptote.","vertical x=2",["x=2"],["vertical x=2"]),
    ("PR_FIN_003","finance.compound","12% per annum compounded monthly.","A=112",["i=0.12"],["i=0.01"]),
    ("PR_CALC_003","calculus.derivative","Determine the derivative.","f'(x)=2x",["2x"],["f'(x)=2x"]),
    ("PR_CALC_005","calculus.turning","State the nature of the turning point.","local maximum",["(2;3)"],["local maximum"]),
    ("PR_CALC_007","calculus.concavity","State concavity.","concave up",["f''(x)>0"],["concave up"]),
    ("PR_PROB_005","probability.events","Justify that A and B are mutually exclusive.","P(A and B)=0",["mutually exclusive"],["P(A and B)=0"]),
    ("PR_AGEO_009","analytical_geom.line","Give equation of line in the form y=mx+c.","y=2x+1",["2x-y+1=0"],["y=2x+1"]),
    ("PR_TRIG_005","trig.solve","Solve for x in 0°≤x≤90°.","x=30°",["x=30° or x=150°"],["x=30°"]),
    ("PR_STAT_002","statistics.regression","Give regression coefficients correct to 2 decimal places.","a=1.20;b=2.30",["a=1.2;b=2.30"],["a=1.20;b=2.30"]),
    ("PR_STAT_003","statistics.regression","Give regression in form y=a+bx.","y=1+2x",["y=2x+1"],["y=1+2x"]),
    ("PR_STAT_004","statistics.correlation","Interpret the correlation.","strong positive",["positive"],["strong positive"]),
    ("PR_CHECK_002","algebra","Show that x=3.","x=3",["x=4"],["x=3"]),
    ("PR_CHECK_007","algebra","Solve for x.","x=3",["Square both sides","x=3 or x=-3"],["Square both sides","x=3"]),
    ("PR_CHECK_010","arithmetic","Calculate.","8",["5+3=9"],["5+3=8"]),
    ("PR_DBE_004","algebra","Solve for x: (x+5)(x-2)=0.","x=-5 or x=2",["x-2=0","x=-2"],["x=2 or x=-5"]),
    ("PR_DBE_005","algebra","Solve for x: (x+5)(x-2)=0.","x=-5 or x=2",["x=2"],["x=2 or x=-5"]),
]

def status(result, rule):
    return next(a["status"] for a in result["assessments"] if a["rule_id"] == rule)

@pytest.mark.parametrize("rid,skill,prompt,memo,bad,good", CASES)
def test_three_state_evidence(rid,skill,prompt,memo,bad,good):
    for work,wanted in [(bad,"triggered"),(good,"not_triggered"),(["unknown"],"not_assessable")]:
        r=assess_presentation(skill,prompt,memo,work)
        assert status(r,rid)==wanted
        assert r["marking_effect"]=="none"
        if wanted=="triggered":
            assert catalogue()[rid]["advice"] in r["feedback"] or rid=="PR_CHECK_007"
    assert rid in catalogue()

def test_inventory_and_overlap():
    assert set(RULES)=={c[0] for c in CASES}
    assert len(set(SUPPORTED_RULES))==70
    r=assess_presentation("algebra","Solve for x.","x=3",["Square both sides","x=3 or x=-3"])
    assert status(r,"PR_ALG_012")==status(r,"PR_CHECK_007")=="triggered"
    assert len(r["feedback"])==1
    assert r["other_rules_not_assessed"]==140

def test_no_diagnosis_from_bare_numbers_unrelated_context():
    r=assess_presentation("algebra","Solve for x.","x=2",["2"])
    assert not r["feedback"]
    assert status(r,"PR_DBE_004")=="not_assessable"

def test_corrected_arithmetic_not_flagged():
    r=assess_presentation("arithmetic","Calculate.","8",["5+3=9","5+3=8"])
    assert status(r,"PR_CHECK_010")=="not_triggered"

def test_regression_precision_reads_actual_variant_work_not_just_final_line():
    prompt="Determine the least-squares line y_hat=a+bx, giving a and b to two decimal places."
    memo="y_hat=35.00 - 0.50x"
    for lines,expected in [
        (["a=35.0","b=-0.5",memo],"triggered"),
        (["a=35.00","b=-0.50",memo],"not_triggered"),
        ([memo],"not_assessable"),
    ]:
        result=assess_presentation("stats.regression.equation",prompt,memo,lines)
        assert status(result,"PR_STAT_002")==expected
