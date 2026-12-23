from __future__ import annotations

import csv
import math
import re
from fractions import Fraction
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


def _append_template_answer_only_alternatives(question_id: str, by_q: dict) -> None:
    """Load explicitly declared official answer-only routes missing from the CSV.

    Templates are the canonical source for official acceptable-answer routes.
    CSV method groups remain authoritative when present, so this only fills a
    missing group. Routes requiring method evidence are deliberately left to a
    step rubric; their final answer alone cannot earn the route's marks.
    """
    try:
        from src.tutor.question_loader import subquestion_info

        info = subquestion_info(question_id)
    except Exception:
        return
    if not info:
        return

    total_marks = info.get("marks")
    if type(total_marks) is not int or total_marks <= 0:
        return

    existing = by_q.get(question_id, [])
    existing_groups = {step["method_group"] for step in existing}
    routes_by_group: dict[str, list[dict[str, Any]]] = {}
    for route in info.get("official_acceptable_answers") or []:
        if not isinstance(route, dict) or route.get("method_evidence_required") is not False:
            continue
        group = route.get("method_group")
        answer = route.get("answer")
        marks = route.get("marks")
        if not isinstance(group, str) or not group.strip():
            continue
        group = group.strip()
        if group in existing_groups:
            continue
        if not isinstance(answer, str) or not answer.strip():
            continue
        if type(marks) is not int or marks <= 0 or marks > total_marks:
            continue
        routes_by_group.setdefault(group, []).append(route)

    for group, routes in routes_by_group.items():
        declared_marks = {route["marks"] for route in routes}
        if len(declared_marks) != 1:
            continue
        marks = declared_marks.pop()
        forms: list[str] = []
        for route in routes:
            candidates = [route.get("answer")]
            extra_forms = route.get("acceptable_forms")
            if isinstance(extra_forms, list):
                candidates.extend(extra_forms)
            for form in candidates:
                if isinstance(form, str) and form.strip() and form not in forms:
                    forms.append(form.strip())
        if not forms:
            continue
        by_q.setdefault(question_id, []).append({
            "index": 1,
            "desc": "Official alternative: " + ", ".join(
                str(route.get("route") or "answer-only route") for route in routes
            ),
            "marks": marks,
            "memo_line": forms[0],
            "forms": forms,
            "skill_id": str(info.get("skill_id") or ""),
            "method_tag": "official_alternative",
            "method_group": group,
            "is_final": True,
            "match_mode": "exact",
        })


def load_steps(csv_path: Path | None = None, *, question_id: str | None = None) -> dict[str, list[dict[str, Any]]]:
    """Load marking rows, optionally scoped to the year/paper in a question ID.

    Some historical CSVs contain copied rows bearing a later year-scoped ID.
    A live year-scoped question must never accumulate another year's duplicate
    rubric rows. Unscoped legacy callers retain the aggregate inventory view.
    """
    by_q: dict[str, list[dict[str, Any]]] = {}
    if csv_path is not None:
        _load_one(csv_path, by_q)
    else:
        paths = sorted(CSV_DIR.glob("memo_step_marks_*.csv"))
        identity = re.match(r"^(?:drill_)?(\d{4})_(P[12])(?:_|$)", str(question_id or ""))
        if identity:
            year, paper = identity.groups()
            file_prefix = f"memo_step_marks_{year}_{paper}"
            paths = [
                path for path in paths
                if path.stem == file_prefix or path.stem.startswith(file_prefix + "_")
            ]
        for p in paths:
            _load_one(p, by_q)
        if question_id:
            _append_template_answer_only_alternatives(question_id, by_q)
    for qid in by_q:
        by_q[qid].sort(key=lambda s: (s["method_group"], s["index"]))
    return by_q


_SEP = re.compile(r"\s*(?:,|\bor\b|;|\band\b)\s*")
_METHOD_MARKERS = re.compile(r"sqrt|\u00b1|\+/-|/2a|b2-4ac|b\^2|\\pm|\u221a|\u221a|\u00b1")
_REAL_LITERAL = r"[+-]?(?:\d+/\d+|\\(?:d)?frac\{[+-]?\d+\}\{[+-]?\d+\}|\d+(?:\.\d+)?)"
_COORDINATE_PAIR = re.compile(
    r"(?:\\left\s*)?\(\s*(" + _REAL_LITERAL + r")\s*(?:;|,)\s*(" + _REAL_LITERAL + r")\s*(?:\\right\s*)?\)"
)
_POWER_CURVE = re.compile(
    r"^y\s*=\s*(?:\(\s*(\d+(?:/\d+|\.\d+)?)\s*\)|(\d+(?:/\d+|\.\d+)?))\s*\^\s*x$",
    re.IGNORECASE,
)


def _fraction_literal(value: str) -> Fraction:
    value = value.strip()
    if len(value) > 64:
        raise ValueError("coordinate literal is too long")
    latex_fraction = re.fullmatch(r"\\(?:d)?frac\{([+-]?\d+)\}\{([+-]?\d+)\}", value)
    if latex_fraction:
        return Fraction(int(latex_fraction.group(1)), int(latex_fraction.group(2)))
    return Fraction(value)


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


def _interval_answer_norm(s: str) -> str:
    """Normalize membership and degree notation only within an interval route."""
    return _norm(s).replace("\u2208", " in ").replace("\u00b0", "")


def _is_single_bounded_interval_form(form: str) -> bool:
    """Identify one bounded interval answer so extra claims cannot subset-match it."""
    normalized = _interval_answer_norm(form)
    number = r"-?(?:\d+(?:\.\d+)?|\.\d+)"
    unit = r"(?:\s*deg)?"
    interval = re.fullmatch(
        rf"x\s+in\s+[\[(]\s*{number}{unit}\s*(?:;|,\s+)\s*"
        rf"{number}{unit}\s*[\])]\s*{unit}",
        normalized,
    )
    inequality = re.fullmatch(
        rf"{number}{unit}\s*(?:<=|<)\s*x\s*(?:<=|<)\s*{number}{unit}",
        normalized,
    )
    return interval is not None or inequality is not None


def _point_on_power_curve(line: str, forms: list[str]) -> bool:
    """Match explicit numeric coordinate claims against an exponential curve.

    The first form declares `y=base^x`; optional `exclude=(x;y)` forms list
    points already credited elsewhere in the same rubric. This matcher reads
    typed coordinates only. It does not inspect or grade drawing strokes.
    """
    curve_form = next((form.strip() for form in forms if _POWER_CURVE.fullmatch(form.strip())), None)
    if curve_form is None:
        return False
    curve = _POWER_CURVE.fullmatch(curve_form)
    if curve is None:
        return False
    base_text = curve.group(1) or curve.group(2)
    try:
        base_exact = _fraction_literal(base_text)
        base = float(base_exact)
    except (ValueError, ZeroDivisionError, OverflowError):
        return False
    if not math.isfinite(base) or base <= 0 or math.isclose(base, 1.0):
        return False

    excluded: set[tuple[Fraction, Fraction]] = set()
    for form in forms:
        if not form.strip().lower().startswith("exclude="):
            continue
        match = _COORDINATE_PAIR.search(form)
        if match is None:
            return False
        try:
            excluded.add((_fraction_literal(match.group(1)), _fraction_literal(match.group(2))))
        except (ValueError, ZeroDivisionError):
            return False

    for match in _COORDINATE_PAIR.finditer(line):
        prefix = line[:match.start()].lower()
        local_prefix = re.split(r"[,;.!?\n]|\b(?:but|and)\b", prefix)[-1]
        suffix = line[match.end():].lower()
        if re.search(r"\b(?:not|never|wrong|incorrect|invalid|reject(?:ed)?|exclud(?:e|ed))\b", local_prefix):
            continue
        if re.match(r"\s*(?:(?:is|was|seems|looks)\s+)?(?:not|wrong|incorrect|invalid|excluded)\b", suffix):
            continue
        try:
            x_exact = _fraction_literal(match.group(1))
            y_exact = _fraction_literal(match.group(2))
            x, y = float(x_exact), float(y_exact)
            expected_y = math.exp(x * math.log(base))
        except (ValueError, ZeroDivisionError, OverflowError):
            continue
        if y <= 0 or any(x_exact == excluded_x for excluded_x, _ in excluded):
            continue

        if x_exact.denominator == 1 and abs(x_exact.numerator) <= 1000:
            if y_exact == base_exact ** x_exact.numerator:
                return True
            # Integer exponents produce an exact rational ordinate. Only
            # decimal text can earn approximate credit, bounded by its shown
            # precision below.
            if "." not in match.group(2):
                continue

        raw_y = match.group(2).strip()
        if "." in raw_y:
            decimal_places = len(raw_y.rsplit(".", 1)[1])
            half_unit = 0.5 * (10 ** -decimal_places)
            tolerance = min(half_unit, abs(expected_y) * 1e-2)
            rounded_match = math.isfinite(expected_y) and abs(y - expected_y) <= tolerance
        else:
            rounded_match = math.isfinite(expected_y) and math.isclose(y, expected_y, rel_tol=1e-12, abs_tol=0.0)
        if rounded_match:
            return True
    return False


def _tokens(s: str) -> list[str]:
    parts = _SEP.split(_norm(s))
    return sorted(re.sub(r"\s+", "", p) for p in parts if p.strip())


def _line_matches(line: str, forms: list[str], is_final: bool = False, mode: str = "exact") -> bool:
    if mode == "point_on_curve":
        return _point_on_power_curve(line, forms)
    if mode in {"keyword", "exact"}:
        normalized = _norm(line)
        if not any(normalized == _norm(f) for f in forms):
            if re.search(r"\b(?:not|never|incorrect|wrong|invalid|false|rejected|cannot)\b", normalized):
                return False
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
            if nf_compact:
                prefix = r"(?<![\d.])" if nf_compact[0].isdigit() else ""
                suffix = r"(?!\d|\.\d)" if nf_compact[-1].isdigit() else ""
                if re.search(prefix + re.escape(nf_compact) + suffix, nline_compact):
                    return True
        return False

    if (is_final and mode == "exact" and forms
            and all(_is_single_bounded_interval_form(form) for form in forms)):
        # Endpoint separators are also token separators. Require the whole
        # normalized interval answer so contradictory extra claims cannot
        # inherit marks through the general token-subset matcher below.
        learner_tokens = _tokens(_interval_answer_norm(line))
        return bool(learner_tokens) and any(
            learner_tokens == _tokens(_interval_answer_norm(form)) for form in forms
        )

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


def _numeric_assignments(line: str) -> dict[str, set[Fraction]] | None:
    """Recognize only explicit, complete scalar assignments, not proof text.

    Used to detect a contradictory final numerical claim without disallowing
    valid roots written on separate lines or inventing a new marking route.
    """
    parts = _SEP.split(_norm(line))
    claims: dict[str, set[Fraction]] = {}
    for part in parts:
        match = re.fullmatch(r"(?:([a-z][a-z_0-9]*)\s*=\s*)?([+-]?(?:\d+(?:\.\d+)?|\.\d+)(?:\s*/\s*[+-]?\d+)?)", part.strip())
        if not match:
            return None
        label, number = match.groups()
        try:
            claims.setdefault(label or "", set()).add(Fraction(re.sub(r"\s+", "", number)))
        except (ValueError, ZeroDivisionError):
            return None
    return claims or None


def _contradictory_final_steps(steps, learner_lines) -> set[int]:
    """Withhold scalar final-answer criteria contradicted by the last claim.

    Only apply to labels whose *entire* final criterion is a scalar assignment.
    Do not reinterpret qualitative, proof, interval or point-on-curve rubrics.
    A wrong extra root cannot inherit marks from earlier correct roots; valid
    separate roots and later corrections still earn the rubric's marks.
    """
    last = next((s for s in reversed(learner_lines) if str(s).strip()), "")
    claims = _numeric_assignments(last)
    if not claims:
        return set()
    allowed: dict[str, set[Fraction]] = {}
    by_step = {}
    for i, step in enumerate(steps):
        if not step.get("is_final") or step.get("match_mode", "exact") not in {"exact", "keyword"}:
            continue
        forms = [_numeric_assignments(form) for form in step.get("forms", [])]
        if not forms or any(form is None for form in forms):
            continue
        labels = set()
        for form in forms:
            for label, values in form.items():
                allowed.setdefault(label, set()).update(values)
                labels.add(label)
        by_step[i] = labels
    # Some variant rubrics explicitly allocate the first root as a nonfinal
    # criterion. Preserve that alternative legitimate root when both solutions
    # are stated together. Do not include arbitrary intermediate calculations.
    for step in steps:
        if step.get("is_final") or not re.fullmatch(r"(?:first|second|third) root", step.get("desc", "").strip(), re.I):
            continue
        forms = [_numeric_assignments(form) for form in step.get("forms", [])]
        if forms and all(form is not None for form in forms):
            for form in forms:
                for label, values in form.items():
                    if label in allowed:
                        allowed[label].update(values)
    # A clearly numerical final criterion can have an unlabelled alternative;
    # it is safe to compare bare final numbers only when the rubric itself
    # declares such a form, or all final criteria are scalar with one label.
    if "" in claims and "" not in allowed and len(allowed) == 1 and len(by_step) == sum(
            bool(step.get("is_final")) for step in steps):
        label = next(iter(allowed))
        claims[label] = claims.pop("")
    wrong = {label for label, values in claims.items()
             if label in allowed and not values <= allowed[label]}
    return {i for i, labels in by_step.items() if labels & wrong}


def _grade_group(steps, learner_lines):
    used: set[int] = set()
    results = []
    awarded = 0
    contradicted = _contradictory_final_steps(steps, learner_lines)
    for step_number, step in enumerate(steps):
        matched = False
        matched_line = None
        is_final = step.get("is_final", False)
        mode = step.get("match_mode", "exact")
        for i, line in enumerate(learner_lines):
            if step_number in contradicted:
                break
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
    steps_map = load_steps(csv_path, question_id=question_id if csv_path is None else None)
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

    # DBE November 2024 P2 memo, printed page 3: Q1.1 explicitly awards
    # full marks for the correct equation alone; Q1.3 allows a correct
    # prediction alone (calculator). This is not evidence of unseen working.
    submitted = [line.strip() for line in learner_lines if line.strip()]
    if csv_path is None and len(submitted) == 1 and question_id in {"2024_P2_Q1.1", "2024_P2_Q1.3"}:
        from decimal import Decimal
        from .statistical_work_evidence import coefficients
        line = submitted[0].replace("−", "-").replace(",", ".")
        if question_id == "2024_P2_Q1.1":
            answer_only_correct = coefficients(line) == (Decimal("39.46"), Decimal("-0.59"))
        else:
            answer_only_correct = bool(re.fullmatch(r"(?:y(?:_hat)?\s*=\s*|ŷ\s*=\s*)?22\.350*", line))
        if answer_only_correct:
            total = sum(s["marks"] for s in g_steps)
            for r in results:
                if not r["matched"]:
                    r["match_status"] = "MEMO_ANSWER_ONLY"
            return {"question_id": question_id, "total_marks": total, "awarded_marks": total,
                    "steps": results, "feedback": f"Full marks: {total}/{total} (official answer-only rule)",
                    "awarded_basis": "official_answer_only"}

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
