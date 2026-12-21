"""Executable contracts for precise, scope-bound learner feedback."""
import json
from types import SimpleNamespace
import pytest

from tutor import learner_feedback as f, founder_preview, v7_application
from tutor.presentation_assessment import assess_presentation

PROMPT = "Solve for x: (x+5)(x-2)=0"
EXPECTED = "x=-5 or x=2"

@pytest.mark.parametrize("lines,index,wrong,correction", [
    (["(x+5)(x-2)=0", "x=-2"], 2, "x = -2", "Add 2"),
    (["x+5=0", "x=5"], 2, "x = 5", "Subtract 5"),
    (["x=5 or x=-2"], 1, "x = -2", "Add 2"),
])
def test_observed_sign_error(lines,index,wrong,correction):
    r = f.root_feedback(PROMPT, EXPECTED, lines)
    assert r["status"] == "observed_error" and "Sign error" in r["heading"]
    assert r["line_number"] == index and r["quote"] == lines[index-1]
    assert wrong in r["explanation"] and correction in r["correction"]

def test_actual_variant_values_not_anchor_values():
    r = f.root_feedback("Solve for x: (x+7)(x-9)=0", "x=-7 or x=9", ["x=-9"])
    assert "x-9 = 0" in r["correction"] and "x = 9" in r["correction"]
    assert "x-2" not in r["correction"]

def test_valid_root_incomplete_not_sign_error():
    r=f.root_feedback(PROMPT, EXPECTED, ["x=2"])
    assert r["status"]=="incomplete" and r["heading"]=="Missing solution"
    assert f.root_feedback(PROMPT, EXPECTED, ["x=-5","x=2"]) is None

def test_unrelated_number_or_label_is_not_diagnosed():
    assert f.root_feedback("Find the distance.", "x=-5 or x=2", ["x=-2"]) is None
    assert f.root_feedback(PROMPT, EXPECTED, ["y=-2"]) is None
    assert f.root_feedback(PROMPT, EXPECTED, ["x=-2","x=-5 or x=2"]) is None
    assert f.root_feedback(PROMPT, EXPECTED, ["I think it is -2"]) is None

def test_extra_wrong_root_is_named():
    r=f.root_feedback(PROMPT, EXPECTED, ["x=2, x=3"])
    assert "x = 3" in r["explanation"] and r["quote"]=="x=2, x=3"

def test_rubric_absence_not_fabricated_first_error():
    d=SimpleNamespace(misconception_id=None)
    r=f.build_feedback("Determine the equation", "y=2x+1", ["y=3x"], d,
                       {"steps":[{"desc":"Substitute the gradient","match_status":"NOT_MATCHED"}]},
                       exact_answer=False, complete=False)
    assert r["status"]=="not_localized" and r["line_number"] is None
    assert "Substitute the gradient" in r["explanation"]

def test_unit_feedback_needs_measurement_context():
    r=assess_presentation("algebra.quadratic.solve",PROMPT,"2 m",["x=2"])
    assert not r["feedback"]
    assert all(a["status"]=="not_assessable" for a in r["assessments"]
               if a["rule_id"] in {"PR_GEN_011","PR_CHECK_009","PR_CALC_014"})
    real=assess_presentation("analytical_geom.distance","Find the length.","2 m",["2"])
    assert any(a["status"]=="triggered" for a in real["assessments"] if a["rule_id"]=="PR_GEN_011")

def test_llm_advisory_evidence_validation_and_offline(monkeypatch):
    captured={}
    monkeypatch.setattr(f.llm_config,"can_send",lambda task: False)
    def forbidden(*a,**kw):
        pytest.fail("offline must not call provider")
    monkeypatch.setattr(f.llm_transport,"post",forbidden)
    native={"status":"not_localized"}
    assert f.diagnosis_advisory(PROMPT,EXPECTED,["x=3"],native) is None
    monkeypatch.setattr(f.llm_config,"can_send",lambda task: True)
    def mock(url,key,payload,timeout,task):
        captured.update(payload)
        return {"model":"test-model","choices":[{"message":{"content":json.dumps(answer)}}]}
    monkeypatch.setattr(f.llm_transport,"post",mock)
    answer={"line":1,"quote":"x=3","explanation":"Check the substitution.","next_step":"Substitute x into both factors."}
    assert f.diagnosis_advisory(PROMPT,EXPECTED,["x=3"],native)["mathematical_authority"] is False
    assert PROMPT in captured["messages"][-1]["content"]
    answer["quote"]="invented work"
    assert f.diagnosis_advisory(PROMPT,EXPECTED,["x=3"],native) is None
    answer["quote"]="x=3"; answer["line"]=2
    assert f.diagnosis_advisory(PROMPT,EXPECTED,["x=3"],native) is None

def test_native_inline_question_responds_to_actual_factor():
    a=founder_preview.historical_anchor("2025_P1_Q1.1.1")
    note={"line":1,"latex":"(x+5)(x-2)=0","working":["(x+5)(x-2)=0"],"comment":"Why set each factor to zero?"}
    reply=v7_application.lesson_reply(a,"explore_first",[{"role":"user","content":note["comment"]}],notebook=note)
    assert "product can equal zero" in reply["text"] and "Which bracket" in reply["text"]
    assert not reply["assessment_eligible"]

def test_specific_question_transcription():
    assert v7_application.notebook_prompt("2025_P1_Q1.1.1","fallback") == "Solve for x: (x+5)(x-2)=0"


def test_arithmetic_error_is_specific_across_topics():
    r=f.arithmetic_feedback(["mean = sum/n","5+3=9","9/2=4.5"])
    assert r["line_number"]==2 and r["quote"]=="5+3=9"
    assert r["correction"]=="5 + 3 = 8."
    assert f.arithmetic_feedback(["5+3=9","5+3=8"]) is None
    assert f.arithmetic_feedback(["5/3=1.67","x=2"]) is None
