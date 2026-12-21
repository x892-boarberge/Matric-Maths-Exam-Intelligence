"""Future papers and all DBE item forms must still prove exact approval."""
import json
from types import SimpleNamespace
import hashlib
import pytest

from src.tutor import content_version_registry as registry
from src.tutor.variant_pool_identity import exact_pool_filename, verified_pool_path


@pytest.mark.parametrize("sub", ["12", "9.2.1a", "9.2.1b", "3.14"])
def test_exact_future_item_scope_requires_individual_approval(tmp_path, sub):
    # This is only an isolated test fixture, never an operational approval.
    year, paper = 2099, "P2"
    qid = f"{year}_{paper}_Q{sub}"
    pool_dir = tmp_path / "data/processed/tutor/variant_pools"
    pool_dir.mkdir(parents=True)
    path = pool_dir / exact_pool_filename(year, paper, sub)
    item = {
        "variant_id": qid + "_v1", "source_year": year, "source_paper": paper,
        "source_question_id": qid, "source_subquestion": sub, "skill_id": "algebra.generic",
        "variant_question": "Solve x=1", "expected_answer": "1",
    }
    raw = json.dumps([item]).encode()
    path.write_bytes(raw)
    ledger = tmp_path / "reports/quality-gates/p1-completion-ledger.json"
    ledger.parent.mkdir(parents=True)
    ledger.write_text('{"subquestions": {}}')
    problem = SimpleNamespace(problem_id=qid, skill_id="algebra.generic")
    assert verified_pool_path(pool_dir, problem) is None
    validation = {
        "exact_pool_file": path.name, "pool_sha256": hashlib.sha256(raw).hexdigest(),
        "mathematics_validation_status": "PASS", "mathematical_and_behavioral_validation": "PASS",
        "teaching_delivery_and_follow_up_per_variant": "PASS",
        "mathematically_validated_count": 1, "tutoring_verified_count": 1, "verified_count": 1,
    }
    ledger.write_text(json.dumps({"subquestions": {qid: {"variants": validation}}}))
    assert verified_pool_path(pool_dir, problem)[1] == [item]
    assert verified_pool_path(pool_dir, problem, sub+"x") is None
    assert verified_pool_path(pool_dir, SimpleNamespace(problem_id=qid.replace("_P2_", "_P1_"), skill_id="algebra.generic")) is None
    assert verified_pool_path(pool_dir, SimpleNamespace(problem_id=qid, skill_id="different.skill")) is None
    path.write_bytes(raw+b" ")
    assert verified_pool_path(pool_dir, problem) is None


def test_runtime_and_signed_registry_share_canonical_item_grammar():
    from src.tutor.variant_pool_identity import _scope
    for qid in ("2099_P2_Q12", "2099_P1_Q9.2.1a", "2018_P2_Q5.1.2c"):
        assert _scope(qid) is not None and registry._QUESTION_RE.fullmatch(qid)
    for qid in ("2099_P3_Q12", "2099_P2_Q9..2", "2099_P2_Q9.2.1ab", "2099_P2_Q../12", "2099_P2_Q9.2/1", "2099_P2_Q"):
        assert _scope(qid) is None and registry._QUESTION_RE.fullmatch(qid) is None
