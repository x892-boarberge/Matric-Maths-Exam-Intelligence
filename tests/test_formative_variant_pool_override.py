from __future__ import annotations

import hashlib
import json
import shutil
from pathlib import Path

from src.tutor.question_loader import load_year_questions
from src.tutor.variant_pool_identity import load_verified_pool


ROOT = Path(__file__).resolve().parents[1]
QUESTION_ID = "2025_P1_Q1.1.1"
POOL_NAME = "2025_P1_Q1.1.1_pool.json"
MANIFEST_PATH = ROOT / "reports/quality-gates/formative-variant-pool-overrides.json"
RECOVERY_PATH = ROOT / "reports/quality-gates/variant-pool-recovery/2025_P1_Q1.1.1_pool.pretrim.json"


def _sha256(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def test_override_loads_ten_formative_items_and_preserves_all_thirty_for_recovery():
    manifest = json.loads(MANIFEST_PATH.read_text(encoding="utf-8"))
    entry = manifest["pools"][QUESTION_ID]
    active_path = ROOT / "data/processed/tutor/variant_pools" / POOL_NAME
    active = json.loads(active_path.read_text(encoding="utf-8"))
    recovery = json.loads(RECOVERY_PATH.read_text(encoding="utf-8"))
    ledger = json.loads((ROOT / "reports/quality-gates/p1-completion-ledger.json").read_text(encoding="utf-8"))
    historic = ledger["subquestions"][QUESTION_ID]["variants"]

    active_ids = [item["variant_id"] for item in active["variants"]]
    recovery_ids = [item["variant_id"] for item in recovery["variants"]]
    assert len(active_ids) == len(set(active_ids)) == 10
    assert active_ids == entry["variant_ids"]
    assert len(recovery_ids) == len(set(recovery_ids)) == 30
    assert set(entry["recovery"]["retired_variant_ids"]) == set(recovery_ids) - set(active_ids)
    assert len(entry["recovery"]["retired_variant_ids"]) == 20
    assert _sha256(RECOVERY_PATH) == historic["pool_sha256"] == entry["recovery"]["sha256"]
    assert historic["verified_count"] == 30
    assert _sha256(active_path) == entry["pool_sha256"]
    assert entry["assessment_eligibility"] == "FORMATIVE_ONLY"
    assert entry["formal_mastery_eligible"] is False
    assert (ROOT / entry["independent_review_report"]).is_file()

    source_files = entry["source_documents"]
    for source in source_files.values():
        assert _sha256(ROOT / source["path"]) == source["sha256"]

    problem = next(item for item in load_year_questions(2025, paper="P1") if item.problem_id == QUESTION_ID)
    loaded = load_verified_pool(ROOT / "data/processed/tutor/variant_pools", problem)
    assert [item["variant_id"] for item in loaded] == active_ids


def test_tampered_formative_override_fails_closed(tmp_path: Path):
    manifest = json.loads(MANIFEST_PATH.read_text(encoding="utf-8"))
    manifest["pools"][QUESTION_ID]["pool_sha256"] = "0" * 64

    temp_root = tmp_path
    temp_pool_dir = temp_root / "data/processed/tutor/variant_pools"
    temp_pool_dir.mkdir(parents=True)
    temp_quality = temp_root / "reports/quality-gates"
    temp_quality.mkdir(parents=True)
    shutil.copy2(
        ROOT / "data/processed/tutor/variant_pools" / POOL_NAME,
        temp_pool_dir / POOL_NAME,
    )
    shutil.copy2(
        ROOT / "reports/quality-gates/p1-completion-ledger.json",
        temp_quality / "p1-completion-ledger.json",
    )
    (temp_quality / "formative-variant-pool-overrides.json").write_text(
        json.dumps(manifest), encoding="utf-8"
    )

    problem = next(item for item in load_year_questions(2025, paper="P1") if item.problem_id == QUESTION_ID)
    assert load_verified_pool(temp_pool_dir, problem) == []
