from scripts.stage_ten_variant_selections import rank_diverse, stage, digest
import json
from pathlib import Path
import pytest


def _item(i, q):
    return {"variant_id": f"{q}_{i:02}", "variant_set_id": f"LINK_{i:02}",
            "parameters": {"value": i}, "step_scheme": [{}],
            "demonstration": "worked", "alternative_working": ["alternative"],
            "misconception_examples": [{"expected_misconception_id": "M_X", "working": ["a", "b"]}]}


def _audit(root, q, n=30, fails=False):
    file = q + "_pool.json"
    p = root / "data/processed/tutor/variant_pools" / file
    p.parent.mkdir(parents=True, exist_ok=True)
    p.write_text(json.dumps({"variants": [_item(i, q) for i in range(n)]}))
    return {"file": file, "sha256": digest(p.read_bytes()), "authorization": "candidate",
            "failures": [{"bad": True}] if fails else [],
            "counts": {k:n for k in ("variants_exact_identity", "variants_with_misconception_fixtures",
                       "demonstration_full_no_diagnosis", "alternative_full_no_diagnosis",
                       "correct_final_no_false_diagnosis")}}, p


def test_linked_selection_exactly_ten_and_no_source_mutation(tmp_path):
    a, ap = _audit(tmp_path, "Q1")
    b, bp = _audit(tmp_path, "Q2")
    audit = {"pools": {"Q1": a, "Q2": b}}
    out = stage(audit, tmp_path/"manifest.json", tmp_path/"staged", root=tmp_path)
    assert out["selections"]["Q1"]["linked_set_ids"] == out["selections"]["Q2"]["linked_set_ids"]
    for q, source, record in [("Q1", ap, a), ("Q2", bp, b)]:
        row = out["selections"][q]
        assert len(row["retained_variant_ids"]) == 10
        assert len(row["excluded_variant_ids"]) == 20
        assert digest(source.read_bytes()) == record["sha256"]
        assert digest((tmp_path/"staged"/record["file"]).read_bytes()) == row["candidate_sha256"]
    repeat = stage(audit, tmp_path/"repeat.json", tmp_path/"repeat", root=tmp_path)
    assert repeat == out


def test_failed_or_stale_evidence_never_selected(tmp_path):
    a, ap = _audit(tmp_path, "Q1", fails=True)
    assert "Q1" in stage({"pools": {"Q1": a}}, tmp_path/"m.json", tmp_path/"stage", root=tmp_path)["blocked"]
    ap.write_bytes(b"changed")
    with pytest.raises(ValueError, match="stale audit"):
        stage({"pools": {"Q1": a}}, tmp_path/"m.json", tmp_path/"stage", root=tmp_path)


def test_materialize_exact_selected_bytes_and_fail_closed(tmp_path):
    from scripts.stage_ten_variant_selections import materialize_manifest
    a, ap = _audit(tmp_path, "Q1")
    manifest = stage({"pools":{"Q1":a}},tmp_path/"m.json",tmp_path/"stage",root=tmp_path)
    assert materialize_manifest(manifest,tmp_path/"out",root=tmp_path)==1
    assert (tmp_path/"out"/a["file"]).read_bytes()==(tmp_path/"stage"/a["file"]).read_bytes()
    with pytest.raises(ValueError,match="operational"):
        materialize_manifest(manifest,ap.parent,root=tmp_path)
    manifest["selections"]["Q1"]["candidate_sha256"]="0"*64
    with pytest.raises(ValueError,match="candidate hash"):
        materialize_manifest(manifest,tmp_path/"bad",root=tmp_path)
    assert not (tmp_path/"bad").exists()
