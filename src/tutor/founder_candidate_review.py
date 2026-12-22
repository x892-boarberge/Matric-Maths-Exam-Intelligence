"""Explicit local V7 synthetic review only; never production authorization.

Only exact independently recalculated 2024 P2 Q1.1 and corrected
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
    if anchor.problem_id=="2024_P1_Q3.3" and anchor.skill_id=="sequences.gp.term":
        return corrected_q33()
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
