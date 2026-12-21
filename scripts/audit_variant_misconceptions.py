"""Exercise the *learner-facing* variant assessment on existing evidence.

This does not authorize any pool. It separates currently authorized pools
from candidates, verifies the inventory hashes, and never feeds fixture IDs
or lesson content to diagnosis. Missing evidence is a gap, not a pass.
Run: python -m scripts.audit_variant_misconceptions --output report.json
Optional --inventory reuses an existing audit_delivery_readiness report
only for research; actual candidate bytes must still match its digests.
"""
from __future__ import annotations

import argparse
from collections import Counter
from concurrent.futures import ProcessPoolExecutor, as_completed
import json
import os
from pathlib import Path
from types import SimpleNamespace

ROOT = Path(__file__).resolve().parents[1]


def audit_pool(qid, record):
    from src.tutor.variant_assessment import assess_variant
    from src.tutor.variant_pool_identity import validate_variant_identity, validate_pool_root
    from src.tutor.intervention_selector import select_intervention_with_source
    from src.tutor.teaching_objectives import find_for
    from src.tutor.whole_paper_quality_gate import _perturbed_answer
    from scripts.audit_delivery_readiness import digest

    filename = record["file"]
    if not isinstance(filename, str) or Path(filename).name != filename:
        raise ValueError("inventory pool filename is not a safe basename")
    year_text, paper, sub = qid.split("_", 2)
    year = int(year_text)
    sub = sub.removeprefix("Q")
    problem = SimpleNamespace(problem_id=qid, skill_id=record["skill_id"])
    path = ROOT / "data/processed/tutor/variant_pools" / filename
    raw = path.read_bytes()
    if digest(raw) != record["sha256"]:
        raise ValueError(f"{qid}: pool bytes have changed since inventory")
    payload = json.loads(raw.decode("utf-8-sig"))
    items = payload.get("variants") if isinstance(payload, dict) else payload
    counts, by_misconception = Counter(), {}
    failures = []
    if not isinstance(items, list) or not validate_pool_root(payload, year=year, paper=paper, subquestion=sub):
        return {"question_id": qid, "file": filename, "authorization": record["status"],
                "counts": {}, "by_misconception": {}, "failures": [{"kind": "INVALID_POOL_ROOT"}]}
    for index, variant in enumerate(items):
        counts["variants_seen"] += 1
        reason = validate_variant_identity(variant, year=year, paper=paper, subquestion=sub, skill_id=problem.skill_id)
        if reason:
            counts["not_assessable_identity"] += 1
            continue
        counts["variants_exact_identity"] += 1
        vid = variant.get("variant_id") or f"{filename}:{index}"
        scheme = variant.get("step_scheme")
        if not scheme:
            counts["variants_missing_inline_rubric"] += 1
        def check(kind, lines, expected_mid=None):
            counts["scenarios"] += 1
            try:
                result = assess_variant(problem, variant, lines)
            except Exception as exc:
                counts["evaluation_errors"] += 1
                failures.append({"variant_id": vid, "kind": kind, "error": f"{type(exc).__name__}: {exc}"})
                return
            diag = result.diagnosis
            if kind == "supported_misconception":
                counts["positive_cases"] += 1
                summary = by_misconception.setdefault(expected_mid, Counter())
                summary["cases"] += 1
                if (
                    diag.misconception_id == expected_mid
                    and result.status == "MISCONCEPTION_EVIDENCED"
                    and (not result.marking or result.marking["awarded_marks"] < result.marking["total_marks"])
                ):
                    counts["positive_detected"] += 1
                    summary["detected"] += 1
                    selection, source = select_intervention_with_source(diag)
                    if source == "csv" and selection.n08_intervention_id:
                        counts["positive_n08_registered"] += 1
                        summary["n08_registered"] += 1
                    else:
                        failures.append({"variant_id": vid, "kind": "MISCONCEPTION_NOT_REGISTERED", "expected": expected_mid})
                    if find_for(expected_mid, qid):
                        counts["positive_teaching_objective_available"] += 1
                        summary["teaching_objective_available"] += 1
                    else:
                        counts["positive_missing_teaching_objective"] += 1
                        failures.append({"variant_id": vid, "kind": "MISSING_TEACHING_OBJECTIVE", "expected": expected_mid})
                else:
                    counts["positive_missed_or_wrong"] += 1
                    failures.append({"variant_id": vid, "kind": kind, "expected": expected_mid,
                                     "actual": diag.misconception_id, "status": result.status,
                                     "marks": [result.marking["awarded_marks"], result.marking["total_marks"]] if result.marking else None})
            elif kind in {"demonstration", "alternative"}:
                counts[f"{kind}_cases"] += 1
                if diag.misconception_id is None and result.method_complete:
                    counts[f"{kind}_full_no_diagnosis"] += 1
                else:
                    failures.append({"variant_id": vid, "kind": kind, "actual": diag.misconception_id,
                                     "status": result.status})
            elif kind == "correct_final":
                counts["correct_final_cases"] += 1
                if diag.misconception_id is None and (result.answer_correct or result.method_complete):
                    counts["correct_final_no_false_diagnosis"] += 1
                else:
                    failures.append({"variant_id": vid, "kind": kind, "actual": diag.misconception_id,
                                     "status": result.status})
            else:
                counts["unsupported_cases"] += 1
                if kind == "incorrect_final_only" and result.answer_correct:
                    # A generated perturbation that remains equivalent is not
                    # a valid negative control. Report it as a fixture gap,
                    # not as a learner-facing false acceptance.
                    counts["invalid_negative_controls"] += 1
                    failures.append({"variant_id": vid, "kind": "NEGATIVE_CONTROL_NOT_WRONG",
                                     "status": result.status})
                elif diag.misconception_id is None and not result.may_return_to_anchor:
                    counts["unsupported_no_false_diagnosis"] += 1
                else:
                    failures.append({"variant_id": vid, "kind": kind, "actual": diag.misconception_id,
                                     "status": result.status})
        examples = variant.get("misconception_examples") or []
        if not examples:
            counts["variants_without_misconception_fixtures"] += 1
        else:
            counts["variants_with_misconception_fixtures"] += 1
        for ex in examples:
            lines = [str(line).strip() for line in ex.get("working", []) if str(line).strip()]
            expected_mid = ex.get("expected_misconception_id") or ex.get("misconception_id")
            if len(lines) < 2 or not expected_mid:
                counts["incomplete_misconception_fixtures"] += 1
                continue
            check("supported_misconception", lines, expected_mid)
        expected = str(variant.get("expected_answer") or variant.get("expected") or "")
        check("correct_final", [expected])
        check("incorrect_final_only", [_perturbed_answer(expected)])
        check("ambiguous", ["I don't know yet"])
        demo = variant.get("demonstration") or ""
        demo_lines = demo.splitlines() if isinstance(demo, str) else demo
        alternate = variant.get("alternative_working") or []
        if demo_lines and scheme:
            check("demonstration", demo_lines)
        else:
            counts["demonstration_not_assessable"] += 1
        if alternate and scheme:
            check("alternative", alternate)
        else:
            counts["alternative_not_assessable"] += 1
    return {"question_id": qid, "file": filename, "sha256": record["sha256"],
            "authorization": record["status"], "counts": dict(counts),
            "by_misconception": {k: dict(v) for k, v in by_misconception.items()},
            "failures": failures}


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--output", type=Path, required=True)
    parser.add_argument("--inventory", type=Path)
    parser.add_argument("--scope", choices=["all", "authorized", "candidates"], default="all")
    parser.add_argument("--workers", type=int, default=4)
    args = parser.parse_args()
    # The actual deterministic diagnosis config flag; no live LLM evaluation.
    os.environ["USE_LLM_FALLBACK"] = "false"
    os.environ["MATRICMATH_LLM_OFF"] = "1"
    os.environ.setdefault("OPENBLAS_NUM_THREADS", "1")
    os.environ.setdefault("OMP_NUM_THREADS", "1")
    from scripts.audit_delivery_readiness import inventory
    report = json.loads(args.inventory.read_text(encoding="utf-8")) if args.inventory else inventory()
    selected = {}
    excluded = {}
    for qid, row in report["questions"].items():
        auth = row["status"] == "AUTHORIZED_BY_RUNTIME"
        if not row.get("exists") or row.get("invalid_payload"):
            excluded[qid] = row["status"]
        elif (args.scope == "authorized" and not auth) or (args.scope == "candidates" and auth):
            excluded[qid] = "OUT_OF_REQUESTED_SCOPE"
        else:
            selected[qid] = row
    results = {}
    with ProcessPoolExecutor(max_workers=max(1, min(args.workers, 8))) as executor:
        futures = {executor.submit(audit_pool, qid, row): qid for qid, row in selected.items()}
        for future in as_completed(futures):
            qid = futures[future]
            try:
                value = future.result()
            except Exception as exc:
                value = {"authorization": selected[qid]["status"], "counts": {}, "by_misconception": {},
                         "failures": [{"kind": "POOL_AUDIT_ERROR", "error": f"{type(exc).__name__}: {exc}"}]}
            results[qid] = value
            print(qid, len(results), "/", len(selected), value["counts"].get("scenarios", 0),
                  "scenarios", len(value["failures"]), "failures", flush=True)
    summaries = {}
    for label, auth_filter in (("authorized", True), ("candidate", False)):
        total = Counter()
        mids = {}
        pools = 0
        failures = 0
        for result in results.values():
            if (result["authorization"] == "AUTHORIZED_BY_RUNTIME") != auth_filter:
                continue
            pools += 1
            total.update(result["counts"])
            failures += len(result["failures"])
            for mid, row in result["by_misconception"].items():
                mids.setdefault(mid, Counter()).update(row)
        coverage_gaps = {key: total[key] for key in (
            "not_assessable_identity", "variants_missing_inline_rubric",
            "variants_without_misconception_fixtures", "incomplete_misconception_fixtures",
            "demonstration_not_assessable", "alternative_not_assessable", "invalid_negative_controls",
        ) if total[key]}
        summaries[label] = {"pools": pools, "counts": dict(total), "failures": failures,
                            "coverage_gaps": coverage_gaps,
                            "by_misconception": {mid: dict(counts) for mid, counts in mids.items()}}
    result = {"scope": "Synthetic exact-identity variant assessment; no content activation, no educational effectiveness claim.",
              "inventory_reused": str(args.inventory) if args.inventory else None,
              "diagnosis_llm_fallback": os.environ["USE_LLM_FALLBACK"],
              "indexed_papers": len(report["papers"]), "selected_pools": len(selected),
              "summaries": summaries, "pools": results, "excluded_question_ids": excluded,
              "unlinked_pool_files": report["unlinked_pool_files"]}
    args.output.write_text(json.dumps(result, ensure_ascii=False, indent=2, sort_keys=True)+"\n", encoding="utf-8")
    # Explicit failures matter even on an approved pool. Candidates are not
    # accidentally approved by a passing audit.
    return 1 if any(entry["failures"] or entry["coverage_gaps"] for entry in summaries.values()) else 0


if __name__ == "__main__":
    raise SystemExit(main())
