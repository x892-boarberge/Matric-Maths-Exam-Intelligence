"""CI-only loopback simulation of HTTPS edge; never contacts external models."""
import argparse
import base64
import json
import os
import urllib.request
import urllib.error

BASE = "http://127.0.0.1:18080"
ORIGIN = "https://founder.example.invalid"

def request(path, *, auth=True, body=None):
    headers = {"Host": "founder.example.invalid", "X-Forwarded-Proto": "https"}
    if auth:
        headers["Authorization"] = "Basic " + base64.b64encode(
            ("founder:" + os.environ["MM_CI_PASSWORD"]).encode()).decode()
    if body is not None:
        headers.update({"Content-Type": "application/json", "Origin": ORIGIN})
    req = urllib.request.Request(BASE+path, headers=headers,
                                 data=None if body is None else json.dumps(body).encode())
    try:
        with urllib.request.urlopen(req, timeout=20) as resp:
            return resp.status, resp.read()
    except urllib.error.HTTPError as exc:
        return exc.code, exc.read()

def obj(path, body=None):
    code, raw = request(path, body=body)
    assert code == 200, (code, path)
    return json.loads(raw)

def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--after-restart", action="store_true")
    args = parser.parse_args()
    assert request("/", auth=False)[0] == 401
    assert request("/v7/summary", auth=False)[0] == 401
    assert request("/")[0] == 200
    assert obj("/founder/status")["hard_off"] is True
    if not args.after_restart:
        assert len(obj("/v7/papers")) == 4
        assert request("/v7/question-page?paper=2025_P1&page=3")[0] == 200
        assert obj("/v7/sensitivity?scenario=complete&estimand=learner_weighted")["synthetic_only"]
        q = obj("/next_question?question_id=2025_P1_Q1.1.1")
        result = obj("/grade", {"session_id": q["session_id"],
            "learner_lines_latex": ["x+5=0 or x-2=0", "x=-5 or x=2"], "attempt_id": "ci-hosted-1"})
        assert result["mark"] == {"awarded": 2, "total": 2}
    assert obj("/v7/summary")["typed_attempts"] == 1
    print("Private hosted container smoke passed" + (" after restart" if args.after_restart else ""))

if __name__ == "__main__":
    main()
