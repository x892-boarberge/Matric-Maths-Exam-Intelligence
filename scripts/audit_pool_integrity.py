"""Read-only inventory of exact-year pool routing and immutable byte hashes."""
import hashlib
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from src.tutor.question_loader import load_year_questions
from src.tutor.variant_pool_identity import load_verified_pool


def main():
    pool_dir = ROOT / "data/processed/tutor/variant_pools"
    ledger = json.loads((ROOT / "reports/quality-gates/p1-completion-ledger.json").read_text(encoding="utf-8"))
    rows = []
    for year in (2024, 2025):
        for problem in load_year_questions(year, paper="P1"):
            qid = problem.problem_id
            record = ledger.get("subquestions", {}).get(qid, {}).get("variants", {})
            name = record.get("exact_pool_file")
            expected = record.get("pool_sha256")
            actual = None
            if isinstance(name, str) and Path(name).name == name:
                path = pool_dir / name
                if path.is_file():
                    actual = hashlib.sha256(path.read_bytes()).hexdigest()
            count = len(load_verified_pool(pool_dir, problem))
            rows.append({"question_id": qid, "file": name, "approved_sha256": expected,
                         "actual_sha256": actual, "hash_matches": bool(expected and actual == expected),
                         "routed_count": count})
    known = {"2025_P1_Q2.2.1", "2025_P1_Q2.2.2"}
    unexpected = [r for r in rows if (r["routed_count"] == 0) != (r["question_id"] in known)]
    print(json.dumps({"questions": len(rows), "routed_variants": sum(r["routed_count"] for r in rows),
                      "unexpected_routing": unexpected, "inventory": rows}, indent=2))
    return int(bool(unexpected))


if __name__ == "__main__":
    raise SystemExit(main())
