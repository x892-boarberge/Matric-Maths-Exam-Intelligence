"""Single application outbound path: bounded, no redirects, no secret logging.

Remote model content is untrusted. Only advisory callers may consume it.
"""
import json
import logging
import re
import threading
import time
from urllib import request, error
from . import llm_config

_LOG = logging.getLogger("methodmarker.llm")
MAX_RESPONSE_BYTES=256_000
_LOCK=threading.Lock()
_CALLS={}
_FREEAI_BLOCKED=set()

class LLMUnavailable(ValueError):
    """Stable, non-secret error code; never include provider error payload."""
    def __init__(self, message, *, reason=None):
        super().__init__(message)
        self.reason=reason


class NoRedirect(request.HTTPRedirectHandler):
    def redirect_request(self, req, fp, code, msg, headers, newurl):
        return None


def request_json(url,key,payload,timeout):
    """Low-level transport shared by application callers, with no retry."""
    if llm_config.is_forced_off() or not llm_config.valid_endpoint(url):
        raise LLMUnavailable("llm_disabled_or_invalid_endpoint")
    body=json.dumps(llm_config.prepare_payload(payload,url),ensure_ascii=False).encode("utf-8")
    if key and key.encode("utf-8") in body:
        raise LLMUnavailable("credential_in_payload")
    if len(body)>100_000:
        raise LLMUnavailable("request_too_large")
    headers={"Content-Type":"application/json","Accept":"application/json"}
    if key:
        headers["Authorization"]="Bearer "+key
    req=request.Request(url,data=body,headers=headers,method="POST")
    opener=request.build_opener(NoRedirect())
    with opener.open(req,timeout=timeout) as resp:
        raw=resp.read(MAX_RESPONSE_BYTES+1)
    if len(raw)>MAX_RESPONSE_BYTES:
        raise LLMUnavailable("response_too_large")
    data=json.loads(raw.decode("utf-8"))
    if not isinstance(data,dict):
        raise LLMUnavailable("malformed_response")
    return data


def post(url,key,payload,timeout,*,task,data_class="learner"):
    """Application calls: verify completion and exact configured model route."""
    start=time.monotonic()
    requested=payload.get("model")
    actual=None
    status="failed"
    reason="unavailable"
    try:
        if (not llm_config.can_send(task,data_class=data_class) or
                requested!=llm_config.get_model(task)):
            raise LLMUnavailable("task_not_authorized")
        if url!=llm_config.get_url() or key!=llm_config.get_key():
            raise LLMUnavailable("provider_configuration_changed")
        tier=llm_config.current_tier()
        with _LOCK:
            if tier in _FREEAI_BLOCKED or _CALLS.get(tier,0)>=llm_config.get_call_budget():
                raise LLMUnavailable("budget_or_cost_guard")
            _CALLS[tier]=_CALLS.get(tier,0)+1
        data=request_json(url,key,payload,timeout)
        usage=data.get("usage")
        cost=data.get("cost",usage.get("cost") if isinstance(usage,dict) else None)
        if llm_config.provider_name()=="freeai" and type(cost) in (int,float) and cost>0:
            with _LOCK:
                _FREEAI_BLOCKED.add(tier)
            raise LLMUnavailable("unexpected_provider_cost")
        raw_model=data.get("model")
        if isinstance(raw_model,str) and re.fullmatch(r"[A-Za-z0-9._:/-]{1,150}",raw_model) and not (key and key in raw_model):
            actual=raw_model
        if data.get("error"):
            raise LLMUnavailable("provider_error")
        substituted=llm_config.provider_name()=="freeai" and not llm_config.response_model_matches(requested,actual)
        if substituted and not llm_config.approved_classroom_substitution(task, llm_config.canonical_freeai_model(actual)):
            raise LLMUnavailable("requested_model_not_confirmed")
        choices=data.get("choices")
        if not isinstance(choices,list) or not choices or not isinstance(choices[0],dict):
            raise LLMUnavailable("malformed_response")
        finish=choices[0].get("finish_reason")
        msg=choices[0].get("message")
        if finish not in {"stop","tool_calls"} or not isinstance(msg,dict):
            raise LLMUnavailable("incomplete_response")
        content=msg.get("content")
        if key and key in json.dumps(data,ensure_ascii=False):
            raise LLMUnavailable("credential_echo")
        if finish=="stop" and (not isinstance(content,str) or not content.strip()):
            raise LLMUnavailable("empty_response")
        status="ok"
        reason="accepted_shortlisted_substitute" if substituted else "accepted"
        return data
    except (error.URLError,OSError,ValueError,TypeError,UnicodeError) as exc:
        if isinstance(exc,error.HTTPError) and exc.code in {401,402,403,429} and llm_config.provider_name()=="freeai":
            with _LOCK:
                _FREEAI_BLOCKED.add(llm_config.current_tier())
        if isinstance(exc,LLMUnavailable):
            code=str(exc)
            reason=code if code in {
                "llm_disabled_or_invalid_endpoint","credential_in_payload","request_too_large",
                "response_too_large","malformed_response","task_not_authorized",
                "provider_configuration_changed","budget_or_cost_guard","unexpected_provider_cost",
                "requested_model_not_confirmed","provider_error","incomplete_response",
                "credential_echo","empty_response",
            } else "unavailable"
        elif isinstance(exc,error.HTTPError):
            reason={401:"authentication",403:"authorization",402:"payment_required",429:"rate_limit"}.get(exc.code,"http_error")
        elif isinstance(exc,TimeoutError) or isinstance(getattr(exc,"reason",None),TimeoutError):
            reason="timeout"
        # HTTP errors or provider exceptions can contain data/keys. Never
        # propagate provider messages into app output or logs.
        raise LLMUnavailable("provider_unavailable",reason=reason) from None
    finally:
        # Only server-configured task/model routing metadata, no prompt,
        # response, learner ID, endpoint query, raw exception or credential.
        _LOG.info("llm_route tier=%s provider=%s requested=%s returned=%s status=%s reason=%s elapsed_ms=%d",
                  llm_config.current_tier(),llm_config.provider_name(),
                  "[redacted]" if key and isinstance(requested,str) and key in requested else str(requested)[:150],
                  actual or "unreported",status,reason,round((time.monotonic()-start)*1000))
