"""Source reconciliation, candidate verification, exact native diagnosis and marking."""
import json
from hashlib import sha256
from pathlib import Path
from types import SimpleNamespace
import pytest

from src.tutor import diagnosis, diagnosis_evidence_span
from src.tutor.exam_assessment import assess_exam
from src.tutor.founder_preview import historical_anchor, selected_variants
from src.tutor.statistical_work_evidence import MID
from src.tutor.step_grader import grade_steps
from scripts.stage_paper2_regression import stage, OUT, QID

def test_candidate_reproducible_and_remains_unapproved(monkeypatch):
    monkeypatch.setenv("MATRICMATH_LLM_OFF","1")
    payload,packet=stage()
    assert payload==(OUT/f"{QID}_pool.json").read_bytes()
    assert packet==json.loads((OUT/"review_packet.json").read_text())
    assert packet["candidate_count"]==10 and packet["native_behavioral_scenarios"]==180
    assert sha256(payload).hexdigest()==packet["candidate_sha256"]
    assert not packet["production_authorized"]
    assert selected_variants(historical_anchor(QID))==(None,[])

def test_source_mapping_and_mean_identity():
    a=historical_anchor(QID)
    assert "least squares regression line" in a.prompt and "EAG" not in a.prompt
    assert "34, 32, 40, 27" in a.prompt and "26, 21, 6, 20" in a.prompt
    b=historical_anchor("2024_P2_Q1.4")
    assert b.skill_id=="stats.mean" and "mean number of push-ups" in b.prompt
    assert assess_exam(b,["18.33"]).marking["steps"][0]["desc"]=="Mean number of push-ups"

@pytest.mark.parametrize("qid,work,marks",[(QID,"y=39.46-0.59x",3),("2024_P2_Q1.3","22.35",2)])
def test_official_answer_only_full_marks_not_full_method(qid,work,marks):
    a=historical_anchor(qid)
    result=assess_exam(a,[work])
    assert result.awarded==result.total==marks
    assert result.full_credit and not result.full_method
    assert result.marking["awarded_basis"]=="official_answer_only"
    assert any(s["match_status"]=="MEMO_ANSWER_ONLY" for s in result.marking["steps"])
    assert result.diagnosis.misconception_id is None
    assert grade_steps(qid,["999"])["awarded_marks"]<marks

@pytest.mark.parametrize("year",[2016,2025,2035])
def test_exact_coefficient_swap_and_no_keyword_or_final_only_diagnosis(year):
    prompt="Determine the least squares regression line."
    expected="y_hat=35.00-0.50x"
    work=["a=-0.50","b=35.00","y_hat=-0.50+35.00x"]
    qid=f"{year}_P2_Q1.1"
    def diagnose(lines):
        return diagnosis.diagnose("stats.regression.equation","\n".join(lines),expected,
                                  prompt,question_id=qid,learner_lines=lines)
    result=diagnose(work)
    assert result.misconception_id==MID
    span=diagnosis_evidence_span.locate(qid,"stats.regression.equation",prompt,work,result,expected=expected)
    assert span["quote"]=="\n".join(work) and span["line_number"]==1 and span["line_end"]==3
    assert diagnose([work[-1]]).misconception_id!=MID
    assert diagnose(["regression equation", "I am unsure"]).misconception_id!=MID
    assert diagnose(work+["a=35.00","b=-0.50",expected]).misconception_id is None


def test_corrected_q33_exact_fraction_chain_and_review_only():
    from src.tutor.founder_candidate_review import scope, q33_mathematics
    from copy import deepcopy
    qid="2024_P1_Q3.3"
    a=historical_anchor(qid)
    assert selected_variants(a)==(None,[])
    with scope(True):
        digest,items=selected_variants(a)
        assert digest and len(items)==10 and all(q33_mathematics(v) for v in items)
        sample=deepcopy(items[0])
        sample["demonstration"]=sample["demonstration"].replace("1/16 = (1/2)^4","1/1 = (1/2)^4")
        assert not q33_mathematics(sample)
    assert selected_variants(a)==(None,[])
