"""The local harness uses the real application paths, with fake transport in CI."""
import json
import os
from unittest.mock import patch
from scripts.verify_founder_llm import evaluate

def test_harness_routes_all_ten_cases_and_does_not_certify_quality(monkeypatch):
    from tutor import llm_transport
    from tutor.n08_loader import load_n08_library
    for name in list(os.environ):
        if name.startswith("MATRICMATH_LLM_"):
            monkeypatch.delenv(name)
    for tier,budget in (("FREE","9"),("RESEARCH","1")):
        for k,v in {"PROVIDER":"freeai","KEY":"synthetic-test-only-token","MAX_CALLS":budget}.items():
            monkeypatch.setenv(f"MATRICMATH_LLM_{tier}_{k}",v)
    monkeypatch.setattr(llm_transport,"_CALLS",{})
    monkeypatch.setattr(llm_transport,"_FREEAI_BLOCKED",set())
    mid="M_ALG_SIGN_FLIP_FACTOR"
    assert mid in load_n08_library().by_misconception
    def fake(url,key,payload,timeout):
        system=payload["messages"][0]["content"]
        content="Check that the operation preserves equality."
        if "Return ONLY JSON" in system:
            content=json.dumps({"misconception_id":mid,"evidence":"x=5"})
        elif "Identify the earliest evidenced" in system:
            content=json.dumps({"line":2,"quote":"x=5","explanation":"Subtract 5 from both sides.","next_step":"x=-5"})
        elif "tranporse" in " ".join(m["content"] for m in payload["messages"]):
            content="Yes, your factors are correctly split. Subtract 5 from both sides of the first factor equation and add 2 to both sides of the second."
        elif "Active question: Solve for x: 5x^2+2=-9x" in system:
            content="Add 9x to both sides: 5x^2+9x+2=0. In the quadratic formula a=5, b=9, c=2."
        elif "follow-up checks" in system:
            content=json.dumps({"checks":["CHECK_SELECTION_BIAS"]})
        return {"model":payload["model"],"choices":[{"finish_reason":"stop","message":{"content":content}}]}
    with patch.object(llm_transport,"request_json",side_effect=fake) as call:
        result=evaluate()
    assert call.call_count==result["accepted"]==result["total"]==10
    assert all(row["route_metadata"] and row["educational_quality"]=="not_yet_human_reviewed" for row in result["cases"])
    assert result["necessary_checks_passed"]==10
    assert not result["live_quality_verified"] and not result["production_approved"]
    assert "synthetic-test-only-token" not in json.dumps(result)

def test_native_answer_does_not_count_as_live_llm_educational_quality():
    from scripts.verify_founder_llm import correctness_checks
    r={"text":"Add 9x to both sides, so b=9.","advisory_text":"Check your work."}
    assert not all(correctness_checks("quadratic_transposition",r).values())
