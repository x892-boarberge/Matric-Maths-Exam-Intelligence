"""Founder V7 API contracts: real engine, pinned UI, and isolated operations."""
from contextlib import contextmanager
import http.client
import json
import threading
import sys
from pathlib import Path
import pytest

# Match the installed founder launcher on a fresh Windows runner.
sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))
from tutor import founder_preview, schema_migrations, v7_application, llm_transport


@contextmanager
def running(tmp_path, monkeypatch, *, candidate_review=False):
    db = tmp_path / "learner.db"
    schema_migrations.create_fresh_database(db)
    monkeypatch.setenv("MATRICMATH_LLM_OFF", "1")
    s = v7_application.create_v7_server(store_path=db, operations_path=tmp_path/"operations.db", port=0, candidate_review=candidate_review)
    t = threading.Thread(target=s.serve_forever, daemon=True)
    t.start()
    try:
        yield s
    finally:
        s.shutdown()
        t.join()
        s.server_close()
        s.tutor_store.close()


def call(s, path, body=None, origin=True):
    c = http.client.HTTPConnection("127.0.0.1", s.server_port, timeout=30)
    headers = {"Content-Type": "application/json"}
    if origin:
        headers["Origin"] = f"http://127.0.0.1:{s.server_port}"
    try:
        c.request("POST" if body is not None else "GET", path, json.dumps(body) if body is not None else None, headers)
        r = c.getresponse()
        raw = r.read()
        return r.status, json.loads(raw) if "application/json" in r.getheader("Content-Type", "") else raw
    finally:
        c.close()


def test_sources_and_papers(tmp_path, monkeypatch):
    with running(tmp_path, monkeypatch) as s:
        code, html = call(s, "/")
        assert code == 200 and b"/v7/application.js" in html
        code, keyboard = call(s, "/v7_keyboard.html")
        assert code == 200 and b"restoreWorking" in keyboard and b"methodmarker:working-submit" in keyboard
        assert b'K("or", "latex",' in keyboard and b"operatorname" in keyboard
        _, papers = call(s, "/v7/papers")
        assert papers == list(v7_application.PAPERS)
        counts = {}
        for p in papers:
            code, rows = call(s, f"/v7/questions?paper={p}")
            assert code == 200 and len({x["question_id"] for x in rows}) == len(rows)
            assert all("expected_answer" not in x for x in rows)
            assert all(x["source_pages"] for x in rows)
            counts[p] = len(rows)
            assert call(s, f"/founder/exam?paper={p}")[1].startswith(b"%PDF-")
        assert counts == {"2025_P1":49,"2025_P2":53,"2024_P1":49,"2024_P2":49}
        assert call(s, "/next_question?question_id=2024_P2_Q1.1")[0] == 200
        assert call(s, "/v7/questions?paper=2016_P1")[0] == 400


def test_classroom_native_three_modes_and_real_mark(tmp_path, monkeypatch):
    def forbidden(*args, **kwargs):
        raise AssertionError("offline transport must not run")
    monkeypatch.setattr(llm_transport, "post", forbidden)
    with running(tmp_path, monkeypatch) as s:
        _, q = call(s, "/next_question?question_id=2025_P1_Q1.1.1")
        assert q["problem_id"] == "2025_P1_Q1.1.1"
        replies = []
        for mode in v7_application.MODES:
            code, reply = call(s, "/v7/classroom", {"session_id":q["session_id"],"mode":mode,"history":[{"role":"user","content":"Help me start"}]})
            assert code == 200 and reply["mode"] == mode and reply["source"] == "native_fallback"
            assert not reply["mathematical_authority"]
            replies.append(reply["text"])
        assert len(set(replies)) == 3
        code, result = call(s, "/grade", {"session_id":q["session_id"],"learner_lines_latex":["(x+5)(x-2)=0","x=-5 or x=2"],"attempt_id":"v7-correct"})
        assert code == 200 and result["match"] == "MATCH" and result["method_assessed"]
        assert result["mark"]["awarded"] == result["mark"]["total"]
        assert call(s, "/v7/summary")[1]["typed_attempts"] == 1
        assert call(s, "/v7/classroom", {"session_id":"stale","mode":"teach_first","history":[{"role":"user","content":"test"}]})[0] == 409


def test_operations_are_local_persistent_and_origin_checked(tmp_path, monkeypatch):
    with running(tmp_path, monkeypatch) as s:
        application={"kind":"application","fields":{"alias":"Synthetic A","experience":"Maths","interview":"Teach first"}}
        assert call(s, "/v7/records", application, origin=False)[0] == 403
        code, r = call(s, "/v7/records", application)
        assert code == 201 and not r["external_action"]
        key = r["id"]
        assert call(s, "/v7/transition", {"id":key,"status":"approved_for_rehearsal"})[0] == 400
        assert call(s, "/v7/transition", {"id":key,"status":"reviewed"})[0] == 200
        assert call(s, "/v7/transition", {"id":key,"status":"approved_for_rehearsal"})[0] == 200
        saved = v7_application.LocalOperations(tmp_path/"operations.db").list()
        assert saved[0]["status"] == "approved_for_rehearsal" and not saved[0]["external_action"]
        assert call(s, "/v7/summary")[1]["typed_attempts"] == 0
        assert call(s, "/v7/records", {"kind":"board","fields":{"question_id":"q","drawing_type":"graph","drawing":"[[[0.1,0.2],[0.4,0.5]]]"}})[0] == 201
        assert call(s, "/v7/records", {"kind":"board","fields":{"question_id":"q","drawing_type":"graph","drawing":"[[[2,0.2]]]"}})[0] == 400


def test_variant_rehearsal_uses_selected_pool(tmp_path, monkeypatch):
    with running(tmp_path, monkeypatch) as s:
        qid = "2024_P1_Q3.2"
        _, options = call(s, f"/founder/variants?question_id={qid}")
        assert len(options) == 10
        _, items = founder_preview.selected_variants(founder_preview.historical_anchor(qid))
        v = items[0]
        assert options[0]["variant_id"] == v["variant_id"]
        _, q = call(s, f"/next_question?question_id={qid}&variant_id={v['variant_id']}")
        # Existing validated positive case, do not manufacture a diagnosis.
        example = v["misconception_examples"][0]
        # Use the same example field as the established founder regression.
        lines = example.get("learner_working") or example.get("working") or example.get("wrong_working")
        assert lines, example
        if isinstance(lines,str):
            lines=lines.splitlines()
        code,r=call(s,"/grade",{"session_id":q["session_id"],"learner_lines_latex":lines,"attempt_id":"v7-variant"})
        assert code == 200 and r["formative_only"] and r["misconception_id"]
        summary=call(s,"/v7/summary")[1]
        assert summary["variant_rehearsals"] == 1 and summary["typed_attempts"] == 0


def test_synthetic_sensitivity_reuses_research_method(tmp_path, monkeypatch):
    with running(tmp_path, monkeypatch) as s:
        base="/v7/sensitivity?scenario=uneven_participation&estimand="
        code, a=call(s,base+"learner_weighted")
        assert code==200 and a["observed"] < a["eligible"]
        _, b=call(s,base+"equal_school")
        assert a["observed_difference"] != b["observed_difference"]
        assert a["worst_best_bounds"][0] <= a["sensitivity_25pp"][0]
        assert not a["bounds_are_confidence_intervals"] and not a["effect_claim_authorized"]
        assert call(s,base+"invalid")[0] == 400


@pytest.mark.parametrize("question_id,pages", [
    ("2024_P1_Q7.2", [7]),
    ("2024_P2_Q1.1", [3]),
    ("2025_P1_Q7.2", [8]),
    ("2025_P2_Q9.2.1", [10, 11]),
    ("2025_P2_Q11.2.5", [13, 14]),
])
def test_official_question_pages(question_id, pages):
    assert v7_application.source_pages(question_id) == pages
    paper = question_id.split("_Q")[0]
    for page in pages:
        assert v7_application._render_source_page(paper, page).startswith(b"\x89PNG\r\n\x1a\n")


def test_official_page_route(tmp_path, monkeypatch):
    with running(tmp_path, monkeypatch) as s:
        code, image = call(s, "/v7/question-page?paper=2025_P2&page=11")
        assert code == 200 and image.startswith(b"\x89PNG\r\n\x1a\n")
        for path in (
            "/v7/question-page?paper=2025_P2&page=15",
            "/v7/question-page?paper=2025_P2&page=0",
            "/v7/question-page?paper=2025_P2&page=3&page=4",
            "/v7/question-page?paper=../../&page=3",
            "/v7/question-page?paper=2025_P2&page=../3",
        ):
            assert call(s, path)[0] == 400
        # Source-reconciled historical marking is now available.
        assert call(s, "/next_question?question_id=2024_P2_Q1.1")[0] == 200


def test_teaching_walkthrough_is_bound_to_authorized_variant(tmp_path, monkeypatch):
    with running(tmp_path, monkeypatch) as s:
        qid = "2025_P1_Q1.1.1"
        _, items = founder_preview.selected_variants(founder_preview.historical_anchor(qid))
        assert len(items) == 10
        _, original = call(s, f"/next_question?question_id={qid}")
        assert call(s, "/v7/lesson", {"session_id":original["session_id"],"purpose":"walkthrough"})[0] == 400
        v = items[0]
        _, exercise = call(s, f"/next_question?question_id={qid}&variant_id={v['variant_id']}")
        payload = {"session_id":exercise["session_id"],"purpose":"walkthrough"}
        assert call(s, "/v7/lesson", payload, origin=False)[0] == 403
        code, lesson = call(s, "/v7/lesson", payload)
        assert code == 200
        assert lesson["example"] == v["variant_question"]
        assert lesson["steps"] == v["demonstration"].splitlines()
        assert lesson["variant_id"] == v["variant_id"]
        assert "zero" in lesson["principle"].lower()
        code, remedial = call(s, "/v7/lesson", {**payload,"purpose":"intervention"})
        assert code == 200 and remedial["variant_id"] != lesson["variant_id"]
        other = next(item for item in items if item["variant_id"] == remedial["variant_id"])
        assert remedial["steps"] == other["demonstration"].splitlines()
        # Displaying worked examples creates no attempt or mastery evidence.
        summary = call(s, "/v7/summary")[1]
        assert summary["typed_attempts"] == summary["variant_rehearsals"] == 0
        assert call(s, "/v7/lesson", {"session_id":"wrong","purpose":"walkthrough"})[0] == 409
        skip = {"session_id":exercise["session_id"],"purpose":"skip"}
        assert call(s, "/v7/lesson", skip) == (200, {"skipped":True})
        assert call(s, "/v7/lesson", skip) == (200, {"skipped":True})
        assert s.tutor_store.conn.execute("SELECT COUNT(*) FROM learner_events WHERE event_type='FOUNDER_VARIANT_SKIPPED'").fetchone()[0] == 1


def test_2025_final_wrong_answer_real_keyboard_transport(tmp_path, monkeypatch):
    with running(tmp_path, monkeypatch) as s:
        _, q = call(s, "/next_question?question_id=2025_P1_Q1.1.1")
        code, wrong = call(s, "/grade", {"session_id":q["session_id"],
            "learner_lines_latex":[r"x=-5\text{ or }x=2","x=-2"],"attempt_id":"contradiction"})
        assert code == 200 and wrong["mark"] == {"awarded":0,"total":2}
        assert wrong["match"] != "MATCH"
        code, right = call(s, "/grade", {"session_id":q["session_id"],
            "learner_lines_latex":["x=-5","x=2"],"attempt_id":"corrected"})
        assert code == 200 and right["mark"] == {"awarded":2,"total":2}
        assert right["match"] == "MATCH"


def test_llm_inline_context_is_the_active_variant_not_the_anchor(monkeypatch):
    anchor = founder_preview.historical_anchor("2025_P1_Q1.1.1")
    _, items = founder_preview.selected_variants(anchor)
    active = items[0]
    captured = {}
    monkeypatch.setattr(v7_application.llm_config, "can_send", lambda task: True)
    monkeypatch.setattr(v7_application.llm_config, "get_model", lambda task: "synthetic-test")
    monkeypatch.setattr(v7_application.llm_config, "get_url", lambda: "https://example.invalid")
    monkeypatch.setattr(v7_application.llm_config, "get_key", lambda: "synthetic-test-not-a-real-token")
    monkeypatch.setattr(v7_application.llm_config, "get_timeout", lambda task: 1)
    def transport(url,key,payload,timeout,task):
        captured.update(payload)
        return {"model":"synthetic-test", "choices":[{"message":{"content":"Look at the zero-product property."}}]}
    monkeypatch.setattr(llm_transport, "post", transport)
    reply = v7_application.lesson_reply(anchor,"teach_first",[{"role":"user","content":"# Why? About line 1: x+2=0"}],variant=active)
    assert reply["source"] == "llm_advisory" and not reply["mathematical_authority"]
    assert active["variant_question"] in captured["messages"][0]["content"]
    assert "About line 1" in captured["messages"][-1]["content"]


def test_wrong_root_specific_browser_transport_and_inline_is_not_marked(tmp_path, monkeypatch):
    with running(tmp_path, monkeypatch) as s:
        _, q = call(s, "/next_question?question_id=2025_P1_Q1.1.1")
        note={"line":1,"latex":"(x+5)(x-2)=0","working":["(x+5)(x-2)=0"],"comment":"Why zero?"}
        status, reply=call(s,"/v7/classroom",{"session_id":q["session_id"],"mode":"explore_first",
            "history":[{"role":"user","content":"Why zero?"}],"notebook":note})
        assert status==200 and "product can equal zero" in reply["text"]
        assert call(s,"/v7/summary")[1]["typed_attempts"]==0
        status, result=call(s,"/grade",{"session_id":q["session_id"],"attempt_id":"bad-sign",
            "learner_lines_latex":["(x+5)(x-2)=0","x=-2"]})
        assert status==200 and result["mark"]=={"awarded":0,"total":2}
        assert result["instruction"]["line_number"]==2
        assert "Sign error" in result["instruction"]["heading"]
        assert "x = 2" in result["instruction"]["correction"]
        assert result["step_diagnosis"]==[result["instruction"]]
        assert call(s,"/v7/summary")[1]["typed_attempts"]==1


def test_authorized_variant_specific_wrong_root(tmp_path, monkeypatch):
    from tutor.learner_feedback import _roots, _factor_roots
    anchor=founder_preview.historical_anchor("2025_P1_Q1.1.1")
    _,items=founder_preview.selected_variants(anchor)
    choices=[(v,wanted) for v in items if (wanted:=_roots(v.get("expected_answer") or v.get("expected")))
             and set(_factor_roots(v["variant_question"]))==wanted
             and any(root and -root not in wanted for root in wanted)]
    assert choices, "No assessable authorized variant with distinct signed roots"
    item,wanted=choices[0];root=next(root for root in wanted if root and -root not in wanted)
    with running(tmp_path,monkeypatch) as s:
        _,q=call(s,"/next_question?question_id="+anchor.problem_id+"&variant_id="+item["variant_id"])
        status,r=call(s,"/grade",{"session_id":q["session_id"],"attempt_id":"variant-wrong-sign",
            "learner_lines_latex":[f"x={-root}"]})
        assert status==200 and r["formative_only"]
        assert r["instruction"]["heading"]=="Sign error in the root"
        assert f"x = {root}" in r["instruction"]["correction"]
        assert r["mark"]["awarded"]<r["mark"]["total"]
        assert call(s,"/v7/summary")[1]["typed_attempts"]==0


def test_structured_inline_reaches_configured_model(tmp_path,monkeypatch):
    captured={}
    with running(tmp_path, monkeypatch) as s:
        _,q=call(s,"/next_question?question_id=2025_P1_Q1.1.1")
        monkeypatch.setattr(v7_application.llm_config,"can_send",lambda task: task=="inline")
        def mocked(url,key,payload,timeout,task):
            captured.update(task=task,payload=payload)
            return {"model":"test","choices":[{"message":{"content":"Set the two factors equal to zero separately."}}]}
        monkeypatch.setattr(llm_transport,"post",mocked)
        note={"line":1,"latex":"(x+5)(x-2)=0","working":["(x+5)(x-2)=0"],"comment":"Why use zero?"}
        status,r=call(s,"/v7/classroom",{"session_id":q["session_id"],"mode":"teach_first",
            "history":[{"role":"user","content":"Why use zero?"}],"notebook":note})
        assert status==200 and r["source"]=="llm_advisory" and captured["task"]=="inline"
        assert "(x+5)(x-2)=0" in captured["payload"]["messages"][-1]["content"]
        assert call(s,"/v7/summary")[1]["typed_attempts"]==0


def test_historical_diameter_error_has_confirmed_working_range(tmp_path, monkeypatch):
    with running(tmp_path,monkeypatch) as s:
        _,q=call(s,"/next_question?question_id=2024_P1_Q3.3")
        code,r=call(s,"/grade",{"session_id":q["session_id"],"attempt_id":"diameter-span",
            "learner_lines_latex":[r"r_n=\frac{3}{128}","n=9"]})
        assert code==200, r
        assert r["misconception_id"]=="M_2024_P1_Q3_DIAMETER_RADIUS"
        i=r["instruction"]
        assert i["location_kind"]=="confirmed_evidence_span"
        assert (i["line_number"],i["line_end"])==(1,2)
        assert "diameter" in i["explanation"]
        assert r["mark"]["awarded"]<r["mark"]["total"]

def test_isolated_candidate_review_paper2_end_to_end(tmp_path, monkeypatch):
    from tutor.founder_candidate_review import QID, CANDIDATE
    from tutor.variant_pool_identity import verified_pool_path
    from tutor.drill_server import ROOT
    anchor=founder_preview.historical_anchor(QID)
    assert verified_pool_path(ROOT/"data/processed/tutor/variant_pools",anchor) is None
    with running(tmp_path,monkeypatch,candidate_review=True) as s:
        assert b"Founder-only candidate review" in call(s,"/")[1]
        pool=json.loads(CANDIDATE.read_text())["variants"]
        v=pool[0]
        code,q=call(s,f"/next_question?question_id={QID}&variant_id={v['variant_id']}")
        assert code==200 and q["problem_id"]==QID
        work=v["misconception_examples"][0]["working"]
        code,res=call(s,"/grade",{"session_id":q["session_id"],"learner_lines_latex":work,"attempt_id":"candidate-review-1"})
        assert code==200 and res["candidate_review_only"] and res["formative_only"]
        assert res["misconception_id"]=="M_STAT_LEAST_SQUARES_SWAP"
        assert res["instruction"]["quote"]=="\n".join(work)
        assert res["mark"]["awarded"]<res["mark"]["total"]
        assert res["intervention"]["intervention_id"]
        assert not res["independent_assessment"]
        assert s.tutor_store.conn.execute("SELECT COUNT(*) FROM learner_events WHERE event_type='FOUNDER_CANDIDATE_REVIEW'").fetchone()[0]==1
        assert s.tutor_store.conn.execute("SELECT COUNT(*) FROM attempt").fetchone()[0]==0
    assert founder_preview.selected_variants(anchor)==(None,[])
    assert verified_pool_path(ROOT/"data/processed/tutor/variant_pools",anchor) is None

def test_statistics_candidate_correct_work_and_wrong_answer_http(tmp_path,monkeypatch):
    from tutor.founder_candidate_review import scope
    from scripts.audit_paper2_statistics import mathematical_cases
    qid="2024_P2_Q1.2"
    with scope(True):
        digest,items=founder_preview.selected_variants(founder_preview.historical_anchor(qid))
    assert digest and len(items)==10
    v=items[0]
    expected,bad,_=mathematical_cases(v,2)
    with running(tmp_path,monkeypatch,candidate_review=True) as s:
        code,q=call(s,f"/next_question?question_id={qid}&variant_id={v['variant_id']}")
        assert code==200
        code,res=call(s,"/grade",{"session_id":q["session_id"],"learner_lines_latex":[bad],"attempt_id":"statistics-audit-bad"})
        assert code==200 and res["candidate_review_only"] and res["mark"]["awarded"]<res["mark"]["total"]
        code,q=call(s,f"/next_question?question_id={qid}&variant_id={v['variant_id']}")
        assert code==200
        code,res=call(s,"/grade",{"session_id":q["session_id"],"learner_lines_latex":[expected],"attempt_id":"statistics-audit-good"})
        assert code==200 and res["candidate_review_only"] and res["mark"]["awarded"]==res["mark"]["total"]
        assert s.tutor_store.conn.execute("SELECT COUNT(*) FROM attempt").fetchone()[0]==0


@pytest.mark.parametrize("mode", list(v7_application.MODES))
def test_founder_exact_transporse_and_formula_follow_up(tmp_path, monkeypatch, mode):
    with running(tmp_path, monkeypatch) as s:
        _,q=call(s,"/next_question?question_id=2025_P1_Q1.1.2")
        history=[{"role":"user","content":"my teacher said i should transporse it"}]
        notebook={"line":1,"latex":"5x^2-9x+2=0","working":["5x^2-9x+2=0"],"comment":history[-1]["content"]}
        body={"session_id":q["session_id"],"mode":mode,"history":history,"notebook":notebook,"local_only":True}
        monkeypatch.setattr(llm_transport,"post",lambda *a,**k: pytest.fail("local response must not call the provider"))
        code,r=call(s,"/v7/classroom",body)
        assert code==200 and r["grounded_reply"] and r["playbook_found"]
        assert "add 9x" in r["text"] and "5x²+9x+2=0" in r["text"]
        assert "b = 9, not -9" in r["text"] and "wrong sign" in r["text"]
        assert not r["assessment_eligible"] and not r["mathematical_authority"]
        body["history"]=history+[{"role":"assistant","content":r["text"]},{"role":"user","content":"How do I identify a, b, c and use the formula?"}]
        body["notebook"]={"line":2,"latex":"5x^2+9x+2=0","working":["5x^2+9x+2=0"],"comment":body["history"][-1]["content"]}
        code,r=call(s,"/v7/classroom",body)
        assert code==200 and "a = 5, b = 9, c = 2" in r["text"]
        assert "± √(b² − 4ac)" in r["text"]
        assert call(s,"/v7/summary")[1]["typed_attempts"]==0


def test_quadratic_walkthrough_variant_uses_actual_numbers_marks_dbe(tmp_path,monkeypatch):
    with running(tmp_path,monkeypatch) as s:
        anchor=founder_preview.historical_anchor("2025_P1_Q1.1.2")
        _,items=founder_preview.selected_variants(anchor)
        v=next(x for x in items if "-38x" in x["variant_question"])
        _,q=call(s,f"/next_question?question_id={anchor.problem_id}&variant_id={v['variant_id']}")
        code,plan=call(s,"/v7/lesson",{"session_id":q["session_id"],"purpose":"walkthrough"})
        assert code==200
        assert plan["steps"]==v["demonstration"].splitlines()
        assert "add 38x" in plan["explanations"][0]["explanation"]
        assert plan["explanations"][0]["working"]=="5x²+38x+2=0"
        assert plan["explanations"][1]["working"]=="a = 5, b = 38, c = 2"
        assert "± √(b² − 4ac)" in plan["explanations"][2]["working"]
        assert plan["explanations"][3]["working"]=="b² − 4ac = 1404"
        assert sum(x["marks"] for x in plan["mark_criteria"])==4
        assert plan["diagnostic_evidence"] and "round" in " ".join(plan["diagnostic_evidence"]).lower()
        assert "b = 9" not in json.dumps(plan,ensure_ascii=False)
        # The variant learner should receive the actual variant coefficient.
        notebook={"line":1,"latex":"5x^2+2=-38x","working":["5x^2+2=-38x"],"comment":"Should I transpose?"}
        code,r=call(s,"/v7/classroom",{"session_id":q["session_id"],"mode":"interactive_hybrid",
            "history":[{"role":"user","content":"Should I transpose?"}],"notebook":notebook,"local_only":True})
        assert code==200 and "add 38x" in r["text"] and "b = 38" in r["text"]
        assert "b = 9" not in r["text"]


def test_exact_playbooks_all_indexed_2024_2025_items_readonly(monkeypatch):
    from tutor import v7_teaching
    monkeypatch.setenv("MATRICMATH_LLM_OFF","1")
    missing=[]; found=0
    for paper in v7_application.PAPERS:
        for row in founder_preview.questions(paper):
            anchor=founder_preview.historical_anchor(row["question_id"])
            if not anchor: continue
            ctx=v7_teaching.teaching_context(anchor)
            assert ctx["question_id"]==anchor.problem_id
            if ctx["playbook_found"]:
                found+=1
            else:
                missing.append(anchor.problem_id)
                assert ctx["hints"],anchor.problem_id
    # Some 2025 P2 authoring gaps are covered by explicit skill guidance and
    # exact native rubric, not misrepresented as restored original playbooks.
    assert found==182 and len(missing)==18


def test_local_reply_survives_failed_live_provider(tmp_path,monkeypatch):
    with running(tmp_path,monkeypatch) as s:
        _,q=call(s,"/next_question?question_id=2025_P1_Q1.1.1")
        monkeypatch.setattr(v7_application.llm_config,"can_send",lambda task: True)
        attempts=[]
        def unavailable(*a,**k):
            attempts.append(1)
            raise llm_transport.LLMUnavailable("provider_unavailable")
        monkeypatch.setattr(llm_transport,"post",unavailable)
        note={"line":1,"latex":"x=-5 or x=2","working":["x=-5 or x=2"],"comment":"my teacher said i should transporse it"}
        req={"session_id":q["session_id"],"mode":"teach_first","history":[{"role":"user","content":note["comment"]}],"notebook":note}
        code,local=call(s,"/v7/classroom",{**req,"local_only":True})
        assert code==200 and not attempts and local["llm_status"]=="available"
        assert "both correct roots" in local["text"]
        code,remote=call(s,"/v7/classroom",req)
        assert code==200 and attempts==[1] and remote["llm_status"]=="unavailable"
        assert remote["text"]==local["text"]


def test_irrelevant_or_wrong_live_advice_does_not_replace_native_transposition(monkeypatch):
    from tutor import v7_teaching
    anchor=founder_preview.historical_anchor("2025_P1_Q1.1.2")
    history=[{"role":"user","content":"My teacher says transpose"}]
    monkeypatch.setattr(v7_application.llm_config,"can_send",lambda task: True)
    for text in ("Can you show the next step?", "Subtract 9x. b=-9.", "Add 9x and b=9: 5x^2+9x+2=0."):
        monkeypatch.setattr(llm_transport,"post",lambda *args,**kw:{"model":"test","choices":[{"message":{"content":text}}]})
        r=v7_application.lesson_reply(anchor,"teach_first",history)
        assert "add 9x" in r["text"]
        assert r["llm_status"]==("accepted" if text.startswith("Add") else "quality_check_failed")
        assert not r["assessment_eligible"]


def test_founder_exact_tranporse_at_split_factors(tmp_path,monkeypatch):
    with running(tmp_path,monkeypatch) as s:
        _,q=call(s,"/next_question?question_id=2025_P1_Q1.1.1")
        comment="is this where i have to tranporse"
        line="x+5=0 or x-2=0"
        code,r=call(s,"/v7/classroom",{"session_id":q["session_id"],"mode":"teach_first",
              "history":[{"role":"user","content":comment}],
              "notebook":{"line":1,"latex":line,"working":[line],"comment":comment},
              "local_only":True})
        assert code==200 and r["grounded_reply"]
        assert "exactly where you transpose" in r["text"]
        assert "subtract 5" in r["text"] and "add 2" in r["text"]
        assert "x = -5" in r["text"] and not r["assessment_eligible"]
        assert call(s,"/v7/summary")[1]["typed_attempts"]==0
        assert call(s,"/v7/math-display.js")[0]==200


def test_safe_provider_reason_survives_classroom_transport(monkeypatch):
    anchor=founder_preview.historical_anchor("2025_P1_Q1.1.1")
    monkeypatch.setattr(v7_application.llm_config,"can_send",lambda task:True)
    def fail(*a,**kw):
        raise llm_transport.LLMUnavailable("provider_unavailable",reason="authentication")
    monkeypatch.setattr(llm_transport,"post",fail)
    r=v7_application.lesson_reply(anchor,"teach_first",[{"role":"user","content":"is this where i have to tranporse"}])
    assert r["llm_status"]=="unavailable" and r["llm_reason"]=="authentication"
    assert "subtract 5" in r["text"]


def test_examiner_gp_linked_sets_rehearsal_end_to_end(tmp_path, monkeypatch):
    from tutor.founder_candidate_review import EXAMINER_GP_SKILLS, scope
    items = {}
    with scope(True):
        for qid in EXAMINER_GP_SKILLS:
            digest, rows = founder_preview.selected_variants(founder_preview.historical_anchor(qid))
            assert digest and len(rows) == 10
            items[qid] = rows
    assert len({tuple(v["variant_set_id"] for v in rows) for rows in items.values()}) == 1
    qid = "2025_P1_Q2.1.2"
    v = items[qid][0]
    _, normal = founder_preview.selected_variants(founder_preview.historical_anchor(qid))
    assert not any(x["variant_id"] == v["variant_id"] for x in normal)
    with running(tmp_path, monkeypatch, candidate_review=True) as s:
        code, options = call(s,f"/founder/variants?question_id={qid}")
        assert code == 200
        # Endpoint response is a list.
        assert any(x["variant_set_id"] == v["variant_set_id"] for x in options)
        code,q=call(s,f"/next_question?question_id={qid}&variant_id={v['variant_id']}")
        assert code==200
        code,res=call(s,"/grade",{"session_id":q["session_id"],"learner_lines_latex":v["demonstration"].splitlines(),"attempt_id":"gp-fingerprint-correct"})
        assert code==200 and res["candidate_review_only"] and res["mark"]["awarded"]==res["mark"]["total"]==3
        code,q=call(s,f"/next_question?question_id={qid}&variant_id={v['variant_id']}")
        assert code==200
        code,res=call(s,"/grade",{"session_id":q["session_id"],"learner_lines_latex":v["misconception_examples"][0]["working"],"attempt_id":"gp-fingerprint-error"})
        assert code==200 and res["misconception_id"]==v["misconception_examples"][0]["expected_misconception_id"]
        assert res["mark"]["awarded"]<3 and res["intervention"]["intervention_id"]


@pytest.mark.parametrize("mode", tuple(v7_application.MODES))
def test_salt_frustration_continues_across_notebook_and_general_chat(tmp_path, monkeypatch, mode):
    from tutor.salt_check import is_seasoned
    from tutor.v7_human_moments import human_kind
    assert human_kind("its so fucken hard") == "frustrated"
    assert human_kind("i said its hard bro") == "frustrated"
    assert human_kind("hello, can we start?") is None
    assert human_kind("you are a stupid teacher") == "hostile"
    with running(tmp_path, monkeypatch) as s:
        _, q = call(s, "/next_question?question_id=2025_P1_Q1.1.1")
        monkeypatch.setattr(v7_application.llm_config, "can_send", lambda task: True)
        def forbidden(*args, **kwargs):
            pytest.fail("Human moments must not require an external model")
        monkeypatch.setattr(llm_transport, "post", forbidden)
        lines = ["x+5=0 or x-2=0", "x=-5 or x=2"]
        history = []
        replies = []
        for line, comment in [(1, "its so fucken hard"), (2, "this is so fucken hard"),
                              (2, "i said its hard bro")]:
            history.append({"role": "user", "content": comment + "\nAbout line " + str(line)})
            status, reply = call(s, "/v7/classroom", {
                "session_id": q["session_id"], "mode": mode, "history": history,
                "notebook": {"line": line, "latex": lines[line-1], "working": lines, "comment": comment}})
            assert status == 200 and reply["llm_status"] == "not_needed"
            assert not reply["assessment_eligible"] and not reply["mathematical_authority"]
            assert is_seasoned(reply["text"])[0]
            assert "I hear you" in reply["text"]
            history.append({"role": "assistant", "content": reply["text"]})
            replies.append(reply["text"])
        assert "valid step" in replies[0]
        assert "Both roots" in replies[1] and "Both roots" in replies[2]
        assert "explaining it the same way is not helping" in replies[2]
        assert len(set(replies)) == 3
        assert call(s, "/v7/summary")[1]["typed_attempts"] == 0


def test_salt_actual_wrong_root_and_rejects_abusive_provider(monkeypatch):
    anchor = founder_preview.historical_anchor("2025_P1_Q1.1.1")
    monkeypatch.setattr(v7_application.llm_config, "can_send", lambda task: True)
    note = {"line": 2, "latex": "x=-2", "working": ["x-2=0", "x=-2"], "comment": "this is so hard"}
    r = v7_application.lesson_reply(anchor, "explore_first", [{"role": "user", "content": note["comment"]}], notebook=note)
    assert "Add 2 to both sides" in r["text"] and "x = 2" in r["text"]
    note["comment"] = "you are a stupid teacher"
    r = v7_application.lesson_reply(anchor, "explore_first", [{"role": "user", "content": note["comment"]}], notebook=note)
    assert r["llm_status"] == "not_needed" and "stupid" not in r["text"]
    assert "Add 2 to both sides" in r["text"]
    monkeypatch.setattr(llm_transport, "post", lambda *a, **kw: {
        "model": "test", "choices": [{"message": {"content": "You are an idiot. Set each bracket equal to zero."}}]})
    r = v7_application.lesson_reply(anchor, "explore_first", [{"role": "user", "content": "What is the zero-product rule?"}])
    assert r["llm_status"] == "quality_check_failed"
    assert "idiot" not in r["text"]


def test_classroom_provider_wait_does_not_block_native_or_question_change(tmp_path, monkeypatch):
    """Real concurrent HTTP requests; never wait for provider to free session."""
    from concurrent.futures import ThreadPoolExecutor
    entered, release = threading.Event(), threading.Event()
    with running(tmp_path, monkeypatch) as s:
        monkeypatch.setattr(v7_application.llm_config, "can_send", lambda task: task == "inline")
        def delayed(*args, **kwargs):
            entered.set()
            assert release.wait(12)
            return {"model": "test", "choices": [{"message": {"content": "Good, use the zero-product rule."}}]}
        monkeypatch.setattr(llm_transport, "post", delayed)
        _, q = call(s, "/next_question?question_id=2025_P1_Q1.1.1")
        note = {"line": 1, "latex": "x+5=0 or x-2=0", "working": ["x+5=0 or x-2=0"], "comment": "Is this relevant?"}
        body = {"session_id": q["session_id"], "mode": "explore_first",
                "history": [{"role": "user", "content": note["comment"]}], "notebook": note}
        assert call(s, "/v7/classroom", body, origin=False)[0] == 403
        with ThreadPoolExecutor(max_workers=3) as pool:
            remote = pool.submit(call, s, "/v7/classroom", body)
            try:
                assert entered.wait(5)
                local_note = {"line": 2, "latex": "x=-5 or x=2", "working": [note["latex"], "x=-5 or x=2"],
                              "comment": "this is so fucken hard"}
                follow = {**body, "notebook": local_note, "local_only": True,
                          "history": [*body["history"], {"role": "assistant", "content": "Good, set each factor to zero."},
                                      {"role": "user", "content": local_note["comment"]}]}
                code, reply = pool.submit(call, s, "/v7/classroom", follow).result(timeout=4)
                assert code == 200 and "Both roots" in reply["text"]
                assert not remote.done()
                code, new_q = pool.submit(call, s, "/next_question?question_id=2025_P1_Q1.1.2").result(timeout=4)
                assert code == 200 and new_q["session_id"] != q["session_id"]
            finally:
                release.set()
            assert remote.result(timeout=5)[0] == 409
        assert call(s, "/v7/summary")[1]["typed_attempts"] == 0


def test_classroom_remote_capacity_returns_native_and_keeps_authorization(tmp_path, monkeypatch):
    with running(tmp_path, monkeypatch) as s:
        monkeypatch.setattr(v7_application.llm_config, "can_send", lambda task: True)
        def forbidden(*args, **kwargs):
            pytest.fail("Occupied slots must not call the provider")
        monkeypatch.setattr(llm_transport, "post", forbidden)
        _, q = call(s, "/next_question?question_id=2025_P1_Q1.1.1")
        body = {"session_id": q["session_id"], "mode": "teach_first",
                "history": [{"role": "user", "content": "How do I begin?"}]}
        assert s.tutor_llm_slots.acquire(blocking=False)
        assert s.tutor_llm_slots.acquire(blocking=False)
        try:
            code, result = call(s, "/v7/classroom", body)
            assert code == 200 and result["llm_status"] == "busy"
            assert not result["mathematical_authority"]
            assert call(s, "/v7/classroom", {**body, "local_only": True})[1]["llm_status"] == "available"
            assert call(s, "/v7/classroom", {**body, "session_id": "stale"})[0] == 409
        finally:
            s.tutor_llm_slots.release()
            s.tutor_llm_slots.release()
