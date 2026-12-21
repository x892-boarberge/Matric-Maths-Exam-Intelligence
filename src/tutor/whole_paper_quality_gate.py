"""Whole-paper synthetic quality gate for the 2024/2025 NSC Mathematics P1 papers.

The gate separates source coverage from tested behavior. Missing content is
reported as CONTENT_BLOCKED; it is never counted as a pass. The historical
2025 P1 Q2 1,000-case gate remains the only full diagnosis/teaching fixture
set, so whole-paper smoke results are labelled separately from that baseline.
"""
from __future__ import annotations

import contextlib
import csv
import io
import json
import math
import re
import tempfile
from collections import Counter, defaultdict
from decimal import Decimal, InvalidOperation, ROUND_CEILING, ROUND_HALF_UP
from fractions import Fraction
from pathlib import Path
from typing import Any

from .learner_store import open_production_store
from .schema_migrations import create_fresh_database
from .math_grader import grade as grade_answer
from .question_loader import load_year_questions
from .step_grader import grade_steps, grade_steps_inline, load_steps
from .variant_pool_identity import (
    exact_pool_filename,
    validate_variant_identity,
    verified_pool_path,
)


ROOT = Path(__file__).resolve().parents[2]
MEMO_DIR = ROOT / "data" / "processed" / "memo_answers"
STEP_DIR = ROOT / "data" / "processed" / "memo_step_marks"
PLAYBOOK_DIR = ROOT / "data" / "processed" / "tutor" / "playbooks"
OBJECTIVE_DIR = ROOT / "data" / "processed" / "tutor" / "teaching_objectives"
POOL_DIR = ROOT / "data" / "processed" / "tutor" / "variant_pools"
DIAGNOSTIC_PATH = ROOT / "data" / "processed" / "diagnostics" / "diagnostic_errors_v9.csv"


def _question_parts(problem_id: str) -> tuple[str, str, str]:
    match = re.fullmatch(r"(\d{4})_(P\d)_Q(.+)", str(problem_id))
    if not match:
        return "", "", ""
    return match.group(1), match.group(2), match.group(3)


def _parent_question(qtail: str) -> str:
    return qtail.split(".", 1)[0]


def _read_json(path: Path) -> Any | None:
    try:
        return json.loads(path.read_text(encoding="utf-8-sig"))
    except (OSError, ValueError, UnicodeError):
        return None


def _year_objectives() -> dict[str, list[dict[str, Any]]]:
    by_question: dict[str, list[dict[str, Any]]] = defaultdict(list)
    for path in sorted(OBJECTIVE_DIR.glob("*.json")):
        data = _read_json(path)
        if not isinstance(data, dict):
            continue
        qid = str(data.get("question_id") or "").strip()
        if qid:
            by_question[qid].append(data)
    return by_question


def _dbe_rows() -> list[dict[str, str]]:
    if not DIAGNOSTIC_PATH.exists():
        return []
    with DIAGNOSTIC_PATH.open(encoding="utf-8-sig", newline="") as handle:
        return list(csv.DictReader(handle))


def _exact_dbe_findings(rows, year: int, paper: str, qtail: str) -> list[dict[str, str]]:
    question_number = _parent_question(qtail)
    findings = []
    for row in rows:
        if (row.get("year") == str(year) and row.get("paper") == paper
                and row.get("question_number") == question_number
                and row.get("source_section") == "errors"):
            ref = str(row.get("subquestion_ref") or "").strip()
            if not ref or ref == qtail or ref.endswith("." + qtail):
                findings.append({
                    "subquestion_ref": ref,
                    "error_class": str(row.get("error_class") or ""),
                    "source": str(row.get("source") or ""),
                    "text": str(row.get("error_text") or ""),
                })
    return findings


def _step_scheme_totals(steps: list[dict[str, Any]]) -> tuple[int, int]:
    if not steps:
        return 0, 0
    groups: dict[str, int] = defaultdict(int)
    for step in steps:
        groups[str(step.get("method_group") or "A")] += int(step.get("marks") or 0)
    return len(steps), max(groups.values(), default=0)


def _ocr_source(year: int, paper: str) -> tuple[Path, list[int]]:
    paper_num = paper[1:] if paper.startswith("P") else paper
    path = ROOT / "data" / "processed" / "ocr" / "text" / f"{year}_nov_p{paper_num}_exam_maths_ocr.txt"
    if not path.exists():
        return path, []
    text = path.read_text(encoding="utf-8", errors="replace")
    questions = sorted({int(value) for value in re.findall(
        r"^\s*QUESTION\s+(\d+)\b", text, flags=re.IGNORECASE | re.MULTILINE
    )})
    return path, questions


def _diagram_info(problem, playbook_entry: dict[str, Any] | None) -> dict[str, Any]:
    declared = None
    if playbook_entry:
        declared = playbook_entry.get("diagram_status") or playbook_entry.get("diagram")
    prompt_visual = bool(re.search(r"\b(draw|sketch|diagram|graph|axes)\b", problem.prompt or "", re.I))
    image_path = None
    try:
        from scripts.cli_tutor import _diagram_path_for
        image_path = _diagram_path_for(problem)
    except Exception:
        image_path = None
    image_result = "NO_IMAGE_PATH"
    if image_path:
        path = Path(image_path)
        if not path.is_absolute():
            path = ROOT / path
        if not path.exists():
            image_result = "MISSING_IMAGE"
        else:
            try:
                from PIL import Image
                with Image.open(path) as image:
                    image.verify()
                image_result = "IMAGE_DECODE_OK"
            except Exception as exc:
                image_result = f"IMAGE_INVALID:{type(exc).__name__}"
    if declared in ("not_required", "required", "partial"):
        status = str(declared)
    elif isinstance(declared, bool):
        status = "required" if declared else "not_required"
    else:
        status = "not_verified"
    return {
        "declared_status": status,
        "source_prompt_mentions_visual": prompt_visual,
        "cli_image_path": str(image_path) if image_path else None,
        "image_render_check": image_result,
        "visual_correspondence_independently_reviewed": False,
    }


def build_paper_inventory(year: int, paper: str = "P1") -> dict[str, Any]:
    """Inventory the exact loaded paper and its year-specific supporting data."""
    questions = load_year_questions(year, paper=paper)
    step_path = STEP_DIR / f"memo_step_marks_{year}_{paper}.csv"
    step_map = load_steps(step_path) if step_path.exists() else {}
    objective_index = _year_objectives()
    dbe_rows = _dbe_rows()
    ocr_path, ocr_questions = _ocr_source(year, paper)
    ocr_subquestion_refs: set[str] = set()
    if ocr_path.exists():
        ocr_text = ocr_path.read_text(encoding="utf-8", errors="replace")
        ocr_subquestion_refs = set(re.findall(
            r"^\s*(\d+(?:\.\d+)+)\b", ocr_text, flags=re.MULTILINE
        ))
    problems = []
    for problem in questions:
        qyear, qpaper, qtail = _question_parts(problem.problem_id)
        parent = _parent_question(qtail)
        playbook_path = PLAYBOOK_DIR / f"{qyear}_{qpaper}_Q{parent}.json"
        playbook = _read_json(playbook_path) if playbook_path.exists() else None
        entry = (playbook or {}).get("subquestions", {}).get(qtail) if isinstance(playbook, dict) else None
        step_rows = step_map.get(problem.problem_id, [])
        step_count, total_marks = _step_scheme_totals(step_rows)
        objectives = []
        for key, rows in objective_index.items():
            if key == problem.problem_id or key.startswith(problem.problem_id + "_"):
                objectives.extend(rows)
        objective_ids = sorted({str(item.get("objective_id") or "") for item in objectives if item.get("objective_id")})
        canonical_pool = POOL_DIR / exact_pool_filename(int(qyear), qpaper, qtail)
        verified_pool = verified_pool_path(POOL_DIR, problem)
        generic_pool = POOL_DIR / f"{qtail}_pool.json"
        legacy_exact_pool = POOL_DIR / f"{qyear}_{qtail}_pool.json"
        pool_path = verified_pool[0] if verified_pool else None
        pool_count = len(verified_pool[1]) if verified_pool else 0
        pool_status = "EXACT_PAPER_POOL" if pool_path else (
            "UNVERIFIED_POOL_EXISTS"
            if canonical_pool.exists() or legacy_exact_pool.exists() or generic_pool.exists()
            else "NO_POOL"
        )
        blockers = []
        if not problem.prompt or problem.prompt == "(question text not available)":
            blockers.append("question_prompt_missing")
        if not problem.expected_answer or problem.expected_answer.strip().lower() in {"nan", "none"}:
            blockers.append("official_answer_missing")
        if not step_count or not total_marks:
            blockers.append("year_specific_marking_scheme_missing")
        if entry is None:
            blockers.append("question_specific_playbook_missing")
        if playbook is not None and playbook.get("question_id") not in (None, f"{qyear}_{qpaper}_Q{parent}"):
            blockers.append("playbook_parent_identity_mismatch")
        if entry is not None and entry.get("skill_id") not in (None, problem.skill_id):
            blockers.append("playbook_skill_identity_mismatch")
        # A generic skill lesson is not counted as year/question-specific
        # teaching. Only a scoped objective or an explicit playbook teaching
        # payload is credited.
        objective_teaching_available = bool(objectives)
        teaching_available = objective_teaching_available or bool(entry and any(
            entry.get(key) for key in (
                "teaching", "teaching_response", "learner_message", "teaching_objective_ids",
                "demonstration", "fast_path", "presentation",
            )
        ))
        if not teaching_available:
            blockers.append("question_specific_teaching_missing")
        dbe = _exact_dbe_findings(dbe_rows, year, paper, qtail)
        problems.append({
            "question_id": problem.problem_id,
            "question_number": parent,
            "subquestion": qtail,
            "ocr_subquestion_reference_status": "OCR_REFERENCE_FOUND" if qtail in ocr_subquestion_refs else "NOT_VERIFIED",
            "skill_id": problem.skill_id,
            "prompt_loaded": bool(problem.prompt and problem.prompt != "(question text not available)"),
            "answer_available": bool(problem.expected_answer and problem.expected_answer.strip().lower() not in {"nan", "none"}),
            "expected_answer_source": f"memo_answers_{year}_{paper}.csv",
            "mark_scheme_file": step_path.name if step_path.exists() else None,
            "mark_scheme_steps": step_count,
            "mark_scheme_total_marks": total_marks,
            "playbook_file": playbook_path.name if playbook_path.exists() else None,
            "playbook_entry_available": entry is not None,
            "playbook_variant_available": bool(entry and entry.get("variant_question")),
            "playbook_demonstration_available": bool(entry and entry.get("demonstration")),
            "question_specific_teaching_available": teaching_available,
            "question_specific_teaching_objective_available": objective_teaching_available,
            "objective_ids": objective_ids,
            "exact_dbe_error_rows": len(dbe),
            "dbe_error_refs": [item["subquestion_ref"] for item in dbe],
            "skill_diagnosis_rules": None,
            "exact_year_variant_pool": pool_path.name if pool_path else None,
            "exact_year_variant_count": pool_count,
            "variant_pool_status": pool_status,
            "diagram": _diagram_info(problem, entry),
            "content_blockers": blockers,
            "content_status": "CONTENT_BLOCKED" if blockers else "CONTENT_AVAILABLE",
            "coverage_stages": {
                "question_load": "PASS" if problem.prompt and problem.prompt != "(question text not available)" else "CONTENT_BLOCKED",
                "marking_scheme": "PASS" if step_count and total_marks else "CONTENT_BLOCKED",
                "playbook": "PASS" if entry is not None else "CONTENT_BLOCKED",
                "teaching_objective": "PASS" if objective_teaching_available else "CONTENT_BLOCKED",
                # Inventory can establish that resources exist, but it cannot
                # prove diagnosis, delivery, probing, or retry behavior.
                "supported_diagnosis": "NOT_VERIFIED",
                "teaching_delivered": "NOT_VERIFIED" if teaching_available else "CONTENT_BLOCKED",
                "follow_up_probe_assessed": "NOT_VERIFIED" if teaching_available else "CONTENT_BLOCKED",
                "variant_retry": (
                    "NOT_VERIFIED" if pool_path else
                    "CONTENT_BLOCKED" if not generic_pool.exists() else "NOT_VERIFIED"
                ),
                "end_to_end": "NOT_VERIFIED",
            },
        })
    # Add current diagnosis-rule inventory without guessing that a skill rule
    # is a year-specific DBE diagnosis.
    try:
        from .diagnosis import RULES
        for row in problems:
            row["skill_diagnosis_rules"] = len(RULES.get(row["skill_id"], []))
    except Exception:
        pass
    top_level = sorted({int(row["question_number"]) for row in problems if row["question_number"].isdigit()})
    extracted_path = ROOT / "data" / "processed" / "extracted_text" / f"NSC_Mathematics_{year}_Nov_{paper}_exam.txt"
    return {
        "year": year,
        "paper": paper,
        "subquestion_count_loaded": len(problems),
        "top_level_questions_loaded": top_level,
        "ocr_question_headings": ocr_questions,
        "ocr_source": str(ocr_path.relative_to(ROOT)) if ocr_path.exists() else None,
        "ocr_question_heading_count": len(ocr_questions),
        "ocr_subquestion_reference_count": len(ocr_subquestion_refs),
        "loaded_subquestions_with_exact_ocr_reference": sum(row["ocr_subquestion_reference_status"] == "OCR_REFERENCE_FOUND" for row in problems),
        "loaded_subquestions_without_exact_ocr_reference": [row["question_id"] for row in problems if row["ocr_subquestion_reference_status"] != "OCR_REFERENCE_FOUND"],
        "legacy_extracted_text_exists": extracted_path.exists(),
        "legacy_extracted_text_bytes": extracted_path.stat().st_size if extracted_path.exists() else None,
        "complete_content_subquestions": sum(row["content_status"] == "CONTENT_AVAILABLE" for row in problems),
        "content_blocked_subquestions": sum(row["content_status"] == "CONTENT_BLOCKED" for row in problems),
        "question_specific_playbooks": sum(row["playbook_entry_available"] for row in problems),
        "missing_playbooks": [row["question_id"] for row in problems if not row["playbook_entry_available"]],
        "missing_question_specific_teaching": [row["question_id"] for row in problems if not row["question_specific_teaching_available"]],
        "missing_question_specific_teaching_objectives": [row["question_id"] for row in problems if not row["question_specific_teaching_objective_available"]],
        "question_specific_objectives": sum(bool(row["objective_ids"]) for row in problems),
        "exact_year_variant_pool_count": sum(row["exact_year_variant_pool"] is not None for row in problems),
        "exact_year_variant_nonempty_pool_count": sum(row["exact_year_variant_count"] > 0 for row in problems),
        "exact_year_variant_count": sum(row["exact_year_variant_count"] for row in problems),
        "subquestions": problems,
    }


def _parse_expr(value: str):
    """Parse repository-authored algebraic snippets for independent checks."""
    import sympy as sp
    from sympy.parsing.sympy_parser import (
        convert_xor, implicit_multiplication_application, parse_expr,
        standard_transformations,
    )
    local = {name: sp.Symbol(name, real=True) for name in ("x", "y", "n", "k")}
    transformations = standard_transformations + (convert_xor, implicit_multiplication_application)
    return parse_expr(str(value).replace("−", "-"), local_dict=local, transformations=transformations)


def _answer_roots(answer: str) -> list[float] | None:
    tokens = re.split(r"\s+or\s+", str(answer), flags=re.IGNORECASE)
    values = []
    try:
        import sympy as sp
        for token in tokens:
            value_text = re.sub(r"^[xy]\s*=\s*", "", token.strip(), flags=re.I)
            if not value_text:
                continue
            value = _parse_expr(value_text)
            values.append(float(sp.N(value)))
    except Exception:
        return None
    return values or None


def _numbers_in_answer(answer: str) -> list[float]:
    return [float(value.replace("−", "-")) for value in re.findall(r"(?<![A-Za-z])[-+]?\d+(?:\.\d+)?", str(answer))]


def _answer_value(answer: str) -> float | None:
    values = _numbers_in_answer(answer)
    return values[-1] if values else None


def _finance_answer_value(answer: str) -> Decimal | None:
    """Read the final currency amount without losing digits after an R prefix."""
    match = re.search(r"([+-]?\d[\d ,]*(?:\.\d+|,\d{2})?)\s*$", str(answer))
    if not match:
        return None
    token = re.sub(r"\s+", "", match.group(1))
    if "," in token and "." in token:
        token = token.replace(",", "")
    elif "," in token:
        integer_part, decimal_part = token.rsplit(",", 1)
        token = integer_part.replace(",", "") + ("." + decimal_part if len(decimal_part) == 2 else decimal_part)
    try:
        return Decimal(token)
    except InvalidOperation:
        return None


def _solve_expected_roots(problem_text: str, answer: str) -> dict[str, Any]:
    import sympy as sp
    x = sp.Symbol("x", real=True)
    text = re.sub(r"\(correct to[^)]*\)", "", problem_text, flags=re.I)
    expression = re.sub(r"^.*?:\s*", "", text, count=1)
    match = re.search(r"^(.+?)\s*=\s*(.+?)\s*\.?$", expression)
    if not match:
        return {"status": "NOT_VERIFIABLE", "reason": "equation_parse_failed"}
    polynomial = _parse_expr(match.group(1)) - _parse_expr(match.group(2))
    roots = [sp.N(root) for root in sp.solve(polynomial, x)]
    expected = _answer_roots(answer) or []
    if not expected and "x=" in answer.replace(" ", "").lower():
        return {"status": "NOT_VERIFIABLE", "reason": "expected_roots_parse_failed"}
    if "correct to two decimal" in problem_text.lower():
        roots = [round(float(root), 2) for root in roots]
        ok = len(roots) == len(expected) and all(abs(a-b) <= 0.0051 for a,b in zip(sorted(roots), sorted(expected)))
    else:
        roots = [float(root) for root in roots]
        ok = len(roots) == len(expected) and all(abs(a-b) <= 1e-9 for a,b in zip(sorted(roots), sorted(expected)))
    return {"status": "VALIDATED" if ok else "INVALID", "reason": "sympy_equation_roots", "computed": roots}


def _solve_expected_inequality(problem_text: str, answer: str) -> dict[str, Any]:
    import sympy as sp
    x = sp.Symbol("x", real=True)
    text = re.sub(r"^.*?:\s*", "", problem_text, count=1)
    match = re.search(r"^(.+?)\s*(<=|>=|<|>)\s*0\s*\.?$", text)
    if not match:
        return {"status": "NOT_VERIFIABLE", "reason": "inequality_parse_failed"}
    lhs, operator = _parse_expr(match.group(1)), match.group(2)
    relation = {"<": sp.Lt, "<=": sp.Le, ">": sp.Gt, ">=": sp.Ge}[operator](lhs, 0)
    solution = sp.solve_univariate_inequality(relation, x, relational=False)
    compact = re.sub(r"\s+", "", answer.lower()).replace("−", "-")
    roots = sorted([float(root) for root in sp.solve(lhs, x)])
    if len(roots) != 2:
        return {"status": "NOT_VERIFIABLE", "reason": "inequality_not_two_real_roots"}
    lo, hi = roots
    lo_text = str(int(lo)) if lo.is_integer() else str(lo)
    hi_text = str(int(hi)) if hi.is_integer() else str(hi)
    if operator == "<":
        expected_form = f"{lo_text}<x<{hi_text}"
    elif operator == ">":
        expected_form = f"x<{lo_text}orx>{hi_text}"
    else:
        return {"status": "NOT_VERIFIABLE", "reason": "inclusive_inequality_form_unhandled"}
    ok = expected_form in compact
    # Check that the constructed text form and the independently solved set agree.
    sample = (lo + hi) / 2 if operator == "<" else lo - 1
    expected_contains = bool(solution.contains(sample))
    return {"status": "VALIDATED" if ok and expected_contains else "INVALID", "reason": "sympy_quadratic_inequality", "computed": expected_form}


def _solve_simultaneous_variant(problem_text: str, answer: str) -> dict[str, Any]:
    import sympy as sp
    x, y = sp.symbols("x y", real=True)
    text = re.sub(r"^.*?:\s*", "", problem_text, count=1)
    equations = re.split(r"\s+and\s+", text, flags=re.I)
    if len(equations) != 2:
        return {"status": "NOT_VERIFIABLE", "reason": "simultaneous_equations_parse_failed"}
    try:
        parsed = []
        for equation in equations:
            lhs, rhs = equation.split("=", 1)
            parsed.append(sp.Eq(_parse_expr(lhs), _parse_expr(rhs)))
        roots = sp.solve(parsed, (x,y), dict=True)
        def parse_number(value):
            from fractions import Fraction
            return float(Fraction(value))

        expected = {
            (parse_number(pair[0]), parse_number(pair[1]))
            for pair in re.findall(r"\(\s*([-+]?\d+(?:\.\d+)?(?:/\d+)?)\s*[,;]\s*([-+]?\d+(?:\.\d+)?(?:/\d+)?)\s*\)", answer)
        }
        if not expected:
            expected = {
                (parse_number(pair[0]), parse_number(pair[1]))
                for pair in re.findall(
                    r"\bx\s*=\s*([-+]?\d+(?:\.\d+)?(?:/\d+)?)\s*,?\s*y\s*=\s*([-+]?\d+(?:\.\d+)?(?:/\d+)?)",
                    answer, re.I,
                )
            }
        computed = {
            (float(sp.N(root[x])), float(sp.N(root[y])))
            for root in roots if x in root and y in root
            and root[x].is_real and root[y].is_real
        }
        matches = (
            len(expected) == len(computed)
            and all(any(abs(ax-bx) < 1e-9 and abs(ay-by) < 1e-9 for bx, by in computed) for ax, ay in expected)
        )
        return {"status": "VALIDATED" if matches and bool(computed) else "INVALID", "reason": "sympy_simultaneous_system", "computed": sorted(computed)}
    except Exception as exc:
        return {"status": "NOT_VERIFIABLE", "reason": f"simultaneous_solver_error:{type(exc).__name__}"}


def _solve_exponential_quadratic(problem_text: str, answer: str) -> dict[str, Any]:
    match = re.search(r"(\d+)\s*\^\s*\(\s*2\s*x\s*\)", problem_text, re.I)
    if not match:
        return {"status": "NOT_VERIFIABLE", "reason": "exponential_substitution_parse_failed"}
    base = int(match.group(1))
    text = problem_text.replace("×", "*").replace("·", "*")
    # Accept explicit c(base^x) or c*base^x. A base^(x+d) term is
    # rewritten as base^d * base^x; a plain decimal point is not assumed.
    coefficient = None
    explicit = re.search(rf"-\s*(\d+)\s*(?:\*\s*)?\(?\s*{base}\s*\^\s*x\s*\)?", text)
    if explicit:
        coefficient = int(explicit.group(1))
    else:
        shifted = re.search(rf"-\s*{base}\s*\^\s*\(\s*x\s*\+\s*(\d+)\s*\)", text)
        if shifted:
            coefficient = base ** int(shifted.group(1))
    constant_match = re.search(r"([+-])\s*(\d+)\s*=\s*0", text)
    if coefficient is None or not constant_match:
        return {"status": "NOT_VERIFIABLE", "reason": "exponential_coefficients_unrecognized"}
    constant = int(constant_match.group(2)) * (1 if constant_match.group(1) == "+" else -1)
    discriminant = coefficient*coefficient - 4*constant
    if discriminant < 0 or int(math.isqrt(discriminant))**2 != discriminant:
        return {"status": "INVALID", "reason": "exponential_substitution_no_exact_roots"}
    root1 = (coefficient - math.isqrt(discriminant)) / 2
    root2 = (coefficient + math.isqrt(discriminant)) / 2
    positive_roots = [value for value in (root1, root2) if value > 0]
    exponents = []
    for value in positive_roots:
        exponent = 0
        current = int(value)
        while current > 1 and current % base == 0:
            current //= base
            exponent += 1
        if current != 1:
            return {"status": "NOT_VERIFIABLE", "reason": "positive_root_not_integer_power_of_base"}
        exponents.append(exponent)
    expected_roots = sorted(_answer_roots(answer) or [])
    ok = sorted(exponents) == expected_roots
    return {"status": "VALIDATED" if ok else "INVALID", "reason": "substitute_k_equals_base_to_x", "computed": sorted(exponents)}


def _letter_choices_for_gate(letter_count: int, excluded: list[str], initial_forbidden: list[str]) -> tuple[int, int]:
    return (
        letter_count - len(excluded) - len(initial_forbidden),
        letter_count - len(excluded) - 1,
    )


def _verify_variant_math(variant: dict[str, Any], subquestion: str) -> dict[str, Any]:
    """Verify pool parameters/answers independently with exact arithmetic."""
    try:
        import sympy as sp
    except Exception:
        return {"status": "NOT_VERIFIABLE", "reason": "sympy_not_available"}
    meta = variant.get("meta") or {}
    params = variant.get("parameters") or {}
    data = params if params else meta
    text = str(variant.get("variant_question") or variant.get("problem") or variant.get("question") or "")
    answer = str(variant.get("expected_answer") or variant.get("expected") or "")
    demo = str(variant.get("demonstration") or "\n".join(variant.get("steps") or []))
    try:
        if subquestion == "1.1.2" and all(key in data for key in ("quadratic_a", "quadratic_b", "quadratic_c", "discriminant", "root_positive_branch", "root_negative_branch")):
            a, b, c = (int(data[key]) for key in ("quadratic_a", "quadratic_b", "quadratic_c"))
            disc = b*b - 4*a*c
            roots = sorted([(-b+math.sqrt(disc))/(2*a), (-b-math.sqrt(disc))/(2*a)])
            declared = sorted([round(float(data["root_positive_branch"]),2), round(float(data["root_negative_branch"]),2)])
            shown = sorted(_answer_roots(answer) or [])
            compact_text = re.sub(r"\s+", "", text.lower())
            structure = f"{a}x^2+{c}" in compact_text and f"=-{b}x" in compact_text and "two decimal" in text.lower()
            valid = disc == int(data["discriminant"]) and all(abs(x-y)<0.00501 for x,y in zip(roots,declared)) and shown == declared and structure
            return {"status": "VALIDATED" if valid else "INVALID", "reason": "2025_quadratic_formula_and_rounding", "computed": declared}
        if subquestion == "1.1.3" and all(key in data for key in ("quadratic_a", "linear_coefficient", "positive_root_num", "positive_root_den")):
            a, b = int(data["quadratic_a"]), int(data["linear_coefficient"])
            root = sp.Rational(int(data["positive_root_num"]), int(data["positive_root_den"]))
            computed = f"x<0 or x>{root}"
            compact_text = re.sub(r"\s+", "", text.lower())
            compact_answer = re.sub(r"\s+", "", answer.lower())
            valid = a == 8 and root == sp.Rational(b,8) and f"8x^2>{b}x" in compact_text and compact_answer == re.sub(r"\s+", "", computed.lower())
            return {"status": "VALIDATED" if valid else "INVALID", "reason": "2025_quadratic_inequality_outside_roots", "computed": computed}
        if subquestion == "1.1.4" and all(key in data for key in ("quadratic_a", "quadratic_b", "quadratic_c", "positive_root_one", "positive_root_two", "exponent_one", "exponent_two")):
            a, b, c = (int(data[key]) for key in ("quadratic_a", "quadratic_b", "quadratic_c"))
            p, q = int(data["positive_root_one"]), int(data["positive_root_two"])
            e1, e2 = int(data["exponent_one"]), int(data["exponent_two"])
            polynomial_roots = sorted([(-b+math.sqrt(b*b-4*a*c))/(2*a),(-b-math.sqrt(b*b-4*a*c))/(2*a)])
            computed = sorted([e1,e2])
            shown = sorted(_answer_roots(answer) or [])
            compact_text = re.sub(r"\s+", "", text.lower())
            structure = "2*2^(2x)" in compact_text and f"-{b*-1}*2^x" in compact_text
            valid = a==2 and b==-2*(p+q) and c==2*p*q and p==2**e1 and q==2**e2 and polynomial_roots==sorted([p,q]) and shown==computed and structure
            return {"status": "VALIDATED" if valid else "INVALID", "reason": "2025_exponential_hidden_quadratic", "computed": computed}
        if subquestion == "1.1.5" and all(key in data for key in ("c", "positive_k", "negative_k", "answer_num", "answer_den")):
            c, m, negative = int(data["c"]), int(data["positive_k"]), int(data["negative_k"])
            answer_match = re.search(r"x\s*=\s*(\d+)\s*/\s*(\d+)", answer)
            answer_value = Fraction(int(answer_match.group(1)), int(answer_match.group(2))) if answer_match else None
            compact_text = re.sub(r"\s+", "", text.lower())
            valid = c==m*(m-1) and negative==-(m-1) and "sqrt(1/sqrt(x)" in compact_text and "=1/sqrt(x)" in compact_text and answer_value == Fraction(1,m*m)
            return {"status": "VALIDATED" if valid else "INVALID", "reason": "2025_nested_surd_substitution", "computed": f"x=1/{m*m}"}
        if subquestion == "1.2" and all(key in data for key in ("offset", "constant", "x1", "x2", "y1", "y2")):
            offset, constant = int(data["offset"]), int(data["constant"])
            pairs = [(int(data["x1"]),int(data["y1"])),(int(data["x2"]),int(data["y2"]))]
            equations_valid = all(x==y+offset and 5*x*y==x*x+constant for x,y in pairs)
            computed = f"(x={pairs[0][0]}, y={pairs[0][1]}) or (x={pairs[1][0]}, y={pairs[1][1]})"
            compact_answer = re.sub(r"\s+", "", answer.lower())
            compact_text = re.sub(r"\s+", "", text.lower())
            structure = f"x=y+{offset}" in compact_text and f"5xy=x^2+{constant}" in compact_text
            valid = equations_valid and structure and compact_answer == re.sub(r"\s+", "", computed.lower())
            return {"status": "VALIDATED" if valid else "INVALID", "reason": "2025_word_problem_equations_and_pairs", "computed": computed}
        if subquestion == "3.1" and all(key in data for key in ("linear_coefficient","constant","t1","t2","t3","t5")):
            b,c,t1,t2,t3,t5=(int(data[k]) for k in ("linear_coefficient","constant","t1","t2","t3","t5"))
            computed=-25+5*b+c
            formula_values=[-n*n+b*n+c for n in (1,2,3)]
            compact_text=re.sub(r"\s+","",text.lower())
            valid=tuple(formula_values)==(t1,t2,t3) and computed==t5 and str(t5) in re.sub(r"\s+","",answer) and "5 seconds" in text.lower()
            return {"status":"VALIDATED" if valid else "INVALID","reason":"2025_quadratic_sequence_extend_differences","computed":f"T_5={computed}"}
        if subquestion == "3.2" and all(key in data for key in ("linear_coefficient","constant","t1","t2","t3")):
            b,c,t1,t2,t3=(int(data[k]) for k in ("linear_coefficient","constant","t1","t2","t3"))
            formula=f"T_n=-n^2+{b}n{c:+d}"
            values=[-n*n+b*n+c for n in (1,2,3)]
            compact_answer=re.sub(r"\s+","",answer.lower())
            compact_text=re.sub(r"\s+","",text.lower())
            valid=values==[t1,t2,t3] and "show" in text.lower() and compact_answer==re.sub(r"\s+","",formula.lower()) and re.sub(r"\s+","",formula.lower()) in compact_text
            return {"status":"VALIDATED" if valid else "INVALID","reason":"2025_quadratic_general_term_from_three_values","computed":formula}
        if subquestion == "3.3" and all(key in data for key in ("linear_coefficient","constant","vertex_time","maximum_depth")):
            b,c,vertex,maximum=(int(data[k]) for k in ("linear_coefficient","constant","vertex_time","maximum_depth"))
            calculated_vertex=b//2
            calculated_max=-calculated_vertex**2+b*calculated_vertex+c
            computed=f"n={calculated_vertex}; maximum depth={calculated_max} m"
            compact_answer=re.sub(r"\s+","",answer.lower())
            valid=b%2==0 and vertex==calculated_vertex and maximum==calculated_max and "maximum depth" in text.lower() and compact_answer==re.sub(r"\s+","",computed.lower())
            return {"status":"VALIDATED" if valid else "INVALID","reason":"2025_quadratic_maximum_time_and_depth","computed":computed}
        if subquestion == "3.4" and all(key in data for key in ("linear_coefficient","constant","t3","second_time_for_t3")):
            b,c,t3,second=(int(data[k]) for k in ("linear_coefficient","constant","t3","second_time_for_t3"))
            first=-3*3+b*3+c
            second_depth=-second*second+b*second+c
            computed=f"n={second} seconds"
            compact_text=re.sub(r"\s+","",text.lower())
            compact_answer=re.sub(r"\s+","",answer.lower())
            valid=first==t3 and second_depth==t3 and second==b-3 and f"t3={t3}" in compact_text and "second time" in text.lower() and compact_answer==re.sub(r"\s+","",computed.lower())
            return {"status":"VALIDATED" if valid else "INVALID","reason":"2025_second_occurrence_of_quadratic_depth","computed":computed}
        if subquestion == "1.1.1" and all(key in data for key in ("root_zero", "root_nonzero")):
            zero, root = int(data["root_zero"]), int(data["root_nonzero"])
            compact_text = re.sub(r"\s+", "", text.lower())
            roots = sorted(_answer_roots(answer) or [])
            valid = zero == 0 and root != 0 and f"x(x-{root})=0" in compact_text and roots == [0.0, float(root)]
            return {"status": "VALIDATED" if valid else "INVALID", "reason": "zero_product_roots", "computed": [zero, root]}
        if subquestion == "1.1.2" and all(key in data for key in ("quadratic_a", "quadratic_b", "quadratic_c", "discriminant", "root_plus", "root_minus")):
            a, b, c = (int(data[key]) for key in ("quadratic_a", "quadratic_b", "quadratic_c"))
            disc = b*b - 4*a*c
            roots = [(-b + math.sqrt(disc))/(2*a), (-b - math.sqrt(disc))/(2*a)]
            declared = sorted([float(data["root_plus"]), float(data["root_minus"])])
            answer_roots = sorted(_answer_roots(answer) or [])
            compact_text = re.sub(r"\s+", "", text.lower())
            structure_ok = f"{a}x^2" in compact_text and f"={-b}x" in compact_text and "two decimal" in text.lower()
            valid = disc == int(data["discriminant"]) and all(abs(x-y) < 0.00501 for x,y in zip(sorted(roots), declared)) and answer_roots == declared and structure_ok
            return {"status": "VALIDATED" if valid else "INVALID", "reason": "quadratic_formula_rounding", "computed": declared}
        if subquestion == "1.1.3" and all(key in data for key in ("root_left", "root_right", "quadratic_a", "quadratic_b", "quadratic_c")):
            left, right = int(data["root_left"]), int(data["root_right"])
            a, b, c = (int(data[key]) for key in ("quadratic_a", "quadratic_b", "quadratic_c"))
            computed = f"x<{left} or x>{right}"
            compact_answer = re.sub(r"\s+", "", answer.lower())
            compact_text = re.sub(r"\s+", "", text.lower())
            roots_valid = a > 0 and left < right and a*left*left+b*left+c == 0 and a*right*right+b*right+c == 0
            valid = roots_valid and compact_answer == re.sub(r"\s+", "", computed) and ">0" in compact_text
            return {"status": "VALIDATED" if valid else "INVALID", "reason": "quadratic_inequality_outside_roots", "computed": computed}
        if subquestion == "1.1.5" and all(key in data for key in ("radicand_coefficient", "radicand_constant", "right_constant", "valid_root", "extraneous_root")):
            coefficient = int(data["radicand_coefficient"])
            constant = int(data["radicand_constant"])
            rhs = int(data["right_constant"])
            valid_root = int(data["valid_root"])
            extraneous = int(data["extraneous_root"])
            valid_radical = -coefficient*valid_root+constant == (valid_root+rhs)**2 and valid_root+rhs >= 0
            invalid_radical = -coefficient*extraneous+constant == (extraneous+rhs)**2 and extraneous+rhs < 0
            compact_text = re.sub(r"\s+", "", text.lower())
            answer_value = _answer_value(answer)
            valid = valid_radical and invalid_radical and f"sqrt(-{coefficient}x+{constant})" in compact_text and answer_value == valid_root
            return {"status": "VALIDATED" if valid else "INVALID", "reason": "surd_root_checked_in_original_equation", "computed": f"x={valid_root}"}
        if subquestion == "1.2" and all(key in data for key in ("linear_sum", "product", "x1", "x2", "y1", "y2")):
            total = int(data["linear_sum"])
            product = int(data["product"])
            pairs = [(int(data["x1"]), int(data["y1"])), (int(data["x2"]), int(data["y2"]))]
            valid_pairs = all(2*x+y == total and y*y+x*y == product for x,y in pairs)
            compact_text = re.sub(r"\s+", "", text.lower())
            compact_answer = re.sub(r"\s+", "", answer.lower())
            computed = f"(x={pairs[0][0]}, y={pairs[0][1]}) or (x={pairs[1][0]}, y={pairs[1][1]})"
            valid = valid_pairs and "simultaneously" in text.lower() and compact_answer == re.sub(r"\s+", "", computed.lower()) and f"2x+y={total}" in compact_text
            return {"status": "VALIDATED" if valid else "INVALID", "reason": "simultaneous_equations_both_coordinate_pairs", "computed": computed}
        if subquestion == "1.3" and "start_denominator" in data:
            start = int(data["start_denominator"])
            computed = f"n=km-1 with m={start} and integer k>=2"
            compact_answer = re.sub(r"\s+", "", answer.lower())
            compact_text = re.sub(r"\s+", "", text.lower())
            expected_factors = f"1+1/{start}"
            valid = start >= 2 and expected_factors in compact_text and "integer" in text.lower() and compact_answer == re.sub(r"\s+", "", computed.lower())
            return {"status": "VALIDATED" if valid else "INVALID", "reason": "telescoping_product_divisibility", "computed": computed}
        if subquestion == "1.1.1" and "(x" in text and "= 0" in text:
            return _solve_expected_roots(text, answer)
        if variant.get("source_year") == 2025 and variant.get("source_question_id") == "2025_P1_Q5" and all(key in data for key in ("vertex_x","vertex_y","drop_from_vertex","horizontal_distance","root_scale")):
            h,d,r,q=(int(data[key]) for key in ("vertex_x","horizontal_distance","drop_from_vertex","root_scale"))
            k=r*q*q
            dx,dy=h+d,k-r
            x=sp.Symbol("x",real=True)
            f=-sp.Rational(r,d*d)*(x-h)**2+k
            g=-sp.Rational(r*d,1)/(x-h)+k
            compact_text=re.sub(r"\s+","",text.lower())
            compact_answer=re.sub(r"\s+","",answer.lower())
            if subquestion=="5.1":
                excludes_pole=f"x!={h}" in compact_answer
                valid=("domain" in text.lower() and sp.denom(sp.together(g)).subs(x,h)==0 and excludes_pole)
                return {"status":"VALIDATED" if valid else "INVALID","reason":"2025_linked_hyperbola_domain","computed":f"x in R, x!={h}"}
            if subquestion=="5.2":
                valid=(f.subs(x,h)==k and sp.diff(f,x,2)<0 and re.search(rf"y\s*<=\s*{k}\b",answer) is not None)
                return {"status":"VALIDATED" if valid else "INVALID","reason":"2025_downward_parabola_range_includes_vertex","computed":f"y<={k}"}
            if subquestion=="5.3.1":
                diff=sp.factor(f-g)
                inside=sp.simplify(diff.subs(x,sp.Rational(2*h+d,2)))
                left=sp.simplify(diff.subs(x,h-d))
                right=sp.simplify(diff.subs(x,h+d+1))
                expected=f"{h}<x<={dx}"
                valid=(inside>0 and left<0 and right<0 and "g(x)<=f(x)" in compact_text and compact_answer==expected)
                return {"status":"VALIDATED" if valid else "INVALID","reason":"2025_hyperbola_below_parabola_interval","computed":expected}
            if subquestion=="5.3.2":
                left,right=h-d,h+d
                expected=f"x<{left}orx>{right}"
                valid=(f.subs(x,h)>dy and f.subs(x,left-1)<dy and f.subs(x,right+1)<dy
                       and f"f(x)<{dy}" in compact_text and compact_answer==expected)
                return {"status":"VALIDATED" if valid else "INVALID","reason":"2025_parabola_below_horizontal_line_intervals","computed":f"x<{left} or x>{right}"}
            if subquestion=="5.4":
                answer_expr=re.sub(r"^[^=]*=\s*","",answer,count=1)
                try: parsed=_parse_expr(answer_expr)
                except Exception: parsed=None
                equation_ok=parsed is not None and sp.simplify(parsed-f)==0
                point_ok=sp.simplify(f.subs(x,h)-k)==0 and sp.simplify(f.subs(x,dx)-dy)==0
                valid=("turningpoint" in compact_text and f"p=({h};{k})" in compact_text and "show" in compact_text and equation_ok and point_ok)
                return {"status":"VALIDATED" if valid else "INVALID","reason":"2025_parabola_from_vertex_and_intersection","computed":f"f(x)={sp.sstr(-sp.Rational(r,d*d))}*(x-{h})^2+{k}"}
            if subquestion=="5.5":
                mx=h-d*q
                tx=sp.Rational(h*q*q+d,q*q)
                distance=sp.simplify(tx-mx)
                answer_expr=re.sub(r"^[^=]*=\s*","",answer,count=1)
                compact_demo=re.sub(r"\s+","",demo.lower())
                try: answer_value=_parse_expr(answer_expr)
                except Exception: answer_value=None
                valid=(answer_value is not None and sp.simplify(answer_value-distance)==0
                       and sp.simplify(f.subs(x,mx))==0 and sp.simplify(g.subs(x,tx))==0
                       and f"m=({mx};0)" in compact_demo and f"t=({str(tx)};0)" in compact_demo)
                return {"status":"VALIDATED" if valid else "INVALID","reason":"2025_linked_function_x_intercept_distance","computed":f"MT={distance}"}
            if subquestion=="5.6":
                slope=sp.Rational(-2*r,d)
                tangent_intercept=sp.Rational(dy)-slope*dx
                answer_expr=re.sub(r"^y\s*=\s*","",answer,count=1,flags=re.I)
                try: tangent=_parse_expr(answer_expr)
                except Exception: tangent=None
                expected_line=slope*x+tangent_intercept
                valid=(tangent is not None and sp.simplify(tangent-expected_line)==0
                       and sp.simplify(sp.diff(f,x).subs(x,dx)-slope)==0
                       and sp.simplify(expected_line.subs(x,dx)-dy)==0
                       and "tangent" in text.lower() and "d=" in compact_text)
                return {"status":"VALIDATED" if valid else "INVALID","reason":"2025_parabola_tangent_at_shared_point","computed":f"y={slope}x+{tangent_intercept}"}
        if subquestion == "5.1" and "pole" in data:
            pole = int(data["pole"])
            computed = -pole
            compact_text = re.sub(r"\s+", "", text.lower())
            answer_value = _answer_value(answer)
            structure_ok = "domain" in compact_text and f"x={pole}" in compact_text and "p" in compact_text
            valid = structure_ok and answer_value is not None and math.isclose(answer_value, computed, abs_tol=1e-9)
            return {"status": "VALIDATED" if valid else "INVALID", "reason": "hyperbola_vertical_asymptote_parameter", "computed": f"p={computed}"}
        if subquestion == "5.2" and all(key in data for key in ("pole", "symmetry_intercept", "horizontal_asymptote")):
            pole = int(data["pole"])
            intercept = int(data["symmetry_intercept"])
            computed = pole + intercept
            declared = int(data["horizontal_asymptote"])
            compact_text = re.sub(r"\s+", "", text.lower())
            compact_answer = re.sub(r"\s+", "", answer.lower())
            valid = (
                computed == declared and f"g(x)=x{intercept:+d}".replace("+", "+") in compact_text
                and "horizontalasymptote" in compact_text and f"y={computed}" in compact_answer
            )
            return {"status": "VALIDATED" if valid else "INVALID", "reason": "hyperbola_center_on_diagonal_symmetry_line", "computed": f"y={computed}"}
        if subquestion == "5.3" and all(key in data for key in ("pole", "horizontal_asymptote", "y_intercept", "a")):
            pole, q, y0 = int(data["pole"]), int(data["horizontal_asymptote"]), int(data["y_intercept"])
            computed = (y0 - q) * (-pole)
            answer_value = _answer_value(answer)
            compact_text = re.sub(r"\s+", "", text.lower())
            valid = (
                computed == int(data["a"]) and f"x-{pole}" in compact_text
                and f"y-intercept(0;{y0})" in compact_text
                and answer_value is not None and math.isclose(answer_value, computed, abs_tol=1e-9)
            )
            return {"status": "VALIDATED" if valid else "INVALID", "reason": "hyperbola_y_intercept_parameter", "computed": f"a={computed}"}
        if subquestion == "5.4" and all(key in data for key in ("pole", "horizontal_asymptote", "a", "x_intercept_numerator", "x_intercept_denominator")):
            import sympy as sp
            pole, q, a = int(data["pole"]), int(data["horizontal_asymptote"]), int(data["a"])
            root = sp.Rational(int(data["x_intercept_numerator"]), int(data["x_intercept_denominator"]))
            calculated_root = sp.Rational(pole) - sp.Rational(a, q)
            x = (root + pole) / 2
            value_between = sp.Rational(a, 1) / (x - pole) + q
            left_value = sp.Rational(a, 1) / (root - 1 - pole) + q
            right_value = sp.Rational(a, 1) / (pole + 1 - pole) + q
            expected = f"{root}<=x<{pole}"
            compact_answer = re.sub(r"\s+", "", answer.lower()).replace("x\\in", "")
            compact_text = re.sub(r"\s+", "", text.lower())
            valid = (
                calculated_root == root and value_between >= 0 and left_value < 0 and right_value < 0
                and "f(x)>=0" in compact_text and compact_answer == expected
            )
            return {"status": "VALIDATED" if valid else "INVALID", "reason": "hyperbola_nonnegative_interval_excludes_pole", "computed": expected}
        if subquestion == "5.5" and all(key in data for key in ("pole", "horizontal_asymptote", "a")):
            pole, q, a = int(data["pole"]), int(data["horizontal_asymptote"]), int(data["a"])
            compact_text = re.sub(r"\s+", "", text.lower())
            compact_answer = re.sub(r"\s+", "", answer.lower())
            expected = f"reflectaboutx={pole}"
            valid = (
                a < 0 and "domain" in compact_text and "range" in compact_text
                and "h'(x)<0" in compact_text and expected in compact_answer
            )
            return {"status": "VALIDATED" if valid else "INVALID", "reason": "hyperbola_reflection_preserves_asymptotes_and_reverses_direction", "computed": f"Reflect about x={pole}"}
        if variant.get("source_year") == 2025 and variant.get("source_question_id") == "2025_P1_Q6":
            if subquestion == "6.1" and "slope_m" in data:
                slope=int(data["slope_m"])
                compact_answer=re.sub(r"\s+","",answer.lower())
                compact_text=re.sub(r"\s+","",text.lower())
                correct_point=bool(re.search(r"\(\s*-\s*p\s*[;,]\s*0\s*\)",answer,re.I))
                valid=(slope!=0 and "x-intercept" in text.lower() and "x=-p" in compact_text and correct_point)
                return {"status":"VALIDATED" if valid else "INVALID","reason":"2025_symbolic_line_intercept_from_asymptote","computed":"(-p;0)"}
            if subquestion == "6.2" and "second_intersection_x" in data:
                second=int(data["second_intersection_x"])
                p=1-second; c=p; q=1+p; a=-p
                x=sp.Symbol("x",real=True)
                f=sp.Rational(a,1)/(x+p)+q
                g=x+c
                conditions=(c==p and q==1+c and a==-p and sp.simplify(g.subs(x,-p))==0
                            and sp.simplify(g.subs(x,1)-q)==0 and sp.simplify(f.subs(x,0)-g.subs(x,0))==0
                            and sp.simplify(f.subs(x,second)-g.subs(x,second))==0)
                expected=f"a={a};q={q};f(x)={a}/(x{p:+d}){q:+d}"
                compact_answer=re.sub(r"\s+","",answer.lower())
                compact_expected=re.sub(r"\s+","",expected.lower())
                structure=("x=0" in text.replace(" ","") and f"x={second}" in text.replace(" ","")
                           and "g(x)=x+c" in text.replace(" ","") and "f(x)=a/(x+p)+q" in text.replace(" ",""))
                valid=bool(conditions) and structure and compact_answer==compact_expected
                return {"status":"VALIDATED" if valid else "INVALID","reason":"2025_linked_line_hyperbola_parameters","computed":expected}
            if subquestion == "6.3" and "translation_amount" in data:
                p,q,a,move=(int(data[key]) for key in ("p","q","a","translation_amount"))
                down=bool(re.search(rf"translate\s+g\s+down\s+{move}\s+units?",answer,re.I))
                right=bool(re.search(rf"translate\s+g\s+right\s+{move}\s+units?",answer,re.I))
                axis_intercept=p+q
                valid=(a>0 and q<0 and move==-q and down and "axis of symmetry" in text.lower()
                       and "two points" in text.lower() and axis_intercept==-2*move-1)
                unit="unit" if move==1 else "units"
                return {"status":"VALIDATED" if valid else "INVALID","reason":"2025_hyperbola_slope_one_axis_translation","computed":f"Translate g down {move} {unit}"}
        if variant.get("source_year") == 2025 and variant.get("source_question_id") == "2025_P1_Q7":
            if subquestion=="7.2" and all(key in data for key in ("deposit_amount","annual_rate_bps","deposit_count")):
                amount=int(data["deposit_amount"])
                annual=Decimal(int(data["annual_rate_bps"])) / Decimal(10000)
                i=annual/Decimal(4)
                periods=int(data["deposit_count"])
                computed=(Decimal(amount)*sum((Decimal(1)+i)**power for power in range(1,periods+1))).quantize(Decimal("0.01"),rounding=ROUND_HALF_UP)
                declared=_finance_answer_value(answer)
                text_ok=(f"{periods} deposits" in text.lower() and "compounded quarterly" in text.lower()
                         and "1 january 2026" in text.lower())
                demo_ok=("(1+" in demo.replace(" ","") and "last deposit earns one more quarter" in demo.lower())
                valid=(periods==24 and i>0 and declared is not None and abs(declared-computed)<=Decimal("0.005") and text_ok and demo_ok)
                return {"status":"VALIDATED" if valid else "INVALID","reason":"2025_quarterly_annuity_due_with_final_quarter","computed":f"F=R{computed}"}
            if subquestion in {"7.3.1","7.3.2"} and all(key in data for key in ("principal","annual_rate_bps","payment","missed_months")):
                principal=Decimal(int(data["principal"]))
                payment=Decimal(int(data["payment"]))
                missed=int(data["missed_months"])
                i=Decimal(int(data["annual_rate_bps"])) / Decimal(10000) / Decimal(12)
                balance=principal*(Decimal(1)+i)**missed
                balance_for_n=balance.quantize(Decimal("0.01"),rounding=ROUND_HALF_UP)
                ratio=Decimal(1)-balance_for_n*i/payment
                if not (Decimal(0)<ratio<Decimal(1)):
                    return {"status":"INVALID","reason":"loan_payment_not_amortizing"}
                n_cont=-math.log(float(ratio))/math.log(float(Decimal(1)+i))
                payments=math.ceil(n_cont)
                declared=_answer_value(answer)
                if subquestion=="7.3.1":
                    total_months=missed+payments
                    text_ok=("missed" in text.lower() and "monthly" in text.lower() and "months" in text.lower())
                    valid=(declared is not None and int(round(declared))==total_months and text_ok
                           and "present value" in demo.lower() and "log" in demo.lower())
                    return {"status":"VALIDATED" if valid else "INVALID","reason":"2025_loan_time_with_initial_missed_months","computed":f"{total_months} months"}
                prior=int(data.get("full_payments_before_final",payments-1))
                balance_before=balance*(Decimal(1)+i)**prior-payment*(((Decimal(1)+i)**prior-1)/i)
                final=(balance_before*(Decimal(1)+i)).quantize(Decimal("0.01"),rounding=ROUND_HALF_UP)
                declared=_finance_answer_value(answer)
                valid=(declared is not None and abs(declared-final)<=Decimal("0.005")
                       and prior==payments-1 and "final payment" in text.lower()
                       and "(1+" in demo.replace(" ","") and ("balance" in demo.lower() or re.search(r"\bb\s*=",demo,re.I)))
                return {"status":"VALIDATED" if valid else "INVALID","reason":"2025_loan_final_payment_after_one_month_interest","computed":f"R{final}"}
        if variant.get("source_year") == 2025 and variant.get("source_question_id") == "2025_P1_Q8":
            if subquestion=="8.1" and "slope_m" in data and "constant_c" in data:
                slope=int(data["slope_m"])
                compact_text=re.sub(r"\s+","",text.lower())
                computed=f"f'(x)={slope}"
                valid=("first principles" in text.lower() and f"f(x)={slope}x{int(data['constant_c']):+d}" in compact_text
                       and _answer_value(answer)==slope and "lim" in demo.lower() and "/h" in demo.lower())
                return {"status":"VALIDATED" if valid else "INVALID","reason":"2025_first_principles_linear_derivative","computed":computed}
            if subquestion=="8.2.2" and all(key in data for key in ("coefficient_a","constant_b","numerator_power","denominator_power")):
                import sympy as sp
                a,b,n,m=(int(data[key]) for key in ("coefficient_a","constant_b","numerator_power","denominator_power"))
                x=sp.Symbol("x",real=True)
                original=(a*x**n+b)/x**m
                expected=sp.diff(original,x)
                answer_expr=re.sub(r"^[^=]*=\s*","",answer,count=1)
                try: parsed=_parse_expr(answer_expr)
                except Exception: parsed=None
                valid=(parsed is not None and sp.simplify(parsed-expected)==0
                       and f"x^{n}" in text.replace(" ","") and f"x^{m}" in text.replace(" ","")
                       and "differentiate" in text.lower() and "x^-" in demo.lower())
                first_power=n-m-1
                first_coefficient=a*(n-m)
                first_term=str(first_coefficient) if first_power==0 else (f"{first_coefficient}x" if first_power==1 else f"{first_coefficient}x^{first_power}")
                computed=f"dy/dx={first_term}-{b*m}x^{-m-1}"
                return {"status":"VALIDATED" if valid else "INVALID","reason":"2025_rational_expression_rewritten_as_powers","computed":computed}
        if variant.get("source_year") == 2025 and variant.get("source_question_id") == "2025_P1_Q9" and all(key in data for key in ("shift_h","scale_d","coefficient_b","coefficient_c","constant_e")):
            h,d=int(data["shift_h"]),int(data["scale_d"])
            b,c,e=(int(data[key]) for key in ("coefficient_b","coefficient_c","constant_e"))
            x=sp.Symbol("x",real=True)
            function=x**3+b*x**2+c*x+e
            answer_compact=re.sub(r"\s+","",answer.lower())
            text_compact=re.sub(r"\s+","",text.lower())
            if subquestion=="9.1":
                min_x=h+5*d; min_y=-36*d**3
                coords=re.search(r"\(\s*([+-]?\d+)\s*[;,]\s*([+-]?\d+)\s*\)",answer)
                stationary=sp.solve(sp.diff(function,x),x)
                valid=(min_x in stationary and sp.simplify(function.subs(x,min_x))==min_y and coords is not None
                       and (int(coords.group(1)),int(coords.group(2)))==(min_x,min_y)
                       and "minimum" in text.lower() and "turning" in text.lower())
                return {"status":"VALIDATED" if valid else "INVALID","reason":"2025_cubic_minimum_stationary_point","computed":f"E({min_x};{min_y})"}
            if subquestion=="9.2":
                threshold=sp.Rational(3*h+8*d,3)
                f2=sp.diff(function,x,2)
                valid=(f2.subs(x,threshold-1)<0 and f2.subs(x,threshold+1)>0
                       and "concave down" in text.lower() and answer_compact==f"x<{threshold}")
                return {"status":"VALIDATED" if valid else "INVALID","reason":"2025_cubic_concavity_threshold","computed":f"x<{threshold}"}
            if subquestion=="9.3":
                r1,r2,r3=h-d,h+2*d,h+7*d
                inflection=sp.Rational(3*h+8*d,3)
                mid1=sp.Rational(r1+r2,2); mid2=sp.Rational(inflection+r3,2)
                prod1=sp.simplify(function.subs(x,mid1)*sp.diff(function,x,2).subs(x,mid1))
                prod2=sp.simplify(function.subs(x,mid2)*sp.diff(function,x,2).subs(x,mid2))
                expected=f"{r1}<x<{r2}or{inflection}<x<{r3}"
                valid=(prod1<0 and prod2<0 and "use the graph" in text.lower() and answer_compact==expected)
                return {"status":"VALIDATED" if valid else "INVALID","reason":"2025_cubic_product_sign_intervals","computed":expected}
            if subquestion=="9.4":
                slope=int(data["line_slope"])
                tangent_points=sp.solve(sp.Eq(sp.diff(function,x),slope),x)
                t_values=sorted(sp.simplify(function.subs(x,point)-slope*point) for point in tangent_points)
                low,high=t_values
                expected=f"{low}<t<{high}"
                valid=(len(tangent_points)==2 and low<high and "three distinct points" in text.lower()
                       and answer_compact==expected)
                return {"status":"VALIDATED" if valid else "INVALID","reason":"2025_cubic_line_three_intersections","computed":expected}
        if variant.get("source_year") == 2025 and variant.get("source_question_id") == "2025_P1_Q10" and "perimeter" in data:
            perimeter=int(data["perimeter"])
            x=sp.Symbol("x",real=True)
            volume=sp.Rational(perimeter,8)*x**2/sp.pi-x**3/(4*sp.pi)
            if subquestion=="10.1":
                answer_expr=re.sub(r"^[^=]*=\s*","",answer,count=1)
                try: parsed=_parse_expr(answer_expr)
                except Exception: parsed=None
                valid=(perimeter>0 and parsed is not None and sp.simplify(parsed-volume)==0
                       and "perimeter" in text.lower() and "circumference" in text.lower()
                       and "2x+2h" in demo.replace(" ",""))
                return {"status":"VALIDATED" if valid else "INVALID","reason":"2025_open_cylinder_volume_from_perimeter","computed":f"V={perimeter}x^2/(8*pi)-x^3/(4*pi)"}
            if subquestion=="10.2":
                optimum=sp.Rational(perimeter,3)
                answer_expr=re.sub(r"^[^=]*=\s*","",answer,count=1)
                try: parsed=_parse_expr(answer_expr)
                except Exception: parsed=None
                derivative=sp.diff(volume,x)
                valid=(parsed is not None and sp.simplify(parsed-optimum)==0
                       and sp.simplify(derivative.subs(x,optimum))==0
                       and sp.simplify(sp.diff(volume,x,2).subs(x,optimum))<0
                       and sp.Rational(perimeter,4)<optimum<sp.Rational(perimeter,2)
                       and "maximises" in text.lower())
                return {"status":"VALIDATED" if valid else "INVALID","reason":"2025_open_cylinder_in_domain_maximum","computed":f"x={optimum}"}
        if variant.get("source_year") == 2025 and variant.get("source_question_id") == "2025_P1_Q11":
            if subquestion in {"11.1.1","11.1.2"} and all(key in data for key in ("population_scale_k","juice_scale_j")):
                k,j=int(data["population_scale_k"]),int(data["juice_scale_j"])
                male_total,male_juice,total,juice_total=3*k,3*j,7*k,7*j
                female_energy=4*(k-j)
                if subquestion=="11.1.1":
                    declared=_answer_value(answer)
                    valid=(0<j<k and male_juice<male_total and juice_total==int(data["juice_total"])
                           and declared is not None and int(declared)==juice_total
                           and re.search(rf"male:\s*juice\s*=?\s*{male_juice}\b",text,re.I)
                           and re.search(rf"male:\s*.*?total\s*=?\s*{male_total}\b",text,re.I)
                           and "independent" in text.lower())
                    return {"status":"VALIDATED" if valid else "INVALID","reason":"2025_independence_two_way_table","computed":f"e={juice_total}"}
                probability=sp.Rational(female_energy,total)
                answer_expr=re.sub(r"^[^=]*=\s*","",answer,count=1)
                try: parsed=_parse_expr(answer_expr)
                except Exception: parsed=None
                valid=(0<j<k and female_energy==int(data["female_energy"]) and parsed is not None
                       and sp.simplify(parsed-probability)==0 and "female" in text.lower() and "energy" in text.lower())
                return {"status":"VALIDATED" if valid else "INVALID","reason":"2025_joint_probability_from_two_way_table","computed":str(probability)}
            if subquestion=="11.2" and all(key in data for key in ("rain_num","rain_den","coffee_multiplier","nonrain_num","nonrain_den","total_people")):
                rain=sp.Rational(int(data["rain_num"]),int(data["rain_den"]))
                multiplier=int(data["coffee_multiplier"])
                nonrain=sp.Rational(int(data["nonrain_num"]),int(data["nonrain_den"]))
                overall=sp.simplify(rain*multiplier*nonrain+(1-rain)*nonrain)
                people=int(data["total_people"])
                cups=sp.simplify(people*nonrain)
                declared=_answer_value(answer)
                valid=(0<rain<1 and multiplier>=2 and overall==sp.Rational(int(data["overall_num"]),int(data["overall_den"]))
                       and cups==int(data["coffee_cups"]) and declared is not None and int(declared)==cups
                       and "rain" in text.lower() and "coffee" in text.lower())
                return {"status":"VALIDATED" if valid else "INVALID","reason":"2025_total_probability_and_nonrain_count","computed":f"{cups} cups"}
            if subquestion=="11.3.1" and "runner_count" in data:
                n=int(data["runner_count"])
                ways=math.factorial(n-1)
                declared=re.search(r"(?:ways\s*=\s*)?(\d+)",answer,re.I)
                valid=(n>=3 and "immediately after" in text.lower() and declared is not None and int(declared.group(1))==ways)
                return {"status":"VALIDATED" if valid else "INVALID","reason":"2025_fixed_order_adjacent_permutation_block","computed":str(ways)}
            if subquestion=="11.3.2" and "runner_count" in data:
                n=int(data["runner_count"])
                pairs=sp.Rational((n-3)*(n-2),2)
                probability=sp.Rational(int(pairs)*math.factorial(n-2),math.factorial(n))
                answer_expr=re.sub(r"^[^=]*=\s*","",answer,count=1)
                try: parsed=_parse_expr(answer_expr)
                except Exception: parsed=None
                valid=(n>=5 and parsed is not None and sp.simplify(parsed-probability)==0
                       and "at least two" in text.lower() and "before bongi" in text.lower())
                return {"status":"VALIDATED" if valid else "INVALID","reason":"2025_race_order_gap_probability","computed":str(probability)}
        if subquestion == "6.1" and all(key in data for key in ("root_a", "constant_c")):
            root, c = int(data["root_a"]), int(data["constant_c"])
            vertex = (2, c + 4)
            coords = re.search(r"\(\s*([+-]?\d+)\s*[;,]\s*([+-]?\d+)\s*\)", answer)
            valid = bool(coords) and (int(coords.group(1)), int(coords.group(2))) == vertex and "turning point" in text.lower()
            return {"status": "VALIDATED" if valid else "INVALID", "reason": "parabola_vertex_from_coefficients", "computed": f"B=({vertex[0]};{vertex[1]})"}
        if subquestion == "6.2" and all(key in data for key in ("root_a", "constant_c", "line_slope", "line_intercept")):
            root, c = int(data["root_a"]), int(data["constant_c"])
            slope, intercept = int(data["line_slope"]), int(data["line_intercept"])
            x = sp.Symbol("x", real=True)
            f = -x**2 + 4*x + c
            line = slope*x + intercept
            match = re.search(r"y\s*=\s*([-+]?\d+)\s*x\s*([+-]\s*\d+)?", answer, re.I)
            parsed_slope = int(match.group(1)) if match else None
            parsed_intercept = int(match.group(2).replace(" ", "")) if match and match.group(2) else 0
            valid = (
                sp.simplify(f.subs(x, root)) == 0 and sp.simplify(f.subs(x, 3) - line.subs(x, 3)) == 0
                and sp.simplify(line.subs(x, root)) == 0 and parsed_slope == slope and parsed_intercept == intercept
            )
            return {"status": "VALIDATED" if valid else "INVALID", "reason": "parabola_secant_through_shared_intersections", "computed": f"A=({root};0); y={slope}x{intercept:+d}"}
        if subquestion == "6.3" and all(key in data for key in ("root_a", "max_length_numerator", "max_length_denominator")):
            root = int(data["root_a"])
            maximum = sp.Rational((3 - root) ** 2, 4)
            declared = sp.Rational(int(data["max_length_numerator"]), int(data["max_length_denominator"]))
            answer_expression = re.sub(r"^[^=]*=\s*", "", answer, count=1)
            try:
                answer_value = _parse_expr(answer_expression)
                answer_matches = sp.simplify(answer_value - maximum) == 0
            except Exception:
                answer_matches = False
            expected_x = sp.Rational(root + 3, 2)
            compact_text = re.sub(r"\s+", "", text.lower())
            valid = (
                maximum == declared and answer_matches
                and "verticaldistance" in compact_text and "f>g" in compact_text
                and sp.simplify(-((sp.Symbol("x") - expected_x) ** 2) + maximum - (-sp.Symbol("x")**2 + (root + 3)*sp.Symbol("x") - 3*root)) == 0
            )
            return {"status": "VALIDATED" if valid else "INVALID", "reason": "vertical_distance_maximum_between_intersections", "computed": f"EH_max={maximum}"}
        if subquestion == "6.4" and all(key in data for key in ("root_a", "tangent_m_numerator", "tangent_m_denominator")):
            root = int(data["root_a"])
            m_expected = sp.Rational((root - 3) ** 2, 4 * (root - 1))
            declared = sp.Rational(int(data["tangent_m_numerator"]), int(data["tangent_m_denominator"]))
            answer_expression = re.sub(r"^[^=]*=\s*", "", answer, count=1)
            try:
                answer_value = _parse_expr(answer_expression)
                answer_ok = sp.simplify(answer_value - m_expected) == 0
            except Exception:
                answer_ok = False
            b = root + 3 - 2*m_expected
            c_term = -3*root + 4*m_expected - m_expected**2
            discriminant = sp.simplify(b**2 + 4*c_term)
            valid = declared == m_expected and discriminant == 0 and answer_ok and "tangent" in text.lower()
            return {"status": "VALIDATED" if valid else "INVALID", "reason": "translated_parabola_line_tangency_discriminant", "computed": f"m={m_expected}"}
        if subquestion == "4.1" and all(key in data for key in ("base_numerator", "base_denominator", "vertical_shift", "point_x", "point_y_numerator", "point_y_denominator")):
            base = sp.Rational(int(data["base_numerator"]), int(data["base_denominator"]))
            shift = int(data["vertical_shift"])
            point_x = int(data["point_x"])
            point_y = sp.Rational(int(data["point_y_numerator"]), int(data["point_y_denominator"]))
            computed_point = base**point_x + shift
            answer_expression = re.sub(r"^[^=]*=\s*", "", answer, count=1)
            try:
                parsed = _parse_expr(answer_expression)
                answer_ok = sp.simplify(parsed - base) == 0
            except Exception:
                answer_ok = False
            compact = re.sub(r"\s+", "", text.lower())
            point_token = f"b({point_x};{point_y})".replace(" ", "")
            structure_ok = "a>0" in compact and point_token in compact and "calculate" in compact
            valid = structure_ok and computed_point == point_y and base > 0 and answer_ok
            return {"status": "VALIDATED" if valid else "INVALID", "reason": "positive_exponential_base_from_point", "computed": f"a={base}"}
        if subquestion == "4.2" and all(key in data for key in ("base_numerator", "base_denominator", "vertical_shift")):
            base = sp.Rational(int(data["base_numerator"]), int(data["base_denominator"]))
            shift = int(data["vertical_shift"])
            compact_answer = re.sub(r"\s+", "", answer.lower())
            compact_text = re.sub(r"\s+", "", text.lower())
            expected_range = f"y>{shift}"
            valid = base > 0 and base != 1 and "range" in compact_text and expected_range in compact_answer
            return {"status": "VALIDATED" if valid else "INVALID", "reason": "shifted_exponential_range", "computed": expected_range}
        if subquestion == "4.3" and all(key in data for key in ("base_numerator", "base_denominator", "vertical_shift", "expected_direction", "y_intercept")):
            base = sp.Rational(int(data["base_numerator"]), int(data["base_denominator"]))
            shift, intercept = int(data["vertical_shift"]), int(data["y_intercept"])
            direction = "decreasing" if 0 < base < 1 else "increasing" if base > 1 else "invalid"
            expected = f"{direction}; asymptote y={shift}; y-intercept (0;{intercept})"
            structure_ok = "sketch" in text.lower() and "asymptote" in text.lower()
            compact_answer = re.sub(r"\s+", "", answer.lower()).replace("y-intercept(0;", "y-intercept(0;")
            canonical = re.sub(r"\s+", "", expected.lower())
            valid = structure_ok and direction != "invalid" and compact_answer == canonical and intercept == 1 + shift
            return {"status": "VALIDATED" if valid else "INVALID", "reason": "exponential_graph_features_from_base", "computed": expected}
        if subquestion == "4.4" and all(key in data for key in ("base_numerator", "base_denominator", "vertical_shift", "target_x", "target_y_numerator", "target_y_denominator")):
            base = sp.Rational(int(data["base_numerator"]), int(data["base_denominator"]))
            shift, target_x = int(data["vertical_shift"]), int(data["target_x"])
            target_y = sp.Rational(int(data["target_y_numerator"]), int(data["target_y_denominator"]))
            computed_y = base**target_x + shift
            coords = re.search(r"\(\s*([+-]?\d+(?:\s*/\s*\d+)?)\s*[;,]\s*([+-]?\d+)\s*\)", answer)
            coordinate_ok = False
            if coords:
                try:
                    coordinate_ok = (
                        sp.Rational(coords.group(1).replace(" ", "")) == target_y
                        and int(coords.group(2)) == target_x
                    )
                except (ValueError, TypeError):
                    coordinate_ok = False
            compact_text = re.sub(r"\s+", "", text.lower())
            target_token = f"y={target_y}"
            valid = (
                computed_y == target_y and "reflect" in compact_text and "y=x" in compact_text
                and target_token in compact_text and coordinate_ok
            )
            return {"status": "VALIDATED" if valid else "INVALID", "reason": "exponential_point_and_coordinate_reflection", "computed": f"C'=({target_y};{target_x})"}
        if subquestion == "4.5" and all(key in data for key in ("base_denominator", "y_intercept", "additional_point", "horizontal_asymptote", "inverse_is_decreasing")):
            denominator = int(data["base_denominator"])
            point = data["additional_point"]
            expected = f"decreasing exponential; y=0; y-intercept (0;1); point (-1;{denominator}); no x-intercept"
            compact_answer = re.sub(r"\s+", "", answer.lower())
            compact_expected = re.sub(r"\s+", "", expected.lower())
            spec = variant.get("diagram_spec") or {}
            structure_ok = "inverse" in text.lower() and ("draw" in text.lower() or "sketch" in text.lower()) and "intercepts" in text.lower()
            features_ok = (
                0 < 1/denominator < 1
                and int(data["y_intercept"][1]) == 1
                and list(point) == [-1, denominator]
                and int(data["horizontal_asymptote"]) == 0
                and data["inverse_is_decreasing"] is True
                and spec.get("points") == [[0, 1], [-1, denominator]]
                and spec.get("horizontal_asymptote") == 0
                and spec.get("x_intercepts") == []
            )
            valid = structure_ok and features_ok and compact_answer == compact_expected
            return {"status": "VALIDATED" if valid else "INVALID", "reason": "inverse_log_graph_features", "computed": expected}
        if subquestion == "7.2" and all(key in data for key in ("years_depreciated", "retained_percent", "annual_rate_percent")):
            years = int(data["years_depreciated"])
            retained = Decimal(str(data["retained_percent"])) / Decimal(100)
            computed_rate = ((Decimal(1) - retained) * Decimal(100) / Decimal(years)).quantize(Decimal("0.01"), rounding=ROUND_HALF_UP)
            declared_rate = Decimal(str(data["annual_rate_percent"])).quantize(Decimal("0.01"), rounding=ROUND_HALF_UP)
            answer_rate = _answer_value(answer)
            compact = re.sub(r"\s+", "", text.lower())
            structure_ok = "straight-line" in text.lower() and f"after{years}years" in compact and f"{data['retained_percent']}%" in compact
            valid = structure_ok and computed_rate == declared_rate and answer_rate is not None and math.isclose(float(computed_rate), answer_rate, abs_tol=0.005)
            return {"status": "VALIDATED" if valid else "INVALID", "reason": "straight_line_depreciation_fraction_per_year", "computed": f"r={computed_rate}%"}
        if subquestion == "7.3.1" and all(key in data for key in ("principal", "annual_rate_percent", "years", "months", "monthly_payment", "expected_interest")):
            principal = Decimal(str(data["principal"]))
            annual_rate = Decimal(str(data["annual_rate_percent"]))
            years = int(data["years"])
            months = int(data["months"])
            payment = Decimal(str(data["monthly_payment"])).quantize(Decimal("0.01"), rounding=ROUND_HALF_UP)
            monthly_rate = annual_rate / Decimal(1200)
            expected_payment = (principal * monthly_rate / (Decimal(1) - (Decimal(1) + monthly_rate) ** (-months))).quantize(Decimal("0.01"), rounding=ROUND_HALF_UP)
            interest = (payment * months - principal).quantize(Decimal("0.01"), rounding=ROUND_HALF_UP)
            expected_interest = Decimal(str(data["expected_interest"])).quantize(Decimal("0.01"), rounding=ROUND_HALF_UP)
            declared_interest = _finance_answer_value(answer)
            compact = re.sub(r"\s+", "", text.lower()).replace(",", "")
            structure_ok = f"r{int(principal)}" in compact and f"{years}years" in compact and f"r{payment:.2f}" in compact and "monthly" in compact
            valid = structure_ok and expected_payment == payment and interest == expected_interest and declared_interest is not None and declared_interest.quantize(Decimal("0.01"), rounding=ROUND_HALF_UP) == interest
            return {"status": "VALIDATED" if valid else "INVALID", "reason": "loan_total_repayments_less_principal", "computed": f"R{interest:.2f}"}
        if subquestion == "7.3.2" and all(key in data for key in ("principal", "annual_rate_percent", "years", "elapsed_months", "monthly_payment", "months_remaining", "additional_payment", "expected_months_earlier")):
            principal = Decimal(str(data["principal"]))
            annual_rate = Decimal(str(data["annual_rate_percent"]))
            years = int(data["years"])
            elapsed = int(data["elapsed_months"])
            months_total = int(data.get("months_total") or years * 12)
            remaining = int(data["months_remaining"])
            payment = Decimal(str(data["monthly_payment"])).quantize(Decimal("0.01"), rounding=ROUND_HALF_UP)
            monthly_rate = annual_rate / Decimal(1200)
            expected_payment = (principal * monthly_rate / (Decimal(1) - (Decimal(1) + monthly_rate) ** (-months_total))).quantize(Decimal("0.01"), rounding=ROUND_HALF_UP)
            before = payment * (Decimal(1) - (Decimal(1) + monthly_rate) ** (-remaining)) / monthly_rate
            extra = Decimal(str(data["additional_payment"])).quantize(Decimal("0.01"), rounding=ROUND_HALF_UP)
            after = before - extra
            ratio = Decimal(1) - after * monthly_rate / payment
            if ratio <= 0 or ratio >= 1:
                return {"status": "INVALID", "reason": "lump_sum_does_not_leave_a_valid_annuity_balance"}
            new_months = -ratio.ln() / (Decimal(1) + monthly_rate).ln()
            saved = (Decimal(remaining) - new_months).quantize(Decimal("1"), rounding=ROUND_HALF_UP)
            expected_saved = int(data["expected_months_earlier"])
            compact = re.sub(r"\s+", "", text.lower()).replace(",", "")
            structure_ok = "additionalpayment" in compact and f"r{int(principal)}" in compact and f"{annual_rate}%p.a." in compact and "monthlyinstalments" in compact
            valid = structure_ok and expected_payment == payment and elapsed == 24 and months_total - elapsed == remaining and saved == expected_saved and str(expected_saved) in re.sub(r"\s+", "", answer)
            return {"status": "VALIDATED" if valid else "INVALID", "reason": "loan_lump_sum_revised_annuity_term", "computed": f"{int(saved)} months earlier"}
        if subquestion == "8.1.1" and all(key in data for key in ("linear_coefficient", "quadratic_coefficient")):
            x = sp.Symbol("x", real=True)
            a, b = int(data["linear_coefficient"]), int(data["quadratic_coefficient"])
            expected_expr = a + 2*b*x
            answer_expr = re.sub(r"^[^=]*=\s*", "", answer, count=1)
            try:
                answer_ok = sp.simplify(_parse_expr(answer_expr) - expected_expr) == 0
            except Exception:
                answer_ok = False
            compact_text = re.sub(r"\s+", "", text.lower())
            structure_ok = f"{a}x" in compact_text and f"{b}x^2" in compact_text
            return {"status": "VALIDATED" if answer_ok and structure_ok else "INVALID", "reason": "termwise_polynomial_derivative", "computed": f"f'(x)={a}{2*b:+d}x"}
        if subquestion == "8.1.2" and all(key in data for key in ("coefficient", "root_exponent")):
            x = sp.Symbol("x", real=True)
            coefficient = int(data["coefficient"])
            root_power = sp.Rational(int(data["root_exponent"]), 3)
            expected_expr = sp.diff(coefficient*x**-2 - x**root_power, x)
            answer_expr = re.sub(r"^[^=]*=\s*", "", answer, count=1)
            try:
                answer_ok = sp.simplify(_parse_expr(answer_expr) - expected_expr) == 0
            except Exception:
                answer_ok = False
            compact_text = re.sub(r"\s+", "", text.lower())
            structure_ok = "cube_root" in compact_text and f"x^{data['root_exponent']}" in compact_text
            computed = f"g'(x)=-{2*coefficient}x^-3-({int(data['root_exponent'])}/3)x^({int(data['root_exponent'])-3}/3)"
            return {"status": "VALIDATED" if answer_ok and structure_ok else "INVALID", "reason": "negative_and_fractional_power_rule", "computed": computed}
        if subquestion == "8.2" and all(key in data for key in ("cubic_a", "cubic_b", "cubic_c", "cubic_d", "tangent_x")):
            x = sp.Symbol("x", real=True)
            a, b, c, d = (int(data[key]) for key in ("cubic_a", "cubic_b", "cubic_c", "cubic_d"))
            at = int(data["tangent_x"])
            function = a*x**3+b*x**2+c*x+d
            slope = sp.diff(function, x).subs(x, at)
            point_y = function.subs(x, at)
            intercept = point_y-slope*at
            slope_int, intercept_int = int(slope), int(intercept)
            answer_expr = re.sub(r"^[^=]*=\s*", "", answer, count=1)
            try:
                answer_ok = sp.simplify(_parse_expr(answer_expr) - (slope_int*x+intercept_int)) == 0
            except Exception:
                answer_ok = False
            structure_ok = f"x={at}" in re.sub(r"\s+", "", text) and "tangent" in text.lower()
            return {"status": "VALIDATED" if answer_ok and structure_ok else "INVALID", "reason": "cubic_tangent_from_gradient_and_point", "computed": f"y={slope_int}x{intercept_int:+d}"}
        if subquestion == "8.3.1" and all(key in data for key in ("quadratic_coefficient", "expected_derivative_coefficient")):
            coefficient = int(data["quadratic_coefficient"])
            expected = int(data["expected_derivative_coefficient"])
            x = sp.Symbol("x", real=True)
            answer_expr = re.sub(r"^[^=]*=\s*", "", answer, count=1)
            try:
                answer_ok = sp.simplify(_parse_expr(answer_expr) - expected*x) == 0
            except Exception:
                answer_ok = False
            structure_ok = "first principles" in text.lower() and f"-{coefficient}x^2" in re.sub(r"\s+", "", text.lower())
            return {"status": "VALIDATED" if answer_ok and structure_ok else "INVALID", "reason": "first_principles_quadratic_derivative", "computed": f"f'(x)={expected}x"}
        if subquestion == "8.3.2" and all(key in data for key in ("quadratic_coefficient", "selected_domain_sign")):
            compact_answer = re.sub(r"\s+", "", answer.lower())
            structure_ok = f"-{data['quadratic_coefficient']}x^2" in re.sub(r"\s+", "", text.lower()) and "inverse" in text.lower()
            answer_ok = data["selected_domain_sign"] == "nonpositive" and ("x<=0" in compact_answer or "x≤0" in compact_answer)
            return {"status": "VALIDATED" if structure_ok and answer_ok else "INVALID", "reason": "one_to_one_parabola_domain_restriction", "computed": "x<=0"}
        if subquestion == "8.3.3" and all(key in data for key in ("quadratic_coefficient", "inverse_branch")):
            coefficient = int(data["quadratic_coefficient"])
            compact_answer = re.sub(r"\s+", "", answer.lower()).replace("√", "sqrt")
            compact_text = re.sub(r"\s+", "", text.lower())
            computed = f"y=-sqrt(-x/{coefficient}),x<=0"
            valid = data["inverse_branch"] == "negative" and computed in compact_answer and f"-{coefficient}x^2" in compact_text
            return {"status": "VALIDATED" if valid else "INVALID", "reason": "restricted_inverse_negative_branch", "computed": computed}
        if subquestion in {"9.1", "9.2", "9.3", "9.4"} and all(key in data for key in ("u", "v", "leading_cubic_coefficient", "y_intercept", "local_maximum_y", "local_minimum_y")):
            u, v = int(data["u"]), int(data["v"])
            leading = int(data["leading_cubic_coefficient"])
            y0 = int(data["y_intercept"])
            maximum, minimum = int(data["local_maximum_y"]), int(data["local_minimum_y"])
            cubic = lambda value: leading*value**3 - (3*leading*(u+v)//2)*value**2 + 3*leading*u*v*value + y0
            graph_data_valid = leading == 2 and cubic(0) == y0 and cubic(u) == maximum and cubic(v) == minimum and u < v and y0 < minimum < maximum
            compact_answer = re.sub(r"\s+", "", answer.lower())
            compact_text = re.sub(r"\s+", "", text.lower())
            if subquestion == "9.1":
                computed = f"{u}<x<{v}"
                structure_ok = "decreasing" in text.lower() and f"a({u};{maximum})" in compact_text
                answer_ok = compact_answer == computed
            elif subquestion == "9.2":
                computed = f"({u};0) and ({v};0)"
                structure_ok = "derivative" in text.lower() and "local maximum" in text.lower() and "local minimum" in text.lower()
                answer_ok = f"({u};0)" in compact_answer and f"({v};0)" in compact_answer
            elif subquestion == "9.3":
                inflection = sp.Rational(u+v, 2)
                computed = f"x>{inflection}"
                structure_ok = "concave up" in text.lower()
                answer_ok = compact_answer == re.sub(r"\s+", "", computed.lower())
                graph_data_valid = graph_data_valid and sp.Rational(int(data["inflection_x_numerator"]), int(data["inflection_x_denominator"])) == inflection
            else:
                computed = f"-{maximum}<k<-{minimum}"
                structure_ok = "three positive" in text.lower() and f"c(0;{y0})" in compact_text
                answer_ok = compact_answer == computed
            valid = graph_data_valid and structure_ok and answer_ok
            return {"status": "VALIDATED" if valid else "INVALID", "reason": f"cubic_graph_feature_variant_{subquestion}", "computed": computed}
        if subquestion in {"10.1", "10.2"} and all(key in data for key in (
            "quadratic_speed_coefficient", "linear_speed_coefficient", "duration_hours",
            "maximum_speed_time", "maximum_speed", "distance",
        )):
            a = int(data["quadratic_speed_coefficient"])
            b = int(data["linear_speed_coefficient"])
            duration = int(data["duration_hours"])
            max_time = int(data["maximum_speed_time"])
            max_speed = int(data["maximum_speed"])
            distance = int(data["distance"])
            function_matches = re.search(
                rf"s'\s*\(t\)\s*=\s*-\s*{a}\s*t\s*\^\s*2\s*\+\s*{b}\s*t\b",
                text, re.I,
            )
            conditions = a > 0 and duration > 0 and b == a * duration
            computed_speed = b*b // (4*a) if a else None
            computed_distance = b*b*b // (6*a*a) if a else None
            analytic_valid = (
                conditions and b*b % (4*a) == 0 and b*b*b % (6*a*a) == 0
                and max_time == b // (2*a)
                and max_speed == computed_speed
                and distance == computed_distance
            )
            if subquestion == "10.1":
                computed = str(computed_speed)
                answer_ok = _answer_value(answer) == computed_speed
                structure_ok = function_matches and "maximum speed" in text.lower()
            else:
                computed = str(computed_distance)
                answer_ok = _answer_value(answer) == computed_distance
                structure_ok = function_matches and "distance" in text.lower() and "later zero" in text.lower()
            return {"status": "VALIDATED" if analytic_valid and structure_ok and answer_ok else "INVALID", "reason": f"quadratic_speed_variant_{subquestion}", "computed": computed}
        if subquestion in {"11.1", "11.2", "11.3"} and all(key in data for key in (
            "m_only", "t_only", "g_only", "mt_only", "mg_only", "tg_only", "triple",
            "m_total", "t_total", "g_total", "population", "at_least_two", "intersection_mt",
        )):
            values = {key: int(data[key]) for key in (
                "m_only", "t_only", "g_only", "mt_only", "mg_only", "tg_only", "triple",
                "m_total", "t_total", "g_total", "population", "at_least_two", "intersection_mt",
            )}
            m_only, t_only, g_only = values["m_only"], values["t_only"], values["g_only"]
            mt, mg, tg, triple = values["mt_only"], values["mg_only"], values["tg_only"], values["triple"]
            m_total, t_total, g_total, population = values["m_total"], values["t_total"], values["g_total"], values["population"]
            at_least_two, intersection = values["at_least_two"], values["intersection_mt"]
            computed_regions = {
                "m_only": m_only, "t_only": t_only, "g_only": g_only,
                "mt_only": mt, "mg_only": mg, "tg_only": tg, "triple": triple,
            }
            all_regions = list(computed_regions.values())
            region_consistent = all(value > 0 for value in all_regions) and (
                m_total == m_only+mt+mg+triple
                and t_total == t_only+mt+tg+triple
                and g_total == g_only+mg+tg+triple
                and population == sum(all_regions)
                and at_least_two == mt+mg+tg+triple
                and intersection == mt+triple
            )
            compact_answer = re.sub(r"\s+", "", answer.lower())
            compact_text = re.sub(r"\s+", "", text.lower())
            if subquestion == "11.1":
                labels = {
                    "M only": m_only, "T only": t_only, "G only": g_only,
                    "MT only": mt, "MG only": mg, "TG only": tg, "MTG": triple,
                }
                answer_ok = all(f"{label.lower().replace(' ', '')}={value}" in compact_answer for label, value in labels.items())
                structure_ok = "venn diagram" in text.lower() and all(f"{key}={value}" in compact_text for key, value in (("m", m_total), ("t", t_total), ("g", g_total)))
                computed = "; ".join(f"{label}={value}" for label, value in labels.items())
            elif subquestion == "11.2":
                divisor = math.gcd(at_least_two, population)
                computed = f"{at_least_two // divisor}/{population // divisor}"
                answer_ok = compact_answer == re.sub(r"\s+", "", computed.lower())
                structure_ok = "at least two" in text.lower()
            else:
                product_equal = (m_total*t_total == intersection*population)
                computed = "independent" if product_equal else "not independent"
                answer_ok = compact_answer == re.sub(r"\s+", "", computed.lower())
                structure_ok = "independent" in text.lower() and not product_equal
            valid = region_consistent and structure_ok and answer_ok
            return {"status": "VALIDATED" if valid else "INVALID", "reason": f"three_set_probability_variant_{subquestion}", "computed": computed}
        if subquestion == "3.1" and all(key in data for key in ("initial_radius", "radius_ratio_numerator", "radius_ratio_denominator", "third_radius")):
            initial = sp.Rational(int(data["initial_radius"]))
            ratio = sp.Rational(int(data["radius_ratio_numerator"]), int(data["radius_ratio_denominator"]))
            computed = initial * ratio**2
            declared = sp.Rational(str(data["third_radius"]))
            answer_value = _answer_value(answer)
            compact = re.sub(r"\s+", "", text.lower())
            structure_ok = (
                "thirdcircle" in compact and "radius" in compact
                and f"radius{int(data['initial_radius'])}cm" in compact
                and "internally" in compact
            )
            valid = structure_ok and computed == declared and answer_value is not None and math.isclose(float(computed), answer_value, abs_tol=1e-9)
            return {"status": "VALIDATED" if valid else "INVALID", "reason": "nested_circle_third_radius", "computed": float(computed)}
        if subquestion == "3.2" and all(key in data for key in ("initial_radius", "circle_count", "area_ratio_numerator", "area_ratio_denominator", "expected_area_sum")):
            radius = sp.Integer(data["initial_radius"])
            count = int(data["circle_count"])
            ratio = sp.Rational(int(data["area_ratio_numerator"]), int(data["area_ratio_denominator"]))
            exact_total = sp.pi * radius**2 * (1 - ratio**count) / (1 - ratio)
            computed = Decimal(str(sp.N(exact_total, 48))).quantize(Decimal("0.01"), rounding=ROUND_HALF_UP)
            declared = Decimal(str(data["expected_area_sum"])).quantize(Decimal("0.01"), rounding=ROUND_HALF_UP)
            answer_value = _answer_value(answer)
            compact = re.sub(r"\s+", "", text.lower())
            structure_ok = (
                f"radius{int(data['initial_radius'])}cm" in compact
                and f"first{count}circles" in compact
                and "area" in compact
            )
            valid = structure_ok and computed == declared and answer_value is not None and math.isclose(float(computed), answer_value, abs_tol=0.005)
            return {"status": "VALIDATED" if valid else "INVALID", "reason": "nested_circle_finite_area_sum", "computed": float(computed)}
        if subquestion == "3.3" and all(key in data for key in ("initial_radius", "target_diameter_numerator", "target_diameter_denominator", "target_circle_index")):
            radius = sp.Integer(data["initial_radius"])
            target = sp.Rational(int(data["target_diameter_numerator"]), int(data["target_diameter_denominator"]))
            index = int(data["target_circle_index"])
            computed = 2 * radius * sp.Rational(1, 2)**(index - 1)
            target_text = str(variant.get("variant_question") or "").lower().replace(" ", "")
            answer_value = _answer_value(answer)
            structure_ok = "diameter" in target_text and f"{data['target_diameter_numerator']}/{data['target_diameter_denominator']}cm" in target_text
            valid = structure_ok and computed == target and answer_value is not None and math.isclose(answer_value, index, abs_tol=1e-9)
            return {"status": "VALIDATED" if valid else "INVALID", "reason": "nested_circle_diameter_index", "computed": index}
        if subquestion == "2.1.1" and all(key in data for key in (
            "t", "offset_a", "offset_b", "offset_c", "first_term", "second_term", "third_term"
        )):
            t = int(data["t"])
            first = t + int(data["offset_a"])
            second = t - int(data["offset_b"])
            third = t + int(data["offset_c"])
            expected = _answer_value(answer)
            ratio1 = sp.Rational(second, first) if first else None
            ratio2 = sp.Rational(third, second) if second else None
            structure_ok = (
                first == int(data["first_term"])
                and second == int(data["second_term"])
                and third == int(data["third_term"])
                and ratio1 is not None and ratio1 == ratio2
                and f"t + {data['offset_a']}" in text
                and f"t - {data['offset_b']}" in text
                and f"t + {data['offset_c']}" in text
            )
            return {
                "status": "VALIDATED" if structure_ok and expected == t else "INVALID",
                "reason": "constant_geometric_ratio_t_parameter",
                "computed": t,
            }
        if subquestion == "2.1.2" and all(key in data for key in (
            "first_term", "expected_power", "term_index", "series_id"
        )):
            first = int(data["first_term"])
            power = int(data["expected_power"])
            term_index = int(data["term_index"])
            answer_expression = re.sub(r"^[^=]*=\s*", "", answer, count=1)
            expected_value = sp.Rational(first, 1) * sp.Rational(-1, 2) ** (term_index - 1)
            power_value = sp.Integer(2) ** power if power >= 0 else sp.Rational(1, 2 ** (-power))
            try:
                parsed_answer = _parse_expr(answer_expression)
                answer_ok = sp.simplify(parsed_answer - power_value) == 0
            except Exception:
                answer_ok = False
            valid = expected_value == power_value and answer_ok and "form b^x" in text.lower()
            if power < 0:
                computed_answer = f"T_25 = (1/2)^{abs(power)}"
            else:
                computed_answer = f"T_25 = 2^{power}"
            return {
                "status": "VALIDATED" if valid else "INVALID",
                "reason": "geometric_term_exponent_form",
                "computed": computed_answer,
            }
        if subquestion == "2.1.3" and all(key in data for key in (
            "first_term", "sum_numerator", "sum_denominator", "series_id"
        )):
            first = int(data["first_term"])
            numerator = int(data["sum_numerator"])
            denominator = int(data["sum_denominator"])
            expected_value = sp.Rational(first, 1) / (1 - sp.Rational(-1, 2))
            declared_value = sp.Rational(numerator, denominator)
            answer_expression = re.sub(r"^[^=]*=\s*", "", answer, count=1)
            try:
                parsed_answer = _parse_expr(answer_expression)
                answer_ok = sp.simplify(parsed_answer - declared_value) == 0
            except Exception:
                answer_ok = False
            converges = abs(sp.Rational(-1, 2)) < 1
            valid = expected_value == declared_value and answer_ok and converges and "infinite" in text.lower()
            return {
                "status": "VALIDATED" if valid else "INVALID",
                "reason": "convergent_geometric_sum_to_infinity",
                "computed": f"S_inf = {numerator}/{denominator}",
            }
        if subquestion == "2.2.1" and all(key in data for key in (
            "common_difference", "constant", "upper_index", "sum_start", "sum_total"
        )):
            d, c = int(data["common_difference"]), int(data["constant"])
            start, upper = int(data["sum_start"]), int(data["upper_index"])
            sum_total = sum(d * p + c for p in range(start, upper + 1))
            difference = d * (14 - 6)
            compact_question = re.sub(r"[_\s]", "", text.lower())
            valid = (
                sum_total == int(data["sum_total"])
                and _answer_value(answer) == difference
                and "t14" in compact_question and "t6" in compact_question
            )
            return {
                "status": "VALIDATED" if valid else "INVALID",
                "reason": "arithmetic_term_difference_with_linked_sum_context",
                "computed": difference,
            }
        if subquestion == "2.2.2" and all(key in data for key in (
            "k", "common_difference", "constant", "upper_index", "sum_total", "variant_set_id"
        )):
            k = int(data["k"])
            d, c = int(data["common_difference"]), int(data["constant"])
            upper, total = int(data["upper_index"]), int(data["sum_total"])
            computed_total = sum(d * p + c for p in range(k, upper + 1))
            valid = (
                computed_total == total
                and total == int(data["sum_total"])
                and _answer_value(answer) == k
                and "sum" in text.lower()
                and f"{upper}" in text
            )
            return {
                "status": "VALIDATED" if valid else "INVALID",
                "reason": "arithmetic_sigma_direct_sum_and_index",
                "computed": k,
            }
        if variant.get("source_year") == 2025 and variant.get("source_question_id") == "2025_P1_Q4":
            if subquestion == "4.1" and all(key in data for key in ("base_denominator", "power", "point_x")):
                denominator, power, point_x = int(data["base_denominator"]), int(data["power"]), int(data["point_x"])
                computed_x = denominator ** power
                computed_t = -(power)
                valid = (
                    denominator >= 2 and power >= 1 and point_x == computed_x
                    and sp.Rational(1, denominator) ** computed_t == computed_x
                    and _answer_value(answer) == computed_t
                    and f"log_(1/{denominator})" in text.replace(" ", "")
                    and "calculate t" in text.lower()
                    and f"(1/{denominator})" in demo
                )
                return {"status":"VALIDATED" if valid else "INVALID","reason":"2025_log_reciprocal_base_value","computed":f"t={computed_t}"}
            if subquestion == "4.2" and all(key in data for key in ("base_denominator", "vertical_shift", "x_intercept")):
                denominator, shift, x_intercept = int(data["base_denominator"]), int(data["vertical_shift"]), int(data["x_intercept"])
                computed_x = denominator ** shift
                coords = re.search(r"\(\s*([+-]?\d+)\s*[;,]\s*([+-]?\d+)\s*\)", answer)
                answer_ok = bool(coords and int(coords.group(1)) == computed_x and int(coords.group(2)) == 0)
                valid = (
                    denominator >= 2 and shift >= 1 and x_intercept == computed_x and answer_ok
                    and "x-intercept" in text.lower() and "log_(1/" in text.replace(" ", "")
                    and f"{shift}" in text and ("y=0" in demo.lower() or "f(x)=0" in demo.lower())
                )
                return {"status":"VALIDATED" if valid else "INVALID","reason":"2025_log_x_intercept_coordinate","computed":f"A=({computed_x};0)"}
            if subquestion == "4.4" and all(key in data for key in ("base_denominator", "horizontal_shift", "vertical_shift")):
                denominator, shift, vertical = int(data["base_denominator"]), int(data["horizontal_shift"]), int(data["vertical_shift"])
                answer_y = re.search(r"y\s*=\s*([+-]?\d+)", answer, re.I)
                valid = (
                    denominator >= 2 and answer_y is not None and int(answer_y.group(1)) == shift
                    and "asymptote" in text.lower() and "f^-1" in text.replace(" ", "").lower()
                    and f"log_(1/{denominator})(x-{shift})" in text.replace(" ", "")
                    and str(vertical) in text and "reflect" in demo.lower()
                )
                return {"status":"VALIDATED" if valid else "INVALID","reason":"2025_inverse_log_horizontal_asymptote","computed":f"y={shift}"}
            if subquestion == "4.6" and all(key in data for key in ("base_denominator", "right_shift", "input_lower_bound", "upper_y")):
                denominator, shift, lower = int(data["base_denominator"]), int(data["right_shift"]), int(data["input_lower_bound"])
                upper = denominator ** (shift-lower)
                declared_upper = int(data["upper_y"])
                answer_bounds = re.search(r"0\s*<\s*y\s*<\s*(\d+)", answer, re.I)
                valid = (
                    denominator >= 2 and shift > lower and upper == declared_upper
                    and answer_bounds is not None and int(answer_bounds.group(1)) == upper
                    and "y-values" in text.lower() and f"x>{lower}" in text.replace(" ", "")
                    and f"(1/{denominator})" in text.replace(" ", "") and "right" in text.lower()
                    and f"(1/{denominator})^(-{shift-lower})" in demo.replace(" ", "")
                )
                return {"status":"VALIDATED" if valid else "INVALID","reason":"2025_translated_reciprocal_exponential_y_range","computed":f"0<y<{upper}"}
        if subquestion == "4.3" and "base_denominator" in data:
            denominator = int(data["base_denominator"])
            if denominator < 2 or "log" not in text.lower() or "inverse" not in text.lower():
                return {"status": "INVALID", "reason": "log_inverse_variant_structure_invalid"}
            x = sp.Symbol("x", real=True)
            answer_expression = re.sub(r"^[^=]*=\s*", "", answer, count=1)
            try:
                parsed = _parse_expr(answer_expression)
                expected_expression = sp.Rational(1, denominator) ** x
                equivalent = sp.simplify(parsed - expected_expression) == 0
            except Exception:
                equivalent = False
            text_has_base = f"1/{denominator}" in text.replace(" ", "")
            return {
                "status": "VALIDATED" if equivalent and text_has_base else "INVALID",
                "reason": "logarithm_inverse_exponential_equivalence",
                "computed": f"y = (1/{denominator})^x",
            }
        if subquestion == "8.2.1" and all(key in data for key in ("a", "b")):
            a, b = int(data["a"]), int(data["b"])
            if a == 0 or "x^4" not in text.lower():
                return {"status": "INVALID", "reason": "power_rule_variant_structure_invalid"}
            x = sp.Symbol("x", real=True)
            answer_expression = re.sub(r"^[^=]*=\s*", "", answer, count=1)
            try:
                actual = _parse_expr(answer_expression)
                expected_expression = sp.diff(a * x**4 + b * x, x)
                equivalent = sp.simplify(actual - expected_expression) == 0
            except Exception:
                equivalent = False
            return {
                "status": "VALIDATED" if equivalent else "INVALID",
                "reason": "symbolic_polynomial_derivative",
                "computed": f"g'(x) = {4*a}x^3 {'+' if b >= 0 else '-'} {abs(b)}" if b else f"g'(x) = {4*a}x^3",
            }
        if subquestion == "12.1" and all(key in data for key in ("letter_count", "digit_count")):
            letters, digits = int(data["letter_count"]), int(data["digit_count"])
            computed = letters * digits * letters * digits
            structure_ok = (
                letters >= 2 and digits >= 2
                and "letter-digit-letter-digit" in text.lower()
                and "repeated" in text.lower()
                and str(letters) in text and str(digits) in text
            )
            return {
                "status": "VALIDATED" if structure_ok and _answer_value(answer) == computed else "INVALID",
                "reason": "four_position_code_product",
                "computed": computed,
            }
        if subquestion in {"12.2", "12.3"} and all(key in data for key in (
            "letter_count", "excluded_letters", "initial_forbidden_letters",
            "old_total", "new_total", "percentage_increase",
        )):
            letters = int(data["letter_count"])
            excluded = list(data["excluded_letters"])
            initial_forbidden = list(data["initial_forbidden_letters"])
            if (
                letters != 26 or len(set(excluded)) != len(excluded)
                or len(set(initial_forbidden)) != len(initial_forbidden)
                or set(excluded) & set(initial_forbidden)
            ):
                return {"status": "INVALID", "reason": "code_letter_restrictions_invalid"}
            first, second = _letter_choices_for_gate(letters, excluded, initial_forbidden)
            old_total = first * second * 9 * 5
            new_total = (letters - len(initial_forbidden)) * (letters - 1) * 9 * 5
            percentage = round((new_total - old_total) / old_total * 100, 2)
            words = text.lower()
            structure_ok = (
                "letter-digit-letter-digit" in words
                and "not be repeated" in words
                and "odd" in words
                and all(letter in text for letter in excluded + initial_forbidden)
                and int(data["old_total"]) == old_total
                and int(data["new_total"]) == new_total
                and math.isclose(float(data["percentage_increase"]), percentage, abs_tol=1e-9)
            )
            if subquestion == "12.2":
                return {
                    "status": "VALIDATED" if structure_ok and _answer_value(answer) == old_total else "INVALID",
                    "reason": "constrained_code_count",
                    "computed": old_total,
                }
            parsed_percentage = _answer_value(answer)
            return {
                "status": "VALIDATED" if structure_ok and parsed_percentage is not None and math.isclose(parsed_percentage, percentage, abs_tol=0.005) else "INVALID",
                "reason": "linked_code_percentage_increase",
                "computed": percentage,
            }
        finance_keys = {
            "principal", "annual_rate_percent", "years",
            "compounding_per_year", "periods", "expected_amount",
        }
        if finance_keys.issubset(data) and subquestion == "7.1":
            year = int(variant.get("source_year") or data.get("source_year") or 0)
            principal = Decimal(str(data["principal"]))
            annual_rate = Decimal(str(data["annual_rate_percent"]))
            years = int(data["years"])
            frequency = int(data["compounding_per_year"])
            periods = int(data["periods"])
            expected_frequency = {2024: 4, 2025: 1}.get(year)
            structure_ok = (
                expected_frequency is not None
                and frequency == expected_frequency
                and periods == years * frequency
                and re.search(rf"{re.escape(str(data['annual_rate_percent']))}\s*%", text)
                and ("quarterly" in text.lower() if year == 2024 else "per annum" in text.lower())
                and ("years" in text.lower() or "birthday" in text.lower())
                and re.search(rf"R\s*{re.escape(str(data['principal']))}\b", text)
            )
            amount = (principal * (Decimal(1) + annual_rate / Decimal(100 * frequency)) ** periods)
            computed = amount.quantize(Decimal("0.01"), rounding=ROUND_HALF_UP)
            declared_value = _finance_answer_value(answer)
            if declared_value is None:
                return {"status": "NOT_VERIFIABLE", "reason": "finance_amount_not_parseable"}
            declared = declared_value.quantize(Decimal("0.01"), rounding=ROUND_HALF_UP)
            expected_amount = Decimal(str(data["expected_amount"])).quantize(
                Decimal("0.01"), rounding=ROUND_HALF_UP
            )
            valid = structure_ok and computed == declared == expected_amount
            return {
                "status": "VALIDATED" if valid else "INVALID",
                "reason": "compound_growth_exact_parameters",
                "computed": float(computed),
                "formula": "A=P(1+r/m)^(m*t)",
            }
        if all(key in data for key in ("a", "d", "n")) and "original_terms" not in data:
            a, d, n = (int(data[key]) for key in ("a", "d", "n"))
            computed = n * (2 * a + (n - 1) * d) // 2
            return {"status": "VALIDATED" if _answer_value(answer) == computed else "INVALID", "reason": "AP_sum_formula", "computed": computed}
        if all(key in data for key in ("original_terms", "extended_terms", "original_sum", "extended_sum", "added_terms")):
            m, n = int(data["original_terms"]), int(data["extended_terms"])
            a, d = int(data["a"]), int(data["d"])
            expected_m = m * (2*a + (m-1)*d) // 2
            expected_n = n * (2*a + (n-1)*d) // 2
            added = expected_n - expected_m
            sigma_a = sum(d*k + a - d for k in range(m+1, n+1))
            sigma_b = sum(d*k + a + (m-1)*d for k in range(1, int(data["added_terms"])+1))
            ok = (int(data["added_terms"]) == n-m and int(data["original_sum"]) == expected_m
                  and int(data["extended_sum"]) == expected_n and added == sigma_a == sigma_b
                  and _answer_value(answer) == added)
            return {"status": "VALIDATED" if ok else "INVALID", "reason": "extended_AP_sigma", "computed": added}
        if all(key in data for key in ("term_index", "target_index", "given_term", "difference", "target_term", "constant")):
            n, target = int(data["term_index"]), int(data["target_index"])
            c = int(data["constant"])
            given = n*n - 2*n + c
            diff = 2*target - 1
            computed = given - diff
            ok = (target == n-1 and int(data["given_term"]) == given
                  and int(data["difference"]) == diff and int(data["target_term"]) == computed
                  and _answer_value(answer) == computed)
            return {"status": "VALIDATED" if ok else "INVALID", "reason": "quadratic_first_difference", "computed": computed}
        if all(key in data for key in ("second_difference", "a", "b", "c", "third_term")):
            a, b, c = (int(data[key]) for key in ("a", "b", "c"))
            n = sp.Symbol("n", real=True)
            answer_expression = re.sub(r"^[^=]*=\s*", "", answer, count=1)
            expression_matches = sp.simplify(_parse_expr(answer_expression) - (a*n*n + b*n + c)) == 0
            ok = (int(data["second_difference"]) == 2*a
                  and int(data["third_term"]) == 9*a + 3*b + c
                  and expression_matches)
            return {"status": "VALIDATED" if ok else "INVALID", "reason": "quadratic_general_term", "computed": f"{a}n^2{b:+d}n{c:+d}"}
        if all(key in data for key in ("a", "b", "c", "disc", "x1", "x2")):
            a, b, c = (int(data[key]) for key in ("a", "b", "c"))
            disc = b*b - 4*a*c
            roots = sorted([round((-b - math.sqrt(disc))/(2*a), 2), round((-b + math.sqrt(disc))/(2*a), 2)]) if disc >= 0 else []
            expected = sorted(_answer_roots(answer) or [])
            ok = disc == int(data["disc"]) and roots == sorted([round(float(data["x1"]),2), round(float(data["x2"]),2)]) and len(expected)==2 and all(abs(x-y) <= 0.0051 for x,y in zip(roots,expected))
            return {"status": "VALIDATED" if ok else "INVALID", "reason": "quadratic_formula_roots", "computed": roots}
        if all(key in data for key in ("r1", "r2", "a", "b")) and "direction" not in data:
            roots = sorted([-int(data["a"]), -int(data["b"])])
            meta_roots = sorted([int(data["r1"]), int(data["r2"])])
            actual = sorted(_answer_roots(answer) or [])
            ok = roots == meta_roots and actual == [float(value) for value in roots]
            return {"status": "VALIDATED" if ok else "INVALID", "reason": "factored_quadratic_roots", "computed": roots}
        if all(key in data for key in ("r1", "r2", "lo", "hi", "direction")):
            r1, r2 = int(data["r1"]), int(data["r2"])
            lo, hi = sorted([r1,r2])
            if data["direction"] == ">":
                expected_form = f"x<{lo}orx>{hi}"
            else:
                expected_form = f"{lo}<x<{hi}"
            equation = re.search(r"x\s*\^\s*2[^<>=]*[<>]\s*0", text, re.I)
            text_has_poly = bool(equation)
            equation_matches_roots = False
            if equation:
                try:
                    parsed = equation.group(0).rsplit("<", 1)[0].rsplit(">", 1)[0]
                    polynomial = _parse_expr(parsed)
                    symbol = sp.Symbol("x", real=True)
                    equation_matches_roots = sorted([int(root) for root in sp.solve(polynomial, symbol)]) == [lo, hi]
                except Exception:
                    equation_matches_roots = False
            ok = (lo == int(data["lo"]) and hi == int(data["hi"])
                  and equation_matches_roots and text_has_poly
                  and expected_form in re.sub(r"\s+", "", answer).lower())
            return {"status": "VALIDATED" if ok else "INVALID", "reason": "quadratic_inequality_roots", "computed": [lo,hi]}
        if all(key in data for key in ("x1", "x2", "s", "prod")) and ("p" in data or "p_base" in data):
            p = int(data.get("p", data.get("p_base")))
            x1, x2 = int(data["x1"]), int(data["x2"])
            k1, k2 = p**x1, p**x2
            expected = sorted([x1,x2])
            got = sorted(_answer_roots(answer) or [])
            structural = (p in (2,3) and int(data["s"]) == k1+k2 and int(data["prod"]) == k1*k2)
            ok = structural and got == expected and f"{int(data['s'])}.{p}^x" in text.replace(" ", "")
            return {"status": "VALIDATED" if ok else "INVALID", "reason": "exponential_substitution", "computed": expected,
                    "notation_warning": "plain_period_used_as_multiplication_dot" if structural and "." in text else None}
        if all(key in data for key in ("a", "b", "d", "r", "s")):
            a,b,d,r,s=(int(data[k]) for k in ("a","b","d","r","s"))
            roots=sp.solve(sp.Eq(a*sp.Symbol('x')+b,(sp.Symbol('x')+d)**2), sp.Symbol('x'))
            rootset={int(sp.Integer(v)) for v in roots}
            valid_r = a*r+b >= 0 and r+d >= 0 and math.isclose(math.sqrt(a*r+b),r+d)
            rejected_s = a*s+b >= 0 and s+d < 0
            expected = _answer_roots(answer) or []
            ok = rootset == {r,s} and valid_r and rejected_s and expected == [float(r)]
            return {"status": "VALIDATED" if ok else "INVALID", "reason": "surd_roots_and_extraneous_check", "computed": r}
        if all(key in data for key in ("r1", "r2")) and ("sum" in data or "s" in data) and ("product" in data or "p" in data):
            r1,r2=int(data["r1"]),int(data["r2"])
            expected={(r1,r2),(r2,r1)}
            got=set(tuple(map(int,pair)) for pair in re.findall(r"\((-?\d+)\s*[,;]\s*(-?\d+)\)", answer))
            ok = int(data.get("sum", data.get("s")))==r1+r2 and int(data.get("product", data.get("p")))==r1*r2 and got==expected
            return {"status": "VALIDATED" if ok else "INVALID", "reason": "simultaneous_sum_product", "computed": sorted(expected)}
        if subquestion == "2.1.1" and "arithmetic series" in text.lower():
            match = re.search(r"first term\s+(-?\d+).*?common difference\s+(-?\d+).*?(\d+) terms", text, re.I | re.S)
            if not match:
                return {"status": "NOT_VERIFIABLE", "reason": "AP_playbook_parameters_unreadable"}
            a, d, n = map(int, match.groups())
            total = n * (2 * a + (n - 1) * d) // 2
            return {"status": "VALIDATED" if _answer_value(answer) == total else "INVALID", "reason": "2024_AP_playbook_sum", "computed": total}
        if subquestion == "2.1.2" and "extended to 75 terms" in text.lower():
            # These values are stated by the exact 2024 question-specific example.
            total = 14400 - 1090
            sigma = re.sub(r"\s+", "", demo).lower()
            sigma_present = "13310" in sigma and ("sigma" in demo.lower() or "sum" in sigma)
            return {"status": "VALIDATED" if _answer_value(answer) == total and sigma_present else "INVALID", "reason": "2024_extended_series_sum", "computed": total}
        if subquestion == "2.2.1" and "first differences" in text.lower():
            given_match = re.search(r"T_?99\s*(?:is|=)\s*([\d\s,]+)", text, re.I)
            value = int(re.sub(r"\D", "", given_match.group(1))) if given_match else None
            if value is None:
                return {"status": "NOT_VERIFIABLE", "reason": "quadratic_difference_given_term_unreadable"}
            previous_difference = 2 * 98 - 1
            computed = value - previous_difference
            return {"status": "VALIDATED" if _answer_value(answer) == computed else "INVALID", "reason": "2024_quadratic_previous_term", "computed": computed}
        if subquestion == "2.2.2" and ("third term" in text.lower() or re.search(r"T_?3\s*=", text, re.I)) and "first differences" in text.lower():
            n = sp.Symbol("n", real=True)
            expected_expression = n**2 - 2*n + 29
            answer_expression = re.sub(r"^[^=]*=\s*", "", answer, count=1)
            try:
                matches = sp.simplify(_parse_expr(answer_expression) - expected_expression) == 0
            except Exception:
                matches = False
            return {"status": "VALIDATED" if matches else "INVALID", "reason": "2024_quadratic_general_term", "computed": "n^2 - 2n + 29"}
        if "n^2 + n" in text and "even" in answer.lower():
            ok = "n(n+1)" in re.sub(r"\s+", "", answer).lower()
            return {"status": "VALIDATED" if ok else "INVALID", "reason": "consecutive_integer_parity_proof", "computed": "n(n+1) even"}
        if subquestion in {"1.1.1", "1.1.2"} and re.search(r"x\s*\^?2|x\s*\([^)]*x", text, re.I):
            return _solve_expected_roots(text, answer)
        if subquestion == "1.1.3" and re.search(r"[<>]\s*0", text):
            return _solve_expected_inequality(text, answer)
        if subquestion == "1.1.5" and "sqrt" in text.lower():
            return _solve_expected_roots(text, answer)
        if subquestion == "1.1.4" and re.search(r"\d+\s*\^\s*\(\s*2\s*x", text):
            return _solve_exponential_quadratic(text, answer)
        if subquestion == "1.2" and "simultaneously" in text.lower():
            return _solve_simultaneous_variant(text, answer)
        if "��" in text or "�" in text:
            return {"status": "INVALID", "reason": "mojibake_in_variant_question"}
        # One 2025 pool is intentionally metadata-light but has a simple
        # sum/product system, so solve it directly from the stated equations.
        if all(key in params for key in ("a", "d", "n")):
            a,d,n=(int(params[k]) for k in ("a","d","n"))
            computed=n*(2*a+(n-1)*d)//2
            return {"status": "VALIDATED" if _answer_value(answer)==computed else "INVALID", "reason": "AP_sum_formula", "computed": computed}
        # 2025's one explicitly named pool has no item-level metadata.
        if re.search(r"x\s*\+\s*y\s*=\s*(-?\d+).*?x\s*y\s*=\s*(-?\d+)", text, re.I|re.S):
            match=re.search(r"x\s*\+\s*y\s*=\s*(-?\d+).*?x\s*y\s*=\s*(-?\d+)",text,re.I|re.S)
            s,p=map(int,match.groups())
            disc=s*s-4*p
            if disc<0 or int(math.sqrt(disc))**2 != disc:
                return {"status":"INVALID","reason":"simultaneous_equation_no_integer_pair"}
            pair=sorted([((s-int(math.sqrt(disc))//2), (s+int(math.sqrt(disc))//2))])
            # Verify the two roots directly; expected text must contain both ordered pairs.
            r1=(s-int(math.sqrt(disc)))//2; r2=(s+int(math.sqrt(disc)))//2
            expected={(r1,r2),(r2,r1)}
            got=set(tuple(map(int,pair_)) for pair_ in re.findall(r"\((-?\d+)\s*[,;]\s*(-?\d+)\)",answer))
            ok=s==r1+r2 and p==r1*r2 and got==expected
            return {"status":"VALIDATED" if ok else "INVALID","reason":"simultaneous_sum_product","computed":sorted(expected)}
    except Exception as exc:
        return {"status": "NOT_VERIFIABLE", "reason": f"validator_error:{type(exc).__name__}"}
    return {"status": "NOT_VERIFIABLE", "reason": "no_independent_validator_for_variant_family"}


def _variant_identity(
    item: dict[str, Any], year: int | None, paper: str, subquestion: str,
    path_year: int | None, path_paper: str | None = None,
) -> tuple[str, str | None]:
    """Require item-level year/paper/question identity even for named pools."""
    if year is None:
        return "YEAR_IDENTITY_UNVERIFIED", "pool_has_no_resolved_year_scope"
    if path_year is not None and path_year != year:
        return "IDENTITY_MISMATCH", "pool_filename_year_mismatch"
    if path_paper is not None and path_paper != paper:
        return "IDENTITY_MISMATCH", "pool_filename_paper_mismatch"
    required_source_fields = (
        "source_year", "source_paper", "source_subquestion",
        "source_question_id",
    )
    if path_year is not None and path_paper is None:
        # A legacy year-only filename cannot identify P1 versus P2. Conflicting
        # declared fields are invalid; missing fields leave provenance unknown.
        for key, expected_value in (
            ("source_year", year),
            ("source_paper", paper),
            ("source_subquestion", subquestion),
        ):
            if item.get(key) is not None and str(item.get(key)) != str(expected_value):
                return "IDENTITY_MISMATCH", f"{key}_mismatch"
        declared_question = item.get("source_question_id")
        allowed_question_ids = {
            f"{year}_{paper}_Q{subquestion}",
            f"{year}_{paper}_Q{_parent_question(subquestion)}",
        }
        if declared_question is not None and declared_question not in allowed_question_ids:
            return "IDENTITY_MISMATCH", "source_question_id_mismatch"
        if not all(item.get(key) is not None and str(item.get(key)).strip() for key in required_source_fields):
            return "YEAR_IDENTITY_UNVERIFIED", "legacy_year_filename_lacks_full_item_provenance"
    if path_year is None and not all(
        item.get(key) is not None and str(item.get(key)).strip()
        for key in required_source_fields
    ):
        return "YEAR_IDENTITY_UNVERIFIED", "generic_pool_has_no_year_provenance"
    reason = validate_variant_identity(
        item, year=year, paper=paper, subquestion=subquestion,
        skill_id=item.get("skill_id"),
    )
    if reason:
        if reason.startswith("source_") or reason.startswith("skill_"):
            return "IDENTITY_MISMATCH", reason
        return "IDENTITY_MISMATCH", reason
    if path_year is not None and path_paper is not None:
        return "YEAR_SCOPED_BY_FILENAME", None
    return "YEAR_SCOPED_BY_ITEM_METADATA", None


def _computed_answer_text(validation: dict[str, Any], expected: str) -> str | None:
    """Render independently computed values for the tutor answer comparator."""
    computed = validation.get("computed")
    if computed is None:
        return None
    if isinstance(computed, str):
        return computed
    if isinstance(computed, (int, float)):
        rendered = str(int(computed) if float(computed).is_integer() else computed)
        if "%" in expected:
            precision_match = re.search(r"\.(\d+)\s*%", expected)
            precision = len(precision_match.group(1)) if precision_match else 0
            rendered = f"{float(computed):.{precision}f}%"
        return rendered
    if isinstance(computed, list):
        if computed and all(isinstance(value, (int, float)) for value in computed):
            values = [str(int(value) if float(value).is_integer() else value) for value in computed]
            if "<x<" in expected or "x<" in expected:
                return None
            return " or ".join(f"x={value}" for value in values)
        if computed and all(isinstance(value, (tuple, list)) and len(value) == 2 for value in computed):
            def number_text(value):
                value = float(value)
                return str(int(value)) if value.is_integer() else str(value)
            return " or ".join(
                f"x = {number_text(pair[0])}, y = {number_text(pair[1])}"
                for pair in computed
            )
    return None


def _validate_variant_package(
    item: dict[str, Any], *, year: int | None, paper: str, subquestion: str,
    path_year: int | None, path_paper: str | None = None, problem=None,
) -> dict[str, Any]:
    """Validate identity, mathematical answer, worked steps and marking separately."""
    math_result = _verify_variant_math(item, subquestion)
    identity, identity_reason = _variant_identity(
        item, year, paper, subquestion, path_year, path_paper
    )
    text = str(item.get("variant_question") or item.get("problem") or item.get("question") or "").strip()
    expected = str(item.get("expected_answer") or item.get("expected") or "").strip()
    if (
        problem is not None
        and identity in ("YEAR_SCOPED_BY_FILENAME", "YEAR_SCOPED_BY_ITEM_METADATA")
        and item.get("skill_id") != problem.skill_id
    ):
        identity, identity_reason = "IDENTITY_MISMATCH", "skill_id_mismatch"
    if not text:
        math_result = {"status": "NOT_VERIFIABLE", "reason": "variant_question_missing"}
    elif not expected:
        math_result = {"status": "NOT_VERIFIABLE", "reason": "variant_expected_answer_missing"}
    independent_answer = _computed_answer_text(math_result, expected)
    tutor_answer_check = None
    if math_result.get("status") == "VALIDATED" and independent_answer is not None:
        tutor_answer_check = grade_answer(independent_answer, expected).kind.value == "match"
    demonstration = str(item.get("demonstration") or "\n".join(item.get("steps") or [])).strip()
    scheme = item.get("step_scheme")
    if not demonstration:
        demonstration_status = "NOT_VERIFIED"
        marking_status = "NOT_VERIFIED"
    elif isinstance(scheme, list) and scheme:
        try:
            marked = grade_steps_inline(scheme, demonstration.splitlines())
            demonstration_status = "VALIDATED" if marked.get("total_marks", 0) > 0 and marked.get("awarded_marks") == marked.get("total_marks") else "FAIL"
            marking_status = "VALIDATED" if demonstration_status == "VALIDATED" else "FAIL"
        except Exception as exc:
            demonstration_status = marking_status = "NOT_VERIFIED"
            demonstration_reason = f"step_grader_error:{type(exc).__name__}"
        else:
            demonstration_reason = "step_scheme_awarded_full_marks" if demonstration_status == "VALIDATED" else "demonstration_did_not_receive_full_marks"
    else:
        demonstration_status = "NOT_VERIFIED"
        marking_status = "NOT_VERIFIED"
        demonstration_reason = "variant_has_no_machine_readable_step_scheme"
    return {
        "identity_status": identity,
        "identity_reason": identity_reason,
        "question_fidelity_status": "NOT_VERIFIED" if identity == "YEAR_IDENTITY_UNVERIFIED" else ("PASS" if identity in ("YEAR_SCOPED_BY_FILENAME", "YEAR_SCOPED_BY_ITEM_METADATA") else "FAIL"),
        "mathematics": math_result,
        "independent_computed_answer": independent_answer,
        "tutor_answer_comparator_agrees": tutor_answer_check,
        "tutor_answer_comparator_status": (
            "NOT_VERIFIED" if tutor_answer_check is None else "PASS" if tutor_answer_check else "FAIL"
        ),
        "demonstration_status": demonstration_status,
        "marking_status": marking_status,
        "demonstration_reason": locals().get("demonstration_reason", "no_step_scheme"),
    }


def _best_incomplete_response(step_scheme: list[dict[str, Any]]):
    """Build a real partial response, excluding duplicated forms and checking its score."""
    groups: dict[str, list[dict[str, Any]]] = defaultdict(list)
    for step in step_scheme or []:
        groups[str(step.get("method_group") or "A")].append(step)
    group = max(groups.values(), key=lambda value: sum(int(step.get("marks", 0)) for step in value), default=[])
    forms = []
    for step in group:
        candidates = step.get("forms") or []
        if candidates:
            form = str(candidates[0])
            if form not in forms:
                forms.append(form)
    # Repeated forms can satisfy multiple memo criteria. Keep shortening until
    # the actual step grader confirms the response is incomplete.
    for cutoff in range(len(forms) - 1, 0, -1):
        lines = forms[:cutoff]
        result = grade_steps_inline(step_scheme, lines)
        if result.get("total_marks", 0) > 0 and result.get("awarded_marks", 0) < result.get("total_marks", 0):
            return lines, result
    return None, None


def _pool_files() -> list[dict[str, Any]]:
    pools = []
    for path in sorted(POOL_DIR.glob("*_pool.json")):
        canonical = re.fullmatch(r"(\d{4})_(P[12])_Q(.+)_pool", path.stem)
        legacy_year = re.fullmatch(r"(\d{4})_(.+)_pool", path.stem)
        generic = re.fullmatch(r"(.+)_pool", path.stem)
        if canonical:
            path_year, path_paper, sub = int(canonical.group(1)), canonical.group(2), canonical.group(3)
        elif legacy_year:
            path_year, path_paper, sub = int(legacy_year.group(1)), None, legacy_year.group(2)
        elif generic:
            path_year, path_paper, sub = None, None, generic.group(1)
        else:
            continue
        data = _read_json(path)
        items = data.get("variants", []) if isinstance(data, dict) else data
        if not isinstance(items, list):
            items = []
        pools.append({
            "path": path, "path_year": path_year, "path_paper": path_paper,
            "subquestion": sub, "items": items,
        })
    return pools


def _validate_all_pools(years: list[int], paper: str) -> dict[str, Any]:
    details = []
    year_counts: dict[int, Counter] = {year: Counter() for year in years}
    year_failure_counts: dict[int, int] = {year: 0 for year in years}
    year_unverified_counts: dict[int, int] = {year: 0 for year in years}
    failures: list[dict[str, Any]] = []
    unverified_items: list[dict[str, Any]] = []
    failure_total = 0
    unverified_total = 0
    generic_totals = Counter()
    problems_by_id = {
        problem.problem_id: problem
        for year in years
        for problem in load_year_questions(year, paper=paper)
    }
    for pool in _pool_files():
        path_year = pool["path_year"]
        path_paper = pool.get("path_paper")
        if path_year is not None and path_year not in years:
            continue
        if path_paper is not None and path_paper != paper:
            continue
        if path_year is None:
            # Generic pools are tested for mathematical integrity, but never
            # assigned to a paper year without item-level provenance.
            scope_year = None
        else:
            scope_year = path_year
        result_counts = Counter()
        package_counts = Counter()
        seen_text = Counter()
        variant_test_cases = Counter()
        for index, item in enumerate(pool["items"], 1):
            if not isinstance(item, dict):
                validation = {"status": "INVALID", "reason": "variant_entry_not_object"}
                identity, identity_error = "IDENTITY_UNVERIFIED", "variant_entry_not_object"
                package = {"mathematics": validation, "demonstration_status": "NOT_VERIFIED", "marking_status": "NOT_VERIFIED"}
            else:
                qid = f"{scope_year}_{paper}_Q{pool['subquestion']}" if scope_year is not None else ""
                package = _validate_variant_package(
                    item, year=scope_year, paper=paper, subquestion=pool["subquestion"],
                    path_year=path_year, path_paper=path_paper,
                    problem=problems_by_id.get(qid),
                )
                validation = package["mathematics"]
                identity, identity_error = package["identity_status"], package["identity_reason"]
                question_text = str(item.get("variant_question") or item.get("problem") or item.get("question") or "")
                seen_text[re.sub(r"\s+", "", question_text.lower())] += 1
                if validation["status"] == "VALIDATED":
                    expected = str(item.get("expected_answer") or item.get("expected") or "")
                    if package.get("tutor_answer_comparator_agrees"):
                        variant_test_cases["correct_answer_smoke"] += 1
                    else:
                        variant_test_cases["correct_answer_not_verified_by_tutor_comparator"] += 1
                    scheme = item.get("step_scheme") or []
                    demo = str(item.get("demonstration") or "\n".join(item.get("steps") or ""))
                    if scheme:
                        full = grade_steps_inline(scheme, demo.splitlines())
                        if full["awarded_marks"] == full["total_marks"] and full["total_marks"] > 0:
                            variant_test_cases["demonstration_full_mark"] += 1
                        else:
                            validation["step_scheme_failure"] = {
                                "awarded": full["awarded_marks"], "total": full["total_marks"]
                            }
                        variant_test_cases["partial_response_attempted"] += 1
                        partial_lines, partial_result = _best_incomplete_response(scheme)
                        if partial_result is not None:
                            variant_test_cases["partial_response_below_full"] += 1
                        else:
                            variant_test_cases["partial_response_not_constructible"] += 1
                    else:
                        variant_test_cases["marking_scheme_missing"] += 1
                    variant_test_cases["incorrect_or_uncertain_response_attempted"] += 1
                    if identity == "YEAR_IDENTITY_UNVERIFIED":
                        variant_test_cases["identity_not_counted_as_paper_test"] += 1
            if identity_error:
                validation["identity_reason"] = identity_error
            result_counts[validation["status"]] += 1
            package_counts[f"identity_{identity}"] += 1
            package_counts[f"answer_comparator_{package.get('tutor_answer_comparator_status', 'NOT_VERIFIED')}"] += 1
            package_counts[f"demonstration_{package.get('demonstration_status', 'NOT_VERIFIED')}"] += 1
            package_counts[f"marking_{package.get('marking_status', 'NOT_VERIFIED')}"] += 1
            identity_verified = identity in ("YEAR_SCOPED_BY_FILENAME", "YEAR_SCOPED_BY_ITEM_METADATA")
            if identity_verified and scope_year is not None:
                year_counts[scope_year][validation["status"]] += 1
            elif identity_verified:
                # An item in an unattributed filename is still not assigned to
                # a selected paper run; keep its math result in generic totals.
                generic_totals[validation["status"]] += 1
            else:
                generic_totals[validation["status"]] += 1

            if identity == "YEAR_IDENTITY_UNVERIFIED" or validation["status"] == "NOT_VERIFIABLE":
                unverified_total += 1
                if scope_year is not None:
                    year_unverified_counts[scope_year] += 1
                if len(unverified_items) < 200:
                    unverified_items.append({
                        "pool_file": str(pool["path"].relative_to(ROOT)),
                        "variant_index": index,
                        "variant_id": item.get("variant_id") if isinstance(item, dict) else None,
                        "year_scope": scope_year,
                        "identity_status": identity,
                        **package,
                    })
            elif validation["status"] == "INVALID" or identity == "IDENTITY_MISMATCH":
                failure_total += 1
                if scope_year is not None:
                    year_failure_counts[scope_year] += 1
                if len(failures) < 200:
                    failures.append({
                        "pool_file": str(pool["path"].relative_to(ROOT)),
                        "variant_index": index,
                        "variant_id": item.get("variant_id") if isinstance(item, dict) else None,
                        "year_scope": scope_year,
                        "identity_status": identity,
                        **package,
                    })
            elif identity_verified and (package.get("marking_status") == "FAIL" or package.get("demonstration_status") == "FAIL"):
                failure_total += 1
                if scope_year is not None:
                    year_failure_counts[scope_year] += 1
                if len(failures) < 200:
                    failures.append({
                        "pool_file": str(pool["path"].relative_to(ROOT)),
                        "variant_index": index,
                        "variant_id": item.get("variant_id"),
                        "year_scope": scope_year,
                        "status": "WORKED_SOLUTION_OR_MARKING_FAIL",
                        **package,
                    })
            elif identity_verified and package.get("tutor_answer_comparator_status") == "FAIL":
                failure_total += 1
                if scope_year is not None:
                    year_failure_counts[scope_year] += 1
                if len(failures) < 200:
                    failures.append({
                        "pool_file": str(pool["path"].relative_to(ROOT)),
                        "variant_index": index,
                        "variant_id": item.get("variant_id") if isinstance(item, dict) else None,
                        "year_scope": scope_year,
                        "status": "TUTOR_ANSWER_COMPARATOR_DISAGREES_WITH_INDEPENDENT_MATH",
                        **package,
                    })
        duplicate_entries = sum(count-1 for count in seen_text.values() if count > 1)
        row = {
            "pool_file": str(pool["path"].relative_to(ROOT)),
            "year_scope": scope_year,
            "subquestion": pool["subquestion"],
            "variant_count": len(pool["items"]),
            "math_validation_counts": dict(result_counts),
            "artifact_validation_counts": dict(package_counts),
            "duplicate_question_entries": duplicate_entries,
            "response_test_counts": dict(variant_test_cases),
        }
        details.append(row)
    return {
        "pools": details,
        "year_specific_totals": {str(year): dict(counts) for year, counts in year_counts.items()},
        "year_specific_failure_totals": {str(year): count for year, count in year_failure_counts.items()},
        "year_specific_unverified_totals": {str(year): count for year, count in year_unverified_counts.items()},
        "unattributed_generic_pool_totals": dict(generic_totals),
        "variant_validation_failures": failures,
        "variant_validation_failure_total": failure_total,
        "variant_validation_unverified": unverified_items,
        "variant_validation_unverified_total": unverified_total,
        "failure_sample_limit": 200,
    }


def _validate_playbook_variants(years: list[int], paper: str) -> dict[str, Any]:
    """Audit embedded examples without treating unsupported examples as passes."""
    problems = {
        problem.problem_id: problem
        for year in years
        for problem in load_year_questions(year, paper=paper)
    }
    records = []
    counts: dict[str, Counter] = {str(year): Counter() for year in years}
    for year in years:
        for path in sorted(PLAYBOOK_DIR.glob(f"{year}_{paper}_Q*.json")):
            payload = _read_json(path)
            if not isinstance(payload, dict) or not isinstance(payload.get("subquestions"), dict):
                records.append({"year": year, "file": path.name, "status": "INVALID", "reason": "malformed_playbook"})
                counts[str(year)]["INVALID"] += 1
                continue
            for subquestion, entry in payload["subquestions"].items():
                if not isinstance(entry, dict) or not entry.get("variant_question"):
                    continue
                qid = f"{year}_{paper}_Q{subquestion}"
                problem = problems.get(qid)
                item = {
                    **entry,
                    "expected": entry.get("expected_answer") or entry.get("expected") or "",
                    "source_year": year,
                    "source_paper": paper,
                    "source_subquestion": subquestion,
                    "source_question_id": qid,
                }
                package = _validate_variant_package(
                    item, year=year, paper=paper, subquestion=subquestion,
                    path_year=year, problem=problem,
                )
                math_status = package["mathematics"].get("status", "NOT_VERIFIABLE")
                counts[str(year)][math_status] += 1
                records.append({
                    "year": year,
                    "question_id": qid,
                    "playbook_file": path.name,
                    "mathematics": package["mathematics"],
                    "identity_status": package["identity_status"],
                    "demonstration_status": package["demonstration_status"],
                    "marking_status": package["marking_status"],
                    "status": math_status,
                })
    return {"counts_by_year": {year: dict(count) for year, count in counts.items()}, "examples": records}


def _store_attempt(store, learner_id: str, session_id: str, question_id: str,
                   skill_id: str, response: str, case_id: str, year: int,
                   paper: str, category: str, evidence: dict[str, Any],
                   diagnosis_result=None) -> bool:
    store.load_learner(learner_id)
    store.start_session(learner_id, skill_id or "unknown", session_id=session_id)
    attempt_id = f"whole-paper-{year}-{paper}-{case_id}"
    saved = store.save_attempt(
        session_id=session_id, learner_id=learner_id, skill_id=skill_id or "unknown",
        response=response,
        diagnosis_rule_id=getattr(diagnosis_result, "rule_id", "") or "",
        misconception_id=getattr(diagnosis_result, "misconception_id", None),
        hint_level=None,
        error_type=getattr(getattr(diagnosis_result, "error_type", None), "value", "unknown"),
        evidence={
            "whole_paper_quality_gate": {
                "year": year, "paper": paper, "case_id": case_id,
                "category": category, **evidence,
            }
        }, question_id=question_id, provenance="synthetic", attempt_id=attempt_id,
    )
    return saved == attempt_id and store.get_attempt_provenance(attempt_id) == "synthetic"


def _run_paper_smokes(year: int, paper: str, inventory: dict[str, Any], store) -> dict[str, Any]:
    from .diagnosis import diagnose
    problems = {problem.problem_id: problem for problem in load_year_questions(year, paper=paper)}
    counters = Counter()
    per_question: dict[str, Counter] = defaultdict(Counter)
    false_diagnoses = []
    number = 0
    for row in inventory["subquestions"]:
        problem = problems[row["question_id"]]
        cases = [
            ("answer_key_smoke", problem.expected_answer),
            ("insufficient_working_control", "I don't know yet"),
        ]
        for category, response in cases:
            number += 1
            result = grade_answer(response, problem.expected_answer)
            diagnosis = diagnose(
                problem.skill_id, response, problem.expected_answer,
                prompt=problem.prompt, question_id=problem.problem_id,
                learner_lines=[response],
            )
            if category == "answer_key_smoke":
                counters["answer_key_cases"] += 1
                per_question[problem.problem_id]["answer_key_cases"] += 1
                if result.kind.value == "match":
                    counters["answer_key_matches"] += 1
                else:
                    counters["answer_key_failures"] += 1
            else:
                counters["uncertainty_control_cases"] += 1
                per_question[problem.problem_id]["uncertainty_control_cases"] += 1
                if result.kind.value != "match":
                    counters["uncertainty_controls_rejected"] += 1
                if diagnosis.misconception_id:
                    false_diagnoses.append({
                        "question_id": problem.problem_id,
                        "response": response,
                        "misconception_id": diagnosis.misconception_id,
                        "rule_id": diagnosis.rule_id,
                    })
            evidence_ok = _store_attempt(
                store, f"Learner-WP-{year}-{number:04d}",
                f"session-wp-{year}-{paper}-{number:04d}", problem.problem_id,
                problem.skill_id, response, f"answer-smoke-{number:04d}",
                year, paper, category,
                {"answer_key_echo": category == "answer_key_smoke", "response_was_worked": False},
                diagnosis_result=diagnosis,
            )
            counters["synthetic_store_integrity_passes" if evidence_ok else "synthetic_store_integrity_failures"] += 1
            per_question[problem.problem_id]["attempts"] += 1
    return {
        "scenario_count": number,
        "scope": "answer-key echo and insufficient-working controls; not full marking scenarios",
        "counts": dict(counters),
        "per_question": {qid: dict(counts) for qid, counts in per_question.items()},
        "unsupported_diagnosis_controls": false_diagnoses,
        "independent_math_validation": False,
    }


def _run_exact_variant_scenarios(year: int, paper: str, store, *, only_subquestions: set[str] | None = None) -> dict[str, Any]:
    """Exercise every year-scoped variant through grading, diagnosis and delivery APIs."""
    from dataclasses import replace
    from .variant_assessment import assess_variant
    from . import teaching_objectives
    from .drill import record_teaching_objective_delivery
    teaching_objectives._CACHE = None
    problems = {problem.problem_id: problem for problem in load_year_questions(year, paper=paper)}
    counts = Counter()
    per_question: dict[str, Counter] = defaultdict(Counter)
    failures = []
    case_number = 0
    for path in sorted(POOL_DIR.glob(f"{year}_*_pool.json")):
        canonical = re.fullmatch(rf"{year}_(P[12])_Q(.+)_pool", path.stem)
        legacy = re.fullmatch(rf"{year}_(.+)_pool", path.stem)
        if canonical:
            path_paper, sub = canonical.group(1), canonical.group(2)
            if path_paper != paper:
                continue
        elif legacy:
            path_paper, sub = None, legacy.group(1)
        else:
            continue
        if only_subquestions is not None and sub not in only_subquestions:
            continue
        qid = f"{year}_{paper}_Q{sub}"
        problem = problems.get(qid)
        if problem is None:
            counts["pool_entries_not_in_loaded_paper"] += len(_read_json(path) or [])
            continue
        data = _read_json(path)
        items = data.get("variants", []) if isinstance(data, dict) else data
        if not isinstance(items, list):
            failures.append({"pool_file": path.name, "status": "INVALID_POOL_FORMAT"})
            continue
        for index, item in enumerate(items, 1):
            if not isinstance(item, dict):
                counts["invalid_variant_entries"] += 1
                continue
            package = _validate_variant_package(
                item, year=year, paper=paper, subquestion=sub,
                path_year=year, path_paper=path_paper, problem=problem,
            )
            validation = package["mathematics"]
            identity, identity_reason = package["identity_status"], package["identity_reason"]
            if identity not in ("YEAR_SCOPED_BY_FILENAME", "YEAR_SCOPED_BY_ITEM_METADATA"):
                counts["variant_identity_not_tested"] += 1
                if identity == "YEAR_IDENTITY_UNVERIFIED":
                    counts["variant_identity_unverified"] += 1
                    continue
                if len(failures) < 100:
                    failures.append({"pool_file": path.name, "variant_id": item.get("variant_id"),
                                     "math_validation": validation, "identity": identity,
                                     "identity_reason": identity_reason})
                continue
            expected = str(item.get("expected_answer") or item.get("expected") or "").strip()
            question_text = str(item.get("variant_question") or item.get("problem") or item.get("question") or "").strip()
            if not expected or not question_text:
                counts["variants_without_expected_answer"] += 1
                continue
            variant_problem = replace(problem, prompt=question_text, expected_answer=expected)
            scheme = item.get("step_scheme") if isinstance(item.get("step_scheme"), list) else []
            demo = str(item.get("demonstration") or "\n".join(item.get("steps") or []))
            correct_response = package.get("independent_computed_answer") or expected
            response_cases = [("correct_answer", correct_response, [correct_response], None)]
            alternative_lines = [
                str(line).strip()
                for line in item.get("alternative_working", [])
                if str(line).strip()
            ]
            if len(alternative_lines) >= 2:
                response_cases.append((
                    "valid_alternative", "\n".join(alternative_lines),
                    alternative_lines, None,
                ))
            else:
                counts["variants_without_alternative_working"] += 1
            if scheme:
                partial_lines, _ = _best_incomplete_response(scheme)
                if partial_lines:
                    response_cases.append(("partial_method", "\n".join(partial_lines), partial_lines, None))
                else:
                    # A one-mark scheme may have no positive-mark prefix. Use
                    # a valid intermediate line from the worked solution as an
                    # incomplete response and report its actual score (often
                    # 0/1) instead of omitting the partial-working case.
                    demo_lines = [line.strip() for line in demo.splitlines() if line.strip()]
                    candidate_sources = [
                        [str(line).strip() for line in item.get("alternative_working", []) if str(line).strip()],
                        demo_lines,
                    ]
                    best_partial = None
                    best_award = -1
                    for source_lines in candidate_sources:
                        for cutoff in range(len(source_lines) - 1, 0, -1):
                            candidate = source_lines[:cutoff]
                            result = grade_steps_inline(scheme, candidate)
                            if (
                                result.get("total_marks", 0) > 0
                                and result.get("awarded_marks", 0) < result.get("total_marks", 0)
                                and result.get("awarded_marks", 0) > best_award
                            ):
                                best_partial = candidate
                                best_award = result.get("awarded_marks", 0)
                    partial_lines = best_partial or []
                    if partial_lines:
                        response_cases.append(("partial_method", "\n".join(partial_lines), partial_lines, None))
                        if best_award == 0:
                            counts["partial_response_has_no_positive_mark_prefix"] += 1
                    else:
                        counts["partial_response_not_constructible_from_scheme"] += 1
            elif demo:
                demo_lines = [line.strip() for line in demo.splitlines() if line.strip()]
                if len(demo_lines) > 1:
                    partial_lines = demo_lines[:max(1, len(demo_lines) // 2)]
                    response_cases.append(("partial_work_unscored", "\n".join(partial_lines), partial_lines, None))
                    counts["partial_marking_not_verifiable_no_machine_scheme"] += 1
            wrong_final = _perturbed_answer(expected)
            response_cases.extend([
                ("incorrect_final_only", wrong_final, [wrong_final], None),
                ("ambiguous", "I don't know yet", ["I don't know yet"], None),
            ])
            for example in item.get("misconception_examples") or []:
                lines = [str(line).strip() for line in example.get("working", []) if str(line).strip()]
                expected_mid = str(example.get("expected_misconception_id") or example.get("misconception_id") or "").strip()
                if len(lines) < 2 or not expected_mid:
                    counts["invalid_supported_misconception_fixtures"] += 1
                    failures.append({
                        "question_id": qid, "pool_file": path.name,
                        "variant_id": item.get("variant_id"),
                        "status": "SUPPORTED_MISCONCEPTION_FIXTURE_INCOMPLETE",
                    })
                    continue
                response_cases.append(("supported_misconception", "\n".join(lines), lines, expected_mid))
            for category, response, lines, expected_mid in response_cases:
                case_number += 1
                # Partial working is assessed by its step scheme below, not by
                # comparing the whole derivation with a final-answer parser.
                # In particular, f''(x) notation can look like a string call to
                # Python's generated-expression parser when passed as a final answer.
                assessment = assess_variant(problem, item, lines)
                answer_result = (
                    None if category in {"partial_method", "partial_work_unscored"}
                    else assessment.answer
                )
                alternative_marking = None
                alternative_verified_by_steps = False
                if category == "valid_alternative" and scheme:
                    alternative_marking = assessment.marking
                    alternative_verified_by_steps = (
                        alternative_marking.get("total_marks", 0) > 0
                        and alternative_marking.get("awarded_marks") == alternative_marking.get("total_marks")
                    )
                diagnosis = assessment.diagnosis
                response_is_correct = (
                    answer_result is not None and answer_result.kind.value == "match"
                    or (category == "valid_alternative" and validation.get("status") == "VALIDATED" and alternative_verified_by_steps)
                )
                if category in {"correct_answer", "valid_alternative"} and response_is_correct:
                    if diagnosis.misconception_id is None:
                        counts[f"{category}_not_misdiagnosed"] += 1
                        per_question[qid][f"{category}_not_misdiagnosed"] += 1
                    else:
                        failures.append({
                            "question_id": qid,
                            "pool_file": path.name,
                            "variant_index": index,
                            "variant_id": item.get("variant_id"),
                            "status": "CORRECT_OR_EQUIVALENT_VARIANT_FALSE_DIAGNOSIS",
                            "response_category": category,
                            "misconception_id": diagnosis.misconception_id,
                            "response": response,
                        })
                if category == "correct_answer":
                    counts["correct_answer_cases"] += 1
                    counts[f"correct_answer_math_{validation['status']}"] += 1
                    per_question[qid][f"correct_answer_math_{validation['status']}"] += 1
                    if validation["status"] != "VALIDATED":
                        counts["correct_answer_math_not_independently_verified"] += 1
                    elif answer_result.kind.value == "match":
                        counts["correct_answers_accepted"] += 1
                        per_question[qid]["correct_answers_accepted"] += 1
                    else:
                        counts["correct_answer_marking_rejections"] += 1
                        per_question[qid]["correct_answer_marking_rejections"] += 1
                        failures.append({
                            "question_id": qid,
                            "pool_file": path.name,
                            "variant_index": index,
                            "variant_id": item.get("variant_id"),
                            "status": "TUTOR_REJECTED_INDEPENDENTLY_VALIDATED_ANSWER",
                            "expected_answer": expected,
                            "independent_answer": correct_response,
                            "variant_question": question_text,
                        })
                    if scheme and demo:
                        full = grade_steps_inline(scheme, demo.splitlines())
                        counts["demonstration_marking_checks"] += 1
                        if full["awarded_marks"] == full["total_marks"]:
                            counts["demonstrations_full_mark"] += 1
                        else:
                            failures.append({
                                "pool_file": path.name, "variant_id": item.get("variant_id"),
                                "status": "DEMONSTRATION_NOT_FULL_MARKS",
                                "awarded": full["awarded_marks"], "total": full["total_marks"],
                            })
                elif category == "valid_alternative":
                    counts["valid_alternative_cases"] += 1
                    per_question[qid]["valid_alternative_cases"] += 1
                    if validation["status"] == "VALIDATED" and (answer_result.kind.value == "match" or alternative_verified_by_steps):
                        counts["valid_alternatives_accepted"] += 1
                        per_question[qid]["valid_alternatives_accepted"] += 1
                        if answer_result.kind.value != "match" and alternative_verified_by_steps:
                            counts["valid_alternatives_accepted_by_memo_steps"] += 1
                            per_question[qid]["valid_alternatives_accepted_by_memo_steps"] += 1
                    else:
                        counts["valid_alternative_rejections"] += 1
                        failures.append({
                            "question_id": qid, "pool_file": path.name,
                            "variant_id": item.get("variant_id"),
                            "status": "TUTOR_REJECTED_VALID_ALTERNATIVE",
                            "expected_answer": expected, "response": response,
                        })
                    if scheme:
                        alternative_marking = alternative_marking or grade_steps_inline(scheme, lines)
                        if alternative_marking["awarded_marks"] == alternative_marking["total_marks"]:
                            counts["valid_alternative_full_marks"] += 1
                            per_question[qid]["valid_alternative_full_marks"] += 1
                        else:
                            counts["valid_alternative_marking_rejections"] += 1
                            failures.append({
                                "question_id": qid, "pool_file": path.name,
                                "variant_id": item.get("variant_id"),
                                "status": "VALID_ALTERNATIVE_NOT_FULL_MARKS",
                                "awarded": alternative_marking["awarded_marks"],
                                "total": alternative_marking["total_marks"],
                                "response": lines,
                            })
                elif category == "supported_misconception":
                    counts["supported_misconception_cases"] += 1
                    per_question[qid]["supported_misconception_cases"] += 1
                    memo_incomplete = False
                    if scheme:
                        supported_marking = assessment.marking
                        memo_incomplete = supported_marking.get("awarded_marks", 0) < supported_marking.get("total_marks", 0)
                    if (
                        diagnosis.misconception_id == expected_mid
                        and (answer_result.kind.value != "match" or memo_incomplete)
                    ):
                        counts["supported_misconceptions_recognized"] += 1
                        per_question[qid]["supported_misconceptions_recognized"] += 1
                    else:
                        counts["supported_misconception_failures"] += 1
                        failures.append({
                            "question_id": qid,
                            "pool_file": path.name,
                            "variant_index": index,
                            "variant_id": item.get("variant_id"),
                            "status": "SUPPORTED_MISCONCEPTION_NOT_CORRECTLY_RECOGNIZED",
                            "expected_misconception_id": expected_mid,
                            "actual_misconception_id": diagnosis.misconception_id,
                            "answer_match_status": answer_result.kind.value,
                            "learner_lines": lines,
                        })
                elif category in ("partial_method", "partial_work_unscored"):
                    counts["partial_method_cases"] += 1
                    per_question[qid]["partial_method_cases"] += 1
                    if category == "partial_work_unscored":
                        counts["partial_response_marking_not_verified"] += 1
                        per_question[qid]["partial_response_marking_not_verified"] += 1
                    else:
                        result = assessment.marking
                        if result["awarded_marks"] < result["total_marks"]:
                            counts["partial_method_below_full"] += 1
                            per_question[qid]["partial_method_below_full"] += 1
                        else:
                            per_question[qid]["partial_method_full_mark_failures"] += 1
                            failures.append({
                                "question_id": qid,
                                "pool_file": path.name,
                                "variant_index": index,
                                "variant_id": item.get("variant_id"),
                                "status": "PARTIAL_RESPONSE_RECEIVED_FULL_MARKS",
                                "response_category": category,
                                "partial_response_lines": lines,
                                "marks": result,
                                "variant_question": question_text,
                            })
                else:
                    counts["incorrect_or_ambiguous_cases"] += 1
                    per_question[qid]["incorrect_or_ambiguous_cases"] += 1
                    if answer_result.kind.value != "match":
                        counts["incorrect_or_ambiguous_rejected"] += 1
                        per_question[qid]["incorrect_or_ambiguous_rejected"] += 1
                    else:
                        failures.append({
                            "question_id": qid,
                            "pool_file": path.name,
                            "variant_index": index,
                            "variant_id": item.get("variant_id"),
                            "status": "TUTOR_ACCEPTED_INCORRECT_OR_AMBIGUOUS_RESPONSE",
                            "response_category": category,
                            "response": response,
                            "expected_answer": expected,
                            "variant_question": question_text,
                        })
                    if diagnosis.misconception_id is None:
                        counts["unsupported_work_not_misdiagnosed"] += 1
                        per_question[qid]["unsupported_work_not_misdiagnosed"] += 1
                    else:
                        counts["unsupported_work_false_diagnosis"] += 1
                        per_question[qid]["unsupported_work_false_diagnosis"] += 1
                        failures.append({
                            "question_id": qid,
                            "pool_file": path.name,
                            "variant_index": index,
                            "variant_id": item.get("variant_id"),
                            "status": "UNSUPPORTED_DIAGNOSIS_WITHOUT_EVIDENCE",
                            "response_category": category,
                            "response": response,
                            "learner_lines": lines,
                            "variant_question": question_text,
                            "misconception_id": diagnosis.misconception_id,
                        })
                case_id = f"variant-{sub}-{index:03d}-{case_number:05d}-{category}"
                persisted = _store_attempt(
                    store, f"Learner-WP-Variant-{year}-{case_number:05d}",
                    f"session-wp-variant-{year}-{case_number:05d}",
                    qid, variant_problem.skill_id, response,
                    case_id, year, paper, category,
                    {"variant_id": item.get("variant_id") or f"{path.stem}:{index}",
                     "variant_math_validation": validation["reason"],
                     "response_lines": lines, "variant_question": question_text,
                     "expected_misconception_id": expected_mid},
                    diagnosis_result=diagnosis,
                )
                counts["synthetic_attempts_recorded"] += int(persisted)
                counts["synthetic_attempt_record_failures"] += int(not persisted)
                per_question[qid]["scenario_attempts"] += 1
                per_question[qid][category] += 1
                if persisted and diagnosis.misconception_id:
                    objective = teaching_objectives.find_for(diagnosis.misconception_id, question_id=qid)
                    if objective:
                        probe_expected = str((objective.get("lesson", {}).get("probe") or {}).get("expected") or "")
                        with contextlib.redirect_stdout(io.StringIO()):
                            outcome = teaching_objectives.teach(
                                objective,
                                probe_reader=lambda _prompt, answer=probe_expected: answer,
                            )
                        attempt_id = f"whole-paper-{year}-{paper}-{case_id}"
                        delivery_id = record_teaching_objective_delivery(
                            store, attempt_id, objective, outcome,
                            delivery_key=f"whole-paper-variant-{case_id}",
                        )
                        context_row = store.conn.execute(
                            "SELECT context FROM intervention WHERE intervention_id=?", (delivery_id,)
                        ).fetchone() if delivery_id else None
                        delivery_context = json.loads(context_row[0]) if context_row else None
                        valid_delivery = bool(
                            outcome.get("completed") and delivery_id and delivery_context
                            and delivery_context.get("attempt_id") == attempt_id
                            and delivery_context.get("objective_id") == objective.get("objective_id")
                            and delivery_context.get("source_provenance") == "synthetic"
                            and delivery_context.get("version") == store.interventions.content_version(objective)
                        )
                        counts["variant_teaching_delivered_and_linked" if valid_delivery else "variant_teaching_delivery_failures"] += 1
                        per_question[qid]["variant_teaching_delivered_and_linked" if valid_delivery else "variant_teaching_delivery_failures"] += 1
                        counts["variant_teaching_probes_attempted"] += int(bool(outcome.get("probe_attempt")))
                        counts["variant_teaching_probes_correct"] += int(bool(outcome.get("probe_correct")))
                        per_question[qid]["variant_teaching_probes_attempted"] += int(bool(outcome.get("probe_attempt")))
                        per_question[qid]["variant_teaching_probes_correct"] += int(bool(outcome.get("probe_correct")))
    return {
        "scenario_count": case_number,
        "counts": dict(counts),
        "per_question": {qid: dict(value) for qid, value in per_question.items()},
        "failures": failures,
        "failure_count": len(failures),
        "only_year_scoped_pool_entries_counted": True,
        "teaching_is_synthetic_not_effectiveness_evidence": True,
    }


def _run_full_paper_journeys(year: int, paper: str, inventory: dict[str, Any], store, *, target: int, seed: int) -> dict[str, Any]:
    """Run deterministic multi-turn journeys across every loaded subquestion.

    A journey is counted as PASS only when a question-scoped misconception is
    independently validated, diagnosed from working, taught with a persisted
    attempt link, followed by a correct probe and a separately graded exact-
    pool practice response. Missing resources remain CONTENT_BLOCKED.
    """
    from dataclasses import replace
    from .diagnosis import diagnose
    from . import teaching_objectives
    from .drill import record_teaching_objective_delivery
    teaching_objectives._CACHE = None
    problems = {problem.problem_id: problem for problem in load_year_questions(year, paper=paper)}
    question_rows = inventory.get("subquestions", [])
    counts = Counter()
    per_question: dict[str, Counter] = defaultdict(Counter)
    failures: list[dict[str, Any]] = []
    case_evidence: list[dict[str, Any]] = []
    for scenario_number in range(1, max(0, int(target)) + 1):
        row = question_rows[(scenario_number - 1) % len(question_rows)]
        qid = str(row["question_id"])
        problem = problems.get(qid)
        case_id = f"journey-{year}-{paper}-{scenario_number:04d}-{qid}"
        per_question[qid]["journeys_attempted"] += 1
        counts["journeys_attempted"] += 1
        outcome_status = "NOT_VERIFIED"
        reason = ""
        if problem is None or not row.get("prompt_loaded"):
            outcome_status, reason = "CONTENT_BLOCKED", "loaded_question_or_prompt_missing"
        elif not row.get("playbook_entry_available") or not row.get("question_specific_teaching_available"):
            outcome_status, reason = "CONTENT_BLOCKED", "question_specific_playbook_or_teaching_missing"
        elif not row.get("mark_scheme_steps"):
            outcome_status, reason = "CONTENT_BLOCKED", "year_specific_marking_scheme_missing"
        else:
            resolved = verified_pool_path(POOL_DIR, problem)
            if not resolved:
                outcome_status, reason = "CONTENT_BLOCKED", "exact_year_paper_question_variant_pool_missing"
            else:
                pool_path, variants = resolved
                variant_index = ((scenario_number - 1) // max(1, len(question_rows))) % len(variants)
                variant = variants[variant_index]
                subquestion = str(row["subquestion"])
                package = _validate_variant_package(
                    variant, year=year, paper=paper, subquestion=subquestion,
                    path_year=year, path_paper=paper, problem=problem,
                )
                validation = package.get("mathematics", {})
                if package.get("identity_status") not in {"YEAR_SCOPED_BY_FILENAME", "YEAR_SCOPED_BY_ITEM_METADATA"}:
                    outcome_status, reason = "CONTENT_BLOCKED", "variant_identity_not_proven"
                elif validation.get("status") != "VALIDATED" or package.get("demonstration_status") != "VALIDATED" or package.get("marking_status") != "VALIDATED":
                    outcome_status, reason = "NOT_VERIFIED", "variant_math_or_demonstration_not_independently_validated"
                else:
                    examples = variant.get("misconception_examples") or []
                    if not examples:
                        outcome_status, reason = "NOT_VERIFIED", "no_visible_supported_or_hypothesized_working_fixture_for_tutoring_journey"
                    else:
                        example = examples[(scenario_number - 1) % len(examples)]
                        learner_lines = [str(line).strip() for line in example.get("working", []) if str(line).strip()]
                        expected_mid = str(example.get("expected_misconception_id") or "").strip()
                        expected_answer = str(variant.get("expected_answer") or variant.get("expected") or "").strip()
                        question_text = str(variant.get("variant_question") or "").strip()
                        variant_problem = replace(problem, prompt=question_text, expected_answer=expected_answer)
                        response = "\n".join(learner_lines)
                        answer_result = grade_answer(response, expected_answer)
                        diagnosis = diagnose(
                            problem.skill_id, response, expected_answer,
                            prompt=question_text, question_id=qid, learner_lines=learner_lines,
                        )
                        first_attempt_id = f"whole-paper-{year}-{paper}-{case_id}"
                        persisted = _store_attempt(
                            store,
                            f"Learner-WP-Journey-{year}-{scenario_number:04d}",
                            f"session-WP-Journey-{year}-{scenario_number:04d}",
                            qid, problem.skill_id, response, case_id, year, paper,
                            "supported_misconception",
                            {"variant_id": variant.get("variant_id"), "variant_question": question_text,
                             "expected_misconception_id": expected_mid, "scenario_seed": seed,
                             "response_lines": learner_lines},
                            diagnosis_result=diagnosis,
                        )
                        counts["synthetic_attempts_recorded"] += int(persisted)
                        objective = teaching_objectives.find_for(expected_mid, question_id=qid) if expected_mid else None
                        if answer_result.kind.value == "match":
                            outcome_status, reason = "FAIL", "misconception_fixture_matches_expected_answer"
                        elif diagnosis.misconception_id != expected_mid:
                            outcome_status, reason = "FAIL", "supported_working_not_diagnosed_as_expected"
                        elif not persisted:
                            outcome_status, reason = "FAIL", "first_synthetic_attempt_not_persisted"
                        elif objective is None or objective.get("question_id") != qid:
                            outcome_status, reason = "CONTENT_BLOCKED", "question_scoped_teaching_objective_missing"
                        else:
                            probe = (objective.get("lesson", {}).get("probe") or {})
                            probe_expected = str(probe.get("expected") or "").strip()
                            if not probe_expected:
                                outcome_status, reason = "CONTENT_BLOCKED", "teaching_probe_missing"
                            else:
                                with contextlib.redirect_stdout(io.StringIO()):
                                    teaching_outcome = teaching_objectives.teach(
                                        objective,
                                        probe_reader=lambda _prompt, value=probe_expected: value,
                                    )
                                delivery_id = record_teaching_objective_delivery(
                                    store, first_attempt_id, objective, teaching_outcome,
                                    delivery_key=f"whole-paper-journey-{case_id}",
                                )
                                context_row = store.conn.execute(
                                    "SELECT context FROM intervention WHERE intervention_id=?", (delivery_id,)
                                ).fetchone() if delivery_id else None
                                delivery_context = json.loads(context_row[0]) if context_row else None
                                delivery_valid = bool(
                                    teaching_outcome.get("completed") and delivery_context
                                    and delivery_context.get("attempt_id") == first_attempt_id
                                    and delivery_context.get("objective_id") == objective.get("objective_id")
                                    and delivery_context.get("source_provenance") == "synthetic"
                                    and delivery_context.get("version") == store.interventions.content_version(objective)
                                )
                                probe_matches = (
                                    bool(teaching_outcome.get("probe_correct"))
                                    and grade_answer(str(teaching_outcome.get("probe_attempt") or ""), probe_expected).kind.value == "match"
                                )
                                followup_index = (variant_index + 1) % len(variants)
                                followup_variant = variants[followup_index]
                                followup_package = _validate_variant_package(
                                    followup_variant, year=year, paper=paper, subquestion=subquestion,
                                    path_year=year, path_paper=paper, problem=problem,
                                )
                                followup_answer = followup_package.get("independent_computed_answer") or followup_variant.get("expected_answer")
                                followup_expected = str(followup_variant.get("expected_answer") or followup_variant.get("expected") or "")
                                followup_text = str(followup_variant.get("variant_question") or "")
                                followup_grade = grade_answer(str(followup_answer), followup_expected)
                                followup_diagnosis = diagnose(
                                    problem.skill_id, str(followup_answer), followup_expected,
                                    prompt=followup_text, question_id=qid, learner_lines=[str(followup_answer)],
                                )
                                followup_scheme = followup_variant.get("step_scheme") or []
                                followup_demo = str(followup_variant.get("demonstration") or "").splitlines()
                                followup_marks = grade_steps_inline(followup_scheme, followup_demo) if followup_scheme else {"total_marks": 0, "awarded_marks": 0}
                                followup_case_id = f"{case_id}-followup"
                                followup_saved = _store_attempt(
                                    store,
                                    f"Learner-WP-Journey-{year}-{scenario_number:04d}",
                                    f"session-WP-Journey-{year}-{scenario_number:04d}-followup",
                                    qid, problem.skill_id, str(followup_answer),
                                    followup_case_id, year, paper, "follow_up_practice",
                                    {"variant_id": followup_variant.get("variant_id"), "variant_question": followup_text,
                                     "scenario_seed": seed, "response_was_correct": True},
                                    diagnosis_result=followup_diagnosis,
                                )
                                followup_valid = bool(
                                    followup_package.get("mathematics", {}).get("status") == "VALIDATED"
                                    and followup_grade.kind.value == "match"
                                    and followup_diagnosis.misconception_id is None
                                    and followup_scheme
                                    and followup_marks.get("total_marks", 0) > 0
                                    and followup_marks.get("awarded_marks") == followup_marks.get("total_marks")
                                    and followup_saved
                                )
                                if not delivery_valid:
                                    outcome_status, reason = "FAIL", "teaching_delivery_or_attempt_link_invalid"
                                elif not probe_matches:
                                    outcome_status, reason = "FAIL", "probe_answer_not_correctly_assessed"
                                elif not followup_valid:
                                    outcome_status, reason = "FAIL", "follow_up_variant_or_response_not_validated"
                                else:
                                    outcome_status, reason = "PASS", "diagnosis_delivery_probe_and_followup_verified"
                                per_question[qid]["teaching_deliveries"] += int(delivery_valid)
                                per_question[qid]["correct_probes"] += int(probe_matches)
                                per_question[qid]["correct_followups"] += int(followup_valid)
                                counts["teaching_deliveries"] += int(delivery_valid)
                                counts["correct_probes"] += int(probe_matches)
                                counts["correct_followups"] += int(followup_valid)
        per_question[qid][outcome_status.lower()] += 1
        counts[outcome_status.lower()] += 1
        if outcome_status == "PASS":
            per_question[qid]["journeys_passed"] += 1
            counts["journeys_passed"] += 1
        elif outcome_status == "FAIL":
            if len(failures) < 100:
                failures.append({"scenario_id": case_id, "question_id": qid, "status": outcome_status, "reason": reason})
        if len(case_evidence) < 40 or outcome_status == "FAIL":
            case_evidence.append({"scenario_id": case_id, "question_id": qid, "status": outcome_status, "reason": reason})
    question_attempts = {qid: int(value.get("journeys_attempted", 0)) for qid, value in per_question.items()}
    balanced = bool(question_rows) and all(value >= target // len(question_rows) for value in question_attempts.values())
    return {
        "seed": seed,
        "target": target,
        "scenario_count": target,
        "full_scenario_count": int(counts.get("journeys_passed", 0)),
        "target_scenario_count_met": int(counts.get("journeys_passed", 0)) >= target,
        "balanced_question_distribution": balanced,
        "question_distribution": question_attempts,
        "status_counts": {key.upper(): int(counts.get(key, 0)) for key in ("pass", "fail", "content_blocked", "not_verified")},
        "counts": dict(counts),
        "per_question": {qid: dict(value) for qid, value in per_question.items()},
        "failures": failures,
        "failure_count": len(failures),
        "case_evidence_sample": case_evidence,
        "temporary_store_only": True,
        "all_attempts_synthetic": True,
        "teaching_is_synthetic_not_effectiveness_evidence": True,
    }


def _perturbed_answer(expected: str) -> str:
    """Return a deterministic wrong-final-only control by changing one number."""
    matches = list(re.finditer(r"(?<![A-Za-z])[-+]?\d+(?:\.\d+)?", str(expected)))
    if not matches:
        return "999999"
    match = matches[-1]
    try:
        raw = match.group()
        if "." in raw:
            replacement = format(Decimal(raw) + Decimal(1), "f")
        else:
            replacement = str(int(raw) + 1)
    except (InvalidOperation, ValueError, OverflowError):
        return "999999"
    return str(expected)[:match.start()] + replacement + str(expected)[match.end():]


def _objective_smoke_cases() -> list[tuple[int, str, list[str], str]]:
    return [
        (2024, "2024_P1_Q1.1.1", ["x(x-3)=0", "x=3"], "M_2024_P1_Q1_111_MISSING_FACTOR_ROOT"),
        (2024, "2024_P1_Q1.1.2", ["2x^2+1=4x", "2x^2+4x+1=0; b=4"], "M_2024_P1_Q1_112_STANDARD_FORM_SIGN"),
        (2024, "2024_P1_Q1.1.3", ["critical values -1 and 3", "-1<x<3"], "M_2024_P1_Q1_113_INEQUALITY_AS_EQUATION"),
        (2024, "2024_P1_Q1.1.4", ["2^(2x)-2^x+2-32=0", "2^x=-4, so x=-2"], "M_2024_P1_Q1_114_EXPONENT_LAW_OR_INVALID_ROOT"),
        (2024, "2024_P1_Q1.1.5", ["x^2+6x=0", "x=0 or x=-6"], "M_2024_P1_Q1_115_EXTRANEOUS_SURD_ROOT"),
        (2024, "2024_P1_Q1.2", ["solve the quadratic in x", "x=1 or x=3.5; these are the solutions"], "M_2024_P1_Q1_2_OMIT_COORDINATE"),
        (2024, "2024_P1_Q1.3", ["product=(n+1)/2", "n is even"], "M_2024_P1_Q1_3_TELESCOPING_CONCLUSION"),
        (2025, "2025_P1_Q1.1.1", ["x+5=0", "x=5 or x=2"], "M_SIGN_ERROR_READING_ROOT"),
        (2025, "2025_P1_Q1.1.2", ["5x^2+2=-9x", "5x^2-9x+2=0; b=-9"], "M_2025_P1_Q1_112_STANDARD_FORM_ROUNDING"),
        (2025, "2025_P1_Q1.1.3", ["critical values 0 and 1/4", "0<x<1/4"], "M_2025_P1_Q1_113_INTERVALS"),
        (2025, "2025_P1_Q1.1.4", ["k=1/2 or k=4", "these are my answers"], "M_2025_P1_Q1_114_BACK_SUBSTITUTION"),
        (2025, "2025_P1_Q1.1.5", ["1/sqrt(x)+2=1/x", "(1/sqrt(x)+2)^2=(1/sqrt(x))^2"], "M_2025_P1_Q1_115_SURD_SQUARING"),
        (2025, "2025_P1_Q1.2", ["x=y+2", "5xy=x^2"], "M_2025_P1_Q1_2_WORD_RELATIONS"),
        (2025, "2025_P1_Q2.1.2", ["a=8; r=-1/2", "T_n=ar^(n-1)", "T_25=8(-1/2)^25"], "M_2025_P1_Q2_1_2_OFF_BY_ONE_EXPONENT"),
        (2025, "2025_P1_Q3.1", ["T_1=36, T_2=71, T_3=104", "First differences: -35, -33 (using T1-T2 and T2-T3)", "Continue reversed differences to T_5=44"], "M_2025_P1_Q3_1_DIFFERENCE_SIGN"),
        (2025, "2025_P1_Q3.2", ["2a=-2", "2a+b=35"], "M_2025_P1_Q3_2_WRONG_FIRST_DIFFERENCE_INDEX"),
        (2025, "2025_P1_Q3.3", ["n=19", "maximum time=19 seconds"], "M_2025_P1_Q3_3_STOPS_AT_TIME"),
        (2025, "2025_P1_Q3.4", ["n=3 or n=35", "both are answers"], "M_2025_P1_Q3_4_BOTH_ROOTS_NOT_SECOND"),
        (2025, "2025_P1_Q4.1", ["t=log_(1/3)(3)", "3^t=3", "t=1"], "M_2025_P1_Q4_1_RECIPROCAL_LOG"),
        (2025, "2025_P1_Q4.2", ["set y=0", "A=(0;1)"], "M_2025_P1_Q4_2_SWAP_INTERCEPT_COORDINATES"),
        (2025, "2025_P1_Q4.4", ["The asymptote of f^-1 is x=0", "final answer x=0"], "M_2025_P1_Q4_4_WRONG_ASYMPTOTE_VARIABLE"),
        (2025, "2025_P1_Q4.6", ["For x>4", "The requested y-values are x>4"], "M_2025_P1_Q4_6_REPORTS_X_INTERVAL"),
        (2025, "2025_P1_Q5.1", ["g(x)=-4/(x-3)+8", "Domain is all real x; nothing is excluded"], "M_2025_P1_Q5_1_INCLUDES_ASYMPTOTE"),
        (2025, "2025_P1_Q5.2", ["P=(3;8); opens downward", "Range y<8"], "M_2025_P1_Q5_2_EXCLUDES_MAXIMUM"),
        (2025, "2025_P1_Q5.3.1", ["Vertical asymptote x=3; intersection at x=5", "Interval 3<x<5"], "M_2025_P1_Q5_3_1_WRONG_INTERVAL_ENDPOINTS"),
        (2025, "2025_P1_Q5.3.2", ["Critical values x=1 and x=5", "x<1 and x>5"], "M_2025_P1_Q5_3_2_AND_FOR_DISJOINT_INTERVALS"),
        (2025, "2025_P1_Q5.4", ["P=(3;8)", "f(x)=a(x+3)^2+8"], "M_2025_P1_Q5_4_VERTEX_SIGN"),
        (2025, "2025_P1_Q5.5", ["f(x)=0 gives roots -1 and 7", "I used both roots of f for M and T"], "M_2025_P1_Q5_5_USES_PARABOLA_ROOT_FOR_T"),
        (2025, "2025_P1_Q5.6", ["Average gradient PD=-1", "Use that as the tangent gradient"], "M_2025_P1_Q5_6_SECANT_AS_TANGENT_GRADIENT"),
        (2025, "2025_P1_Q6.1", ["Vertical asymptote x=-p", "The x-intercept is (p;0)"], "M_2025_P1_Q6_1_WRONG_INTERCEPT_SIGN"),
        (2025, "2025_P1_Q6.2", ["g(1)=q", "I assume x=1 for the y-axis intersection too"], "M_2025_P1_Q6_2_ASSUMES_OTHER_X_COORDINATE"),
        (2025, "2025_P1_Q6.3", ["The symmetry axis is parallel to g", "Translate g up 1 unit"], "M_2025_P1_Q6_3_WRONG_TRANSLATION_DIRECTION"),
        (2025, "2025_P1_Q7.2", ["There are 24 deposits", "I counted n=23 deposits"], "M_2025_P1_Q7_2_WRONG_DEPOSIT_COUNT"),
        (2025, "2025_P1_Q7.3.1", ["The first three loan payments are missed", "I use the original principal; no interest accrues during those months"], "M_2025_P1_Q7_3_1_OMITS_MISSED_MONTHS"),
        (2025, "2025_P1_Q7.3.2", ["Outstanding balance before final payment is calculated", "Final payment equals the balance; no extra month interest"], "M_2025_P1_Q7_3_2_OMITS_FINAL_MONTH_INTEREST"),
        (2025, "2025_P1_Q8.1", ["f(x+h)=-2(x+h)+3", "f'(x)=lim [f(x+h)-f(x)]/x"], "M_2025_P1_Q8_1_MISSING_H_DENOMINATOR"),
        (2025, "2025_P1_Q8.2.2", ["y=(2x^4+1)/x^2", "y=2x^4+x^-2"], "M_2025_P1_Q8_2_2_INVALID_POWER_REWRITE"),
        (2025, "2025_P1_Q9.1", ["f'(x)=3x^2-16x+5", "x=1/3 or x=5", "E has x=5"], "M_2025_P1_Q9_1_OMITS_STATIONARY_CONDITION"),
        (2025, "2025_P1_Q9.2", ["f''(x)=6x-16<0", "Answer x>8/3"], "M_2025_P1_Q9_2_REVERSES_CONCAVITY_INTERVAL"),
        (2025, "2025_P1_Q9.3", ["x-intercepts are -1,2,7; inflection x=8/3", "Intervals -1<=x<=2 or 8/3<=x<=7"], "M_2025_P1_Q9_3_INCLUDES_ENDPOINTS"),
        (2025, "2025_P1_Q9.4", ["f(x)=-11x+t", "solve f(x)=-11x+t for tangency"], "M_2025_P1_Q9_4_EQUATES_FUNCTION_TO_TANGENT_LINE"),
        (2025, "2025_P1_Q10.1", ["Perimeter = x+h=50", "height=25-x"], "M_2025_P1_Q10_1_OMITS_SECOND_SIDE"),
        (2025, "2025_P1_Q10.2", ["V(x)=0", "I solve for x where the cylinder volume is zero"], "M_2025_P1_Q10_2_SETS_VOLUME_TO_ZERO"),
        (2025, "2025_P1_Q11.1.1", ["I assume e=84", "P(M and J)=P(M)P(J), so the events are independent"], "M_2025_P1_Q11_1_1_ASSUMES_TARGET_VALUE"),
        (2025, "2025_P1_Q11.1.2", ["Female total is 120", "P(energy|female)=72/120"], "M_2025_P1_Q11_1_2_USES_CONDITIONAL_DENOMINATOR"),
        (2025, "2025_P1_Q11.2", ["P(coffee)=1/4*3x+3/4*x", "I reversed the weather weights"], "M_2025_P1_Q11_2_REVERSES_CONDITIONAL_WEIGHTS"),
        (2025, "2025_P1_Q11.3.1", ["n(S)=8!", "I arrange all runners without grouping the adjacent pair"], "M_2025_P1_Q11_3_1_DOES_NOT_BLOCK_ADJACENT_RUNNERS"),
        (2025, "2025_P1_Q11.3.2", ["There are at least two runners between Andrew and Bongi", "I count exactly two runners between them; only one gap"], "M_2025_P1_Q11_3_2_COUNTS_ONE_GAP_ONLY"),
        (2024, "2024_P1_Q7.1", ["i=6.8/400", "n=16", "A=5000(1+6.8/400)^16"], "M_FIN_COMPOUND_FREQUENCY"),
        (2025, "2025_P1_Q7.1", ["P=40000; i=0.078; n=5", "A=P(1+i*n)"], "M_FIN_SIMPLE_VS_COMPOUND"),
        (2025, "2025_P1_Q7.1", ["A=40000", "P=A(1+0.078)^5"], "M_FIN_AMOUNT_ROLE_SWAP"),
        (2024, "2024_P1_Q2.1.1", ["T_20=7+19(5)=102", "T_20=102"], "M_SEQ_TERM_VS_SUM"),
        (2024, "2024_P1_Q2.1.2", ["T_75-T_20=398-102", "The difference is 296"], "M_SEQ_TERM_VS_SUM"),
        (2024, "2024_P1_Q2.1.2", ["sum_(k=1)^55(5k+2)=13310", "This uses 55 added terms"], "M_2024_P1_Q2_SIGMA_SHIFT"),
        (2024, "2024_P1_Q2.1.2", ["75-20-1=54", "There are 54 terms"], "M_SEQ_SIGMA_COUNT"),
        (2024, "2024_P1_Q2.2.1", ["D_99=2(99)-1=197", "T_98=9632-197=9435"], "M_2024_P1_Q2_FIRST_DIFFERENCE_INDEX"),
        (2024, "2024_P1_Q2.2.2", ["second difference=2", "2a=2", "a=2"], "M_SEQ_QUAD_SECOND_DIFF"),
        (2024, "2024_P1_Q3.1", ["r_1=6", "r_3=6(1/2)^3=0.75"], "M_2024_P1_Q3_RADIUS_INDEX"),
        (2024, "2024_P1_Q3.2", ["A_1=36pi", "area ratio q_A=1/2", "S_10=36pi(1-(1/2)^10)/(1-1/2)"], "M_2024_P1_Q3_AREA_RATIO"),
        (2024, "2024_P1_Q3.3", ["r_n=6(1/2)^(n-1)", "r_n=3/128", "n=9"], "M_2024_P1_Q3_DIAMETER_RADIUS"),
        (2024, "2024_P1_Q4.1", ["a^2=4/9", "a=-2/3"], "M_2024_P1_Q4_NEGATIVE_BASE"),
        (2024, "2024_P1_Q4.2", ["(2/3)^x>0", "Range: y>0"], "M_2024_P1_Q4_RANGE_SHIFT"),
        (2024, "2024_P1_Q4.3", ["asymptote y=-1", "increasing since the base is below 1"], "M_2024_P1_Q4_GRAPH_DIRECTION"),
        (2024, "2024_P1_Q4.4", ["C=(-3;19/8)", "C'=(-3;19/8)"], "M_2024_P1_Q4_REFLECTION_NOT_SWAPPED"),
        (2024, "2024_P1_Q5.1", ["x=-p=1", "p=1"], "M_2024_P1_Q5_POLE_SIGN"),
        (2024, "2024_P1_Q5.2", ["g(0)=-3", "q=-3"], "M_2024_P1_Q5_CENTRE_ON_SYMMETRY_LINE"),
        (2024, "2024_P1_Q5.3", ["1=a/(0+1)", "a=3"], "M_2024_P1_Q5_Y_INTERCEPT_SIGN"),
        (2024, "2024_P1_Q5.4", ["x-intercept=-1/2", "solution is -1/2<=x<=1"], "M_2024_P1_Q5_POLE_INCLUDED"),
        (2024, "2024_P1_Q5.5", ["h(x)=-f(x)", "I reflect in the x-axis; the range stays the same"], "M_2024_P1_Q5_TRANSFORM_RANGE_CHANGED"),
        (2024, "2024_P1_Q6.1", ["a=-1; b=4", "x=b/(2a)=-2"], "M_2024_P1_Q6_VERTEX_SIGN"),
        (2024, "2024_P1_Q6.2", ["A=(r;0); C=(3;y_C)", "m=(x_C-x_A)/(y_C-y_A)"], "M_2024_P1_Q6_SECANT_SLOPE_REVERSAL"),
        (2024, "2024_P1_Q6.3", ["EH is the vertical distance", "EH=g(x)-f(x)"], "M_2024_P1_Q6_VERTICAL_DISTANCE_ORDER"),
        (2024, "2024_P1_Q6.4", ["k'(x)=g'(x)", "I solved for m using slopes only"], "M_2024_P1_Q6_TANGENCY_POINT_NOT_CHECKED"),
        (2024, "2024_P1_Q8.1.1", ["d/dx(-5x^2)=-5x", "f'(x)=3-5x"], "M_2024_P1_Q8_POWER_RULE_TERM"),
        (2024, "2024_P1_Q8.1.2", ["cube_root(x^7)=x^(7/3)", "g'(x)=-4x^-3-(7/3)x^(7/3)"], "M_2024_P1_Q8_FRACTIONAL_POWER"),
        (2024, "2024_P1_Q8.2", ["m=f'(2)=-2", "y=f'(2)=-2"], "M_2024_P1_Q8_TANGENT_POINT_VALUE"),
        (2024, "2024_P1_Q8.3.1", ["f(x)=-6x^2", "f(x+h)=-6x^2-6h^2"], "M_2024_P1_Q8_FIRST_PRINCIPLES_CANCEL"),
        (2024, "2024_P1_Q8.3.2", ["f(x)=-6x^2", "domain is all real x"], "M_2024_P1_Q8_INVERSE_DOMAIN_UNRESTRICTED"),
        (2024, "2024_P1_Q8.3.3", ["x=-6y^2", "y=+sqrt(-x/6)"], "M_2024_P1_Q8_INVERSE_BRANCH_SIGN"),
        (2024, "2024_P1_Q8.1.1", ["d/dx(-5x^2)=-5x", "f'(x)=3-5x"], "M_2024_P1_Q8_POWER_RULE_TERM"),
        (2024, "2024_P1_Q8.1.2", ["cube_root(x^7)=x^(7/3)", "g'(x)=-4x^-3-(7/3)x^(7/3)"], "M_2024_P1_Q8_FRACTIONAL_POWER"),
        (2024, "2024_P1_Q8.2", ["m=f'(2)=-2", "y=f'(2)=-2"], "M_2024_P1_Q8_TANGENT_POINT_VALUE"),
        (2024, "2024_P1_Q8.3.1", ["f(x)=-6x^2", "f(x+h)=-6x^2-6h^2"], "M_2024_P1_Q8_FIRST_PRINCIPLES_CANCEL"),
        (2024, "2024_P1_Q8.3.2", ["f(x)=-6x^2", "domain is all real x"], "M_2024_P1_Q8_INVERSE_DOMAIN_UNRESTRICTED"),
        (2024, "2024_P1_Q8.3.3", ["x=-6y^2", "y=+sqrt(-x/6)"], "M_2024_P1_Q8_INVERSE_BRANCH_SIGN"),
        (2024, "2024_P1_Q9.1", ["A(1;9) and B(5/2;8) are turning points", "f is increasing for x<1 or x>5/2"], "M_2024_P1_Q9_MONOTONIC_INTERVAL"),
        (2024, "2024_P1_Q9.2", ["Solve f(x)=0", "roots of f are x-intercepts of f' at 1 and 5/2"], "M_2024_P1_Q9_FUNCTION_ROOTS_FOR_DERIVATIVE"),
        (2024, "2024_P1_Q9.3", ["A(1;9), B(5/2;8)", "x=(9+8)/2=17/2"], "M_2024_P1_Q9_INFLECTION_Y_AVERAGE"),
        (2024, "2024_P1_Q9.4", ["A(1;9), B(5/2;8)", "8<k<9"], "M_2024_P1_Q9_VERTICAL_SHIFT_SIGN"),
        (2024, "2024_P1_Q10.1", ["s'(t)=0 gives t=0 or t=6", "Maximum speed occurs at t=6"], "M_2024_P1_Q10_MAX_SPEED_STOP_TIME"),
        (2024, "2024_P1_Q10.2", ["Maximum speed=27 km/h", "distance=maximum speed*6"], "M_2024_P1_Q10_MAX_SPEED_AS_DISTANCE"),
        (2024, "2024_P1_Q11.1", ["MT only=5", "MTG=5"], "M_2024_P1_Q11_PAIR_ONLY_AS_TRIPLE"),
        (2024, "2024_P1_Q11.2", ["Pair-only total=12", "P(at least two)=12/40"], "M_2024_P1_Q11_OMIT_TRIPLE_FOR_AT_LEAST_TWO"),
        (2024, "2024_P1_Q11.3", ["MT only=5", "P(M and T)=5/40"], "M_2024_P1_Q11_PAIR_ONLY_FOR_INTERSECTION"),
        (2025, "2025_P1_Q4.5", ["points (0;1) and (-1;3)", "the inverse curve increases to the right"], "M_2025_P1_Q4_5_GRAPH_SHAPE"),
        (2024, "2024_P1_Q7.2", ["1/2=(1-i)^4", "i=15.91% using compound depreciation"], "M_2024_P1_Q7_SIMPLE_VS_COMPOUND"),
        (2024, "2024_P1_Q7.3.1", ["Total repayments=2300.98*60=138058.80", "Interest=138058.80"], "M_2024_P1_Q7_INTEREST_INCLUDES_PRINCIPAL"),
        (2024, "2024_P1_Q7.3.2", ["balance_before=67804.94", "balance_after_extra=67804.94"], "M_2024_P1_Q7_LUMP_SUM_NOT_SUBTRACTED"),
        (2025, "2025_P1_Q2.1.1", ["The adjacent differences are equated", "T2-T1=T3-T2", "t=5"], "M_SEQ_TYPE_CONFUSION"),
        (2025, "2025_P1_Q2.1.3", ["r=-1/2", "S_n=8(1-(-1/2)^n)/(1-(-1/2))", "I used the finite sum formula for this infinite series"], "M_SEQ_INFINITY"),
        (2025, "2025_P1_Q2.2.1", ["d=4", "Therefore answer=4"], "M_SEQ_ARITH_FORMULA"),
        (2025, "2025_P1_Q2.2.2", ["n=117-k", "T117=467", "k=22"], "M_SEQ_SIGMA_COUNT"),
        (2025, "2025_P1_Q4.3", ["y=log_(1/3)(x)", "x=log_(1/3)(y)", "y=(1/3)^(-x)"], "M_INVERSE_WRONG_BASE"),
        (2025, "2025_P1_Q8.2.1", ["d/dx(-3x^4) = -3x^3", "g'(x) = -3x^3 + 2"], "M_2025_P1_Q8_POWER_COEFFICIENT"),
        (2025, "2025_P1_Q8.2.1", ["d/dx(-3x^4) = -12x^4", "g'(x) = -12x^4 + 2"], "M_2025_P1_Q8_POWER_EXPONENT_NOT_REDUCED"),
        (2024, "2024_P1_Q12.1", ["26! x 10! x 26! x 10!", "Total = 26! x 10! x 26! x 10!"], "M_2024_P1_Q12_FACTORIAL_FOR_CHOICES"),
        (2024, "2024_P1_Q12.2", ["26 x 10 x 19 x 5", "Total = 24 700"], "M_2024_P1_Q12_COUNTING_CONSTRAINTS"),
        (2024, "2024_P1_Q12.3", ["New count = 27 000", "Percentage increase = (27 000 - 15 390) / 27 000 x 100"], "M_2024_P1_Q12_PERCENT_DENOMINATOR"),
    ]


def _run_cli_objective_smokes(
    years: list[int], paper: str, *, only_question_ids: set[str] | None = None,
    probe_mode: str = "correct", include_variant_practice: bool = True,
) -> dict[str, Any]:
    """Exercise the real CLI anchor/teach/delivery code on temporary stores.

    ``probe_mode='confused'`` holds the same question-scoped diagnostic case
    constant but gives an incorrect probe response, so the retry is checked
    after the tutor states the expected probe form. ``include_variant_practice``
    can be disabled for an original-question-only independent holdout.
    """
    import builtins
    import contextlib
    import json as json_module
    import tempfile as tempfile_module
    from .schemas import WorkingStep, WorkingSubmission
    from . import teaching_objectives
    from scripts import cli_tutor

    if probe_mode not in {"correct", "confused"}:
        raise ValueError("probe_mode must be 'correct' or 'confused'")
    teaching_objectives._CACHE = None
    rows = []
    failures = []
    for year, qid, lines, expected_mid in _objective_smoke_cases():
        if year not in years or paper != "P1":
            continue
        if only_question_ids is not None and qid not in only_question_ids:
            continue
        problem = next((p for p in load_year_questions(year, paper=paper) if p.problem_id == qid), None)
        objective = teaching_objectives.find_for(expected_mid, question_id=qid)
        if problem is None or objective is None:
            rows.append({"year": year, "question_id": qid, "status": "CONTENT_BLOCKED", "reason": "problem_or_scoped_objective_missing"})
            continue
        learner_id = f"Learner-WP-CLI-{year}-{len(rows)+1:03d}"
        session_id = f"session-wp-cli-{year}-{len(rows)+1:03d}"
        submission = WorkingSubmission(
            steps=[WorkingStep(index=i, raw_text=line, source="synthetic") for i, line in enumerate(lines, 1)],
            source="synthetic", final_answer=lines[-1],
        )
        rubric = load_steps(question_id=qid).get(qid, [])
        groups: dict[str, list[dict[str, Any]]] = defaultdict(list)
        for step in rubric:
            groups[str(step.get("method_group") or "A")].append(step)
        chosen_method = max(
            groups.values(),
            key=lambda method: sum(int(step.get("marks") or 0) for step in method),
            default=[],
        )
        correct_lines = [
            str((step.get("forms") or [""])[0]).strip()
            for step in chosen_method if step.get("forms")
        ]
        if not correct_lines or correct_lines[-1] != problem.expected_answer:
            correct_lines.append(problem.expected_answer)
        correct_submission = WorkingSubmission(
            steps=[WorkingStep(index=i, raw_text=line, source="synthetic") for i, line in enumerate(correct_lines, 1)],
            source="synthetic", final_answer=problem.expected_answer,
        )
        submissions = iter((submission, correct_submission))
        probe_expected = str(objective.get("lesson", {}).get("probe", {}).get("expected", ""))
        probe_response = probe_expected if probe_mode == "correct" else "I am not sure yet."
        resolved_pool = verified_pool_path(POOL_DIR, problem) if include_variant_practice else None
        exact_pool = resolved_pool[1] if resolved_pool else []
        prepared_pool = cli_tutor._prepare_verified_pool(problem, resolved_pool) if exact_pool else []
        chosen_variant = prepared_pool[0] if prepared_pool else None
        chosen_demo = (chosen_variant or {}).get("demonstration") or ""
        variant_working = [line.strip() for line in chosen_demo.splitlines() if line.strip()]
        cli_inputs = iter((probe_response, *variant_working, "done", "3"))
        output = io.StringIO()
        try:
            with tempfile_module.TemporaryDirectory(prefix=f"methodmarker-whole-cli-{year}-") as temp:
                database = Path(temp) / "learners.sqlite"
                create_fresh_database(database)
                store = open_production_store(database)
                store.load_learner(learner_id)
                store.start_session(learner_id, problem.skill_id, session_id=session_id)
                old_pool = cli_tutor._load_variant_pool_for_problem
                old_collect = cli_tutor.collect_working
                old_plan = cli_tutor._PLAN_RUNNER_OK
                old_input = builtins.input
                try:
                    cli_tutor._load_variant_pool_for_problem = lambda *_args, **_kwargs: ([chosen_variant] if chosen_variant else [])
                    cli_tutor.collect_working = lambda *_args, **_kwargs: next(submissions, correct_submission)
                    cli_tutor._PLAN_RUNNER_OK = False
                    builtins.input = lambda _prompt="": next(cli_inputs)
                    with contextlib.redirect_stdout(output):
                        cli_result = cli_tutor._run_single_anchor(
                            None, store, learner_id, session_id, problem, None,
                            skip_diagram=True, skip_dependencies=True,
                            source_provenance="synthetic",
                        )
                    attempt = store.conn.execute(
                        "SELECT attempt_id, misconception_id FROM attempt WHERE learner_id=? ORDER BY rowid LIMIT 1",
                        (learner_id,),
                    ).fetchone()
                    contexts = [
                        json_module.loads(row[0]) for row in store.conn.execute(
                            "SELECT context FROM intervention WHERE learner_id=?",
                            (learner_id,),
                        ).fetchall()
                    ]
                    delivered = next((item for item in contexts if item.get("objective_id") == objective.get("objective_id")), None)
                    anchor_rows = store.conn.execute(
                        "SELECT attempt_id, misconception_id, response FROM attempt "
                        "WHERE learner_id=? AND question_id=? ORDER BY rowid",
                        (learner_id, qid),
                    ).fetchall()
                    variant_rows = store.conn.execute(
                        "SELECT attempt_id, misconception_id, evidence_json FROM attempt WHERE learner_id=? "
                        "AND question_id LIKE 'VAR_Q%' ORDER BY rowid",
                        (learner_id,),
                    ).fetchall()
                    variant_provenance = [store.get_attempt_provenance(item[0]) for item in variant_rows]
                    variant_full_method = bool(
                        variant_rows and all(
                            item[1] is None
                            and json_module.loads(item[2])["interpretation"].get("full_method") is True
                            for item in variant_rows
                        )
                    )
                    retry_accepted = len(anchor_rows) >= 2 and anchor_rows[1][1] is None
                    retry_final_line = (
                        str(anchor_rows[1][2]).splitlines()[-1].strip()
                        if len(anchor_rows) >= 2 and str(anchor_rows[1][2]).splitlines()
                        else ""
                    )
                    retry_answer_matches = bool(
                        len(anchor_rows) >= 2
                        and grade_answer(retry_final_line, problem.expected_answer).kind.value == "match"
                    )
                    retry_feedback = bool(re.search(
                        r"(?:correct\.|answer correct)", output.getvalue(), re.IGNORECASE
                    ))
                    recorded_probe_correct = bool(
                        delivered and (delivered.get("post_teaching_assessment") or {}).get("correct")
                    )
                    probe_handled = (
                        recorded_probe_correct
                        if probe_mode == "correct"
                        else bool(
                            delivered and not recorded_probe_correct
                            and probe_expected and probe_expected in output.getvalue()
                            and "Try your original question again" in output.getvalue()
                        )
                    )
                    core_ok = bool(
                        attempt and attempt[1] == expected_mid and delivered
                        and delivered.get("attempt_id") == attempt[0]
                        and delivered.get("source_provenance") == "synthetic"
                        and probe_handled
                        and str(delivered.get("version", "")).startswith("sha256:")
                        and objective.get("lesson", {}).get("concept", "")[:80] in output.getvalue()
                    )
                    retry_ok = bool(retry_accepted and retry_answer_matches and retry_feedback)
                    if include_variant_practice:
                        retry_ok = bool(
                            retry_ok and chosen_variant and variant_full_method
                            and all(value == "synthetic" for value in variant_provenance)
                        )
                    else:
                        retry_ok = bool(retry_ok and not variant_rows)
                    retry_step_result = grade_steps(qid, correct_lines) if rubric else None
                    retry_steps_full = bool(
                        retry_step_result
                        and retry_step_result["total_marks"] > 0
                        and retry_step_result["awarded_marks"] == retry_step_result["total_marks"]
                    )
                    retry_ok = retry_ok and retry_steps_full
                    exact_variant_gate_blocked = bool(
                        include_variant_practice and not exact_pool
                    )
                    retry_block_reason = (
                        "official_marking_steps_unavailable" if not rubric
                        else "verified_exact_year_variant_pool_unavailable" if exact_variant_gate_blocked
                        else None
                    )
                    case_status = "FAIL" if not core_ok else (
                        "PASS" if retry_ok else "CONTENT_BLOCKED" if retry_block_reason else "FAIL"
                    )
                    row = {
                        "year": year, "paper": paper, "question_id": qid,
                        "expected_misconception_id": expected_mid,
                        "actual_misconception_id": attempt[1] if attempt else None,
                        "objective_id": objective.get("objective_id"),
                        "delivered": bool(delivered),
                        "attempt_link_matches": bool(delivered and attempt and delivered.get("attempt_id") == attempt[0]),
                        "version_hash_present": bool(delivered and str(delivered.get("version", "")).startswith("sha256:")),
                        "synthetic_provenance": bool(attempt and store.get_attempt_provenance(attempt[0]) == "synthetic" and delivered and delivered.get("source_provenance") == "synthetic"),
                        "probe_correct": recorded_probe_correct,
                        "probe_mode": probe_mode,
                        "probe_response_handled": probe_handled,
                        "retry_attempt_count": len(anchor_rows),
                        "retry_accepted": retry_accepted,
                        "retry_answer_matches": retry_answer_matches,
                        "retry_feedback": retry_feedback,
                        "retry_marked_correct": retry_feedback,
                        "exact_year_variant_available": bool(chosen_variant),
                        "variant_practice_included": include_variant_practice,
                        "variant_attempt_count": len(variant_rows),
                        "variant_full_method": variant_full_method,
                        "variant_attempt_provenance": variant_provenance,
                        "retry_method_lines": correct_lines,
                        "retry_mark_awarded": retry_step_result["awarded_marks"] if retry_step_result else 0,
                        "retry_mark_total": retry_step_result["total_marks"] if retry_step_result else 0,
                        "teaching_delivery_status": "PASS" if core_ok else "FAIL",
                        "retry_status": "PASS" if retry_ok else ("CONTENT_BLOCKED" if retry_block_reason else "FAIL"),
                        "retry_block_reason": retry_block_reason,
                        "cli_result": cli_result,
                        "cli_failure_output": output.getvalue() if case_status == "FAIL" else None,
                        "learner_text_displayed": objective.get("lesson", {}).get("concept", "")[:80] in output.getvalue(),
                        "status": case_status,
                    }
                    rows.append(row)
                    if row["status"] == "FAIL":
                        failures.append(row)
                finally:
                    cli_tutor._load_variant_pool_for_problem = old_pool
                    cli_tutor.collect_working = old_collect
                    cli_tutor._PLAN_RUNNER_OK = old_plan
                    builtins.input = old_input
                    store.close()
        except Exception as exc:
            failure = {"year": year, "paper": paper, "question_id": qid, "status": "FAIL", "reason": f"{type(exc).__name__}:{exc}"}
            rows.append(failure)
            failures.append(failure)
    return {
        "tested_cli_path": "scripts.cli_tutor._run_single_anchor with isolated temporary LearnerStore",
        "top_level_main_executed": False,
        "cases": rows,
        "passed": sum(row.get("status") == "PASS" for row in rows),
        "failed": sum(row.get("status") == "FAIL" for row in rows),
        "content_blocked": sum(row.get("status") == "CONTENT_BLOCKED" for row in rows),
        "failures": failures,
        "content_blocked_cases": [row for row in rows if row.get("status") == "CONTENT_BLOCKED"],
        "production_database_opened": False,
    }


def _paper_variant_selection_audit(year: int, paper: str) -> dict[str, Any]:
    from scripts import cli_tutor
    exact, verified_generic, fallback, rejected_generic, unverified_legacy, missing, mismatched = [], [], [], [], [], [], []
    for problem in load_year_questions(year, paper=paper):
        _, _, tail = _question_parts(problem.problem_id)
        exact_path = POOL_DIR / exact_pool_filename(year, paper, tail)
        legacy_path = POOL_DIR / f"{year}_{tail}_pool.json"
        generic_path = POOL_DIR / f"{tail}_pool.json"
        loaded = cli_tutor._load_variant_pool_for_problem(problem)
        resolved = verified_pool_path(POOL_DIR, problem)
        if loaded and resolved:
            selected_path = resolved[0]
            if selected_path in {exact_path, legacy_path}:
                exact.append({
                    "question_id": problem.problem_id,
                    "pool_file": selected_path.name,
                    "variants": len(loaded),
                    "status": "EXACT_ITEM_PROVENANCE_VERIFIED",
                })
            else:
                verified_generic.append({
                    "question_id": problem.problem_id,
                    "generic_file": selected_path.name,
                    "variants": len(loaded),
                    "status": "ITEM_PROVENANCE_VERIFIED",
                })
        elif exact_path.exists():
            mismatched.append(problem.problem_id)
        elif legacy_path.exists():
            legacy_data = _read_json(legacy_path)
            legacy_items = legacy_data.get("variants", []) if isinstance(legacy_data, dict) else legacy_data
            legacy_items = legacy_items if isinstance(legacy_items, list) else []
            missing_scope = any(
                not isinstance(item, dict)
                or any(item.get(key) is None for key in (
                    "source_year", "source_paper", "source_subquestion", "source_question_id"
                ))
                for item in legacy_items
            )
            if missing_scope:
                unverified_legacy.append({
                    "question_id": problem.problem_id,
                    "legacy_file": legacy_path.name,
                    "status": "YEAR_FILENAME_LACKS_FULL_ITEM_PROVENANCE",
                })
            else:
                mismatched.append(problem.problem_id)
        elif generic_path.exists():
            rejected_generic.append({
                "question_id": problem.problem_id,
                "generic_file": generic_path.name,
                "status": "UNVERIFIED_GENERIC_POOL_REJECTED",
            })
        else:
            missing.append(problem.problem_id)
    return {
        "exact_year_pools_selected": exact,
        "provenance_verified_generic_pools": verified_generic,
        "unverified_generic_fallbacks": fallback,
        "unverified_generic_pools_rejected": rejected_generic,
        "unverified_year_filename_pools_rejected": unverified_legacy,
        "no_pool": missing,
        "selection_mismatches": mismatched,
    }


def _run_s4_independent_holdouts(years: list[int], paper: str) -> dict[str, Any]:
    """Run hand-authored answer and diagnosis checks outside pool generation."""
    from .diagnosis import diagnose

    cases: dict[int, list[dict[str, Any]]] = defaultdict(list)

    def answer_case(year, name, response, expected, want):
        actual = grade_answer(response, expected).kind.value
        correct = actual != "match" if want == "not_match" else actual == want
        cases[year].append({
            "case_id": f"S4-{year}-{name}", "kind": "answer_equivalence",
            "actual": actual, "expected": want, "status": "PASS" if correct else "FAIL",
        })

    def diagnosis_case(year, name, result, want_mid):
        actual = result.misconception_id
        status = "PASS" if actual == want_mid else "FAIL"
        if want_mid is None:
            status = "PASS" if actual is None and result.error_type.value == "unknown" else "FAIL"
        cases[year].append({
            "case_id": f"S4-{year}-{name}", "kind": "diagnosis_evidence",
            "actual_misconception_id": actual, "expected_misconception_id": want_mid,
            "diagnosis_status": result.error_type.value, "rule_id": result.rule_id,
            "status": status,
        })

    if 2024 in years and paper == "P1":
        answer_case(2024, "interval-compact-or", "x<-4orx>3", "x < -4 or x > 3", "match")
        answer_case(2024, "interval-wrong-endpoint", "x<-4orx>4", "x < -4 or x > 3", "not_match")
        answer_case(2024, "coordinate-labelled-alternative", "x=7, y=-4 or x=-4, y=7", "(7, -4) or (-4, 7)", "match")
        answer_case(2024, "coordinate-wrong-pair", "(7, -4) or (-4, 8)", "(7, -4) or (-4, 7)", "not_match")
        answer_case(2024, "parity-algebraic-equivalence", "n^2+n even", "n(n+1) is even", "match")
        answer_case(2024, "parity-wrong-expression", "n(n+2) is even", "n(n+1) is even", "not_match")
        diagnosis_case(2024, "wrong-final-only-is-uncertain", diagnose(
            "algebra.quadratic.solve", "x=0 or x=-6", "x=0 or x=-7",
            question_id="2024_P1_Q1.1.1", learner_lines=["x=0 or x=-6"],
        ), None)
        diagnosis_case(2024, "ambiguous-proof-is-uncertain", diagnose(
            "algebra.proof.integer", "I don't know yet", "n(n+1) is even",
            prompt="Prove n^2+n is even", question_id="2024_P1_Q1.3",
            learner_lines=["I don't know yet"],
        ), None)
        diagnosis_case(2024, "visible-missing-interval", diagnose(
            "algebra.quadratic.inequality", "x < 1", "x < 1 or x > 3",
            question_id="2024_P1_Q1.1.3", learner_lines=["x < 1"],
        ), "M_INEQ_MISSING_INTERVAL")

    if 2025 in years and paper == "P1":
        answer_case(2025, "coordinate-labelled-alternative", "x=2, y=3 or x=3, y=2", "(x, y) = (2, 3) or (3, 2)", "match")
        answer_case(2025, "coordinate-wrong-pair", "x=2, y=3 or x=4, y=4", "(x, y) = (2, 3) or (3, 2)", "not_match")
        diagnosis_case(2025, "wrong-simultaneous-final-only-is-uncertain", diagnose(
            "algebra.simultaneous.solve", "(x,y)=(2,3) or (3,3)",
            "(x,y)=(2,3) or (3,2)", question_id="2025_P1_Q1.2",
            learner_lines=["(x,y)=(2,3) or (3,3)"],
        ), None)
        diagnosis_case(2025, "finite-sum-working-remains-diagnosable", diagnose(
            "sequences.gp.sum_infinity", "20", "16/3",
            question_id="2025_P1_Q2.1.3",
            learner_lines=[
                "r=-1/2",
                "S_n=8(1-(-1/2)^n)/(1-(-1/2))",
                "I used the finite sum formula for the infinite series",
            ],
        ), "M_SEQ_INFINITY")
        diagnosis_case(2025, "ambiguous-response-is-not-diagnosed", diagnose(
            "sequences.gp.sum_infinity", "I don't know yet", "16/3",
            question_id="2025_P1_Q2.1.3", learner_lines=["I don't know yet"],
        ), None)

    rendered = {str(year): values for year, values in cases.items()}
    return {
        "source": "hand-authored deterministic S4 controls; independent of variant generators",
        "years": rendered,
        "case_count": sum(map(len, cases.values())),
        "passed": sum(row["status"] == "PASS" for values in cases.values() for row in values),
        "failed": sum(row["status"] == "FAIL" for values in cases.values() for row in values),
        "limitations": [
            "Holdouts exercise answer equivalence and diagnostic evidence; paper-specific partial-credit and teaching behavior are reported separately from the variant and CLI campaigns."
        ],
    }


def run_whole_paper_campaign(
    years: list[int], *, paper: str = "P1", seed: int = 20251102,
    include_variants: bool = False, include_teaching: bool = False,
    scenario_target: int = 1000,
) -> dict[str, Any]:
    """Inventory and test only supported whole-paper content; retain blocked states."""
    years = sorted(set(int(year) for year in years))
    if not years or any(year not in (2024, 2025) for year in years):
        raise ValueError("supported years are 2024 and 2025")
    if paper not in ("P1", "P2"):
        raise ValueError("paper must be P1 or P2")
    if scenario_target < 0:
        raise ValueError("scenario_target must be nonnegative")
    inventories = {year: build_paper_inventory(year, paper) for year in years}
    result: dict[str, Any] = {
        "schema_version": 1,
        "suite": "MethodMarker whole-paper Brain Quality Gate",
        "selected_years": years,
        "paper": paper,
        "seed": seed,
        "scenario_target_per_paper": scenario_target,
        "llm_judge": {"enabled": False, "calls": 0, "cost": 0},
        "database_policy": "temporary in-memory or temporary file-backed SQLite; synthetic provenance only",
        "source_inventory": {str(year): inventories[year] for year in years},
        "s4_independent_holdouts": _run_s4_independent_holdouts(years, paper),
        "years": {},
    }
    all_pools = _validate_all_pools(years, paper) if include_variants else None
    embedded_variants = _validate_playbook_variants(years, paper)
    result["playbook_variant_campaign"] = embedded_variants
    if include_variants:
        result["variant_campaign"] = all_pools
    for year in years:
        inventory = inventories[year]
        with tempfile.TemporaryDirectory(prefix=f"methodmarker-whole-paper-{year}-") as temp:
            database = Path(temp) / "synthetic-learners.sqlite"
            create_fresh_database(database)
            store = open_production_store(database)
            try:
                smokes = _run_paper_smokes(year, paper, inventory, store)
                variant_scenarios = _run_exact_variant_scenarios(year, paper, store) if include_variants else None
                full_journeys = (
                    _run_full_paper_journeys(year, paper, inventory, store, target=scenario_target, seed=seed)
                    if include_teaching else None
                )
                persisted = store.conn.execute("SELECT COUNT(*) FROM attempt").fetchone()[0]
                provenance_counts = Counter(
                    store.get_attempt_provenance(row[0])
                    for row in store.conn.execute("SELECT attempt_id FROM attempt").fetchall()
                )
                smokes["temporary_store_audit"] = {
                    "attempt_count": persisted,
                    "provenance_counts": dict(provenance_counts),
                    "all_synthetic": provenance_counts == Counter({"synthetic": persisted}),
                    "temporary_file_backed_database": True,
                }
            finally:
                store.close()
        year_pool_details = [
            pool for pool in (all_pools or {}).get("pools", []) if pool.get("year_scope") == year
        ]
        math_counts = Counter()
        artifact_counts = Counter()
        for pool in year_pool_details:
            math_counts.update(pool.get("math_validation_counts", {}))
            artifact_counts.update(pool.get("artifact_validation_counts", {}))
        embedded_counts = embedded_variants["counts_by_year"].get(str(year), {})
        baseline = None
        year_result: dict[str, Any] = {
            "scenario_smokes": smokes,
            "target_scenario_count_met": False,
            "balanced_full_scenario_coverage": False,
            "full_paper_journeys": full_journeys,
            "variant_pool_selection": _paper_variant_selection_audit(year, paper),
            "diagnosis_metrics": {
                "status": "Q2_BASELINE_ONLY" if year == 2025 and paper == "P1" else "NOT_ESTIMATED",
                "whole_paper_precision": None,
                "whole_paper_recall": None,
                "denominator": 0,
            },
            "full_question_marking_status": "PARTIAL_OR_CONTENT_BLOCKED",
            "coverage": {
                "total_loaded_subquestions": inventory["subquestion_count_loaded"],
                "fully_testable_subquestions": sum(
                    row["content_status"] == "CONTENT_AVAILABLE"
                    and row["question_specific_teaching_available"]
                    and row["playbook_demonstration_available"]
                    for row in inventory["subquestions"]
                ),
                "missing_playbooks": inventory["missing_playbooks"],
                "missing_question_specific_teaching": inventory["missing_question_specific_teaching"],
                "content_blocked_subquestions": [
                    {"question_id": row["question_id"], "blockers": row["content_blockers"]}
                    for row in inventory["subquestions"] if row["content_status"] == "CONTENT_BLOCKED"
                ],
            },
            "playbook_embedded_variants": {
                "validation_counts": embedded_counts,
                "examples": [
                    row for row in embedded_variants["examples"] if row.get("year") == year
                ],
            },
        }
        if year == 2025 and paper == "P1":
            from .brain_quality_gate_2025_p1_q2 import run_quality_gate
            baseline = run_quality_gate(seed=seed, include_cli_smoke=include_teaching)
            diagnostic = baseline["diagnostic_quality"]
            year_result["permanent_2025_q2_seed_baseline"] = {
                "seed": seed,
                "scenario_count": baseline["scenario_count"],
                "fixture_math_validated": baseline["scenario_math_validations"],
                "diagnostic_quality": {
                    key: diagnostic[key]
                    for key in (
                        "true_positive", "false_positive", "false_negative",
                        "known_diagnosis_denominator", "diagnosis_prediction_denominator",
                        "diagnosis_precision", "diagnosis_recall",
                    )
                },
                "marking": {
                    "agreements": diagnostic["marking_agreements"],
                    "denominator": diagnostic["marking_denominator"],
                    "disagreements": diagnostic["marking_disagreements"],
                },
                "teaching": {
                    "selected": diagnostic["teachings_selected"],
                    "delivered_and_recorded": diagnostic["teachings_delivered_and_recorded"],
                    "delivery_failures": diagnostic["teaching_delivery_failures"],
                    "evidence_integrity_failures": diagnostic["evidence_integrity_failures"],
                },
                "q2_by_subquestion": baseline["results_by_subquestion"],
                "teaching_by_objective": baseline["teaching_by_objective"],
                "cli_smoke": baseline.get("cli_smoke"),
                "claims_excluded": baseline["claims_excluded"],
            }
            year_result["diagnosis_metrics"] = {
                "status": "Q2_ONLY_NOT_WHOLE_PAPER",
                "whole_paper_precision": None,
                "whole_paper_recall": None,
                "denominator": 0,
            }
        if include_teaching and paper == "P1":
            year_result["question_specific_teaching_cli"] = _run_cli_objective_smokes([year], paper)
        if include_variants:
            year_result["variant_inventory"] = {
                "exact_year_pool_count": inventory["exact_year_variant_pool_count"],
                "exact_year_variants": inventory["exact_year_variant_count"],
                "item_provenance_generic_pools_selected": len(year_result["variant_pool_selection"]["provenance_verified_generic_pools"]),
                "unverified_generic_pools_rejected": len(year_result["variant_pool_selection"]["unverified_generic_pools_rejected"]),
                "unverified_year_filename_pools_rejected": len(year_result["variant_pool_selection"]["unverified_year_filename_pools_rejected"]),
                "pool_selection_unverified_fallbacks": len(year_result["variant_pool_selection"]["unverified_generic_fallbacks"]),
                "mathematics": dict(math_counts),
                "worked_solution_and_marking": dict(artifact_counts),
                "variant_issue_sample": [failure for failure in all_pools["variant_validation_failures"] if failure.get("year_scope") == year],
                "variant_validation_failure_total": all_pools["year_specific_failure_totals"].get(str(year), 0),
            }
            year_result["variant_scenarios"] = variant_scenarios
        cli_rows = year_result.get("question_specific_teaching_cli", {}).get("cases", [])
        cli_by_question = {
            row.get("question_id"): row for row in cli_rows if row.get("question_id")
        }
        variant_by_question = (variant_scenarios or {}).get("per_question", {})
        failed_questions = {
            question_id for question_id, counts in smokes["per_question"].items()
            if counts.get("answer_key_failures", 0)
        }
        failed_questions.update(
            row.get("question_id") for row in smokes.get("unsupported_diagnosis_controls", [])
        )
        if variant_scenarios:
            for failure in variant_scenarios.get("failures", []):
                pool_name = str(failure.get("pool_file") or "")
                match = re.fullmatch(rf"{year}_(.+)_pool\.json", pool_name)
                if match:
                    failed_questions.add(f"{year}_{paper}_Q{match.group(1)}")
        per_subquestion_status = []
        for row in inventory["subquestions"]:
            question_id = row["question_id"]
            variant_counts = variant_by_question.get(question_id, {})
            cli_case = cli_by_question.get(question_id)
            validated_answers = int(variant_counts.get("correct_answer_math_VALIDATED", 0))
            accepted_validated_answers = int(variant_counts.get("correct_answers_accepted", 0))
            rejected_validated_answers = int(variant_counts.get("correct_answer_marking_rejections", 0))
            if validated_answers:
                marking_behavior = (
                    "PASS" if accepted_validated_answers == validated_answers and not rejected_validated_answers
                    else "FAIL"
                )
            else:
                marking_behavior = "NOT_VERIFIED"

            partial_checked = int(variant_counts.get("partial_method_cases", 0)) - int(
                variant_counts.get("partial_response_marking_not_verified", 0)
            )
            partial_passed = int(variant_counts.get("partial_method_below_full", 0))
            partial_failures = int(variant_counts.get("partial_method_full_mark_failures", 0))
            if partial_checked:
                partial_behavior = "PASS" if partial_passed == partial_checked and not partial_failures else "FAIL"
            elif partial_failures:
                partial_behavior = "FAIL"
            else:
                partial_behavior = "NOT_VERIFIED"

            if cli_case:
                diagnosis_behavior = "PASS" if cli_case.get("teaching_delivery_status") == "PASS" else "FAIL"
                delivery_behavior = cli_case.get("teaching_delivery_status", "NOT_VERIFIED")
                probe_behavior = "PASS" if cli_case.get("probe_correct") else "FAIL"
                retry_behavior = cli_case.get("retry_status", "NOT_VERIFIED")
            elif int(variant_counts.get("unsupported_work_false_diagnosis", 0)):
                diagnosis_behavior = "FAIL"
                delivery_behavior = "NOT_VERIFIED"
                probe_behavior = "NOT_VERIFIED"
                retry_behavior = "NOT_VERIFIED"
            else:
                diagnosis_behavior = "NOT_VERIFIED"
                delivery_behavior = "NOT_VERIFIED" if row["question_specific_teaching_available"] else "CONTENT_BLOCKED"
                probe_behavior = "NOT_VERIFIED" if row["question_specific_teaching_available"] else "CONTENT_BLOCKED"
                retry_behavior = (
                    "NOT_VERIFIED" if row["exact_year_variant_pool"] else
                    "CONTENT_BLOCKED" if row["variant_pool_status"] != "EXACT_YEAR_POOL" else "NOT_VERIFIED"
                )

            stages = {
                "question_load": row["coverage_stages"]["question_load"],
                "official_answer": "PASS" if row["answer_available"] else "CONTENT_BLOCKED",
                "marking_scheme_exists": row["coverage_stages"]["marking_scheme"],
                "answer_marking_test": marking_behavior,
                "partial_credit_test": partial_behavior,
                "playbook_exists": row["coverage_stages"]["playbook"],
                "teaching_objective_exists": row["coverage_stages"]["teaching_objective"],
                "supported_diagnosis_test": diagnosis_behavior,
                "teaching_delivered": delivery_behavior,
                "follow_up_probe_assessed": probe_behavior,
                "variant_retry": retry_behavior,
            }
            required_pass = {
                "question_load", "official_answer", "marking_scheme_exists",
                "answer_marking_test", "partial_credit_test", "playbook_exists",
                "teaching_objective_exists", "supported_diagnosis_test",
                "teaching_delivered", "follow_up_probe_assessed", "variant_retry",
            }
            end_to_end = "PASS" if all(stages[key] == "PASS" for key in required_pass) else "NOT_VERIFIED"
            if any(value == "FAIL" for value in stages.values()) or question_id in failed_questions:
                status = "FAIL"
            elif any(value == "CONTENT_BLOCKED" for value in stages.values()):
                status = "CONTENT_BLOCKED"
            else:
                status = end_to_end
            per_subquestion_status.append({
                "question_id": question_id,
                "status": status,
                "end_to_end_status": end_to_end,
                "coverage_stages": stages,
                "content_status": row["content_status"],
                "content_blockers": row["content_blockers"],
                "tested_failure_observed": question_id in failed_questions,
            })
        year_result["per_subquestion_status"] = per_subquestion_status
        journey_by_question = (full_journeys or {}).get("per_question", {})
        for status_row in per_subquestion_status:
            journey = journey_by_question.get(status_row["question_id"], {})
            journey_attempts = int(journey.get("journeys_attempted", 0))
            journey_passes = int(journey.get("journeys_passed", 0))
            journey_status = (
                "PASS" if journey_attempts > 0 and journey_passes == journey_attempts else
                "FAIL" if int(journey.get("fail", 0)) else
                "CONTENT_BLOCKED" if journey_attempts and int(journey.get("content_blocked", 0)) == journey_attempts else
                "NOT_VERIFIED"
            )
            status_row["full_tutoring_journey"] = {
                "status": journey_status,
                "attempted": journey_attempts,
                "passed": journey_passes,
                "content_blocked": int(journey.get("content_blocked", 0)),
                "not_verified": int(journey.get("not_verified", 0)),
                "failed": int(journey.get("fail", 0)),
            }
        year_result["coverage"]["content_ready_subquestions"] = year_result["coverage"]["fully_testable_subquestions"]
        year_result["coverage"]["fully_testable_subquestions_scope"] = (
            "content-file availability only; it is not an end-to-end readiness claim"
        )
        year_result["coverage"]["end_to_end_ready_subquestions"] = sum(
            row["end_to_end_status"] == "PASS" for row in per_subquestion_status
        )
        year_result["coverage"]["coverage_stage_counts"] = {
            key: dict(Counter(item["coverage_stages"][key] for item in per_subquestion_status))
            for key in next(iter(per_subquestion_status), {}).get("coverage_stages", {})
        }
        blockers = []
        if inventory["content_blocked_subquestions"]:
            blockers.append("incomplete_question_or_playbook_or_marking_content")
        if inventory["missing_question_specific_teaching"]:
            blockers.append("question_specific_teaching_missing")
        if year_result["variant_pool_selection"]["unverified_generic_fallbacks"]:
            blockers.append("cli_can_select_unverified_year_generic_variant_pools")
        if year_result["variant_pool_selection"]["unverified_year_filename_pools_rejected"]:
            blockers.append("legacy_year_filename_pools_lack_full_paper_provenance")
        q2_baseline_scenarios = baseline["scenario_count"] if baseline is not None else 0
        year_result["full_scenario_attempted_count"] = int((full_journeys or {}).get("scenario_count", 0))
        year_result["full_scenario_count"] = int((full_journeys or {}).get("full_scenario_count", 0))
        year_result["q2_baseline_scenario_count"] = q2_baseline_scenarios
        year_result["q2_baseline_target_met"] = q2_baseline_scenarios >= scenario_target
        year_result["target_scenario_count_met"] = year_result["full_scenario_count"] >= scenario_target
        year_result["balanced_full_scenario_coverage"] = bool((full_journeys or {}).get("balanced_question_distribution"))
        if not year_result["target_scenario_count_met"]:
            blockers.append("whole_paper_full_scenario_target_not_met")
        if year_result.get("question_specific_teaching_cli", {}).get("failed", 0):
            blockers.append("question_specific_cli_teaching_interaction_failure")
        if year_result.get("question_specific_teaching_cli", {}).get("content_blocked", 0):
            blockers.append("question_specific_cli_retry_missing_year_scoped_variant_content")
        if year_result.get("variant_scenarios", {}).get("failure_count", 0):
            blockers.append("variant_tutor_behavior_failures")
        year_result["campaign_blockers"] = blockers
        result["years"][str(year)] = year_result
    if include_variants:
        generic_failures = all_pools["unattributed_generic_pool_totals"]
        result["unattributed_generic_pools_note"] = (
            "Generic pools were mathematically audited where their metadata permitted, but their year/source identity "
            "is not assigned to 2024 or 2025 and they are not credited as paper-specific variants."
        )
        result["unattributed_generic_pool_totals"] = generic_failures
    result["summary"] = {
        str(year): {
            "subquestions": inventories[year]["subquestion_count_loaded"],
            "fully_testable_subquestions": result["years"][str(year)]["coverage"]["fully_testable_subquestions"],
            "content_ready_subquestions": result["years"][str(year)]["coverage"]["content_ready_subquestions"],
            "end_to_end_ready_subquestions": result["years"][str(year)]["coverage"]["end_to_end_ready_subquestions"],
            "content_blocked": inventories[year]["content_blocked_subquestions"],
            "missing_playbooks": len(inventories[year]["missing_playbooks"]),
            "missing_question_specific_teaching": len(inventories[year]["missing_question_specific_teaching"]),
            "answer_smoke_attempts": result["years"][str(year)]["scenario_smokes"]["scenario_count"],
            "year_specific_variant_count": inventories[year]["exact_year_variant_count"],
            "variant_scenarios": result["years"][str(year)].get("variant_scenarios", {}).get("scenario_count", 0),
            "variant_math_validation": result["years"][str(year)].get("variant_inventory", {}).get("mathematics", {}),
            "cli_teaching": {
                "passed": result["years"][str(year)].get("question_specific_teaching_cli", {}).get("passed", 0),
                "failed": result["years"][str(year)].get("question_specific_teaching_cli", {}).get("failed", 0),
                "content_blocked": result["years"][str(year)].get("question_specific_teaching_cli", {}).get("content_blocked", 0),
            },
            "whole_paper_full_scenario_count": result["years"][str(year)]["full_scenario_count"],
            "whole_paper_scenario_attempted_count": result["years"][str(year)].get("full_scenario_attempted_count", 0),
            "whole_paper_journey_status_counts": (result["years"][str(year)].get("full_paper_journeys") or {}).get("status_counts", {}),
            "whole_paper_target_met": result["years"][str(year)]["target_scenario_count_met"],
            "q2_baseline_scenarios": result["years"][str(year)]["q2_baseline_scenario_count"],
            "q2_baseline_target_met": result["years"][str(year)]["q2_baseline_target_met"],
            "campaign_blockers": result["years"][str(year)]["campaign_blockers"],
        } for year in years
    }
    return result

