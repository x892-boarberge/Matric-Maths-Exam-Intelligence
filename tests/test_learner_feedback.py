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


@pytest.mark.parametrize("qid,wrong,mid", [
    ("2024_P1_Q3.3", ["r_n=3/128", "n=9"], "M_2024_P1_Q3_DIAMETER_RADIUS"),
    ("2025_P1_Q2.1.1", ["Equate adjacent differences", "T2-T1 = T3-T2", "t=5"], "M_SEQ_TYPE_CONFUSION"),
    ("2025_P1_Q2.1.3", ["a=8; r=-2", "S_inf=a/(1-r)", "S_inf=24"], "M_SEQ_INFINITY"),
    ("2025_P1_Q2.2.2", ["n=117-k", "S_n=n/2[2a+(n-1)d]", "k=22"], "M_SEQ_SIGMA_COUNT"),
])
def test_native_evidence_span_replays_confirmed_rule(qid, wrong, mid, monkeypatch):
    from tutor.diagnosis import diagnose
    from tutor.diagnosis_evidence_span import locate
    from tutor.drill import misconception_info
    monkeypatch.setenv("MATRICMATH_LLM_OFF", "1")
    a=founder_preview.historical_anchor(qid)
    lines=["My working", *wrong, "I am unsure"]
    d=diagnose(a.skill_id, "\n".join(lines), a.expected_answer, a.prompt,
               question_id=qid, learner_lines=lines)
    assert d.misconception_id==mid, d
    span=locate(qid,a.skill_id,a.prompt,lines,d)
    assert span and span["quote"]=="\n".join(lines[span["line_number"]-1:span["line_end"]])
    assert len(span["quote"])<len("\n".join(lines))
    r=f.build_feedback(a.prompt,a.expected_answer,lines,d,{},exact_answer=False,
                       complete=False,question_id=qid,skill_id=a.skill_id,info=misconception_info(mid))
    assert r["location_kind"]=="confirmed_evidence_span"
    assert r["status"]=="native_diagnosis"
    assert r["explanation"]==d.explanation
    # Changing the question context cannot inherit the prior diagnosis.
    assert locate("unrelated",a.skill_id,a.prompt,lines,d) is None


@pytest.mark.parametrize("qid", ["2024_P1_Q12.1", "2024_P1_Q12.2", "2024_P1_Q12.3",
                                "2025_P1_Q4.3", "2025_P1_Q4.5", "2025_P1_Q8.2.1"])
def test_real_variant_localized_existing_misconceptions(qid, monkeypatch):
    from tutor.variant_assessment import assess_variant
    from tutor.drill import misconception_info
    monkeypatch.setenv("MATRICMATH_LLM_OFF", "1")
    a=founder_preview.historical_anchor(qid)
    _,variants=founder_preview.selected_variants(a)
    v=next(v for v in variants if v.get("misconception_examples"))
    for example in v["misconception_examples"]:
        lines=example["working"]
        result=assess_variant(a,v,lines)
        d=result.diagnosis
        assert d.misconception_id==(example.get("expected_misconception_id") or example["misconception_id"])
        r=f.build_feedback(v["variant_question"],result.expected_answer,lines,d,result.marking,
                           exact_answer=result.answer_correct,complete=result.method_complete,
                           variant=True,info=misconception_info(d.misconception_id),
                           question_id=qid,skill_id=a.skill_id)
        assert r["location_kind"]=="confirmed_evidence_span"
        assert r["quote"]=="\n".join(lines[r["line_number"]-1:r["line_end"]])
    demonstration=v["demonstration"]
    correct=assess_variant(a,v,demonstration.splitlines() if isinstance(demonstration,str) else demonstration)
    assert correct.method_complete and correct.diagnosis.misconception_id is None


@pytest.mark.parametrize("latex,plain", [
    (r"r_{n}=\frac{3}{128}", "r_n=3/128"),
    (r"x=-\frac{3}{4}", "x=-3/4"),
    (r"x=\frac{-3}{4}", "x=-3/4"),
    (r"x=\frac{3}{6}", "x=3/6"),
    (r"x=\frac{3}{0}", "x=(3)/(0)"),
    (r"2\frac{3}{128}", "2(3)/(128)"),
    (r"r_n=5(1/2)^{n-1}", "r_n=5(1/2)^(n-1)"),
    (r"x^{4}", "x^4"),
    (r"x^{2x+1}", "x^(2x+1)"),
    (r"x=\frac{3}{4}\text{ or }x=\frac{-1}{2}", "x=3/4 or x=-1/2"),
])
def test_keyboard_transport_preserves_mathematical_notation(latex,plain):
    from tutor.drill import _latex_to_plain
    assert _latex_to_plain(latex)==plain


def test_keyboard_keeps_multiletter_subscript_label():
    from tutor.drill import _latex_to_plain
    assert _latex_to_plain(r"r_{target}=\frac{3}{128}")=="r_target=3/128"
