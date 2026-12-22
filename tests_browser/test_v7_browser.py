"""Browser journeys against the actual loopback V7 server, never a mock UI."""
import shutil
import sys
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "tests"))
import pytest
from test_v7_application import running, call
from tutor import founder_preview, drill

pw = pytest.importorskip("playwright.sync_api")


@pytest.fixture
def browser():
    with pw.sync_playwright() as p:
        exe = shutil.which("chromium") or shutil.which("chromium-browser")
        browser = p.chromium.launch(executable_path=exe if exe and Path("/usr/lib/chromium/chromium").is_file() else None, args=["--no-sandbox"])
        yield browser
        browser.close()


def click(page, action):
    page.locator(f'[data-v7="{action}"]').first.click()
    page.locator("#app[aria-busy=false]").wait_for()


def enter(page,s):
    page.goto(f"http://127.0.0.1:{s.server_port}/", wait_until="domcontentloaded")
    page.locator('[data-v7="go:reception"]').first.wait_for()
    page.get_by_role("button",name="Enter MethodMarker").click()
    page.get_by_role("heading",name="Welcome to MethodMarker.").wait_for()


def keyboard(page, teaching=False):
    page.locator("#methodkeyboard[data-ready=true]").wait_for(timeout=20000)
    frame=page.frame_locator("#methodkeyboard")
    frame.locator(".mq-host").first.wait_for(timeout=20000)
    # evaluate through the frame object, not a replacement keyboard.
    f=page.frames[-1]
    if not teaching:
        frame.locator(".act.done").wait_for()
    return frame,f


def assert_original_page(page):
    img = page.locator("#official-question img").first
    img.scroll_into_view_if_needed()
    assert img.evaluate("(image) => image.decode().then(() => image.naturalWidth)") > 0
    assert page.locator("#official-question").get_by_role("link", name="Open original DBE paper (PDF)").count() == 1


def fill_via_or_key(page,frame,f):
    f.evaluate("(lines) => window.MethodKeyboard.restoreWorking(lines, '')", ["(x+5)(x-2)=0", "x=-5"])
    frame.locator(".mq-host").nth(1).click()
    page.keyboard.press("End")
    frame.get_by_role("button",name="or",exact=True).click()
    page.keyboard.type("x=2")


def fill_current_variant(s, page):
    # Use the real, selected variant's own rubric, not the original memo.
    item = s.tutor_session["variant"][1]
    frame, f = keyboard(page)
    lines = [step["forms"][0].replace(" ", "") for step in item["step_scheme"]]
    f.evaluate("(lines) => window.MethodKeyboard.restoreWorking(lines, '')", lines)
    return frame, item


def test_v7_classrooms_and_responsive_submission(tmp_path, monkeypatch, browser):
    with running(tmp_path, monkeypatch) as s:
        page=browser.new_page(viewport={"width":1440,"height":900})
        errors=[]
        page.on("pageerror",lambda e:errors.append(str(e)))
        enter(page,s)
        page.locator("main [data-v7='go:classrooms']").click()
        for i, teacher in enumerate(["Ms. Thandokazi","Mr. Ndaba","Ms. Theo Muleya"]):
            click(page,f"class:{i}")
            page.locator("#v7question").select_option("2025_P1_Q1.1.1")
            assert "OCR errors" not in page.locator("main").inner_text()
            click(page,"open")
            page.get_by_role("heading",name=teacher).wait_for()
            assert s.tutor_session["variant"] is not None
            assert "Practice variants" not in page.locator("main").inner_text()
            assert page.locator("#variant").count()==0
            assert page.locator(".teacher-board .question").inner_text() == page.evaluate("(q)=>MethodMarkerMathDisplay.typography(q)", s.tutor_session["variant"][1]["variant_question"])
            if i==0:
                page.get_by_text("Can I walk you through a similar question?").wait_for()
                frame,f=keyboard(page,teaching=True)
                assert frame.locator(".act.done").is_visible()
                pw.expect(page.get_by_role("button",name="Submit practice working")).to_be_enabled()
                click(page,"walk")
                assert page.locator(".teacher-example").is_visible()
                expected=s.tutor_session["variant"][1]["demonstration"].splitlines()[0]
                assert "Where you earn marks" in page.locator(".teacher-example").inner_text()
                page.locator(".teacher-example summary",has_text="Answer-book working").click()
                assert page.evaluate("(q)=>MethodMarkerMathDisplay.typography(q)", expected) in page.locator(".teacher-example").inner_text()
                click(page,"original")
                assert_original_page(page)
                frame,f=keyboard(page)
                # Inline comment sends the actual selected line and working.
                f.evaluate("(lines) => window.MethodKeyboard.restoreWorking(lines, '')", ["(x+5)(x-2)=0"])
                frame.locator(".mq-host").first.click()
                page.keyboard.press("#")
                pw.expect(frame.locator(".line-comment").first).to_be_focused()
                assert "Solve for x" in frame.locator("#qcardBody").inner_text()
                frame.locator(".line-comment").first.fill("# Why do we set each factor equal to zero?")
                with page.expect_request(lambda request: request.url.endswith("/v7/classroom")) as sent:
                    frame.locator(".line-send").first.click()
                posted=sent.value.post_data_json
                assert "About line 1" in posted["history"][-1]["content"]
                assert "x+5" in posted["history"][-1]["content"] and "x-2" in posted["history"][-1]["content"]
                assert posted["notebook"]["line"]==1
                assert posted["notebook"]["comment"]
                pw.expect(frame.locator(".line-advice").first).to_contain_text("Ms. Thandokazi:")
                assert f.evaluate("() => window.MethodKeyboard.readWorking().learner_lines_latex.length")==1
                click(page,"notebook:graph")
                assert page.locator("#v7canvas").is_visible()
                click(page,"notebook:typed")
                assert f.evaluate("() => window.MethodKeyboard.readWorking().learner_lines_latex.length")==1
                assert call(s,"/v7/summary")[1]["typed_attempts"] == 0
                # Reproduce the founder's contradictory final answer.
                f.evaluate("(lines) => window.MethodKeyboard.restoreWorking(lines, '')", ["x=-5 or x=2","x=-2"])
                with page.expect_response(lambda response: response.url.endswith("/grade")) as pending:
                    frame.locator(".act.done").click()
                assert pending.value.json()["mark"]=={"awarded":0,"total":2}
                page.locator("#app[aria-busy=false]").wait_for(timeout=30000)
                assert s.tutor_session["variant"] is not None
                assert "0 / 2" in page.locator("#native-feedback").inner_text()
                assert "Sign error" in page.locator("#native-feedback").inner_text()
                assert "Line 2" in page.locator("#native-feedback").inner_text()
                assert page.locator("#lesson-content").inner_text()
                assert page.locator("[data-v7='original']").is_visible()
                frame,item=fill_current_variant(s,page)
                with page.expect_response(lambda response: response.url.endswith("/grade")) as pending:
                    frame.locator(".act.done").click()
                result=pending.value.json()
                assert result["mark"]=={"awarded":2,"total":2},result
                assert result["formative_only"]
                page.locator("#app[aria-busy=false]").wait_for(timeout=30000)
                assert s.tutor_session["variant"] is None
                assert_original_page(page)
                frame,f=keyboard(page)
                fill_via_or_key(page,frame,f)
                with page.expect_response(lambda response: response.url.endswith("/grade")) as pending:
                    frame.locator(".act.done").click()
                assert pending.value.json()["mark"]=={"awarded":2,"total":2}
                page.locator("#app[aria-busy=false]").wait_for()
                assert "Method marks: 2 / 2" in page.locator('[data-testid="native-result"]').inner_text()
                pw.expect(page.locator(".classroom-navigation [data-v7='lesson:next']")).to_have_text("Next exam question")
                pw.expect(page.locator(".classroom-navigation [data-v7='lesson:next']")).to_be_enabled()
                assert call(s,"/v7/summary")[1]["typed_attempts"] == 2
            else:
                assert ("What would you try first?" if i==1 else "What is your first step?") in page.locator("#lesson-content").inner_text()
                click(page,"original")
                assert_original_page(page)
                frame,f=keyboard(page)
            for width in [1440,768,390]:
                page.set_viewport_size({"width":width,"height":900})
                page.wait_for_timeout(100)
                assert page.evaluate("() => document.documentElement.scrollWidth <= innerWidth+1"), width
                assert f.evaluate("() => document.documentElement.scrollWidth <= innerWidth+1"), width
            click(page,"go:classrooms")
        assert not errors, errors
        page.close()


def test_v7_research_and_operational_workflow(tmp_path, monkeypatch, browser):
    with running(tmp_path, monkeypatch) as s:
        page=browser.new_page(viewport={"width":390,"height":844})
        enter(page,s)
        click(page,"go:reports")
        page.locator("[name=question]").fill("Synthetic retention question")
        page.locator("[name=context]").fill("No real learner data")
        page.locator("#recordform button").click()
        page.get_by_text("Request saved in the local founder journal.").wait_for()
        click(page,"go:research")
        assert page.get_by_text("MM-IE-02",exact=True).count()==1
        click(page,"research:Commissioned research")
        assert "Synthetic retention question" in page.locator("main").inner_text()
        click(page,"go:lab")
        page.locator("#checkform button").click()
        page.get_by_text("No external advisory result. No effectiveness claim authorized.").wait_for()
        click(page,"go:salvatore")
        click(page,"operation:application")
        for k,v in {"alias":"Demo A","experience":"Synthetic qualifications","interview":"Synthetic interview"}.items():
            page.locator(f"[name={k}]").fill(v)
        page.locator("#recordform button").click()
        page.get_by_text("Demo A",exact=True).wait_for()
        page.locator('[data-v7$=":reviewed"]').click()
        page.locator('[data-v7$=":approved_for_rehearsal"]').wait_for()
        page.locator('[data-v7$=":approved_for_rehearsal"]').click()
        page.get_by_text("approved for rehearsal",exact=True).wait_for()
        assert call(s,"/v7/records")[1][0]["external_action"] is False
        assert page.evaluate("() => document.documentElement.scrollWidth <= innerWidth+1")
        page.close()


def test_timed_exam_uses_real_question_and_delays_feedback(tmp_path, monkeypatch, browser):
    with running(tmp_path, monkeypatch) as s:
        page=browser.new_page()
        enter(page,s)
        click(page,"go:exam")
        page.locator("#v7question").select_option("2025_P1_Q1.1.1")
        click(page,"start:paper")
        assert_original_page(page)
        frame,f=keyboard(page)
        fill_via_or_key(page,frame,f)
        initial_working=f.evaluate("() => window.MethodKeyboard.readWorking()")
        assert drill._latex_to_plain(initial_working["learner_lines_latex"][1])=="x=-5 or x=2", initial_working
        frame.locator(".act.done").click()
        page.locator("#app[aria-busy=false]").wait_for()
        assert page.locator("#exam-jump").input_value()=="1"
        assert page.locator('[data-testid="native-result"]').count()==0
        assert call(s,"/v7/summary")[1]["typed_attempts"]==0
        keyboard(page)
        click(page,"exam:prev")
        frame,f=keyboard(page)
        restored=f.evaluate("() => window.MethodKeyboard.readWorking()")
        assert [drill._latex_to_plain(line) for line in restored["learner_lines_latex"]]==[drill._latex_to_plain(line) for line in initial_working["learner_lines_latex"]], (initial_working,restored)
        assert page.locator('[data-testid="native-result"]').count()==0
        click(page,"exam:finish")
        page.get_by_role("heading",name="Paper review").wait_for()
        assert page.locator('[data-testid="native-result"]').count()==1
        assert "Method marks: 2 / 2" in page.locator('[data-testid="native-result"]').inner_text()
        assert call(s,"/v7/summary")[1]["typed_attempts"]==1
        page.close()


def test_working_evidence_range_is_shown_in_actual_notebook(tmp_path, monkeypatch, browser):
    with running(tmp_path, monkeypatch) as s:
        page=browser.new_page(viewport={"width":1280,"height":900})
        try:
            enter(page,s)
            click(page,"go:classrooms")
            click(page,"class:1")
            page.locator("#v7paper").select_option("2024_P1")
            page.locator("#app[aria-busy=false]").wait_for()
            page.locator("#v7question").select_option("2024_P1_Q3.3")
            click(page,"open")
            assert s.tutor_session["variant"] is None # known blocked pool stays blocked
            frame,f=keyboard(page)
            f.evaluate("(lines) => window.MethodKeyboard.restoreWorking(lines, '')", [r"r_n=\frac{3}{128}","n=9"])
            with page.expect_response(lambda res:res.url.endswith("/grade")) as pending:
                frame.locator(".act.done").click()
            result=pending.value.json()
            assert result["instruction"]["location_kind"]=="confirmed_evidence_span",result
            assert result["instruction"]["line_number"]==1 and result["instruction"]["line_end"]==2
            page.locator("#app[aria-busy=false]").wait_for()
            pw.expect(page.locator(".working-quote")).to_contain_text("Lines 1–2")
            pw.expect(page.locator("#native-feedback")).to_contain_text("diameter")
            assert frame.locator(".line-error").count()==2
        finally:
            page.close()


def test_transposition_live_pending_and_notebook_thread(tmp_path,monkeypatch,browser):
    """A real browser: immediate native teaching while a model is waiting."""
    import threading
    from tutor import v7_application,llm_transport
    release=threading.Event(); entered=threading.Event()
    with running(tmp_path,monkeypatch) as s:
        monkeypatch.setattr(v7_application.llm_config,"can_send",lambda task: task=="inline")
        def delayed(*args,**kw):
            entered.set()
            release.wait(15)
            return {"model":"test","choices":[{"message":{"content":"Add 9x to both sides: 5x^2+9x+2=0. Then use the quadratic formula with a=5, b=9, c=2."}}]}
        monkeypatch.setattr(llm_transport,"post",delayed)
        page=browser.new_page(viewport={"width":1300,"height":900})
        try:
            enter(page,s);click(page,"go:classrooms");click(page,"class:0")
            page.locator("#v7question").select_option("2025_P1_Q1.1.2")
            click(page,"open");click(page,"walk")
            board=page.locator(".teacher-example")
            pw.expect(board).to_contain_text("Where you earn marks")
            pw.expect(board).to_contain_text("Step 1 of 5")
            assert "a = 5, b =" not in board.inner_text()
            click(page,"teach:next")
            pw.expect(board).to_contain_text("a = 5, b =")
            click(page,"teach:all")
            pw.expect(board.locator("math mfrac").first).to_be_visible()
            pw.expect(board.locator("math msqrt").first).to_be_visible()
            assert "sqrt(" not in board.inner_text()
            pw.expect(board).to_contain_text("Common mistakes to avoid")
            click(page,"original")
            frame,f=keyboard(page)
            f.evaluate("(lines) => window.MethodKeyboard.restoreWorking(lines, '')",["5x^2-9x+2=0"])
            frame.locator("#sbc").fill("my teacher said i should transporse it")
            frame.locator("#sendInline").click()
            pw.expect(frame.locator("#inlineReply")).to_contain_text("add 9x")
            pw.expect(frame.locator("#inlineReply")).to_contain_text("wrong sign")
            pw.expect(frame.locator("#sendInline")).to_be_enabled()
            assert entered.wait(3)
            release.set()
            pw.expect(frame.locator("#inlineReply")).to_contain_text("Additional explanation")
            assert "unapproved model" not in frame.locator("#inlineReply").inner_text()
            assert "Live AI unavailable" not in frame.locator("#inlineReply").inner_text()
            pw.expect(page.locator("footer")).to_contain_text("Tanaka is an AI tool. He can make mistakes.")
            # A follow-up on the same comment box preserves the earlier turn.
            f.evaluate("(lines) => window.MethodKeyboard.restoreWorking(lines, '')",["5x^2+9x+2=0"])
            frame.locator("#sbc").fill("How do I identify a, b, c?")
            frame.locator("#sendInline").click()
            pw.expect(frame.locator("#inlineReply")).to_contain_text("a = 5, b = 9, c = 2")
            pw.expect(frame.locator("#inlineReply")).to_contain_text("my teacher said i should transporse it")
            assert call(s,"/v7/summary")[1]["typed_attempts"]==0
        finally:
            release.set();page.close()



def test_classroom_next_previous_and_textbook_math(tmp_path,monkeypatch,browser):
    with running(tmp_path,monkeypatch) as s:
        page=browser.new_page(viewport={"width":1200,"height":850})
        try:
            enter(page,s);click(page,"go:classrooms");click(page,"class:0")
            page.locator("#v7question").select_option("2025_P1_Q1.1.1")
            click(page,"open")
            pw.expect(page.locator(".classroom-navigation")).to_contain_text("Question 1.1.1")
            click(page,"walk")
            click(page,"lesson:next")
            pw.expect(page.locator(".classroom-navigation")).to_contain_text("Question 1.1.2")
            assert s.tutor_session["anchor"].problem_id=="2025_P1_Q1.1.2"
            # Remain in the same classroom; no topic picker needed.
            assert page.locator("#v7question").count()==0
            click(page,"walk");click(page,"teach:all")
            pw.expect(page.locator(".teacher-example math mfrac").first).to_be_visible()
            pw.expect(page.locator(".teacher-example math msqrt").first).to_be_visible()
            page.locator(".teacher-example summary",has_text="Answer-book working").click()
            assert "sqrt(" not in page.locator(".teacher-example").inner_text()
            click(page,"lesson:next")
            pw.expect(page.locator(".classroom-navigation")).to_contain_text("Question 1.1.3")
            click(page,"lesson:prev")
            pw.expect(page.locator(".classroom-navigation")).to_contain_text("Question 1.1.2")
            assert s.tutor_session["anchor"].problem_id=="2025_P1_Q1.1.2"
        finally:
            page.close()


def test_examiner_gp_linked_set_and_clean_notation(tmp_path,monkeypatch,browser):
    with running(tmp_path,monkeypatch,candidate_review=True) as s:
        page=browser.new_page(viewport={"width":1200,"height":850})
        try:
            enter(page,s);click(page,"go:classrooms");click(page,"class:0")
            page.locator("#v7question").select_option("2025_P1_Q2.1.1")
            click(page,"open")
            first=s.tutor_session["variant"][1]
            assert "_EF_" in first["variant_id"]
            linked=first["variant_set_id"]
            click(page,"lesson:next")
            second=s.tutor_session["variant"][1]
            assert second["variant_set_id"]==linked
            assert second["source_subquestion"]=="2.1.2"
            board=page.locator(".teacher-board")
            pw.expect(board.locator("math msub").first).to_be_visible()
            pw.expect(board.locator("math msup").first).to_be_visible()
            assert linked not in board.inner_text()
            assert "linked set" not in board.inner_text()
            click(page,"lesson:next")
            third=s.tutor_session["variant"][1]
            assert third["variant_set_id"]==linked
            assert third["source_subquestion"]=="2.1.3"
        finally:
            page.close()


@pytest.mark.parametrize("family",[
    ("2025_P1_Q2.2.1","2025_P1_Q2.2.2"),
    ("2025_P1_Q7.3.1","2025_P1_Q7.3.2"),
    ("2025_P1_Q5.1","2025_P1_Q5.2"),
])
def test_linked_classroom_continuation_and_explore_controls(tmp_path,monkeypatch,browser,family):
    with running(tmp_path,monkeypatch,candidate_review=True) as s:
        page=browser.new_page(viewport={"width":1200,"height":850})
        try:
            enter(page,s);click(page,"go:classrooms");click(page,"class:1")
            page.locator("#v7question").select_option(family[0])
            click(page,"open")
            first=s.tutor_session["variant"][1]
            frame,_=keyboard(page)
            click(page,"teacher:focus")
            pw.expect(frame.locator("#sbc")).to_be_focused()
            click(page,"walk")
            pw.expect(page.locator(".teacher-example")).to_be_visible()
            if family[0].endswith("Q5.1"):
                pw.expect(page.locator(".teacher-board svg").first).to_be_visible()
            click(page,"lesson:next")
            second=s.tutor_session["variant"][1]
            assert second["variant_set_id"]==first["variant_set_id"]
            assert s.tutor_session["anchor"].problem_id==family[1]
        finally:
            page.close()


@pytest.mark.parametrize("teacher,walkthrough,submit_from", [
    (0, False, "prominent"),
    (0, True, "keyboard"),
    (1, False, "prominent"),
    (2, False, "keyboard"),
])
def test_variant_submission_in_every_classroom_phase(tmp_path, monkeypatch, browser, teacher, walkthrough, submit_from):
    """Exercise the real V7 UI and native /grade route, including guided practice."""
    from tutor.learner_feedback import _roots
    with running(tmp_path, monkeypatch) as s:
        page = browser.new_page(viewport={"width": 390, "height": 844})
        # Select the first actual authorized variant so the wrong-sign case is reproducible.
        page.add_init_script("Math.random = () => 0;")
        try:
            enter(page, s)
            click(page, "go:classrooms")
            click(page, f"class:{teacher}")
            page.locator("#v7question").select_option("2025_P1_Q1.1.1")
            click(page, "open")
            if walkthrough:
                click(page, "walk")
                pw.expect(page.locator(".teacher-example")).to_be_visible()
            frame, f = keyboard(page)
            top = page.get_by_role("button", name="Submit practice working")
            pw.expect(top).to_be_visible()
            pw.expect(top).to_be_enabled()
            pw.expect(frame.locator(".act.done")).to_be_visible()
            # Empty submission must not manufacture a result or evidence record.
            top.click()
            pw.expect(page.locator("#v7error")).to_contain_text("Enter your mathematical working first")
            assert call(s, "/v7/summary")[1]["variant_rehearsals"] == 0
            item = s.tutor_session["variant"][1]
            roots = _roots(item.get("expected_answer") or item.get("expected"))
            root = next(r for r in roots if r and -r not in roots)
            f.evaluate("(line) => window.MethodKeyboard.restoreWorking([line], '')", f"x={-root}")
            submit = top if submit_from == "prominent" else frame.locator(".act.done")
            with page.expect_response(lambda r: r.url.endswith("/grade")) as response:
                submit.click()
            result = response.value.json()
            assert result["variant_id"] == item["variant_id"]
            assert result["formative_only"] and not result["independent_assessment"]
            assert result["mark"]["awarded"] < result["mark"]["total"]
            assert result["instruction"]["heading"] == "Sign error in the root"
            page.locator("#app[aria-busy=false]").wait_for(timeout=30000)
            pw.expect(page.locator("#native-feedback")).to_contain_text("Sign error")
            assert s.tutor_session["variant"][1]["variant_id"] == item["variant_id"]
            pw.expect(top).to_be_enabled()
            assert call(s, "/v7/summary")[1]["variant_rehearsals"] == 1
            # Correct the same variant, not an unrelated prompt.
            frame, _ = fill_current_variant(s, page)
            with page.expect_response(lambda r: r.url.endswith("/grade")) as response:
                top.click()
            corrected = response.value.json()
            assert corrected["variant_id"] == item["variant_id"]
            assert corrected["mark"] == {"awarded": 2, "total": 2}
            assert corrected["formative_only"] and not corrected["independent_assessment"]
            page.locator("#app[aria-busy=false]").wait_for(timeout=30000)
            assert s.tutor_session["variant"] is None
            pw.expect(page.locator("#native-feedback")).to_contain_text("Method marks: 2 / 2")
            summary = call(s, "/v7/summary")[1]
            assert summary["variant_rehearsals"] == 2 and summary["typed_attempts"] == 0
        finally:
            page.close()


def test_shared_teacher_conversation_current_work_and_late_reply(tmp_path, monkeypatch, browser):
    """Line comments and general chat project one ledger, even during provider latency."""
    import threading
    from tutor import v7_application, llm_transport
    entered, release = threading.Event(), threading.Event()
    with running(tmp_path, monkeypatch) as s:
        monkeypatch.setattr(v7_application.llm_config, "can_send", lambda task: task == "inline")
        def delayed(*args, **kwargs):
            entered.set()
            release.wait(15)
            return {"model": "test", "choices": [{"message": {"content": "Good, the zero-product step is relevant. Check each factor."}}]}
        monkeypatch.setattr(llm_transport, "post", delayed)
        page = browser.new_page(viewport={"width": 1300, "height": 900})
        requests = []
        page.on("request", lambda r: requests.append(r.post_data_json)
                if r.url.endswith("/v7/classroom") and r.method == "POST" else None)
        try:
            enter(page, s); click(page, "go:classrooms"); click(page, "class:1")
            page.locator("#v7question").select_option("2025_P1_Q1.1.1")
            click(page, "open"); click(page, "original")
            frame, f = keyboard(page)
            f.evaluate("(lines) => window.MethodKeyboard.restoreWorking(lines, '')",
                       ["x+5=0 or x-2=0", "x=-5 or x=2"])
            frame.locator(".line-comment").first.fill("is this step relevant")
            frame.locator(".line-send").first.click()
            pw.expect(frame.locator("#sendInline")).to_be_enabled()
            assert entered.wait(5)
            pw.expect(frame.locator("#inlineReply")).to_contain_text("is this step relevant")
            first_reply = requests[0]["history"][0]["content"]
            frame.locator("#sbc").fill("this is so fucken hard")
            frame.locator("#sendInline").click()
            pw.expect(frame.locator("#inlineReply")).to_contain_text("Both roots")
            second = [r for r in requests if r.get("local_only")][-1]
            assert second["notebook"]["line"] == 2
            assert second["history"][0]["content"] == first_reply
            assert second["history"][1]["role"] == "assistant"
            # Completing the first external call cannot rewrite already-seen history.
            with page.expect_response(lambda r: r.url.endswith("/v7/classroom") and not r.request.post_data_json.get("local_only")):
                release.set()
            frame.locator(".line-comment").nth(1).fill("i said its hard bro")
            frame.locator(".line-send").nth(1).click()
            pw.expect(frame.locator(".line-advice").nth(1)).to_contain_text("explaining it the same way is not helping")
            pw.expect(frame.locator("#inlineReply")).to_contain_text("i said its hard bro")
            last = [r for r in requests if r.get("local_only")][-1]
            assert len(last["history"]) == 5
            assert last["history"][1] == second["history"][1]
            assert "Good, the zero-product step is relevant" not in frame.locator("#inlineReply").inner_text()
            assert call(s, "/v7/summary")[1]["typed_attempts"] == 0
        finally:
            release.set()
            page.close()
