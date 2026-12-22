"""SALT-grounded, context-sensitive V7 conversation, not emotional diagnosis.

No marking, mastery, learner records or external provider calls. Reuse the
existing disengagement and SALT policy; a swear word about a maths task is
not automatically hostility toward the tutor.
"""
import re

from .disengagement import detect_disengagement, DisengagementKind
from .salt_check import is_seasoned_hint
from .learner_feedback import _roots, _factor_roots, _compact

_DIFFICULTY = re.compile(
    r"\b(?:it(?:'s|s| is)|this(?:'s| is)|maths? is|the (?:question|work|problem) is)"
    r"\s+(?:(?:so|too|really|very|fuc?k\w*|damn)\s+)*(?:hard|difficult|confusing)\b"
    r"|\bi(?:'m| am)\s+(?:struggling|stuck)\b|\bi (?:said|told you)\b.{0,30}\b(?:hard|difficult|stuck)\b"
    r"|\bstop repeating\b|\byou(?:'re| are) not listening\b",
    re.I,
)
_ABUSE = re.compile(r"\b(?:fuc?k\w*|fuk\w*|shit\w*|idiot\w*|asshole\w*|bastard\w*|dickhead\w*|shut up|piss off)\b", re.I)


def human_kind(comment):
    # Difficulty targeted at the task takes precedence over keyword profanity.
    if _DIFFICULTY.search(comment):
        return "frustrated"
    kind = detect_disengagement(comment).kind
    if kind == DisengagementKind.FRUSTRATED:
        return kind.value
    # Legacy detector uses substring matching (e.g. "hell" in "hello").
    # Require a whole abusive word or phrase in V7.
    if kind == DisengagementKind.HOSTILE and (_ABUSE.search(comment) or
            re.search(r"\b(?:stupid|fool|damn|hell|screw you)\b", comment, re.I)):
        return kind.value
    return None


def safe_teaching(text):
    """Existing SALT hint rules plus explicit abusive-language exclusion."""
    return bool(is_seasoned_hint(text)[0] and not _ABUSE.search(text))


def respond(ctx, comment, active, working, observed, history):
    """Acknowledge the human moment and respond to demonstrated mathematical work."""
    kind = human_kind(comment)
    if not kind:
        return None
    previous = [h["content"].split("\nAbout line ", 1)[0] for h in history[:-1] if h["role"] == "user"]
    repeated = any(human_kind(p) for p in previous)
    prior = "\n".join(h["content"] for h in history[:-1] if h["role"] == "assistant").casefold()
    opener = ("I hear you — explaining it the same way is not helping. " if repeated else
              "I hear you. Let's make this smaller. " if kind == "frustrated" else
              "I am still here. Let's focus on your working. ")
    # Specific mathematical feedback follows the acknowledgement; don't
    # mistake an emotional comment for evidence of a misconception.
    if observed and observed["status"] == "observed_error":
        detail = observed.get("correction") or observed["explanation"]
        if safe_teaching(detail):
            return opener + observed["explanation"] + " " + (detail + " " if detail != observed["explanation"] else "") + observed["next_step"]

    # Confirm the actual factor/root evidence, never marks or mastery.
    wanted = _roots(ctx["expected"])
    factors = _factor_roots(ctx["prompt"])
    shown = _roots(active)
    if wanted and set(factors) == wanted and shown == wanted:
        # A fresh explanation on each follow-up, not a loop through the same cue.
        for root in sorted(wanted):
            if f"x = {root}" not in prior:
                return opener + f"Both roots on your line match this equation. Try substituting x = {root} into the original brackets to see why it works."
        return opener + "Both roots on your line match this equation. The reason is that multiplying any number by zero gives zero. Either bracket can be zero, so the solutions are joined with 'or'."
    if wanted and set(factors) == wanted and active:
        parts = set(re.split(r"or", _compact(active)))
        if parts == {_compact(factor) for factor in factors.values()}:
            if repeated:
                return opener + "Your two equations already follow the zero-product rule. Focus on one bracket: what happens when its constant is moved by the inverse operation?"
            return opener + "Setting both brackets separately to zero is a valid step. Choose one equation and isolate x by applying the same inverse operation to both sides."
        if shown and shown < wanted:
            return opener + "The root on that line is valid. Keep it and look at the remaining factor; what happens when that bracket equals zero?"

    # If actual work is present, never ask to show it again. Advance through
    # vetted playbook cues rather than repeating the first generic prompt.
    candidates = [h for h in ctx.get("hints", []) if safe_teaching(h) and h.casefold() not in prior]
    # With working but no precise alignment, don't claim it is a correct step.
    if candidates:
        cue = candidates[0]
        return opener + cue + (" Let's focus on that one operation." if working else " Try only that step.")
    return opener + ("We have your working. Which operation on the current line would you like me to explain differently?"
                     if working else "Let's pause and look only at what the question asks.")
