from __future__ import annotations

import json
import hashlib
import tempfile
from decimal import Decimal, ROUND_HALF_UP, localcontext
from pathlib import Path

import pytest
from src.tutor.step_grader import grade_steps_inline
from scripts import gen_2025_p1_q7_pools as q7_generator
from scripts.gen_2025_p1_q7_pools import (
    _pool_authoring_note,
    _selected_active_variants,
    _update_q72_selection_manifest_hash,
    build_pools,
)


ROOT = Path(__file__).resolve().parents[1]
POOL_DIR = ROOT / "data/processed/tutor/variant_pools"


def _pool(name: str) -> list[dict]:
    data = json.loads((POOL_DIR / name).read_text(encoding="utf-8"))
    return data["variants"]


def _assert_route_gets_all_four_marks(item: dict, group: str) -> None:
    steps = [step for step in item["step_scheme"] if step["method_group"] == group]
    route = item["official_route_working"][group]
    assert len(steps) == 4
    assert sum(step["marks"] for step in steps) == 4
    result = grade_steps_inline(steps, route)
    assert result["total_marks"] == 4
    assert result["awarded_marks"] == 4, (item["variant_id"], group, result)


def test_q7_2_both_official_four_mark_annuity_routes_are_scoreable():
    pool_path = POOL_DIR / "2025_P1_Q7.2_pool.json"
    pool_doc = json.loads(pool_path.read_text(encoding="utf-8"))
    variants = pool_doc["variants"]
    manifest_path = POOL_DIR / "2025_P1_Q7.2_selection_manifest.json"
    manifest = json.loads(manifest_path.read_text(encoding="utf-8"))
    generated = build_pools()["7.2"]
    recovery_path = ROOT / manifest["recovery_file"]
    generated_active = _selected_active_variants("7.2", generated)
    assert len(variants) == manifest["active_count"] == 10
    assert len({item["variant_id"] for item in variants}) == 10
    assert [item["variant_id"] for item in variants] == manifest["selected_variant_ids"]
    assert [item["variant_id"] for item in generated_active] == manifest["selected_variant_ids"]
    assert len(generated) == manifest["previous_active_count"] == 30
    assert manifest["surplus_removed_from_active"] == 20
    assert pool_doc["source"]["pool_authoring_note"] == _pool_authoring_note("7.2", 10)
    assert hashlib.sha256(pool_path.read_bytes()).hexdigest().upper() == manifest["active_pool_sha256"]
    assert hashlib.sha256(recovery_path.read_bytes()).hexdigest().upper() == manifest["recovery_sha256"]
    assert manifest["recovery_sha256"] == manifest["original_pool_sha256"]
    assert {item["variant_id"] for item in variants}.issubset(
        {item["variant_id"] for item in generated}
    )
    generated_by_id = {item["variant_id"]: item for item in generated_active}

    for item in generated_active:
        routes = item["official_route_working"]
        assert set(routes) == {"A", "B"}
        assert item["demonstration"].splitlines() == routes["A"]
        assert item["alternative_working"] == routes["B"]
        assert "^24" in routes["A"][1] and "(1+i)" in routes["A"][2]
        assert "^25" in routes["B"][1]
        assert f"-{item['parameters']['deposit_amount']}" in routes["B"][2]
        _assert_route_gets_all_four_marks(item, "A")
        _assert_route_gets_all_four_marks(item, "B")

    for item in variants:
        assert item["official_route_working"] == generated_by_id[item["variant_id"]]["official_route_working"]
        routes = item["official_route_working"]
        assert set(routes) == {"A", "B"}
        assert item["demonstration"].splitlines() == routes["A"]
        assert item["alternative_working"] == routes["B"]
        assert "^24" in routes["A"][1] and "(1+i)" in routes["A"][2]
        assert "last deposit earns one more quarter" in item["demonstration"].lower()
        assert "^25" in routes["B"][1] and f"-{item['parameters']['deposit_amount']}" in routes["B"][2]
        _assert_route_gets_all_four_marks(item, "A")
        _assert_route_gets_all_four_marks(item, "B")

    with tempfile.TemporaryDirectory(prefix="methodmarker-q7-2-manifest-") as temp:
        temp_root = Path(temp)
        temp_pool = temp_root / "pool.json"
        temp_manifest = temp_root / "selection.json"
        temp_pool.write_text('{"regenerated":true}\n', encoding="utf-8")
        temp_manifest.write_text(json.dumps({"active_pool_sha256": "stale"}), encoding="utf-8")
        updated_manifest = _update_q72_selection_manifest_hash(temp_pool, temp_manifest)
        expected_hash = hashlib.sha256(temp_pool.read_bytes()).hexdigest().upper()
        assert updated_manifest["active_pool_sha256"] == expected_hash
        assert json.loads(temp_manifest.read_text(encoding="utf-8"))["active_pool_sha256"] == expected_hash


def test_q7_2_refresh_refuses_a_stale_active_pool_hash(tmp_path, monkeypatch):
    pool_dir = tmp_path / "variant_pools"
    pool_dir.mkdir()
    monkeypatch.setattr(q7_generator, "POOL_DIR", pool_dir)
    pool_path = pool_dir / "2025_P1_Q7.2_pool.json"
    original_pool = json.dumps({"pool_id": "2025_P1_Q7.2_S7", "variants": []}).encode("utf-8")
    pool_path.write_bytes(original_pool)
    manifest_path = pool_dir / "2025_P1_Q7.2_selection_manifest.json"
    manifest_path.write_text(json.dumps({"active_pool_sha256": "stale"}), encoding="utf-8")

    with pytest.raises(SystemExit, match="active pool hash differs"):
        q7_generator.main(["--refresh-generated", "--subquestion", "7.2"])

    assert pool_path.read_bytes() == original_pool


def test_q7_3_2_both_official_four_mark_loan_routes_are_scoreable_and_equivalent():
    variants = _pool("2025_P1_Q7.3.2_pool.json")
    assert len(variants) == 30
    assert len({item["variant_id"] for item in variants}) == 30

    for item in variants:
        routes = item["official_route_working"]
        assert set(routes) == {"A", "B"}
        assert item["demonstration"].splitlines() == routes["B"]
        assert item["alternative_working"] == routes["A"]
        assert "A=" in routes["A"][0]
        assert "F=" in routes["A"][1]
        assert "Balance=A-F" in routes["A"][2]
        assert "Final payment" in routes["A"][3]
        assert "remaining n-" in routes["B"][0]
        assert "P=" in routes["B"][1]
        assert "Balance=P" in routes["B"][2]
        assert "Final payment" in routes["B"][3]
        _assert_route_gets_all_four_marks(item, "A")
        _assert_route_gets_all_four_marks(item, "B")

        p = item["parameters"]
        with localcontext() as context:
            context.prec = 50
            i = Decimal(p["annual_rate_bps"]) / Decimal(10000) / Decimal(12)
            principal = Decimal(p["principal"])
            payment = Decimal(p["payment"])
            missed = int(p["missed_months"])
            prior = int(p["full_payments_before_final"])
            balance_after_missed = principal * (Decimal(1) + i) ** missed
            continuous_n = -(
                (Decimal(1) - balance_after_missed * i / payment).ln()
            ) / (Decimal(1) + i).ln()
            fractional_n = continuous_n - prior
            pv_balance = payment * (
                Decimal(1) - (Decimal(1) + i) ** (-fractional_n)
            ) / i
            balance_after_prior_payments = balance_after_missed * (Decimal(1) + i) ** prior - payment * (
                ((Decimal(1) + i) ** prior - Decimal(1)) / i
            )
            final_payment = balance_after_prior_payments * (Decimal(1) + i)

        assert abs(pv_balance - balance_after_prior_payments) < Decimal("0.000000001")
        assert final_payment.quantize(Decimal("0.01"), rounding=ROUND_HALF_UP) == (
            Decimal(p["final_payment_cents"]) / Decimal(100)
        )
        assert abs(
            continuous_n - Decimal(p["continuous_n_from_unrounded_balance"])
        ) < Decimal("0.0000001")


def test_q7_playbook_source_pages_and_pdf_hashes_are_pinned():
    playbook = json.loads(
        (ROOT / "data/processed/tutor/playbooks/2025_P1_Q7.json").read_text(encoding="utf-8")
    )
    source = playbook["source"]
    assert source["official_exam_printed_page"] == 8
    assert source["official_memo_printed_pages"] == {
        "7.1": 13,
        "7.2": 13,
        "7.3.1": 13,
        "7.3.2": 14,
    }
    assert source["official_exam_sha256"] == "48f257790ca4400cb9fab5bbaaf9955deeb1dff268f72da80e8e339cd8e95684"
    assert source["official_memo_sha256"] == "3ce14ca7f0866f4033906d5a569ff9e039859f020c69a5adfbc66d5b18110e39"


def test_q7_3_2_generator_and_pool_use_one_full_precision_balance():
    generated = build_pools()["7.3.2"]
    active = _pool("2025_P1_Q7.3.2_pool.json")
    assert len(generated) == len(active) == 30

    for generated_item, active_item in zip(generated, active):
        for item in (generated_item, active_item):
            parameters = item["parameters"]
            routes = item["official_route_working"]
            balance = parameters["balance_before_final_unrounded"]
            assert f"Balance=A-F=R{balance}" in routes["A"][2]
            assert f"Balance=P=R{balance}" in routes["B"][2]
            assert f"Final payment=R{balance}(1+" in routes["A"][3]
            assert routes["A"][3] == routes["B"][3]
            assert item["demonstration"].splitlines() == routes["B"]
            assert item["expected_answer"] == active_item["expected_answer"]

