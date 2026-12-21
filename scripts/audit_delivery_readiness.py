"""Read-only, year-independent inventory; candidate evidence is NOT authorization.

Run from the repository root:
    python -m scripts.audit_delivery_readiness --output audit.json
    python -m scripts.audit_delivery_readiness --candidate-scenarios --output audit.json
The optional scenario run uses only temporary synthetic databases and does not
alter pools, approval logs, or learner records. It forces deterministic diagnosis.
"""
from __future__ import annotations

import argparse
import hashlib
import json
import os
from pathlib import Path
import re
import tempfile
from collections import Counter

ROOT = Path(__file__).resolve().parents[1]


def discover_papers(memo_dir: Path) -> list[tuple[int, str]]:
    """Discover new papers without maintaining an examination-year allowlist."""
    result = set()
    for path in memo_dir.glob("memo_answers_*_P*.csv"):
        match = re.fullmatch(r"memo_answers_(\d{4})_(P[12])\.csv", path.name)
        if match:
            result.add((int(match[1]), match[2]))
    return sorted(result)


def digest(raw: bytes) -> str:
    return hashlib.sha256(raw).hexdigest()


def pool_evidence(path: Path, expected_hash: str | None) -> dict:
    """Compare actual bytes with historical evidence; never authorize normalized bytes."""
    if not path.is_file():
        return {"exists": False, "historical_sha256": expected_hash}
    raw = path.read_bytes()
    lf = raw.replace(b"\r\n", b"\n")
    outcome = {
        "exists": True,
        "file": path.name,
        "sha256": digest(raw),
        "historical_sha256": expected_hash,
        "historical_hash_matches": digest(raw) == expected_hash,
        "lf_sha256": digest(lf),
        "crlf_sha256": digest(lf.replace(b"\n", b"\r\n")),
    }
    try:
        payload = json.loads(raw.decode("utf-8-sig"))
        items = payload.get("variants") if isinstance(payload, dict) else payload
        if not isinstance(items, list):
            raise ValueError("not a variant list")
        outcome["variant_count"] = len(items)
    except (ValueError, UnicodeError):
        outcome["invalid_payload"] = True
    return outcome


def inventory(root: Path = ROOT, *, load_questions=None, resolve_pool=None) -> dict:
    from src.tutor.question_loader import load_year_questions
    from src.tutor.variant_pool_identity import verified_pool_path, exact_pool_filename
    from src.tutor import content_version_registry as registry
    load_questions = load_questions or load_year_questions
    resolve_pool = resolve_pool or verified_pool_path
    ledger = json.loads((root / "reports/quality-gates/p1-completion-ledger.json").read_text(encoding="utf-8"))
    records = ledger["subquestions"]
    directory = root / "data/processed/tutor/variant_pools"
    per_paper = {}
    rows = {}
    linked_files = set()
    for year, paper in discover_papers(root / "data/processed/memo_answers"):
        counts = Counter()
        seen = set()
        for problem in load_questions(year, paper=paper):
            qid = problem.problem_id
            counts["loaded_rows"] += 1
            if qid in seen:
                counts["duplicate_question_ids"] += 1
                continue
            seen.add(qid)
            sub = qid.split("_Q", 1)[-1]
            try:
                filename = exact_pool_filename(year, paper, sub)
            except ValueError:
                status = ("NOT_EXACT_SUBQUESTION_SCOPE" if re.fullmatch(rf"{year}_{paper}_Q\d+", qid)
                          else "INVALID_QUESTION_ID")
                counts[status] += 1
                rows[qid] = {"status": status}
                continue
            record = records.get(qid, {}).get("variants") or {}
            recorded = record.get("exact_pool_file")
            allowed_names = {filename, f"{year}_{sub}_pool.json"}
            candidate = directory / (recorded if recorded in allowed_names else filename)
            evidence = pool_evidence(candidate, record.get("pool_sha256"))
            if evidence["exists"]:
                linked_files.add(candidate.name)
            resolved = resolve_pool(directory, problem)
            if resolved:
                path, variants = resolved
                linked_files.add(path.name)
                status = "AUTHORIZED_BY_RUNTIME"
                evidence["authorized_count"] = len(variants)
            elif not evidence["exists"]:
                status = "NO_LINKED_POOL"
            elif record and not evidence["historical_hash_matches"]:
                status = "HISTORICAL_HASH_MISMATCH"
            elif not record:
                status = "NO_HISTORICAL_APPROVAL"
            else:
                status = "BLOCKED_BY_RUNTIME_VALIDATION"
            counts[status] += 1
            rows[qid] = {"status": status, "skill_id": problem.skill_id, **evidence}
        per_paper[f"{year}_{paper}"] = dict(counts)
    return {
        "scope": "Inventory of indexed examination papers and current runtime pool authorization; not a source certification.",
        "papers": per_paper,
        "questions": rows,
        "unlinked_pool_files": sorted(p.name for p in directory.glob("*_pool.json") if p.name not in linked_files),
        "ledger_questions_not_loaded": sorted(set(records) - set(rows)),
        "signed_registry_configuration": {
            "trusted_keys": len(registry.TRUSTED_PUBLIC_KEYS),
            "trusted_source_hashes": len(registry.TRUSTED_SOURCE_HASHES),
            "trusted_checkpoint_configured": registry.TRUSTED_REGISTRY_HEAD_SHA256 is not None,
        },
    }


def candidate_scenarios(report: dict) -> dict:
    # Set the actual deterministic diagnosis switch before running scenarios.
    # No runtime authorization function is monkeypatched; this evaluator
    # deliberately reads candidate files without routing them to learners.
    os.environ["USE_LLM_FALLBACK"] = "false"
    os.environ["MATRICMATH_LLM_OFF"] = "1"
    from src.tutor.whole_paper_quality_gate import _run_exact_variant_scenarios, create_fresh_database, open_production_store
    results = {}
    for qid, row in report["questions"].items():
        if row["status"] != "HISTORICAL_HASH_MISMATCH" or row.get("invalid_payload"):
            continue
        year, paper, sub = re.fullmatch(r"(\d{4})_(P[12])_Q(.+)", qid).groups()
        with tempfile.TemporaryDirectory(prefix="mm-candidate-audit-") as temp:
            database = Path(temp) / "synthetic.sqlite"
            create_fresh_database(database)
            store = open_production_store(database)
            try:
                result = _run_exact_variant_scenarios(int(year), paper, store, only_subquestions={sub})
            finally:
                store.close()
        result["candidate_sha256"] = row["sha256"]
        result["authorization"] = "NOT_AUTHORIZED"
        results[qid] = result
    return results


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--output", type=Path, required=True)
    parser.add_argument("--candidate-scenarios", action="store_true")
    args = parser.parse_args()
    report = inventory()
    if args.candidate_scenarios:
        report["candidate_scenarios"] = candidate_scenarios(report)
        report["diagnosis_llm_fallback"] = os.environ["USE_LLM_FALLBACK"]
    args.output.write_text(json.dumps(report, ensure_ascii=False, indent=2, sort_keys=True) + "\n", encoding="utf-8")
    # This diagnostic command intentionally reports blocks without approving
    # them. CI still runs the existing protected regression as a separate gate.
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
