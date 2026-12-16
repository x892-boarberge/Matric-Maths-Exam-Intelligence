"""Exact source identity rules for question-specific practice pools.

Pool filenames are a lookup aid only. Every variant must carry the exact
year, paper, subquestion, parent question identity, and skill before it can
be routed to a learner.
"""
from __future__ import annotations

import json
import hashlib
import re
from pathlib import Path
from typing import Any

from . import content_version_registry as _content_registry
from .content_version_registry import (
    ContentRegistryError,
    active_pool_version,
    read_registry,
    registry_path,
)


def _scope(problem_id: str) -> tuple[int, str, str, str] | None:
    match = re.fullmatch(r"(\d{4})_(P[12])_Q(.+)", str(problem_id or ""))
    if not match:
        return None
    year, paper, subquestion = match.groups()
    if not subquestion or not re.fullmatch(r"\d+(?:\.\d+)+", subquestion):
        return None
    return int(year), paper, subquestion, subquestion.split(".", 1)[0]


def exact_pool_filename(year: int, paper: str, subquestion: str) -> str:
    """Canonical filename includes year, paper, and full question path."""
    if paper not in {"P1", "P2"} or not re.fullmatch(r"\d+(?:\.\d+)+", str(subquestion)):
        raise ValueError("invalid paper or subquestion identity")
    return f"{int(year)}_{paper}_Q{subquestion}_pool.json"


def validate_pool_root(payload: Any, *, year: int, paper: str, subquestion: str) -> bool:
    """Validate optional pool-level provenance when it is present."""
    if not isinstance(payload, dict):
        return True
    source = payload.get("source")
    if source is None:
        return True
    if not isinstance(source, dict):
        return False
    parent_id = f"{year}_{paper}_Q{subquestion.split('.', 1)[0]}"
    exact_id = f"{year}_{paper}_Q{subquestion}"
    declared_year = source.get("year", source.get("source_year"))
    declared_paper = source.get("paper", source.get("source_paper"))
    declared_question = source.get("question_id", source.get("source_question_id"))
    declared_subquestion = source.get("subquestion", source.get("source_subquestion"))
    if declared_year is not None and str(declared_year) != str(year):
        return False
    if declared_paper is not None and declared_paper != paper:
        return False
    if declared_question is not None and declared_question not in {parent_id, exact_id}:
        return False
    if declared_subquestion is not None and str(declared_subquestion) != subquestion:
        return False
    return True


def validate_variant_identity(
    item: Any, *, year: int, paper: str, subquestion: str,
    skill_id: str | None = None,
) -> str | None:
    """Return a reason when an item does not prove its exact source scope."""
    if not isinstance(item, dict):
        return "variant_entry_not_object"
    parent_id = f"{year}_{paper}_Q{subquestion.split('.', 1)[0]}"
    exact_id = f"{year}_{paper}_Q{subquestion}"
    if str(item.get("source_year")) != str(year):
        return "source_year_missing_or_mismatched"
    if item.get("source_paper") != paper:
        return "source_paper_missing_or_mismatched"
    if str(item.get("source_subquestion") or "") != subquestion:
        return "source_subquestion_missing_or_mismatched"
    if item.get("source_question_id") not in {parent_id, exact_id}:
        return "source_question_id_missing_or_mismatched"
    if skill_id is not None and item.get("skill_id") != skill_id:
        return "skill_id_missing_or_mismatched"
    if not str(item.get("variant_question") or "").strip():
        return "variant_question_missing"
    if not str(item.get("expected_answer") or item.get("expected") or "").strip():
        return "variant_answer_missing"
    return None


def _load_formative_override(
    *,
    root: Path,
    pool_dir: Path,
    problem: Any,
    year: int,
    paper: str,
    subquestion: str,
    skill_id: str | None,
    historical_validation: dict[str, Any],
) -> tuple[Path, list[dict[str, Any]]] | None:
    """Load a reduced pool only under a hash-bound, recovery-backed manifest.

    This override is deliberately limited to formative practice. The prior
    30-item S7 completion record remains intact and is checked against the
    byte-identical recovery copy; reduced pools cannot establish mastery or
    independent-assessment readiness.
    """
    manifest_path = root / "reports" / "quality-gates" / "formative-variant-pool-overrides.json"
    if not manifest_path.is_file():
        return None
    try:
        manifest = json.loads(manifest_path.read_text(encoding="utf-8"))
        question_id = str(getattr(problem, "problem_id", "") or "")
        entry = (manifest.get("pools") or {}).get(question_id)
        if entry is None:
            return None
        if (
            entry.get("assessment_eligibility") != "FORMATIVE_ONLY"
            or entry.get("formal_mastery_eligible") is not False
            or entry.get("independent_math_review_status") != "PASS"
            or entry.get("marking_blueprint_review_status") != "PASS"
            or entry.get("exact_pool_file") != exact_pool_filename(year, paper, subquestion)
        ):
            return None

        active_path = pool_dir / entry["exact_pool_file"]
        raw_active = active_path.read_bytes()
        if hashlib.sha256(raw_active).hexdigest() != str(entry.get("pool_sha256", "")).lower():
            return None
        payload = json.loads(raw_active.decode("utf-8-sig"))
        if not validate_pool_root(payload, year=year, paper=paper, subquestion=subquestion):
            return None
        items = payload.get("variants", []) if isinstance(payload, dict) else payload
        expected_ids = entry.get("variant_ids")
        if (
            not isinstance(items, list)
            or len(items) != 10
            or not isinstance(expected_ids, list)
            or len(expected_ids) != 10
            or len(set(expected_ids)) != 10
        ):
            return None
        actual_ids = [str(item.get("variant_id") or "") for item in items if isinstance(item, dict)]
        if actual_ids != expected_ids:
            return None
        if any(
            validate_variant_identity(
                item,
                year=year,
                paper=paper,
                subquestion=subquestion,
                skill_id=skill_id,
            ) is not None
            for item in items
        ):
            return None

        recovery = entry.get("recovery") or {}
        recovery_root = (root / "reports" / "quality-gates" / "variant-pool-recovery").resolve()
        recovery_path = (root / str(recovery.get("path") or "")).resolve()
        recovery_path.relative_to(recovery_root)
        raw_recovery = recovery_path.read_bytes()
        recovery_digest = hashlib.sha256(raw_recovery).hexdigest()
        if recovery_digest != str(recovery.get("sha256", "")).lower():
            return None
        if recovery_digest != str(historical_validation.get("pool_sha256", "")).lower():
            return None
        recovered = json.loads(raw_recovery.decode("utf-8-sig"))
        recovered_items = recovered.get("variants", []) if isinstance(recovered, dict) else recovered
        recovered_ids = [
            str(item.get("variant_id") or "")
            for item in recovered_items
            if isinstance(item, dict)
        ]
        retired_ids = recovery.get("retired_variant_ids")
        if (
            len(recovered_items) != int(recovery.get("variant_count") or -1)
            or len(recovered_items) != int(historical_validation.get("verified_count") or -1)
            or not isinstance(retired_ids, list)
            or set(retired_ids) != set(recovered_ids) - set(actual_ids)
            or set(actual_ids) & set(retired_ids)
        ):
            return None

        qa_path = (root / str(entry.get("independent_review_report") or "")).resolve()
        qa_path.relative_to(recovery_root)
        if not qa_path.is_file():
            return None
        source_documents = entry.get("source_documents") or {}
        for label in ("exam", "memo"):
            document = source_documents.get(label) or {}
            source_path = (root / str(document.get("path") or "")).resolve()
            source_path.relative_to(root.resolve())
            if (
                not source_path.is_file()
                or hashlib.sha256(source_path.read_bytes()).hexdigest()
                != str(document.get("sha256", "")).lower()
            ):
                return None
    except (OSError, ValueError, TypeError, KeyError, AttributeError, UnicodeError):
        return None
    return active_path, items


def _verified_pool_path_from_legacy_record(pool_dir: Path, problem: Any, subquestion_id: str | None = None) -> tuple[Path, list[dict[str, Any]]] | None:
    """Return a pool only when identity and independent validation evidence match.

    The completion ledger binds one exact-year filename and SHA-256 to a
    completed mathematical and tutoring validation. A year-prefixed legacy
    filename is eligible only when that exact file is explicitly recorded and
    hashed in the ledger. Unscoped generic files, embedded playbook examples,
    missing validation records, and changed bytes fail closed.
    """
    problem_id = str(getattr(problem, "problem_id", "") or "")
    scope = _scope(problem_id)
    if scope is None:
        return None
    year, paper, subquestion, _parent = scope
    if subquestion_id is not None and str(subquestion_id) != subquestion:
        return None
    skill_id = getattr(problem, "skill_id", None)
    pool_dir = Path(pool_dir)
    question_id = str(getattr(problem, "problem_id", "") or "")
    try:
        resolved_pool_dir = pool_dir.resolve()
        ledger_path = next(
            (
                ancestor / "reports" / "quality-gates" / "p1-completion-ledger.json"
                for ancestor in (resolved_pool_dir, *resolved_pool_dir.parents)
                if (ancestor / "reports" / "quality-gates" / "p1-completion-ledger.json").is_file()
            ),
            None,
        )
        if ledger_path is None:
            return None
        ledger = json.loads(ledger_path.read_text(encoding="utf-8"))
        validation = (ledger.get("subquestions", {}).get(question_id, {}).get("variants") or {})
    except (OSError, ValueError, TypeError, AttributeError):
        return None
    root = ledger_path.parents[2]
    formative_override = _load_formative_override(
        root=root,
        pool_dir=pool_dir,
        problem=problem,
        year=year,
        paper=paper,
        subquestion=subquestion,
        skill_id=skill_id,
        historical_validation=validation,
    )
    override_manifest = root / "reports" / "quality-gates" / "formative-variant-pool-overrides.json"
    if override_manifest.is_file():
        try:
            override_document = json.loads(override_manifest.read_text(encoding="utf-8"))
            if question_id in (override_document.get("pools") or {}):
                return formative_override
        except (OSError, ValueError, TypeError, AttributeError):
            return None
    if formative_override is not None:
        return formative_override

    # Select only the file named by the validation record. A canonical filename
    # or a year-prefixed legacy filename may be allowed; an unscoped generic
    # pool is never selected for an examination question.
    allowed_names = {
        exact_pool_filename(year, paper, subquestion),
        f"{year}_{subquestion}_pool.json",
    }
    recorded_name = str(validation.get("exact_pool_file") or "")
    if recorded_name not in allowed_names:
        return None
    selected = pool_dir / recorded_name
    if not selected.is_file():
        return None
    try:
        raw_payload = selected.read_bytes()
        payload = json.loads(raw_payload.decode("utf-8-sig"))
    except (OSError, ValueError, UnicodeError):
        return None
    if not validate_pool_root(payload, year=year, paper=paper, subquestion=subquestion):
        return None
    items = payload.get("variants", []) if isinstance(payload, dict) else payload
    if not isinstance(items, list) or not items:
        return None
    if any(
        validate_variant_identity(
            item, year=year, paper=paper, subquestion=subquestion,
            skill_id=skill_id,
        ) is not None
        for item in items
    ):
        return None
    try:
        expected_count = len(items)
        digest = hashlib.sha256(raw_payload).hexdigest()
        authorized = bool(
            validation.get("exact_pool_file") == selected.name
            and validation.get("pool_sha256") == digest
            and validation.get("mathematics_validation_status") == "PASS"
            and validation.get("mathematical_and_behavioral_validation") == "PASS"
            and validation.get("teaching_delivery_and_follow_up_per_variant") == "PASS"
            and int(validation.get("mathematically_validated_count") or -1) == expected_count
            and int(validation.get("tutoring_verified_count") or -1) == expected_count
            and int(validation.get("verified_count") or -1) == expected_count
        )
    except (OSError, ValueError, TypeError, AttributeError, IndexError):
        return None
    if not authorized:
        return None
    return selected, items


def _repository_root_for_pool(pool_dir: Path) -> Path | None:
    resolved = Path(pool_dir).resolve()
    for ancestor in (resolved, *resolved.parents):
        ledger = ancestor / "reports" / "quality-gates" / "p1-completion-ledger.json"
        registry = ancestor / "data" / "processed" / "tutor" / "content-version-events.jsonl"
        canonical_pool_dir = ancestor / "data" / "processed" / "tutor" / "variant_pools"
        try:
            if ledger.is_file() or registry.is_file() or canonical_pool_dir.resolve() == resolved:
                return ancestor
        except OSError:
            continue
    return None


def _load_approved_version_pool(
    pool_dir: Path,
    problem: Any,
    *,
    year: int,
    paper: str,
    subquestion: str,
    skill_id: str | None,
) -> tuple[Path, list[dict[str, Any]]] | None:
    """Load a new version only through an independently reviewed approval log."""
    root = _repository_root_for_pool(pool_dir)
    if root is None or not isinstance(skill_id, str) or not skill_id:
        return None
    filename = exact_pool_filename(year, paper, subquestion)
    selected = Path(pool_dir) / filename
    if not selected.is_file():
        return None
    try:
        raw_payload = selected.read_bytes()
        digest = hashlib.sha256(raw_payload).hexdigest()
        version = active_pool_version(
            root,
            question_id=str(getattr(problem, "problem_id", "") or ""),
            skill_id=skill_id,
            pool_filename=filename,
            pool_sha256=digest,
        )
        if version is None:
            return None
        payload = json.loads(raw_payload.decode("utf-8-sig"))
    except (OSError, ValueError, TypeError, UnicodeError):
        return None
    if not validate_pool_root(payload, year=year, paper=paper, subquestion=subquestion):
        return None
    items = payload.get("variants", []) if isinstance(payload, dict) else payload
    if not isinstance(items, list) or len(items) != 10:
        return None
    actual_ids = [str(item.get("variant_id") or "") for item in items if isinstance(item, dict)]
    if (
        len(actual_ids) != 10
        or any(not item for item in actual_ids)
        or len(set(actual_ids)) != 10
        or actual_ids != version.get("variant_ids")
    ):
        return None
    if any(
        validate_variant_identity(
            item, year=year, paper=paper, subquestion=subquestion,
            skill_id=skill_id,
        ) is not None
        for item in items
    ):
        return None
    scoped_items = []
    for item in items:
        scoped = dict(item)
        scoped["_content_version"] = {
            "content_version_id": version["content_version_id"],
            "pool_sha256": version["pool_sha256"],
            "marking_rule_version": version["marking_rule_version"],
            "use_scope": version["use_scope"],
        }
        scoped_items.append(scoped)
    return selected, scoped_items


def verified_pool_path(pool_dir: Path, problem: Any, subquestion_id: str | None = None) -> tuple[Path, list[dict[str, Any]]] | None:
    """Resolve registry-managed questions first, then immutable legacy approvals.

    Once a question appears in the version registry, that registry is
    authoritative: draft, blocked, withdrawn, superseded, corrupt, untrusted,
    or checkpoint-mismatched states never fall back to a historical pool or a
    formative override. Legacy approvals remain available only for questions
    not managed by the registry.
    """
    scope = _scope(str(getattr(problem, "problem_id", "") or ""))
    if scope is None:
        return None
    year, paper, subquestion, _parent = scope
    if subquestion_id is not None and str(subquestion_id) != subquestion:
        return None
    problem_id = str(getattr(problem, "problem_id", "") or "")
    resolved_pool_dir = Path(pool_dir).resolve()
    try:
        repository_root = resolved_pool_dir.parents[3]
        events_path = registry_path(repository_root)
        trusted_head = _content_registry.TRUSTED_REGISTRY_HEAD_SHA256
        if trusted_head is not None:
            events, states = read_registry(
                events_path,
                expected_head_sha256=trusted_head,
                require_checkpoint=True,
            )
        else:
            events, states = read_registry(events_path)
    except (IndexError, OSError, ContentRegistryError):
        return None
    registry_managed = any(
        state["metadata"].get("question_id") == problem_id
        for state in states.values()
    )
    if registry_managed:
        return _load_approved_version_pool(
            resolved_pool_dir,
            problem,
            year=year,
            paper=paper,
            subquestion=subquestion,
            skill_id=getattr(problem, "skill_id", None),
        )

    legacy = _verified_pool_path_from_legacy_record(pool_dir, problem, subquestion_id)
    if legacy is not None:
        return legacy
    return _load_approved_version_pool(
        resolved_pool_dir,
        problem,
        year=year,
        paper=paper,
        subquestion=subquestion,
        skill_id=getattr(problem, "skill_id", None),
    )


def load_verified_pool(pool_dir: Path, problem: Any, subquestion_id: str | None = None) -> list[dict[str, Any]]:
    resolved = verified_pool_path(pool_dir, problem, subquestion_id)
    return resolved[1] if resolved else []
