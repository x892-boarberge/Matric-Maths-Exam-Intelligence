import json
from types import SimpleNamespace

from scripts.audit_delivery_readiness import discover_papers, digest, inventory, pool_evidence
from src.tutor.variant_pool_identity import verified_pool_path


def test_dynamic_future_paper_inventory_does_not_auto_authorize(tmp_path):
    memo = tmp_path / "data/processed/memo_answers"
    memo.mkdir(parents=True)
    for name in ("memo_answers_2025_P1.csv", "memo_answers_2099_P2.csv", "memo_answers_2099_P3.csv"):
        (memo / name).touch()
    assert discover_papers(memo) == [(2025, "P1"), (2099, "P2")]
    pool_dir = tmp_path / "data/processed/tutor/variant_pools"
    pool_dir.mkdir(parents=True)
    pool = pool_dir / "2099_P2_Q1.1_pool.json"
    pool.write_text(json.dumps([{"variant_id": "V1", "source_year": 2099, "source_paper": "P2",
                                 "source_subquestion": "1.1", "source_question_id": "2099_P2_Q1",
                                 "skill_id": "algebra.generic", "variant_question": "Solve x=1",
                                 "expected_answer": "1"}]))
    ledger = tmp_path / "reports/quality-gates/p1-completion-ledger.json"
    ledger.parent.mkdir(parents=True)
    ledger.write_text('{"subquestions": {}}')
    item = SimpleNamespace(problem_id="2099_P2_Q1.1", skill_id="algebra.generic")
    report = inventory(tmp_path, load_questions=lambda year, paper: [item] if year == 2099 else [],
                       resolve_pool=verified_pool_path)
    assert report["questions"][item.problem_id]["status"] == "NO_HISTORICAL_APPROVAL"
    assert verified_pool_path(pool_dir, item) is None


def test_line_ending_diagnostic_never_treats_normalized_hash_as_approval(tmp_path):
    path = tmp_path / "a.json"
    path.write_bytes(b"[\r\n]\r\n")
    expected = digest(b"[\n]\n")
    report = pool_evidence(path, expected)
    assert report["lf_sha256"] == expected
    assert report["sha256"] != expected
    assert report["historical_hash_matches"] is False


def test_existing_formative_approval_recovery_bytes_are_preserved():
    """The same checkout-independent rule must cover both approval inputs."""
    from pathlib import Path
    from src.tutor.question_loader import load_year_questions
    root = Path(__file__).resolve().parents[1]
    pool_dir = root / "data/processed/tutor/variant_pools"
    document = json.loads((root / "reports/quality-gates/formative-variant-pool-overrides.json").read_text(encoding="utf-8"))
    for qid, entry in document["pools"].items():
        recovery = root / entry["recovery"]["path"]
        assert digest(recovery.read_bytes()) == entry["recovery"]["sha256"], qid
        assert digest((pool_dir / entry["exact_pool_file"]).read_bytes()) == entry["pool_sha256"], qid
        year, paper, _ = qid.split("_", 2)
        problem = next(p for p in load_year_questions(int(year), paper=paper) if p.problem_id == qid)
        resolved = verified_pool_path(pool_dir, problem)
        assert resolved is not None, qid
        assert len(resolved[1]) == entry["variant_count"]
