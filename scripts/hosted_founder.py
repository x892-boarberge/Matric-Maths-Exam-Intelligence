"""Single-founder HTTPS gateway for the unchanged loopback V7 engine.

Only synthetic practice is authorized. Not a multi-user production server.
"""
from __future__ import annotations

import base64
import binascii
from contextlib import asynccontextmanager
from dataclasses import dataclass
import hashlib
import os
from pathlib import Path
import re
import secrets
import sys
import threading
from urllib.parse import urlsplit

import httpx
from starlette.applications import Starlette
from starlette.requests import Request
from starlette.responses import PlainTextResponse, Response
from starlette.routing import Route

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))
MAX_BODY = 128000  # Native request contract.
MAX_QUERY = 4096
PUBLIC_GET = frozenset({
    "/", "/index.html", "/v7_keyboard.html", "/v7/application.css",
    "/v7/application.js", "/v7/keyboard.css", "/v7/math-display.js",
    "/v7/papers", "/v7/questions", "/v7/question-page", "/v7/variant-diagram",
    "/v7/sensitivity", "/v7/records", "/v7/summary",
    "/founder/exam", "/founder/research", "/founder/status", "/founder/variants",
    "/next_question",
    "/libs/jquery.min.js", "/libs/mathquill.min.js", "/libs/mathquill.min.css",
})
PUBLIC_POST = frozenset({"/grade", "/v7/classroom", "/v7/lesson", "/v7/records",
                        "/v7/transition", "/founder/research/checks"})
PASS_HEADERS = ("content-type", "content-security-policy", "content-disposition")
SECURITY_HEADERS = {"Cache-Control": "no-store", "Referrer-Policy": "no-referrer",
                    "X-Content-Type-Options": "nosniff", "X-Frame-Options": "SAMEORIGIN",
                    "Strict-Transport-Security": "max-age=31536000",
                    "Permissions-Policy": "camera=(), microphone=(), geolocation=()",
                    "X-Robots-Tag": "noindex, nofollow"}
CHALLENGE = 'Basic realm="MethodMarker founder rehearsal", charset="UTF-8"'


@dataclass(frozen=True)
class Settings:
    origin: str
    password_digest: bytes
    state: Path
    llm: bool
    candidate_review: bool = True

    @classmethod
    def from_env(cls):
        # A domain must be explicitly assigned by the platform or operator.
        origin = os.environ.get("MM_FOUNDER_ORIGIN") or (
            "https://" + os.environ.get("RAILWAY_PUBLIC_DOMAIN", ""))
        u = urlsplit(origin)
        if not re.fullmatch(r"https://[a-zA-Z0-9.-]+(?::443)?", origin) or not u.hostname:
            raise ValueError("Set MM_FOUNDER_ORIGIN to the exact HTTPS service origin.")
        password = os.environ.get("MM_FOUNDER_PASSWORD", "")
        if not re.fullmatch(r"[A-Za-z0-9_-]{32,128}", password):
            raise ValueError("Set a private randomly generated founder password (32–128 URL-safe characters).")
        # Fail closed if the persistent volume wasn't attached. Never use
        # the checkout's learner database or silently use an ephemeral file.
        if os.environ.get("RAILWAY_VOLUME_MOUNT_PATH") != "/state":
            raise ValueError("Attach the service's persistent volume at /state.")
        state = Path("/state")
        if not state.is_dir() or state.is_symlink():
            raise ValueError("Persistent state directory is unavailable.")
        return cls(origin, hashlib.sha256(password.encode("ascii")).digest(), state,
                   os.environ.get("MM_FOUNDER_ENABLE_LLM", "0") == "1")


def configure_models(enabled):
    classroom = os.environ.get("MM_FOUNDER_CLASSROOM_KEY", "")
    research = os.environ.get("MM_FOUNDER_RESEARCH_KEY", "")
    if enabled and (not classroom or not research or classroom == research):
        raise ValueError("Enable live synthetic probes only with distinct private classroom and research FreeAI keys.")
    # Same fixed model routes and synthetic-only scope as the local launcher.
    for name in list(os.environ):
        if name.startswith("MATRICMATH_LLM_"):
            os.environ.pop(name)
    os.environ["MATRICMATH_LLM_OFF"] = "0" if enabled else "1"
    os.environ["USE_LLM_FALLBACK"] = "true" if enabled else "false"
    if enabled:
        os.environ.update({
            "MATRICMATH_LLM_FREE_PROVIDER": "freeai",
            "MATRICMATH_LLM_FREE_KEY": classroom,
            "MATRICMATH_LLM_FREE_MAX_CALLS": "50",
            "MATRICMATH_LLM_FREE_ALLOW_CLASSROOM_MODEL_SUBSTITUTION": "1",
            "MATRICMATH_LLM_RESEARCH_PROVIDER": "freeai",
            "MATRICMATH_LLM_RESEARCH_KEY": research,
            "MATRICMATH_LLM_RESEARCH_MAX_CALLS": "20",
        })


def authorized(header, password_digest):
    # Constant-time digest comparison; no credential is forwarded or logged.
    if len(header) > 512 or not header.startswith("Basic "):
        return False
    try:
        username, password = base64.b64decode(header[6:], validate=True).split(b":", 1)
    except (ValueError, binascii.Error):
        return False
    return ((secrets.compare_digest(hashlib.sha256(password).digest(), password_digest))
            and secrets.compare_digest(username, b"founder"))


def reply(code, text="", **headers):
    return PlainTextResponse(text, code, headers={**SECURITY_HEADERS, **headers})


def create_app(settings: Settings):
    from tutor.schema_migrations import create_fresh_database
    from tutor.v7_application import create_v7_server

    @asynccontextmanager
    async def lifespan(app):
        configure_models(settings.llm)
        settings.state.mkdir(parents=True, exist_ok=True)
        db = settings.state / "v7_online_synthetic.db"
        operations = settings.state / "v7_online_operations.db"
        for path in (db, operations):
            if path.is_symlink():
                raise ValueError("State must not be a symlink")
        if not db.exists():
            create_fresh_database(db)
        server = create_v7_server(port=0, store_path=db, operations_path=operations,
                                  synthetic_llm=settings.llm, provider_tier="free",
                                  candidate_review=settings.candidate_review)
        thread = threading.Thread(target=server.serve_forever, daemon=True)
        thread.start()
        app.state.upstream = f"http://127.0.0.1:{server.server_port}"
        app.state.client = httpx.AsyncClient(timeout=httpx.Timeout(100, connect=3),
                                             limits=httpx.Limits(max_connections=16),
                                             trust_env=False, follow_redirects=False)
        try:
            yield
        finally:
            await app.state.client.aclose()
            server.shutdown()
            thread.join()
            server.server_close()
            server.tutor_store.close()

    async def gateway(request: Request):
        path = request.url.path
        # Only non-sensitive readiness is public; Railway healthchecks use a
        # special hostname. Never return the native health response's anchor.
        host = request.headers.get("host", "")
        if path == "/healthz" and request.method == "GET" and host in {
            urlsplit(settings.origin).netloc, "healthcheck.railway.app"}:
            try:
                r = await request.app.state.client.get(request.app.state.upstream + "/health")
                return reply(200 if r.status_code == 200 else 503, "ready" if r.status_code == 200 else "unavailable")
            except httpx.HTTPError:
                return reply(503, "unavailable")
        if host != urlsplit(settings.origin).netloc:
            return reply(403, "Host not permitted.")
        # Railway terminates HTTPS at its edge. Refuse to issue an auth
        # challenge or serve protected resources over a non-HTTPS request.
        if request.headers.get("x-forwarded-proto") != "https" and request.url.scheme != "https":
            return reply(400, "HTTPS required.")
        landing_navigation = (path in {"/", "/index.html"} and request.method == "GET"
                              and request.headers.get("sec-fetch-mode") == "navigate"
                              and request.headers.get("sec-fetch-dest") == "document")
        if request.headers.get("sec-fetch-site") in {"cross-site", "same-site"} and not landing_navigation:
            return reply(403, "Same-origin requests only.")
        if not authorized(request.headers.get("authorization", ""), settings.password_digest):
            return reply(401, "Private founder rehearsal. Synthetic inputs only.",
                         **{"WWW-Authenticate": CHALLENGE})
        # Strict Origin validation before translating to the loopback Origin.
        # Also reject foreign origins on reads, including stateful question loads.
        origin = request.headers.get("origin")
        if (origin is not None and origin != settings.origin) or (
                request.method == "POST" and origin != settings.origin):
            return reply(403, "Same-origin requests only.")
        allowed = PUBLIC_POST if request.method == "POST" else PUBLIC_GET if request.method == "GET" else ()
        if path not in allowed:
            return reply(404, "Not found.")
        if len(request.url.query) > MAX_QUERY:
            return reply(414, "Request too large.")
        headers = {}
        body = b""
        if request.method == "POST":
            if request.headers.get("content-type", "").split(";")[0].strip().lower() != "application/json":
                return reply(415, "JSON required.")
            if request.headers.get("content-length", "").isdigit() and int(request.headers["content-length"]) > MAX_BODY:
                return reply(413, "Request too large.")
            async for chunk in request.stream():
                if len(body) + len(chunk) > MAX_BODY:
                    return reply(413, "Request too large.")
                body += chunk
            headers = {"Origin": request.app.state.upstream, "Content-Type": "application/json"}
        try:
            # Explicit allowlist, trusted loopback destination, and minimal
            # headers. Never forward Authorization, cookies, forwarding data,
            # client-supplied identity, provider options or credentials.
            target = request.app.state.upstream + path
            query = request.scope["query_string"]
            if query:
                target += "?" + query.decode("ascii")
            r = await request.app.state.client.request(request.method, target, content=body,
                                                       headers=headers)
        except (httpx.HTTPError, UnicodeError):
            return reply(503, "Classroom temporarily unavailable. Please try again.")
        result_headers = {key: r.headers[key] for key in PASS_HEADERS if key in r.headers}
        result_headers.update(SECURITY_HEADERS)
        return Response(r.content, status_code=r.status_code, headers=result_headers)

    return Starlette(routes=[Route("/{path:path}", gateway, methods=["GET", "POST"])],
                     lifespan=lifespan, debug=False)


def main():
    import uvicorn
    try:
        settings = Settings.from_env()
    except ValueError as exc:
        raise SystemExit(str(exc)) from None
    # Railway mounts volumes as root. Grant exactly this directory to the
    # dedicated runtime UID before starting any listener; do not run as root.
    if sys.platform == "linux" and os.getuid() == 0:
        os.chown(settings.state, 10001, 10001)
        os.chmod(settings.state, 0o700)
        os.setgroups([])
        os.setgid(10001)
        os.setuid(10001)
    os.environ.pop("MM_FOUNDER_PASSWORD", None)
    # One worker, one instance, one founder; never bind the native server.
    uvicorn.run(create_app(settings), host="0.0.0.0", port=int(os.environ.get("PORT", "8080")),
                workers=1, proxy_headers=False, access_log=False, limit_concurrency=32)


if __name__ == "__main__":
    main()
