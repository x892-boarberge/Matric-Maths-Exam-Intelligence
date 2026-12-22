import json
from types import SimpleNamespace
import pytest

from scripts.stage_linked_ap_loan_review import PACKET, build, AP, LOAN, GRAPHS
from tests.test_v7_application import running, call  # establishes the launcher import path on Windows
from tutor import founder_preview, founder_candidate_review, linked_teaching, v7_application, v7_teaching


def test_candidate_packet_reproduces_independent_math_and_all_native_controls():
    actual=build()
    assert actual==json.loads(PACKET.read_text(encoding="utf-8"))
    assert sum(row["native_controls_passed"] for row in actual["pools"].values())==590
    assert sum(row["independent_maths_passed"] for row in actual["pools"].values())==110


@pytest.mark.parametrize("group",[AP,LOAN,GRAPHS])
def test_linked_families_are_exactly_ten_common_sets_only_in_founder_review(group):
    with founder_candidate_review.scope(True):
        selected=[founder_preview.selected_variants(founder_preview.historical_anchor(q)) for q in group]
    assert all(digest and len(items)==10 for digest,items in selected)
    assert len({tuple(v["variant_set_id"] for v in items) for _,items in selected})==1
    for q in group:
        assert founder_candidate_review.linked_candidate_review(founder_preview.historical_anchor(q))==(None,[])


@pytest.mark.parametrize("qid",["2025_P1_Q2.1.1","2025_P1_Q2.1.2","2025_P1_Q2.1.3",*AP,*LOAN])
def test_active_playbook_adapts_steps_to_variant(qid):
    anchor=founder_preview.historical_anchor(qid)
    with founder_candidate_review.scope(True):
        _,variants=founder_preview.selected_variants(anchor)
        item=variants[0];plan=v7_application.teaching_context(anchor,item) if hasattr(v7_application,"teaching_context") else v7_teaching.teaching_context(anchor,item)
    assert plan["playbook_found"]
    assert len(plan["explanations"])>=2
    assert all(step["explanation"] for step in plan["explanations"])
    if qid in LOAN:
        assert all("0.004833333333333333333333333" not in s["working"] for s in plan["explanations"])
    if qid in ("2025_P1_Q2.1.2","2025_P1_Q2.1.3","2025_P1_Q2.2.2","2025_P1_Q7.3.2"):
        assert plan["linked_guidance"]


def test_teacher_pedagogical_switches_and_shared_policy(tmp_path,monkeypatch):
    with running(tmp_path,monkeypatch,candidate_review=True) as server:
        _,q=call(server,"/next_question?question_id=2025_P1_Q2.1.2")
        for mode in ("explore_first","interactive_hybrid"):
            _,start=call(server,"/v7/classroom",{"session_id":q["session_id"],"mode":mode,"history":[{"role":"user","content":"I would find the common ratio first"}]})
            assert start["teaching_stage"]=="explore"
            assert "finding the common ratio" in start["text"].lower()
            _,helped=call(server,"/v7/classroom",{"session_id":q["session_id"],"mode":mode,"history":[{"role":"user","content":"Please explain, I am stuck"}]})
            assert helped["teaching_stage"]=="teach"
            assert helped["mode"]==mode and not helped["mathematical_authority"]
        assert linked_teaching.POLICIES["explore_first"]!=linked_teaching.POLICIES["interactive_hybrid"]


def test_diagram_bound_to_current_graph_variant_and_no_answer_labels(tmp_path,monkeypatch):
    with running(tmp_path,monkeypatch,candidate_review=True) as server:
        qid="2025_P1_Q5.1";_,options=call(server,f"/founder/variants?question_id={qid}")
        code,q=call(server,f"/next_question?question_id={qid}&variant_id={options[0]['variant_id']}")
        assert code==200
        code,d=call(server,"/v7/variant-diagram?session_id="+q["session_id"])
        assert code==200 and d["diagram"]["kind"]=="parabola_hyperbola"
        assert set(d["diagram"])=={"kind","h","k","a","b","x","y"}
        assert d["diagram"]["a"]*(d["diagram"]["x"]-d["diagram"]["h"])**2+d["diagram"]["k"]==pytest.approx(d["diagram"]["y"])
        assert call(server,"/v7/variant-diagram?session_id=stale")[0]==409


def test_sigma_count_legacy_fixture_and_variant_bound_are_both_preserved():
    from tutor.diagnosis import _diagnose_2025_p1_q2_work
    historical = _diagnose_2025_p1_q2_work("2025_P1_Q2.2.2", ["n=117-k", "k=22"])
    assert historical.misconception_id == "M_SEQ_SIGMA_COUNT"
    assert historical.explanation == ("Your term count leaves out one endpoint. From p=k through p=117 inclusive, "
                                      "the number of terms is 117-k+1 = 118-k.")
    for qid in ("2025_P1_Q2.2.2", "2025_P1_Q2.2.2_APEF_01"):
        prompt = "Given Σ_(p=k)^(42) (2p - 1) = 1715."
        bad = _diagnose_2025_p1_q2_work(qid, ["n=42-k", "k=9"], prompt)
        assert bad.misconception_id == "M_SEQ_SIGMA_COUNT"
        assert "43-k" in bad.explanation
        assert _diagnose_2025_p1_q2_work(qid, ["n=43-k", "k=9"], prompt) is None
        assert _diagnose_2025_p1_q2_work(qid, ["n=117-k", "k=9"], prompt) is None
        assert _diagnose_2025_p1_q2_work(qid, ["n=117-k", "k=9"], "Unparsed variant prompt") is None
    assert _diagnose_2025_p1_q2_work("2025_P1_Q2.2.2_APEF_01", ["n=117-k", "k=9"]) is None
