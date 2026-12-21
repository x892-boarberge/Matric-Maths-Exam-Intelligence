"""Coverage/dispatch contract, not a claim that every detector is accurate."""
import ast
import csv
import hashlib
import json
from pathlib import Path

from src.tutor import diagnosis, teaching_objectives
from src.tutor.n08_loader import load_n08_library, select_intervention_from_library
from src.tutor.schemas import DiagnosisResult, ErrorType, ProvenanceKind

ROOT = Path(__file__).resolve().parents[1]
SPEC = ROOT / "data/processed/intervention/intervention_specification_v1.csv"
RECONCILIATION = ROOT / "reports/critical-remediation/misconception_registration_reconciliation.json"


def _select(mid, library):
    result = DiagnosisResult(ErrorType.PROCEDURAL, mid, .8, "REGISTRATION_TEST", "synthetic registration check")
    return select_intervention_from_library(result, library)


def test_every_reachable_misconception_has_unique_curated_registration():
    # No examination-year restriction: new reachable rule IDs must be registered.
    library = load_n08_library(SPEC)
    reachable = diagnosis.reachable_misconception_ids()
    assert library.load_status == "csv"
    assert not library.validation_errors
    assert set(library.by_misconception) == reachable
    with SPEC.open(encoding="utf-8-sig", newline="") as handle:
        rows = list(csv.DictReader(handle))
    active = [r for r in rows if r["status"].strip().lower() == "active"]
    assert len({r["misconception_id"] for r in active}) == len(active)
    assert len({r["intervention_id"] for r in active}) == len(active)
    for mid in sorted(reachable):
        selected, source = _select(mid, library)
        assert source == "csv", mid
        assert selected.provenance == ProvenanceKind.N08_BACKED, mid
        assert selected.n08_intervention_id == library.by_misconception[mid]["intervention_id"], mid
        assert selected.intervention_pattern != "IP_GENERIC_PROMPT", mid


def test_literal_diagnosis_outputs_are_declared_reachable():
    # Catch future direct DiagnosisResult(misconception_id="M_...") additions
    # omitted from the reachability inventory. Dynamic rules still require
    # explicit behavioural tests, not static string matching.
    source = Path(diagnosis.__file__).read_text(encoding="utf-8-sig")
    declared = diagnosis.reachable_misconception_ids()
    literal_outputs = {
        node.value.value
        for node in ast.walk(ast.parse(source))
        if isinstance(node, ast.keyword) and node.arg == "misconception_id"
        and isinstance(node.value, ast.Constant) and isinstance(node.value.value, str)
        and node.value.value.startswith("M_")
    }
    # Direct assignments are also emitted by question-context detectors.
    # This catches the previously missed M_FIN_AMOUNT_ROLE_SWAP pathway.
    assigned_outputs = {
        node.value.value
        for node in ast.walk(ast.parse(source))
        if isinstance(node, ast.Assign)
        and any(isinstance(target, ast.Name) and target.id == "mid" for target in node.targets)
        and isinstance(node.value, ast.Constant) and isinstance(node.value.value, str)
        and node.value.value.startswith("M_")
    }
    emitted = literal_outputs | assigned_outputs
    assert emitted <= declared, sorted(emitted - declared)


def test_original_179_rows_and_existing_objectives_are_unchanged():
    document = json.loads(RECONCILIATION.read_text(encoding="utf-8"))
    raw = SPEC.read_bytes().replace(b"\r\n", b"\n")
    original = b"".join(raw.splitlines(keepends=True)[:1+document["original_registry_rows"]])
    assert hashlib.sha256(original).hexdigest() == document["original_registry_sha256"]
    library = load_n08_library(SPEC)
    mappings = document["mappings"]
    assert len(mappings) == document["new_rows"] == len({row["misconception_id"] for row in mappings})
    for row in mappings:
        mid = row["misconception_id"]
        path = ROOT / row["objective_path"]
        raw_objective = path.read_bytes().replace(b"\r\n", b"\n")
        assert hashlib.sha256(raw_objective).hexdigest() == row["objective_sha256"], mid
        objective = json.loads(raw_objective)
        assert objective["trigger_misconception"] == mid
        assert objective["question_id"] == row["question_id"]
        assert objective["skill_id"] == row["skill_id"]
        assert objective["objective_id"] == row["objective_id"]
        assert objective["authoring_provenance"] == row["authoring_provenance"]
        assert objective.get("dbe_source") == row["source_reference"]
        lesson = objective["lesson"]
        assert lesson["concept"] and lesson["example"]["work"] and lesson["probe"]["expected"]
        assert teaching_objectives.find_for(mid, row["question_id"]) == objective
        selected, source = _select(mid, library)
        assert source == "csv" and selected.n08_intervention_id == row["intervention_id"]
        assert selected.intervention_pattern == row["pattern"]
        # An exact-question objective must not leak its numbers into arbitrary
        # unseen questions just because its ID was registered.
        assert teaching_objectives.find_for(mid, "2099_P2_Q99.9") is None, mid


def test_unknown_id_does_not_acquire_false_n08_provenance():
    library = load_n08_library(SPEC)
    selected, source = _select("M_NOT_A_VALIDATED_RULE_FOR_ANY_YEAR", library)
    assert source == "fallback"
    assert selected.provenance == ProvenanceKind.GENERIC_FALLBACK
    assert selected.n08_intervention_id is None
