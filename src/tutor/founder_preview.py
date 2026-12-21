"""Read-only founder catalogue. Recorded pool status is not authorization."""
from collections import Counter
from functools import lru_cache
import json
from pathlib import Path
import re

from . import llm_config
from .question_loader import load_year_questions
from .question_scope import EXACT_QUESTION_RE

ROOT = Path(__file__).resolve().parents[2]
SUMMARY = ROOT / "reports/critical-remediation/all_paper_readiness_summary.json"
CATALOGUE = ROOT / "reports/critical-remediation/founder_research_catalogue.json"


@lru_cache(maxsize=1)
def readiness_snapshot():
    return json.loads(SUMMARY.read_text(encoding="utf-8"))


def papers():
    return sorted(readiness_snapshot()["papers"])


@lru_cache(maxsize=24)
def questions(paper):
    if not re.fullmatch(r"\d{4}_P[12]", paper) or paper not in papers():
        raise ValueError("Unknown paper")
    year, number = paper.split("_")
    problems = load_year_questions(int(year), paper=number)
    counts = Counter(p.problem_id for p in problems)
    statuses = {qid: status for status, ids in
                readiness_snapshot()["question_ids_by_status"].items() for qid in ids}
    result = []
    for p in problems:
        if counts[p.problem_id] != 1 or not EXACT_QUESTION_RE.fullmatch(p.problem_id):
            continue
        result.append({"question_id": p.problem_id, "topic": p.topic,
                       "skill_id": p.skill_id, "prompt": p.prompt,
                       "variant_snapshot": statuses.get(p.problem_id, "NOT_RECORDED")})
    return result


def research_catalogue():
    return json.loads(CATALOGUE.read_text(encoding="utf-8"))


def status(tier, synthetic):
    with llm_config.provider_scope(tier), llm_config.input_scope(
        "synthetic" if synthetic else "unapproved_learner"
    ):
        enabled = synthetic and llm_config.can_send("conversation")
        details = {"mode": "synthetic-coaching" if synthetic else "deterministic-baseline",
                   "hard_off": llm_config.is_forced_off(),
                   "coaching_configured": bool(enabled),
                   "tier": tier, "provider": llm_config.provider_name() if enabled else None,
                   "network_availability_verified": False,
                   "real_learner_data_allowed": False}
    with llm_config.provider_scope("research"), llm_config.input_scope("synthetic"):
        details["research_configured"] = synthetic and llm_config.can_send("research")
    return details
