"""Bounded advisory conversation. No model receives a write or identity tool."""
import json

from . import llm_config
from .llm_transport import post as _post
from .tools import tool_schema, call_tool

_READ_ONLY = {"tool_diagnose","tool_hint_level","tool_intervention","tool_misconception_context"}


def converse_turn(history, system_prompt, learner_id="anonymous", max_tool_rounds=1):
    def fail(code, messages=None, calls=None):
        return {"assistant_text":"","tool_calls_made":calls or [],
                "raw_messages":messages or [],"error":code}
    if not llm_config.can_send("conversation"):
        return fail("llm_disabled")
    if not isinstance(history,list) or len(history)>20 or not history:
        return fail("invalid_history")
    if any(not isinstance(m,dict) or m.get("role") not in {"user","assistant"} or
           not isinstance(m.get("content"),str) or not 0<len(m["content"])<=4000 for m in history):
        return fail("invalid_history")
    if history[-1]["role"]!="user":
        return fail("invalid_history")
    messages=[{"role":"system","content":str(system_prompt)[:6000]}]+[
        {"role":m["role"],"content":m["content"]} for m in history]
    tools=[t for t in tool_schema() if t["function"]["name"] in _READ_ONLY]
    calls_made=[]
    max_tool_rounds=1 if max_tool_rounds else 0
    for round_i in range(max_tool_rounds+1):
        last=round_i==max_tool_rounds
        payload={"model":llm_config.get_model("conversation"),"messages":messages,
                 "temperature":.3,"max_tokens":200}
        if not last:
            payload.update(tools=tools,tool_choice="auto")
        try:
            data=_post(llm_config.get_url(),llm_config.get_key(),payload,llm_config.get_timeout("conversation"),task="conversation")
            msg=data["choices"][0]["message"]
            text=(msg.get("content") or "").strip()
            calls=msg.get("tool_calls") or []
        except (ValueError,OSError,KeyError,TypeError,IndexError,AttributeError):
            return fail("provider_unavailable",messages,calls_made)
        if text:
            # Advisory only; do not execute tools returned together with text.
            return {"assistant_text":text,"tool_calls_made":calls_made,"raw_messages":messages,"error":None}
        if last or not isinstance(calls,list) or not 1<=len(calls)<=2:
            return fail("invalid_tool_round",messages,calls_made)
        messages.append({"role":"assistant","content":None,"tool_calls":calls})
        for c in calls:
            try:
                fn=c["function"]
                name=fn["name"]
                args=json.loads(fn.get("arguments") or "{}")
                if name not in _READ_ONLY or not isinstance(args,dict) or len(json.dumps(args))>4000:
                    raise ValueError
                # A native diagnostic tool must not recurse into remote
                # diagnosis or accept model-provided entitlement.
                with llm_config.input_scope("unapproved_learner"):
                    result=call_tool(name,args)
                calls_made.append({"name":name,"result":result})
                messages.append({"role":"tool","tool_call_id":str(c["id"])[:128],"content":json.dumps(result)})
            except (KeyError,TypeError,ValueError):
                return fail("invalid_tool_call",messages,calls_made)
    return fail("max_rounds",messages,calls_made)
