from __future__ import annotations

import copy
import json
import re
from pathlib import Path

from src.tutor.whole_paper_quality_gate import (
    POOL_DIR,
    _variant_identity,
    _solve_simultaneous_variant,
    _best_incomplete_response,
    _validate_variant_package,
    _validate_playbook_variants,
    _verify_variant_math,
    _perturbed_answer,
    build_paper_inventory,
    run_whole_paper_campaign,
)
from src.tutor.learner_store import open_store
from src.tutor import whole_paper_quality_gate as whole_gate
from src.tutor.math_grader import grade as grade_answer
from scripts.run_whole_paper_quality_gate import build_parser


def _pool_item(filename: str, index: int = 0) -> dict:
    payload = json.loads((POOL_DIR / filename).read_text(encoding="utf-8-sig"))
    rows = payload.get("variants", []) if isinstance(payload, dict) else payload
    return rows[index]


def test_inventory_uses_year_specific_loaded_questions_and_content_statuses():
    inventory_2024 = build_paper_inventory(2024, "P1")
    inventory_2025 = build_paper_inventory(2025, "P1")

    assert inventory_2024["subquestion_count_loaded"] == 49
    assert inventory_2025["subquestion_count_loaded"] == 49
    assert inventory_2024["top_level_questions_loaded"] == list(range(1, 13))
    assert inventory_2025["top_level_questions_loaded"] == list(range(1, 12))
    assert all(row["mark_scheme_file"] == "memo_step_marks_2024_P1.csv" for row in inventory_2024["subquestions"])
    assert all(row["mark_scheme_file"] == "memo_step_marks_2025_P1.csv" for row in inventory_2025["subquestions"])
    for inventory, prefixes in (
        (inventory_2024, ("2024_P1_Q1.", "2024_P1_Q2.")),
        (inventory_2025, ("2025_P1_Q1.", "2025_P1_Q2.")),
    ):
        for row in inventory["subquestions"]:
            if row["question_id"].startswith(prefixes):
                assert row["diagram"]["declared_status"] == "not_required"
    assert inventory_2024["missing_playbooks"] == []
    assert "2025_P1_Q8.2.1" not in inventory_2025["missing_playbooks"]
    assert "2024_P1_Q4.3" not in {
        row["question_id"] for row in inventory_2024["subquestions"]
        if "year_specific_marking_scheme_missing" in row["content_blockers"]
    }
    assert inventory_2024["legacy_extracted_text_bytes"] == 0
    assert inventory_2025["legacy_extracted_text_bytes"] == 0


def test_year_scoped_variant_math_is_checked_against_independent_parameters():
    item = _pool_item("2024_2.1.2_pool.json")
    result = _verify_variant_math(item, "2.1.2")
    assert result["status"] == "VALIDATED"
    assert result["computed"] == int(item["expected_answer"])

    wrong = copy.deepcopy(item)
    wrong["expected"] = "13311"
    wrong["expected_answer"] = "13311"
    assert _verify_variant_math(wrong, "2.1.2")["status"] == "INVALID"


def test_generic_variant_pool_identity_is_not_attributed_to_an_exam_year():
    item = _pool_item("2.1.1_pool.json")
    identity, reason = _variant_identity(item, 2025, "P1", "2.1.1", None)
    assert identity == "YEAR_IDENTITY_UNVERIFIED"
    assert reason == "generic_pool_has_no_year_provenance"


def test_legacy_year_filename_without_item_identity_is_not_paper_attributed():
    item = _pool_item("2024_1.1.1_pool.json")
    inventory = build_paper_inventory(2024, "P1")
    question_id = "2024_P1_Q1.1.1"
    problem = next(p for p in __import__("src.tutor.question_loader", fromlist=["load_year_questions"]).load_year_questions(2024, paper="P1") if p.problem_id == question_id)
    unprovenanced = _validate_variant_package(
        item, year=2024, paper="P1", subquestion="1.1.1",
        path_year=2024, problem=problem,
    )
    assert unprovenanced["identity_status"] == "YEAR_IDENTITY_UNVERIFIED"
    assert unprovenanced["identity_reason"] == "legacy_year_filename_lacks_full_item_provenance"

    item = {
        **item,
        "source_year": 2024,
        "source_paper": "P1",
        "source_question_id": "2024_P1_Q1",
        "source_subquestion": "1.1.1",
        "skill_id": problem.skill_id,
        "expected_answer": item.get("expected_answer") or item.get("expected") or "x=0 or x=3",
    }
    result = _validate_variant_package(
        item, year=2024, paper="P1", subquestion="1.1.1",
        path_year=2024, problem=problem,
    )
    assert result["identity_status"] == "YEAR_SCOPED_BY_ITEM_METADATA"
    assert result["mathematics"]["status"] == "VALIDATED"
    assert result["marking_status"] == "NOT_VERIFIED"
    assert result["demonstration_status"] == "NOT_VERIFIED"
    assert inventory["subquestion_count_loaded"] == 49


def test_unprovenanced_legacy_pool_is_not_reported_as_a_tutor_behavior_failure(tmp_path, monkeypatch):
    legacy_pool = _pool_item("2024_1.1.1_pool.json")
    pool_dir = tmp_path / "pools"
    pool_dir.mkdir()
    (pool_dir / "2024_1.1.1_pool.json").write_text(
        json.dumps([legacy_pool]), encoding="utf-8"
    )
    monkeypatch.setattr(whole_gate, "POOL_DIR", pool_dir)
    store = open_store(tmp_path / "synthetic.sqlite")
    try:
        result = whole_gate._run_exact_variant_scenarios(2024, "P1", store)
        assert result["scenario_count"] == 0
        assert result["failure_count"] == 0
        assert result["counts"]["variant_identity_unverified"] == 1
        assert store.conn.execute("SELECT COUNT(*) FROM attempt").fetchone()[0] == 0
    finally:
        store.close()


def test_2024_q2_legacy_pools_preserve_official_alternative_methods():
    from src.tutor.step_grader import grade_steps_inline
    from src.tutor.variants_2024_p1_q2 import generate_pools
    from src.tutor.diagnosis import diagnose

    generated = generate_pools(count=30)
    for subquestion, items in generated.items():
        assert len(items) == 30
        for item in items:
            alternative = item.get("alternative_working") or []
            assert len(alternative) >= 2, (subquestion, item["variant_id"])
            answer = item.get("expected_answer") or item.get("expected")
            assert grade_answer("\n".join(alternative), answer).kind.value == "match", item["variant_id"]
            marked = grade_steps_inline(item["step_scheme"], alternative)
            assert marked["awarded_marks"] == marked["total_marks"] > 0, item["variant_id"]
            if subquestion in {"2.1.2", "2.2.2"}:
                diagnosis = diagnose(
                    item["skill_id"], "\n".join(alternative), answer,
                    prompt=item["variant_question"],
                    question_id=f"{item['source_year']}_P1_Q{subquestion}",
                    learner_lines=alternative,
                )
                assert diagnosis.misconception_id is None, item["variant_id"]

    for filename in (
        "2024_2.1.1_pool.json", "2024_2.1.2_pool.json",
        "2024_2.2.1_pool.json", "2024_2.2.2_pool.json",
    ):
        payload = json.loads((POOL_DIR / filename).read_text(encoding="utf-8-sig"))
        assert len(payload) == 30
        for item in payload:
            alternative = item.get("alternative_working") or []
            assert len(alternative) >= 2, item["variant_id"]
            answer = item.get("expected_answer") or item.get("expected")
            assert grade_answer("\n".join(alternative), answer).kind.value == "match", item["variant_id"]
            marked = grade_steps_inline(item["step_scheme"], alternative)
            assert marked["awarded_marks"] == marked["total_marks"] > 0, item["variant_id"]
            if item["source_subquestion"] in {"2.1.2", "2.2.2"}:
                diagnosis = diagnose(
                    item["skill_id"], "\n".join(alternative), answer,
                    prompt=item["variant_question"],
                    question_id=f"{item['source_year']}_P1_Q{item['source_subquestion']}",
                    learner_lines=alternative,
                )
                assert diagnosis.misconception_id is None, item["variant_id"]


def test_2024_q2_embedded_examples_are_independently_checked():
    result = _validate_playbook_variants([2024], "P1")
    q2 = {
        row["question_id"]: row
        for row in result["examples"]
        if row["question_id"].startswith("2024_P1_Q2.")
    }
    assert set(q2) == {
        "2024_P1_Q2.1.1", "2024_P1_Q2.1.2",
        "2024_P1_Q2.2.1", "2024_P1_Q2.2.2",
    }
    assert all(row["mathematics"]["status"] == "VALIDATED" for row in q2.values())
    assert all(row["marking_status"] == "NOT_VERIFIED" for row in q2.values())


def test_independent_math_and_tutor_answer_comparator_agree_on_compact_interval():
    import json
    from src.tutor.question_loader import load_year_questions

    payload = json.loads((whole_gate.PLAYBOOK_DIR / "2024_P1_Q1.json").read_text(encoding="utf-8-sig"))
    item = payload["subquestions"]["1.1.3"]
    problem = next(p for p in load_year_questions(2024, paper="P1") if p.problem_id == "2024_P1_Q1.1.3")
    result = _validate_variant_package(
        item, year=2024, paper="P1", subquestion="1.1.3", path_year=2024, problem=problem,
    )
    assert result["mathematics"]["status"] == "VALIDATED"
    assert result["tutor_answer_comparator_status"] == "PASS"
    assert result["tutor_answer_comparator_agrees"] is True


def test_simultaneous_variant_validation_accepts_decimal_coordinate_solution():
    result = _solve_simultaneous_variant(
        "Solve for x and y simultaneously: 2x + y = 3 and y^2 + xy = 2",
        "x = 1, y = 1 or x = 3.5, y = -4",
    )
    assert result["status"] == "VALIDATED"
    assert result["computed"] == [(1.0, 1.0), (3.5, -4.0)]


def test_cli_rejects_generic_pool_without_exact_year_provenance(tmp_path, monkeypatch):
    from scripts import cli_tutor
    from src.tutor.question_loader import load_year_questions

    problem = next(
        item for item in load_year_questions(2025, paper="P1")
        if item.problem_id == "2025_P1_Q2.1.1"
    )
    pool_dir = tmp_path / "data" / "processed" / "tutor" / "variant_pools"
    pool_dir.mkdir(parents=True)
    generic = [{"variant_question": "unattributed", "expected": "1"}]
    (pool_dir / "2.1.1_pool.json").write_text(json.dumps(generic), encoding="utf-8")
    monkeypatch.setattr(cli_tutor, "ROOT", tmp_path)

    assert cli_tutor._load_variant_pool_for_problem(problem) == []

    provenanced = [{
        "source_year": 2025,
        "source_paper": "P1",
        "source_subquestion": "2.1.1",
        "source_question_id": "2025_P1_Q2",
        "skill_id": problem.skill_id,
        "variant_question": "year-scoped",
        "expected": "1",
    }]
    (pool_dir / "2.1.1_pool.json").write_text(json.dumps(provenanced), encoding="utf-8")
    # Exact item metadata alone is not validation evidence, and an unscoped
    # generic filename cannot be authorized for this examination question.
    assert cli_tutor._load_variant_pool_for_problem(problem) == []

    wrong_year = [{**provenanced[0], "source_year": 2024}]
    (pool_dir / "2025_2.1.1_pool.json").write_text(json.dumps(wrong_year), encoding="utf-8")
    assert cli_tutor._load_variant_pool_for_problem(problem) == []


def test_runner_never_counts_answer_echo_as_full_paper_pass():
    report = run_whole_paper_campaign(
        [2024], paper="P1", seed=20251102,
        include_variants=False, include_teaching=False, scenario_target=1000,
    )
    year = report["years"]["2024"]
    assert report["selected_years"] == [2024]
    assert year["scenario_smokes"]["scenario_count"] == 98
    assert year["scenario_smokes"]["independent_math_validation"] is False
    assert year["scenario_smokes"]["temporary_store_audit"]["all_synthetic"] is True
    assert year["full_scenario_count"] == 0
    assert year["target_scenario_count_met"] is False
    assert "whole_paper_full_scenario_target_not_met" in year["campaign_blockers"]
    assert all(row["status"] != "PASS" for row in year["per_subquestion_status"])


def test_runner_options_support_single_and_multiple_years():
    parser = build_parser()
    single = parser.parse_args(["--year", "2025", "--paper", "P1", "--seed", "17"])
    both = parser.parse_args(["--years", "2024,2025", "--include-variants", "--include-teaching"])
    assert single.year == 2025
    assert single.seed == 17
    assert both.years == "2024,2025"
    assert both.include_variants is True
    assert both.include_teaching is True


def test_cli_teaching_smoke_runs_in_temp_store_and_checks_delivery_retry_and_probe():
    from src.tutor.whole_paper_quality_gate import _run_cli_objective_smokes

    result = _run_cli_objective_smokes([2024], "P1")
    assert result["top_level_main_executed"] is False
    assert result["production_database_opened"] is False
    assert result["cases"]
    assert result["passed"] + result["failed"] + result["content_blocked"] == len(result["cases"])
    assert result["failed"] == 0
    assert result["content_blocked"] == 0
    assert result["passed"] == len(result["cases"])
    assert all(row["retry_attempt_count"] >= 2 for row in result["cases"] if row["status"] == "PASS")
    assert all(row["probe_correct"] for row in result["cases"] if row["status"] == "PASS")
    assert all(row["exact_year_variant_available"] for row in result["cases"] if row["status"] == "PASS")
    assert all(row["variant_attempt_provenance"] == ["synthetic"] for row in result["cases"] if row["status"] == "PASS")


def test_variant_responses_use_actual_grader_diagnosis_and_synthetic_store(tmp_path, monkeypatch):
    item = _pool_item("2024_2.1.1_pool.json")
    item["variant_id"] = "test-variant-001"
    pool_dir = tmp_path / "pools"
    pool_dir.mkdir()
    (pool_dir / "2024_2.1.1_pool.json").write_text(
        json.dumps({"variants": [item]}), encoding="utf-8"
    )
    monkeypatch.setattr(whole_gate, "POOL_DIR", pool_dir)
    store = open_store(tmp_path / "synthetic-learners.sqlite")
    try:
        result = whole_gate._run_exact_variant_scenarios(2024, "P1", store)
        assert result["scenario_count"] >= 3
        assert result["counts"]["correct_answers_accepted"] == 1
        assert result["counts"]["synthetic_attempts_recorded"] == result["scenario_count"]
        assert result["teaching_is_synthetic_not_effectiveness_evidence"] is True
        provenance = [
            store.get_attempt_provenance(row[0])
            for row in store.conn.execute("SELECT attempt_id FROM attempt").fetchall()
        ]
        assert provenance and set(provenance) == {"synthetic"}
    finally:
        store.close()


def test_partial_variant_fixture_is_incomplete_under_the_actual_step_grader():
    item = _pool_item("2024_2.1.2_pool.json")
    lines, result = _best_incomplete_response(item["step_scheme"])
    assert lines
    assert result is not None
    assert result["awarded_marks"] < result["total_marks"]


def test_s4_answer_matcher_holdouts_accept_equivalence_and_reject_wrong_math():
    assert grade_answer("x<-4orx>3", "x < -4 or x > 3").kind.value == "match"
    assert grade_answer("x<-4orx>4", "x < -4 or x > 3").kind.value != "match"
    assert grade_answer(
        "x=7, y=-4 or x=-4, y=7", "(7, -4) or (-4, 7)"
    ).kind.value == "match"
    assert grade_answer(
        "(7, -4) or (-4, 8)", "(7, -4) or (-4, 7)"
    ).kind.value != "match"
    assert grade_answer("n^2+n is even", "n(n+1) is even").kind.value == "match"
    assert grade_answer("n(n+2) is even", "n(n+1) is even").kind.value != "match"
    assert grade_answer("n(n+1) is odd", "n(n+1) is even").kind.value != "match"


def test_exact_rational_answers_and_wrong_final_controls_do_not_use_float_aliases():
    assert grade_answer("x=1/17", "x=1/16").kind.value != "match"
    assert grade_answer("0.0625", "1/16").kind.value == "match"
    expected = "ways=25852016738884976640000"
    wrong = _perturbed_answer(expected)
    assert wrong == "ways=25852016738884976640001"
    assert grade_answer(wrong, expected).kind.value != "match"
    assert grade_answer("I don't know yet", "y=0").kind.value != "match"


def test_s4_diagnosis_requires_work_for_inferred_causes_but_keeps_observed_errors():
    from src.tutor.diagnosis import diagnose

    wrong_final = diagnose(
        "algebra.quadratic.solve", "x=0 or x=-6", "x=0 or x=-7",
        question_id="2024_P1_Q1.1.1", learner_lines=["x=0 or x=-6"],
    )
    assert wrong_final.error_type.value == "unknown"
    assert wrong_final.misconception_id is None
    assert wrong_final.rule_id == "D_INSUFFICIENT_WORKING"

    ambiguous = diagnose(
        "algebra.proof.integer", "I don't know yet", "n(n+1) is even",
        prompt="Prove that n^2+n is even", question_id="2024_P1_Q1.3",
        learner_lines=["I don't know yet"],
    )
    assert ambiguous.error_type.value == "unknown"
    assert ambiguous.misconception_id is None

    unsupported_copied_prompt = diagnose(
        "algebra.quadratic.solve", "x(x+7)=0\nx=0 or x=-6", "x=0 or x=-7",
        prompt="Solve for x: x(x+7)=0", question_id="2024_P1_Q1.1.1",
        learner_lines=["x(x+7)=0", "x=0 or x=-6"],
    )
    assert unsupported_copied_prompt.error_type.value == "unknown"
    assert unsupported_copied_prompt.misconception_id is None

    supported = diagnose(
        "algebra.quadratic.solve", "x+7=0\nx=7\nx=0 or x=7", "x=0 or x=-7",
        prompt="Solve for x: x(x+7)=0", question_id="2024_P1_Q1.1.1",
        learner_lines=["x+7=0", "x=7", "x=0 or x=7"],
    )
    assert supported.misconception_id == "M_SIGN_ERROR_READING_ROOT"
    explicit_omission = diagnose(
        "algebra.quadratic.inequality", "x < 1", "x < 1 or x > 3",
        question_id="2024_P1_Q1.1.3", learner_lines=["x < 1"],
    )
    assert explicit_omission.misconception_id == "M_INEQ_MISSING_INTERVAL"

    simultaneous_final = diagnose(
        "algebra.simultaneous.solve", "(x,y)=(2,3) or (3,3)",
        "(x,y)=(2,3) or (3,2)", question_id="2025_P1_Q1.2",
        learner_lines=["(x,y)=(2,3) or (3,3)"],
    )
    assert simultaneous_final.error_type.value == "unknown"
    assert simultaneous_final.misconception_id is None


def test_finance_q71_diagnosis_requires_the_documented_written_error():
    from src.tutor.diagnosis import diagnose

    q2024 = "2024_P1_Q7.1"
    prompt2024 = (
        "Mary's grandparents deposited R5 000 at birth. The account earns "
        "6.8% p.a., compounded quarterly. Find the amount on her 16th birthday."
    )
    annual_rate_error = diagnose(
        "finance.compound", "A=5000(1+6.8/100)^16", "A=14706.56",
        prompt=prompt2024, question_id=q2024,
        learner_lines=["i=6.8/100", "A=5000(1+6.8/100)^16"],
    )
    missing_quarters_error = diagnose(
        "finance.compound", "A=5000(1+6.8/400)^16", "A=14706.56",
        prompt=prompt2024, question_id=q2024,
        learner_lines=["i=6.8/400", "n=16", "A=5000(1+6.8/400)^16"],
    )
    assert annual_rate_error.misconception_id == "M_FIN_COMPOUND_FREQUENCY"
    assert missing_quarters_error.misconception_id == "M_FIN_COMPOUND_FREQUENCY"
    from src.tutor.question_loader import load_year_questions
    actual_question = next(
        item for item in load_year_questions(2024, paper="P1")
        if item.problem_id == q2024
    )
    actual_exam_prompt_error = diagnose(
        "finance.compound", "A=5000(1+6.8/400)^16", "A=14706.56",
        prompt=actual_question.prompt, question_id=q2024,
        learner_lines=["i=6.8/400", "n=16", "A=5000(1+6.8/400)^16"],
    )
    assert actual_exam_prompt_error.misconception_id == "M_FIN_COMPOUND_FREQUENCY"

    valid_quarterly = diagnose(
        "finance.compound", "A=5000(1+0.017)^64", "A=14706.56",
        prompt=prompt2024, question_id=q2024,
        learner_lines=["i=0.017; n=64", "A=5000(1+0.017)^64"],
    )
    explicit_period_count = diagnose(
        "finance.compound", "A=5000(1+6.8/400)^64", "A=14706.56",
        prompt=prompt2024, question_id=q2024,
        learner_lines=["i=6.8/400", "n=16×4=64", "A=5000(1+6.8/400)^64"],
    )
    answer_only = diagnose(
        "finance.compound", "9999", "14706.56", prompt=prompt2024,
        question_id=q2024, learner_lines=["9999"],
    )
    ambiguous = diagnose(
        "finance.compound", "I am not sure", "14706.56", prompt=prompt2024,
        question_id=q2024, learner_lines=["I am not sure"],
    )
    wrong_currency_answer_only = diagnose(
        "finance.compound", "A=R14707.56", "A=R14706.56",
        prompt=prompt2024, question_id=q2024,
        learner_lines=["A=R14707.56"],
    )
    assert valid_quarterly.misconception_id is None
    assert explicit_period_count.misconception_id is None
    assert answer_only.misconception_id is None
    assert ambiguous.misconception_id is None
    assert wrong_currency_answer_only.misconception_id is None
    assert wrong_currency_answer_only.error_type.value == "unknown"

    q2025 = "2025_P1_Q7.1"
    prompt2025 = (
        "A holiday costs R40 000 now and will increase by 7.8% per annum. "
        "What will it cost in 5 years' time?"
    )
    simple_interest = diagnose(
        "finance.compound", "A=P(1+i*n)", "A=58230.94", prompt=prompt2025,
        question_id=q2025, learner_lines=["P=40000; i=0.078; n=5", "A=P(1+i*n)"],
    )
    amount_swap = diagnose(
        "finance.compound", "A=40000; P=A(1+0.078)^5", "A=58230.94",
        prompt=prompt2025, question_id=q2025,
        learner_lines=["A=40000", "P=A(1+0.078)^5"],
    )
    valid_compound = diagnose(
        "finance.compound", "A=40000(1+0.078)^5", "A=58230.94",
        prompt=prompt2025, question_id=q2025,
        learner_lines=["P=40000; i=0.078; n=5", "A=40000(1+0.078)^5"],
    )
    assert simple_interest.misconception_id == "M_FIN_SIMPLE_VS_COMPOUND"
    assert amount_swap.misconception_id == "M_FIN_AMOUNT_ROLE_SWAP"
    assert valid_compound.misconception_id is None


def test_finance_q71_generator_builds_exact_year_pools_with_independent_math(tmp_path):
    from scripts.gen_finance_p1_q71_pools import POOL_SIZE, build_pool, write_pools
    from src.tutor.step_grader import grade_steps_inline
    from decimal import Decimal
    import pytest

    written = write_pools(tmp_path)
    assert {path.name for path in written} == {"2024_7.1_pool.json", "2025_7.1_pool.json"}
    assert not (POOL_DIR / "2024_7.1_pool.json").exists() or written[0].parent == tmp_path
    for year in (2024, 2025):
        pool = build_pool(year)
        assert len(pool["variants"]) == POOL_SIZE == 30
        assert pool["source"]["year"] == year
        assert len({item["variant_id"] for item in pool["variants"]}) == 30
        assert len({item["variant_question"] for item in pool["variants"]}) == 30
        assert len({item["expected_answer"] for item in pool["variants"]}) == 30
        assert len({tuple(item["parameters"][key] for key in (
            "principal", "annual_rate_percent", "years"
        )) for item in pool["variants"]}) == 30
        for item in pool["variants"]:
            package = _validate_variant_package(
                item, year=year, paper="P1", subquestion="7.1",
                path_year=year,
            )
            assert package["identity_status"] == "YEAR_SCOPED_BY_ITEM_METADATA"
            assert package["mathematics"]["status"] == "VALIDATED", item["variant_id"]
            assert package["demonstration_status"] == "VALIDATED", item["variant_id"]
            assert package["marking_status"] == "VALIDATED", item["variant_id"]
            assert len(item["misconception_examples"]) == 2
            params = item["parameters"]
            principal = params["principal"]
            rate = params["annual_rate_percent"]
            years = params["years"]
            final = f"A=R{params['expected_amount']}"
            demo_lines = item["demonstration"].splitlines()
            if year == 2024:
                periodic_text = format((Decimal(str(rate)) / Decimal(400)).normalize(), "f")
                assert f"i = {rate}/400 = {periodic_text}" in demo_lines[0]
                assert f"n = {params['periods']}" in demo_lines[0]
                assert f"A = {principal}(1 + {rate}/400)^{params['periods']}" == demo_lines[1]
                alternative = item["alternative_working"]
                incorrect = [
                    f"i={rate}/400; n={years}",
                    f"A={principal}(1+{rate}/400)^{years}",
                    "A=0",
                ]
            else:
                assert f"P = R{principal}" in demo_lines[0]
                assert f"r = {rate}/100" in demo_lines[0]
                assert f"n = {years}" in demo_lines[0]
                assert f"A = {principal}(1 + {rate}/100)^{years}" == demo_lines[1]
                alternative = item["alternative_working"]
                incorrect = [
                    f"A={principal}(1+{float(rate)/100}*{years})",
                    "A=0",
                ]
            assert grade_steps_inline(item["step_scheme"], alternative)["awarded_marks"] == sum(
                step["marks"] for step in item["step_scheme"]
            )
            assert grade_steps_inline(item["step_scheme"], incorrect)["awarded_marks"] < sum(
                step["marks"] for step in item["step_scheme"]
            )
            incorrect_answer = copy.deepcopy(item)
            incorrect_answer["expected_answer"] = f"A=R{Decimal(params['expected_amount']) + Decimal('1.00')}"
            assert _verify_variant_math(incorrect_answer, "7.1")["status"] == "INVALID"
    with pytest.raises(FileExistsError):
        write_pools(tmp_path)


def test_finance_q71_variants_run_through_marking_diagnosis_teaching_and_evidence(tmp_path, monkeypatch):
    from scripts.gen_finance_p1_q71_pools import build_pool
    from src.tutor import teaching_objectives

    pool_dir = tmp_path / "pools"
    pool_dir.mkdir()
    for year in (2024, 2025):
        payload = build_pool(year)
        payload["variants"] = payload["variants"][:1]
        (pool_dir / f"{year}_7.1_pool.json").write_text(
            json.dumps(payload), encoding="utf-8"
        )
    monkeypatch.setattr(whole_gate, "POOL_DIR", pool_dir)
    teaching_objectives._CACHE = None
    store = open_store(tmp_path / "finance-synthetic.sqlite")
    try:
        results = {
            year: whole_gate._run_exact_variant_scenarios(year, "P1", store)
            for year in (2024, 2025)
        }
        assert results[2024]["counts"]["supported_misconceptions_recognized"] == 2
        assert results[2025]["counts"]["supported_misconceptions_recognized"] == 2, [
            {key: failure.get(key) for key in (
                "status", "expected_misconception_id", "actual_misconception_id",
                "answer_match_status", "learner_lines",
            )}
            for failure in results[2025]["failures"]
        ]
        assert results[2024]["counts"]["correct_answers_accepted"] == 1
        assert results[2025]["counts"]["correct_answers_accepted"] == 1
        assert results[2024]["counts"]["valid_alternative_cases"] == 1
        assert results[2025]["counts"]["valid_alternative_cases"] == 1
        assert results[2024]["counts"]["valid_alternatives_accepted"] == 1
        assert results[2025]["counts"]["valid_alternatives_accepted"] == 1
        assert results[2024]["counts"]["valid_alternative_full_marks"] == 1
        assert results[2025]["counts"]["valid_alternative_full_marks"] == 1
        assert results[2024]["counts"]["demonstrations_full_mark"] == 1
        assert results[2025]["counts"]["demonstrations_full_mark"] == 1
        assert results[2024]["counts"]["variant_teaching_delivered_and_linked"] == 2
        assert results[2025]["counts"]["variant_teaching_delivered_and_linked"] == 2
        assert results[2024]["counts"]["variant_teaching_probes_correct"] == 2
        assert results[2025]["counts"]["variant_teaching_probes_correct"] == 2
        for result in results.values():
            assert result["counts"].get("unsupported_work_false_diagnosis", 0) == 0
            assert result["counts"].get("synthetic_attempt_record_failures", 0) == 0
            assert result["counts"].get("partial_method_below_full", 0) == 1
            assert not result["failures"]
        records = store.conn.execute(
            "SELECT attempt_id FROM attempt ORDER BY attempt_id"
        ).fetchall()
        assert records and all(store.get_attempt_provenance(row[0]) == "synthetic" for row in records)
        interventions = store.conn.execute(
            "SELECT context FROM intervention ORDER BY intervention_id"
        ).fetchall()
        assert len(interventions) == 4
        contexts = [json.loads(row[0]) for row in interventions]
        assert all(context["source_provenance"] == "synthetic" for context in contexts)
        assert all(context["attempt_id"] for context in contexts)
        assert all(context["version"] for context in contexts)
    finally:
        store.close()


def test_finance_q71_cli_routes_only_to_matching_year_pool(tmp_path, monkeypatch):
    from scripts import cli_tutor
    from scripts.gen_finance_p1_q71_pools import build_pool
    from src.tutor.question_loader import load_year_questions

    pool_dir = tmp_path / "data" / "processed" / "tutor" / "variant_pools"
    pool_dir.mkdir(parents=True)
    for year in (2024, 2025):
        pool_path = pool_dir / f"{year}_7.1_pool.json"
        pool_path.write_text(json.dumps(build_pool(year)), encoding="utf-8")
    monkeypatch.setattr(cli_tutor, "ROOT", tmp_path)
    problems = {
        year: next(p for p in load_year_questions(year, "P1") if p.problem_id == f"{year}_P1_Q7.1")
        for year in (2024, 2025)
    }
    for year, problem in problems.items():
        pool_path = pool_dir / f"{year}_7.1_pool.json"
        pool_payload = json.loads(pool_path.read_text(encoding="utf-8"))
        items = pool_payload.get("variants", []) if isinstance(pool_payload, dict) else pool_payload
        packages = [
            whole_gate._validate_variant_package(
                item, year=year, paper="P1", subquestion="7.1",
                path_year=year, path_paper=None, problem=problem,
            )
            for item in items
        ]
        assert len(items) == 30
        assert all(
            package["mathematics"]["status"] == "VALIDATED"
            and package["demonstration_status"] == "VALIDATED"
            and package["marking_status"] == "VALIDATED"
            for package in packages
        )
        _write_test_pool_validation_record(tmp_path, problem.problem_id, pool_path, len(items))
    assert len(cli_tutor._load_variant_pool_for_problem(problems[2024], "7.1")) == 30
    assert len(cli_tutor._load_variant_pool_for_problem(problems[2025], "7.1")) == 30

    wrong_payload = build_pool(2025)
    (pool_dir / "2024_7.1_pool.json").write_text(
        json.dumps(wrong_payload), encoding="utf-8"
    )
    assert cli_tutor._load_variant_pool_for_problem(problems[2024], "7.1") == []


def test_finance_q71_cli_teaching_smokes_cover_exact_year_objectives():
    result = whole_gate._run_cli_objective_smokes([2024, 2025], "P1")
    expected_ids = {
        "2024_P1_Q7.1",
        "2025_P1_Q7.1",
    }
    rows = [row for row in result["cases"] if row.get("question_id") in expected_ids]
    assert len(rows) == 3
    assert all(row["status"] == "PASS" for row in rows), [
        {key: row.get(key) for key in (
            "question_id", "expected_misconception_id", "actual_misconception_id",
            "status", "teaching_delivery_status", "retry_status",
            "exact_year_variant_available", "retry_attempt_count",
        )}
        for row in rows
    ]
    assert all(row["probe_correct"] for row in rows)
    assert all(row["variant_attempt_provenance"] == ["synthetic"] for row in rows)


def test_s4_independent_holdouts_cover_both_years_without_variant_generator():
    result = whole_gate._run_s4_independent_holdouts([2024, 2025], "P1")
    assert result["case_count"] == 14
    assert result["passed"] == 14
    assert result["failed"] == 0
    assert {"2024", "2025"} == set(result["years"])
    assert all(
        row["status"] == "PASS"
        for year_rows in result["years"].values()
        for row in year_rows
    )


def test_s4_partial_credit_holdout_and_incorrect_final_are_not_full_marks():
    from src.tutor.step_grader import grade_steps_inline

    scheme = [
        {
            "index": 1, "desc": "Use the zero-product equation", "marks": 1,
            "forms": ["x(x+7)=0"], "method_group": "A", "is_final": False,
            "match_mode": "exact",
        },
        {
            "index": 2, "desc": "State both roots", "marks": 1,
            "forms": ["x=0 or x=-7"], "method_group": "A", "is_final": True,
            "match_mode": "exact",
        },
    ]
    partial = grade_steps_inline(scheme, ["x(x+7)=0"])
    assert partial["awarded_marks"] == 1
    assert partial["total_marks"] == 2
    incorrect_final = grade_steps_inline(scheme, ["x(x+7)=0", "x=0 or x=-6"])
    assert incorrect_final["awarded_marks"] == 1
    assert incorrect_final["awarded_marks"] < incorrect_final["total_marks"]


def test_variant_route_rejects_missing_wrong_year_and_conflicting_metadata(tmp_path, monkeypatch):
    from scripts import cli_tutor
    from src.tutor.question_loader import load_year_questions

    problem = next(
        item for item in load_year_questions(2025, paper="P1")
        if item.problem_id == "2025_P1_Q3.1"
    )
    pool_dir = tmp_path / "data" / "processed" / "tutor" / "variant_pools"
    pool_dir.mkdir(parents=True)
    monkeypatch.setattr(cli_tutor, "ROOT", tmp_path)
    assert cli_tutor._load_variant_pool_for_problem(problem) == []

    (pool_dir / "2024_3.1_pool.json").write_text(
        json.dumps([{"variant_question": "wrong year", "expected_answer": "1"}]),
        encoding="utf-8",
    )
    assert cli_tutor._load_variant_pool_for_problem(problem) == []

    conflicting = [{
        "source_year": 2025, "source_paper": "P1", "source_subquestion": "3.2",
        "source_question_id": "2025_P1_Q3", "skill_id": problem.skill_id,
        "variant_question": "conflicting identity", "expected_answer": "1",
    }]
    (pool_dir / "2025_3.1_pool.json").write_text(
        json.dumps(conflicting), encoding="utf-8",
    )
    assert cli_tutor._load_variant_pool_for_problem(problem) == []


def _write_test_pool_validation_record(root, question_id, pool_path, item_count):
    """Create a hash-bound validation fixture after the test validates its pool."""
    import hashlib

    ledger_path = root / "reports" / "quality-gates" / "p1-completion-ledger.json"
    ledger_path.parent.mkdir(parents=True, exist_ok=True)
    if ledger_path.exists():
        ledger = json.loads(ledger_path.read_text(encoding="utf-8"))
    else:
        ledger = {"subquestions": {}}
    ledger.setdefault("subquestions", {})[question_id] = {
        "variants": {
            "exact_pool_file": pool_path.name,
            "pool_sha256": hashlib.sha256(pool_path.read_bytes()).hexdigest(),
            "mathematics_validation_status": "PASS",
            "mathematical_and_behavioral_validation": "PASS",
            "teaching_delivery_and_follow_up_per_variant": "PASS",
            "mathematically_validated_count": item_count,
            "tutoring_verified_count": item_count,
            "verified_count": item_count,
        }
    }
    ledger_path.write_text(json.dumps(ledger), encoding="utf-8")


def test_variant_route_requires_full_year_paper_question_identity(tmp_path, monkeypatch):
    import hashlib
    from scripts import cli_tutor
    from src.tutor.question_loader import load_year_questions
    from src.tutor.variant_pool_identity import exact_pool_filename

    problem = next(
        item for item in load_year_questions(2025, paper="P1")
        if item.problem_id == "2025_P1_Q3.1"
    )
    pool_dir = tmp_path / "data" / "processed" / "tutor" / "variant_pools"
    pool_dir.mkdir(parents=True)
    monkeypatch.setattr(cli_tutor, "ROOT", tmp_path)
    valid = {
        "source_year": 2025,
        "source_paper": "P1",
        "source_question_id": "2025_P1_Q3",
        "source_subquestion": "3.1",
        "skill_id": problem.skill_id,
        "variant_question": "Exact P1 variant",
        "expected_answer": "1",
    }
    exact = pool_dir / exact_pool_filename(2025, "P1", "3.1")
    exact.write_text(json.dumps({"variants": [valid]}), encoding="utf-8")
    _write_test_pool_validation_record(tmp_path, problem.problem_id, exact, 1)
    digest = hashlib.sha256(exact.read_bytes()).hexdigest()
    assert cli_tutor._load_variant_pool_for_problem(problem) == [{
        **valid,
        "_content_version": {
            "content_version_id": f"legacy-pool-sha256:{digest}",
            "pool_sha256": digest,
            "marking_rule_version": None,
            "use_scope": "HISTORICAL_SCOPE_NOT_INFERRED",
            "version_source": "legacy_hash_bound_loader",
        },
    }]

    wrong_paper = {**valid, "source_paper": "P2", "source_question_id": "2025_P2_Q3"}
    exact.write_text(json.dumps({"variants": [wrong_paper]}), encoding="utf-8")
    assert cli_tutor._load_variant_pool_for_problem(problem) == []

    # A year-only legacy filename cannot establish paper or question identity.
    exact.unlink()
    legacy = pool_dir / "2025_3.1_pool.json"
    legacy.write_text(
        json.dumps([{
            "variant_question": "looks local but has no provenance",
            "expected_answer": "1",
            "skill_id": problem.skill_id,
        }]),
        encoding="utf-8",
    )
    assert cli_tutor._load_variant_pool_for_problem(problem) == []


def test_variant_route_rejects_stale_validation_hash_without_falling_back(tmp_path, monkeypatch):
    import hashlib
    from scripts import cli_tutor
    from src.tutor.question_loader import load_year_questions
    from src.tutor.variant_pool_identity import exact_pool_filename

    problem = next(
        item for item in load_year_questions(2025, paper="P1")
        if item.problem_id == "2025_P1_Q3.1"
    )
    pool_dir = tmp_path / "data" / "processed" / "tutor" / "variant_pools"
    pool_dir.mkdir(parents=True)
    monkeypatch.setattr(cli_tutor, "ROOT", tmp_path)
    exact = pool_dir / exact_pool_filename(2025, "P1", "3.1")
    item = {
        "source_year": 2025, "source_paper": "P1", "source_question_id": "2025_P1_Q3",
        "source_subquestion": "3.1", "skill_id": problem.skill_id,
        "variant_question": "Certified test item", "expected_answer": "1",
    }
    exact.write_text(json.dumps({"variants": [item]}), encoding="utf-8")
    ledger_path = tmp_path / "reports" / "quality-gates" / "p1-completion-ledger.json"
    ledger_path.parent.mkdir(parents=True)
    ledger_path.write_text(json.dumps({
        "subquestions": {problem.problem_id: {"variants": {
            "exact_pool_file": exact.name,
            "pool_sha256": hashlib.sha256(exact.read_bytes()).hexdigest(),
            "mathematics_validation_status": "PASS",
            "mathematical_and_behavioral_validation": "PASS",
            "teaching_delivery_and_follow_up_per_variant": "PASS",
            "mathematically_validated_count": 1,
            "tutoring_verified_count": 1,
            "verified_count": 1,
        }}}
    }), encoding="utf-8")
    digest = hashlib.sha256(exact.read_bytes()).hexdigest()
    assert cli_tutor._load_variant_pool_for_problem(problem) == [{
        **item,
        "_content_version": {
            "content_version_id": f"legacy-pool-sha256:{digest}",
            "pool_sha256": digest,
            "marking_rule_version": None,
            "use_scope": "HISTORICAL_SCOPE_NOT_INFERRED",
            "version_source": "legacy_hash_bound_loader",
        },
    }]

    exact.write_text(json.dumps({"variants": [{**item, "expected_answer": "changed"}]}), encoding="utf-8")
    assert cli_tutor._load_variant_pool_for_problem(problem) == []


def test_drill_does_not_fall_back_to_generic_analogue_for_year_scoped_questions(tmp_path, monkeypatch):
    from types import SimpleNamespace
    from src.tutor import drill
    from src.tutor.question_loader import load_year_questions

    problem = next(
        item for item in load_year_questions(2025, paper="P1")
        if item.problem_id == "2025_P1_Q3.1"
    )
    monkeypatch.setattr(drill, "ROOT", tmp_path)
    generic_pool = [{"problem": "unverified generic", "expected_answer": "1"}]
    monkeypatch.setattr(drill, "_load_pool", lambda _template: generic_pool)

    assert drill._load_pool_for_anchor(problem, "quadratic") == []
    non_exam_anchor = SimpleNamespace(problem_id="workbook.sequence.1", skill_id="sequences.ap.term")
    assert drill._load_pool_for_anchor(non_exam_anchor, "arithmetic") is generic_pool


def test_end_to_end_coverage_is_not_inferred_from_content_files_alone():
    report = run_whole_paper_campaign(
        [2024], paper="P1", seed=20251102,
        include_variants=False, include_teaching=False, scenario_target=1000,
    )
    year = report["years"]["2024"]
    assert year["coverage"]["fully_testable_subquestions_scope"].startswith("content-file availability only")
    assert year["coverage"]["content_ready_subquestions"] == year["coverage"]["fully_testable_subquestions"]
    assert year["coverage"]["end_to_end_ready_subquestions"] == 0
    assert all(row["end_to_end_status"] != "PASS" for row in year["per_subquestion_status"])
    required_stages = {
        "question_load", "official_answer", "marking_scheme_exists",
        "answer_marking_test", "partial_credit_test", "playbook_exists",
        "teaching_objective_exists", "supported_diagnosis_test",
        "teaching_delivered", "follow_up_probe_assessed", "variant_retry",
    }
    assert all(set(row["coverage_stages"]) == required_stages for row in year["per_subquestion_status"])


def test_s6_corrects_2024_probability_and_exact_year_teaching_content():
    from src.tutor.diagnosis import diagnose

    template = json.loads(
        (whole_gate.ROOT / "data/processed/tutor/question_templates/template_2024_P1_Q12.json")
        .read_text(encoding="utf-8-sig")
    )
    q12 = {row["n"]: row for row in template["subquestions"]}
    assert q12["12.2"]["expected_fn"] == "= 18 * 19 * 45 = 15390"
    assert q12["12.3"]["expected_fn"] == "= (27000 - 15390)/15390 * 100 = 75.44%"
    assert 18 * 19 * 9 * 5 == 15390
    assert round((27000 - 15390) / 15390 * 100, 2) == 75.44

    playbook_2025_q4 = json.loads(
        (whole_gate.PLAYBOOK_DIR / "2025_P1_Q4.json").read_text(encoding="utf-8-sig")
    )["subquestions"]["4.3"]
    assert playbook_2025_q4["expected_answer"] == "y = (1/3)^x"
    assert "(1/3)" in playbook_2025_q4["demonstration"]
    assert "log_3" not in playbook_2025_q4["demonstration"]

    playbook_2025_q8 = json.loads(
        (whole_gate.PLAYBOOK_DIR / "2025_P1_Q8.json").read_text(encoding="utf-8-sig")
    )["subquestions"]
    assert playbook_2025_q8["8.2.1"]["expected_answer"] == "g'(x) = -12x^3 + 2"
    assert re.sub(r"\s+", "", playbook_2025_q8["8.2.2"]["expected_answer"]) == "dy/dx=4x-2x^(-3)"

    source_pattern = diagnose(
        "probability.counting", "26 x 10 x 19 x 5 = 24 700", "15 390",
        question_id="2024_P1_Q12.2",
        learner_lines=["26 x 10 x 19 x 5", "Total = 24 700"],
    )
    final_only = diagnose(
        "probability.counting", "24 700", "15 390",
        question_id="2024_P1_Q12.2", learner_lines=["24 700"],
    )
    denominator_error = diagnose(
        "probability.counting", "(27000-15390)/27000*100 = 43%", "75.44%",
        question_id="2024_P1_Q12.3",
        learner_lines=["New count = 27000", "(27000-15390)/27000*100 = 43%"],
    )
    assert source_pattern.misconception_id == "M_2024_P1_Q12_COUNTING_CONSTRAINTS"
    assert final_only.misconception_id is None
    assert denominator_error.misconception_id == "M_2024_P1_Q12_PERCENT_DENOMINATOR"

    inverse_equivalent = diagnose(
        "functions.log.inverse",
        "y = log_(1/3)(x)\nx = log_(1/3)(y)\ny = 3^(-x)",
        "y = (1/3)^x", question_id="2025_P1_Q4.3",
        learner_lines=["y = log_(1/3)(x)", "x = log_(1/3)(y)", "y = 3^(-x)"],
    )
    inverse_wrong_final_only = diagnose(
        "functions.log.inverse", "y = (1/3)^(-x)", "y = (1/3)^x",
        question_id="2025_P1_Q4.3", learner_lines=["y = (1/3)^(-x)"],
    )
    inverse_visible_error = diagnose(
        "functions.log.inverse",
        "y = log_(1/3)(x)\nx = log_(1/3)(y)\ny = (1/3)^(-x)",
        "y = (1/3)^x", question_id="2025_P1_Q4.3",
        learner_lines=["y = log_(1/3)(x)", "x = log_(1/3)(y)", "y = (1/3)^(-x)"],
    )
    assert inverse_equivalent.misconception_id is None
    assert inverse_wrong_final_only.misconception_id is None
    assert inverse_visible_error.misconception_id == "M_INVERSE_WRONG_BASE"


def test_s6_generated_variant_pools_are_exact_and_independently_validated():
    from scripts.gen_s6_exact_p1_pools import build_pools
    from src.tutor.question_loader import load_year_questions
    from src.tutor.step_grader import grade_steps_inline

    payloads = build_pools()
    assert set(payloads) == {
        "2025_P1_Q2.1.1_pool.json",
        "2025_P1_Q2.1.2_pool.json",
        "2025_P1_Q2.1.3_pool.json",
        "2025_P1_Q2.2.1_pool.json",
        "2025_P1_Q2.2.2_pool.json",
        "2025_P1_Q1.1.1_pool.json",
        "2025_P1_Q4.3_pool.json",
        "2025_P1_Q8.2.1_pool.json",
        "2024_P1_Q12.1_pool.json",
        "2024_P1_Q12.2_pool.json",
        "2024_P1_Q12.3_pool.json",
    }
    loaded = {
        year: {item.problem_id: item for item in load_year_questions(year, paper="P1")}
        for year in (2024, 2025)
    }
    per_question = {}
    for filename, payload in payloads.items():
        year = int(filename[:4])
        items = payload["variants"]
        assert len(items) == 30
        assert len({item["variant_id"] for item in items}) == 30
        assert len({item["variant_question"] for item in items}) == 30
        for item in items:
            qid = f"{year}_P1_Q{item['source_subquestion']}"
            problem = loaded[year][qid]
            package = _validate_variant_package(
                item,
                year=year,
                paper="P1",
                subquestion=item["source_subquestion"],
                path_year=year,
                path_paper="P1",
                problem=problem,
            )
            assert package["identity_status"] == "YEAR_SCOPED_BY_FILENAME"
            assert package["mathematics"]["status"] == "VALIDATED", item["variant_id"]
            assert package["tutor_answer_comparator_status"] == "PASS", item["variant_id"]
            full = grade_steps_inline(item["step_scheme"], item["demonstration"].splitlines())
            assert full["awarded_marks"] == full["total_marks"] > 0, item["variant_id"]
            partial, partial_result = whole_gate._best_incomplete_response(item["step_scheme"])
            assert partial and partial_result["awarded_marks"] < partial_result["total_marks"], item["variant_id"]
            per_question.setdefault(qid, set()).add(item.get("variant_set_id"))

    q12_2 = {item["variant_set_id"] for item in payloads["2024_P1_Q12.2_pool.json"]["variants"]}
    q12_3 = {item["variant_set_id"] for item in payloads["2024_P1_Q12.3_pool.json"]["variants"]}
    assert q12_2 == q12_3 and len(q12_2) == 30
    q2_series_sets = [
        {item["variant_set_id"] for item in payloads[f"2025_P1_Q2.{sub}_pool.json"]["variants"]}
        for sub in ("1.1", "1.2", "1.3")
    ]
    assert q2_series_sets[0] == q2_series_sets[1] == q2_series_sets[2]
    q2_sum_sets = [
        {item["variant_set_id"] for item in payloads[f"2025_P1_Q2.2.{sub}_pool.json"]["variants"]}
        for sub in ("1", "2")
    ]
    assert q2_sum_sets[0] == q2_sum_sets[1]


def test_s6_variant_tutoring_and_cli_delivery_use_temporary_synthetic_stores(tmp_path, monkeypatch):
    from scripts.gen_s6_exact_p1_pools import build_pools
    from scripts import cli_tutor
    from src.tutor import teaching_objectives

    pool_dir = tmp_path / "pools"
    pool_dir.mkdir()
    payloads = build_pools()
    for filename, payload in payloads.items():
        (pool_dir / filename).write_text(json.dumps(payload), encoding="utf-8")
    monkeypatch.setattr(whole_gate, "POOL_DIR", pool_dir)
    monkeypatch.setattr(cli_tutor, "ROOT", tmp_path)
    teaching_objectives._CACHE = None

    results = {}
    for year in (2024, 2025):
        store = open_store(tmp_path / f"synthetic-{year}.sqlite")
        try:
            results[year] = whole_gate._run_exact_variant_scenarios(year, "P1", store)
            records = store.conn.execute("SELECT attempt_id FROM attempt").fetchall()
            assert records
            assert all(store.get_attempt_provenance(row[0]) == "synthetic" for row in records)
        finally:
            store.close()

    for result in results.values():
        assert result["failure_count"] == 0, result["failures"][:5]
        assert result["counts"].get("unsupported_work_false_diagnosis", 0) == 0
        assert result["counts"]["synthetic_attempt_record_failures"] == 0
        assert result["counts"]["incorrect_or_ambiguous_rejected"] == result["counts"]["incorrect_or_ambiguous_cases"]
    assert results[2024]["counts"]["correct_answers_accepted"] == 90
    assert results[2024]["counts"]["valid_alternatives_accepted"] == 90
    assert results[2024]["counts"]["valid_alternative_full_marks"] == 90
    assert results[2024]["counts"]["partial_method_below_full"] == 90
    assert results[2025]["counts"]["correct_answers_accepted"] == 240
    assert results[2025]["counts"]["valid_alternatives_accepted"] == 240
    assert results[2025]["counts"]["valid_alternative_full_marks"] == 240
    assert results[2025]["counts"]["partial_method_below_full"] == 240
    assert results[2024]["counts"]["supported_misconceptions_recognized"] == 90
    assert results[2025]["counts"]["supported_misconceptions_recognized"] == 211
    assert results[2024]["counts"]["variant_teaching_delivered_and_linked"] == 90
    assert results[2025]["counts"]["variant_teaching_delivered_and_linked"] == 211
    assert results[2024]["counts"]["variant_teaching_probes_correct"] == 90
    assert results[2025]["counts"]["variant_teaching_probes_correct"] == 211

    # The CLI now requires a hash-bound ledger record. These temporary pool
    # records are written only after the exact pool content passed its math,
    # marking, diagnosis, delivery, and probe checks above.
    target_ids = {
        "2024_P1_Q12.1", "2024_P1_Q12.2", "2024_P1_Q12.3",
        "2025_P1_Q4.3", "2025_P1_Q8.2.1",
        "2025_P1_Q2.1.1", "2025_P1_Q2.1.3",
        "2025_P1_Q2.2.1", "2025_P1_Q2.2.2",
    }
    for filename, payload in payloads.items():
        question_id = filename.removesuffix("_pool.json")
        if question_id not in target_ids:
            continue
        year = int(question_id[:4])
        qresult = results[year]["per_question"][question_id]
        assert qresult["correct_answers_accepted"] == 30
        assert qresult["valid_alternatives_accepted"] == 30
        _write_test_pool_validation_record(tmp_path, question_id, pool_dir / filename, len(payload["variants"]))

    cli = whole_gate._run_cli_objective_smokes([2024, 2025], "P1")
    rows = [row for row in cli["cases"] if row.get("question_id") in target_ids]
    assert len(rows) == 10
    assert all(row["status"] == "PASS" for row in rows), rows
    assert all(row["probe_correct"] for row in rows)
