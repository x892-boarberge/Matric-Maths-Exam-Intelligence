"""
LLM phraser (Path C hybrid).

The engine decides. The LLM phrases. It never calls tools. It speaks TO
the learner, never about them.

Gated by llm_gate.should_call_llm(): only called on real maths attempts.
"""
import json
from typing import Optional, Dict, Any
from urllib.error import URLError

from . import llm_config
from .llm_transport import post as _post
from .salt_check import is_seasoned, is_seasoned_hint


PHRASER_SYSTEM = """You are a Matric Maths tutor. Reply directly to a
Grade 12 learner. Two sentences maximum. Speak TO the learner.

NEVER: describe the learner, echo input, give the answer, use
"you must" / "you should" / "just" / "obvious" / "as an AI",
sound like a therapist, output labels like "learner:".

EXAMPLE GOOD:
One of your roots has the wrong sign. Look at each factor — what
value of x makes it zero?

EXAMPLE BAD:
The learner is in the "answer demand" state. Let's end on a note of
curiosity.

Choose exactly one of these neutral follow-up questions, without rewriting the verified hint:
What is your next step?
Which step can you check?
What does the question ask you to find?
Can you show your first step?
Write only the chosen question.
"""


FORBIDDEN_PHRASES = [
    "the learner", "the student", "they seem", "i can see that",
    "it seems", "challenging situation", "fueling", "hostility",
    "learner:", "you:", "tutor:",
]


def _build_user_message(ctx: Dict[str, Any]) -> str:
    problem = ctx.get("problem")
    diag = ctx.get("diagnosis")
    hint = ctx.get("specific_hint") or ""
    action = ctx.get("action_type")

    lines = []
    # Only native-derived labels and a curated hint, never raw learner text.
    lines.append("Skill: " + str(getattr(problem, "skill_id", ""))[:160])
    lines.append("Error type: " + str(diag.error_type.value))
    if diag.misconception_id:
        lines.append("Misconception: " + str(diag.misconception_id))
    lines.append("Action: " + str(action.value if action else "NONE"))
    if hint:
        lines.append("Use this hint: " + hint)
    lines.append("")
    lines.append("Write the reply now. Two sentences. Speak to the learner.")
    return "\n".join(lines)


def phrase_response(ctx: Dict[str, Any]) -> Optional[str]:
    if not llm_config.can_send("phrasing", data_class="derived"):
        return None

    url = llm_config.get_url()
    key = llm_config.get_key()
    model = llm_config.get_model("phrasing")
    timeout = llm_config.get_timeout("phrasing")

    if ctx.get("diagnosis") is None:
        return None
    user_msg = _build_user_message(ctx)
    payload = {
        "model": model,
        "messages": [
            {"role": "system", "content": PHRASER_SYSTEM},
            {"role": "user", "content": user_msg},
        ],
        "temperature": 0.5,
        "max_tokens": 80,
    }

    try:
        data = _post(url, key, payload, timeout, task="phrasing", data_class="derived")
    except (URLError, KeyError, ValueError, TimeoutError, OSError):
        return None

    try:
        text = data["choices"][0]["message"]["content"].strip()
    except (KeyError, IndexError, AttributeError, TypeError):
        return None

    if not text:
        return None

    if text.startswith("```"):
        text = text.strip("`").strip()
    if text.startswith('"') and text.endswith('"'):
        text = text[1:-1].strip()

    low = text.lower()
    for phrase in FORBIDDEN_PHRASES:
        if phrase in low:
            return None

    ok, _reason = is_seasoned(text)
    if not ok:
        ok2, _reason2 = is_seasoned_hint(text)
        if not ok2:
            return None

    # Do not replace a verified mathematical instruction with model prose.
    # A model may choose only one of these neutral coaching questions.
    safe_questions = {
        "What is your next step?", "Which step can you check?",
        "What does the question ask you to find?", "Can you show your first step?",
    }
    if text not in safe_questions:
        return None
    hint = ctx.get("specific_hint")
    return (str(hint) + " " + text) if hint else text
