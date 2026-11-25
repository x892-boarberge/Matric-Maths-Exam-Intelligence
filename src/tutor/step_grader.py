from __future__ import annotations

import csv
import re
from pathlib import Path
from typing import Any

ROOT = Path(__file__).resolve().parents[2]
CSV_DIR = ROOT / "data" / "processed" / "memo_step_marks"


def _load_one(path: Path, by_q: dict) -> None:
    with open(path, encoding="utf-8") as f:
        for row in csv.DictReader(f):
            qid = row["question_id"].strip()
            if not qid:
                continue
            mg = (row.get("method_group") or "A").strip() or "A"
            by_q.setdefault(qid, []).append({
                "index": int(row["step_index"]),
                "desc": row["step_description"].strip(),
                "marks": int(row["marks"]),
                "memo_line": row["memo_line"].strip(),
                "forms": [x.strip() for x in row["acceptable_forms"].split("|") if x.strip()],
                "skill_id": row["skill_id"].strip(),
                "method_tag": row["method_tag"].strip(),
                "method_group": mg,
                "is_final": str(row.get("is_final", "false")).strip().lower() == "true",
                "match_mode": (row.get("match_mode") or "exact").strip().lower() or "exact",
            })


def load_steps(csv_path: Path | None = None) -> dict[str, list[dict[str, Any]]]:
    by_q: dict[str, list[dict[str, Any]]] = {}
    if csv_path is not None:
        _load_one(csv_path, by_q)
    else:
        for p in sorted(CSV_DIR.glob("memo_step_marks_*.csv")):
            _load_one(p, by_q)
    for qid in by_q:
        by_q[qid].sort(key=lambda s: (s["method_group"], s["index"]))
    return by_q


_SEP = re.compile(r"\s*(?:,|\bor\b|;|\band\b)\s*")
_METHOD_MARKERS = re.compile(r"sqrt|\u00b1|\+/-|/2a|b2-4ac|b\^2|\\pm|\u221a|\u221a|\u00b1")


def _norm(s: str) -> str:
    s = s.lower().strip()
    s = s.replace("\u00d7", "*").replace("\u2212", "-").replace("\u2013", "-")
    s = s.replace("\u2234", " ").replace("\u2235", " ")
    s = re.sub(r"^\s*(therefore|so|hence|thus)\b\s*", "", s)
    s = re.sub(r"^\s*(cv|critical values?|answer|sol|solution)\s*[:：]\s*", "", s)
    s = re.sub(r"^=+\s*", "", s)  # strip leading '=' (continuation lines)
    s = s.replace("!=", "\u2260")  # != to ≠
    s = re.sub(r"(\d),(\d)", r"\1.\2", s)
    return s


def _tokens(s: str) -> list[str]:
    parts = _SEP.split(_norm(s))
    return sorted(re.sub(r"\s+", "", p) for p in parts if p.strip())


def _line_matches(line: str, forms: list[str], is_final: bool = False, mode: str = "exact") -> bool:
    if mode == "keyword":
        nline = _norm(line)
        if not nline:
            return False
        # Compact all whitespace: "X = Y" must match "X=Y"
        nline_compact = re.sub(r"\s+", "", nline)
        for form in forms:
            nf = _norm(form)
            if not nf:
                continue
            nf_compact = re.sub(r"\s+", "", nf)
            if nf_compact and nf_compact in nline_compact:
                return True
        return False
    lt = _tokens(line)
    if not lt:
        return False
    lt_set = set(lt)
    for form in forms:
        ft = _tokens(form)
        if not ft:
            continue
        # Universal fix: if the expected tokens are a subset of the learner's tokens, it's a match.
        # This handles learners adding "=0" or intermediate steps.
        if set(ft).issubset(lt_set):
            return True
        # Fallback: exact match
        if ft == lt:
            return True
    return False


def _grade_group(steps, learner_lines):
    used: set[int] = set()
    results = []
    awarded = 0
    for step in steps:
        matched = False
        matched_line = None
        is_final = step.get("is_final", False)
        mode = step.get("match_mode", "exact")
        for i, line in enumerate(learner_lines):
            if i in used and not is_final:
                continue
            if _line_matches(line, step["forms"], is_final=is_final, mode=mode):
                matched = True
                matched_line = line
                if not is_final:
                    used.add(i)
                awarded += step["marks"]
                break
        results.append({
            "index": step["index"],
            "desc": step["desc"],
            "marks": step["marks"],
            "matched": matched,
            "learner_line": matched_line,
            "is_final": is_final,
        })
    return awarded, results, used


def grade_steps(question_id: str, learner_lines: list[str], csv_path: Path | None = None) -> dict[str, Any]:
    steps_map = load_steps(csv_path)
    steps = steps_map.get(question_id, [])
    if not steps:
        return {
            "question_id": question_id,
            "total_marks": 0,
            "awarded_marks": 0,
            "steps": [],
            "feedback": "No step scheme for " + question_id,
        }

    groups: dict[str, list] = {}
    for s in steps:
        groups.setdefault(s["method_group"], []).append(s)

    best_awarded = -1
    best_results = None
    best_group = None
    for g_name, g_steps in groups.items():
        awarded, results, used = _grade_group(g_steps, learner_lines)
        if awarded > best_awarded:
            best_awarded = awarded
            best_results = results
            best_group = g_steps

    results = best_results
    awarded = best_awarded
    g_steps = best_group

    matched_values = {r["learner_line"] for r in results if r["matched"]}
    unmatched_lines = [ln for ln in learner_lines if ln not in matched_values]

    final_matched = any(r["matched"] and r["is_final"] for r in results)
    has_method_evidence = any(_METHOD_MARKERS.search(ln) for ln in unmatched_lines)

    for r in results:
        if r["matched"]:
            r["match_status"] = "MATCHED"
        elif final_matched and has_method_evidence:
            r["match_status"] = "UNCERTAIN"
        else:
            r["match_status"] = "NOT_MATCHED"

    total = sum(s["marks"] for s in g_steps)
    missing = [r for r in results if r["match_status"] == "NOT_MATCHED"]
    uncertain = [r for r in results if r["match_status"] == "UNCERTAIN"]

    if not missing and not uncertain:
        feedback = "Full marks: %d/%d" % (awarded, total)
    elif uncertain and not missing:
        bits = ["cannot verify '%s' (alternate method used)" % u["desc"] for u in uncertain]
        feedback = "%d/%d. " % (awarded, total) + "; ".join(bits)
    else:
        bits = ["missed '%s' (%d mark)" % (m["desc"], m["marks"]) for m in missing]
        if uncertain:
            bits.append("cannot verify " + ", ".join("'%s'" % u["desc"] for u in uncertain))
        feedback = "%d/%d. " % (awarded, total) + "; ".join(bits)

    return {
        "question_id": question_id,
        "total_marks": total,
        "awarded_marks": awarded,
        "steps": results,
        "feedback": feedback,
    }


def grade_steps_inline(steps: list[dict], learner_lines: list[str]) -> dict:
    """Same as grade_steps but takes pre-built steps (no CSV lookup).

    Used for drill variants that don't have a memo question_id.
    Steps must already have: index, desc, marks, forms, match_mode, is_final.
    """
    if not steps:
        return {
            "question_id": "<inline>",
            "total_marks": 0,
            "awarded_marks": 0,
            "steps": [],
            "feedback": "No step scheme.",
        }

    groups: dict[str, list] = {}
    for s in steps:
        groups.setdefault(s.get("method_group", "A"), []).append(s)

    best_awarded = -1
    best_results = None
    best_group = None
    for _name, g_steps in groups.items():
        awarded, results, _used = _grade_group(g_steps, learner_lines)
        if awarded > best_awarded:
            best_awarded = awarded
            best_results = results
            best_group = g_steps

    results = best_results
    awarded = best_awarded
    g_steps = best_group

    matched_values = {r["learner_line"] for r in results if r["matched"]}
    unmatched_lines = [ln for ln in learner_lines if ln not in matched_values]
    final_matched = any(r["matched"] and r["is_final"] for r in results)
    has_method_evidence = any(_METHOD_MARKERS.search(ln) for ln in unmatched_lines)

    for r in results:
        if r["matched"]:
            r["match_status"] = "MATCHED"
        elif final_matched and has_method_evidence:
            r["match_status"] = "UNCERTAIN"
        else:
            r["match_status"] = "NOT_MATCHED"

    total = sum(s["marks"] for s in g_steps)
    missing = [r for r in results if r["match_status"] == "NOT_MATCHED"]
    uncertain = [r for r in results if r["match_status"] == "UNCERTAIN"]

    if not missing and not uncertain:
        feedback = "Full marks: %d/%d" % (awarded, total)
    else:
        bits = ["missed '%s'" % m["desc"] for m in missing]
        if uncertain:
            bits.append("cannot verify " + ", ".join("'%s'" % u["desc"] for u in uncertain))
        feedback = "%d/%d. " % (awarded, total) + "; ".join(bits)

    return {
        "question_id": "<inline>",
        "total_marks": total,
        "awarded_marks": awarded,
        "steps": results,
        "feedback": feedback,
    }

# ==================================================================
# Universal step-to-misconception diagnosis.
#
# The map is derived from (misconception ids) x (memo step
# descriptions) and stored as JSON. It auto-extends when either
# source grows. To rebuild: run scripts/build_step_role_map.py.
# ==================================================================
import json as _json
from pathlib import Path as _Path

_STEP_ROLE_MAP = None


def _load_step_role_map():
    global _STEP_ROLE_MAP
    if _STEP_ROLE_MAP is not None:
        return _STEP_ROLE_MAP
    p = _Path(__file__).resolve().parents[2] / "data" / "processed" / "tutor" / "step_role_map.json"
    if p.exists():
        try:
            _STEP_ROLE_MAP = _json.loads(p.read_text(encoding="utf-8"))
        except Exception:
            _STEP_ROLE_MAP = {}
    else:
        _STEP_ROLE_MAP = {}
    return _STEP_ROLE_MAP


def first_failed_step_diagnosis(step_result, skill_id="", learner_line_count=None):
    """Return (misconception_id, failed_step_description, rule_id).

    Reads the universal map, filtered by skill_id. Returns
    (None, None, None) when no step failed or no mapping fits.
    """
    if not step_result:
        return None, None, None
    steps = step_result.get("steps") or []
    if not steps:
        return None, None, None

    entries = _load_step_role_map().get(skill_id or "", [])
    if not entries:
        return None, None, None

    # Guard: if the learner gave fewer lines than the scheme has
    # non-final steps, they did not attempt the working — the step
    # grader is flagging absence, not error. Do not diagnose a step.
    if learner_line_count is not None:
        non_final = sum(
            1 for s in steps
            if not s.get("is_final")
        )
        if non_final and learner_line_count < non_final:
            return None, None, None

    STOP_LOCAL = {"m", "the", "a", "an", "of", "and", "or", "to", "in",
                  "on", "for", "is", "by", "with", "from", "at", "as",
                  "error", "not"}

    def _kws(text):
        return [w for w in re.findall(r"[a-z]{3,}", text.lower())
                if w not in STOP_LOCAL]

    def _prefix(a, b):
        # Exact match always counts — needed for short stem words like
        # sin, cos, tan (3 chars). Prefix match requires 4+ characters
        # so that "sin" does not accidentally match "since".
        if a == b:
            return True
        if len(a) < 4 or len(b) < 4:
            return False
        return a.startswith(b[:4]) or b.startswith(a[:4])

    for step in steps:
        if step.get("match_status") not in ("NOT_MATCHED", "UNCERTAIN"):
            continue
        desc = step.get("desc") or ""
        if not desc:
            continue
        desc_kws = _kws(desc)
        best_score, best_mid = 0.0, None
        for e in entries:
            sk = e.get("step_keywords", [])
            if not sk or not desc_kws:
                continue
            hits = 0
            for a in desc_kws:
                for b in sk:
                    if _prefix(a, b):
                        hits += 1
                        break
            score = hits / max(len(desc_kws), len(sk), 1)
            if score > best_score:
                best_score, best_mid = score, e.get("misconception_id")
        if best_mid and best_score >= 0.5:
            return best_mid, desc, f"D_STEP_{best_mid}"

    return None, None, None
