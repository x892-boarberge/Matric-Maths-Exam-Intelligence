"""Loopback rehearsal contracts; no external calls or learner data."""
from contextlib import contextmanager
import http.client
import json
import threading

import pytest

from src.tutor import drill_server
from tutor import founder_preview, llm_config, schema_migrations, llm_coach, research_llm


@contextmanager
def running(tmp_path, monkeypatch, *, llm=False, tier="free"):
    db = tmp_path / "founder.db"
    schema_migrations.create_fresh_database(db)
    monkeypatch.setenv("MATRICMATH_LLM_OFF", "0" if llm else "1")
    server = drill_server.create_server(port=0, store_path=db,
        learner_id="founder-only", founder_preview=True,
        synthetic_llm=llm, provider_tier=tier)
    t = threading.Thread(target=server.serve_forever, daemon=True)
    t.start()
    try:
        yield server
    finally:
        server.shutdown()
        t.join(5)
        server.server_close()
        server.tutor_store.close()


def request(server, path, payload=None, *, origin=True, host=None):
    address = f"127.0.0.1:{server.server_port}"
    headers = {"Host": host or address}
    if origin:
        headers["Origin"] = "http://" + address
    c = http.client.HTTPConnection("127.0.0.1", server.server_port, timeout=30)
    try:
        c.request("GET" if payload is None else "POST", path,
                  body=None if payload is None else json.dumps(payload),
                  headers={**headers, "Content-Type": "application/json"})
        r = c.getresponse()
        value = r.read()
        return r.status, json.loads(value) if "application/json" in r.getheader("Content-Type", "") else value if "application/pdf" in r.getheader("Content-Type", "") else value.decode()
    finally:
        c.close()


def test_founder_historical_catalogue_and_exact_question_selection(tmp_path, monkeypatch):
    with running(tmp_path, monkeypatch) as s:
        assert request(s, "/founder")[0] == 200
        code, papers = request(s, "/founder/papers")
        assert code == 200 and len(papers) == 24
        code, rows = request(s, "/founder/questions?paper=2025_P1")
        assert code == 200
        ids = [r["question_id"] for r in rows]
        assert "2025_P1_Q7.2" in ids and len(ids) == len(set(ids))
        assert all("expected_answer" not in r for r in rows)
        assert request(s, "/founder/questions?paper=bad")[0] == 400
        code, anchor = request(s, "/next_question?question_id=2025_P1_Q7.2")
        assert code == 200 and anchor["problem_id"] == "2025_P1_Q7.2"
        assert anchor["founder_preview"] is True
        assert request(s, "/keyboard_preview.html")[0] == 200
        assert request(s, "/next_question?question_id=2025_P1_Q404.9")[0] == 404
        code, next_anchor = request(s, "/next_question?question_id=2025_P1_Q1.1.1")
        assert code == 200
        code, pdf = request(s, "/founder/exam?paper=2025_P1")
        assert code == 200 and pdf.startswith(b"%PDF-")
        assert request(s, "/founder/exam?paper=../bad")[0] == 400
        code, grade = request(s, "/grade", {"session_id":next_anchor["session_id"],
            "learner_lines_latex":["(x+5)(x-2)=0", "x=-5 or x=2"],
            "attempt_id":"founder-test-historical"})
        assert code == 200 and grade["match"] == "MATCH"
        assert s.tutor_store.conn.execute("SELECT COUNT(*) FROM attempt WHERE learner_id=?",
                                          ("founder-only",)).fetchone()[0] == 1
        assert request(s, "/grade", {"session_id":anchor["session_id"],
                                      "learner_lines_latex":["x=2"]})[0] == 409
        assert request(s, "/ask", {"message":"why?"})[0] == 409


def test_baseline_config_and_no_model_transport(tmp_path, monkeypatch):
    monkeypatch.setenv("MATRICMATH_LLM_FREE_PROVIDER", "freeai")
    monkeypatch.setenv("MATRICMATH_LLM_FREE_KEY", "dummy-token")
    monkeypatch.setenv("MATRICMATH_LLM_RESEARCH_PROVIDER", "freeai")
    monkeypatch.setenv("MATRICMATH_LLM_RESEARCH_KEY", "dummy-token")
    # Second mechanism: count any attempt to invoke the network transport in the
    # real coaching or research adapters, even though configured credentials exist.
    calls=[]
    def trap(*a, **kw):
        calls.append(True)
        raise AssertionError("disabled preview invoked external transport")
    monkeypatch.setattr(llm_coach, "_post", trap)
    monkeypatch.setattr(research_llm, "_post", trap)
    with running(tmp_path, monkeypatch) as s:
        code, state = request(s, "/founder/status")
        assert code==200 and state["hard_off"] and not state["coaching_configured"]
        assert not state["research_configured"] and not state["real_learner_data_allowed"]
        _, anchor = request(s, "/next_question?question_id=2025_P1_Q1.1.1")
        code, answer = request(s, "/ask", {"session_id":anchor["session_id"],"message":"How do I start?"})
        assert code == 200 and answer.get("source") != "llm_advisory"
        code, advice = request(s, "/founder/research/checks", {"scenario":"complete",
            "evidence_classification":"fragile","n_schools":10,"n_observed":80,"n_eligible":100})
        assert code==200 and advice=={"advice":None,"effect_claim_authorized":False}
        assert not calls


def test_research_read_only_and_origin_protection(tmp_path, monkeypatch):
    with running(tmp_path, monkeypatch) as s:
        _, data = request(s, "/founder/research")
        assert data["synthetic_only"] and not data["production_approved"]
        assert not data["real_effectiveness_established"] and len(data["studies"]) == 9
        assert all(data["source_revision"] in i["report"] for i in data["studies"])
        assert request(s, "/founder", host="attacker.invalid")[0] == 403
        assert request(s, "/founder/research/checks", {}, origin=False)[0] == 403
        assert request(s, "/founder/research/checks", {"learner_name":"not allowed"})[0] == 400


def test_premium_scope_server_controlled(tmp_path, monkeypatch):
    monkeypatch.setenv("MATRICMATH_LLM_PREMIUM_PROVIDER","openai")
    monkeypatch.setenv("MATRICMATH_LLM_PREMIUM_KEY","dummy-token")
    routed=[]
    def fake(*a, **kw):
        routed.append(llm_config.current_tier())
        return {"text":"Synthetic response","source":"llm_advisory"}
    monkeypatch.setattr(llm_coach, "ask_tanaka", fake)
    with running(tmp_path, monkeypatch, llm=True, tier="premium") as s:
        _, status = request(s, "/founder/status")
        assert status["tier"]=="premium" and status["provider"]=="openai"
        _, anchor = request(s, "/next_question")
        payload={"session_id":anchor["session_id"],"message":"Hint?"}
        assert request(s, "/ask", {**payload,"tier":"free"})[0]==400
        assert request(s, "/ask", payload)[0]==200
        assert routed==["premium"]


def test_baseline_preconditions(tmp_path, monkeypatch):
    monkeypatch.delenv("MATRICMATH_LLM_OFF", raising=False)
    with pytest.raises(ValueError, match="hard-off"):
        drill_server.create_server(port=0, store_path=tmp_path/"founder.db", founder_preview=True)
    with pytest.raises(ValueError, match="isolated"):
        drill_server.create_server(port=0, founder_preview=True)
    with pytest.raises(ValueError, match="premium"):
        drill_server.create_server(port=0, provider_tier="premium")


def test_founder_retained_variants_use_native_misconceptions_and_are_formative(tmp_path, monkeypatch):
    anchor = founder_preview.historical_anchor("2024_P1_Q3.2")
    digest, items = founder_preview.selected_variants(anchor)
    assert digest and len(items) == 10
    target = items[0]
    example = target["misconception_examples"][0]
    qid = anchor.problem_id
    query = f"/next_question?question_id={qid}&variant_id={target['variant_id']}"
    with running(tmp_path, monkeypatch) as s:
        code, choices = request(s, f"/founder/variants?question_id={qid}")
        assert code == 200 and len(choices) == 10
        assert all(set(c)=={"variant_id","variant_set_id","prompt"} for c in choices)
        assert [c["variant_set_id"] for c in choices] == [item.get("variant_set_id") for item in items]
        code, picked = request(s, query)
        assert code == 200 and picked["variant_id"] == target["variant_id"]
        assert picked["prompt"] == target["variant_question"]
        payload = {"session_id":picked["session_id"], "learner_lines_latex":example["working"],
                   "attempt_id":"founder-variant-incorrect"}
        code, result = request(s, "/grade", payload)
        assert code == 200, result
        assert result["misconception_id"] == example["expected_misconception_id"]
        assert result["formative_only"] and result["independent_assessment"] is False
        assert result["intervention"]["provenance"] == "n08_backed"
        assert request(s, "/grade", payload)[0] == 200  # event replay is idempotent
        code, correct = request(s,"/grade", {**payload,"attempt_id":"founder-variant-valid",
                                             "learner_lines_latex":target["alternative_working"]})
        assert code == 200, correct
        assert correct["match"]=="MATCH" and not correct["misconception_id"]
        assert s.tutor_store.conn.execute("SELECT COUNT(*) FROM attempt").fetchone()[0] == 0
        rows = s.tutor_store.conn.execute("SELECT notes FROM learner_events WHERE event_type='FOUNDER_VARIANT_REHEARSAL'").fetchall()
        assert len(rows) == 2
        assert all(json.loads(row[0])["pool_sha256"] == digest for row in rows)
        # Unauthorized pool remains unavailable, and a different active
        # question/variant invalidates the former browser submission session.
        _, blocked = request(s, "/founder/variants?question_id=2025_P1_Q7.2")
        assert len(blocked) in (0,10)
        if not blocked:
            assert request(s, "/next_question?question_id=2025_P1_Q7.2&variant_id=2025_P1_Q7.2_SET_01")[0] == 404
        assert request(s, "/next_question?question_id=2025_P1_Q7.2&variant_id=UNAPPROVED")[0] == 404
        assert request(s, f"/next_question?question_id={qid}")[0] == 200
        assert request(s, "/grade", payload)[0] == 409


def test_founder_variant_rechecks_authorization_on_submission(tmp_path, monkeypatch):
    anchor = founder_preview.historical_anchor("2024_P1_Q3.2")
    _, items = founder_preview.selected_variants(anchor)
    target = items[0]
    with running(tmp_path, monkeypatch) as s:
        _, chosen = request(s,f"/next_question?question_id={anchor.problem_id}&variant_id={target['variant_id']}")
        monkeypatch.setattr(founder_preview,"selected_variants",lambda _: (None, []))
        code, data = request(s,"/grade",{"session_id":chosen["session_id"],
            "attempt_id":"revoked-before-grade","learner_lines_latex":["9"]})
        assert code == 409
        assert s.tutor_store.conn.execute("SELECT COUNT(*) FROM learner_events").fetchone()[0] == 0


def test_future_paper_is_discovered_but_not_auto_authorized(monkeypatch):
    from types import SimpleNamespace
    monkeypatch.setattr(founder_preview, "discover_papers", lambda: [(2026,"P1")])
    monkeypatch.setattr(founder_preview, "load_year_questions", lambda *a,**kw: [
        SimpleNamespace(problem_id="2026_P1_Q7.2",skill_id="finance.annuity.future",topic="FIN",prompt="Synthetic future fixture")])
    assert founder_preview.papers()==["2026_P1"]
    rows = founder_preview.questions("2026_P1")
    assert rows[0]["variant_snapshot"]=="NOT_RECORDED"
    from tutor import variant_pool_identity
    monkeypatch.setattr(variant_pool_identity,"verified_pool_path",lambda *a,**kw: None)
    assert founder_preview.variant_options("2026_P1_Q7.2")==[]
