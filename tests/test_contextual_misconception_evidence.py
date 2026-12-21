"""Reconcile keyword labels with actual mathematical evidence, not presence."""
import json
from pathlib import Path
import pytest
from src.tutor.diagnosis import diagnose
from src.tutor.misconception_evidence import has_contextual_evidence
from src.tutor.variant_assessment import assess_variant
from types import SimpleNamespace

ROOT=Path(__file__).resolve().parents[1]

def item(qid):
    p=ROOT/"data/processed/tutor/variant_pools"/(qid+"_pool.json")
    raw=json.loads(p.read_bytes())
    return raw["variants"][0] if isinstance(raw,dict) else raw[0]


@pytest.mark.parametrize("qid,mid,bad,control", [
    ("2024_P2_Q2.3","M_BOXPLOT_RANGE_NOT_IQR",["Maximum=70; minimum=0","IQR=70-0=70"],["IQR=70"]),
    ("2024_P2_Q2.1","M_STAT_MEDIAN_POSITION",["N=40","Median=N/2=20"],["Median=20"]),
    ("2025_P2_Q2.1.1","M_STAT_CUMULATIVE_AS_FREQ",["The table is cumulative","total=18+43+61+69+73=264"],["264"]),
])
def test_evidence_on_real_candidate_and_future_exact_context(qid,mid,bad,control):
    variant=item(qid)
    prompt=variant["variant_question"];expected=variant["expected_answer"];skill=variant["skill_id"]
    for source in [qid, "2032_P2_Q5"]:
        p=SimpleNamespace(problem_id=source,skill_id=skill)
        assert has_contextual_evidence(mid,skill,prompt,expected,"\n".join(bad),bad)
        assert assess_variant(p,variant,bad).diagnosis.misconception_id==mid
        assert assess_variant(p,variant,control).diagnosis.misconception_id!=mid
        assert not has_contextual_evidence(mid,skill,prompt,expected,control[0],control)


def test_trig_and_geometry_require_explicit_working_not_keywords():
    assert has_contextual_evidence("M_TRIG_REDUCTION_SIGN","trig.reduction.simplify","Simplify sin(180°-x)","sin x","sin(180°-x)=-sin(x)")
    assert not has_contextual_evidence("M_TRIG_REDUCTION_SIGN","trig.reduction.simplify","Simplify sin(180°-x)","sin x","-sin(x)")
    assert has_contextual_evidence("M_AGEO_BRACKETS_NEG","analytical_geom.gradient","A(1;-3), B(5;7).","5/2","7-(-3)=4")
    assert not has_contextual_evidence("M_AGEO_BRACKETS_NEG","analytical_geom.gradient","A(1;-3), B(5;7).","5/2","7-(-3)=10")
