"""
MatricMath thin CLI tutor loop (no UI).
Engine decides; template renderer phrases; session is logged to JSONL.
"""
from __future__ import annotations

import sys
import pathlib
import sqlite3
from datetime import datetime, timezone

ROOT = pathlib.Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from src.tutor.schemas import LearnerState, Problem, EventType
from src.tutor.tutor_engine import TutorEngine
from src.tutor.event_log import SessionLogger, read_events
from src.tutor.n08_loader import get_library
from src.tutor.mapping_adapter import v1_to_v2
from src.tutor.question_loader import load_corpus
from src.tutor.drill import (
    run as run_drill,
    record_teaching_objective_delivery,
)
try:
    from .cli_navigation import pick_navigated_problem
except ImportError:
    from cli_navigation import pick_navigated_problem
from src.tutor.learner_store import (
    LearnerStoreStorageError,
    open_production_store,
)
from src.tutor.session_open import warm_open, TUTOR_NAME
from src.tutor.schemas import MasteryState

# Plan runner — reads the latest teacher plan, decides what to surface
try:
    from src.tutor.plan_runner import (
        load_latest_plan,
        get_retention_check_due,
        get_drill_for_skill,
        log_retention_result,
        log_drill_outcome,
        format_drill_instruction_for_display,
    )
    _PLAN_RUNNER_OK = True
except Exception as _e:
    _PLAN_RUNNER_OK = False
    _PLAN_RUNNER_ERR = str(_e)


PROBLEMS = [
    {
        "skill_id": "algebra.quadratic.solve",
        "topic": "Algebra & Equations",
        "subtopic": "Quadratic equations",
        "structure_type": "routine_calculation",
        "prompt": "Solve x^2 - 5x + 6 = 0",
        "expected": "x = 2 or x = 3",
        "hint_correct": "Accept answers like: x = 2 or x = 3",
    },
    {
        "skill_id": "functions.parabola.range",
        "topic": "Functions & Graphs",
        "subtopic": "Parabola",
        "structure_type": "graph_interpretation",
        "prompt": "Parabola opens upward with turning point (-1, -4). State the range.",
        "expected": "y >= -4",
        "hint_correct": "Accept: y >= -4",
    },
    {
        "skill_id": "trig.reduction.simplify",
        "topic": "Trigonometry",
        "subtopic": "Reduction formulae",
        "structure_type": "routine_calculation",
        "prompt": "Simplify sin(180 - theta)",
        "expected": "sin theta",
        "hint_correct": "Accept: sin theta",
    },
    {
        "skill_id": "analytical_geom.parallelogram.prove",
        "topic": "Analytical Geometry",
        "subtopic": "Parallelogram proof",
        "structure_type": "proof_show_that",
        "prompt": "Prove ABCD is a parallelogram. (Do not assume from the diagram.)",
        "expected": "AB parallel CD and BC parallel AD (proved by equal gradients)",
        "hint_correct": "Need proof language, not 'as seen in the diagram'.",
    },
    {
        "skill_id": "euclidean.semicircle.prove",
        "topic": "Euclidean Geometry",
        "subtopic": "Angle in semicircle",
        "structure_type": "proof_show_that",
        "prompt": "Prove angle ABC = 90 where AC is a diameter.",
        "expected": "angle ABC = 90 (angle in semicircle theorem)",
        "hint_correct": "Need theorem citation, not only the conclusion.",
    },
]


def show_banner(learner_id=None, store_path=None):
    """Print the session banner (once, at session start)."""
    print("\nMatricMath CLI Tutor  ·  " + TUTOR_NAME)
    print("=" * 60)
    lib = get_library(force_reload=True)
    print("N08 library: " + str(lib.load_status) + " | misconceptions: " + str(len(lib.by_misconception)))
    if learner_id is not None:
        print("Learner:", learner_id, "| store:", store_path)
    print("=" * 60)


def pick_problem():
    print("  R. Learning report  (view your weekly progress)")
    print("  P. Practise from real NSC corpus (choose topic)")
    for i, p in enumerate(PROBLEMS, 1):
        print("  " + str(i) + ". " + p["topic"] + " - " + p["subtopic"])
    print("  Q. Quit")
    while True:
        choice = input("\nChoose [1-5, R, P, Q]: ").strip().lower()
        if choice in ("q", "quit", "exit"):
            sys.exit(0)
        if choice == "r":
            return "__report__"
        if choice == "p":
            return "__corpus__"
        if choice.isdigit() and 1 <= int(choice) <= len(PROBLEMS):
            return PROBLEMS[int(choice) - 1]
        print("Enter 1-5, R (report), P (practise), or Q (quit).")


def pick_corpus_problem():
    import random
    problems = load_corpus()
    if not problems:
        print()
        print('No corpus questions with memo answers yet.')
        print('Add rows to data/processed/memo_answers/memo_answers_YYYY_P*.csv')
        sys.exit(1)

    while True:
        sample = random.sample(problems, min(10, len(problems)))
        print()
        print('Real NSC questions (random 10 of ' + str(len(problems)) + ' loaded):')
        for i, p in enumerate(sample, 1):
            label = p.prompt[:60].replace(chr(10), ' ')
            parts = p.problem_id.split('_')
            yr = parts[0] if len(parts) > 0 else '?'
            pap = parts[1] if len(parts) > 1 else '?'
            print(f'  {i}. [{p.topic_v2}] {yr} {pap} :: {p.skill_id}')
            print('     ' + label + '...')
        print('  R. Reshuffle   Q. Quit')
        choice = input('Choose [1-10, R, Q]: ').strip().lower()
        if choice in ('q', 'quit', 'exit'):
            sys.exit(0)
        if choice == 'r':
            continue
        if choice.isdigit() and 1 <= int(choice) <= len(sample):
            return sample[int(choice) - 1]
        print('Enter 1-10, R, or Q.')





# ------------------------------------------------------------------
# Phase 1.5 - diagram support
# ------------------------------------------------------------------

import json as _json
import os as _os

_DIAGRAM_MAP = None
_DIAGRAM_PAGES_DIR = ROOT / "data" / "processed" / "diagrams" / "pages"
_DIAGRAM_MAP_PATH = ROOT / "data" / "processed" / "diagrams" / "question_page_map.json"


def _load_diagram_map():
    global _DIAGRAM_MAP
    if _DIAGRAM_MAP is not None:
        return _DIAGRAM_MAP
    if _DIAGRAM_MAP_PATH.exists():
        try:
            _DIAGRAM_MAP = _json.loads(_DIAGRAM_MAP_PATH.read_text(encoding="utf-8"))
        except Exception:
            _DIAGRAM_MAP = {}
    else:
        _DIAGRAM_MAP = {}
    return _DIAGRAM_MAP


def _diagram_path_for(problem):
    """Return the paper image path for a real exam question.

    Prefers the template's diagram_image field — that is the file
    that actually exists on disk. Falls back to the page map only
    when the template has no image.
    """
    pid = problem.problem_id or ""
    parts = pid.split("_")
    if len(parts) < 3:
        return None
    year = parts[0]
    paper = parts[1]
    q_part = parts[2]
    if not q_part.startswith("Q"):
        return None
    qnum = q_part[1:].split(".")[0]

    # 1. Try the template's diagram_image field first.
    tpl_dir = ROOT / "data" / "processed" / "tutor" / "question_templates"
    tpl_path = tpl_dir / f"template_{year}_{paper}_Q{qnum}.json"
    if tpl_path.exists():
        try:
            import json as _j
            data = _j.loads(tpl_path.read_text(encoding="utf-8"))
            img = data.get("diagram_image")
            if img:
                full = ROOT / img
                if full.exists():
                    return full
        except (LearnerStoreStorageError, sqlite3.Error, RuntimeError):
            print("ERROR: the attempt could not be persisted; submission aborted.")
            raise SystemExit(1)

    # 2. Fall back to the page map with the template's naming convention.
    stem = year + "_nov_p" + paper[1] + "_exam_maths"
    dmap = _load_diagram_map()
    if stem not in dmap:
        return None
    q_to_page = dmap[stem]
    if qnum not in q_to_page:
        return None
    page = q_to_page[qnum]
    # try both naming conventions
    for candidate in (
        _DIAGRAM_PAGES_DIR / f"{year}_{paper}_p{page:02d}.png",
        _DIAGRAM_PAGES_DIR / f"{year}_{paper}_p{page}.png",
        _DIAGRAM_PAGES_DIR / f"{stem}_p{page}.png",
    ):
        if candidate.exists():
            return candidate
    return None


def _open_diagram(problem):
    # diagram-display fix: try startfile, then explorer.exe fallback.
    # Return value is HONEST — caller must check it before claiming "opened".
    path = _diagram_path_for(problem)
    if path is None:
        return None
    try:
        _os.startfile(str(path))
        return path
    except (LearnerStoreStorageError, sqlite3.Error, RuntimeError):
        print("ERROR: the variant attempt could not be persisted.")
        raise SystemExit(1)
    try:
        import subprocess
        subprocess.run(["explorer.exe", str(path.resolve())], check=False, timeout=3)
        return path
    except Exception:
        return None


def format_topic_line(problem):
    if problem.topic and problem.topic_v2 and problem.topic != problem.topic_v2:
        topic_display = str(problem.topic) + " (" + str(problem.topic_v2) + ")"
    else:
        topic_display = str(problem.topic or problem.topic_v2 or "")
    if problem.subtopic:
        topic_display = topic_display + " / " + str(problem.subtopic)
    return "Topic: " + topic_display




def _looks_like_natural_question(text):
    """Heuristic: is this a learner question, not a math attempt?

    Catches three shapes:
      1. Ends with '?' and has >=2 words
      2. First word is a question word AND has >=3 words (no '=' anywhere)
      3. Contains 'why/how/what' anywhere AND has >=3 words (no '=' anywhere)

    Never matches if the line contains '=' (almost certainly math).
    Conservative on the side of math when uncertain.
    """
    t = (text or "").strip()
    if not t:
        return False
    if "=" in t:
        return False
    words = t.split()
    if not words:
        return False
    low = t.lower()

    if t.endswith("?") and len(words) >= 2:
        return True

    qwords = {"why", "how", "what", "when", "where", "which", "who",
              "can", "could", "would", "should", "is", "are", "does", "do"}
    if words[0].lower() in qwords and len(words) >= 3:
        return True

    if len(words) >= 3:
        for w in ("why", "how", "what"):
            if (" " + w + " ") in (" " + low + " "):
                return True

    return False



def collect_working(store=None, learner_id=None, session_id=None,
                    skill_id=None, question_id=None):
    """Collect working line-by-line. Returns WorkingSubmission or None to quit."""
    from src.tutor.schemas import WorkingSubmission, WorkingStep
    import time as _time

    print()
    print("Show your working. One line at a time.")
    print("  - Type 'done' when finished")
    print("  - Type 'answer: x = ...' for a single-answer attempt")
    print("  - Type any question ending in ? to ask Tanaka")
    print("  - Type 'v' for a variant, 'undo' to fix last line, 'back' to previous question")
    print("  - Type 'q' to quit")
    print()

    steps = []
    start = _time.time()
    while True:
        idx = len(steps) + 1
        try:
            raw = input(f"  Line {idx}: ").rstrip()
        except (EOFError, KeyboardInterrupt):
            return None
        stripped = raw.strip()
        if not stripped:
            continue
        low = stripped.lower()

        # Universal navigation: undo last line, or return to previous question
        if low in ("undo", "edit"):
            if steps:
                _removed = steps.pop()
                _removed_text = getattr(_removed, "raw_text", str(_removed))
                print(f"  [Removed line {len(steps)+1}: {_removed_text}]")
            else:
                print("  [Nothing to undo — you haven't written anything yet]")
            continue

        if low in ("b", "back", "prev"):
            print("  [Returning to previous question...]")
            return "PREV"

        # Question channel (? or /ask) - does NOT count as a working line
        if (stripped.startswith("?") or low.startswith("/ask")
                or _looks_like_natural_question(stripped)):
            if store is not None and learner_id:
                try:
                    from src.tutor.conversation import capture_question
                    conv = capture_question(
                        store, learner_id, session_id or "",
                        skill_id=skill_id or "",
                        question_id=question_id or "",
                        question_text=stripped,
                    )
                    if conv and conv.get("answer_text"):
                        print()
                        print(f"  Tanaka: {conv['answer_text']}")
                        print()
                    else:
                        print()
                        print("  Tanaka: Noted. Let's keep going.")
                        print()
                except Exception as _e:
                    print(f"  [question capture failed: {_e}]")
            else:
                print()
                print("  Tanaka: Noted. Let's keep going.")
                print()
            continue

        if low == "v":
            # universal refinement: return RETRY, which triggers variant practice
            # via the _variant_practice_this_subq flag at the dispatch level
            return "RETRY"

        if low in ("q", "quit", "exit"):
            # universal refinement: 3-option escape menu
            print("\n------------------------------------------------------------")
            print("  What would you like to do?")
            print("    1. Skip this question")
            print("    2. Main menu")
            print("    3. Quit entirely")
            print("------------------------------------------------------------")
            _choice = input("  > ").strip()
            if _choice == "2":
                return "MENU"
            elif _choice == "3":
                return "QUIT"
            # choice 1 or invalid -> fall through to original skip
        if low in ("q", "quit", "exit"):
            return None

        if low == "done" or low == "submit":
            if not steps:
                print("  (no working yet — type at least one line, or 'q' to quit)")
                continue
            return WorkingSubmission(
                steps=[WorkingStep(index=i + 1, raw_text=t) for i, t in enumerate(steps)],
                source="typed",
                final_answer=steps[-1],
            )

        if low.startswith("answer:"):
            answer = stripped[len("answer:"):].strip()
            if answer:
                return WorkingSubmission(
                    steps=[WorkingStep(index=1, raw_text=answer, timestamp=_time.time() - start)],
                    source="typed",
                    final_answer=answer,
                )
            print("  (empty answer — try again)")
            continue

        # Any other line is a working step
        steps.append(stripped)
        if len(steps) >= 40:
            print("  (40 lines — submit with 'done')")





def show_session_summary(store, learner_id, session_id, skill_id, seen_attempts):
    """Print a proper session summary."""
    print()
    print("=" * 60)
    print("Session summary")
    print("=" * 60)
    print(f"  Learner: {learner_id}")
    print(f"  Skill:   {skill_id}")
    print(f"  Attempts this session: {len(seen_attempts)}")
    correct = sum(1 for e in seen_attempts if str(e or "").lower() in ("none", "match"))
    print(f"  Correct: {correct}")
    print(f"  Wrong:   {len(seen_attempts) - correct}")
    print()
    m = store.get_mastery(learner_id, skill_id)
    print(f"  Mastery state: {m['mastery_state']}")
    print(f"  Sittings passed: {m['sittings_passed']}")
    if m["mastery_state"] == "near_mastery":
        print()
        print("  You need ONE more passing sitting (3 of 4 correct)")
        print("  within 14 days to reach mastery.")
    elif m["mastery_state"] == "practising":
        print()
        print("  Keep practising. A passing sitting is 3 correct out of 4")
        print("  attempts on the same skill in a single session.")
    print("=" * 60)


def show_learner_dashboard(store, learner_id):
    """Show all skills and their mastery state."""
    import sqlite3
    print()
    print("=" * 60)
    print(f"Dashboard — {learner_id}")
    print("=" * 60)
    rows = store.conn.execute(
        "SELECT skill_id, mastery_state, sittings_passed, last_sitting_at "
        "FROM mastery WHERE learner_id = ? ORDER BY mastery_state, skill_id",
        (learner_id,),
    ).fetchall()
    if not rows:
        print("  (no mastery records yet)")
    else:
        print(f"  {'Skill':<38s} {'State':<14s} Sittings")
        print("  " + "-" * 58)
        for r in rows:
            print(f"  {r['skill_id']:<38s} {r['mastery_state']:<14s} {r['sittings_passed']}")
    print()
    n_sess = store.conn.execute(
        "SELECT COUNT(*) FROM session WHERE learner_id = ?", (learner_id,)
    ).fetchone()[0]
    n_att = store.conn.execute(
        "SELECT COUNT(*) FROM attempt WHERE learner_id = ?", (learner_id,)
    ).fetchone()[0]
    print(f"  Total sessions: {n_sess}")
    print(f"  Total attempts: {n_att}")
    print("=" * 60)



def main() -> None:
    # ---- Setup once: learner id and store persist across topics ----
    store_path = ROOT / "data" / "learner_store" / "learners.db"
    store = open_production_store(store_path)

    learner_id = input(
        "\nEnter learner id (or press Enter for 'cli_user'): "
    ).strip()
    if not learner_id:
        learner_id = "cli_user"

    # ---- Session banner (printed once, before the warm open) ----
    show_banner(learner_id, store_path)

    # ---- Warm open: greeting, progress preview, homework gate ----
    # NOTE: warm_open reads the PRE-session state. It must run BEFORE
    #       load_learner(), which stamps last_seen and would otherwise
    #       make a brand-new learner look like a returning one.
    warm_open(learner_id, store)
    answer = input("  > ").strip().lower()
    print()
    if answer in ("y", "yes"):
        print("  Great. Paste the question, or describe it.")
        hw = input("  > ").strip()
        print()
        if hw:
            print("  (Variant flow is on the backlog — type 'menu' to continue to the drill.)")

    # Now that the session is officially open, stamp last_seen.
    store.load_learner(learner_id)

    # Check for retention checks due per the latest teacher plan.
    # This is the first thing that happens after the learner is loaded —
    # before they pick a question — because retention checks are time-sensitive.
    try:
        _retention_engine_session = "retention_" + datetime.now(timezone.utc).strftime("%Y%m%dT%H%M%SZ")
        _maybe_run_retention_check(
            learner_id, store, None, _retention_engine_session, None,
        )
    except Exception as _e:
        print(f"  [Retention check unavailable: {_e}]")

    # ============================================================
    # Topic loop — learner can jump between topics freely
    # ============================================================
    while True:
        item = pick_problem()
        # pick_problem() exits the process on Q, so item is either "__corpus__" or a dict

        if item == "__report__":
            try:
                import subprocess as _sp, sys as _sys
                _script = str(ROOT / "scripts" / "analyse_learning.py")
                _sp.run([_sys.executable, _script, learner_id, "7"], check=False)
            except Exception as _e:
                print(f"  [report error: {_e}]")
            input("\n  Press Enter to return to the menu...")
            continue

        if item == "__corpus__":
            group = _pick_paper_question(load_corpus())
            if not group:
                continue

            stamp = datetime.now(timezone.utc).strftime("%Y%m%dT%H%M%SZ")
            session_id = "cli_" + stamp
            store.start_session(learner_id, group[0].skill_id, session_id=session_id)

            log_dir = ROOT / "data" / "processed" / "tutor" / "logs"
            log_dir.mkdir(parents=True, exist_ok=True)
            log_path = log_dir / (session_id + ".jsonl")
            logger = SessionLogger(session_id, log_path)
            logger.emit(EventType.SESSION_STARTED,
                        {"mode": "cli_whole_question", "skill_id": group[0].skill_id})
            engine = TutorEngine(session_logger=logger, learner_store=store,
                                 session_id=session_id)

            _run_whole_question(engine, store, learner_id, session_id, group, logger)

            summary = logger.close()
            store.end_session(session_id)
            print()
            print("=" * 60)
            print("Session log: " + str(log_path))
            print("SESSION_ENDED: " + str(summary))
            print("=" * 60)
            again = input("  Pick another question? [Y/n]: ").strip().lower()
            if again == "n":
                break
            continue

        # ---- Fresh session for this topic ----
        stamp = datetime.now(timezone.utc).strftime("%Y%m%dT%H%M%SZ")
        session_id = "cli_" + stamp
        store.start_session(learner_id, item["skill_id"], session_id=session_id)

        log_dir = ROOT / "data" / "processed" / "tutor" / "logs"
        log_dir.mkdir(parents=True, exist_ok=True)
        log_path = log_dir / (session_id + ".jsonl")

        logger = SessionLogger(session_id, log_path)
        logger.emit(
            EventType.SESSION_STARTED,
            {"mode": "cli", "skill_id": item["skill_id"]},
        )

        problem = item.get("_preloaded_problem") or Problem(
            problem_id="CLI1",
            skill_id=item["skill_id"],
            topic=item["topic"],
            topic_v2=v1_to_v2(item["topic"]),
            subtopic=item["subtopic"],
            structure_type=item["structure_type"],
            prompt=item["prompt"],
            expected_answer=item["expected"],
        )

        state = LearnerState(
            learner_id=learner_id,
            skill_id=item["skill_id"],
            current_session_id=session_id,
        )

        engine = TutorEngine(session_logger=logger, learner_store=store, session_id=session_id)

        logger.emit(
            EventType.PROBLEM_PRESENTED,
            {
                "problem_id": problem.problem_id,
                "skill_id": problem.skill_id,
                "topic": problem.topic,
                "topic_v2": problem.topic_v2,
                "prompt": problem.prompt,
            },
        )

        print("\n" + "-" * 60)
        print(format_topic_line(problem))
        print("Problem: " + problem.prompt)

        _diagram = _diagram_path_for(problem)
        if _diagram is not None:
            print("Diagram page: " + str(_diagram))
            _opened = _open_diagram(problem)
            if _opened is not None:
                print("(opened in your image viewer - type \"diagram\" to reopen)")
            else:
                print("(open the image manually to see the diagram)")
        print("-" * 60)
        print("Commands:  quit  |  answer (ask for more help)  |  just type your attempt")
        print("Note: " + item["hint_correct"])
        print("-" * 60)

        # ---- Mode: drill (default) or single-anchor ----
        print()
        print("  Options:")
        print("    Enter  → drill (5 questions, mastery tracked)")
        print("    s      → single question with full teaching")
        print("    q      → quit")
        _single_mode = False
        while True:
            mode = input("  > ").strip().lower()
            if mode in ("q", "quit", "exit"):
                sys.exit(0)
            if mode in ("s", "single"):
                _single_mode = True
                break
            if mode in ("", "d", "drill", "y", "yes", "1", "5"):
                break
            print("  Enter for drill, 's' for single, 'q' to quit.")

        if _single_mode:
            _run_single_anchor(engine, store, learner_id, session_id,
                               problem, logger)
            summary = logger.close()
            store.end_session(session_id)
            print()
            print("=" * 60)
            print("Session log: " + str(log_path))
            print("SESSION_ENDED: " + str(summary))
            print("=" * 60)
            again = input("  Pick another topic? [Y/n]: ").strip().lower()
            if again == "n":
                break
            continue

        if True:
            result = run_drill(
                engine=engine,
                store=store,
                learner_id=learner_id,
                session_id=session_id,
                anchor=problem,
                logger=logger,
            )
            print()
            print("  Drill finished:", result)

            summary = logger.close()
            store.end_session(session_id)

            print("\n" + "=" * 60)
            print("Session log: " + str(log_path))
            print("SESSION_ENDED: " + str(summary))
            print("=" * 60)

            exit_reason = result.get("exit_reason", "completed")

            if exit_reason == "quit":
                break
            if exit_reason == "menu":
                # back to topic picker
                continue

            # completed / learner_end — offer next choice
            print()
            again = input("  Pick another topic? [Y/n]: ").strip().lower()
            if again == "n":
                break
            continue

        # ---- Legacy single-attempt loop ----
        while True:
            submission = collect_working(
                store, learner_id, session_id,
                skill_id=getattr(problem, "skill_id", ""),
                question_id=getattr(problem, "problem_id", ""),
            )
            if submission is None:
                break

            action = engine.step(
                state,
                problem,
                submission,
                explicit_solution_request=False,
            )

            print("\n  diagnosis:    " + action.diagnosis.error_type.value, end="")
            if action.diagnosis.misconception_id:
                print(" [" + action.diagnosis.misconception_id + "]", end="")
            print()
            print(
                "  intervention: " + action.intervention.intervention_pattern
                + " [" + action.intervention.provenance.value + "] "
                + str(action.intervention.n08_intervention_id or "")
            )
            print("  hint level:   " + (action.hint_level.value if action.hint_level else "-"))
            print("  action:       " + action.action.value)
            print("  tutor:        " + action.tutor_message)
            engine.record_delivered_action(action)

            if action.diagnosis.error_type.value == "none":
                print()
                print("=" * 60)
                print("Correct.")
                print("=" * 60)
                print("  [Enter]  pick another topic")
                print("  q        end the tutor session")
                choice = input("  > ").strip().lower()
                if choice in ("q", "quit", "exit"):
                    break
                break  # fall through to topic loop

        summary = logger.close()
        store.end_session(session_id)

        print("\n" + "=" * 60)
        print("Session log: " + str(log_path))
        print("SESSION_ENDED: " + str(summary))
        print("=" * 60)

        # After legacy attempt — offer next topic
        again = input("  Pick another topic? [Y/n]: ").strip().lower()
        if again == "n":
            break
        continue

    # ---- Clean shutdown ----
    store.close()
    print("\nTutor session ended. See you next time.")




# ══════════════════════════════════════════════════════════════
# Single-anchor mode: run one real question through the full
# teaching pipeline. No variants, no drill.
# ══════════════════════════════════════════════════════════════


def _load_variant_pool_for_problem(problem, subquestion_id=None):
    """Load an exact approved pool and attach its immutable attempt identity."""
    import hashlib
    from src.tutor.variant_pool_identity import verified_pool_path

    pool_dir = ROOT / "data" / "processed" / "tutor" / "variant_pools"
    resolved = verified_pool_path(pool_dir, problem, subquestion_id)
    if resolved is None:
        return []
    pool_path, pool = resolved
    try:
        pool_sha256 = hashlib.sha256(pool_path.read_bytes()).hexdigest()
    except OSError:
        return []
    parts = str(getattr(problem, "problem_id", "") or "").split("_")
    year = parts[0] if len(parts) >= 3 else ""
    paper = parts[1] if len(parts) >= 3 else ""
    marking_path = ROOT / "data" / "processed" / "memo_step_marks" / f"memo_step_marks_{year}_{paper}.csv"
    try:
        marking_rule_version = "sha256:" + hashlib.sha256(marking_path.read_bytes()).hexdigest()
    except OSError:
        marking_rule_version = None

    prepared = []
    for item in pool:
        if not isinstance(item, dict):
            continue
        variant = dict(item)
        content_version = variant.get("_content_version")
        if not isinstance(content_version, dict):
            content_version = {
                "content_version_id": f"legacy-pool-sha256:{pool_sha256}",
                "pool_sha256": pool_sha256,
                "marking_rule_version": marking_rule_version,
                "use_scope": "HISTORICAL_SCOPE_NOT_INFERRED",
                "version_source": "legacy_hash_bound_loader",
            }
        else:
            content_version = dict(content_version)
            content_version.setdefault("pool_sha256", pool_sha256)
            content_version.setdefault("marking_rule_version", marking_rule_version)
            content_version["version_source"] = "append_only_content_registry"
        variant["_content_version"] = content_version
        prepared.append(variant)
    return prepared


def _variant_attempt_identity(store, learner_id, problem, variant, *, modality="typed_cli"):
    """Build a prospective, versioned identity envelope without backfilling legacy rows."""
    import hashlib
    import json

    content = variant.get("_content_version") or {}
    question_id = str(getattr(problem, "problem_id", "") or "")
    variant_id = str(variant.get("variant_id") or "")
    version_id = str(content.get("content_version_id") or "")
    pool_sha256 = str(content.get("pool_sha256") or "")
    marking_version = content.get("marking_rule_version")
    blueprint = variant.get("step_scheme")
    blueprint_sha256 = hashlib.sha256(
        json.dumps(blueprint, sort_keys=True, separators=(",", ":"), ensure_ascii=False).encode("utf-8")
    ).hexdigest() if blueprint is not None else None

    matching_exposures = 0
    legacy_unknown_exposures = 0
    for row in store.conn.execute(
        "SELECT evidence_json FROM attempt WHERE learner_id=? AND question_id LIKE 'VAR_Q%'",
        (learner_id,),
    ).fetchall():
        try:
            evidence = json.loads(row[0] or "{}")
        except (TypeError, ValueError):
            continue
        raw = evidence.get("raw") or {}
        if not raw.get("is_variant") or raw.get("source_question") != question_id:
            continue
        prior = evidence.get("variant_identity")
        if not isinstance(prior, dict) or not prior.get("variant_id") or not prior.get("content_version_id"):
            legacy_unknown_exposures += 1
            continue
        if (
            prior.get("source_question_id") == question_id
            and prior.get("content_version_id") == version_id
            and prior.get("variant_id") == variant_id
        ):
            matching_exposures += 1

    if not variant_id or not version_id or not pool_sha256:
        identity_status = "INCOMPLETE_CONTENT_IDENTITY"
        exposure_state = "NOT_CLASSIFIED"
    elif legacy_unknown_exposures:
        identity_status = "TRACEABLE_WITH_LEGACY_HISTORY_GAP"
        exposure_state = "LEGACY_HISTORY_INCOMPLETE"
    else:
        identity_status = "TRACEABLE"
        exposure_state = "REPEATED_IN_VERSION" if matching_exposures else "FIRST_TRACKED_IN_VERSION"

    return {
        "schema_version": 1,
        "identity_status": identity_status,
        "source_question_id": question_id,
        "skill_id": str(getattr(problem, "skill_id", "") or ""),
        "variant_id": variant_id or None,
        "content_version_id": version_id or None,
        "content_version_source": content.get("version_source", "legacy_hash_bound_loader"),
        "pool_sha256": pool_sha256 or None,
        "marking_rule_version": marking_version,
        "variant_blueprint_sha256": blueprint_sha256,
        "prompt_snapshot": str(variant.get("variant_question") or ""),
        "practice_mode": "formative_variant_practice",
        "independent_assessment": False,
        "assistance_during_attempt": "not_captured",
        "modality": modality,
        "exposure": {
            "state": exposure_state,
            "prior_exposure_count_in_version": matching_exposures,
            "exposure_number_in_version": matching_exposures + 1 if variant_id and version_id else None,
            "unidentified_legacy_exposure_count": legacy_unknown_exposures,
        },
    }


def _show_playbook_if_available(problem):
    """Loads the exact question playbook and prints the tutor's variant."""
    import json, re
    from pathlib import Path

    parts = problem.problem_id.split("_")
    if len(parts) < 3: return False
    parent_id = f"{parts[0]}_{parts[1]}_{parts[2].split('.')[0]}"
    subq_id = parts[2][1:]

    playbook_file = ROOT / "data" / "processed" / "tutor" / "playbooks" / f"{parent_id}.json"
    if not playbook_file.exists():
        return False

    try:
        data = json.loads(playbook_file.read_text(encoding="utf-8"))
        entry = data.get("subquestions", {}).get(subq_id)
        if not entry:
            return False

        # A playbook's embedded ``variant_question`` is historical content,
        # not a validation certificate. Show a similar problem only from the
        # exact-identity verified pool. In particular, do not fall back to an
        # embedded or legacy example when that pool is missing or invalid.
        _pool_data = _load_variant_pool_for_problem(problem, subq_id)
        if not _pool_data:
            return False
        _example_original = entry.get("variant_question", "")
        _candidates = [v for v in _pool_data
                       if v.get("variant_question", "") != _example_original]
        if not _candidates:
            return False
        import random as _rnd
        _v = _rnd.choice(_candidates)
        _example_q = _v.get("variant_question", "")
        _example_demo = _v.get("demonstration") or _v.get("answer_book_layout")

        print()
        print("=" * 60)
        print("  Let's look at a similar problem together.")
        print("=" * 60)

        if _example_q:
            print(f"\n  Example: {_example_q}\n")

        if _example_demo:
            print("  Worked Solution:")
            _demo_lines = _example_demo if isinstance(_example_demo, list) else _example_demo.split("\n")
            for line in _demo_lines:
                print(f"            {line}")
            print()
        elif entry.get("memo_steps"):
            print("  Worked Solution:")
            for line in entry["memo_steps"]:
                print(f"            {line}")
            print()

        print("  🎯 THE INSTRUCTION:")
        for line in entry["hack"].split("\n"):
            print("     " + line)

        print("\n  ⚠️  THE TRAP:")
        for line in entry["trap"].split("\n"):
            print("     " + line)

        print("\n  ✅ PRESENTATION (Memo Rule):")
        for line in entry["presentation"].split("\n"):
            print("     " + line)

        print("=" * 60)
        print()
        return {
            "playbook": entry,
            "example_question": _example_q,
            "example_demonstration": _example_demo,
        }
    except Exception as e:
        print(f"  [Playbook Error: {e}]")
        return False

def _run_single_anchor(engine, store, learner_id, session_id, problem, logger,
                       skip_diagram=False, skip_dependencies=False,
                       variant_practice_done=False, *,
                       source_provenance="unknown"):
    """Run one anchor through observe -> grade -> diagnose -> teach -> retry."""
    variant_attempts = 0
    _variant_practice_done = variant_practice_done
    from src.tutor.math_grader import grade as _grade
    from src.tutor.step_grader import (
        grade_steps as _grade_steps,
        first_failed_step_diagnosis as _first_fail,
    )
    from src.tutor.diagnosis import diagnose as _diagnose
    from src.tutor import teaching_objectives as _to

    if not skip_diagram:
        _diagram = _diagram_path_for(problem)
        if _diagram is not None:
            print("  Diagram page: " + str(_diagram))
            _opened = _open_diagram(problem)
            if _opened is not None:
                print("  (opened in your image viewer)")

    if not skip_dependencies:
        _continue = _show_dependencies(problem, store, learner_id)
        if not _continue:
            print("  (back — pick a different question)")
            return

    attempts = 0
    max_attempts = 3
    while attempts < max_attempts:
        attempts += 1
        submission = collect_working(
            store, learner_id, session_id,
            skill_id=getattr(problem, "skill_id", ""),
            question_id=getattr(problem, "problem_id", ""),
        )
        if submission is None:
            return None
        if isinstance(submission, str):
            # propagate MENU / QUIT / RETRY signals upward
            return submission

        learner_lines = [s.raw_text for s in submission.steps]
        learner_text = submission.joined()

        g = _grade(learner_text, problem.expected_answer)
        print()
        step_result = None
        try:
            step_result = _grade_steps(problem.problem_id, learner_lines)
        except Exception:
            step_result = None

        # Fix: never print "uncertain" if we have step grader authority
        _kind_str = g.kind.value
        if _kind_str == "uncertain" and step_result and step_result.get("total_marks", 0) > 0:
            _kind_str = "no_match"  # step grader is the source of truth
        # Universal: honest grade — check step grader first
        if step_result and step_result.get("total_marks", 0) > 0:
            _sa = step_result.get("awarded_marks", 0)
            _st = step_result.get("total_marks", 0)
            if _sa == _st:
                _kind_str = "match"
            elif _sa > 0:
                _kind_str = "partial"
            else:
                _kind_str = "no_match"
        print(f"  grade:  {_kind_str}  ({g.matcher})")

        if step_result and step_result.get("total_marks", 0) > 0:
            awarded = step_result.get("awarded_marks", 0)
            total = step_result.get("total_marks", 0)
            print(f"  mark:   {awarded}/{total}")
            
            # Print hints for missing steps (do not give the full answer)
            hints = {
                "factorise": "Look at how you can write the quadratic as two brackets.",
                "standard form": "Move all terms to one side: ax^2 + bx + c = 0.",
                "critical values": "Set each bracket to zero to find the boundaries.",
                "solution intervals": "Test a number outside and inside the roots to see where the inequality is true.",
                "substitute into formula": "Show the substitution of a, b, and c into the quadratic formula.",
                "apply exponential law": "Remember that 2^(2x) = (2^x)^2 and 2^(x+2) = 4 * 2^x.",
                "isolate the root": "Get the square root by itself on one side of the equals sign.",
                "squaring both sides": "Square the isolated root and the other side.",
                "reject": "Check if the root makes the original equation invalid (e.g., negative inside a root)."
            }
            
            for s in step_result.get("steps", []):
                status = s.get('match_status','?')
                desc = s.get('desc','')
                marks = s.get('marks', 0)
                
                if status == "MATCHED":
                    print(f"    ✓ MATCHED      {desc}")
                else:
                    hint = "Check your working for this step."
                    for k, v in hints.items():
                        if k in desc.lower():
                            hint = v
                            break
                    print(f"    ✗ MISSED ({marks} mark) {desc}")
                    print(f"      Hint: {hint}")
        else:
            print(f"  mark:   (no memo step scheme for {problem.problem_id})")

        diag = _diagnose(
            problem.skill_id, learner_text, problem.expected_answer,
            prompt=problem.prompt, question_id=problem.problem_id,
            learner_lines=learner_lines,
            accepted_as_full=bool(
                step_result
                and int(step_result.get("total_marks") or 0) > 0
                and int(step_result.get("awarded_marks") or 0) == int(step_result.get("total_marks") or 0)
            ),
        )
        misconception = diag.misconception_id
        # Resolve the question-scoped objective before the special sign-error
        # wording branch. That branch prints targeted feedback, but must not
        # bypass actual teaching delivery or intervention evidence recording.
        obj = _to.find_for(misconception, problem.problem_id) if misconception else None
        source = "text" if misconception else None

        # Only fall back to step diagnosis if the math is actually WRONG.
        # If g.kind is 'match', the answer is right, so we don't want to
        # falsely diagnose a "missing root" just because they put it on one line.
        if (not misconception and step_result
                and step_result.get("total_marks", 0) > 0
                and g.kind.value != "match"):
            mid, desc, _ = _first_fail(
                step_result, skill_id=problem.skill_id,
                learner_line_count=len(learner_lines),
            )
            if mid:
                misconception = mid
                source = "step"

        _attempt_id = None
        try:
            _attempt_id = store.save_attempt(
                session_id=session_id,
                learner_id=learner_id,
                skill_id=problem.skill_id,
                response=learner_text[:500],
                diagnosis_rule_id=diag.rule_id or "",
                misconception_id=misconception,
                hint_level=None,
                error_type=diag.error_type.value,
                question_id=problem.problem_id,
                provenance=source_provenance,
            )
        except (LearnerStoreStorageError, sqlite3.Error, RuntimeError) as exc:
            print(f"ERROR: attempt could not be persisted: {exc}")
            raise SystemExit(1)

        _all_steps_matched = True
        _step_awarded = 0
        _step_total = 0
        if step_result and step_result.get("total_marks", 0) > 0:
            _step_awarded = step_result.get("awarded_marks", 0)
            _step_total = step_result.get("total_marks", 0)
            for s in step_result.get("steps", []):
                if s.get("match_status") != "MATCHED":
                    _all_steps_matched = False
                    break

        _step_full = (step_result and step_result.get("total_marks", 0) > 0 
                      and _step_awarded == _step_total)

        if _step_full or (g.kind.value == "match" and _all_steps_matched):
            print()
            print("=" * 60)
            print("  ✅ Correct.")
            print("=" * 60)

            # If this is the original question and they previously struggled
            if attempts > 1 or _variant_practice_done:
                print()
                print("  You mastered it. Do you want to do 5 practice questions right now, or save them as homework?")
                print("  1. Try 5 now")
                print("  2. Save as homework and move on")
                print("  3. Skip to next question")
                hw_choice = input("  > ").strip()

                if hw_choice == "1":
                    print("\n  Starting 5 practice questions...")
                    # Fire 5 variants
                    pool = _load_variant_pool_for_problem(problem, sub_id)
                    if pool:
                        import random
                        for i in range(5):
                            var_data = random.choice(pool)
                            print(f"\n  [{i+1}/5] {var_data['variant_question']}")
                            print("  (Type 'done' when finished, or press Enter to skip)")
                            ans = input("  > ").strip()
                            if ans.lower() == "done":
                                print("  ✓ Variant prompt completed.")
                            # In a full build, we would grade this. For now, we just loop to track the flow.
                    return
                elif hw_choice == "2":
                    # Log homework assignment to the store
                    if not store.log_event(
                        learner_id, problem.skill_id, problem.problem_id,
                        "HOMEWORK_ASSIGNED",
                        f"5 variants for {sub_id}",
                        session_id,
                    ):
                        print("  ERROR: homework assignment could not be persisted.")
                    else:
                        print("  ✅ Saved as homework. Moving on.")
                    return
                else:
                    print("  Skipping to next question.")
                    return
            return

        # "Answer correct but method incomplete" — ONLY when the math
        # grader confirms the answer is actually correct.
        if g.kind.value == "match" and not _all_steps_matched and not misconception:
            print()
            print("=" * 60)
            print(f"  Answer correct. Method incomplete — "
                  f"{_step_awarded}/{_step_total}.")
            print("=" * 60)
            print()
            print("  Tanaka: Your answer is right. Let me show you the")
            print("  presentation the examiner expects for full marks:")
            print()
            try:
                _pb = _show_playbook_if_available(problem)
            except (LearnerStoreStorageError, sqlite3.Error, RuntimeError) as exc:
                print(f"ERROR: variant attempt could not be persisted: {exc}")
                raise SystemExit(1)
            return

        print()
        # System codes are hidden. We print the human-readable diagnosis.
        if misconception:
            # 1. Check if it's a sign flip error FIRST. Build dynamic message.
            if ("SIGN_ERROR" in misconception or "SIGN_FLIP" in misconception) and "INEQ" not in misconception:
                import re as _re
                l_nums = [float(n) for n in _re.findall(r"[-+]?\d*\.?\d+", learner_text) if n not in ('', '-', '+')]
                e_nums = [float(n) for n in _re.findall(r"[-+]?\d*\.?\d+", problem.expected_answer) if n not in ('', '-', '+')]

                if len(l_nums) >= 2 and len(e_nums) >= 2 and sorted([abs(x) for x in l_nums]) == sorted([abs(x) for x in e_nums]):
                    wrong = next((l for l in l_nums if l not in e_nums), l_nums[0])
                    right = next((e for e in e_nums if e not in l_nums), e_nums[0])
                    w_str = f"+{int(wrong)}" if wrong > 0 else str(int(wrong))
                    r_str = f"+{int(right)}" if right > 0 else str(int(right))
                    print(f"  Tanaka: You wrote {w_str}, but the root is {r_str}. The number is right, but the sign is flipped.")
                else:
                    print("  Tanaka: Your numbers are completely wrong. Check your working.")

            # 2. If not a sign flip, use the generic JSON message
            else:
                obj = _to.find_for(misconception, problem.problem_id)
                _lesson = None
                try:
                    from src.tutor.diagnosis import get_teaching
                    _lesson = get_teaching(misconception, getattr(problem, "skill_id", None))
                except Exception:
                    pass
                if _lesson:
                    for _ln in _lesson.split("\n"):
                        print("  Tanaka: " + _ln if _ln.strip() else "")
                elif obj and obj.get("learner_message"):
                    print(f"  Tanaka: {obj['learner_message']}")
                else:
                    print(f"  Tanaka: There is a mistake here. Let's look at it together.")
            
            # DYNAMIC TUTOR FOCUS: only show escalation if this specific mistake matches the teacher's plan
            if _PLAN_RUNNER_OK and misconception:
                try:
                    _dyn_drill = get_drill_for_skill(learner_id, getattr(problem, "skill_id", None))
                    if _dyn_drill and _dyn_drill.get("misconception_id") == misconception:
                        print()
                        _dyn_lines = format_drill_instruction_for_display(_dyn_drill)
                        for _dln in _dyn_lines:
                            print(_dln)
                        print()
                except Exception:
                    pass
            
            print()

            # Try the specific question playbook first
            played_book = _show_playbook_if_available(problem)
            if played_book and _attempt_id:
                _playbook = played_book.get("playbook") or {}
                _delivered_type = (
                    "worked_example"
                    if (played_book.get("example_demonstration")
                        or _playbook.get("memo_steps"))
                    else "hint"
                )
                store.interventions.record_delivered_intervention(
                    attempt_id=_attempt_id,
                    delivery_key="question-playbook",
                    action_type=_delivered_type,
                    action_desc="Question-specific playbook delivered",
                    version=store.interventions.content_version(played_book),
                    assistance={"kind": "question_playbook"},
                    details={"delivery_kind": "question_playbook"},
                )

                if obj and obj.get("question_id") == problem.problem_id:
                    try:
                        _teaching_outcome = _to.teach(obj)
                    except Exception as _e:
                        pass
                    else:
                        record_teaching_objective_delivery(
                            store, _attempt_id, obj, _teaching_outcome
                        )

            # If no playbook, fallback to the generic objective
            if not played_book and obj is not None:
                try:
                    _teaching_outcome = _to.teach(obj)
                except Exception as _e:
                    pass
                else:
                    record_teaching_objective_delivery(
                        store, _attempt_id, obj, _teaching_outcome
                    )
        else:
            # ── FLOOR: no rule fired. Never say "no rule fired".
            # Name the failing memo step (learner-facing), then the
            # shape's misconceptions (education), then a concrete
            # floor that is not a shrug.
            _fallback_named = False

            # 1. Name the failing memo step
            _f_desc  = None
            _f_idx   = None
            _f_marks = None
            if step_result and step_result.get("steps"):
                for _i, _s in enumerate(step_result["steps"], 1):
                    if _s.get("match_status") in ("NOT_MATCHED", "UNCERTAIN"):
                        _f_desc  = (_s.get("desc") or "").strip()
                        _f_idx   = _i
                        _f_marks = _s.get("marks")
                        break
            if _f_desc:
                _fallback_named = True
                _award = ""
                if _f_marks:
                    _award = f" (worth {_f_marks} mark{'s' if _f_marks != 1 else ''})"
                print(f"  The step that did not match the memo is step {_f_idx}:")
                print(f"    {_f_desc}{_award}")

            # 2. Educate via the shape's misconception list
            try:
                from src.tutor.diagnosis import RULES as _RULES
                _shape_mids = list(_RULES.get(problem.skill_id, []))
            except Exception:
                _shape_mids = []
            _msgs = []
            for _mid in _shape_mids:
                try:
                    _obj = _to.find_for(_mid, problem.problem_id)
                    if _obj and _obj.get("learner_message"):
                        _msgs.append(_obj["learner_message"])
                except Exception:
                    pass
            if _msgs:
                _fallback_named = True
                print()
                print("  On problems of this shape, the mistakes learners make")
                print("  most often are:")
                for _m in _msgs[:4]:
                    print(f"    · {_m}")

            # 3. Absolute floor — tutor must say something specific
            if not _fallback_named:
                print("  The answer is not correct. The tutor does not yet have")
                print("  a rule for this exact step. Let us work through a similar")
                print("  problem together and name the traps as we go.")

        print()
        if attempts >= max_attempts:
            break

        # AUTOMATIC VARIANT FIRING
        if not _variant_practice_done:
            print()
            print("  " + "=" * 56)
            print("  Tanaka: Let's solidify this by trying a similar problem.")
            print("  (Type 'skip' at the input prompt to go back to the original question)")
            print("  " + "=" * 56)
            _variant_practice_done = True
        else:
            # ALWAYS auto-fire. No prompt.
            print()
            print("  " + "=" * 56)
            print("  Tanaka: Let's try another one.")
            print("  (Type 'skip' at the input prompt to stop, 'q' to quit)")
            print("  " + "=" * 56)

        if True: # Variant block
            import json as _jv
            import random as _rv
            _variant_practice_done = True


            _parts = problem.problem_id.split("_")
            _sub_id = _parts[2][1:] if len(_parts) >= 3 else problem.problem_id
            _pool = _load_variant_pool_for_problem(problem, _sub_id)
            if not _pool:
                print("\n  [No validated variants are available. You can retry the original question.]\n")
                continue

            if _pool:
                _variant_attempts = 0
                while True:
                    _variant_attempts += 1
                    _var = _rv.choice(_pool)

                    print()
                    print("=" * 60)
                    print("  VARIANT PRACTICE  (attempt " + str(_variant_attempts) + ")")
                    print("=" * 60)
                    print("  " + _var["variant_question"])
                    if not store.log_event(
                        learner_id, problem.skill_id, problem.problem_id,
                        "AUTO_VARIANT_SERVED",
                        "System automatically served a variant after failure.",
                        session_id,
                    ):
                        print("  ERROR: variant-served outcome could not be persisted.")
                    # variant diagram display (DP-15a, 2026-11-17)
                    _v_dpath = _var.get("diagram_path")
                    if _v_dpath:
                        from pathlib import Path as _VPath
                        _v_ppath = _VPath(_v_dpath)
                        if _v_ppath.exists():
                            print("  Variant image: " + str(_v_dpath))
                            _v_opened = False
                            try:
                                _os.startfile(str(_v_ppath.resolve()))
                                _v_opened = True
                            except Exception:
                                try:
                                    import subprocess as _vsub
                                    _vsub.run(["explorer.exe", str(_v_ppath.resolve())], check=False, timeout=3)
                                    _v_opened = True
                                except Exception:
                                    _v_opened = False
                            if _v_opened:
                                print("  (attempted to open)")
                            else:
                                print("  (open the path above)")
                            _v_reason = _var.get("diagram_partial_reason")
                            if _var.get("diagram_status") == "partial" or _v_reason:
                                print("  [!] Diagram is partial - " + (_v_reason or "content incomplete"))
                    print()
                    print("  Show your working. One line at a time.")
                    print("  - Type 'done' when finished")
                    print("  - Type 'v' for a new variant, 'skip' to go back, 'q' to quit")
                    print()

                    _var_lines = []
                    while True:
                        _ln = input("  Line " + str(len(_var_lines)+1) + ": ").strip()
                        # variant question channel
                        if _ln and (_ln.startswith("?") or _ln.lower().startswith("/ask")
                                    or _looks_like_natural_question(_ln)):
                            try:
                                from src.tutor.conversation import capture_question
                                _vconv = capture_question(
                                    store, learner_id, session_id,
                                    skill_id=getattr(problem, "skill_id", ""),
                                    question_id=getattr(problem, "problem_id", ""),
                                    question_text=_ln,
                                )
                                if _vconv and _vconv.get("answer_text"):
                                    print()
                                    print(f"  Tanaka: {_vconv['answer_text']}")
                                    print()
                                else:
                                    print()
                                    print("  Tanaka: Noted. Let's keep going.")
                                    print()
                            except Exception as _e:
                                print(f"  [question capture failed: {_e}]")
                            continue
                        if _ln.lower() in ("q", "quit", "exit"):
                            return
                        if _ln.lower() in ("s", "skip"):
                            print()
                            print("  " + "=" * 56)
                            print("  Tanaka: I notice you stopped here.")
                            print("  That's completely okay. We've done " + str(_variant_attempts) + " variant(s), and it's")
                            print("  better to rest than to burn out. I've saved a note that you")
                            print("  struggled with this shape, so we can pick it up fresh next time.")
                            print("  " + "=" * 56)
                            if not store.log_event(
                                learner_id, problem.skill_id, problem.problem_id,
                                "QUIT_AFTER_VARIANTS",
                                "Quit after " + str(_variant_attempts) + " variants",
                                session_id
                            ):
                                print("  ERROR: quit outcome could not be persisted.")
                            print()
                            print("  Where to next?")
                            print("    1. Back to original question")
                            print("    2. Next subquestion")
                            print("    3. Question list")
                            print("    4. End session")
                            _nav = input("  > ").strip()
                            if _nav == "1":
                                return "RETRY"
                            elif _nav == "2":
                                return "NEXT"
                            elif _nav == "3":
                                return "MENU"
                            elif _nav == "4":
                                return "QUIT"
                            else:
                                return "RETRY"
                        if _ln.lower() == "v":
                            if not store.log_event(
                                learner_id, problem.skill_id, problem.problem_id,
                                "MANUAL_VARIANT_REQUEST",
                                "Learner voluntarily asked for a variant.",
                                session_id,
                            ):
                                print("  ERROR: variant-request outcome could not be persisted.")
                            print("  Getting a new variant...")
                            break  # Break to outer loop to pick a new variant
                        if _ln.lower() == "done":
                            break
                        if _ln.lower() in ("b", "back", "skip"):
                            print("  [Skipping variant...]")
                            break
                        if _ln.lower() in ("undo", "edit"):
                            if _var_lines:
                                _removed = _var_lines.pop()
                                print(f"  [Removed: {_removed}]")
                                print(f"  Line {len(_var_lines)+1}: ", end="", flush=True)
                                continue
                            else:
                                print("  [Nothing to undo]")
                                print(f"  Line 1: ", end="", flush=True)
                                continue
                        if _ln.startswith("answer:"):
                            _var_lines.append(_ln.split(":", 1)[1].strip())
                            break
                        if _ln:
                            _var_lines.append(_ln)
                    # v-intercept fix: skip grading when learner pressed "v" before answering
                    if not _var_lines:
                        continue
                    _var_text = "\n".join(_var_lines)

                    from src.tutor.math_grader import grade as _vg
                    _gv = _vg(_var_text, _var["expected"])

                    # Diagnose FIRST so evidence and misconception_id are correct
                    from src.tutor.diagnosis import diagnose as _vd_pre
                    try:
                        _dv_pre = _vd_pre(problem.skill_id, _var_text, _var["expected"])
                        _mid_pre = _dv_pre.misconception_id
                    except Exception:
                        _mid_pre = None

                    try:
                        _variant_identity = _variant_attempt_identity(
                            store, learner_id, problem, _var, modality="typed_cli"
                        )
                        _var_evidence = {
                            "version": 2,
                            "variant_identity_contract_version": 1,
                            "raw": {
                                "question_id": "VAR_Q" + _sub_id,
                                "skill_id": problem.skill_id,
                                "learner_lines": list(_var_lines),
                                "final_answer": _var_lines[-1] if _var_lines else "",
                                "line_count": len(_var_lines),
                                "is_variant": True,
                                "source_question": problem.problem_id,
                            },
                            "interpretation": {
                                "match_kind": _gv.kind.value,
                                "matcher": _gv.matcher,
                                "expected_answer": _var["expected"],
                            },
                            "variant_identity": _variant_identity,
                            "diagnosis": {"misconception_id": _mid_pre} if _mid_pre else None,
                        }
                        store.save_attempt(
                            session_id=session_id, learner_id=learner_id, skill_id=problem.skill_id,
                            response=_var_text[:500], diagnosis_rule_id="", misconception_id=_mid_pre,
                            hint_level=None, error_type=_gv.kind.value, evidence=_var_evidence,
                            question_id="VAR_Q" + _sub_id,
                            provenance=source_provenance,
                        )
                    except Exception:
                        pass

                    if _gv.kind.value == "match":
                        print()
                        print("  ✅ Correct! You mastered the variant.")
                        print("  Now let's go back to the original question.")
                        print()
                        break
                    else:
                        print()
                        print(f"  grade:  {_gv.kind.value}  ({_gv.matcher})")
                        print()
                        from src.tutor.diagnosis import diagnose as _vd
                        try:
                            _dv = _vd(problem.skill_id, _var_text, _var["expected"])
                            _mid = _dv.misconception_id
                        except Exception:
                            _mid = None

                        # DYNAMIC SIGN FLIP CHECK (Only if absolute values match!)
                        _is_sign_flip = False
                        if _mid and ("SIGN_ERROR" in _mid or "SIGN_FLIP" in _mid or _gv.matcher == "single_value_mismatch"):
                            import re as _re

                            # Single-value case (log, trig, single-answer): compare last number
                            if _gv.matcher == "single_value_mismatch":
                                _last = _var_text.strip().split("\n")[-1] if _var_text else ""
                                l_nums = [float(n) for n in _re.findall(r"[-+]?\d*\.?\d+", _last) if n not in ('', '-', '+')]
                                e_nums = [float(n) for n in _re.findall(r"[-+]?\d*\.?\d+", _var["expected"]) if n not in ('', '-', '+')]
                                if l_nums and e_nums and abs(l_nums[-1]) == abs(e_nums[-1]) and l_nums[-1] != e_nums[-1]:
                                    _is_sign_flip = True
                                    w = l_nums[-1]
                                    r = e_nums[-1]
                                    w_str = f"+{int(w)}" if w > 0 else str(int(w))
                                    r_str = f"+{int(r)}" if r > 0 else str(int(r))
                                    print(f"  Tanaka: You wrote {w_str}, but the answer is {r_str}. The number is right, but the sign is flipped.")
                                else:
                                    print("  Tanaka: Your numbers are completely wrong. Check your working.")
                            else:
                                # Multi-value case (roots, pairs): existing logic
                                l_nums = [float(n) for n in _re.findall(r"[-+]?\d*\.?\d+", _var_text) if n not in ('', '-', '+')]
                                e_nums = [float(n) for n in _re.findall(r"[-+]?\d*\.?\d+", _var["expected"]) if n not in ('', '-', '+')]
                                if len(l_nums) >= 2 and len(e_nums) >= 2 and sorted([abs(x) for x in l_nums]) == sorted([abs(x) for x in e_nums]):
                                    _is_sign_flip = True
                                    wrong = next((l for l in l_nums if l not in e_nums), l_nums[0])
                                    right = next((e for e in e_nums if e not in l_nums), e_nums[0])
                                    w_str = f"+{int(wrong)}" if wrong > 0 else str(int(wrong))
                                    r_str = f"+{int(right)}" if right > 0 else str(int(right))
                                    print(f"  Tanaka: You wrote {w_str}, but the root is {r_str}. The number is right, but the sign is flipped.")
                                else:
                                    print("  Tanaka: Your numbers are completely wrong. Check your working.")
                        else:
                            # Voice map for variant-specific misconceptions
                            _var_voice = None
                            _var_is_lesson = False
                            try:
                                from src.tutor.diagnosis import get_teaching
                                _lesson = get_teaching(_mid, getattr(problem, "skill_id", None)) if _mid else None
                                if _lesson:
                                    _var_voice = _lesson
                                    _var_is_lesson = True
                            except Exception:
                                pass
                            if _var_voice is None and _mid:
                                if _mid == "M_CALCULATION_ERROR" or _mid == "M_SURD_CALCULATION_ERROR":
                                    _var_voice = "Your method is right, but the final number is wrong. Go back to your last step and recalculate carefully."
                                elif _mid == "M_UNITS_IN_ANSWER":
                                    _var_voice = "Your numbers are right, but you've attached units. In 'solve for x' questions, leave off the units."
                                elif _mid == "M_INCOMPLETE_ROOTS":
                                    _var_voice = "You gave one root. A quadratic has two. The second one is missing."
                                elif _mid == "M_AND_OR_CONFUSION":
                                    _var_voice = "You used 'and'. The memo wants 'or'."
                                elif _mid == "M_COORDINATE_SWAP":
                                    _var_voice = "You swapped x and y. Read the question again."
                                elif _mid == "M_COORDINATE_SIGN_FLIP":
                                    _var_voice = "The number is right, but one sign is flipped."
                                elif _mid == "M_INCOMPLETE_PAIR":
                                    _var_voice = "You found the x values but not the y values."
                                elif _mid == "M_INEQ_MISSING_INTERVAL":
                                    _var_voice = "You found one interval, but there's a second one."
                                else:
                                    _obj = _to.find_for(_mid)
                                    if _obj and _obj.get("learner_message"):
                                        _var_voice = _obj["learner_message"]
                            if not _var_voice:
                                _var_voice = _var.get("fatal_error", "There is an error here.")
                            if _var_is_lesson:
                                for _ln in _var_voice.split("\n"):
                                    print("  Tanaka: " + _ln if _ln.strip() else "")
                            else:
                                print("  Tanaka: " + _var_voice)

                        print()
                        print("  🎯 THE INSTRUCTION:")
                        print("     " + _var.get("hack", "Follow the method carefully."))

                        print()
                        print("  🚀 THE FAST PATH:")
                        print("     " + _var.get("fast_path", "Show your steps."))

                        print()
                        print("  🎯 DEMONSTRATION:")
                        for _dm in _var["demonstration"].split("\n"):
                            print("     " + _dm)

                        print()
                        print("  ✍️  HOW TO WRITE IT IN YOUR ANSWER BOOK:")
                        for _bl in _var["answer_book_layout"]:
                            print("     " + _bl)

                        if _var.get("memo_marks"):
                            print()
                            print("  📝 WHERE THE MARKS ARE:")
                            for _mk in _var["memo_marks"]:
                                print("     - " + _mk)
                        print()
                        print("  " + "=" * 56)
                        print("  Tanaka: Let's try another one.")
                        print("  (Type 'skip' at the input prompt to stop)")
                        print("  " + "=" * 56)
            continue

    print()
    print("  (max attempts reached for this question)")





def _show_dependencies(problem, store, learner_id):
    """Flip back through every prior subquestion of this question.

    For each prior subquestion, show:
      - the number and prompt (from the template)
      - every line the learner wrote (from evidence_json.raw.learner_lines)
      - the diagnosis if there was one (misconception_id)
      - the learner-facing message from the objective (if any)
      - the mark (from evidence_json.interpretation and step_scheme, if present)

    Returns True to continue, False to go back.
    """
    import json as _j
    try:
        from src.tutor.question_loader import (
            subquestion_info, load_template_for,
        )
        from src.tutor import teaching_objectives as _to
        info = subquestion_info(problem.problem_id)
    except Exception:
        return True
    if not info:
        return True

    given = info.get("given_from") or []
    _skills_raw = info.get("requires_skills") or []
    if not given and not _skills_raw:
        return True

    # Load the parent template so we can read each prior subquestion's
    # prompt text.
    tpl = load_template_for(problem.problem_id)
    prev_by_n = {}
    if tpl:
        for sq in tpl.get("subquestions", []):
            n = str(sq.get("n", "")).strip()
            if n:
                prev_by_n[n] = sq

    stem_parts = problem.problem_id.split("_")
    stem_prefix = stem_parts[0] + "_" + stem_parts[1] + "_Q"

    print()
    print("  ── flipping back through your work on this question ──")
    print()

    any_missing = False

    for prev_n in given:
        prev_id = stem_prefix + str(prev_n)
        sq = prev_by_n.get(str(prev_n), {})
        prompt_text = sq.get("prompt_template") or "(question text not available)"

        print(f"  {prev_n}  {prompt_text}")

        try:
            row = store.conn.execute(
                "SELECT response, error_type, misconception_id, "
                "       evidence_json "
                "FROM attempt "
                "WHERE learner_id = ? AND question_id = ? "
                "ORDER BY timestamp DESC LIMIT 1",
                (learner_id, prev_id),
            ).fetchone()
        except Exception:
            row = None

        if row is None:
            any_missing = True
            print(f"      (you have not attempted this)")
            print()
            continue

        # Full line-by-line working from evidence_json
        lines = []
        try:
            ev = _j.loads(row["evidence_json"]) if row["evidence_json"] else {}
            raw = ev.get("raw") or {}
            lines = raw.get("learner_lines") or []
        except Exception:
            lines = []
        if not lines and row["response"]:
            lines = [row["response"]]

        for i, ln in enumerate(lines, 1):
            print(f"      Line {i}:  {ln}")

        # Diagnosis and message
        mid = row["misconception_id"]
        if mid:
            print(f"      Noticed: {mid}")
            try:
                obj = _to.find_for(mid)
                if obj and obj.get("learner_message"):
                    print(f"      Tanaka:  {obj['learner_message']}")
            except Exception:
                pass

        # Result line — tell the learner the outcome, not the code word.
        err = (row["error_type"] or "").strip()
        if err == "none":
            print(f"      Result:  correct")
        elif mid:
            # A specific misconception was identified — the learner was
            # already told what it was in the Tanaka line above.
            print(f"      Result:  not correct")
        else:
            print(f"      Result:  not correct — the tutor did not "
                  f"recognise this one")

        print()

    # NEW: cross-section skill prerequisites (requires_skills).
    _skills = []
    for _s in _skills_raw:
        if isinstance(_s, str) and _s.strip():
            _skills.append(_s.strip())
        elif isinstance(_s, dict):
            _sid = (_s.get("skill_id") or _s.get("id") or "").strip()
            if _sid:
                _skills.append(_sid)

    _prev_ids = {stem_prefix + str(n) for n in given}
    _skill_missing = []

    for _sid in _skills:
        if _sid == problem.skill_id:
            continue
        try:
            _srow = store.conn.execute(
                "SELECT response, error_type, misconception_id, "
                "       evidence_json, question_id "
                "FROM attempt "
                "WHERE learner_id = ? AND skill_id = ? "
                "ORDER BY timestamp DESC LIMIT 1",
                (learner_id, _sid),
            ).fetchone()
        except Exception:
            _srow = None
        if _srow is None:
            _skill_missing.append(_sid)
            continue
        if _srow["question_id"] in _prev_ids:
            continue
        print(f"  {_sid}  [earlier attempt on {_srow['question_id']}]")
        _slines = []
        try:
            _sev = _j.loads(_srow["evidence_json"]) if _srow["evidence_json"] else {}
            _sraw = _sev.get("raw") or {}
            _slines = _sraw.get("learner_lines") or []
        except Exception:
            _slines = []
        if not _slines and _srow["response"]:
            _slines = [_srow["response"]]
        for _i, _ln in enumerate(_slines, 1):
            print(f"      Line {_i}:  {_ln}")
        _smid = _srow["misconception_id"]
        if _smid:
            print(f"      Noticed: {_smid}")
            try:
                _sobj = _to.find_for(_smid)
                if _sobj and _sobj.get("learner_message"):
                    print(f"      Tanaka:  {_sobj['learner_message']}")
            except Exception:
                pass
        _serr = (_srow["error_type"] or "").strip()
        if _serr == "none":
            print(f"      Result:  correct")
        elif _smid:
            print(f"      Result:  not correct")
        else:
            print(f"      Result:  not correct — the tutor did not recognise this one")
        print()

    if _skill_missing:
        any_missing = True
        _shown = ", ".join(_skill_missing[:3])
        _suffix = f" (+{len(_skill_missing)-3} more)" if len(_skill_missing) > 3 else ""
        print(f"  No earlier work on: {_shown}{_suffix}")
        print()

    print("  ──────────────────────────────────────────────────────────")
    if any_missing:
        print("  Some earlier parts have not been attempted.")
        print("  The question can still be done if the given values are")
        print("  clear from the paper.")
        print()
        choice = input("  Try now, or go back? [t/b]: ").strip().lower()
        if choice in ("b", "back", "no", "n"):
            return False
    else:
        print("  All earlier parts have been attempted.")
    print()

    return True

def _marks_for_subquestion(problem):
    """Best-effort marks for a subquestion from the CSV. Returns int or None."""
    import csv as _csv
    parts = problem.problem_id.split("_")
    if len(parts) < 3:
        return None
    year, paper = parts[0], parts[1]
    qsub = parts[2]
    qnum = qsub[1:].split(".")[0]
    subq_id = qsub[1:]
    csv_path = ROOT / "data" / "processed" / "mapped" / year / ("question_topic_map_" + year + "_v2.csv")
    if not csv_path.exists():
        return None
    try:
        with open(csv_path, encoding="utf-8", errors="ignore") as f:
            for r in _csv.DictReader(f):
                rp = (r.get("paper") or "").strip()
                rq = (r.get("question_number") or "").strip().split(".")[0]
                rs = (r.get("subquestion") or "").strip()
                if rp == paper and rq == qnum and rs == subq_id:
                    m = (r.get("marks") or "").strip()
                    if m:
                        try:
                            return int(float(m))
                        except ValueError:
                            pass
    except Exception:
        pass
    return None


def _subq_sort_key(p):
    parts = p.problem_id.split("_")
    if len(parts) < 3:
        return (999,)
    nums = parts[2][1:].split(".")
    key = []
    for x in nums:
        try:
            key.append(int(x))
        except ValueError:
            key.append(0)
    return tuple(key)


def _build_groups(problems):
    from collections import defaultdict
    groups = defaultdict(list)
    for prob in problems:
        parts = prob.problem_id.split("_")
        if len(parts) < 3:
            continue
        year, paper, qsub = parts[0], parts[1], parts[2]
        qnum = qsub[1:].split(".")[0]
        groups[(year, paper, qnum)].append(prob)
    for k in list(groups.keys()):
        groups[k] = sorted(groups[k], key=_subq_sort_key)
    return groups


def _pick_paper_question(problems):
    """Paper -> Year -> Question list."""
    groups = _build_groups(problems)

    while True:
        print()
        print("=" * 60)
        print("Practice Problem")
        print("=" * 60)
        print("  1. Paper 1")
        print("  2. Paper 2")
        print("  B. Back")
        print("=" * 60)
        choice = input("Choose [1-2, B]: ").strip().upper()
        if choice == "B":
            return None
        if choice not in ("1", "2"):
            continue
        paper_label = "P" + choice

        years = sorted(set(k[0] for k in groups if k[1] == paper_label), reverse=True)
        if not years:
            print("No questions found for this paper.")
            continue

        print()
        print("Paper " + choice + " — Choose a Year")
        print("=" * 60)
        for i, y in enumerate(years, 1):
            print("  " + str(i) + ". " + y)
        print("  B. Back")
        print("=" * 60)
        ychoice = input("Choose [1-" + str(len(years)) + ", B]: ").strip().upper()
        if ychoice == "B":
            continue
        if not ychoice.isdigit() or not (1 <= int(ychoice) <= len(years)):
            continue
        year = years[int(ychoice) - 1]

        q_keys = [k for k in groups if k[0] == year and k[1] == paper_label]
        def q_num(k):
            try:
                return int(k[2])
            except ValueError:
                return 99
        q_keys.sort(key=q_num)

        print()
        print(year + " Paper " + choice + " — Questions")
        print("=" * 60)
        for i, k in enumerate(q_keys, 1):
            g = groups[k]
            topic_label = g[0].topic if g else "???"
            print("  " + str(i).rjust(2) + ". Q" + k[2].ljust(3) + "  (" + topic_label + ") - " + str(len(g)) + " subquestions")
        print("  B. Back")
        print("=" * 60)
        qchoice = input("Choose [1-" + str(len(q_keys)) + ", B]: ").strip().upper()
        if qchoice == "B":
            continue
        if not qchoice.isdigit() or not (1 <= int(qchoice) <= len(q_keys)):
            continue
        return groups[q_keys[int(qchoice) - 1]]


def _maybe_run_retention_check(learner_id, store, engine, session_id, logger):
    """If a retention check is due per the plan, offer to run it.
    Returns True if a check was attempted (regardless of pass/fail).
    Defensive: any error in plan runner falls through to False."""
    if not _PLAN_RUNNER_OK:
        return False
    try:
        action = get_retention_check_due(learner_id)
        if not action:
            return False

        skill_id = action.get("skill_id", "")
        skill_display = action.get("display_skill") or skill_id

        print()
        print("=" * 60)
        print(f"  📋 Retention check due: {skill_display}")
        print("=" * 60)
        print(f"  {action.get('why', 'A provisional mastery decision is due for verification.')}")
        print()
        print("  This is a 5-question unassisted check (~15 minutes).")
        print("  It verifies whether the provisional mastery held up.")
        print()
        choice = input("  Run now? [Y/n]: ").strip().lower()
        if choice in ("n", "no"):
            print("  (Skipped — you can run it later.)")
            return False

        pool_path = action.get("variant_pool")
        if not pool_path:
            print(f"  [No variant pool available for {skill_id}]")
            return False

        full_path = Path(pool_path) if Path(pool_path).is_absolute() else ROOT / pool_path
        if not full_path.exists():
            print(f"  [Variant pool not found: {full_path}]")
            return False

        import json as _j, random as _r
        with open(full_path, encoding="utf-8") as _f:
            pool = _j.load(_f)
        if len(pool) < 5:
            print(f"  [Insufficient variants — need 5, have {len(pool)}]")
            return False

        selected = _r.sample(pool, 5)

        print()
        print("=" * 60)
        print(f"  Retention check — 5 questions on {skill_display}")
        print("=" * 60)
        print("  Unassisted. Take your time. Type 'done' after each answer.")
        print()

        passes = 0
        question_ids = []
        per_question = []

        for idx, var in enumerate(selected, 1):
            prompt = var.get("variant_question") or var.get("prompt") or "(no prompt)"
            expected = var.get("expected") or ""
            qid = f"RET_{idx}"
            question_ids.append(qid)

            print()
            print(f"  ── Question {idx} of 5 ──")
            print(f"  {prompt}")
            print()

            lines = []
            while True:
                try:
                    line = input(f"  Line {len(lines)+1}: ").rstrip()
                except (EOFError, KeyboardInterrupt):
                    return True
                stripped = line.strip()
                if stripped.lower() in ("q", "quit", "exit"):
                    print("  (Check abandoned — result not logged.)")
                    return True
                if stripped.lower() == "done":
                    if not lines:
                        print("  (Type at least one line before 'done'.)")
                        continue
                    break
                if stripped:
                    lines.append(stripped)

            text = " ".join(lines)
            try:
                from src.tutor.math_grader import grade as _grade
                g = _grade(text, expected)
                is_pass = g.kind.value == "match"
            except Exception:
                is_pass = False

            if is_pass:
                passes += 1
                print("  ✓ Correct.")
            else:
                print("  ✗ Not correct.")

            per_question.append({
                "qid": qid, "prompt": prompt, "expected": expected,
                "learner_text": text, "passed": is_pass,
            })

        threshold_k, threshold_n = 4, 5
        passed_check = passes >= threshold_k

        print()
        print("=" * 60)
        # Log the result — find the most recent pending/failed decision for this skill
        try:
            conn = store.conn
            row = conn.execute(
                "SELECT decision_id FROM mastery_decision "
                "WHERE learner_id = ? AND skill_id = ? "
                "AND retention_status IN ('pending', 'failed') "
                "ORDER BY decided_at DESC LIMIT 1",
                (learner_id, skill_id),
            ).fetchone()
            if row:
                status = log_retention_result(
                    conn, row[0], passed_check, question_ids,
                    {"per_question": per_question, "passes": passes, "of": threshold_n},
                )
                if status not in ("passed", "failed"):
                    raise RuntimeError("retention result was not persisted")
                if passed_check:
                    print(f"  ✅ Durable mastery verified — {passes}/{threshold_n}")
                else:
                    print(f"  ⚠️  Durable mastery NOT verified — {passes}/{threshold_n} (needed {threshold_k})")
                    print("     Provisional mastery did not hold. Marked as failed.")
                print("  (Retention result logged to mastery_decision)")
            else:
                print(f"  [No pending decision found for {skill_id}]")
        except Exception as _e:
            print(f"  [Could not log retention result: {_e}]")

        return True
    except Exception as _e:
        print(f"  [Retention check error: {_e}]")
        return False


def _log_session_drill_outcomes(
    learner_id, session_id, drill_actions_shown, store,
):
    """After session ends, log each drill's outcome by counting
    misconception hits vs passes on the affected skill in this session."""
    if not _PLAN_RUNNER_OK or not drill_actions_shown:
        return
    try:
        conn = store.conn
        for drill in drill_actions_shown:
            skill_id = drill.get("skill_id")
            mid = drill.get("misconception_id")
            action_id = drill.get("action_id")
            if not skill_id:
                continue
            rows = conn.execute(
                "SELECT error_type, misconception_id FROM attempt "
                "WHERE learner_id = ? AND session_id = ? AND skill_id = ?",
                (learner_id, session_id, skill_id),
            ).fetchall()
            if not rows:
                continue
            total = len(rows)
            passes = sum(1 for r in rows
                         if str(r[0] or "").lower() in ("none", "match"))
            miscon_hits = sum(1 for r in rows if r[1] == mid)
            attempted = total > 0
            passed = attempted and miscon_hits == 0 and passes >= 3
            event_id = log_drill_outcome(
                conn, learner_id, session_id, skill_id, action_id,
                attempted, passed, misconception_id=mid,
                evidence_extra={
                    "attempts": total, "passes": passes,
                    "misconception_hits": miscon_hits,
                },
                store=store,
            )
            if not event_id:
                raise RuntimeError("drill outcome was not persisted")
    except Exception as exc:
        print(f"  [Could not log drill outcome: {exc}]")


def _run_whole_question(engine, store, learner_id, session_id, group, logger, *,
                        source_provenance="unknown"):
    """Present the question as an answer book.

    Ordinary CLI use remains ``unknown`` provenance. The explicit parameter
    also lets isolated harnesses tag their test attempts without inferring
    real-learner status from the CLI entrypoint.
    """
    if not group:
        return
    parts = group[0].problem_id.split("_")
    year, paper, qpart = parts[0], parts[1], parts[2]
    qnum = qpart[1:].split(".")[0]
    diagram_path = _diagram_path_for(group[0])

    print()
    print("=" * 60)
    print("  " + year + "  Paper " + paper[1] + "  Question " + qnum)
    print("  Answer Book")
    if diagram_path:
        print("  Paper image: " + str(diagram_path))
        _opened = _open_diagram(group[0])
        if _opened:
            print("  (attempted to open — full page scan, Q" + qnum + " is on it)")
        else:
            print("  (open the path above — full page scan, Q" + qnum + " is on it)")
    else:
        print("  (no paper image for this question)")
    print("=" * 60)

    _i = 0
    _variant_practice_this_subq = False
    _drills_shown_this_session = []
    _drill_action_ids_seen = set()
    while _i < len(group):
        subq = group[_i]
        marks = _marks_for_subquestion(subq)
        marks_label = "[" + str(marks) + "]" if marks else "[?]"
        sub_id = subq.problem_id.split("_")[-1]


        print()
        print("-" * 60)
        print("  " + sub_id)
        print()
        if subq.prompt and subq.prompt != "(question text not available)":
            print("  (Paper reads: " + subq.prompt[:70] + ")")
            print()
        print("  ... write your working below ... (type 'done' to finish)")
        print()
        print("  " + " " * 50 + marks_label)
        print("-" * 60)

        try:
            keep_going = _run_single_anchor(engine, store, learner_id, session_id,
                               subq, logger,
                               skip_diagram=True, skip_dependencies=True,
                               variant_practice_done=_variant_practice_this_subq,
                               source_provenance=source_provenance)

            if keep_going == "QUIT":
                break
            elif keep_going == "MENU":
                return "MENU"
            elif keep_going == "RETRY":
                _variant_practice_this_subq = True  # Persist across retries
                continue
            elif keep_going == "PREV":
                if _i > 0:
                    _i -= 1  # Move back one subquestion
                    _variant_practice_this_subq = False
                    print("\n  [Returning to previous question...]\n")
                    continue
                else:
                    print("\n  [Already at the first question of this block]\n")
                    continue
            else:
                _i += 1  # Move to next subquestion
                _variant_practice_this_subq = False  # Reset for next subq
        except Exception as e:
            print("  [error on subquestion " + sub_id + ": " + str(e) + "]")
            _i += 1

    print()
    print("=" * 60)
    print("  Question " + qnum + " complete.")
    print("=" * 60)

    # Log drill outcomes if any were shown this session
    if _drills_shown_this_session:
        _log_session_drill_outcomes(
            learner_id, session_id, _drills_shown_this_session, store,
        )

    try:
        _skill = group[0].skill_id if group else ""
        show_session_summary(store, learner_id, session_id, _skill, [(r["error_type"] or "") for r in store.conn.execute("SELECT error_type FROM attempt WHERE session_id=? AND learner_id=? AND skill_id=? ORDER BY timestamp", (session_id, learner_id, _skill)).fetchall()])
        show_learner_dashboard(store, learner_id)
    except Exception as _e:
        print(f"  [dashboard unavailable: {_e}]")


if __name__ == "__main__":
    main()
