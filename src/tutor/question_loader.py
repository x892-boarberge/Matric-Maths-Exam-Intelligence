"""
Load real NSC questions from mapped corpus + memo answers.
"""
from copy import deepcopy
from pathlib import Path
from typing import List, Optional, Tuple
import re
import pandas as pd
from .schemas import Problem


ROOT = Path(__file__).resolve().parents[2]
MAP_DIR = ROOT / "data" / "processed" / "mapped"
MEMO_DIR = ROOT / "data" / "processed" / "memo_answers"
_DIAGRAMS_PAGES_DIR = ROOT / "data" / "processed" / "diagrams" / "pages"


def _normalise(v) -> str:
    if pd.isna(v):
        return ""
    return str(v).replace(".0", "").strip()


def _clean_topic(v) -> str:
    if pd.isna(v) or v is None:
        return "UNMAPPED"
    s = str(v).strip()
    if s.lower() in ("nan", "none", ""):
        return "UNMAPPED"
    return s


def _clean_mapped_prompt(text, max_len=280):
    if not text or not isinstance(text, str):
        return ""
    s = str(text)
    boilerplate = [
        r"copyright reserved", r"please (turn|tum) over", r"nsc confidential",
        r"nsc/nss", r"dbe/november", r"mathematics[/\s]?p\d", r"wiskunde",
        r"bl[ao]ai om asseblief", r"grade 12", r"graad 12", r"basic education",
        r"department: basic education", r"senior certificate", r"national senior",
        r"marks/punte", r"these marking guidelines", r"hierdie nasienriglyne",
    ]
    kept = []
    for line in s.split("\n"):
        st = line.strip()
        if not st:
            continue
        if any(re.search(bp, st, re.IGNORECASE) for bp in boilerplate):
            continue
        if re.match(r"^\d+(\.\d+)*\.?\s*$", st):
            continue
        if re.match(r"^\[\d+\]?\s*$", st):
            continue
        kept.append(st)
    if not kept:
        return ""
    text = re.sub(r"\s+", " ", " ".join(kept)).strip()
    for pat, rep in [
        (r"\bof\s+/\b", "of f"), (r"\bf\s+/\s*\(", "f'("),
        (r"\bf\s*/\s*\(", "f("), (r"\bf\s*/\s*x", "f(x)"),
        (r"\bDetermine\s+f\s*/", "Determine f'"), (r"\bDy/", "dy/"),
        (r"\bTy\b", "T_91"), (r"\u2014", "-"), (r"\bem\b", "cm"),
    ]:
        text = re.sub(pat, rep, text)
    text = re.sub(r"\s+", " ", text).strip()
    if len(text) > max_len:
        text = text[:max_len].rsplit(" ", 1)[0] + "..."
    return text


def _is_substantive(text, min_chars=30):
    if not text:
        return False
    t = str(text).strip()
    if len(t) < min_chars:
        return False
    if re.match(r"^\d+(\.\d+)*\.?$", t):
        return False
    return True


SKILL_SUBTOPIC_MAP = {
    "algebra.quadratic.solve": "Quadratic equations",
    "algebra.quadratic.inequality": "Quadratic inequalities",
    "algebra.quadratic.formula": "Quadratic formula",
    "algebra.surd.solve": "Surd equations",
    "algebra.exponential.solve": "Exponential equations",
    "algebra.exponential.proof": "Exponential proofs",
    "algebra.simultaneous.solve": "Simultaneous equations",
    "algebra.inequality": "Inequalities",
    "algebra.proof.integer": "Integer proofs",
    "sequences.ap.term": "Arithmetic sequences",
    "sequences.ap.difference": "Arithmetic sequences",
    "sequences.ap.sum": "Arithmetic series",
    "sequences.gp.term": "Geometric sequences",
    "sequences.gp.ratio": "Geometric sequences",
    "sequences.gp.sum": "Geometric series",
    "sequences.gp.sum_infinity": "Sum to infinity",
    "sequences.quadratic.term": "Quadratic sequences",
    "sequences.quadratic.general": "Quadratic sequences",
    "sequences.quadratic.n": "Quadratic sequences",
    "sequences.quadratic.difference": "Quadratic sequences",
    "sequences.quadratic.monotone": "Quadratic sequences",
    "functions.parabola.turning": "Parabola",
    "functions.parabola.range": "Parabola",
    "functions.parabola.intercept": "Parabola",
    "functions.parabola.intercepts": "Parabola",
    "functions.parabola.equation": "Parabola",
    "functions.parabola.tangent": "Parabola",
    "functions.parabola.parameter": "Parabola",
    "functions.hyperbola.domain": "Hyperbola",
    "functions.hyperbola.equation": "Hyperbola",
    "functions.hyperbola.intercept": "Hyperbola",
    "functions.hyperbola.asymptotes": "Hyperbola",
    "functions.hyperbola.range": "Hyperbola",
    "functions.hyperbola.parameter": "Hyperbola",
    "functions.hyperbola.translation": "Hyperbola",
    "functions.exponential.value": "Exponential functions",
    "functions.exponential.range": "Exponential functions",
    "functions.exponential.sketch": "Exponential functions",
    "functions.exponential.asymptote": "Exponential functions",
    "functions.exponential.intercept": "Exponential functions",
    "functions.exponential.transform": "Exponential functions",
    "functions.log.inverse": "Logarithmic functions",
    "functions.log.value": "Logarithmic functions",
    "functions.log.range": "Logarithmic functions",
    "functions.log.sketch": "Logarithmic functions",
    "functions.log.asymptote": "Logarithmic functions",
    "functions.log.intercept": "Logarithmic functions",
    "functions.line.equation": "Straight lines",
    "functions.line.intercept": "Straight lines",
    "functions.inequality": "Inequalities on graphs",
    "functions.transformation": "Transformations",
    "functions.inverse.domain": "Inverse functions",
    "functions.parameter": "Function parameters",
    "functions.distance.vertical": "Vertical distance",
    "functions.optimisation.length": "Optimisation",
    "finance.compound": "Compound interest",
    "finance.compound.r": "Compound interest",
    "finance.simple_interest": "Simple interest",
    "finance.effective": "Effective & nominal rates",
    "finance.annuity.future": "Future value annuities",
    "finance.loan.n": "Loan repayment",
    "finance.loan.final": "Loan repayment",
    "finance.loan.interest": "Loan repayment",
    "finance.depreciation.n": "Depreciation",
    "calculus.derivative.rules": "Differentiation rules",
    "calculus.derivative.first_principles": "First principles",
    "calculus.derivative.domain": "Differentiation rules",
    "calculus.cubic.turning": "Cubic graphs",
    "calculus.cubic.concave": "Concavity",
    "calculus.cubic.increasing": "Increasing & decreasing",
    "calculus.cubic.intercept": "Cubic graphs",
    "calculus.cubic.sketch": "Cubic graphs",
    "calculus.cubic.parameter": "Cubic graphs",
    "calculus.tangent": "Tangents",
    "calculus.tangent.angle": "Tangents",
    "calculus.optimisation.volume": "Optimisation",
    "calculus.optimisation.max": "Optimisation",
    "calculus.optimisation.min": "Optimisation",
    "calculus.optimisation.model": "Optimisation",
    "calculus.inequality": "Calculus inequalities",
    "calculus.inverse": "Inverse functions",
    "probability.independence": "Independence",
    "probability.union": "Union & intersection",
    "probability.two_way": "Two-way tables",
    "probability.venn": "Venn diagrams",
    "probability.tree": "Tree diagrams",
    "probability.conditional": "Conditional probability",
    "probability.counting": "Counting & arrangements",
    "probability.set": "Set probability",
    "stats.mean": "Mean",
    "stats.mean.parameter": "Mean",
    "stats.median": "Median",
    "stats.quartile": "Quartiles",
    "stats.iqr": "Interquartile range",
    "stats.standard_deviation": "Standard deviation",
    "stats.standard_deviation.interval": "Standard deviation",
    "stats.standard_deviation.invariance": "Standard deviation",
    "stats.regression.equation": "Regression",
    "stats.regression.predict": "Regression",
    "stats.regression.interpret": "Regression",
    "stats.regression.outlier": "Regression",
    "stats.correlation.r": "Correlation",
    "stats.correlation.interpret": "Correlation",
    "stats.frequency.count": "Frequency tables",
    "stats.frequency.cumulative": "Frequency tables",
    "stats.frequency.median_class": "Frequency tables",
    "stats.cumulative.total": "Frequency tables",
    "stats.boxplot": "Box plots",
    "stats.histogram": "Histograms",
    "stats.skewness": "Skewness",
    "stats.percentage": "Percentages",
    "stats.interval": "Intervals",
    "analytical_geom.distance": "Distance formula",
    "analytical_geom.midpoint": "Midpoint formula",
    "analytical_geom.gradient": "Gradient",
    "analytical_geom.inclination": "Angle of inclination",
    "analytical_geom.line_equation": "Line equations",
    "analytical_geom.circle.equation": "Circle equations",
    "analytical_geom.circle.radius": "Circle equations",
    "analytical_geom.circle.point": "Circle equations",
    "analytical_geom.circle.parameter": "Circle equations",
    "analytical_geom.tangent": "Tangents to circles",
    "analytical_geom.tangent.equation": "Tangents to circles",
    "analytical_geom.angle": "Angles in analytical geometry",
    "analytical_geom.area": "Area",
    "analytical_geom.area_ratio": "Area",
    "analytical_geom.parameter": "Parameters",
    "analytical_geom.point": "Points",
    "analytical_geom.ratio": "Ratio",
    "analytical_geom.translation": "Translations",
    "analytical_geom.prove": "Analytical proofs",
    "analytical_geom.parallelogram.prove": "Parallelogram proofs",
    "analytical_geom.circumcentre": "Circumcentre",
    "analytical_geom.collinear": "Collinearity",
    "trig.reduction.simplify": "Reduction formulae",
    "trig.reduction.cos": "Reduction formulae",
    "trig.reduction.range": "Reduction formulae",
    "trig.double_angle": "Double angle formulae",
    "trig.compound.sin": "Compound angle formulae",
    "trig.compound.prove": "Compound angle proofs",
    "trig.compound.expansion": "Compound angle formulae",
    "trig.equation": "Trig equations",
    "trig.equation.general": "General solutions",
    "trig.equation.min": "Trig equations",
    "trig.maximum": "Trig maxima & minima",
    "trig.minimum": "Trig maxima & minima",
    "trig.graph.period": "Trig graphs",
    "trig.graph.range": "Trig graphs",
    "trig.graph.inequality": "Trig graphs",
    "trig.graph.sketch": "Trig graphs",
    "trig.graph.transform": "Trig graphs",
    "trig.graph.value": "Trig graphs",
    "trig.graph.parameter": "Trig graphs",
    "trig.graph.key_points": "Trig graphs",
    "trig.3d.length": "3D trigonometry",
    "trig.3d.angle": "3D trigonometry",
    "trig.3d.area": "3D trigonometry",
    "trig.identity.prove": "Trig identities",
    "trig.identity.simplify": "Trig identities",
    "euclidean.circle.angle_centre": "Circle theorems",
    "euclidean.circle.angle": "Circle theorems",
    "euclidean.circle.radius": "Circle theorems",
    "euclidean.circle.equation": "Circle equations",
    "euclidean.cyclic_quad": "Cyclic quadrilaterals",
    "euclidean.tangent_chord": "Tangent-chord theorem",
    "euclidean.tangent.angle": "Tangent-chord theorem",
    "euclidean.semicircle.prove": "Angle in semicircle",
    "euclidean.semicircle.angle": "Angle in semicircle",
    "euclidean.prop_theorem": "Proportionality theorem",
    "euclidean.parallel": "Parallel lines",
    "euclidean.angle": "Angles",
    "euclidean.area_ratio": "Area ratios",
    "euclidean.similarity": "Similar triangles",
    "euclidean.similarity.ratio": "Similar triangles",
}

TOPIC_PREFIX = {
    "algebra.": "ALG",
    "sequences.": "SEQ",
    "functions.": "FUNC",
    "finance.": "FIN",
    "calculus.": "CALC",
    "probability.": "PROB",
    "trig.": "TRIG",
    "euclidean.": "EUCL",
    "analytical_geom.": "AGEO",
    "stats.": "STAT",
    "analytical.": "AGEO",
    "statistics.": "STAT",
}


def _subtopic_from_skill(skill_id):
    if not skill_id:
        return ""
    sid = str(skill_id).strip()
    if sid in SKILL_SUBTOPIC_MAP:
        return SKILL_SUBTOPIC_MAP[sid]
    parts = sid.split(".")
    for i in range(len(parts) - 1, 0, -1):
        candidate = ".".join(parts[i-1:])
        if candidate in SKILL_SUBTOPIC_MAP:
            return SKILL_SUBTOPIC_MAP[candidate]
    return ""


def _topic_from_skill(skill_id):
    if not skill_id:
        return None
    s = str(skill_id).lower()
    for prefix, code in TOPIC_PREFIX.items():
        if s.startswith(prefix):
            return code
    return None


def _load_ocr_for_problem(problem_id):
    parts = str(problem_id).split("_")
    if len(parts) < 3:
        return ""
    year, paper = parts[0], parts[1]
    if not paper.startswith("P"):
        return ""
    stem = year + "_nov_p" + paper[1] + "_exam_maths"
    files = sorted(_DIAGRAMS_PAGES_DIR.glob(stem + "_p*.txt"))
    chunks = []
    for f in files:
        try:
            chunks.append(f.read_text(encoding="utf-8", errors="ignore"))
        except Exception:
            continue
    return "\n".join(chunks)


def _extract_from_ocr(problem_id, subquestion):
    if not subquestion:
        return ""
    ocr = _load_ocr_for_problem(problem_id)
    if not ocr:
        return ""
    pattern = re.compile(r"(?:^|\n)\s*" + re.escape(subquestion) + r"\b", re.MULTILINE)
    m = pattern.search(ocr)
    if not m:
        return ""
    body = ocr[m.end():m.end() + 400]
    for cp in [
        re.compile(r"\n\s*\d+\.\d+\b"),
        re.compile(r"\n\s*QUESTION\s+\d+", re.IGNORECASE),
        re.compile(r"Copyright reserved", re.IGNORECASE),
        re.compile(r"Please turn over", re.IGNORECASE),
    ]:
        cm = cp.search(body)
        if cm and cm.start() > 20:
            body = body[:cm.start()]
    return _clean_mapped_prompt(body, max_len=280)


def load_memo_answers(year, paper=None):
    if paper:
        p = MEMO_DIR / ("memo_answers_" + str(year) + "_" + paper + ".csv")
        if p.exists():
            return pd.read_csv(p)
    p = MEMO_DIR / ("memo_answers_" + str(year) + ".csv")
    if p.exists():
        return pd.read_csv(p)
    return pd.DataFrame()


def load_overrides(year):
    p = MEMO_DIR / ("question_overrides_" + str(year) + ".csv")
    if not p.exists():
        return pd.DataFrame()
    return pd.read_csv(p)


def _build_subq_id(q, s):
    """Return the subquestion part of the problem_id.

    q is the top-level question number (e.g. '8').
    s is the subquestion as the corpus writes it (e.g. '8.1' or '1.1.1').

    If s already starts with q + '.', it is the full subquestion — return
    it as-is. Otherwise it is either empty (return just q) or a bare
    suffix (return q + '.' + s).
    """
    q = (q or "").strip()
    s = (s or "").strip()
    if not s:
        return q
    if s == q or s.startswith(q + "."):
        return s
    return q + "." + s


def load_year_questions(year, paper=None):
    memo = load_memo_answers(year, paper=paper)
    if len(memo) == 0:
        return []
    overrides = load_overrides(year)
    map_path = MAP_DIR / str(year) / ("question_topic_map_" + str(year) + "_v2.csv")
    if not map_path.exists():
        return []
    mapped = pd.read_csv(map_path)
    mapped["_q"] = mapped["question_number"].apply(_normalise)
    mapped["_s"] = mapped["subquestion"].apply(_normalise)
    # Source reconciliation: DBE Nov 2024 P2 printed p.3. The OCR
    # incorrectly indexed the Q1.1 equation a second time under Q1.4.
    # Remove only that exact duplicate, never arbitrary duplicate items.
    if int(year) == 2024:
        wrong_q14 = ((mapped["paper"] == "P2") & (mapped["_q"] == "1") &
                     (mapped["_s"] == "1.4") & mapped["question_text"].fillna("").str.contains(
                         "Determine the equation of the least squares regression line for the data", regex=False))
        mapped = mapped.loc[~wrong_q14].copy()
    memo["_q"] = memo["question_number"].apply(_normalise)
    memo["_s"] = memo["subquestion"].apply(_normalise)
    if len(overrides) > 0:
        overrides["_q"] = overrides["question_number"].apply(_normalise)
        overrides["_s"] = overrides["subquestion"].apply(_normalise)
    if paper:
        memo = memo[memo["paper"] == paper]

    mapped_slim = mapped[["paper", "_q", "_s", "question_text", "topic_v2"]].rename(
        columns={"question_text": "question_text_mapped", "topic_v2": "topic_v2_mapped"}
    )
    joined = memo.merge(mapped_slim, on=["paper", "_q", "_s"], how="left")

    if len(overrides) > 0:
        joined = joined.merge(
            overrides[["paper", "_q", "_s", "correct_topic_v2", "clean_prompt", "clean_subtopic"]],
            on=["paper", "_q", "_s"], how="left",
        )
    else:
        joined["correct_topic_v2"] = None
        joined["clean_prompt"] = None
        joined["clean_subtopic"] = None

    problems = []
    for _, row in joined.iterrows():
        skill_str = str(row["skill_id"])
        topic_v2 = _topic_from_skill(skill_str)
        if topic_v2 is None:
            if pd.notna(row.get("correct_topic_v2")):
                topic_v2 = _clean_topic(row["correct_topic_v2"])
            else:
                topic_v2 = _clean_topic(row.get("topic_v2_mapped"))

        prompt = ""
        if pd.notna(row.get("clean_prompt")) and str(row["clean_prompt"]).strip():
            prompt = str(row["clean_prompt"]).strip()
        else:
            mapped_text = ""
            if pd.notna(row.get("question_text_mapped")):
                mapped_text = _clean_mapped_prompt(str(row["question_text_mapped"]))
            short_text = ""
            if pd.notna(row.get("question_text_short")):
                short_text = str(row["question_text_short"]).strip()
            if _is_substantive(mapped_text):
                prompt = mapped_text
            else:
                ocr_text = ""
                try:
                    pid = str(year) + "_" + str(row["paper"]) + "_Q" + str(row["_q"]) + "_" + str(row["_s"])
                    ocr_text = _extract_from_ocr(pid, str(row["_s"]))
                except Exception:
                    ocr_text = ""
                if _is_substantive(ocr_text, min_chars=25):
                    prompt = ocr_text
                elif short_text:
                    prompt = short_text
                elif mapped_text:
                    prompt = mapped_text
                else:
                    prompt = "(question text not available)"

        subtopic = ""
        if pd.notna(row.get("clean_subtopic")) and str(row.get("clean_subtopic")).strip():
            subtopic = str(row["clean_subtopic"]).strip()
        else:
            subtopic = _subtopic_from_skill(skill_str)

        problems.append(Problem(
            problem_id=str(year) + "_" + str(row["paper"]) + "_Q" + _build_subq_id(str(row["_q"]), str(row["_s"])),
            skill_id=row["skill_id"],
            topic=topic_v2,
            subtopic=subtopic,
            structure_type="routine_calculation",
            prompt=_apply_prompt_override(row, prompt)[:500],
            expected_answer=str(row["expected_answer"]),
            topic_v2=topic_v2,
        ))
    return problems


def discover_papers():
    found = set()
    for p in MEMO_DIR.glob("memo_answers_*_P*.csv"):
        parts = p.stem.split("_")
        if len(parts) >= 4:
            try:
                yr = int(parts[2])
                pap = parts[3]
                if pap in ("P1", "P2"):
                    found.add((yr, pap))
            except ValueError:
                continue
    return sorted(found)


def load_corpus():
    problems = []
    for year, paper in discover_papers():
        problems.extend(load_year_questions(year, paper=paper))
    return problems


def load_gold_2025():
    return load_year_questions(2025)

def load_template_for(problem_id):
    """Load the template JSON for a corpus question_id.

    Returns the template dict, or None. Reads from
    data/processed/tutor/question_templates/template_YYYY_PX_Qn.json.
    """
    import json as _j
    parts = str(problem_id).split("_")
    if len(parts) < 3:
        return None
    year, paper, qpart = parts[0], parts[1], parts[2]
    qnum = qpart[1:].split(".")[0]  # "Q8.4" -> "8"
    tpl_dir = ROOT / "data" / "processed" / "tutor" / "question_templates"
    tpl_path = tpl_dir / f"template_{year}_{paper}_Q{qnum}.json"
    if not tpl_path.exists():
        return None
    try:
        return _j.loads(tpl_path.read_text(encoding="utf-8"))
    except Exception:
        return None


def subquestion_info(problem_id):
    """Return the subquestion dict for a corpus question_id.

    The dict contains given_from and requires_skills if declared.
    Both default to [] so callers never have to check for missing keys.
    """
    tpl = load_template_for(problem_id)
    if tpl is None:
        return None
    parts = str(problem_id).split("_")
    if len(parts) < 3:
        return None
    target_n = parts[2][1:]  # "Q8.4" -> "8.4"
    for sq in tpl.get("subquestions", []):
        if str(sq.get("n", "")).strip() == target_n:
            return {
                "n":              sq.get("n"),
                "skill_id":       sq.get("skill_id"),
                "prompt_template": sq.get("prompt_template"),
                "marks":          sq.get("marks"),
                "expected_fn":    sq.get("expected_fn"),
                "official_acceptable_answers": deepcopy(
                    sq.get("official_acceptable_answers") or []
                ),
                "provided_data":  deepcopy(sq.get("provided_data")),
                "given_from":     list(sq.get("given_from") or []),
                "requires_skills": list(sq.get("requires_skills") or []),
            }
    return None


# --- Manual prompt overrides for garbled OCR (added 2026-11-02) ---
PROMPT_OVERRIDES = {
    ("2024", "2", "1", "1.1"): '15 rugby players: x (weight in kg) = 34, 32, 40, 27, 33, 28, 27, 55, 39, 44, 30, 57, 28, 32, 31; y (push-ups per minute) = 26, 21, 6, 20, 16, 26, 23, 7, 18, 14, 17, 8, 28, 25, 20. Determine the equation of the least squares regression line for the data.',
    ("2024", "2", "1", "1.2"): '15 rugby players: x (weight in kg) = 34, 32, 40, 27, 33, 28, 27, 55, 39, 44, 30, 57, 28, 32, 31; y (push-ups per minute) = 26, 21, 6, 20, 16, 26, 23, 7, 18, 14, 17, 8, 28, 25, 20. Write down the correlation coefficient.',
    ("2024", "2", "1", "1.3"): '15 rugby players: x (weight in kg) = 34, 32, 40, 27, 33, 28, 27, 55, 39, 44, 30, 57, 28, 32, 31; y (push-ups per minute) = 26, 21, 6, 20, 16, 26, 23, 7, 18, 14, 17, 8, 28, 25, 20. The regression line sets the minimum target. Predict the number of push-ups for a team member who weighs 29 kg.',
    ("2024", "2", "1", "1.4"): '15 rugby players: x (weight in kg) = 34, 32, 40, 27, 33, 28, 27, 55, 39, 44, 30, 57, 28, 32, 31; y (push-ups per minute) = 26, 21, 6, 20, 16, 26, 23, 7, 18, 14, 17, 8, 28, 25, 20. Write down the mean number of push-ups for the given data.',
    ("2024", "2", "1", "1.5"): '15 rugby players: x (weight in kg) = 34, 32, 40, 27, 33, 28, 27, 55, 39, 44, 30, 57, 28, 32, 31; y (push-ups per minute) = 26, 21, 6, 20, 16, 26, 23, 7, 18, 14, 17, 8, 28, 25, 20. After training each player can do 5 more push-ups per minute. How does this influence the standard deviation?',
    ("2024", "2", "1", "1.6"): '15 rugby players: x (weight in kg) = 34, 32, 40, 27, 33, 28, 27, 55, 39, 44, 30, 57, 28, 32, 31; y (push-ups per minute) = 26, 21, 6, 20, 16, 26, 23, 7, 18, 14, 17, 8, 28, 25, 20. Using the regression line as the minimum target, determine the maximum possible increase in push-ups needed by any team member.',
    ("2025", "1", "4", "4.1"): "Calculate the value of t. Point (3; t) lies on f(x) = log base 1/3 of x.",
    ("2025", "1", "4", "4.2"): "Write down the coordinates of A, the x-intercept of f.",
    ("2025", "1", "4", "4.3"): "Determine the equation of f-inverse, the inverse of f, in the form y = ...",
    ("2025", "1", "4", "4.4"): "Write down the equation of the asymptote of f-inverse.",
    ("2025", "1", "4", "4.5"): "Draw the graph of f-inverse on the axes provided. Indicate the intercepts with the axes, the coordinates of ONE other point, and the asymptotes.",
    ("2025", "1", "4", "4.6"): "h is obtained when f-inverse is translated 5 units to the right. Determine the y-values of h where x > 4.",
    ("2025", "1", "1", "1.1.1"): "Solve for x: (x+5)(x-2) = 0",
    ("2025", "1", "1", "1.1.2"): "Solve for x: 5x^2 + 2 = -9x (correct to TWO decimal places)",
    ("2025", "1", "1", "1.1.3"): "Solve for x: 8x^2 > 2x",
    ("2025", "1", "1", "1.1.4"): "Solve for x: 2*2^(2x) - 9*2^x + 4 = 0",
    ("2025", "1", "1", "1.1.5"): "Solve for x: sqrt(1/sqrt(x) + 2) = 1/sqrt(x)",
    ("2025", "1", "1", "1.2"): "Solve for x and y simultaneously: 2x + y = 3 and y^2 + xy = 2",
    ("2025", "1", "1", "1.3"): "Consider the product (1 + 1/2)(1 + 1/3)(1 + 1/4)... Determine all values of n for which the product is an integer.",
    ("2024", "1", "1", "1.1.1"): "Solve for x: x(x - 3) = 0",
    ("2024", "1", "1", "1.1.2"): "Solve for x: 2x^2 + 1 = 4x (correct to TWO decimal places)",
    ("2024", "1", "1", "1.1.3"): "Solve for x: x^2 - 2x - 3 > 0",
    ("2024", "1", "1", "1.1.4"): "Solve for x: 2^(2x) - 2^(x+2) - 32 = 0",
    ("2024", "1", "1", "1.1.5"): "Solve for x: sqrt(-2x + 4) - x = 2",
    ("2024", "1", "1", "1.2"): "Solve for x and y simultaneously: x + y = -8 and xy = 15",
    ("2024", "1", "1", "1.3"): "Consider the product (1 + 1/2)(1 + 1/3)(1 + 1/4)... Determine all values of n for which the product is an integer.",
    ("2024", "1", "2", "2.1.1"): "The first term of an arithmetic series is 7. The common difference is 5 and the series contains 20 terms. Calculate the sum of this series.",
    ("2024", "1", "2", "2.1.2"): "The first term of an arithmetic series is 7. The common difference is 5 and the original series contains 20 terms. The original series is extended to 75 terms. The sum of these 75 terms is 14 400. Using sigma notation, write down an equation for the sum of the terms added to the original series.",
    ("2024", "1", "2", "2.2.1"): "The sequence of the first differences of a quadratic pattern is 1; 3; 5; ... . If T_99 of this quadratic pattern is 9 632, calculate T_98.",
    ("2024", "1", "2", "2.2.2"): "The sequence of the first differences of a quadratic pattern is 1; 3; 5; ... . Given that the third term is 32, determine the general term T_n.",
    ("2025", "1", "3", "3.1"): "The torpedo depths at the ends of the first 1, 2 and 3 seconds are 36 m, 71 m and 104 m. The first differences form a quadratic pattern. Calculate the depth at the end of 5 seconds.",
    ("2025", "1", "3", "3.2"): "The torpedo depths for the first three seconds are 36 m, 71 m and 104 m. Show that the depth after n seconds is T_n=-n^2+38n-1.",
    ("2025", "1", "3", "3.3"): "Given T_n=-n^2+38n-1 for the torpedo depth after n seconds, calculate the maximum depth reached.",
    ("2025", "1", "3", "3.4"): "Given T_n=-n^2+38n-1, after how many seconds is the torpedo at 104 m below sea level for the second time?",
    ("2024", "1", "3", "3.1"): "A circle with radius 6 cm is drawn. A second, smaller circle is drawn through the centre of the first circle and touches it internally. A third, smaller circle is drawn through the centre of the second circle and touches it internally. Write down the radius of the third circle.",
    ("2024", "1", "3", "3.2"): "A circle with radius 6 cm is drawn. Each next circle passes through the centre of the preceding circle and touches it internally. Calculate the sum of the areas of the first 10 circles.",
    ("2024", "1", "3", "3.3"): "For the nested circles, the first circle has radius 6 cm and each next radius is half the previous radius. Which circle has a diameter of 3/128 cm?",
    ("2024", "1", "4", "4.1"): "Given f(x)=a^x-1 for a>0 and B(2; -5/9) lies on f, calculate the value of a.",
    ("2024", "1", "4", "4.2"): "For f(x)=(2/3)^x-1, write down the range of f.",
    ("2024", "1", "4", "4.3"): "Sketch f(x)=(2/3)^x-1. Clearly show the intercepts with the axes and any asymptotes.",
    ("2024", "1", "4", "4.4"): "For f(x)=(2/3)^x-1, C lies on f at y=19/8. Determine C', the image of C when C is reflected about y=x.",
    ("2024", "1", "5", "5.1"): "The graph f(x)=a/(x+p)+q has domain x≠1. Write down p.",
    ("2024", "1", "5", "5.2"): "The graph f(x)=a/(x+p)+q has vertical asymptote x=1 and a line of symmetry g(x)=x-3. Determine the horizontal asymptote of f.",
    ("2024", "1", "5", "5.3"): "Given f(x)=a/(x-1)-2 and y-intercept (0;1), calculate a.",
    ("2024", "1", "5", "5.4"): "Given f(x)=-3/(x-1)-2, for which values of x is f(x)≥0?",
    ("2024", "1", "5", "5.5"): "The graph f(x)=-3/(x-1)-2 is transformed to h, whose domain and range are unchanged and whose derivative is negative on its domain. Describe one possible transformation.",
    ("2024", "1", "6", "6.1"): "For f(x)=-x^2+4x+5, calculate the coordinates of B, the turning point of f.",
    ("2024", "1", "6", "6.2"): "For f(x)=-x^2+4x+5, C(3;8) is an intersection with line g. Find A, the other x-intersection, and show line AC is y=2x+2.",
    ("2024", "1", "6", "6.3"): "EH is vertical, E lies on f(x)=-x^2+4x+5 and H lies on g(x)=2x+2. Calculate the maximum length of EH for f>g.",
    ("2024", "1", "6", "6.4"): "Given k(x)=f(x+m)=-x^2-2mx-m^2+4x+4m+5, determine m such that g(x)=2x+2 is tangent to k.",
    ("2024", "1", "7", "7.2"): "After 4 years, the value of a printer was half of its original value. Determine the rate at which the value of the printer depreciated over this period, if depreciation was calculated according to a straight-line method.",
    ("2024", "1", "7", "7.3.1"): "Tshepo borrowed R100 000 at 13.5% p.a. compounded monthly and will repay it over 5 years in monthly instalments of R2 300.98. Calculate the total interest paid over the 5 years.",
    ("2024", "1", "7", "7.3.2"): "Tshepo borrowed R100 000 at 13.5% p.a. compounded monthly over 5 years in monthly instalments of R2 300.98. On 1 March 2024, after 2 years, he paid an additional R20 000 with his instalment. He continued the original instalment. How many months earlier will he repay the loan?",
    ("2024", "1", "8", "8.1.1"): "Determine the derivative d/dx[3x-5x^2].",
    ("2024", "1", "8", "8.1.2"): "Determine g'(x) if g(x)=2/x^2-cube_root(x^7).",
    ("2024", "1", "8", "8.2"): "Determine the equation of the tangent to f(x)=x^3-4x^2+2x+3 at x=2.",
    ("2024", "1", "8", "8.3.1"): "Given f(x)=-6x^2, determine f'(x) from first principles.",
    ("2024", "1", "8", "8.3.2"): "Given f(x)=-6x^2, state how to restrict its domain so that f inverse is a function.",
    ("2024", "1", "8", "8.3.3"): "For f(x)=-6x^2, determine f inverse for f inverse(x)<=0. Give the equation y=... and its domain.",
    ("2024", "1", "9", "9.1"): "A cubic graph has turning points A(1;9) and B(5/2;8). For which values of x is f decreasing?",
    ("2024", "1", "9", "9.2"): "Given the turning points A(1;9) and B(5/2;8), write down the x-intercepts of f', the derivative of f.",
    ("2024", "1", "9", "9.3"): "The turning points of f are (1;9) and (5/2;8). For which values of x is f concave up?",
    ("2024", "1", "9", "9.4"): "The cubic f has turning points (1;9), (5/2;8), and y-intercept (0;7). Determine k such that y=f(x)+k has three positive x-intercepts.",
    ("2024", "1", "10", "10.1"): "A cyclist's speed in km/h is s'(t)=-3t^2+18t, where t is time in hours. Calculate the maximum speed reached on the ride.",
    ("2024", "1", "10", "10.2"): "A cyclist's speed in km/h is s'(t)=-3t^2+18t, where t is time in hours, and s(0)=0 at town P. The cyclist stops at town T when the speed next becomes zero. Calculate the distance from P to T.",
    ("2024", "1", "11", "11.1"): "All learners sit at least one of Mathematics (M), Tourism (T) and Geography (G). Totals: M=22, T=16, G=18. Pair-only counts: M and T but not G=5; M and G but not T=4; T and G but not M=3. Only T=6. Draw a Venn diagram representing all learners.",
    ("2024", "1", "11", "11.2"): "All learners sit at least one of Mathematics (M), Tourism (T) and Geography (G). Totals: M=22, T=16, G=18. Pair-only counts: MT only=5, MG only=4, TG only=3. Only T=6. Calculate the probability that a randomly chosen learner sits at least two subjects.",
    ("2024", "1", "11", "11.3"): "All learners sit at least one of Mathematics (M), Tourism (T) and Geography (G). Totals: M=22, T=16, G=18. Pair-only counts: MT only=5, MG only=4, TG only=3. Only T=6. Determine whether M and T are independent, supporting the answer with calculations.",
    ("2025", "1", "2", "2.1.1"): "The first three terms of an infinite geometric series are (t + 10), (t - 2), (t + 4), ... . Show that t = -2.",
    ("2025", "1", "2", "2.1.2"): "For the geometric series in Question 2.1.1, calculate T_25 and write your answer in the form b^x.",
    ("2025", "1", "2", "2.1.3"): "For the infinite geometric series in Question 2.1.1, calculate the sum to infinity.",
    ("2025", "1", "2", "2.2.1"): "Given that the sum from p = k to 117 of (4p - 1) is 26 675, write down the difference between T_14 and T_6.",
    ("2025", "1", "2", "2.2.2"): "Given that the sum from p = k to 117 of (4p - 1) is 26 675, calculate k.",
}


def _apply_prompt_override(row, default_prompt):
    """Apply a manual prompt override if one exists for this row."""
    year = str(row.get("year", "") or "").strip()
    paper = str(row.get("paper", "") or "").strip().upper().replace("P", "")
    q = str(row.get("_q", "") or "").strip()
    s = str(row.get("_s", "") or "").strip()
    for key in [(year, paper, q, s), ("*", paper, q, s)]:
        if key in PROMPT_OVERRIDES:
            return PROMPT_OVERRIDES[key]
    return default_prompt

