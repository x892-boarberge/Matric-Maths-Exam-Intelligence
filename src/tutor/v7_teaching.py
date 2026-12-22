"""Read-only, exact-question teaching. No changes to grading or authorization.

The V7 board reuses the original playbook, objectives and active-item rubric.
Historical constants never become a generated variant's constants. A narrowly
parsed quadratic adapter explains the actual signed coefficients and supports
the common informal/ misspelled transposition question without a provider.
"""
from __future__ import annotations
from functools import lru_cache
import json
from pathlib import Path
import re
from . import linked_teaching

ROOT = Path(__file__).resolve().parents[2]
TUTOR = ROOT / "data/processed/tutor"
FORMULA = "x = (−b ± √(b² − 4ac)) / (2a)"
SKILL_METHODS = {
    "stats.regression.equation": ("Enter the paired x- and y-data in regression mode. Read a as the intercept and b as the gradient in ŷ = a + bx.", "Write both coefficients with the required accuracy, then the equation; do not interchange a and b."),
    "stats.regression.predict": ("Start with the fitted regression equation ŷ = a + bx. Substitute the specified x, multiply by b, then add a.", "Round the predicted value as requested and retain the units."),
    "stats.correlation.interpret": ("Use the value of r to discuss the strength and direction of the linear relationship, not the slope.", "Check whether the prediction is within the observed data range; a strong association alone does not establish causation."),
    "stats.regression.interpret": ("Look at the coefficient of x in ŷ = a + bx. It gives the estimated change in y for one additional unit of x.", "A negative gradient represents a decrease; report its magnitude when asked for the amount of decrease."),
    "analytical_geom.distance": ("Use the distance formula d = √((x₂ − x₁)² + (y₂ − y₁)²). Identify the two endpoints before substituting.", "Keep coordinate differences in brackets and simplify the surd if requested."),
    "analytical_geom.gradient": ("Use m = (y₂ − y₁)/(x₂ − x₁). Keep the ordering of the endpoints the same in numerator and denominator.", "Check the signs and simplify the gradient."),
    "analytical_geom.inclination": ("Relate the line's gradient to its angle of inclination using tan θ = m.", "Use the correct quadrant and degree mode; inclination is measured anticlockwise from the positive x-axis."),
    "analytical_geom.line_equation": ("Find the gradient and choose a known point. Substitute into y − y₁ = m(x − x₁).", "Simplify into the required equation form."),
    "analytical_geom.translation": ("Use the fact that opposite sides of a parallelogram have equal displacement vectors.", "Apply the same horizontal and vertical displacement to the appropriate vertex."),
    "analytical_geom.tangent": ("Use the perpendicular condition: the two nonvertical gradients multiply to −1. A vertical line is perpendicular to a horizontal line.", "Construct the second line through the stated point, then solve the simultaneous line equations."),
    "analytical_geom.circle.parameter": ("Read the centre and radius from (x − a)² + (y − b)² = r². Match the signed centre coordinates to the diagram.", "Use the stated geometric relationship or substitute the point to determine the parameter."),
    "analytical_geom.circle.equation": ("Find the centre and radius. Substitute into (x − a)² + (y − b)² = r².", "The signs inside the brackets are opposite to the centre coordinates; square the radius."),
    "analytical_geom.circle.radius": ("Use the circle's centre and the given distance, tangency or translation condition to identify the radius.", "Distinguish the radius from the radius squared."),
    "analytical_geom.circle.point": ("Use the coordinates or line relationship given in the question together with the circle equation.", "Solve for the possible coordinates and check them against the diagram and conditions."),
    "analytical_geom.tangent.equation": ("The tangent is perpendicular to the radius at the point of contact. Find the radius gradient, then the tangent gradient.", "Use the point of contact in the point-gradient equation; handle vertical and horizontal lines separately."),
    "analytical_geom.angle": ("Identify the two lines forming the required angle. Use their gradients and inclinations, or the relevant circle theorem.", "Check the diagram to select the correct interior angle."),
}


def strings(value):
    if isinstance(value, str):
        return [v.strip() for v in value.splitlines() if v.strip()]
    if isinstance(value, list):
        return [v.strip() for v in value if isinstance(v, str) and v.strip()]
    return []


@lru_cache(maxsize=512)
def exact_playbook(qid):
    if not re.fullmatch(r"\d{4}_P[12]_Q\d+(?:\.\d+)*", qid or ""):
        return {}
    parent, sub = qid.split("_Q")
    try:
        book = json.loads((TUTOR / "playbooks" / (parent + "_Q" + sub.split(".")[0] + ".json")).read_text(encoding="utf-8-sig"))
        entries = book.get("subquestions")
        entry = (entries.get(sub) if isinstance(entries, dict) else
                 next((v for v in entries if isinstance(v, dict) and v.get("question_id") == qid), None)
                 if isinstance(entries, list) else None)
        # The key alone is insufficient if an explicit identity disagrees.
        if isinstance(entry, dict) and entry.get("question_id", qid) == qid:
            return entry
    except (OSError, ValueError, TypeError):
        pass
    return {}


@lru_cache(maxsize=1)
def _objectives():
    out = {}
    for path in sorted((TUTOR / "teaching_objectives").glob("*.json")):
        try:
            obj = json.loads(path.read_text(encoding="utf-8-sig"))
            if isinstance(obj, dict) and isinstance(obj.get("question_id"), str):
                out.setdefault(obj["question_id"], []).append(obj)
        except (OSError, ValueError):
            continue
    return out


def _normal(text):
    return re.sub(r"\s+", "", str(text).lower()).replace("−", "-").replace("²", "^2")


def _unique(values, limit=6):
    return list(dict.fromkeys(v for v in values if v))[:limit]


def _transfer(text):
    """Only qualitative source text transfers across parameter changes.
    Mathematically specific formulas/values are instead built from active
    variant steps below. Avoid copying numerical answers from the anchor.
    """
    return isinstance(text, str) and not re.search(r"\d", text)


def _signed(n, variable=""):
    return ("+" if n >= 0 else "−") + (str(abs(n)) if not variable or abs(n) != 1 else "") + variable


def quadratic(prompt, skill):
    """Strict integer quadratic transfer/factor forms; no arbitrary math eval."""
    if not str(skill).startswith("algebra.quadratic") or "inequal" in skill:
        return None
    s = _normal(prompt)
    s = re.sub(r"^solve(?:forx:?)?:?", "", s)
    # Stop at the question's rounding instruction, rather than matching
    # numbers exposed elsewhere in a prompt.
    s = s.split(",")[0].split("(correctto")[0].rstrip(".")
    m = re.fullmatch(r"([+-]?\d*)x\^2([+-]\d+)=([+-]?\d*)x", s)
    if m:
        def val(x):
            return -1 if x == "-" else 1 if x in ("", "+") else int(x)
        a,c,r = val(m[1]),int(m[2]),val(m[3])
        b=-r
        if a and r:
            return {"kind":"formula","a":a,"b":b,"c":c,"rhs":r,
                    "standard":(str(a) if a != 1 else "")+"x²"+_signed(b,"x")+_signed(c)+"=0"}
    m = re.fullmatch(r"\(x([+-]\d+)\)\(x([+-]\d+)\)=0", s)
    if m:
        return {"kind":"factors","constants":(int(m[1]),int(m[2]))}
    return None


def _operation(r):
    return f"add {abs(r)}x" if r < 0 else f"subtract {r}x"


def _formula_steps(q, demonstration):
    a,b,c,r = (q[k] for k in ("a","b","c","rhs"))
    d=b*b-4*a*c
    if d < 0:
        return []
    # Preserve the source's numerical demonstration rather than inventing
    # rounded answers. The explanatory lines use independently parsed terms.
    return [
        {"explanation":f"First {_operation(r)} on both sides. That makes the right-hand side zero. The sign of the transferred term changes because we use the inverse operation.",
         "working":q["standard"],"check":"Which signed coefficient is attached to x?"},
        {"explanation":"Compare with ax² + bx + c = 0. Read the coefficients only AFTER rearranging.",
         "working":f"a = {a}, b = {b}, c = {c}","check":"What would happen if you copied the sign of the term on the original right-hand side?"},
        {"explanation":"Write the quadratic formula, then substitute all three signed coefficients. Use brackets around negative numbers.",
         "working":FORMULA + f"\nx = (−({b}) ± √(({b})² − 4({a})({c}))) / (2({a}))",
         "check":"Why do we keep the ± sign?"},
        {"explanation":"Simplify the discriminant under the square root before finding the two branches.",
         "working":f"b² − 4ac = {d}","check":"Evaluate the plus branch and the minus branch separately."},
        {"explanation":"Keep both valid roots; if rounding is requested, round only at the end.",
         "working":demonstration[-1] if demonstration else "Evaluate both branches.","check":"Check the requested accuracy."},
    ]


def _factor_steps(q, demonstration):
    h,k=q["constants"]
    return [
        {"explanation":"The product can equal zero only if at least one factor is zero. Do not expand unnecessarily.",
         "working":f"x{_signed(h)}=0  or  x{_signed(k)}=0","check":"Why do we use 'or' instead of 'and'?"},
        {"explanation":f"Isolate x in each equation separately: {'subtract' if h>0 else 'add'} {abs(h)} from the first and {'subtract' if k>0 else 'add'} {abs(k)} from the second (on both sides).",
         "working":f"x = {-h}  or  x = {-k}","check":"Substitute each root into its corresponding factor to check."},
    ]


def mark_criteria(anchor, variant=None):
    if variant is not None:
        rows = variant.get("step_scheme") or []
    else:
        from .step_grader import load_steps
        qid = getattr(anchor, "problem_id", "")
        rows = load_steps(question_id=qid).get(qid, []) if qid else []
    if not isinstance(rows, list):
        return []
    primary=[r for r in rows if isinstance(r,dict) and (r.get("method_group") or "A")=="A"]
    if not primary and rows and isinstance(rows[0],dict):
        group=rows[0].get("method_group") or "A"
        primary=[r for r in rows if isinstance(r,dict) and (r.get("method_group") or "A")==group]
    return [{"description":str(r["desc"]), "marks":r["marks"]} for r in primary
            if isinstance(r.get("desc"),str) and type(r.get("marks")) is int and r["marks"]>0]


def _compatible(qid, current, authored):
    # The 2025 P2 Q5–11 source playbooks predate the finer runtime labels.
    # Only exact question identity plus these explicitly audited families
    # permits consumption; never remap the actual assessment skill.
    if current==authored:
        return True
    if not re.fullmatch(r"2025_P2_Q(?:[5-9]|10|11)(?:\.\d+)+",qid):
        return False
    return ((current.startswith("trig.") and authored in {"trig.identities","trig.proof","trig.graph","trig.inequality","trig.3d"})
            or (current.startswith("euclidean.") and authored in {"geometry.circle","geometry.proportion","geometry.area_ratio","geometry.similarity"}))


def teaching_context(anchor, variant=None):
    """Adapt the exact playbook to active content, without inferring diagnosis."""
    qid=getattr(anchor,"problem_id","")
    skill=getattr(anchor,"skill_id","")
    entry=exact_playbook(qid)
    if not _compatible(qid,skill,entry.get("skill_id",skill)):
        entry={}
    objs=[o for o in _objectives().get(qid,[]) if _compatible(qid,skill,o.get("skill_id",skill))]
    prompt=(variant or {}).get("variant_question",anchor.prompt)
    expected=(variant or {}).get("expected_answer") or (variant or {}).get("expected") or (anchor.expected_answer if variant is None else "")
    q=quadratic(prompt,skill)
    steps=strings((variant or {}).get("demonstration") or (variant or {}).get("answer_book_layout"))
    if variant is None:
        steps=strings(entry.get("answer_book_layout") or entry.get("worked_solution") or entry.get("demonstration"))
    hints=[]; reasons=[]; risks=[]; diagnostics=[]
    hints+=strings(entry.get("hint_ladder") or entry.get("hints"))
    hints+=strings(entry.get("fast_path"))+strings(entry.get("hack"))+strings(entry.get("presentation"))
    reasons+=strings(entry.get("conceptual_explanation"))
    risks+=strings(entry.get("trap"))+strings(entry.get("fatal_error"))+strings(entry.get("diagnosis"))
    evidence=entry.get("common_error_evidence")
    if isinstance(evidence,dict):
        hints+=strings(evidence.get("teaching_response"))
        diagnostics+=strings(evidence.get("summary"))
    for obj in objs:
        lesson=obj.get("lesson") or {}
        if isinstance(lesson,dict):
            reasons+=strings(lesson.get("why"))
            hints+=strings(obj.get("learner_message"))
            if not hints:
                hints+=strings(lesson.get("concept"))
        source=obj.get("dbe_source")
        if isinstance(source,dict):
            diagnostics+=strings(source.get("documented_error_summary"))
    if variant is not None:
        hints=[v for v in hints if _transfer(v)]
        reasons=[v for v in reasons if _transfer(v)]
        risks=[v for v in risks if _transfer(v)]
        diagnostics=[v for v in diagnostics if _transfer(v)]
        hints=strings(variant.get("hint_ladder") or variant.get("hints"))+strings(variant.get("fast_path"))+hints
        risks=strings(variant.get("fatal_error"))+strings(variant.get("trap"))+risks
        # Registered teaching interventions tied to this variant's synthetic
        # error examples are warnings, never evidence of a learner error.
        from .drill import misconception_info
        for example in variant.get("misconception_examples") or []:
            if isinstance(example,dict) and isinstance(example.get("expected_misconception_id"),str):
                info=misconception_info(example["expected_misconception_id"]) or {}
                risks += [r for r in strings(info.get("intervention")) if _transfer(r)]

    criteria=mark_criteria(anchor,variant)
    if not hints and not reasons:
        # Exact skill-specific method cues for the legacy items that have a
        # memo rubric but no authored playbook. These are not DBE findings.
        extra=SKILL_METHODS.get(skill)
        if extra:
            hints=list(extra)
            reasons=[hints[0]]
        elif criteria:
            # No fabricated formula: the active rubric names the first
            # method action. Some descriptors are numeric; they are from
            # this active item, never the historical anchor for a variant.
            hints=[f"Begin with the marking criterion: {criteria[0]['description']}."]
    if q and q["kind"]=="formula":
        principle="A quadratic formula uses a, b and c from ax² + bx + c = 0. First make the equation equal to zero; then substitute the signed coefficients."
        hints=[f"First {_operation(q['rhs'])} on both sides: {q['standard']}.", f"Identify a = {q['a']}, b = {q['b']}, c = {q['c']}.", FORMULA]
        risks=["Do not copy the sign of the x-term from the original right-hand side. Use the coefficient after rearranging.",
               "Keep both real roots, including negative roots; round only at the end."]+risks
        explanations=_formula_steps(q,steps)
    elif q and q["kind"]=="factors":
        principle="A product can equal zero only if at least one factor is zero. Set each factor equal to zero separately."
        hints=["Set each bracket equal to zero separately.","Use the inverse operation on both sides to isolate x. Keep both roots and join them with 'or'."]
        risks=["Do not copy the constant's sign as the root. Isolate x and check both solutions."]+risks
        explanations=_factor_steps(q,steps)
    else:
        principle=next(iter(reasons or hints), "")
        explanations=[]
    adapted=linked_teaching.sequence_steps(skill,variant) or linked_teaching.loan_steps(skill,variant)
    if adapted:
        explanations=adapted
        principle=adapted[0]["explanation"]
        hints=[x["explanation"] for x in adapted]
    # On the walkthrough, the original mathematical demonstration stays
    # unchanged. Other topics use the rubric and transferable playbook cues
    # instead of inventing a line-by-line association or DBE claim.
    if not explanations and steps:
        explanations=[{"working":s,"explanation":"","check":""} for s in steps]
    return {"question_id":qid,"skill":skill,"playbook_found":bool(entry),"objective_ids":[o.get("objective_id") for o in objs],
            "principle":principle,"hints":_unique(hints),"risks":_unique(risks,3),
            "diagnostic_evidence":_unique(diagnostics,2),"mark_criteria":criteria,
            "explanations":explanations,"quadratic":q,"prompt":prompt,"expected":expected,
            "linked_guidance":linked_teaching.bridge(qid,variant)}


def _asks_transposition(text):
    # Common learner spellings: transpose, transporse, tranporse, tranpose.
    return bool(re.search(r"\btran(?:s)?po\w*|chang\w*\s+(?:the\s+)?sign|mov\w*\s+.{0,35}(?:side|across)", text.lower()))


def answer_comment(ctx, comment, active, mode, history):
    """Answer supported intentions in context, never certify marks."""
    t=comment.lower().strip().lstrip("#").strip()
    compact=_normal(active)
    q=ctx["quadratic"]
    style={"teach_first":"Let me show you. ","explore_first":"Good question. Think about the operation: ",
           "interactive_hybrid":"Let's work through it together. "}[mode]
    if re.search(r"\b(thank|thanks|thank you|i understand|i get it now)\b",t):
        return "You're welcome. Try the next step in your notebook and I'll help if you get stuck.",True
    transpose=_asks_transposition(t)
    if q and q["kind"]=="formula":
        a,b,c,r=(q[k] for k in ("a","b","c","rhs"))
        wrong=(str(a) if a!=1 else "")+"x^2"+("+" if r>0 else "-")+str(abs(r))+"x"+("+" if c>=0 else "-")+str(abs(c))+"=0"
        observed_wrong=compact==_normal(wrong) or bool(re.fullmatch(rf"b={r}",compact))
        if observed_wrong or transpose or re.search(r"standard form|why.*(?:positive|negative)|\bwhy b\b",t):
            correction="The x-term on your line has the wrong sign. " if observed_wrong else ""
            return (style+correction+f"Yes, transposing means applying the inverse operation to both sides. "
                    f"Here {_operation(r)} on both sides, giving {q['standard']}. "
                    f"Now b = {b}, not {r}. Can you identify a and c?"),True
        if re.search(r"\b(?:coefficient|coefficients|formula)\b|a\s*,\s*b|\bwhat (?:is|are) [abc]\b",t):
            return (style+f"Compare {q['standard']} with ax² + bx + c = 0: a = {a}, b = {b}, c = {c}. "
                    f"Use {FORMULA}. Substitute those values in brackets before evaluating the discriminant."),True
        if re.search(r"discriminant|square root|under the root|\bround",t):
            return (style+f"The discriminant is b² − 4ac. Here it is ({b})² − 4({a})({c}) = {b*b-4*a*c}. "
                    "Calculate the plus and minus branches separately. Keep calculator precision until the final answer."),True
    if q and q["kind"]=="factors":
        h,k=q["constants"]
        if transpose:
            if compact and re.fullmatch(rf"(?:x={-h}orx={-k}|x={-k}orx={-h})",compact):
                return (style+"You have both correct roots already. "
                        f"The transposition is the intermediate step: x{_signed(h)}=0 and separately x{_signed(k)}=0. "
                        "Apply the inverse operation to both sides of each equation. That explains the signs in your answer; join the roots with 'or'."),True
            split_h=_normal(f"x{_signed(h)}=0")
            split_k=_normal(f"x{_signed(k)}=0")
            # Explicitly recognize the student's actual intermediate line,
            # including either order of the two equations.
            split_both=compact in {split_h+"or"+split_k,split_k+"or"+split_h}
            if split_both:
                return (style+"Yes! You have correctly set each factor equal to zero. This is exactly where you transpose. "
                        f"From x{_signed(h)}=0, {'subtract' if h>0 else 'add'} {abs(h)} on both sides; x = {-h}. "
                        f"From x{_signed(k)}=0, {'subtract' if k>0 else 'add'} {abs(k)} on both sides. "
                        "What do you get for that second root? Join your roots with 'or'."),True
            for n in (h,k):
                if compact==_normal(f"x{_signed(n)}=0"):
                    return (style+"Yes, this is the isolation step. "
                            f"{'Subtract' if n>0 else 'Add'} {abs(n)} on both sides of x{_signed(n)}=0. "
                            "Now write x on its own. Remember the other factor as well."),True
            return (style+"First set each factor equal to zero, then transpose the constants separately. "
                    f"From x{_signed(h)}=0, {'subtract' if h>0 else 'add'} {abs(h)} on both sides. "
                    f"Apply the inverse operation to x{_signed(k)}=0 too. What roots do you obtain?"),True
        if re.search(r"zero|factor|bracket|principle|rule behind",t):
            return (style+ctx["principle"]+f" If neither factor were zero, their product would not be zero. Here x{_signed(h)}=0 or x{_signed(k)}=0. "
                    "We isolate x by applying the same inverse operation to both sides of each equation. That preserves equality."
                    + (" Which bracket would you solve first, and what inverse operation would you use?" if mode=="explore_first" else "")),True
    if transpose:
        hint=ctx["hints"][0] if ctx["hints"] else ctx["principle"]
        if hint:
            return ("Transposing means applying the same inverse operation on both sides of an equation. "
                    "For this particular question, " + hint + " Which term are you moving?"),False
    if re.search(r"\bmarks?\b|marking|memo",t) and ctx["mark_criteria"]:
        items=["%s mark%s: %s"%(r["marks"],"" if r["marks"]==1 else "s",r["description"]) for r in ctx["mark_criteria"]]
        return ("Here is the marking route for this question:\n"+"\n".join(items)+"\nShow your working; the actual assessment is separate."),True
    if re.search(r"mistake|error|trap|lose|wrong|careful",t) and ctx["risks"]:
        return ("Watch out for this: "+ctx["risks"][0]+" This is a common risk, not a diagnosis of your work."),True
    # Recognise a proposed method, not a proven answer. Keep this narrow:
    # the learner's own idea must match the active mathematical skill.
    if not re.search(r"\b(?:not|wrong|instead|difference rather than)\b",t):
        if ctx.get("skill","").startswith("sequences.gp.") and re.search(r"common ratio|divide (?:the )?(?:consecutive|second)",t):
            return "Yes, finding the common ratio is a useful first step. Divide the second term by the first, then check the third divided by the second. What expression do you obtain?",True
        if ctx.get("skill","").startswith("sequences.ap.") and re.search(r"common difference|subtract (?:the )?first",t):
            return "Yes, start with the common difference. Check the change between consecutive terms, then use the term indices in this question. Show that calculation in your notebook.",True
    if re.search(r"why|how|what|start|help|stuck|next|understand|try",t):
        if ctx["hints"]:
            # Use preceding teacher turns to avoid repeating an identical hint.
            prior="\n".join(h["content"] for h in history if h["role"]=="assistant")
            available=[x for x in ctx["hints"] if x not in prior]
            hint=(available or ctx["hints"][-1:])[0]
            return (style+hint+" "+("What would you write next?" if mode=="explore_first" else "Try that step and tell me where you get stuck.")),True
        if ctx["principle"]:
            return style+ctx["principle"]+" Which specific part is unclear?",False
    return "",False


def accepts_advisory(ctx, comment, text):
    """Conservative necessary relevance checks for the founder's exact cases.
    Other language-model responses remain advisory and human-reviewable.
    """
    q=ctx["quadratic"]
    if not q:
        return True
    t=comment.lower()
    compact=_normal(text)
    if q["kind"]=="formula":
        # Reject explicit incompatible integer coefficient claims. Even a
        # correct discussion of an incorrect candidate may be withheld: a
        # reliable native correction is preferable to contradictory advice.
        for name in ("a","b","c"):
            vals=re.findall(rf"(?<![a-z]){name}=([+-]?\d+)(?![\d.])",compact)
            if any(int(v)!=q[name] for v in vals):
                return False
        if _asks_transposition(t) or "standard form" in t:
            term=f"{abs(q['rhs'])}x"
            operation="add" if q["rhs"]<0 else "subtract"
            return (term in compact and operation in compact and
                    (_normal(q["standard"]) in compact or f"b={q['b']}" in compact or f"b=+{q['b']}" in compact))
        if re.search(r"coefficient|\bformula\b|a\s*,\s*b",t):
            return all(re.search(rf"{name}=\+?{q[name]}(?!\d)",compact) for name in ("a","b","c")) and ("4ac" in compact or "quadraticformula" in compact)
    elif q["kind"]=="factors" and _asks_transposition(t):
        return any(word in compact for word in ("factor","bracket")) and any(word in compact for word in ("subtract","add","inverse"))
    return True
