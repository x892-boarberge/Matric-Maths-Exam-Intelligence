"""Append-only approval lifecycle for examination-content versions.

The registry is deliberately separate from the historical completion ledger.
It gives a corrected pool a versioned path to activation without changing the
hash or status of an earlier validation record. The JSONL event chain is
append-only by contract: edits, removals, reordering, or broken hash links are
rejected by the reader.

This module does not approve content by itself. Callers must record distinct
author, independent reviewer, and approver identities plus evidence/approval
references before a version can be activated.
"""
from __future__ import annotations

import hashlib
import base64
import json
import os
import re
from datetime import datetime, timezone
from pathlib import Path, PurePosixPath
from typing import Any

from cryptography.exceptions import InvalidSignature
from cryptography.hazmat.primitives.asymmetric.ed25519 import Ed25519PublicKey


REGISTRY_RELATIVE_PATH = Path("data/processed/tutor/content-version-events.jsonl")
SCHEMA_VERSION = 1
TRUSTED_PUBLIC_KEYS: dict[str, dict[str, Any]] = {}
# A deployment must pin this head in a protected release configuration. With
# no checkpoint configured, registry versions are never returned as active.
TRUSTED_REGISTRY_HEAD_SHA256: str | None = None
# Source hashes are pinned by an independently reviewed release change. An
# empty map means no source may be used for a versioned activation.
TRUSTED_SOURCE_HASHES: dict[str, str] = {}
_QUESTION_RE = re.compile(r"(?P<year>\d{4})_(?P<paper>P[12])_Q(?P<subquestion>\d+(?:\.\d+)+)\Z")
_SHA256_RE = re.compile(r"[0-9a-f]{64}\Z")
_SCOPES = {"FORMATIVE_ONLY", "INDEPENDENT_ASSESSMENT", "MASTERY_ASSESSMENT"}
_TRANSITIONS = {
    "draft": {"verified", "blocked", "withdrawn"},
    "verified": {"approved", "blocked", "withdrawn"},
    "approved": {"active", "blocked", "withdrawn"},
    "active": {"superseded", "blocked", "withdrawn"},
    "blocked": set(),
    "superseded": set(),
    "withdrawn": set(),
}


class ContentRegistryError(ValueError):
    """Raised when content identity, approval history, or event integrity fails."""


def _canonical(value: Any) -> bytes:
    return json.dumps(value, sort_keys=True, separators=(",", ":"), ensure_ascii=False).encode("utf-8")


def _sha256_bytes(value: bytes) -> str:
    return hashlib.sha256(value).hexdigest()


def _is_sha256(value: Any) -> bool:
    return isinstance(value, str) and _SHA256_RE.fullmatch(value.lower()) is not None


def _trusted_public_key(key_id: str, actor_id: str, role: str, sequence: int) -> Ed25519PublicKey:
    """Resolve an externally provisioned public key; signing keys never enter the app."""
    if not isinstance(key_id, str) or not re.fullmatch(r"[A-Za-z0-9._-]{1,80}", key_id):
        raise ContentRegistryError(f"{role} key ID is invalid")
    record = TRUSTED_PUBLIC_KEYS.get(key_id)
    if not isinstance(record, dict):
        raise ContentRegistryError(f"{role} public key is not pinned by the application")
    roles = record.get("roles")
    if (
        not isinstance(record.get("principal_id"), str)
        or not isinstance(roles, list)
        or any(not isinstance(item, str) for item in roles)
        or record.get("principal_id") != actor_id
        or role not in roles
    ):
        raise ContentRegistryError(f"{role} key is not authorized for the named principal")
    valid_from = record.get("valid_from_sequence", 1)
    valid_through = record.get("valid_through_sequence")
    if not isinstance(valid_from, int) or sequence < valid_from:
        raise ContentRegistryError("signing key is not valid at this registry sequence")
    if valid_through is not None and (not isinstance(valid_through, int) or sequence > valid_through):
        raise ContentRegistryError("signing key is revoked for this registry sequence")
    encoded = record.get("public_key_base64")
    if not isinstance(encoded, str):
        raise ContentRegistryError(f"pinned {role} public key is malformed")
    try:
        raw_key = base64.b64decode(encoded, validate=True)
    except (ValueError, base64.binascii.Error) as exc:
        raise ContentRegistryError(f"pinned {role} public key is not valid base64") from exc
    if len(raw_key) != 32:
        raise ContentRegistryError(f"pinned {role} Ed25519 public key must be 32 bytes")
    fingerprint = hashlib.sha256(raw_key).hexdigest()
    for other_id, other in TRUSTED_PUBLIC_KEYS.items():
        if other_id == key_id or not isinstance(other, dict):
            continue
        other_encoded = other.get("public_key_base64")
        if not isinstance(other_encoded, str):
            continue
        try:
            other_raw = base64.b64decode(other_encoded, validate=True)
        except (ValueError, base64.binascii.Error):
            continue
        if hashlib.sha256(other_raw).hexdigest() == fingerprint:
            raise ContentRegistryError("the same public key cannot represent multiple registry identities")
    try:
        return Ed25519PublicKey.from_public_bytes(raw_key)
    except ValueError as exc:
        raise ContentRegistryError(f"pinned {role} Ed25519 public key is invalid") from exc


def content_event_signing_payload(
    *, event_type: str, version_id: str, sequence: int,
    previous_event_sha256: str, details: dict[str, Any],
) -> bytes:
    """Canonical message for an offline Ed25519 signer; binds order and history."""
    signed_details = {key: value for key, value in details.items() if not key.endswith("_signature")}
    return _canonical(
        {
            "purpose": "methodmarker.content-registry-event.v1",
            "schema_version": SCHEMA_VERSION,
            "event_type": event_type,
            "content_version_id": version_id,
            "sequence": sequence,
            "previous_event_sha256": previous_event_sha256,
            "details": signed_details,
        }
    )


def next_event_position(path: Path) -> tuple[int, str]:
    require_checkpoint = TRUSTED_REGISTRY_HEAD_SHA256 is not None
    events, _states = read_registry(
        path,
        expected_head_sha256=TRUSTED_REGISTRY_HEAD_SHA256,
        require_checkpoint=require_checkpoint,
    )
    return len(events) + 1, events[-1]["event_sha256"] if events else ""


def _verify_event_signature(
    event: dict[str, Any], *, role: str, actor_field: str,
    key_field: str, signature_field: str,
) -> None:
    details = event.get("details")
    if not isinstance(details, dict):
        raise ContentRegistryError("signed event details are malformed")
    key_id = details.get(key_field)
    actor_id = details.get(actor_field)
    signature_text = details.get(signature_field)
    sequence = event.get("sequence")
    if not isinstance(sequence, int) or not isinstance(actor_id, str) or not actor_id.strip():
        raise ContentRegistryError(f"{role} signature lacks an actor or sequence")
    if not isinstance(signature_text, str):
        raise ContentRegistryError(f"{role} signature is required")
    try:
        signature = base64.b64decode(signature_text, validate=True)
        public_key = _trusted_public_key(str(key_id or ""), actor_id, role, sequence)
        message = content_event_signing_payload(
            event_type=event["event_type"],
            version_id=event["content_version_id"],
            sequence=sequence,
            previous_event_sha256=event["previous_event_sha256"],
            details=details,
        )
        public_key.verify(signature, message)
    except (ValueError, TypeError, InvalidSignature) as exc:
        raise ContentRegistryError(f"{role} signature is invalid or not trusted") from exc


def _safe_relative_path(value: Any) -> str:
    if not isinstance(value, str) or not value.strip():
        raise ContentRegistryError("content file path is required")
    path = PurePosixPath(value.replace("\\", "/"))
    if path.is_absolute() or any(part in {"", ".", ".."} for part in path.parts):
        raise ContentRegistryError("content file path must stay inside the repository")
    return path.as_posix()


def _validate_file_ref(value: Any, *, label: str) -> dict[str, str]:
    if not isinstance(value, dict):
        raise ContentRegistryError(f"{label} file reference must be an object")
    path = _safe_relative_path(value.get("path"))
    digest = value.get("sha256")
    if not _is_sha256(digest):
        raise ContentRegistryError(f"{label} file reference needs a SHA-256")
    return {"path": path, "sha256": digest.lower()}


def version_identity_payload(metadata: dict[str, Any]) -> dict[str, Any]:
    """Return the immutable fields that determine a content version ID."""
    if not isinstance(metadata, dict):
        raise ContentRegistryError("version metadata must be an object")
    question_id = metadata.get("question_id")
    match = _QUESTION_RE.fullmatch(str(question_id or ""))
    if match is None:
        raise ContentRegistryError("question ID must include exact year, paper, and subquestion")
    year = int(match.group("year"))
    paper = match.group("paper")
    subquestion = match.group("subquestion")
    if metadata.get("year") != year or metadata.get("paper") != paper or metadata.get("subquestion") != subquestion:
        raise ContentRegistryError("question ID and declared source scope do not match")
    skill_id = metadata.get("skill_id")
    if not isinstance(skill_id, str) or not skill_id.strip():
        raise ContentRegistryError("canonical skill ID is required")

    pool_file = metadata.get("exact_pool_file")
    expected_pool_file = f"{year}_{paper}_Q{subquestion}_pool.json"
    if pool_file != expected_pool_file:
        raise ContentRegistryError("pool filename must exactly match question scope")
    pool_digest = metadata.get("pool_sha256")
    if not _is_sha256(pool_digest):
        raise ContentRegistryError("pool hash is required")

    sources = metadata.get("source_documents")
    if not isinstance(sources, dict) or set(sources) != {"exam", "memo"}:
        raise ContentRegistryError("exam and memorandum source references are required")
    source_refs = {
        key: _validate_file_ref(sources.get(key), label=f"source {key}")
        for key in sorted(sources)
    }
    paper_code = paper[-1].lower()
    expected_exam = f"data/raw/exams/{year}_nov_p{paper_code}_exam_maths.pdf"
    expected_memo = (
        "data/raw/memos/2025_nov_p2_memo_maths_official_dbe.pdf"
        if year == 2025 and paper == "P2"
        else f"data/raw/memos/{year}_nov_p{paper_code}_memo_maths.pdf"
    )
    if source_refs["exam"]["path"] != expected_exam or source_refs["memo"]["path"] != expected_memo:
        raise ContentRegistryError("source paths must match the canonical year/paper examination and authentic memorandum")
    for reference in source_refs.values():
        trusted_hash = TRUSTED_SOURCE_HASHES.get(reference["path"])
        if not _is_sha256(trusted_hash) or reference["sha256"] != trusted_hash.lower():
            raise ContentRegistryError("official source hash is not pinned in the protected source manifest")

    content_files = metadata.get("content_files")
    if not isinstance(content_files, dict) or set(content_files) != {"template", "playbook", "marking_rules", "variant_pool"}:
        raise ContentRegistryError("template, playbook, marking rules, and variant pool references are required")
    content_refs = {
        key: _validate_file_ref(content_files.get(key), label=f"content {key}")
        for key in sorted(content_files)
    }
    if PurePosixPath(content_refs["variant_pool"]["path"]).name != pool_file or content_refs["variant_pool"]["sha256"] != pool_digest.lower():
        raise ContentRegistryError("variant-pool file reference must match its exact filename and hash")
    marking_version = metadata.get("marking_rule_version")
    expected_marking_version = f"sha256:{content_refs['marking_rules']['sha256']}"
    if marking_version != expected_marking_version:
        raise ContentRegistryError("marking-rule version must match the exact marking-rules file hash")

    author_id = metadata.get("author_id")
    if not isinstance(author_id, str) or not author_id.strip():
        raise ContentRegistryError("author identity is required")

    variant_ids = metadata.get("variant_ids")
    if not isinstance(variant_ids, list) or not variant_ids or any(not isinstance(item, str) or not item.strip() for item in variant_ids):
        raise ContentRegistryError("stable variant IDs are required")
    if len(variant_ids) != 10:
        raise ContentRegistryError("new active content versions must contain exactly ten eligible variants")
    if len(variant_ids) != len(set(variant_ids)):
        raise ContentRegistryError("variant IDs must be unique within the version")

    return {
        "schema_version": SCHEMA_VERSION,
        "question_id": question_id,
        "year": year,
        "paper": paper,
        "subquestion": subquestion,
        "skill_id": skill_id,
        "exact_pool_file": pool_file,
        "pool_sha256": pool_digest.lower(),
        "marking_rule_version": marking_version,
        "source_documents": source_refs,
        "content_files": content_refs,
        "variant_ids": list(variant_ids),
        "author_id": author_id,
    }


def content_version_id(metadata: dict[str, Any]) -> str:
    """Compute a deterministic ID from source, content, marking, and variant hashes."""
    digest = _sha256_bytes(_canonical(version_identity_payload(metadata)))
    return f"cv{SCHEMA_VERSION}:sha256:{digest}"


def registry_path(repository_root: Path) -> Path:
    return Path(repository_root) / REGISTRY_RELATIVE_PATH


def _event_hash(event: dict[str, Any]) -> str:
    payload = {key: value for key, value in event.items() if key != "event_sha256"}
    return _sha256_bytes(_canonical(payload))


def _new_event(*, seq: int, previous_hash: str, event_type: str, version_id: str, details: dict[str, Any]) -> dict[str, Any]:
    # Informational display timestamp only: authorization is bound to the
    # signed sequence/previous hash and never relies on wall-clock time.
    event = {
        "schema_version": SCHEMA_VERSION,
        "sequence": seq,
        "previous_event_sha256": previous_hash,
        "event_type": event_type,
        "content_version_id": version_id,
        "details": details,
        "recorded_at": datetime.now(timezone.utc).isoformat(),
    }
    event["event_sha256"] = _event_hash(event)
    return event


def _apply_event(states: dict[str, dict[str, Any]], event: dict[str, Any]) -> None:
    event_type = event.get("event_type")
    version_id = event.get("content_version_id")
    details = event.get("details")
    if not isinstance(details, dict) or not isinstance(version_id, str) or not version_id.startswith(f"cv{SCHEMA_VERSION}:sha256:"):
        raise ContentRegistryError("registry event has an invalid version identity or details")
    if event_type == "version_created":
        if version_id in states:
            raise ContentRegistryError("content version creation cannot be repeated")
        metadata = details.get("metadata")
        if not isinstance(metadata, dict) or content_version_id(metadata) != version_id:
            raise ContentRegistryError("created version ID does not match immutable metadata")
        states[version_id] = {"status": "draft", "metadata": version_identity_payload(metadata), "events": [event]}
        return

    state = states.get(version_id)
    if state is None:
        raise ContentRegistryError("event refers to an unknown content version")
    transitions = {
        "version_verified": "verified",
        "version_approved": "approved",
        "version_activated": "active",
        "version_superseded": "superseded",
        "version_blocked": "blocked",
        "version_withdrawn": "withdrawn",
    }
    next_status = transitions.get(str(event_type))
    if next_status is None or next_status not in _TRANSITIONS.get(state["status"], set()):
        raise ContentRegistryError(f"invalid content lifecycle transition: {state['status']} -> {event_type}")

    if event_type == "version_verified":
        if set(details) != {
            "reviewer_id", "evidence_ref", "evidence_sha256", "checks",
            "verified_variant_ids", "review_key_id", "reviewer_signature",
        }:
            raise ContentRegistryError("verification event contains unsupported or unsigned fields")
        reviewer_id = details.get("reviewer_id")
        evidence_ref = details.get("evidence_ref")
        evidence_sha256 = details.get("evidence_sha256")
        checks = details.get("checks")
        if reviewer_id == state["metadata"]["author_id"]:
            raise ContentRegistryError("verification reviewer must be independent of the author")
        if not isinstance(reviewer_id, str) or not reviewer_id.strip() or not isinstance(evidence_ref, str) or not _is_sha256(evidence_sha256):
            raise ContentRegistryError("verification needs an independent reviewer and hash-bound evidence")
        _safe_relative_path(evidence_ref)
        if not isinstance(checks, dict) or any(checks.get(name) is not True for name in ("source", "mathematics", "marking", "variants")):
            raise ContentRegistryError("source, mathematics, marking, and variant checks must all pass")
        verified_ids = details.get("verified_variant_ids")
        if verified_ids != state["metadata"]["variant_ids"]:
            raise ContentRegistryError("verification must cover every versioned variant in stable order")
        _verify_event_signature(
            event, role="reviewer", actor_field="reviewer_id",
            key_field="review_key_id", signature_field="reviewer_signature",
        )
    elif event_type == "version_approved":
        if set(details) != {
            "approver_id", "approval_ref", "approved_scope",
            "approval_key_id", "approval_signature",
        }:
            raise ContentRegistryError("approval event contains unsupported or unsigned fields")
        approver_id = details.get("approver_id")
        approval_ref = details.get("approval_ref")
        approved_scope = details.get("approved_scope")
        if not isinstance(approver_id, str) or not approver_id.strip() or not isinstance(approval_ref, str) or not approval_ref.strip():
            raise ContentRegistryError("approval needs an identified approver and an approval reference")
        if approved_scope not in _SCOPES:
            raise ContentRegistryError("approval scope must be explicit")
        review_events = [item for item in state["events"] if item.get("event_type") == "version_verified"]
        if not review_events or approver_id in {state["metadata"]["author_id"], review_events[-1]["details"]["reviewer_id"]}:
            raise ContentRegistryError("approver must be distinct from the author and independent reviewer")
        _verify_event_signature(
            event, role="approver", actor_field="approver_id",
            key_field="approval_key_id", signature_field="approval_signature",
        )
        state["approved_scope"] = approved_scope
        state["approved_by"] = approver_id
    elif event_type == "version_activated":
        if set(details) != {
            "activated_by", "activation_ref", "use_scope", "supersedes",
            "activation_key_id", "activation_signature",
        }:
            raise ContentRegistryError("activation event contains unsupported or unsigned fields")
        activated_by = details.get("activated_by")
        activation_ref = details.get("activation_ref")
        use_scope = details.get("use_scope")
        if not isinstance(activated_by, str) or not activated_by.strip() or not isinstance(activation_ref, str) or not activation_ref.strip():
            raise ContentRegistryError("activation needs an identified operator and a reference")
        if use_scope != state.get("approved_scope"):
            raise ContentRegistryError("activation scope cannot exceed or differ from the approved scope")
        review_events = [item for item in state["events"] if item.get("event_type") == "version_verified"]
        reviewer_id = review_events[-1]["details"]["reviewer_id"] if review_events else None
        if activated_by in {state["metadata"]["author_id"], state.get("approved_by"), reviewer_id}:
            raise ContentRegistryError("activator must be distinct from the author, reviewer, and owner approver")
        _verify_event_signature(
            event, role="activator", actor_field="activated_by",
            key_field="activation_key_id", signature_field="activation_signature",
        )
        supersedes = details.get("supersedes")
        active_others = [
            other_id for other_id, other in states.items()
            if other["status"] == "active" and other["metadata"]["question_id"] == state["metadata"]["question_id"]
        ]
        if active_others:
            if len(active_others) != 1 or supersedes != active_others[0]:
                raise ContentRegistryError("activation must supersede the exact current version")
            old = states[active_others[0]]
            old["status"] = "superseded"
            old["superseded_by"] = version_id
        elif supersedes is not None:
            raise ContentRegistryError("there is no active version to supersede")
    elif event_type == "version_superseded":
        if set(details) != {"superseded_by", "reason", "changed_by", "admin_key_id", "admin_signature"}:
            raise ContentRegistryError("supersession event contains unsupported or unsigned fields")
        superseded_by = details.get("superseded_by")
        replacement = states.get(superseded_by)
        if (
            not isinstance(superseded_by, str)
            or replacement is None
            or replacement["metadata"]["question_id"] != state["metadata"]["question_id"]
        ):
            raise ContentRegistryError("replacement version must already exist for the same question")
        _verify_event_signature(
            event, role="content_admin", actor_field="changed_by",
            key_field="admin_key_id", signature_field="admin_signature",
        )
        state["superseded_by"] = superseded_by
    elif event_type in {"version_blocked", "version_withdrawn"}:
        if set(details) != {"reason", "changed_by", "admin_key_id", "admin_signature"}:
            raise ContentRegistryError("administrative event contains unsupported or unsigned fields")
        reason = details.get("reason")
        if not isinstance(reason, str) or not reason.strip():
            raise ContentRegistryError("blocked or withdrawn content needs a recorded reason")
        _verify_event_signature(
            event, role="content_admin", actor_field="changed_by",
            key_field="admin_key_id", signature_field="admin_signature",
        )

    state["status"] = next_status
    state["events"].append(event)


def read_registry(
    path: Path,
    *,
    expected_head_sha256: str | None = None,
    require_checkpoint: bool = False,
) -> tuple[list[dict[str, Any]], dict[str, dict[str, Any]]]:
    """Validate the complete append-only event chain and return derived states."""
    path = Path(path)
    if not path.exists():
        if require_checkpoint:
            raise ContentRegistryError("registry is missing while a trusted head is configured")
        return [], {}
    events: list[dict[str, Any]] = []
    states: dict[str, dict[str, Any]] = {}
    previous_hash = ""
    try:
        lines = path.read_text(encoding="utf-8").splitlines()
    except (OSError, UnicodeError) as exc:
        raise ContentRegistryError("content registry cannot be read") from exc
    for sequence, line in enumerate(lines, start=1):
        if not line.strip():
            raise ContentRegistryError("content registry cannot contain blank records")
        try:
            event = json.loads(line)
        except json.JSONDecodeError as exc:
            raise ContentRegistryError("content registry contains malformed JSON") from exc
        if not isinstance(event, dict) or event.get("schema_version") != SCHEMA_VERSION:
            raise ContentRegistryError("content registry schema version is invalid")
        if event.get("sequence") != sequence or event.get("previous_event_sha256") != previous_hash:
            raise ContentRegistryError("content registry sequence or previous-event link is invalid")
        if not _is_sha256(event.get("event_sha256")) or _event_hash(event) != event["event_sha256"]:
            raise ContentRegistryError("content registry event hash is invalid")
        _apply_event(states, event)
        events.append(event)
        previous_hash = event["event_sha256"]
    if require_checkpoint:
        if not _is_sha256(expected_head_sha256):
            raise ContentRegistryError("trusted registry head is not configured; activation fails closed")
        if not events or events[-1]["event_sha256"] != expected_head_sha256.lower():
            raise ContentRegistryError("registry head does not match the protected anti-rollback checkpoint")
    active_by_question: dict[str, list[str]] = {}
    for version_id, state in states.items():
        if state["status"] == "active":
            active_by_question.setdefault(state["metadata"]["question_id"], []).append(version_id)
    if any(len(ids) > 1 for ids in active_by_question.values()):
        raise ContentRegistryError("more than one active content version exists for a question")
    return events, states


def append_event(path: Path, *, event_type: str, version_id: str, details: dict[str, Any]) -> dict[str, Any]:
    """Serialize writers and append one validated event without rewriting history."""
    path = Path(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    lock_path = path.with_name(path.name + ".lock")
    with lock_path.open("a+b") as lock_handle:
        lock_handle.seek(0, os.SEEK_END)
        if lock_handle.tell() == 0:
            lock_handle.write(b"\0")
            lock_handle.flush()
        lock_handle.seek(0)
        if os.name == "nt":
            import msvcrt

            msvcrt.locking(lock_handle.fileno(), msvcrt.LK_LOCK, 1)
        else:
            import fcntl

            fcntl.flock(lock_handle.fileno(), fcntl.LOCK_EX)
        try:
            events, states = read_registry(path)
            event = _new_event(
                seq=len(events) + 1,
                previous_hash=events[-1]["event_sha256"] if events else "",
                event_type=event_type,
                version_id=version_id,
                details=details,
            )
            _apply_event(states, event)
            line = json.dumps(event, sort_keys=True, separators=(",", ":"), ensure_ascii=False).encode("utf-8") + b"\n"
            descriptor = os.open(path, os.O_WRONLY | os.O_CREAT | os.O_APPEND, 0o600)
            try:
                written = 0
                while written < len(line):
                    written += os.write(descriptor, line[written:])
                os.fsync(descriptor)
            finally:
                os.close(descriptor)
        finally:
            lock_handle.seek(0)
            if os.name == "nt":
                msvcrt.locking(lock_handle.fileno(), msvcrt.LK_UNLCK, 1)
            else:
                fcntl.flock(lock_handle.fileno(), fcntl.LOCK_UN)
    return event


def register_content_version(path: Path, metadata: dict[str, Any]) -> str:
    """Append a new draft version while preserving every earlier version event."""
    identity = version_identity_payload(metadata)
    version_id = content_version_id(metadata)
    append_event(path, event_type="version_created", version_id=version_id, details={"metadata": identity})
    return version_id


def verify_content_version(
    path: Path,
    version_id: str,
    *,
    reviewer_id: str,
    evidence_ref: str,
    evidence_sha256: str,
    verified_variant_ids: list[str],
    reviewer_key_id: str,
    reviewer_signature: str,
) -> dict[str, Any]:
    return append_event(
        path,
        event_type="version_verified",
        version_id=version_id,
        details={
            "reviewer_id": reviewer_id,
            "evidence_ref": evidence_ref,
            "evidence_sha256": evidence_sha256.lower(),
            "checks": {"source": True, "mathematics": True, "marking": True, "variants": True},
            "verified_variant_ids": list(verified_variant_ids),
            "review_key_id": reviewer_key_id,
            "reviewer_signature": reviewer_signature,
        },
    )


def approve_content_version(
    path: Path,
    version_id: str,
    *,
    approver_id: str,
    approval_ref: str,
    approved_scope: str,
    approval_key_id: str,
    approval_signature: str,
) -> dict[str, Any]:
    return append_event(
        path,
        event_type="version_approved",
        version_id=version_id,
        details={
            "approver_id": approver_id,
            "approval_ref": approval_ref,
            "approved_scope": approved_scope,
            "approval_key_id": approval_key_id,
            "approval_signature": approval_signature,
        },
    )


def activate_content_version(
    path: Path,
    version_id: str,
    *,
    activated_by: str,
    activation_ref: str,
    use_scope: str,
    activation_key_id: str,
    activation_signature: str,
    supersedes: str | None = None,
) -> dict[str, Any]:
    events, states = read_registry(path)
    state = states.get(version_id)
    if state is None or state["status"] != "approved":
        raise ContentRegistryError("only an approved content version can be activated")
    question_id = state["metadata"]["question_id"]
    active_ids = [
        other_id for other_id, other in states.items()
        if other["status"] == "active" and other["metadata"]["question_id"] == question_id
    ]
    if len(active_ids) > 1:
        raise ContentRegistryError("more than one active content version exists for a question")
    if active_ids:
        old_id = active_ids[0]
        if supersedes != old_id:
            raise ContentRegistryError("activation must supersede the exact active version")
    elif supersedes is not None:
        raise ContentRegistryError("there is no active version to supersede")
    activation_details = {
        "activated_by": activated_by,
        "activation_ref": activation_ref,
        "use_scope": use_scope,
        "supersedes": supersedes,
        "activation_key_id": activation_key_id,
        "activation_signature": activation_signature,
    }
    return append_event(
        path,
        event_type="version_activated",
        version_id=version_id,
        details=activation_details,
    )


def block_content_version(
    path: Path, version_id: str, *, reason: str, changed_by: str,
    admin_key_id: str, admin_signature: str,
) -> dict[str, Any]:
    return append_event(
        path, event_type="version_blocked", version_id=version_id,
        details={
            "reason": reason, "changed_by": changed_by,
            "admin_key_id": admin_key_id, "admin_signature": admin_signature,
        },
    )


def withdraw_content_version(
    path: Path, version_id: str, *, reason: str, changed_by: str,
    admin_key_id: str, admin_signature: str,
) -> dict[str, Any]:
    return append_event(
        path, event_type="version_withdrawn", version_id=version_id,
        details={
            "reason": reason, "changed_by": changed_by,
            "admin_key_id": admin_key_id, "admin_signature": admin_signature,
        },
    )


def active_version_for_question(path: Path, question_id: str) -> dict[str, Any] | None:
    _events, states = read_registry(path)
    matches = [
        {"content_version_id": version_id, **state}
        for version_id, state in states.items()
        if state["metadata"]["question_id"] == question_id and state["status"] == "active"
    ]
    if len(matches) > 1:
        raise ContentRegistryError("more than one active content version exists for a question")
    return matches[0] if matches else None


def verify_version_files(repository_root: Path, metadata: dict[str, Any]) -> bool:
    """Recheck all source and authored files against their immutable hashes."""
    try:
        root = Path(repository_root).resolve()
        refs = [*metadata["source_documents"].values(), *metadata["content_files"].values()]
        for ref in refs:
            candidate = (root / _safe_relative_path(ref["path"])).resolve()
            candidate.relative_to(root)
            if not candidate.is_file() or _sha256_bytes(candidate.read_bytes()) != str(ref["sha256"]).lower():
                return False
    except (OSError, ValueError, TypeError, KeyError, AttributeError, ContentRegistryError):
        return False
    return True


def active_pool_version(
    repository_root: Path,
    *,
    question_id: str,
    skill_id: str,
    pool_filename: str,
    pool_sha256: str,
) -> dict[str, Any] | None:
    """Return a hash-bound active version only after independent review and approval."""
    root = Path(repository_root).resolve()
    path = registry_path(root)
    try:
        _events, states = read_registry(
            path,
            expected_head_sha256=TRUSTED_REGISTRY_HEAD_SHA256,
            require_checkpoint=True,
        )
    except ContentRegistryError:
        return None
    matches = [
        (version_id, state) for version_id, state in states.items()
        if state["metadata"]["question_id"] == question_id and state["status"] == "active"
    ]
    if len(matches) != 1:
        return None
    version_id, state = matches[0]
    current = {"content_version_id": version_id, **state}
    metadata = current["metadata"]
    if (
        current.get("approved_scope") not in _SCOPES
        or metadata.get("skill_id") != skill_id
        or metadata.get("exact_pool_file") != pool_filename
        or metadata.get("pool_sha256") != str(pool_sha256).lower()
        or not verify_version_files(root, metadata)
    ):
        return None
    verification_events = [event for event in current["events"] if event.get("event_type") == "version_verified"]
    if not verification_events:
        return None
    verification = verification_events[-1]["details"]
    try:
        evidence_path = (root / _safe_relative_path(verification["evidence_ref"])).resolve()
        evidence_path.relative_to(root)
        evidence_bytes = evidence_path.read_bytes() if evidence_path.is_file() else b""
        if not evidence_bytes or _sha256_bytes(evidence_bytes) != str(verification["evidence_sha256"]).lower():
            return None
        evidence = json.loads(evidence_bytes.decode("utf-8"))
        source_hashes = {key: ref["sha256"] for key, ref in metadata["source_documents"].items()}
        content_hashes = {key: ref["sha256"] for key, ref in metadata["content_files"].items()}
        if (
            not isinstance(evidence, dict)
            or set(evidence) != {
                "schema_version", "content_version_id", "question_id", "reviewer_id",
                "checks", "variant_ids", "source_hashes", "content_hashes",
            }
            or evidence.get("schema_version") != 1
            or evidence.get("content_version_id") != current["content_version_id"]
            or evidence.get("question_id") != question_id
            or evidence.get("reviewer_id") != verification.get("reviewer_id")
            or evidence.get("checks") != {"source": True, "mathematics": True, "marking": True, "variants": True}
            or evidence.get("variant_ids") != metadata["variant_ids"]
            or evidence.get("source_hashes") != source_hashes
            or evidence.get("content_hashes") != content_hashes
        ):
            return None
    except (OSError, ValueError, TypeError, KeyError, UnicodeError, ContentRegistryError):
        return None
    return {
        "content_version_id": current["content_version_id"],
        "question_id": question_id,
        "skill_id": skill_id,
        "pool_sha256": metadata["pool_sha256"],
        "marking_rule_version": metadata["marking_rule_version"],
        "use_scope": current["approved_scope"],
        "variant_ids": list(metadata["variant_ids"]),
    }
