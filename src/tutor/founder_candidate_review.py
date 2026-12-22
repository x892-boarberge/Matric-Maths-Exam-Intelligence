"""Explicit local V7 synthetic review only; never production authorization.

Only exact independently recalculated 2024 P2 Q1 statistics candidates and corrected
2024 P1 Q3.3 candidate packets are eligible. The signed content registry and normal pool resolver are unchanged.
"""
from contextlib import contextmanager
from contextvars import ContextVar
from hashlib import sha256
import json
from pathlib import Path
from .variant_pool_identity import validate_pool_root, validate_variant_identity

ROOT=Path(__file__).resolve().parents[2]
QID="2024_P2_Q1.1"
PACKET=ROOT/"reports/critical-remediation/paper2-candidates/review_packet.json"
CANDIDATE=PACKET.with_name(QID+"_pool.json")
SOURCE=ROOT/"data/processed/tutor/variant_pools"/(QID+"_pool.json")
_ENABLED=ContextVar("founder_candidate_review",default=False)

@contextmanager
def scope(enabled):
    token=_ENABLED.set(enabled is True)
    try:
        yield
    finally:
        _ENABLED.reset(token)

def enabled():
    return _ENABLED.get()

def selected(anchor):
    if not enabled():
        return None,[]
    if anchor.problem_id in EXAMINER_GP_SKILLS:
        return examiner_gp_review(anchor)
    if anchor.problem_id=="2024_P1_Q3.3" and anchor.skill_id=="sequences.gp.term":
        return corrected_q33()
    if anchor.problem_id in STAT_REVIEW_SKILLS:
        return statistics_review(anchor)
    if anchor.problem_id!=QID or anchor.skill_id!="stats.regression.equation":
        return None,[]
    try:
        raw=CANDIDATE.read_bytes()
        packet=json.loads(PACKET.read_text(encoding="utf-8"))
        digest=sha256(raw).hexdigest()
        if (packet["question_id"]!=QID or packet["production_authorized"] is not False
                or packet["status"]!="UNSIGNED_REVIEW_ONLY"
                or packet["candidate_sha256"]!=digest
                or packet["source_sha256"]!=sha256(SOURCE.read_bytes()).hexdigest()
                or packet["native_behavioral_scenarios"]!=180):
            return None,[]
        pool=json.loads(raw)
        items=pool["variants"]
        if (not validate_pool_root(pool,year=2024,paper="P2",subquestion="1.1")
                or len(items)!=10 or len({v["variant_id"] for v in items})!=10
                or [v["variant_id"] for v in items]!=packet["retained"]
                or any(validate_variant_identity(v,year=2024,paper="P2",subquestion="1.1",skill_id=anchor.skill_id) for v in items)):
            return None,[]
        return digest,items
    except (OSError,ValueError,KeyError,TypeError):
        return None,[]


STAT_REVIEW_SKILLS = {
    "2024_P2_Q1.2":"stats.correlation.r",
    "2024_P2_Q1.3":"stats.regression.predict",
    "2024_P2_Q1.4":"stats.mean",
    "2024_P2_Q1.5":"stats.standard_deviation.invariance",
    "2024_P2_Q1.6":"stats.regression.outlier",
}

def statistics_review(anchor):
    """Exact math/control audited subset; misconception positives pending.
    Not accessible outside the isolated founder synthetic review context.
    """
    qid=anchor.problem_id
    if not enabled() or STAT_REVIEW_SKILLS.get(qid)!=anchor.skill_id:
        return None,[]
    try:
        packet=json.loads(PACKET.with_name("statistics_audit.json").read_text(encoding="utf-8"))
        row=next(r for r in packet["pools"] if r["question_id"]==qid)
        if (packet["production_authorized"] is not False or row["release_authorized"] is not False
                or row["items"]!=30 or row["independent_maths_passed"]!=30
                or row["native_controls_passed"]!=120 or row["native_controls_attempted"]!=120
                or row["failures"] or len(row["retained"])!=10):
            return None,[]
        raw=SOURCE.with_name(qid+"_pool.json").read_bytes()
        if sha256(raw).hexdigest()!=row["sha256"]:
            return None,[]
        pool=json.loads(raw)
        sub=qid.split("_Q")[1]
        if not validate_pool_root(pool,year=2024,paper="P2",subquestion=sub):
            return None,[]
        by_id={v["variant_id"]:v for v in pool["variants"]}
        if len(by_id)!=30 or len(set(row["retained"]))!=10:
            return None,[]
        chosen=[by_id[vid] for vid in row["retained"]]
        if any(validate_variant_identity(v,year=2024,paper="P2",subquestion=sub,skill_id=anchor.skill_id) for v in chosen):
            return None,[]
        digest=sha256(json.dumps(chosen,sort_keys=True,ensure_ascii=False,separators=(",",":")).encode()).hexdigest()
        return (digest,chosen) if digest==row["candidate_items_sha256"] else (None,[])
    except (OSError,ValueError,KeyError,TypeError,StopIteration):
        return None,[]


def q33_mathematics(item):
    """Check the exact fraction chain in the corrected working independently."""
    from fractions import Fraction
    import re
    p=item["parameters"]
    r=p["initial_radius"]
    n=p["target_circle_index"]
    d=Fraction(p["target_diameter_numerator"],p["target_diameter_denominator"])
    power=Fraction(1,2)**(n-1)
    if 2*r*power!=d or item["expected_answer"]!=f"n = {n}":
        return False
    # Every fractional equality in the actual corrected exponent line must
    # denote the same value, including the explicit power at the end.
    line=item["demonstration"].splitlines()[3]
    m=re.fullmatch(r"\(1/2\)\^\(n-1\)\s*=\s*(\d+/\d+)\s*=\s*(\d+/\d+)\s*=\s*\(1/2\)\^(\d+)",line)
    return bool(m and Fraction(m[1])==Fraction(m[2])==power and int(m[3])==n-1)

def corrected_q33():
    """Use only the corrected, independently checked bytes, never recovery."""
    qid="2024_P1_Q3.3"
    reports=ROOT/"reports/critical-remediation"
    try:
        record=json.loads((reports/"ten_variant_selection_manifest.json").read_text(encoding="utf-8"))["selections"][qid]
        audit=json.loads((reports/"ten_variant_signature_packet.json").read_text(encoding="utf-8"))["pools"][qid]["candidate_audit"]
        raw=(ROOT/"data/processed/tutor/variant_pools"/(qid+"_pool.json")).read_bytes()
        if sha256(raw).hexdigest()!=record["source_sha256"] or audit["failure_count"]!=0 or audit["counts"]["scenarios"]!=60:
            return None,[]
        source=json.loads(raw)
        if not validate_pool_root(source,year=2024,paper="P1",subquestion="3.3"):
            return None,[]
        by_id={v["variant_id"]:v for v in source["variants"]}
        ids=record["retained_variant_ids"]
        if len(by_id)!=len(source["variants"]) or len(ids)!=10 or len(set(ids))!=10:
            return None,[]
        items=[by_id[i] for i in ids]
        if any(validate_variant_identity(v,year=2024,paper="P1",subquestion="3.3",skill_id="sequences.gp.term") or not q33_mathematics(v) for v in source["variants"]):
            return None,[]
        candidate=(json.dumps({**source,"variants":items},indent=2,ensure_ascii=False)+"\n").encode()
        digest=sha256(candidate).hexdigest()
        if digest!=record["candidate_sha256"] or digest!=audit["sha256"]:
            return None,[]
        return digest,items
    except (OSError,ValueError,KeyError,IndexError,TypeError,ArithmeticError):
        return None,[]


# New linked sets are available only in the explicitly isolated founder mode.
EXAMINER_GP_SKILLS = {
    "2025_P1_Q2.1.1": "sequences.gp.ratio",
    "2025_P1_Q2.1.2": "sequences.gp.term",
    "2025_P1_Q2.1.3": "sequences.gp.sum_infinity",
}
EXAMINER_GP_PACKET = ROOT / "reports/critical-remediation/examiner_gp_review.json"


def examiner_gp_review(anchor):
    if not enabled() or EXAMINER_GP_SKILLS.get(anchor.problem_id) != anchor.skill_id:
        return None, []
    try:
        packet = json.loads(EXAMINER_GP_PACKET.read_text(encoding="utf-8"))
        if packet["status"] != "UNSIGNED_REVIEW_ONLY" or packet["production_authorized"] is not False:
            return None, []
        # Linked groups are reviewed as a complete set, not independently mixed.
        linked = None
        for qid, skill in EXAMINER_GP_SKILLS.items():
            row = packet["pools"][qid]
            items = row["items"]
            raw = SOURCE.with_name(qid + "_pool.json").read_bytes()
            digest = sha256(json.dumps(items,sort_keys=True,ensure_ascii=False,separators=(",",":")).encode()).hexdigest()
            sets = [v["variant_set_id"] for v in items]
            if (row["source_sha256"] != sha256(raw).hexdigest()
                or row["candidate_sha256"] != digest or row["independent_maths_passed"] != 10
                or row["native_controls_passed"] != 50 or row["native_controls_attempted"] != 50
                or row["failures"] or len(items) != 10 or len(set(sets)) != 10
                or len({v["variant_id"] for v in items}) != 10
                or any(validate_variant_identity(v,year=2025,paper="P1",subquestion=qid.split("_Q")[1],skill_id=skill) for v in items)
                or (linked is not None and sets != linked)):
                return None, []
            linked = sets
        row = packet["pools"][anchor.problem_id]
        return row["candidate_sha256"], row["items"]
    except (OSError, KeyError, TypeError, ValueError):
        return None, []


LINKED_REVIEW_SKILLS = {
    "2025_P1_Q2.2.1":"sequences.ap.difference",
    "2025_P1_Q2.2.2":"sequences.ap.sum",
    "2025_P1_Q7.3.1":"finance.loan.n",
    "2025_P1_Q7.3.2":"finance.loan.final",
    "2025_P1_Q5.1":"functions.hyperbola.domain",
    "2025_P1_Q5.2":"functions.parabola.range",
    "2025_P1_Q5.3.1":"functions.inequality",
    "2025_P1_Q5.3.2":"functions.inequality",
    "2025_P1_Q5.4":"functions.parabola.equation",
    "2025_P1_Q5.5":"functions.parabola.intercepts",
    "2025_P1_Q5.6":"functions.parabola.tangent",
}


def linked_candidate_review(anchor):
    """A complete linked pair or no candidate. Never alters production pools."""
    qid=anchor.problem_id
    if not enabled() or LINKED_REVIEW_SKILLS.get(qid)!=anchor.skill_id:
        return None,[]
    pair=tuple(k for k in LINKED_REVIEW_SKILLS if (k.startswith("2025_P1_Q5.") if qid.startswith("2025_P1_Q5.") else k.rsplit(".",1)[0]==qid.rsplit(".",1)[0]))
    try:
        packet=json.loads((ROOT/"reports/critical-remediation/linked_ap_loan_review.json").read_text(encoding="utf-8"))
        if packet["status"]!="UNSIGNED_REVIEW_ONLY" or packet["production_authorized"] is not False:
            return None,[]
        result={}; linked=None
        for key in pair:
            row=packet["pools"][key]
            raw=SOURCE.with_name(key+"_pool.json").read_bytes()
            if sha256(raw).hexdigest()!=row["source_sha256"]:
                return None,[]
            source=json.loads(raw)
            if not validate_pool_root(source,year=2025,paper="P1",subquestion=key.split("_Q")[1]):
                return None,[]
            if "items" in row:
                items=row["items"]
            else:
                by_id={v["variant_id"]:v for v in source["variants"]}
                items=[by_id[i] for i in row["retained"]]
            ids=[v["variant_id"] for v in items]
            sets=[v["variant_set_id"] for v in items]
            digest=sha256(json.dumps(items,sort_keys=True,ensure_ascii=False,separators=(",",":")).encode()).hexdigest()
            # Exact audit counts differ with the number of misconception
            # examples. Do not accept a merely nonzero claimed result.
            attempted=sum(4+len(v["misconception_examples"]) for v in items)
            if (len(items)!=10 or len(set(ids))!=10 or len(set(sets))!=10
                or ids!=row["retained"] or sets!=row["linked"]
                or digest!=row["candidate_sha256"] or row["independent_maths_passed"]!=10
                or row["native_controls_attempted"]!=attempted or row["native_controls_passed"]!=attempted
                or row["failures"] or (linked is not None and sets!=linked)
                or any(validate_variant_identity(v,year=2025,paper="P1",subquestion=key.split("_Q")[1],
                                                  skill_id=LINKED_REVIEW_SKILLS[key]) for v in items)):
                return None,[]
            linked=sets;result[key]=(digest,items)
        return result[qid]
    except (OSError,ValueError,TypeError,KeyError):
        return None,[]
