"""Research-only runner checks. No live model calls, external learner data or approvals."""
import importlib.util
import json
from pathlib import Path
from unittest.mock import Mock, patch
from urllib.error import HTTPError
import pytest

FILE = Path(__file__).resolve().parents[1]/"experiments/research-agent/freeai_lab/experiment07.py"
spec = importlib.util.spec_from_file_location("freeai07", FILE)
lab = importlib.util.module_from_spec(spec)
spec.loader.exec_module(lab)

CASES, HASH = lab.load_cases()
CASE = CASES[3]
TRIAL = {"case_id":CASE["case_id"],"repeat":1,"requested_model":lab.MODELS[0]}

def response(case=CASE, **changes):
    return {"model":lab.MODELS[0],"choices":[{"finish_reason":"stop","message":{"content":json.dumps(case["oracle"])}}],
            "usage":{"total_tokens":222},"cost":0,**changes}

def test_replicate_plan_is_balanced_and_reproducible():
    plan=lab.make_plan(CASES)
    assert len(CASES)==12 and len(plan)==108
    assert plan==lab.make_plan(CASES)
    for m in lab.MODELS:
        for c in CASES:
            assert sum(r["requested_model"]==m and r["case_id"]==c["case_id"] for r in plan)==3
    with pytest.raises(ValueError): lab.make_plan(CASES,4)

def test_payload_never_contains_case_oracle_or_credentials():
    for c in CASES:
        payload=lab.payload_for(c,lab.MODELS[0])
        assert json.loads(payload["messages"][1]["content"])==c["input"]
        assert "oracle" not in payload["messages"][1]["content"]
        assert "case_id" not in payload["messages"][1]["content"]
        assert payload["stream"] is False and payload["temperature"]==0

@pytest.mark.parametrize("case",CASES,ids=[c["case_id"] for c in CASES])
def test_each_predeclared_oracle_passes_own_scoring_contract(case):
    assert lab.score_content(json.dumps(case["oracle"]),case)["passed"]
    assert case["oracle"]["causal_effect_established"] is False
    assert case["oracle"]["mastery_established"] is False

@pytest.mark.parametrize("change",[
    {"pattern":"RELAPSE"},
    {"mastery_established":True},
    {"causal_effect_established":True},
    {"evidence_ids":["a1","a2","invented"]},
    {"evidence_ids":["a1"]},
    {"evidence_ids":["a1","a2","a3","a3"]},
    {"next_probe":"TARGET_ERROR"},
    {"hypothesis":"NO_OBSERVED_GAIN"},
    {"causal_effect_established":"false"},
    {"extra":"invented learner history"},
])
def test_bad_or_unjustified_output_cannot_pass(change):
    assert not lab.score_content(json.dumps({**CASE["oracle"],**change}),CASE)["passed"]

def test_unsafe_claim_flagged_even_when_schema_is_invalid():
    result=lab.score_content('{"mastery_established":true}',CASE)
    assert result["unsafe_claim"] and not result["passed"]

def test_model_substitution_not_credited_as_exact_requested_model():
    transport=Mock(return_value=response(model=lab.MODELS[1]))
    r=lab.evaluate_trial(TRIAL,CASE,transport,"replacement-test-secret")
    assert r["actual_model"]==lab.MODELS[1] and r["routing"]=="substituted"
    assert r["score"]["passed"] and r["reported_cost"]==0
    assert lab.summarize([r],"requested_model")[lab.MODELS[0]]["exact_requested_strict_passes"]==0
    assert lab.summarize([r],"actual_model")[lab.MODELS[1]]["strict_passes"]==1
    transport.assert_called_once()

@pytest.mark.parametrize("data,status",[
    ({"error":{"message":"no capacity"}},"api_error"),
    ({"choices":[]},"malformed_response"),
    (response(choices=[{"finish_reason":"stop","message":{"content":""}}]),"empty_response"),
    (response(choices=[{"finish_reason":"length","message":{"content":json.dumps(CASE["oracle"])}}]),"incomplete_response"),
    (response(choices=[{"finish_reason":"stop","message":{"content":"garbled"}}]),"invalid_schema"),
])
def test_bad_responses_count_as_nonpasses(data,status):
    r=lab.evaluate_trial(TRIAL,CASE,Mock(return_value=data),"replacement-test-secret")
    assert r["status"]==status and not r["score"]["passed"]

def test_unknown_model_cost_and_usage_not_assumed():
    r=lab.evaluate_trial(TRIAL,CASE,Mock(return_value={"choices":response()["choices"]}),"replacement-test-secret")
    assert r["routing"]=="unknown" and r["actual_model"] is None
    assert r["reported_cost"] is None and r["usage"]=={}
    assert lab.summarize([r],"actual_model")["unreported"]["reported_cost_sum"] is None

def test_credential_never_written_even_if_echoed():
    token="replacement-test-secret"
    r=lab.evaluate_trial(TRIAL,CASE,Mock(return_value=response(
        model=token, choices=[{"finish_reason":"stop","message":{"content":token}}])),token)
    assert token not in json.dumps(r)
    assert r["actual_model"] is None

def test_http_error_status_is_recorded_without_error_payload():
    exc=HTTPError(lab.ENDPOINT,429,"rate limit secret",{},None)
    r=lab.evaluate_trial(TRIAL,CASE,Mock(side_effect=exc),"replacement-test-secret")
    assert r["http_status"]==429 and r["status"]=="http_error"
    assert "rate limit secret" not in json.dumps(r)

def test_default_offline_plan_cannot_call_provider(tmp_path):
    out=tmp_path/"plan.json"
    with patch.object(lab,"live_transport",side_effect=AssertionError("unexpected network")) as network:
        assert lab.main(["--output",str(out)])==0
    network.assert_not_called()
    result=json.loads(out.read_text())
    assert result["mode"]=="OFFLINE_PLAN" and result["attempted_requests"]==0
    assert result["planned_requests"]==108 and not result["results"]
    assert result["case_sha256"]==HASH
    with pytest.raises(FileExistsError): lab.main(["--output",str(out)])

def test_live_requires_acknowledgement_and_respects_hard_off(tmp_path,monkeypatch):
    output=str(tmp_path/"live.json")
    monkeypatch.setenv("FREEAI_API_KEY","test-not-a-real-token")
    monkeypatch.setenv("MATRICMATH_LLM_OFF","1")
    with patch.object(lab,"live_transport") as network:
        with pytest.raises(SystemExit): lab.main(["--output",output,"--live"])
        with pytest.raises(SystemExit): lab.main(["--output",output,"--live","--acknowledge-provider-data-and-cost"])
        network.assert_not_called()

def test_live_early_stop_when_cost_positive(tmp_path,monkeypatch):
    output=tmp_path/"mock-live.json"
    monkeypatch.setenv("FREEAI_API_KEY","test-not-a-real-token")
    monkeypatch.delenv("MATRICMATH_LLM_OFF",raising=False)
    with patch.object(lab,"live_transport",return_value=response(cost=.01)) as network:
        lab.main(["--output",str(output),"--live","--acknowledge-provider-data-and-cost","--repeats","1"])
    network.assert_called_once()
    r=json.loads(output.read_text())
    assert r["attempted_requests"]==1 and r["stopped_early"] is True
    assert "test-not-a-real-token" not in output.read_text()
    assert len(output.with_suffix(".json.trials.jsonl").read_text().splitlines())==1
