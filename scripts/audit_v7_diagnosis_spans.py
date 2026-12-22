"""Audit learner-facing evidence locations using existing authorized fixtures.

Synthetic fixtures only. Never authorizes pools, persists attempts, calls an
LLM, or interprets unobserved learner mental states.
"""
import os
os.environ["MATRICMATH_LLM_OFF"] = "1"
os.environ["USE_LLM_FALLBACK"] = "false"
import argparse
from collections import Counter
import json
from pathlib import Path
from tutor import founder_preview
from tutor.variant_assessment import assess_variant
from tutor.learner_feedback import build_feedback
from tutor.drill import misconception_info


def audit():
    counts = Counter()
    topics = {}
    failures = []
    unlocalized = Counter()
    for paper in ("2024_P1", "2025_P1"):
        for row in founder_preview.questions(paper):
            a = founder_preview.historical_anchor(row["question_id"])
            _, variants = founder_preview.selected_variants(a)
            if variants:
                counts["pools"] += 1
            for v in variants:
                counts["variants"] += 1
                for ex in v.get("misconception_examples") or []:
                    lines = [str(line).strip() for line in ex.get("working", []) if str(line).strip()]
                    expected = ex.get("expected_misconception_id") or ex.get("misconception_id")
                    if len(lines) < 2 or not expected:
                        counts["unsupported_fixture"] += 1
                        continue
                    counts["positive_fixtures"] += 1
                    topic = topics.setdefault(a.topic, Counter())
                    topic["positive_fixtures"] += 1
                    assessment = assess_variant(a, v, lines)
                    d = assessment.diagnosis
                    if d.misconception_id != expected:
                        failures.append({"variant_id": v["variant_id"], "expected": expected,
                                         "actual": d.misconception_id})
                        continue
                    counts["native_confirmed"] += 1
                    r = build_feedback(v["variant_question"], assessment.expected_answer, lines, d,
                                       assessment.marking, exact_answer=assessment.answer_correct,
                                       complete=assessment.method_complete, variant=True,
                                       info=misconception_info(d.misconception_id),
                                       question_id=a.problem_id, skill_id=a.skill_id)
                    start = r["line_number"]
                    if start is None:
                        counts["native_unlocalized"] += 1
                        topic["unlocalized"] += 1
                        unlocalized[(a.problem_id, d.rule_id)] += 1
                    else:
                        end = r.get("line_end", start)
                        if not 1 <= start <= end <= len(lines) or r["quote"] != "\n".join(lines[start-1:end]):
                            failures.append({"variant_id": v["variant_id"],"invalid_quote": r})
                        else:
                            counts["exact_evidence_location"] += 1
                            topic["localized"] += 1
    return {"scope": "authorized founder-selected synthetic positive fixtures",
            "counts": dict(counts), "topics": topics, "failures": failures,
            "unlocalized_by_rule": [{"question_id": q, "rule_id": r, "count": n} for (q,r), n in sorted(unlocalized.items())],
            "real_learner_effectiveness_established": False}


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--output", type=Path, required=True)
    args = parser.parse_args()
    result = audit()
    args.output.write_text(json.dumps(result, indent=2, sort_keys=True)+"\n", encoding="utf-8")
    print(json.dumps(result["counts"], sort_keys=True))
    print("Failures:", len(result["failures"]))
    raise SystemExit(bool(result["failures"]))
