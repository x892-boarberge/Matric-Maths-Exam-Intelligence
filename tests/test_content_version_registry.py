from __future__ import annotations

import hashlib
import base64
import json
import shutil
from pathlib import Path

import pytest
from cryptography.hazmat.primitives.asymmetric.ed25519 import Ed25519PrivateKey
from cryptography.hazmat.primitives.serialization import Encoding, PublicFormat

from src.tutor import content_version_registry as registry_module
from src.tutor.content_version_registry import (
    ContentRegistryError,
    _event_hash,
    activate_content_version,
    active_pool_version,
    approve_content_version,
    active_version_for_question,
    content_event_signing_payload,
    content_version_id,
    next_event_position,
    read_registry,
    register_content_version,
    registry_path,
    verify_content_version,
)
from src.tutor.question_loader import load_year_questions
from src.tutor import variant_pool_identity as pool_identity_module
from src.tutor.variant_pool_identity import verified_pool_path


ROOT = Path(__file__).resolve().parents[1]
QUESTION_ID = "2025_P1_Q1.1.1"
POOL_FILE = "2025_P1_Q1.1.1_pool.json"
REVIEW_KEY_ID = "reviewer-fixture-key"
APPROVAL_KEY_ID = "owner-fixture-key"
ACTIVATION_KEY_ID = "integrator-fixture-key"
_TEST_PRIVATE_KEYS: dict[str, Ed25519PrivateKey] = {}
_TEST_PUBLIC_KEYS: dict[str, dict] = {}


@pytest.fixture(autouse=True)
def _temporary_trusted_keyrings(monkeypatch):
    global _TEST_PRIVATE_KEYS, _TEST_PUBLIC_KEYS
    principals = {
        REVIEW_KEY_ID: ("independent-reviewer-fixture", "reviewer"),
        APPROVAL_KEY_ID: ("owner-fixture", "approver"),
        ACTIVATION_KEY_ID: ("integrator-fixture", "activator"),
    }
    _TEST_PRIVATE_KEYS = {key_id: Ed25519PrivateKey.generate() for key_id in principals}
    public_keys = {}
    for key_id, (principal_id, role) in principals.items():
        public_bytes = _TEST_PRIVATE_KEYS[key_id].public_key().public_bytes(Encoding.Raw, PublicFormat.Raw)
        public_keys[key_id] = {
            "principal_id": principal_id,
            "roles": [role],
            "public_key_base64": base64.b64encode(public_bytes).decode("ascii"),
            "valid_from_sequence": 1,
            "valid_through_sequence": None,
        }
    _TEST_PUBLIC_KEYS = public_keys
    monkeypatch.setattr(registry_module, "TRUSTED_PUBLIC_KEYS", public_keys)
    monkeypatch.setattr(registry_module, "TRUSTED_REGISTRY_HEAD_SHA256", None)
    monkeypatch.setattr(
        registry_module,
        "TRUSTED_SOURCE_HASHES",
        {
            "data/raw/exams/2025_nov_p1_exam_maths.pdf": _sha(ROOT / "data/raw/exams/2025_nov_p1_exam_maths.pdf"),
            "data/raw/memos/2025_nov_p1_memo_maths.pdf": _sha(ROOT / "data/raw/memos/2025_nov_p1_memo_maths.pdf"),
        },
    )
    # Test fixtures simulate the protected deployment checkpoint being advanced
    # out-of-band after a valid append. Production code deliberately cannot
    # update this code-pinned trust anchor itself.
    append_event = registry_module.append_event

    def append_and_advance_test_checkpoint(path, *, event_type, version_id, details):
        event = append_event(path, event_type=event_type, version_id=version_id, details=details)
        registry_module.TRUSTED_REGISTRY_HEAD_SHA256 = event["event_sha256"]
        return event

    monkeypatch.setattr(registry_module, "append_event", append_and_advance_test_checkpoint)


def _sign_event(path: Path, event_type: str, version_id: str, details: dict, key_id: str) -> str:
    sequence, previous_hash = next_event_position(path)
    payload = content_event_signing_payload(
        event_type=event_type,
        version_id=version_id,
        sequence=sequence,
        previous_event_sha256=previous_hash,
        details=details,
    )
    return base64.b64encode(_TEST_PRIVATE_KEYS[key_id].sign(payload)).decode("ascii")


def _pin_current_head(path: Path) -> None:
    events, _states = read_registry(path)
    registry_module.TRUSTED_REGISTRY_HEAD_SHA256 = events[-1]["event_sha256"] if events else None


def make_reviewer_signature(path: Path, *, version_id, reviewer_id, evidence_ref, evidence_sha256, verified_variant_ids, key_id):
    details = {
        "reviewer_id": reviewer_id,
        "evidence_ref": evidence_ref,
        "evidence_sha256": evidence_sha256.lower(),
        "checks": {"source": True, "mathematics": True, "marking": True, "variants": True},
        "verified_variant_ids": list(verified_variant_ids),
        "review_key_id": key_id,
    }
    return _sign_event(path, "version_verified", version_id, details, key_id)


def make_approval_signature(path: Path, *, version_id, approver_id, approval_ref, approved_scope, key_id):
    details = {
        "approver_id": approver_id,
        "approval_ref": approval_ref,
        "approved_scope": approved_scope,
        "approval_key_id": key_id,
    }
    return _sign_event(path, "version_approved", version_id, details, key_id)


def make_activation_signature(path: Path, *, version_id, activated_by, activation_ref, use_scope, supersedes, key_id):
    details = {
        "activated_by": activated_by,
        "activation_ref": activation_ref,
        "use_scope": use_scope,
        "supersedes": supersedes,
        "activation_key_id": key_id,
    }
    return _sign_event(path, "version_activated", version_id, details, key_id)


def _sha(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def _copy_ref(temp_root: Path, source: Path, relative: str) -> dict[str, str]:
    target = temp_root / relative
    target.parent.mkdir(parents=True, exist_ok=True)
    shutil.copyfile(source, target)
    return {"path": relative.replace("\\", "/"), "sha256": _sha(target)}


def _fixture(temp_root: Path):
    pool_source = ROOT / "data/processed/tutor/variant_pools" / POOL_FILE
    pool_ref = _copy_ref(
        temp_root,
        pool_source,
        f"data/processed/tutor/variant_pools/{POOL_FILE}",
    )
    template_ref = _copy_ref(
        temp_root,
        ROOT / "data/processed/tutor/question_templates/template_2025_P1_Q1.json",
        "data/processed/tutor/question_templates/template_2025_P1_Q1.json",
    )
    playbook_ref = _copy_ref(
        temp_root,
        ROOT / "data/processed/tutor/playbooks/2025_P1_Q1.json",
        "data/processed/tutor/playbooks/2025_P1_Q1.json",
    )
    marking_ref = _copy_ref(
        temp_root,
        ROOT / "data/processed/memo_step_marks/memo_step_marks_2025_P1.csv",
        "data/processed/memo_step_marks/memo_step_marks_2025_P1.csv",
    )
    exam_ref = _copy_ref(
        temp_root,
        ROOT / "data/raw/exams/2025_nov_p1_exam_maths.pdf",
        "data/raw/exams/2025_nov_p1_exam_maths.pdf",
    )
    memo_ref = _copy_ref(
        temp_root,
        ROOT / "data/raw/memos/2025_nov_p1_memo_maths.pdf",
        "data/raw/memos/2025_nov_p1_memo_maths.pdf",
    )
    payload = json.loads((temp_root / pool_ref["path"]).read_text(encoding="utf-8"))
    variant_ids = [item["variant_id"] for item in payload["variants"]]
    metadata = {
        "question_id": QUESTION_ID,
        "year": 2025,
        "paper": "P1",
        "subquestion": "1.1.1",
        "skill_id": "algebra.quadratic.solve",
        "exact_pool_file": POOL_FILE,
        "pool_sha256": pool_ref["sha256"],
        "marking_rule_version": f"sha256:{marking_ref['sha256']}",
        "source_documents": {"exam": exam_ref, "memo": memo_ref},
        "content_files": {
            "template": template_ref,
            "playbook": playbook_ref,
            "marking_rules": marking_ref,
            "variant_pool": pool_ref,
        },
        "variant_ids": variant_ids,
        "author_id": "content-author-fixture",
    }
    evidence_path = temp_root / "reports/independent-qa/q1-1-1-review.json"
    evidence_path.parent.mkdir(parents=True, exist_ok=True)
    evidence_path.write_text(
        json.dumps({
            "schema_version": 1,
            "content_version_id": content_version_id(metadata),
            "question_id": QUESTION_ID,
            "reviewer_id": "independent-reviewer-fixture",
            "checks": {"source": True, "mathematics": True, "marking": True, "variants": True},
            "variant_ids": variant_ids,
            "source_hashes": {key: ref["sha256"] for key, ref in metadata["source_documents"].items()},
            "content_hashes": {key: ref["sha256"] for key, ref in metadata["content_files"].items()},
        }),
        encoding="utf-8",
    )
    evidence_ref = {
        "path": evidence_path.relative_to(temp_root).as_posix(),
        "sha256": _sha(evidence_path),
    }
    problem = next(
        item for item in load_year_questions(2025, paper="P1")
        if item.problem_id == QUESTION_ID
    )
    pool_dir = temp_root / "data/processed/tutor/variant_pools"
    return problem, pool_dir, metadata, evidence_ref, variant_ids


def _approve_and_activate(registry: Path, version_id: str, evidence_ref, variant_ids):
    _pin_current_head(registry)
    reviewer_id = "independent-reviewer-fixture"
    reviewer_signature = make_reviewer_signature(
        registry,
        version_id=version_id,
        reviewer_id=reviewer_id,
        evidence_ref=evidence_ref["path"],
        evidence_sha256=evidence_ref["sha256"],
        verified_variant_ids=variant_ids,
        key_id=REVIEW_KEY_ID,
    )
    verify_content_version(
        registry,
        version_id,
        reviewer_id=reviewer_id,
        evidence_ref=evidence_ref["path"],
        evidence_sha256=evidence_ref["sha256"],
        verified_variant_ids=variant_ids,
        reviewer_key_id=REVIEW_KEY_ID,
        reviewer_signature=reviewer_signature,
    )
    _pin_current_head(registry)
    approval_signature = make_approval_signature(
        registry,
        version_id=version_id,
        approver_id="owner-fixture",
        approval_ref="test-only-owner-approval",
        approved_scope="FORMATIVE_ONLY",
        key_id=APPROVAL_KEY_ID,
    )
    approve_content_version(
        registry,
        version_id,
        approver_id="owner-fixture",
        approval_ref="test-only-owner-approval",
        approved_scope="FORMATIVE_ONLY",
        approval_key_id=APPROVAL_KEY_ID,
        approval_signature=approval_signature,
    )
    _pin_current_head(registry)
    activation_signature = make_activation_signature(
        registry,
        version_id=version_id,
        activated_by="integrator-fixture",
        activation_ref="test-only-activation",
        use_scope="FORMATIVE_ONLY",
        supersedes=None,
        key_id=ACTIVATION_KEY_ID,
    )
    activate_content_version(
        registry,
        version_id,
        activated_by="integrator-fixture",
        activation_ref="test-only-activation",
        use_scope="FORMATIVE_ONLY",
        activation_key_id=ACTIVATION_KEY_ID,
        activation_signature=activation_signature,
    )
    _pin_current_head(registry)


def test_recomputed_hash_chain_cannot_forge_owner_approval(tmp_path: Path):
    _problem, _pool_dir, metadata, evidence_ref, variant_ids = _fixture(tmp_path)
    registry = registry_path(tmp_path)
    version_id = register_content_version(registry, metadata)
    _pin_current_head(registry)
    reviewer_signature = make_reviewer_signature(
        registry,
        version_id=version_id,
        reviewer_id="independent-reviewer-fixture",
        evidence_ref=evidence_ref["path"],
        evidence_sha256=evidence_ref["sha256"],
        verified_variant_ids=variant_ids,
        key_id=REVIEW_KEY_ID,
    )
    verify_content_version(
        registry,
        version_id,
        reviewer_id="independent-reviewer-fixture",
        evidence_ref=evidence_ref["path"],
        evidence_sha256=evidence_ref["sha256"],
        verified_variant_ids=variant_ids,
        reviewer_key_id=REVIEW_KEY_ID,
        reviewer_signature=reviewer_signature,
    )
    approval_signature = make_approval_signature(
        registry,
        version_id=version_id,
        approver_id="owner-fixture",
        approval_ref="test-only-owner-approval",
        approved_scope="FORMATIVE_ONLY",
        key_id=APPROVAL_KEY_ID,
    )
    approve_content_version(
        registry,
        version_id,
        approver_id="owner-fixture",
        approval_ref="test-only-owner-approval",
        approved_scope="FORMATIVE_ONLY",
        approval_key_id=APPROVAL_KEY_ID,
        approval_signature=approval_signature,
    )

    lines = registry.read_text(encoding="utf-8").splitlines()
    forged = json.loads(lines[-1])
    forged["details"]["approved_scope"] = "INDEPENDENT_ASSESSMENT"
    forged["event_sha256"] = _event_hash(forged)
    lines[-1] = json.dumps(forged, sort_keys=True, separators=(",", ":"), ensure_ascii=False)
    registry.write_text("\n".join(lines) + "\n", encoding="utf-8")
    with pytest.raises(ContentRegistryError, match="approver signature"):
        read_registry(registry)


def test_recomputed_hash_chain_cannot_forge_reviewer_evidence(tmp_path: Path):
    _problem, _pool_dir, metadata, evidence_ref, variant_ids = _fixture(tmp_path)
    registry = registry_path(tmp_path)
    version_id = register_content_version(registry, metadata)
    _pin_current_head(registry)
    signature = make_reviewer_signature(
        registry,
        version_id=version_id,
        reviewer_id="independent-reviewer-fixture",
        evidence_ref=evidence_ref["path"],
        evidence_sha256=evidence_ref["sha256"],
        verified_variant_ids=variant_ids,
        key_id=REVIEW_KEY_ID,
    )
    verify_content_version(
        registry,
        version_id,
        reviewer_id="independent-reviewer-fixture",
        evidence_ref=evidence_ref["path"],
        evidence_sha256=evidence_ref["sha256"],
        verified_variant_ids=variant_ids,
        reviewer_key_id=REVIEW_KEY_ID,
        reviewer_signature=signature,
    )
    lines = registry.read_text(encoding="utf-8").splitlines()
    forged = json.loads(lines[-1])
    forged["details"]["evidence_sha256"] = "0" * 64
    forged["event_sha256"] = _event_hash(forged)
    lines[-1] = json.dumps(forged, sort_keys=True, separators=(",", ":"), ensure_ascii=False)
    registry.write_text("\n".join(lines) + "\n", encoding="utf-8")
    with pytest.raises(ContentRegistryError, match="reviewer signature"):
        read_registry(registry)


def test_approval_key_is_external_and_bound_to_approver_identity(tmp_path: Path, monkeypatch):
    _problem, _pool_dir, metadata, evidence_ref, variant_ids = _fixture(tmp_path)
    registry = registry_path(tmp_path)
    version_id = register_content_version(registry, metadata)
    _pin_current_head(registry)
    reviewer_signature = make_reviewer_signature(
        registry,
        version_id=version_id,
        reviewer_id="independent-reviewer-fixture",
        evidence_ref=evidence_ref["path"],
        evidence_sha256=evidence_ref["sha256"],
        verified_variant_ids=variant_ids,
        key_id=REVIEW_KEY_ID,
    )
    verify_content_version(
        registry,
        version_id,
        reviewer_id="independent-reviewer-fixture",
        evidence_ref=evidence_ref["path"],
        evidence_sha256=evidence_ref["sha256"],
        verified_variant_ids=variant_ids,
        reviewer_key_id=REVIEW_KEY_ID,
        reviewer_signature=reviewer_signature,
    )
    imposter_signature = make_approval_signature(
            registry,
            version_id=version_id,
            approver_id="untrusted-imposter",
            approval_ref="forged",
            approved_scope="FORMATIVE_ONLY",
            key_id=APPROVAL_KEY_ID,
        )
    with pytest.raises(ContentRegistryError, match="approver signature"):
        approve_content_version(
            registry,
            version_id,
            approver_id="untrusted-imposter",
            approval_ref="forged",
            approved_scope="FORMATIVE_ONLY",
            approval_key_id=APPROVAL_KEY_ID,
            approval_signature=imposter_signature,
        )
    signature = make_approval_signature(
        registry,
        version_id=version_id,
        approver_id="owner-fixture",
        approval_ref="test-only-owner-approval",
        approved_scope="FORMATIVE_ONLY",
        key_id=APPROVAL_KEY_ID,
    )
    monkeypatch.setattr(registry_module, "TRUSTED_PUBLIC_KEYS", {REVIEW_KEY_ID: _TEST_PUBLIC_KEYS[REVIEW_KEY_ID]})
    with pytest.raises(ContentRegistryError, match="signature is invalid or not trusted"):
        approve_content_version(
            registry,
            version_id,
            approver_id="owner-fixture",
            approval_ref="test-only-owner-approval",
            approved_scope="FORMATIVE_ONLY",
            approval_key_id=APPROVAL_KEY_ID,
            approval_signature=signature,
        )


def test_versioned_pool_requires_independent_review_approval_and_exact_bytes(tmp_path: Path):
    problem, pool_dir, metadata, evidence_ref, variant_ids = _fixture(tmp_path)
    assert verified_pool_path(pool_dir, problem) is None

    events_path = registry_path(tmp_path)
    version_id = register_content_version(events_path, metadata)
    assert active_pool_version(
        tmp_path,
        question_id=QUESTION_ID,
        skill_id=problem.skill_id,
        pool_filename=POOL_FILE,
        pool_sha256=metadata["pool_sha256"],
    ) is None

    with pytest.raises(ContentRegistryError, match="independent"):
        verify_content_version(
            events_path,
            version_id,
            reviewer_id=metadata["author_id"],
            evidence_ref=evidence_ref["path"],
            evidence_sha256=evidence_ref["sha256"],
            verified_variant_ids=variant_ids,
            reviewer_key_id=REVIEW_KEY_ID,
            reviewer_signature="0" * 64,
        )
    with pytest.raises(ContentRegistryError, match="approved"):
        activate_content_version(
            events_path,
            version_id,
            activated_by="integrator-fixture",
            activation_ref="premature",
            use_scope="FORMATIVE_ONLY",
            activation_key_id=ACTIVATION_KEY_ID,
            activation_signature="0" * 64,
        )

    _approve_and_activate(events_path, version_id, evidence_ref, variant_ids)
    loaded = verified_pool_path(pool_dir, problem)
    assert loaded is not None
    assert [item["variant_id"] for item in loaded[1]] == variant_ids
    assert all(item["_content_version"]["content_version_id"] == version_id for item in loaded[1])
    assert all(item["_content_version"]["use_scope"] == "FORMATIVE_ONLY" for item in loaded[1])


def test_versioned_pool_fails_closed_after_pool_or_registry_tampering(tmp_path: Path):
    problem, pool_dir, metadata, evidence_ref, variant_ids = _fixture(tmp_path)
    events_path = registry_path(tmp_path)
    version_id = register_content_version(events_path, metadata)
    _approve_and_activate(events_path, version_id, evidence_ref, variant_ids)
    assert verified_pool_path(pool_dir, problem) is not None

    pool_path = pool_dir / POOL_FILE
    pool_path.write_bytes(pool_path.read_bytes() + b"\n")
    assert verified_pool_path(pool_dir, problem) is None
    shutil.copyfile(ROOT / "data/processed/tutor/variant_pools" / POOL_FILE, pool_path)
    raw = events_path.read_text(encoding="utf-8")
    events_path.write_text(raw.replace("test-only-owner-approval", "edited-owner-approval"), encoding="utf-8")
    assert verified_pool_path(pool_dir, problem) is None


def test_trusted_checkpoint_blocks_rollback_and_unconfigured_activation(tmp_path: Path, monkeypatch):
    problem, pool_dir, metadata, evidence_ref, variant_ids = _fixture(tmp_path)
    events_path = registry_path(tmp_path)
    version_id = register_content_version(events_path, metadata)
    _approve_and_activate(events_path, version_id, evidence_ref, variant_ids)
    pinned_head = registry_module.TRUSTED_REGISTRY_HEAD_SHA256
    assert pinned_head
    assert verified_pool_path(pool_dir, problem) is not None

    monkeypatch.setattr(registry_module, "TRUSTED_REGISTRY_HEAD_SHA256", None)
    assert verified_pool_path(pool_dir, problem) is None
    monkeypatch.setattr(registry_module, "TRUSTED_REGISTRY_HEAD_SHA256", pinned_head)

    lines = events_path.read_text(encoding="utf-8").splitlines()
    events_path.write_text("\n".join(lines[:-1]) + "\n", encoding="utf-8")
    assert verified_pool_path(pool_dir, problem) is None
    events_path.unlink()
    assert verified_pool_path(pool_dir, problem) is None


def test_registry_draft_or_corruption_cannot_fall_back_to_legacy_pool(tmp_path: Path, monkeypatch):
    problem, pool_dir, metadata, _evidence_ref, _variant_ids = _fixture(tmp_path)
    sentinel = (pool_dir / "legacy-sentinel.json", [{"legacy": True}])
    monkeypatch.setattr(
        pool_identity_module,
        "_verified_pool_path_from_legacy_record",
        lambda *_args, **_kwargs: sentinel,
    )
    register_content_version(registry_path(tmp_path), metadata)
    assert verified_pool_path(pool_dir, problem) is None

    corrupt_root = tmp_path / "corrupt"
    corrupt_pool_dir = corrupt_root / "data/processed/tutor/variant_pools"
    corrupt_pool_dir.mkdir(parents=True)
    registry_path(corrupt_root).parent.mkdir(parents=True, exist_ok=True)
    registry_path(corrupt_root).write_text("{malformed\n", encoding="utf-8")
    assert verified_pool_path(corrupt_pool_dir, problem) is None

    missing_root = tmp_path / "missing"
    missing_pool_dir = missing_root / "data/processed/tutor/variant_pools"
    missing_pool_dir.mkdir(parents=True)
    monkeypatch.setattr(registry_module, "TRUSTED_REGISTRY_HEAD_SHA256", "f" * 64)
    assert verified_pool_path(missing_pool_dir, problem) is None


def test_content_version_rejects_non_ten_pool_and_scope_escalation(tmp_path: Path):
    problem, pool_dir, metadata, evidence_ref, variant_ids = _fixture(tmp_path)
    path = registry_path(tmp_path)
    wrong_count = dict(metadata, variant_ids=variant_ids + ["EXTRA_VARIANT"])
    with pytest.raises(ContentRegistryError, match="exactly ten"):
        register_content_version(path, wrong_count)

    version_id = register_content_version(path, metadata)
    _pin_current_head(path)
    reviewer_signature = make_reviewer_signature(
        path,
        version_id=version_id,
        reviewer_id="independent-reviewer-fixture",
        evidence_ref=evidence_ref["path"],
        evidence_sha256=evidence_ref["sha256"],
        verified_variant_ids=variant_ids,
        key_id=REVIEW_KEY_ID,
    )
    verify_content_version(
        path,
        version_id,
        reviewer_id="independent-reviewer-fixture",
        evidence_ref=evidence_ref["path"],
        evidence_sha256=evidence_ref["sha256"],
        verified_variant_ids=variant_ids,
        reviewer_key_id=REVIEW_KEY_ID,
        reviewer_signature=reviewer_signature,
    )
    _pin_current_head(path)
    approval_signature = make_approval_signature(
        path,
        version_id=version_id,
        approver_id="owner-fixture",
        approval_ref="test-only-owner-approval",
        approved_scope="FORMATIVE_ONLY",
        key_id=APPROVAL_KEY_ID,
    )
    approve_content_version(
        path,
        version_id,
        approver_id="owner-fixture",
        approval_ref="test-only-owner-approval",
        approved_scope="FORMATIVE_ONLY",
        approval_key_id=APPROVAL_KEY_ID,
        approval_signature=approval_signature,
    )
    _pin_current_head(path)
    escalated_signature = make_activation_signature(
        path,
        version_id=version_id,
        activated_by="integrator-fixture",
        activation_ref="escalation-attempt",
        use_scope="INDEPENDENT_ASSESSMENT",
        supersedes=None,
        key_id=ACTIVATION_KEY_ID,
    )
    with pytest.raises(ContentRegistryError, match="approved scope"):
        activate_content_version(
            path,
            version_id,
            activated_by="integrator-fixture",
            activation_ref="escalation-attempt",
            use_scope="INDEPENDENT_ASSESSMENT",
            activation_key_id=ACTIVATION_KEY_ID,
            activation_signature=escalated_signature,
        )
    assert verified_pool_path(pool_dir, problem) is None


def test_replacement_version_is_append_only_and_explicitly_supersedes(tmp_path: Path):
    _problem, _pool_dir, first_metadata, first_evidence, first_ids = _fixture(tmp_path)
    events_path = registry_path(tmp_path)
    first_id = register_content_version(events_path, first_metadata)
    _approve_and_activate(events_path, first_id, first_evidence, first_ids)
    first_history = [line for line in events_path.read_text(encoding="utf-8").splitlines()]
    first_event_hashes = [json.loads(line)["event_sha256"] for line in first_history]

    second_metadata = dict(first_metadata)
    second_content_files = dict(first_metadata["content_files"])
    second_playbook_path = tmp_path / "data/processed/tutor/playbooks/2025_P1_Q1.version-2.json"
    second_playbook_path.parent.mkdir(parents=True, exist_ok=True)
    second_playbook_path.write_text('{"version":2,"teaching":"revised draft"}', encoding="utf-8")
    second_content_files["playbook"] = {
        "path": second_playbook_path.relative_to(tmp_path).as_posix(),
        "sha256": _sha(second_playbook_path),
    }
    second_metadata["content_files"] = second_content_files
    second_id = register_content_version(events_path, second_metadata)
    _pin_current_head(events_path)
    second_evidence_path = tmp_path / "reports/independent-qa/q1-1-1-review-v2.json"
    second_evidence_path.write_text('{"checks":"reviewed version 2"}', encoding="utf-8")
    second_evidence = {
        "path": second_evidence_path.relative_to(tmp_path).as_posix(),
        "sha256": _sha(second_evidence_path),
    }
    second_review_signature = make_reviewer_signature(
        events_path,
        version_id=second_id,
        reviewer_id="independent-reviewer-fixture",
        evidence_ref=second_evidence["path"],
        evidence_sha256=second_evidence["sha256"],
        verified_variant_ids=first_ids,
        key_id=REVIEW_KEY_ID,
    )
    verify_content_version(
        events_path,
        second_id,
        reviewer_id="independent-reviewer-fixture",
        evidence_ref=second_evidence["path"],
        evidence_sha256=second_evidence["sha256"],
        verified_variant_ids=first_ids,
        reviewer_key_id=REVIEW_KEY_ID,
        reviewer_signature=second_review_signature,
    )
    _pin_current_head(events_path)
    second_approval_signature = make_approval_signature(
        events_path,
        version_id=second_id,
        approver_id="owner-fixture",
        approval_ref="test-only-owner-approval-v2",
        approved_scope="FORMATIVE_ONLY",
        key_id=APPROVAL_KEY_ID,
    )
    approve_content_version(
        events_path,
        second_id,
        approver_id="owner-fixture",
        approval_ref="test-only-owner-approval-v2",
        approved_scope="FORMATIVE_ONLY",
        approval_key_id=APPROVAL_KEY_ID,
        approval_signature=second_approval_signature,
    )
    _pin_current_head(events_path)
    second_activation_signature = make_activation_signature(
        events_path,
        version_id=second_id,
        activated_by="integrator-fixture",
        activation_ref="test-only-activation-v2",
        use_scope="FORMATIVE_ONLY",
        supersedes=first_id,
        key_id=ACTIVATION_KEY_ID,
    )
    activate_content_version(
        events_path,
        second_id,
        activated_by="integrator-fixture",
        activation_ref="test-only-activation-v2",
        use_scope="FORMATIVE_ONLY",
        activation_key_id=ACTIVATION_KEY_ID,
        activation_signature=second_activation_signature,
        supersedes=first_id,
    )

    lines = events_path.read_text(encoding="utf-8").splitlines()
    assert [json.loads(line)["event_sha256"] for line in lines[: len(first_event_hashes)]] == first_event_hashes
    assert len(lines) == len(first_event_hashes) + 4
    assert json.loads(lines[-1])["event_type"] == "version_activated"
    active = active_version_for_question(events_path, QUESTION_ID)
    assert active is not None and active["content_version_id"] == second_id
