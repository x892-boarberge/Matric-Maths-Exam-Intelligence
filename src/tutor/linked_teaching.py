"""Evidence-preserving shared curriculum context. No marks or learner history written."""
from fractions import Fraction
from functools import lru_cache
import json
from pathlib import Path

# Explicit dependencies reconciled with the 2025 P1 playbooks and exam question
# structure. A shared numeric set is not by itself a prerequisite relationship.
FAMILIES = (
    ("2025_P1_Q2.1.1", "2025_P1_Q2.1.2", "2025_P1_Q2.1.3"),
    ("2025_P1_Q2.2.1", "2025_P1_Q2.2.2"),
    ("2025_P1_Q7.3.1", "2025_P1_Q7.3.2"),
    ("2024_P1_Q7.3.1", "2024_P1_Q7.3.2"),
    ("2025_P1_Q5.1", "2025_P1_Q5.2", "2025_P1_Q5.3.1", "2025_P1_Q5.3.2",
     "2025_P1_Q5.4", "2025_P1_Q5.5", "2025_P1_Q5.6"),
)

POLICIES = {
    "teach_first": (
        "Ms Thandokazi: Teach First. With learner consent, explain the shared playbook using a verified "
        "practice example, one operation at a time. Explain why, ask a short understanding check, "
        "then let the learner attempt independently. If the learner is already correct, acknowledge "
        "their specific method and avoid redundant teaching."
    ),
    "explore_first": (
        "Mr Ndaba: Explore First. Invite the learner to propose an approach in the notebook or "
        "teacher comment. Treat their proposal as evidence. Acknowledge valid reasoning specifically, "
        "then ask one purposeful question. If incorrect, point to the actual first error and give a "
        "small targeted hint from the shared playbook. If the learner asks for teaching, is stuck, "
        "or has an observed unresolved error, explicitly model that step from the same verified "
        "playbook; do not endlessly ask the learner to guess."
    ),
    "interactive_hybrid": (
        "Ms Theo Muleya: Interactive Hybrid. Begin with a short exploratory question when the "
        "learner has not shown a method. When the learner requests an explanation, is stuck, "
        "or shows an incorrect step, switch to explicit teaching of the relevant shared playbook "
        "step; after a valid step, return to exploration. Switch based on actual learner evidence "
        "or a stated preference, not an invented ability or history."
    ),
}


def teaching_stage(mode, comment, active, observed_error=False):
    """Select a pedagogy for this turn, not a mastery decision."""
    import re
    explicit = bool(re.search(r"\b(?:teach|explain|show me|walk me|help|stuck|don't know|do not know|not sure|cannot|can't)\b", comment, re.I))
    if mode == "teach_first":
        return "teach"
    return "teach" if explicit or observed_error else "explore"


@lru_cache(maxsize=1)
def _catalogue_families():
    try:
        path=Path(__file__).resolve().parents[2]/"reports/critical-remediation/examiner_variant_inventory.json"
        rows=json.loads(path.read_text(encoding="utf-8"))["linked_families"]
        return tuple(tuple(row["question_ids"]) for row in rows.values() if row["source_common_sets"]>=10)
    except (OSError,ValueError,TypeError,KeyError):
        return ()


def family(qid):
    known=next((list(group) for group in FAMILIES if qid in group), None)
    if known:return known
    matches=[list(group) for group in _catalogue_families() if qid in group]
    return matches[0] if len(matches)==1 else []


def bridge(qid, variant=None):
    """Safe guidance from a known prerequisite; no unverified learner claim.
    Numeric facts from a variant are used only when they belong to that item.
    """
    if qid.endswith("Q2.1.2") and qid.startswith("2025_P1"):
        return "Use the value of t and the common ratio from 2.1.1 to form the first term and common ratio. The same series continues; use the term formula, not the sum formula."
    if qid == "2025_P1_Q2.1.3":
        return "Keep the same first term and common ratio from 2.1.1. You do not need to add the first 25 terms. Check that the absolute value of the common ratio is less than 1 before using the infinite-sum formula."
    if qid == "2025_P1_Q2.2.2":
        return "Keep the same arithmetic term rule from 2.2.1. Use its common difference and last term. Count both endpoints of the sum: the number of terms is upper index minus starting index plus one."
    if qid == "2025_P1_Q7.3.2":
        return "Continue the same loan from 7.3.1. Use the number of regular payments, not elapsed months including the missed payments. Calculate the outstanding balance at the last regular payment, then add one month of interest."
    if qid == "2024_P1_Q7.3.2":
        return "Continue the same loan and instalment from 7.3.1. Find the balance at the extra-payment date, subtract the extra payment, then calculate the remaining period."
    if qid in FAMILIES[-1][1:]:
        return "Keep the same two graphs and their given points throughout Question 5. Use any established coordinates or equations from the earlier parts when relevant; do not assume an equation that this part asks you to establish."
    return ""


def _step(explanation, working, check=""):
    return dict(explanation=explanation, working=working, check=check)


def sequence_steps(skill, variant):
    """Adapt the original sequence playbook to actual variant parameters.

    The only numeric values used are from the active verified item. Empty
    means this parameter schema is not supported; callers retain the source.
    """
    if not variant:
        return []
    p = variant.get("parameters") or {}
    try:
        if skill in {"sequences.gp.ratio", "sequences.gp.term", "sequences.gp.sum_infinity"}:
            a, second, third = (int(p[k]) for k in ("first_term","second_term","third_term"))
            r = Fraction(second,a)
            if r != Fraction(third,second):
                return []
            if skill == "sequences.gp.ratio":
                # Authored proof is the source of the actual expressions.
                lines = variant["demonstration"].splitlines()
                if len(lines) < 3:
                    return []
                return [
                    _step("A geometric sequence has a constant ratio, not a constant difference. Divide consecutive terms and equate the ratios.",lines[0],"Why would subtracting consecutive terms be wrong here?"),
                    _step("Cross multiply the two fractions, with nonzero denominators. Expand both sides and collect like terms.", "\n".join(lines[1:-1]),"Which terms cancel on both sides?"),
                    _step("Solve the resulting linear equation. Substitute the value back into the three terms to check both ratios.",lines[-1]+f"\n{a}, {second}, {third}\nr = {r}","Do the two ratios agree?"),
                ]
            if skill == "sequences.gp.term":
                n=int(p["term_index"])
                return [
                    _step("Use the first term and common ratio of the same geometric sequence. The ratio can be negative.",f"a = {a}\nr = {second}/{a} = {r}","What does a negative ratio tell us about the signs?"),
                    _step("The term formula has n−1 because the first term has zero multiplications by the ratio.", f"T_n = ar^(n-1)\nT_{n} = {a}({r})^({n}-1)","Which exponent belongs to this term?"),
                    _step("Simplify using the laws of exponents. Keep the requested power form rather than a long decimal.",variant["expected_answer"],"Check the sign of the power and the requested answer form."),
                ]
            if abs(r)>=1:
                return []
            return [
                _step("An infinite geometric sum exists only when the absolute value of the common ratio is less than one.", f"a = {a}\nr = {r}\n|r| < 1", "Why is a negative ratio allowed?"),
                _step("Use the infinite-sum formula, not the finite-sum or term formula. Keep the negative ratio in brackets.", f"S_inf = a/(1-r)\nS_inf = {a}/(1-({r}))"),
                _step("Simplify the denominator and give the exact sum.",variant["expected_answer"],"Why does subtracting a negative ratio increase the denominator?"),
            ]
        if skill=="sequences.ap.difference":
            d=int(p["common_difference"]); c=int(p["constant"])
            return [
                _step("The coefficient of the index is the common difference; each move of one index changes the term by d.",f"d = {d}","How many steps separate term 6 and term 14?"),
                _step("The difference between two indexed terms is the number of index steps multiplied by the common difference.",f"T_14 - T_6 = {d}(14-6)\nT_14 - T_6 = {8*d}","Why is the answer not simply d?"),
            ]
        if skill=="sequences.ap.sum":
            d,c,u,total=(int(p[k]) for k in ("common_difference","constant","upper_index","sum_total"))
            last=d*u+c
            rule=f"{d}k"+(f"+{c}" if c>=0 else str(c))
            return [
                _step("The sum starts at an unknown k, not at 1. Count both endpoints.",f"n = {u} - k + 1 = {u+1} - k","Why is the extra one necessary?"),
                _step("Use the same term rule to find the first and last terms of this partial series.",f"a = {rule}\nT_{u} = {last}"),
                _step("Substitute the symbolic first term and term count into the arithmetic sum formula before solving for k.",f"S_n = n/2(a+l)\n{total} = ({u+1}-k)/2({rule}+{last})"),
                _step("Expand, simplify and solve the quadratic equation.",p["quadratic_equation"]),
                _step("Reject any root that is not a valid integer index in the stated range. Check the sum by substitution.",variant["expected_answer"]),
            ]
    except (KeyError,TypeError,ValueError,ZeroDivisionError):
        return []
    return []


def loan_steps(skill, variant):
    if not variant or skill not in {"finance.loan.n","finance.loan.final"}:
        return []
    p=variant.get("parameters") or {}
    if "annual_rate_bps" not in p or "missed_months" not in p:
        return []
    try:
        principal,payment,missed,bps=(int(p[k]) for k in ("principal","payment","missed_months","annual_rate_bps"))
        rate=f"i = {bps/10000:g}/12"
        regular=int(p["full_payments_before_final"]); elapsed=int(p["total_months"])
        if skill=="finance.loan.n":
            return [
                _step("Work in months. Convert the annual percentage to a monthly decimal rate; keep this exact expression on your calculator.",rate),
                _step("No payment is made during the missed months, but the loan earns compound interest.",f"B = {principal}(1+i)^{missed}","Why is the original principal not the balance used to start the annuity?"),
                _step("At the focal date, the balance equals the present value of the remaining monthly repayments.",f"{principal}(1+i)^{missed} = {payment}(1-(1+i)^(-n))/i"),
                _step("Isolate the exponential term, then take logarithms. Keep calculator precision.",f"n ≈ {float(p['continuous_n']):.3f}"),
                _step("Round up to count the final payment month. Add the missed months to obtain total elapsed time.",f"{missed} + {regular+1} = {elapsed} months"),
            ]
        return [
            _step("Use the same repayment schedule. Count regular repayments only, excluding the missed months and the final payment.",rate+f"\nRegular payments = {regular}"),
            _step("Accumulate the initial loan from its date to immediately after the last regular payment. Accumulate the regular payments to exactly the same date.",f"A = {principal}(1+i)^{missed+regular}\nF = {payment}((1+i)^{regular}-1)/i"),
            _step("Subtract to find the outstanding balance. Keep unrounded calculator values.", "B = A - F"),
            _step("The last payment happens one month later. Multiply the remaining balance by one more monthly interest factor; round currency only at the end.",f"Final payment = B(1+i)\n{variant['expected_answer']}"),
        ]
    except (KeyError,ValueError,TypeError):
        return []


def graph_spec(qid, variant):
    """Only the 2025 P1 Q5 given-graph family, not generic/answer diagrams."""
    if qid not in FAMILIES[-1] or not variant:
        return None
    p=variant.get("parameters") or {}
    try:
        h,k,x,y=(int(p[t]) for t in ("vertex_x","vertex_y","intersection_x","intersection_y"))
        a=Fraction(p["parabola_a_numerator"],p["parabola_a_denominator"])
        b=Fraction(p["hyperbola_numerator"])
        if not (a<0 and b<0 and x!=h and a*(x-h)**2+k==b/(x-h)+k==y):
            return None
        if not all(abs(v)<=100 for v in (h,k,x,y,a,b)):
            return None
        return {"kind":"parabola_hyperbola","h":h,"k":k,"a":float(a),"b":float(b),"x":x,"y":y}
    except (KeyError,TypeError,ValueError,ZeroDivisionError):
        return None
