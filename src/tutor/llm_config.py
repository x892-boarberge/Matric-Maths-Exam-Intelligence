"""Provider-neutral LLM configuration with fail-closed subscription routing.

Set MATRICMATH_LLM_FREE_URL/KEY/MODEL or the legacy MATRICMATH_LLM_URL/KEY/MODEL
for the standard tier. Set MATRICMATH_LLM_PREMIUM_URL/KEY/MODEL for paid access.
Only trusted server-side entitlement code may enter provider_scope("premium").
A missing premium configuration does not fall back to the standard provider.
MATRICMATH_LLM_OFF=1 disables every tier, including cached LLM responses.
No key or endpoint is embedded in the repository.
"""
import os
from contextlib import contextmanager
from contextvars import ContextVar
from math import isfinite
from urllib.parse import urlsplit

_tier = ContextVar("methodmarker_provider_tier", default="free")


@contextmanager
def provider_scope(tier: str):
    """For trusted application code after entitlement verification, not HTTP input."""
    if tier not in {"free", "premium"}:
        raise ValueError("unknown LLM entitlement")
    token = _tier.set(tier)
    try:
        yield
    finally:
        _tier.reset(token)


def _setting(name, default=""):
    prefix = "MATRICMATH_LLM_" + _tier.get().upper() + "_"
    # Never use a premium credential on the default/free tier, or vice versa.
    if _tier.get() == "premium":
        return os.environ.get(prefix + name, default)
    return os.environ.get(prefix + name, os.environ.get("MATRICMATH_LLM_" + name, default))


def is_forced_off() -> bool:
    return os.environ.get("MATRICMATH_LLM_OFF", "").strip().lower() in {"1", "true", "yes"}


def is_enabled() -> bool:
    if is_forced_off():
        return False
    try:
        url = urlsplit(get_url())
    except ValueError:
        return False
    if url.username or url.password or not url.hostname or url.fragment:
        return False
    return url.scheme == "https" or (
        url.scheme == "http" and url.hostname in {"localhost", "127.0.0.1", "::1"}
    )


def current_tier() -> str:
    return _tier.get()


def get_url() -> str:
    return _setting("URL")


def get_key() -> str:
    return _setting("KEY")


def get_model() -> str:
    return _setting("MODEL", "gpt-4o-mini")


def get_timeout() -> float:
    try:
        value = float(_setting("TIMEOUT", "8"))
        return min(30., max(0.5, value)) if isfinite(value) else 8.
    except ValueError:
        return 8.0


def prepare_payload(payload: dict, url: str | None = None) -> dict:
    """Select the provider-specific non-thinking option for bounded coaching.

    DeepSeek supports thinking by default; for the short advisory requests
    in MethodMarker explicitly disable it. Other compatible providers receive
    the existing OpenAI-format request unchanged.
    """
    prepared = dict(payload)
    if urlsplit(url or get_url()).hostname == "api.deepseek.com":
        prepared["thinking"] = {"type": "disabled"}
    return prepared
