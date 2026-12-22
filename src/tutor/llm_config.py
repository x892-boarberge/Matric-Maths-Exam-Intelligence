"""Server-side task routing; credentials and learner-data permissions fail closed.

Provider/tier are server configuration, never client input. Default absence of
configuration or the hard-off flag leaves the deterministic engine available.
Only trusted code may set an input scope; free-form learner data is blocked
until the data flow is specifically approved or the input is synthetic.
"""
import os
from contextlib import contextmanager
from contextvars import ContextVar
from math import isfinite
from urllib.parse import urlsplit

FREEAI = "https://www.freeai.com/api/v1/chat/completions"
OPENAI = "https://api.openai.com/v1/chat/completions"
DEEPSEEK = "https://api.deepseek.com/chat/completions"
_ENDPOINTS = {"freeai":FREEAI, "openai":OPENAI, "deepseek":DEEPSEEK}
_SECRET_NAMES = {"freeai":"FREEAI_API_KEY","openai":"OPENAI_API_KEY","deepseek":"DEEPSEEK_API_KEY"}
_TASKS = frozenset({"conversation","classroom","inline","phrasing","meta","diagnosis","alternative","research"})
_BEAM = "cheaperinference/beam-contributor"
_GLYPH = "cheaperinference/glyph-cluster"
_NEMOTRON = "cheaperinference/nemotron-3.5-lightning-free"
_FREEAI_ROUTES = {t:(_GLYPH if t in {"diagnosis","research"} else _NEMOTRON if t=="alternative" else _BEAM) for t in _TASKS}
_tier = ContextVar("methodmarker_provider_tier", default="free")
_input_scope = ContextVar("methodmarker_llm_input_scope", default="unapproved_learner")


@contextmanager
def provider_scope(tier: str):
    """For trusted server code after entitlement verification; not HTTP input."""
    if tier not in {"free","premium","research"}:
        raise ValueError("unknown LLM entitlement")
    token = _tier.set(tier)
    try:
        yield
    finally:
        _tier.reset(token)


@contextmanager
def input_scope(scope: str):
    """Trusted caller classification. Never derive this from a client flag."""
    if scope not in {"synthetic","approved_learner","unapproved_learner"}:
        raise ValueError("unknown LLM input classification")
    token = _input_scope.set(scope)
    try:
        yield
    finally:
        _input_scope.reset(token)


def _flag(value):
    return str(value).strip().lower() in {"1","true","yes"}


def _tier_setting(name, default=""):
    return os.environ.get("MATRICMATH_LLM_"+_tier.get().upper()+"_"+name, default)


def _setting(name, default=""):
    if _tier.get()!="free" or _tier_setting("PROVIDER"):
        return _tier_setting(name, default)
    return _tier_setting(name,os.environ.get("MATRICMATH_LLM_"+name,default))


def is_forced_off():
    return _flag(os.environ.get("MATRICMATH_LLM_OFF",""))


def current_tier():
    return _tier.get()


def provider_name():
    configured=_tier_setting("PROVIDER").strip().lower()
    if configured:
        return configured
    url=_setting("URL").rstrip("/")
    return next((k for k,v in _ENDPOINTS.items() if url==v),"custom")


def get_url():
    provider=provider_name()
    if provider in _ENDPOINTS:
        expected=_ENDPOINTS[provider]
        override=_setting("URL").rstrip("/")
        # Prevent a named-provider secret being forwarded to another host.
        return expected if not override or override==expected else ""
    if provider!="custom":
        return ""
    return _setting("URL")


def get_key():
    provider=provider_name()
    configured=_setting("KEY")
    if configured:
        return configured
    # A dedicated named-provider secret is only used on its exact endpoint.
    # Separate paid vs research accounts require dedicated tier keys; no
    # fallback to standard or general-provider credentials on these tiers.
    if _tier.get()=="free" and provider in _SECRET_NAMES and get_url()==_ENDPOINTS[provider]:
        return os.environ.get(_SECRET_NAMES[provider],"")
    return ""


def get_model(task="conversation"):
    if task not in _TASKS:
        raise ValueError("unknown LLM task")
    provider=provider_name()
    explicit=_tier_setting(task.upper()+"_MODEL") or _setting("MODEL")
    if explicit:
        return explicit
    if provider=="freeai":
        return _FREEAI_ROUTES[task]
    if provider=="deepseek":
        return "deepseek-flash"
    return "gpt-4o-mini"


def get_timeout(task="conversation"):
    if task not in _TASKS:
        raise ValueError("unknown LLM task")
    default=25 if provider_name()=="freeai" else 8
    if provider_name()=="freeai" and task in {"diagnosis","alternative"}: default=45
    if task=="research": default=60
    try:
        value=float(_tier_setting(task.upper()+"_TIMEOUT") or _setting("TIMEOUT",str(default)))
        cap=90. if task=="research" else 60. if task in {"diagnosis","alternative"} else 30.
        return min(cap,max(.5,value)) if isfinite(value) else default
    except ValueError:
        return default


def valid_endpoint(url):
    try:
        u=urlsplit(url)
        # No user info, query-string credentials, redirects or fragment.
        if u.username or u.password or not u.hostname or u.fragment or u.query:
            return False
        _=u.port
        return u.scheme=="https" or (u.scheme=="http" and u.hostname in {"localhost","127.0.0.1","::1"})
    except (ValueError,TypeError):
        return False


def is_enabled(task="conversation"):
    if is_forced_off() or not valid_endpoint(get_url()):
        return False
    model=get_model(task)
    provider=provider_name()
    if (_tier.get()=="premium" and provider not in {"openai","custom"}) or (_tier.get()=="free" and provider=="openai"):
        return False
    if _tier.get()=="free" and provider=="deepseek" and not _flag(_tier_setting("ALLOW_BILLED_PROVIDER")):
        return False
    if not model or (provider=="freeai" and model not in set(_FREEAI_ROUTES.values())):
        return False
    # Named remote providers require a secret. A custom HTTPS gateway also
    # requires one; local HTTP test/model endpoints may omit it.
    return bool(get_key()) or urlsplit(get_url()).hostname in {"localhost","127.0.0.1","::1"}


def can_send(task, *, data_class="learner"):
    if not is_enabled(task):
        return False
    scope=_input_scope.get()
    if _tier.get()=="research":
        return task=="research" and scope=="synthetic"
    if task=="research":
        return False
    if data_class=="derived":
        return task in {"phrasing","meta"}
    if data_class!="learner":
        return False
    return scope=="synthetic" or (scope=="approved_learner" and _flag(_tier_setting("LEARNER_DATA_APPROVED")))


def prepare_payload(payload, url=None):
    prepared=dict(payload)
    if urlsplit(url or get_url()).hostname=="api.deepseek.com":
        prepared["thinking"]={"type":"disabled"}
    return prepared


def get_call_budget():
    """Bound requests in this process; provider/project budgets still needed."""
    try:
        return max(0,min(100000,int(_tier_setting("MAX_CALLS","200"))))
    except ValueError:
        return 0


def approved_classroom_substitution(task, actual):
    """Bounded founder-only routing flexibility, never a diagnosis or research override."""
    return (provider_name()=="freeai" and _tier.get()=="free" and _input_scope.get()=="synthetic"
            and task in {"classroom","inline"}
            and _flag(_tier_setting("ALLOW_CLASSROOM_MODEL_SUBSTITUTION"))
            and actual in {_BEAM,_GLYPH,_NEMOTRON})


# FreeAI's live response uses exact short IDs for the same known model.
# Map only these observed names; never strip arbitrary namespace prefixes.
_FREEAI_RETURN_NAMES={name:name for name in (_BEAM,_GLYPH,_NEMOTRON)}
_FREEAI_RETURN_NAMES.update({name.split("/",1)[1]:name for name in (_BEAM,_GLYPH,_NEMOTRON)})

def canonical_freeai_model(value):
    return _FREEAI_RETURN_NAMES.get(value) if isinstance(value,str) else None


def response_model_matches(requested, actual):
    if provider_name()=="freeai":
        return canonical_freeai_model(actual)==requested
    return actual==requested
