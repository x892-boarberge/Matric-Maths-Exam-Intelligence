from __future__ import annotations

import json
import tempfile
from decimal import Decimal, ROUND_HALF_UP
from pathlib import Path

from src.tutor.diagnosis import diagnose
from src.tutor.learner_store import open_store
from src.tutor.question_loader import load_year_questions
from src.tutor.step_grader import grade_steps, load_steps
from src.tutor.whole_paper_quality_gate import ROOT, _run_cli_objective_smokes, _run_exact_variant_scenarios, _validate_variant_package
from src.tutor.variant_pool_identity import verified_pool_path
from src.tutor import whole_paper_quality_gate


def _lines_for_group(rows, group):
    return [row["forms"][0] for row in rows if row["method_group"] == group and row["forms"]]


def test_official_q7_prompts_memo_and_method_groups_are_reconciled():
    problems = {item.problem_id: item for item in load_year_questions(2024, paper="P1") if item.problem_id.startswith("2024_P1_Q7.")}
    playbook = json.loads((ROOT / "data/processed/tutor/playbooks/2024_P1_Q7.json").read_text(encoding="utf-8"))
    assert all(f"2024_P1_Q7.{sub}" in problems for sub in ("1", "2", "3.1", "3.2"))
    assert "quarterly" in problems["2024_P1_Q7.1"].prompt.lower()
    assert problems["2024_P1_Q7.1"].expected_answer == "A = R14 706.56"
    assert "straight-line method" in problems["2024_P1_Q7.2"].prompt.lower()
    assert problems["2024_P1_Q7.3.1"].expected_answer == "R38 058.80"
    assert problems["2024_P1_Q7.3.2"].expected_answer == "12 months earlier"
    q732_playbook = playbook["subquestions"]["7.3.2"]
    assert "Official method A" in q732_playbook["demonstration"]
    assert "Official method B" in q732_playbook["alternative_demonstration"]
    assert "Official method C" in q732_playbook["alternative_demonstration"]
    assert "20000(1.01125)^(-24)" in q732_playbook["alternative_demonstration"]
    assert "n≈47.80" in q732_playbook["alternative_demonstration"]
    assert (ROOT / "data/processed/diagrams/pages/2024_P1_p07.png").is_file()
    assert (ROOT / "data/raw/memos/2024_nov_p1_memo_maths.pdf").is_file()
    schemes = load_steps(ROOT / "data/processed/memo_step_marks/memo_step_marks_2024_P1.csv")
    q71 = schemes["2024_P1_Q7.1"]
    assert sum(row["marks"] for row in q71 if row["method_group"] == "A") == 3
    assert any("n=64" in form for row in q71 for form in row["forms"])
    assert not any("n=40" in form for row in q71 for form in row["forms"])
    assert {row["method_group"] for row in schemes["2024_P1_Q7.2"]} == {"A", "B"}
    assert all(sum(row["marks"] for row in schemes["2024_P1_Q7.2"] if row["method_group"] == group) == 2 for group in ("A", "B"))
    q732_groups = {row["method_group"] for row in schemes["2024_P1_Q7.3.2"]}
    assert q732_groups == {"A", "B", "C"}
    assert all(sum(row["marks"] for row in schemes["2024_P1_Q7.3.2"] if row["method_group"] == group) == 7 for group in q732_groups)
    combined = [line for group in sorted(q732_groups) for line in _lines_for_group(schemes["2024_P1_Q7.3.2"], group)]
    scored = grade_steps("2024_P1_Q7.3.2", combined)
    assert scored["total_marks"] == 7
    assert scored["awarded_marks"] == 7
    assert "C'" not in problems["2024_P1_Q7.3.2"].expected_answer  # Q7 is a loan question, not the Q4 reflection.


def test_original_q7_financial_calculations_recompute():
    quarterly_rate = Decimal("6.8") / Decimal(400)
    accumulated = Decimal("5000") * (Decimal(1) + quarterly_rate) ** 64
    assert accumulated.quantize(Decimal("0.01"), rounding=ROUND_HALF_UP) == Decimal("14706.56")
    assert (Decimal(1) - Decimal("0.5")) * 100 / 4 == Decimal("12.5")
    total_paid = Decimal("2300.98") * 60
    assert (total_paid - Decimal("100000")).quantize(Decimal("0.01")) == Decimal("38058.80")
    i = Decimal("13.5") / 1200
    balance = Decimal("2300.98") * (Decimal(1) - (Decimal(1) + i) ** -36) / i
    assert balance.quantize(Decimal("0.01"), rounding=ROUND_HALF_UP) == Decimal("67804.94")
    after_extra = balance - Decimal("20000")
    assert after_extra.quantize(Decimal("0.01"), rounding=ROUND_HALF_UP) == Decimal("47804.94")
    months = -(Decimal(1) - after_extra * i / Decimal("2300.98")).ln() / (Decimal(1) + i).ln()
    assert (Decimal(36) - months).quantize(Decimal("1"), rounding=ROUND_HALF_UP) == Decimal("12")
    lump_sum_present_value = Decimal("20000") / (Decimal(1) + i) ** 24
    annuity_present_value = Decimal("100000") - lump_sum_present_value
    ratio = Decimal(1) - annuity_present_value * i / Decimal("2300.98")
    total_term = -ratio.ln() / (Decimal(1) + i).ln()
    assert total_term.quantize(Decimal("0.01"), rounding=ROUND_HALF_UP) == Decimal("47.80")
    assert (Decimal(60) - total_term).quantize(Decimal("1"), rounding=ROUND_HALF_UP) == Decimal("12")


def test_q7_official_method_groups_score_independently_and_do_not_add():
    schemes = load_steps(ROOT / "data/processed/memo_step_marks/memo_step_marks_2024_P1.csv")
    expected = {"2024_P1_Q7.2": {"A", "B"}, "2024_P1_Q7.3.2": {"A", "B", "C"}}
    for qid, groups in expected.items():
        rows = schemes[qid]
        assert {row["method_group"] for row in rows} == groups
        scores = {}
        for group in groups:
            result = grade_steps(qid, _lines_for_group(rows, group))
            assert result["awarded_marks"] == result["total_marks"]
            scores[group] = result["total_marks"]
        assert len(set(scores.values())) == 1
        merged_lines = [line for group in sorted(groups) for line in _lines_for_group(rows, group)]
        merged = grade_steps(qid, merged_lines)
        assert merged["total_marks"] == max(scores.values())
        assert merged["awarded_marks"] == max(scores.values())


def test_q7_diagnoses_need_explicit_financial_working():
    correct_quarterly = [
        "i=6.8/400=0.017 per quarter",
        "n=16×4=64 quarters",
        "A=5000(1+0.017)^64",
    ]
    correct_diagnosis = diagnose(
        "finance.compound", "A=R14 706.56", "A=R14 706.56",
        prompt="6.8% p.a. compounded quarterly for 16 years",
        question_id="2024_P1_Q7.1", learner_lines=correct_quarterly,
    )
    assert correct_diagnosis.misconception_id is None
    cases = [
        ("2024_P1_Q7.2", "Straight-line depreciation over four years.", ["A=P(1-0.125)^4", "I used compound depreciation; i=12.5%"], "M_2024_P1_Q7_SIMPLE_VS_COMPOUND"),
        ("2024_P1_Q7.3.1", "Calculate total interest from R100000 repaid in 60 instalments.", ["Total repayments=2300.98*60=138058.80", "Interest=138058.80"], "M_2024_P1_Q7_INTEREST_INCLUDES_PRINCIPAL"),
        ("2024_P1_Q7.3.2", "An additional payment is made after two years.", ["balance_before=67804.94", "balance_after_extra=67804.94"], "M_2024_P1_Q7_LUMP_SUM_NOT_SUBTRACTED"),
    ]
    for qid, prompt, lines, expected in cases:
        result = diagnose("finance.loan.n", lines[-1], "different", prompt=prompt, question_id=qid, learner_lines=lines)
        assert result.misconception_id == expected
    controls = [
        ("2024_P1_Q7.2", "Straight-line depreciation over four years.", "12.5%", ["1/2=1-4i", "i=12.5%"]),
        ("2024_P1_Q7.3.1", "Calculate loan interest.", "R38 058.80", ["Total repayments=2300.98*60=138058.80", "Interest=138058.80-100000=38058.80"]),
        ("2024_P1_Q7.3.2", "An additional payment is made.", "12 months earlier", ["balance_before=67804.94", "balance_after_extra=47804.94"]),
    ]
    for qid, prompt, answer, lines in controls:
        result = diagnose("finance.loan.n", answer, answer, prompt=prompt, question_id=qid, learner_lines=lines)
        assert result.misconception_id is None


def test_existing_canonical_q7_2_and_loan_pools_keep_30_validated_variants():
    problems = {item.problem_id: item for item in load_year_questions(2024, paper="P1")}
    linked = []
    for sub in ("7.2", "7.3.1", "7.3.2"):
        payload = json.loads((ROOT / "data/processed/tutor/variant_pools" / f"2024_P1_Q{sub}_pool.json").read_text(encoding="utf-8"))
        assert len(payload["variants"]) == 30
        assert len({item["variant_question"] for item in payload["variants"]}) == 30
        linked.append({item["variant_set_id"] for item in payload["variants"]})
        for item in payload["variants"]:
            assert item["source_year"] == 2024 and item["source_paper"] == "P1" and item["source_question_id"] == "2024_P1_Q7"
            assert item["skill_id"] == problems[f"2024_P1_Q{sub}"].skill_id
            result = _validate_variant_package(item, year=2024, paper="P1", subquestion=sub, path_year=2024, path_paper="P1", problem=problems[f"2024_P1_Q{sub}"])
            assert result["identity_status"] == "YEAR_SCOPED_BY_FILENAME"
            assert result["mathematics"]["status"] == "VALIDATED", (sub, item["variant_id"], result["mathematics"])
            assert result["tutor_answer_comparator_status"] == "PASS"
            assert result["demonstration_status"] == "VALIDATED"
            assert result["marking_status"] == "VALIDATED"
    assert linked[0] == linked[1] == linked[2]


def test_q7_1_uses_the_ledger_bound_legacy_pool_and_validates_its_variants_in_temp():
    problem = next(item for item in load_year_questions(2024, paper="P1") if item.problem_id == "2024_P1_Q7.1")
    selected = verified_pool_path(ROOT / "data/processed/tutor/variant_pools", problem)
    assert selected is not None
    selected_path, variants = selected
    assert selected_path.name == "2024_7.1_pool.json"
    assert selected_path.name != "2024_P1_Q7.1_pool.json"  # The unbound new candidate is not selected by the tutor.
    assert len(variants) == 30
    for item in variants:
        params = item["parameters"]
        assert params["periods"] == params["years"] * 4
        independent = (
            Decimal(params["principal"])
            * (Decimal(1) + Decimal(params["annual_rate_percent"]) / Decimal(400)) ** params["periods"]
        ).quantize(Decimal("0.01"), rounding=ROUND_HALF_UP)
        assert independent == Decimal(params["expected_amount"])
        result = _validate_variant_package(
            item, year=2024, paper="P1", subquestion="7.1", path_year=2024,
            path_paper=None, problem=problem,
        )
        assert result["identity_status"] == "YEAR_SCOPED_BY_ITEM_METADATA"
        assert result["mathematics"]["status"] == "VALIDATED"
        assert result["demonstration_status"] == "VALIDATED"
        assert result["marking_status"] == "VALIDATED"
    with tempfile.TemporaryDirectory(prefix="methodmarker-s7-q7-1-legacy-") as temp_dir:
        temporary_pool = Path(temp_dir) / selected_path.name
        temporary_pool.write_bytes(selected_path.read_bytes())
        previous_pool_dir = whole_paper_quality_gate.POOL_DIR
        whole_paper_quality_gate.POOL_DIR = Path(temp_dir)
        store = None
        try:
            store = open_store(Path(temp_dir) / "synthetic-q7-1.sqlite")
            report = _run_exact_variant_scenarios(2024, "P1", store, only_subquestions={"7.1"})
            assert report["failure_count"] == 0, report["failures"][:4]
            assert report["scenario_count"] == 210
            # The pre-authorized pool has two documented error fixtures per variant
            # (wrong annual rate and wrong period count), each with a linked delivery.
            assert report["counts"]["variant_teaching_delivered_and_linked"] == 60
            assert report["counts"]["variant_teaching_probes_correct"] == 60
        finally:
            if store is not None:
                store.close()
            whole_paper_quality_gate.POOL_DIR = previous_pool_dir


def test_every_q7_variant_runs_five_response_types_teaching_probe_and_retry_evidence():
    with tempfile.TemporaryDirectory(prefix="methodmarker-s7-q7-") as temp_dir:
        store = open_store(Path(temp_dir) / "synthetic-q7.sqlite")
        try:
            report = _run_exact_variant_scenarios(2024, "P1", store, only_subquestions={"7.2", "7.3.1", "7.3.2"})
            assert report["failure_count"] == 0, report["failures"][:4]
            assert report["scenario_count"] == 540
            assert report["counts"]["variant_teaching_delivered_and_linked"] == 90
            assert report["counts"]["variant_teaching_probes_correct"] == 90
            for sub in ("7.2", "7.3.1", "7.3.2"):
                row = report["per_question"][f"2024_P1_Q{sub}"]
                assert row["correct_answer_math_VALIDATED"] == 30
                assert row["correct_answers_accepted"] == 30
                assert row["valid_alternatives_accepted"] == 30
                assert row["valid_alternative_full_marks"] == 30
                assert row["partial_method_below_full"] == 30
                assert row["supported_misconceptions_recognized"] == 30
                assert row["unsupported_work_not_misdiagnosed"] == 60
                assert row["variant_teaching_delivered_and_linked"] == 30
                assert row["variant_teaching_probes_correct"] == 30
            attempt_ids = [row[0] for row in store.conn.execute("SELECT attempt_id FROM attempt").fetchall()]
            assert len(attempt_ids) == 540
            assert all(store.get_attempt_provenance(attempt_id) == "synthetic" for attempt_id in attempt_ids)
        finally:
            store.close()


def test_actual_cli_teaches_probes_and_retries_2024_q7_including_q71():
    report = _run_cli_objective_smokes([2024], "P1")
    rows = {row["question_id"]: row for row in report["cases"] if row.get("question_id") in {"2024_P1_Q7.1", "2024_P1_Q7.2", "2024_P1_Q7.3.1", "2024_P1_Q7.3.2"}}
    assert set(rows) == {"2024_P1_Q7.1", "2024_P1_Q7.2", "2024_P1_Q7.3.1", "2024_P1_Q7.3.2"}
    assert all(row["status"] == "PASS" for row in rows.values())
    assert all(row["attempt_link_matches"] and row["version_hash_present"] and row["probe_correct"] for row in rows.values())
    assert all(row["retry_status"] == "PASS" and row["variant_attempt_provenance"] == ["synthetic"] for row in rows.values())

