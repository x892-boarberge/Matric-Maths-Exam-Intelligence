"""Actual V7 engine behind the authenticated hosted rehearsal gateway."""
import hashlib
import os
import sys
from pathlib import Path

import pytest
from starlette.testclient import TestClient

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from scripts.hosted_founder import Settings, create_app, configure_models, MAX_BODY

ORIGIN = "https://founder.example.invalid"
PASSWORD = "synthetic_test_only_" + "s" * 30
AUTH = ("founder", PASSWORD)


def settings(tmp_path):
    return Settings(ORIGIN, hashlib.sha256(PASSWORD.encode()).digest(), tmp_path, False)


def post(client, path, body, **kw):
    return client.post(path, json=body, auth=AUTH, headers={"Origin": ORIGIN}, **kw)


def test_private_gateway_real_marking_and_persistence(tmp_path):
    config = settings(tmp_path)
    with TestClient(create_app(config), base_url=ORIGIN) as c:
        assert c.get("/healthz").text == "ready"
        for path in ("/", "/v7/application.js", "/v7_keyboard.html", "/v7/questions?paper=2025_P1",
                     "/v7/summary", "/founder/exam?paper=2025_P1", "/founder/research"):
            r = c.get(path)
            assert r.status_code == 401
            assert r.headers["cache-control"] == "no-store"
            assert "WWW-Authenticate" in r.headers
            assert c.get(path, auth=("founder", "wrong")).status_code == 401
        assert c.get("/", auth=AUTH, headers={"host": "evil.invalid"}).status_code == 403
        assert c.get("/", auth=AUTH, headers={"Sec-Fetch-Site": "cross-site"}).status_code == 403
        assert c.get("/next_question", auth=AUTH, headers={"Origin": "https://other.invalid"}).status_code == 403
        assert c.get("/docs", auth=AUTH).status_code == 404
        assert c.get("/founder/status", auth=AUTH).json()["real_learner_data_allowed"] is False
        r = c.get("/", auth=AUTH)
        assert r.status_code == 200 and "/v7/application.js" in r.text
        assert r.headers["content-security-policy"]
        assert PASSWORD not in r.text
        assert c.get("/v7_keyboard.html", auth=AUTH).status_code == 200
        assert c.get("/v7/application.js", auth=AUTH).status_code == 200
        assert len(c.get("/v7/papers", auth=AUTH).json()) == 4
        questions = c.get("/v7/questions?paper=2025_P1", auth=AUTH).json()
        assert any(x["question_id"] == "2025_P1_Q1.1.1" for x in questions)
        assert c.get("/v7/question-page?paper=2025_P1&page=3", auth=AUTH).status_code == 200
        assert c.get("/founder/exam?paper=2025_P1", auth=AUTH).content.startswith(b"%PDF")
        assert c.get("/founder/research", auth=AUTH).status_code == 200
        assert c.get("/v7/sensitivity?scenario=complete&estimand=learner_weighted",
                     auth=AUTH).json()["synthetic_only"] is True
        q = c.get("/next_question?question_id=2025_P1_Q1.1.1", auth=AUTH).json()
        lines = ["x+5=0 or x-2=0", "x=-5 or x=2"]
        note = {"line": 2, "latex": lines[-1], "working": lines, "comment": "this is so hard"}
        classroom = {"session_id": q["session_id"], "mode": "explore_first",
                     "history": [{"role": "user", "content": note["comment"]}],
                     "notebook": note, "local_only": True}
        assert c.post("/v7/classroom", auth=AUTH, json=classroom).status_code == 403
        assert c.post("/v7/classroom", auth=AUTH, json=classroom,
                      headers={"Origin": "https://evil.invalid"}).status_code == 403
        assert post(c, "/v7/classroom", classroom).status_code == 200
        assert "Both roots" in post(c, "/v7/classroom", classroom).json()["text"]
        assert c.post("/grade", json={"x": "y"}, headers={"Origin": ORIGIN}).status_code == 401
        assert c.post("/grade", auth=AUTH, content=b"x" * (MAX_BODY + 1),
                      headers={"Origin": ORIGIN, "Content-Type": "application/json"}).status_code == 413
        result = post(c, "/grade", {"session_id": q["session_id"], "learner_lines_latex": lines,
                                    "attempt_id": "hosted-synthetic-1"}).json()
        assert result["mark"] == {"awarded": 2, "total": 2}
        assert c.get("/v7/summary", auth=AUTH).json()["typed_attempts"] == 1
    # Restarting with the same mounted volume preserves founder-only records.
    with TestClient(create_app(config), base_url=ORIGIN) as c:
        assert c.get("/v7/summary", auth=AUTH).json()["typed_attempts"] == 1


def test_http_never_challenges_for_password(tmp_path):
    with TestClient(create_app(settings(tmp_path)), base_url=ORIGIN.replace("https:", "http:")) as c:
        r = c.get("/")
        assert r.status_code == 400 and "WWW-Authenticate" not in r.headers
        # Emulate actual trusted host's HTTPS edge header.
        assert c.get("/", auth=AUTH, headers={"X-Forwarded-Proto": "https"}).status_code == 200


def test_configuration_fails_closed(monkeypatch):
    monkeypatch.setenv("MM_FOUNDER_ORIGIN", ORIGIN)
    monkeypatch.setenv("MM_FOUNDER_PASSWORD", "weak")
    with pytest.raises(ValueError, match="password"):
        Settings.from_env()
    monkeypatch.setenv("MM_FOUNDER_PASSWORD", PASSWORD)
    monkeypatch.delenv("RAILWAY_VOLUME_MOUNT_PATH", raising=False)
    with pytest.raises(ValueError, match="volume"):
        Settings.from_env()
    monkeypatch.setenv("MATRICMATH_LLM_FREE_URL", "https://wrong.invalid")
    monkeypatch.setenv("MM_FOUNDER_CLASSROOM_KEY", "test-only")
    monkeypatch.setenv("MM_FOUNDER_RESEARCH_KEY", "test-only")
    with pytest.raises(ValueError, match="distinct"):
        configure_models(True)
    configure_models(False)
    assert "MATRICMATH_LLM_FREE_URL" not in os.environ
    assert os.environ["MATRICMATH_LLM_OFF"] == "1"
