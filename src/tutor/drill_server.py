"""
drill_server.py — Compatibility HTTP shell over Tanaka keyboard_assessment.
Also serves the keyboard HTML + libs so everything is same-origin.
"""
from __future__ import annotations

import json
import hashlib
import sys
import threading
import traceback
import uuid
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from urllib.parse import urlsplit, parse_qs

ROOT = Path(__file__).resolve().parents[2]
SRC  = ROOT / "src"
DOCS = ROOT / "docs"
if str(SRC) not in sys.path:
    sys.path.insert(0, str(SRC))

from tutor import keyboard_assessment, llm_config, llm_coach, classroom_teacher
from tutor.learner_store import open_production_store
from tutor.schemas import Problem

STORE_PATH = ROOT / "data" / "learner_store" / "learners.db"
ENGINE = None
LEARNER_ID = "tanaka"

ANCHORS = [
    Problem(
        problem_id="2023_P1_Q1.1.1",
        skill_id="algebra.quadratic.solve",
        topic="Algebra",
        subtopic="Quadratic equations",
        structure_type="routine_calculation",
        prompt="Solve for x:  x^2 + x - 12 = 0",
        expected_answer="x = -4 or x = 3",
    ),
]

class Handler(BaseHTTPRequestHandler):
    def log_message(self, *a):
        import sys as _sys, time as _time
        print(f"[{_time.strftime('%H:%M:%S')}] " + (a[0] % a[1:] if a else ""),
              file=_sys.stderr, flush=True)

    # ---------- json response ----------
    def _send(self, code, obj):
        body = json.dumps(obj, ensure_ascii=False).encode("utf-8")
        self.send_response(code)
        self.send_header("Content-Type", "application/json; charset=utf-8")
        self.send_header("Content-Length", str(len(body)))
        self.end_headers()
        self.wfile.write(body)

    # ---------- static file ----------
    def _serve_file(self, rel_path):
        target = (DOCS / rel_path).resolve()
        try:
            target.relative_to(DOCS.resolve())
        except ValueError:
            return self._send(403, {"error": "forbidden"})
        if not target.exists() or not target.is_file():
            return self._send(404, {"error": "not found"})
        ctype = {
            ".html": "text/html; charset=utf-8",
            ".css":  "text/css; charset=utf-8",
            ".js":   "application/javascript; charset=utf-8",
            ".json": "application/json; charset=utf-8",
            ".png":  "image/png",
            ".svg":  "image/svg+xml",
            ".ico":  "image/x-icon",
        }.get(target.suffix.lower(), "application/octet-stream")
        data = target.read_bytes()
        self.send_response(200)
        self.send_header("Content-Type", ctype)
        self.send_header("Content-Length", str(len(data)))
        self.send_header("Cache-Control", "no-store")
        self.end_headers()
        self.wfile.write(data)

    def do_OPTIONS(self):
        self.send_response(204)
        self.send_header("Access-Control-Allow-Origin", "*")
        self.send_header("Access-Control-Allow-Headers", "Content-Type")
        self.send_header("Access-Control-Allow-Methods", "GET,POST,OPTIONS")
        self.end_headers()

    def do_GET(self):
        path = self.path.split("?", 1)[0]

        if path in ("/", "/index.html", "/keyboard_preview.html"):
            return self._serve_file("keyboard_preview.html")

        if path.startswith("/libs/"):
            return self._serve_file(path[1:])

        if path == "/next_question":
            session = self.server.tutor_session
            requested = parse_qs(urlsplit(self.path).query).get("question_id", [])
            if requested:
                from tutor.question_scope import EXACT_QUESTION_RE
                from tutor.question_loader import load_year_questions
                scope = EXACT_QUESTION_RE.fullmatch(requested[0]) if len(requested) == 1 else None
                if not scope:
                    return self._send(400, {"error": "exact question_id required"})
                candidates = [p for p in load_year_questions(int(scope["year"]), paper=scope["paper"])
                              if p.problem_id == requested[0]]
                if len(candidates) != 1:
                    return self._send(404, {"error": "question not uniquely available"})
                if session["anchor"].problem_id != candidates[0].problem_id:
                    session["anchor"] = candidates[0]
                    session["id"] = str(uuid.uuid4())
            a = session["anchor"]
            return self._send(200, {
                "problem_id": a.problem_id,
                "skill_id": a.skill_id,
                "prompt": a.prompt,
                "session_id": session["id"],
            })

        if path.startswith("/health"):
            return self._send(200, {"ok": True,
                                    "anchor": self.server.tutor_session[
                                        "anchor"
                                    ].problem_id})

        return self._send(404, {"error": "not found"})

    def do_POST(self):
        try:
            length = int(self.headers.get("Content-Length", "0") or 0)
            if not 0 <= length <= 128_000:
                return self._send(413, {"error": "request too large"})
            body = json.loads(self.rfile.read(length) or b"{}")
            if not isinstance(body, dict):
                return self._send(400, {"error": "json object required"})
        except Exception:
            return self._send(400, {"error": "bad json"})

        path = urlsplit(self.path).path
        if path in {"/ask", "/classroom"}:
            # Loopback preview only. No client-provided tier, model, key,
            # identity, privacy flag or entitlement is accepted.
            origin = self.headers.get("Origin")
            allowed_origins = {f"http://127.0.0.1:{self.server.server_port}",
                               f"http://localhost:{self.server.server_port}"}
            if origin and origin not in allowed_origins:
                return self._send(403, {"error": "origin not permitted"})
            if set(body) - ({"message", "working"} if path == "/ask" else {"history"}):
                return self._send(400, {"error": "unexpected request field"})
            anchor = self.server.tutor_session["anchor"]
            scope = self.server.tutor_llm_input_scope
            if not self.server.tutor_llm_slots.acquire(blocking=False):
                return self._send(429, {"error": "coaching busy; try again"})
            try:
                with llm_config.provider_scope("free"), llm_config.input_scope(scope):
                    if path == "/ask":
                        message = body.get("message")
                        working = body.get("working", [])
                        if not isinstance(message, str) or not 0 < len(message.strip()) <= 2000:
                            return self._send(400, {"error": "message required"})
                        if not isinstance(working, list) or len(working) > 30 or any(
                                not isinstance(x, str) or len(x)>500 for x in working):
                            return self._send(400, {"error": "invalid working"})
                        result = llm_coach.ask_tanaka(message, skill_id=anchor.skill_id,
                                                      working=working, item_prompt=anchor.prompt)
                    else:
                        history = body.get("history")
                        if not isinstance(history, list) or not 1 <= len(history) <= 20:
                            return self._send(400, {"error": "history required"})
                        result = classroom_teacher.classroom_reply(history, skill_id=anchor.skill_id)
                return self._send(200, result)
            except (TypeError, ValueError):
                return self._send(400, {"error": "invalid coaching input"})
            finally:
                self.server.tutor_llm_slots.release()

        if self.path.startswith("/reset_session"):
            self.server.tutor_session["id"] = str(uuid.uuid4())
            return self._send(
                200, {"session_id": self.server.tutor_session["id"]}
            )

        if self.path.startswith("/grade"):
            lines = body.get("learner_lines_latex") or []
            attempt_id = body.get("attempt_id")
            if attempt_id is not None and (
                not isinstance(attempt_id, str) or not attempt_id.strip()
            ):
                return self._send(400, {"error": "attempt_id must be a non-empty string"})
            import sys as _sys
            print(f"[grade] received {len(lines)} line(s) from {self.client_address}", file=_sys.stderr, flush=True)
            if not isinstance(lines, list):
                return self._send(400, {"error": "learner_lines_latex must be a list"})
            sbc = body.get("sbc_message") or ""
            try:
                session = self.server.tutor_session
                store = self.server.tutor_store
                learner_id = self.server.tutor_learner_id
                anchor = session["anchor"]
                with llm_config.provider_scope("free"), llm_config.input_scope(self.server.tutor_llm_input_scope):
                    result = keyboard_assessment.grade_submission(
                        store=store,
                        learner_id=learner_id,
                        session_id=session["id"],
                        anchor=anchor,
                        learner_lines=lines,
                        sbc_message=sbc,
                        attempt_id=attempt_id,
                    )
                event_notes = json.dumps({
                    "drill_attempted": True,
                    "drill_passed": result.get("match") == "MATCH" and result.get("method_assessed") is True,
                    "skill_id": anchor.skill_id,
                    "match": result.get("match"),
                })
                if not store.log_event(
                    learner_id,
                    anchor.skill_id,
                    anchor.problem_id,
                    "DRILL_OUTCOME",
                    event_notes,
                    session["id"],
                    event_id=(
                        "evt_drill_" + hashlib.sha256(
                            attempt_id.encode("utf-8")
                        ).hexdigest()
                        if attempt_id is not None else None
                    ),
                ):
                    return self._send(
                        500, {"error": "learner event could not be persisted"}
                    )
                return self._send(200, result)
            except Exception as e:
                import traceback as _tb
                tb_str = _tb.format_exc()
                print(tb_str)  # to notebook output
                return self._send(
                    500,
                    {"error": "learner operation could not be persisted"},
                )

        return self._send(404, {"error": "not found"})


def create_server(
    host="127.0.0.1", port=8765, *, store_path=STORE_PATH,
    learner_id=LEARNER_ID, synthetic_llm=False,
):
    """Create the HTTP tutor after verifying its migration prerequisites."""
    if host not in {"127.0.0.1", "localhost", "::1"}:
        raise ValueError("experimental keyboard service is loopback-only")
    store = open_production_store(store_path)
    try:
        server = ThreadingHTTPServer((host, port), Handler)
    except Exception:
        store.close()
        raise
    server.daemon_threads = True
    server.tutor_store = store
    server.tutor_learner_id = learner_id
    server.tutor_llm_input_scope = "synthetic" if synthetic_llm is True else "unapproved_learner"
    server.tutor_llm_slots = threading.BoundedSemaphore(2)
    server.tutor_session = {
        "id": str(uuid.uuid4()),
        "anchor": ANCHORS[0],
    }
    return server


def serve_forever(host="127.0.0.1", port=8765, *, synthetic_llm=False):
    server = create_server(host, port, synthetic_llm=synthetic_llm)
    print(f"drill_server at http://{host}:{port}")
    print(f"  keyboard: http://{host}:{port}/")
    print(
        f"  anchor:   {server.tutor_session['anchor'].problem_id}  |  "
        f"learner: {server.tutor_learner_id}"
    )
    try:
        server.serve_forever()
    finally:
        server.server_close()
        server.tutor_store.close()


def serve_in_thread(host="127.0.0.1", port=8765):
    t = threading.Thread(target=serve_forever, args=(host, port), daemon=True)
    t.start()
    print(f"drill_server running in background thread on http://{host}:{port}")
    return t


if __name__ == "__main__":
    import argparse
    parser = argparse.ArgumentParser(description="Local Tanaka preview")
    parser.add_argument("--synthetic-llm", action="store_true", help="Use only artificial founder-test inputs; never real learner data.")
    args = parser.parse_args()
    serve_forever(synthetic_llm=args.synthetic_llm)
