"""Each new catalogue ID: positive, legitimate control, abstention."""
import json
import pytest
from src.tutor.presentation_assessment import assess_presentation, catalogue, SUPPORTED_RULES
from src.tutor.presentation_batch2 import RULES
from src.tutor.schemas import LearnerState, Problem
from src.tutor.tutor_engine import TutorEngine

CASES = [
    ("PR_CHECK_004", "finance.compound", "Calculate the amount.", "A=R12.30", ["R12.3"], ["R12.30"]),
    ("PR_GEN_011", "analytical_geom.distance", "Find the length in cm.", "5 cm", ["5"], ["5 cm"]),
    ("PR_CALC_014", "calculus.optimization", "Find the maximum area.", "5 cm²", ["5"], ["5 cm²"]),
    ("PR_CHECK_009", "analytical_geom.distance", "Find the length in cm.", "5 cm", ["5"], ["5 cm"]),
    ("PR_FUNC_002", "functions.hyperbola.asymptotes", "Write down the asymptote.", "x=2", ["2"], ["x=2"]),
    ("PR_TRIG_014", "trig.solve", "Determine the angle.", "30°", ["30"], ["30°"]),
    ("PR_TRIG_008", "trig.graph", "Calculate the period.", "180°", ["0≤x≤180"], ["180°"]),
    ("PR_PROB_013", "probability.set", "Calculate the probability as a fraction.", "1/2", ["0.5"], ["1/2"]),
    ("PR_ALG_005", "algebra.inequality", "Solve the inequality.", "x<-1 or x>3", ["x<-1 and x>3"], ["x<-1 or x>3"]),
    ("PR_SEQ_002", "sequences.ap.general_term", "Find the general term.", "T_n=2n+3", ["2n+3"], ["T_n=2n+3"]),
    ("PR_DBE_009", "algebra.surd", "Leave your answer in surd form.", "2sqrt(2)", ["2.828"], ["2sqrt(2)"]),
    ("PR_ALG_013", "algebra.surd", "Simplify the surd.", "5sqrt(2)", ["sqrt(50)"], ["5sqrt(2)"]),
    ("PR_AGEO_015", "analytical_geom.distance", "Find the exact distance.", "5sqrt(2)", ["sqrt(50)"], ["5sqrt(2)"]),
    ("PR_FUNC_001", "functions.generic", "State the domain and range.", "Domain: R; Range: y≥0", ["Domain: R; Range: y≥0"], ["Domain: R", "Range: y≥0"]),
]

def st(evidence, rid):
    return next(a["status"] for a in evidence["assessments"] if a["rule_id"] == rid)


@pytest.mark.parametrize("rid,skill,prompt,memo,bad,good", CASES)
def test_three_states_and_exact_catalogue(rid, skill, prompt, memo, bad, good):
    for lines, want in [(bad, "triggered"), (good, "not_triggered"), (["unknown"], "not_assessable")]:
        outcome=assess_presentation(skill,prompt,memo,lines)
        assert st(outcome,rid)==want
        assert outcome["marking_effect"]=="none"
    assert rid in catalogue()
    assert st(assess_presentation("unrelated", "Solve x=2", "x=2", bad),rid)=="not_assessable"


def test_full_catalogue_count_and_no_duplicate_feedback():
    assert set(RULES)=={c[0] for c in CASES}
    assert len(catalogue()) == 210 and len(SUPPORTED_RULES) == 70
    money=assess_presentation("finance.compound","Calculate amount.","R12.30",["R12.3"])
    assert st(money,"PR_FIN_009")==st(money,"PR_CHECK_004")=="triggered"
    assert len(money["feedback"])==1
    units=assess_presentation("calculus.optimization","Area in cm².","5 cm²",["5"])
    assert all(st(units,r)=="triggered" for r in ("PR_GEN_011","PR_CALC_014","PR_CHECK_009"))
    assert len(units["feedback"])==1


@pytest.mark.parametrize("year", [2016,2025,2035])
def test_batch_tanaka_action_preserves_math_and_future_paper(year):
    p=Problem(f"{year}_P1_Q1","finance.compound","Finance","","","Calculate amount.","R12.30")
    engine=TutorEngine(use_llm_phraser=False)
    out=engine.step(LearnerState("synthetic",p.skill_id),p,"R12.3")
    assert st(out.presentation,"PR_CHECK_004")=="triggered"
    assert out.tutor_message.count(catalogue()["PR_FIN_009"]["advice"])==1
    from unittest.mock import patch
    with patch("src.tutor.tutor_engine.assess_presentation",
               return_value={"assessments": [], "feedback": [], "marking_effect": "none"}):
        control=engine.step(LearnerState("synthetic",p.skill_id),p,"R12.3")
    assert out.diagnosis==control.diagnosis
    assert out.action==control.action
    assert out.next_state.mastery_state==control.next_state.mastery_state


def test_fraction_reduction_and_ambiguity():
    p=assess_presentation("probability","Calculate the probability.","1/2",["4/8"])
    assert st(p,"PR_PROB_013")=="triggered"
    p=assess_presentation("probability","Calculate the probability as a fraction or as a decimal.","1/2",["1/2"])
    assert st(p,"PR_PROB_013")=="not_assessable"
    p=assess_presentation("trig.period","Find the period.","180°",["[0;180]"])
    assert st(p,"PR_TRIG_008")=="triggered"
