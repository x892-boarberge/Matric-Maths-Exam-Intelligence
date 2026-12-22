"""Executable cross-interface checks; mock provider transport, no live calls."""
import http.client
import json
import logging
import sqlite3
import subprocess
import sys
import threading
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import patch, Mock
from urllib.error import HTTPError

import pytest

from src.tutor import (llm_config as cfg, llm_transport as transport, llm_coach,
                       classroom_teacher, llm_caller, llm_diagnoser, llm_phraser,
                       meta_renderer, research_llm)
from src.tutor.n08_loader import load_n08_library

ROOT=Path(__file__).resolve().parents[1]
BEAM="cheaperinference/beam-contributor"
GLYPH="cheaperinference/glyph-cluster"
NEMOTRON="cheaperinference/nemotron-3.5-lightning-free"

@pytest.fixture
def configured(monkeypatch):
    # Isolate test env, never consume a real configured credential.
    import os
    for key in list(os.environ):
        if key.startswith("MATRICMATH_LLM_") or key in {"FREEAI_API_KEY","OPENAI_API_KEY","DEEPSEEK_API_KEY"}:
            monkeypatch.delenv(key,raising=False)
    monkeypatch.setenv("MATRICMATH_LLM_FREE_PROVIDER","freeai")
    monkeypatch.setenv("FREEAI_API_KEY","mock-free-token-not-real")
    monkeypatch.setenv("MATRICMATH_LLM_PREMIUM_PROVIDER","openai")
    monkeypatch.setenv("MATRICMATH_LLM_PREMIUM_KEY","mock-premium-token-not-real")
    monkeypatch.setenv("MATRICMATH_LLM_RESEARCH_PROVIDER","freeai")
    monkeypatch.setenv("MATRICMATH_LLM_RESEARCH_KEY","mock-research-token-not-real")
    transport._CALLS.clear()
    transport._FREEAI_BLOCKED.clear()
    meta_renderer._CACHE.clear()
    yield
    transport._CALLS.clear()
    transport._FREEAI_BLOCKED.clear()


def mock_response(payload,text,**extra):
    return {"model":payload["model"],"choices":[{"finish_reason":"stop","message":{"content":text}}],**extra}


@pytest.mark.parametrize("task,model",[
    ("conversation",BEAM),("classroom",BEAM),("inline",BEAM),("phrasing",BEAM),
    ("meta",BEAM),("diagnosis",GLYPH),("alternative",NEMOTRON)])
def test_free_task_routing(configured,task,model):
    assert cfg.get_model(task)==model
    assert cfg.get_url()==cfg.FREEAI and cfg.get_key()=="mock-free-token-not-real"
    with cfg.provider_scope("premium"):
        assert cfg.get_url()==cfg.OPENAI and cfg.get_model(task)=="gpt-4o-mini"
        assert cfg.get_key()=="mock-premium-token-not-real"
    assert cfg.get_model(task)==model


def test_explicit_research_separate_and_data_scoped(configured,monkeypatch):
    assert not cfg.can_send("research")
    with cfg.provider_scope("research"):
        assert cfg.get_model("research")==GLYPH
        assert cfg.get_key()=="mock-research-token-not-real"
        assert not cfg.can_send("research")
        with cfg.input_scope("synthetic"):
            assert cfg.can_send("research") and not cfg.can_send("classroom")
        monkeypatch.delenv("MATRICMATH_LLM_RESEARCH_KEY")
        assert not cfg.is_enabled("research")


def test_default_raw_data_block_and_explicit_approved_scope(configured,monkeypatch):
    assert not cfg.can_send("inline") and not cfg.can_send("diagnosis")
    assert cfg.can_send("phrasing",data_class="derived")
    assert not cfg.can_send("inline",data_class="derived")
    with cfg.input_scope("approved_learner"):
        assert not cfg.can_send("inline")
        monkeypatch.setenv("MATRICMATH_LLM_FREE_LEARNER_DATA_APPROVED","1")
        assert cfg.can_send("inline")
    assert not cfg.can_send("inline") # no client request can opt itself in
    with cfg.input_scope("synthetic"):
        assert cfg.can_send("inline")
    assert not cfg.can_send("inline")


def test_named_provider_wrong_endpoint_and_billing_fail_closed(configured,monkeypatch):
    monkeypatch.setenv("MATRICMATH_LLM_FREE_URL","https://unrelated.example/steal")
    assert not cfg.is_enabled("inline")
    monkeypatch.delenv("MATRICMATH_LLM_FREE_URL")
    monkeypatch.setenv("MATRICMATH_LLM_FREE_PROVIDER","deepseek")
    monkeypatch.setenv("DEEPSEEK_API_KEY","mock-deepseek-token")
    assert not cfg.is_enabled("inline")
    monkeypatch.setenv("MATRICMATH_LLM_FREE_ALLOW_BILLED_PROVIDER","1")
    assert cfg.is_enabled("inline")
    assert cfg.get_url()==cfg.DEEPSEEK and cfg.get_key()=="mock-deepseek-token"


def test_application_classroom_inline_diag_alternative_and_research_flow(configured):
    mid=next(iter(load_n08_library().by_misconception))
    observed=[]
    def provider(url,key,payload,timeout):
        observed.append((url,key,payload))
        if payload["model"]==GLYPH:
            text=json.dumps({"misconception_id":mid,"evidence":"x=2"})
        else:
            text="Can you explain what that operation changes?"
        return mock_response(payload,text)
    with patch.object(transport,"request_json",side_effect=provider):
        # Unapproved raw data never reaches transport.
        assert llm_coach.ask_tanaka("private details")["source"]=="native_fallback"
        assert classroom_teacher.classroom_reply([{"role":"user","content":"private details"}])["source"]=="native_fallback"
        assert llm_diagnoser.diagnose_unknown("future.math","x=2","9") is None
        assert not observed
        with cfg.input_scope("synthetic"):
            assert classroom_teacher.classroom_reply([{"role":"user","content":"Why split into factors?"}])["source"]=="llm_advisory"
            assert llm_coach.ask_tanaka("# Why this step?")["source"]=="llm_advisory"
            assert llm_coach.inline_advice("I tried completing the square",intent="alternative_method")["assessment_eligible"] is False
            assert llm_diagnoser.diagnose_unknown("future.math","x=2","9").misconception_id==mid
            assert llm_caller.converse_turn([{"role":"user","content":"explain"}],"coach")["error"] is None
    assert [x[2]["model"] for x in observed]==[BEAM,BEAM,NEMOTRON,GLYPH,BEAM]
    assert all(x[1]=="mock-free-token-not-real" for x in observed)
    with cfg.provider_scope("research"),cfg.input_scope("synthetic"),patch.object(
        transport,"request_json",side_effect=lambda u,k,p,t:mock_response(p,json.dumps({"checks":["CHECK_PARTICIPATION"]}))
    ) as call:
        result=research_llm.suggest_checks(scenario="outcome_dependent_missing",evidence_classification="fragile",
                                           n_schools=20,n_observed=800,n_eligible=1000)
        assert result["native_classification"]=="fragile" and result["effect_claim_authorized"] is False
        assert call.call_args.args[1]=="mock-research-token-not-real"
        assert call.call_args.args[2]["model"]==GLYPH


def test_phraser_and_meta_only_derived_no_learner_text(configured):
    observed=[]
    def mock(u,k,p,t):
        observed.append(p)
        return mock_response(p,"What is your next step?")
    d=SimpleNamespace(error_type=SimpleNamespace(value="procedural"),misconception_id="M_TEST")
    ctx={"problem":SimpleNamespace(skill_id="algebra",prompt="PRIVATE_QUESTION"),
         "diagnosis":d,"learner_response":"PRIVATE_LEARNER_DATA","specific_hint":"Check the sign.",
         "action_type":SimpleNamespace(value="GIVE_HINT")}
    with patch.object(transport,"request_json",side_effect=mock):
        phrasing=llm_phraser.phrase_response(ctx)
        meta_renderer.render_meta_response("frustrated","PRIVATE_LEARNER_DATA",learner_id="PRIVATE_LEARNER_ID")
    assert len(observed)==2
    assert all("PRIVATE_" not in json.dumps(p) and p["model"]==BEAM for p in observed)
    assert phrasing == "Check the sign. What is your next step?"


def test_no_substituted_or_truncated_model_response_delivered(configured):
    with cfg.input_scope("synthetic"):
        for data in ({"model":NEMOTRON,"choices":[{"finish_reason":"stop","message":{"content":"wrong"}}]},
                     {"model":BEAM,"choices":[{"finish_reason":"length","message":{"content":"partial"}}]},
                     {"model":BEAM,"choices":[{"finish_reason":"stop","message":{"content":""}}]}):
            with patch.object(transport,"request_json",return_value=data):
                assert llm_coach.ask_tanaka("help")["source"]=="native_fallback"


def test_budget_guard_unexpected_charge_and_credential_safe_logs(configured,caplog):
    with cfg.input_scope("synthetic"),caplog.at_level(logging.INFO,logger="methodmarker.llm"):
        with patch.object(transport,"request_json",side_effect=lambda u,k,p,t:mock_response(p,"Can you show one step?",cost=.01)) as call:
            assert llm_coach.ask_tanaka("private-message")["source"]=="native_fallback"
            assert llm_coach.ask_tanaka("private-message")["source"]=="native_fallback"
            call.assert_called_once()
        assert "mock-free-token-not-real" not in caplog.text and "private-message" not in caplog.text


def test_quota_and_hard_off_do_not_escalate_to_other_provider(configured,monkeypatch):
    monkeypatch.setenv("MATRICMATH_LLM_FREE_MAX_CALLS","1")
    with cfg.input_scope("synthetic"),patch.object(transport,"request_json",side_effect=lambda u,k,p,t:mock_response(p,"Can you show that step?")) as call:
        assert llm_coach.ask_tanaka("help")["source"]=="llm_advisory"
        assert llm_coach.ask_tanaka("help")["source"]=="native_fallback"
        monkeypatch.setenv("MATRICMATH_LLM_OFF","1")
        assert llm_coach.ask_tanaka("help")["source"]=="native_fallback"
        call.assert_called_once()


def test_transport_will_not_redirect_and_rejects_known_secret_in_payload(configured):
    handler=transport.NoRedirect()
    assert handler.redirect_request(None,None,302,"redirect",{}, "https://other.example") is None
    with patch("urllib.request.build_opener") as opener:
        with pytest.raises(ValueError,match="credential_in_payload"):
            transport.request_json(cfg.FREEAI,cfg.get_key(),{"message":cfg.get_key()},10)
        opener.assert_not_called()


def test_research_model_cannot_change_classification(configured):
    with cfg.provider_scope("research"),cfg.input_scope("synthetic"),patch.object(transport,"request_json",side_effect=lambda u,k,p,t:mock_response(p,json.dumps({"checks":["CHECK_POWER"],"native_classification":"credible"}))):
        assert research_llm.suggest_checks(scenario="random_missing",evidence_classification="fragile",n_schools=5,n_observed=80,n_eligible=100) is None


@pytest.mark.parametrize("synthetic",[False,True])
def test_local_http_ask_classroom_no_grade_or_client_entitlement(configured,tmp_path,synthetic,monkeypatch):
    from src.tutor import drill_server
    from tutor import llm_transport as server_transport
    server_transport._CALLS.clear()
    server_transport._FREEAI_BLOCKED.clear()
    db=tmp_path/"learners.db"
    migration=subprocess.run([sys.executable,str(ROOT/"scripts/migrate_schema.py"),
                              "--database",str(db),"--create-database"],capture_output=True,text=True,timeout=30,cwd=ROOT)
    assert migration.returncode==0,migration.stderr
    server=drill_server.create_server("127.0.0.1",0,store_path=db,synthetic_llm=synthetic)
    thread=threading.Thread(target=server.serve_forever,daemon=True);thread.start()
    try:
        def send(route,body,headers=None):
            c=http.client.HTTPConnection("127.0.0.1",server.server_port,timeout=10)
            try:
                c.request("POST",route,json.dumps(body),{"Content-Type":"application/json",**(headers or {})})
                r=c.getresponse()
                return r.status,json.loads(r.read())
            finally: c.close()
        with patch.object(server_transport,"request_json",side_effect=lambda u,k,p,t:mock_response(p,"Which rule applies here?")) as call:
            code,res=send("/ask",{"message":"Why is the sign important?","working":["x=2"]})
            assert code==200 and res["assessment_eligible"] is False
            assert res["source"]==("llm_advisory" if synthetic else "native_fallback")
            code,cls=send("/classroom",{"history":[{"role":"user","content":"Explain factorisation."}]})
            assert code==200 and cls["assessment_eligible"] is False
            assert cls["source"]==("llm_advisory" if synthetic else "native_fallback")
            assert send("/ask",{"message":"x","tier":"premium"})[0]==400
            assert send("/ask",{"message":"x"},{"Origin":"https://other.example"})[0]==403
            assert call.call_count==(2 if synthetic else 0)
        with sqlite3.connect(db) as conn:
            assert conn.execute("SELECT COUNT(*) FROM attempt").fetchone()[0]==0
    finally:
        server.shutdown();thread.join(timeout=10);server.server_close();server.tutor_store.close()

def test_premium_real_path_uses_only_isolated_key(configured):
    seen=[]
    def model(u,k,p,t):
        seen.append((u,k,p["model"]))
        return mock_response(p,"Which mathematical rule applies here?")
    with cfg.provider_scope("premium"),cfg.input_scope("synthetic"),patch.object(transport,"request_json",side_effect=model):
        assert llm_coach.ask_tanaka("How do I begin?")["source"]=="llm_advisory"
    assert seen==[(cfg.OPENAI,"mock-premium-token-not-real","gpt-4o-mini")]


def test_variant_inline_comment_uses_variant_not_anchor_and_does_not_mark(configured,tmp_path):
    from src.tutor.learner_store import open_production_store
    from src.tutor.conversation import capture_question
    db=tmp_path/"variant.db"
    process=subprocess.run([sys.executable,str(ROOT/"scripts/migrate_schema.py"),"--database",str(db),"--create-database"],
                           cwd=ROOT,capture_output=True,text=True,timeout=30)
    assert process.returncode==0,process.stderr
    store=open_production_store(db)
    try:
        store.load_learner("synthetic-only")
        store.start_session("synthetic-only","algebra.quadratic.solve",session_id="session")
        seen=[]
        def mock(u,k,p,t):
            seen.append(p)
            return mock_response(p,"Which value would make the denominator zero?")
        with cfg.input_scope("synthetic"),patch.object(transport,"request_json",side_effect=mock):
            event=capture_question(store,"synthetic-only","session","algebra.quadratic.solve",
                                    "2025_P1_Q1.1.1","# Why is this excluded?",working=["x!=7"],
                                    item_prompt="Solve (x^2-49)/(x-7)=14.",is_variant=True)
        assert event["answer_source"]=="llm" and event["classifier_source"]=="rule"
        assert len(seen)==1 and "Solve (x^2-49)/(x-7)=14." in seen[0]["messages"][1]["content"]
        assert "synthetic-only" not in json.dumps(seen)
        assert store.conn.execute("SELECT COUNT(*) FROM attempt").fetchone()[0]==0
    finally:
        store.close()

def test_task_specific_freeai_deadlines_and_safe_failure_reason(configured,monkeypatch,caplog):
    assert cfg.get_timeout("classroom")==25
    assert cfg.get_timeout("diagnosis")==45
    assert cfg.get_timeout("alternative")==45
    monkeypatch.setenv("MATRICMATH_LLM_FREE_DIAGNOSIS_TIMEOUT","999")
    assert cfg.get_timeout("diagnosis")==60
    monkeypatch.setenv("MATRICMATH_LLM_FREE_DIAGNOSIS_TIMEOUT","nan")
    assert cfg.get_timeout("diagnosis")==45
    with cfg.input_scope("synthetic"),caplog.at_level(logging.INFO,logger="methodmarker.llm"):
        with patch.object(transport,"request_json",side_effect=TimeoutError("mock-free-token-not-real")):
            assert llm_coach.ask_tanaka("help")["source"]=="native_fallback"
        assert "reason=timeout" in caplog.text
        assert "mock-free-token-not-real" not in caplog.text
        with patch.object(transport,"request_json",return_value={"model":NEMOTRON}):
            assert llm_coach.ask_tanaka("help")["source"]=="native_fallback"
        assert "reason=requested_model_not_confirmed" in caplog.text


def test_shortlisted_substitution_is_only_opt_in_synthetic_classroom(configured,monkeypatch,caplog):
    monkeypatch.setenv("MATRICMATH_LLM_FREE_ALLOW_CLASSROOM_MODEL_SUBSTITUTION","1")
    history=[{"role":"user","content":"Please explain the rule."}]
    def alternate(url,key,payload,timeout):
        return mock_response(payload,"Subtract 5 from both sides of the factor equation.",model=GLYPH)
    with caplog.at_level(logging.INFO,logger="methodmarker.llm"), cfg.input_scope("synthetic"),patch.object(transport,"request_json",side_effect=alternate):
        assert classroom_teacher.classroom_reply(history)["source"]=="llm_advisory"
        assert "reason=accepted_shortlisted_substitute" in caplog.text
        # Same response is rejected for other tasks and non-shortlisted models.
        with pytest.raises(transport.LLMUnavailable):
            transport.post(cfg.get_url(),cfg.get_key(),{"model":cfg.get_model("alternative")},10,task="alternative")
    with cfg.input_scope("synthetic"),patch.object(transport,"request_json",side_effect=lambda u,k,p,t:mock_response(p,"text",model="unknown/model")):
        assert classroom_teacher.classroom_reply(history)["source"]=="native_fallback"


def test_safe_exception_reason_not_provider_text(configured):
    from urllib.error import HTTPError
    with cfg.input_scope("synthetic"), patch.object(transport,"request_json",side_effect=HTTPError("https://example.invalid",401,"private server payload",{},None)):
        with pytest.raises(transport.LLMUnavailable) as exc:
            transport.post(cfg.get_url(),cfg.get_key(),{"model":cfg.get_model("classroom")},10,task="classroom")
        assert exc.value.reason=="authentication"
        assert str(exc.value)=="provider_unavailable"


@pytest.mark.parametrize("task,short_name",[
    ("classroom","beam-contributor"),("inline","beam-contributor"),
    ("diagnosis","glyph-cluster"),("alternative","nemotron-3.5-lightning-free"),
    ("research","glyph-cluster"),
])
def test_observed_freeai_short_model_identity(configured,task,short_name,caplog):
    from contextlib import nullcontext
    tier=cfg.provider_scope("research") if task=="research" else nullcontext()
    with tier,cfg.input_scope("synthetic"),caplog.at_level(logging.INFO,logger="methodmarker.llm"):
        with patch.object(transport,"request_json",side_effect=lambda u,k,p,t:mock_response(p,"Synthetic response",model=short_name)):
            result=transport.post(cfg.get_url(),cfg.get_key(),{"model":cfg.get_model(task)},10,task=task)
        assert result["model"]==short_name
        assert cfg.response_model_matches(cfg.get_model(task),short_name)
        assert "reason=accepted" in caplog.text
        assert "returned="+short_name in caplog.text


def test_model_alias_never_licenses_unknown_namespace_or_wrong_diagnosis(configured,monkeypatch):
    monkeypatch.setenv("MATRICMATH_LLM_FREE_ALLOW_CLASSROOM_MODEL_SUBSTITUTION","1")
    with cfg.input_scope("synthetic"):
        for task,actual in [("classroom","unknown/beam-contributor"),("diagnosis","nemotron-3.5-lightning-free")]:
            with patch.object(transport,"request_json",side_effect=lambda u,k,p,t:mock_response(p,"Synthetic response",model=actual)):
                with pytest.raises(transport.LLMUnavailable) as failed:
                    transport.post(cfg.get_url(),cfg.get_key(),{"model":cfg.get_model(task)},10,task=task)
                assert failed.value.reason=="requested_model_not_confirmed"
