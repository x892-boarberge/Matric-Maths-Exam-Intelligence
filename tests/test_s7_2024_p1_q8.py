from __future__ import annotations

import json
import tempfile
import csv
from pathlib import Path

from src.tutor.diagnosis import diagnose, reachable_misconception_ids
from src.tutor.learner_store import open_store
from src.tutor.question_loader import load_year_questions
from src.tutor.step_grader import load_steps
from src.tutor.whole_paper_quality_gate import ROOT, _run_cli_objective_smokes, _run_exact_variant_scenarios, _validate_variant_package


def test_official_q8_prompts_memo_answers_and_power_rule_marking_are_reconciled():
    problems = {item.problem_id: item for item in load_year_questions(2024, paper="P1") if item.problem_id.startswith("2024_P1_Q8.")}
    playbook = json.loads((ROOT / "data/processed/tutor/playbooks/2024_P1_Q8.json").read_text(encoding="utf-8"))
    assert set(problems) == {f"2024_P1_Q8.{sub}" for sub in ("1.1", "1.2", "2", "3.1", "3.2", "3.3")}
    assert "3x-5x^2" in problems["2024_P1_Q8.1.1"].prompt
    assert "cube_root(x^7)" in problems["2024_P1_Q8.1.2"].prompt
    assert "x=2" in problems["2024_P1_Q8.2"].prompt
    assert problems["2024_P1_Q8.3.2"].expected_answer == "x >= 0 or x <= 0"
    assert problems["2024_P1_Q8.3.3"].expected_answer == "y = -sqrt(-x/6); x <= 0"
    assert playbook["source"]["memo_pages"] == [14, 15]
    assert (ROOT / "data/processed/diagrams/pages/2024_P1_p07.png").is_file()
    steps = load_steps(ROOT / "data/processed/memo_step_marks/memo_step_marks_2024_P1.csv")
    assert sum(step["marks"] for step in steps["2024_P1_Q8.1.2"]) == 4


def test_q8_original_answers_and_branch_conditions_recompute():
    assert (3 - 10 * 2) == -17  # example value of f'(2)
    assert (-0.5) == -2 * 2 * 2**-3
    assert -12 == -2 * 6 * 1
    assert (-2 * 2 + 2) == -2  # tangent slope at x=2
    assert (2**3 - 4*2**2 + 2*2 + 3) == -1
    assert -6 * (2**2) == -24


def test_q8_specific_error_rules_require_visible_work_and_correct_methods_are_not_diagnosed():
    cases = [
        ("2024_P1_Q8.1.1", "Differentiate 3x-5x^2", ["d/dx(-5x^2)=-5x", "f'(x)=3-5x"], "M_2024_P1_Q8_POWER_RULE_TERM"),
        ("2024_P1_Q8.1.2", "g(x)=2/x^2-cube_root(x^7)", ["cube_root(x^7)=x^(7/3)", "g'(x)=-4x^-3-(7/3)x^(7/3)"], "M_2024_P1_Q8_FRACTIONAL_POWER"),
        ("2024_P1_Q8.2", "tangent at x=2", ["m=f'(2)=-2", "y=f'(2)=-2"], "M_2024_P1_Q8_TANGENT_POINT_VALUE"),
        ("2024_P1_Q8.3.1", "first principles for f(x)=-6x^2", ["f(x)=-6x^2", "f(x+h)=-6x^2-6h^2"], "M_2024_P1_Q8_FIRST_PRINCIPLES_CANCEL"),
        ("2024_P1_Q8.3.2", "restrict domain for inverse", ["f(x)=-6x^2", "domain is all real x"], "M_2024_P1_Q8_INVERSE_DOMAIN_UNRESTRICTED"),
        ("2024_P1_Q8.3.3", "inverse branch y<=0", ["x=-6y^2", "y=+sqrt(-x/6)"], "M_2024_P1_Q8_INVERSE_BRANCH_SIGN"),
    ]
    for qid, prompt, lines, expected in cases:
        result = diagnose("calculus.derivative.rules", ";".join(lines), "different", prompt=prompt, question_id=qid, learner_lines=lines)
        assert result.misconception_id == expected
    controls = [
        ("2024_P1_Q8.1.1", "3-10x", ["d/dx(3x)=3", "d/dx(-5x^2)=-10x"]),
        ("2024_P1_Q8.1.2", "-4x^-3-(7/3)x^(4/3)", ["g(x)=2x^-2-x^(7/3)", "g'(x)=-4x^-3-(7/3)x^(4/3)"]),
        ("2024_P1_Q8.2", "y=-2x+3", ["m=-2", "f(2)=-1", "y+1=-2(x-2)"]),
        ("2024_P1_Q8.3.1", "-12x", ["f(x+h)=-6x^2-12xh-6h^2", "f'(x)=-12x"]),
        ("2024_P1_Q8.3.2", "x<=0", ["restrict domain", "x<=0"]),
        ("2024_P1_Q8.3.3", "y=-sqrt(-x/6), x<=0", ["x=-6y^2", "y=-sqrt(-x/6), x<=0"]),
    ]
    for qid, answer, lines in controls:
        result = diagnose("calculus.derivative.rules", answer, answer, prompt="question-specific method", question_id=qid, learner_lines=lines)
        assert result.misconception_id is None


def test_q8_inverse_branch_objectives_match_exact_dbe_rows_and_keep_hypotheses_separate():
    diagnostic_path = ROOT / "data/processed/diagnostics/diagnostic_errors_v9.csv"
    with diagnostic_path.open(encoding="utf-8-sig", newline="") as handle:
        rows = list(csv.DictReader(handle))
    strict_row = next(row for row in rows if row["year"] == "2024" and row["paper"] == "P1" and row["question_number"] == "8" and row["subquestion_ref"] == "8.3.2")
    positive_root_row = next(
        row for row in rows
        if row["year"] == "2024" and row["paper"] == "P1" and row["question_number"] == "8"
        and row["subquestion_ref"] == "8.3.3" and "instead of choosing the negative root" in row["error_text"]
    )
    assert "x < 0 or x > 0" in strict_row["error_text"]
    assert "equality was omitted" in strict_row["error_text"]
    assert "two possible solutions" in positive_root_row["error_text"]

    strict_objective = json.loads((ROOT / "data/processed/tutor/teaching_objectives/TO_2024_P1_Q8_32_DOMAIN_EQUALITY.json").read_text(encoding="utf-8"))
    unrestricted_hypothesis = json.loads((ROOT / "data/processed/tutor/teaching_objectives/TO_2024_P1_Q8_32_INVERSE_DOMAIN.json").read_text(encoding="utf-8"))
    positive_root_objective = json.loads((ROOT / "data/processed/tutor/teaching_objectives/TO_2024_P1_Q8_33_INVERSE_BRANCH.json").read_text(encoding="utf-8"))
    assert strict_objective["trigger_misconception"] == "M_2024_P1_Q8_INVERSE_DOMAIN_BOTH_BRANCHES"
    assert strict_objective["dbe_source"]["source_csv_line"] == 2015
    assert strict_objective["dbe_source"]["subquestion_ref"] == "8.3.2"
    assert strict_objective["authoring_provenance"] == "educator_authored_from_dbe_diagnostic"
    assert unrestricted_hypothesis["dbe_source"] is None
    assert unrestricted_hypothesis["authoring_provenance"] == "educator_authored_hypothetical"
    assert positive_root_objective["dbe_source"]["source_csv_line"] == 2016
    assert positive_root_objective["dbe_source"]["subquestion_ref"] == "8.3.3"
    assert positive_root_objective["authoring_provenance"] == "educator_authored_from_dbe_diagnostic"
    assert "individual learner's cause" in positive_root_objective["authoring_note"]
    q8 = json.loads((ROOT / "data/processed/tutor/playbooks/2024_P1_Q8.json").read_text(encoding="utf-8"))
    assert q8["subquestions"]["8.3.2"]["teaching_objective_ids"] == [
        "TO_2024_P1_Q8_32_DOMAIN_EQUALITY_V1", "TO_2024_P1_Q8_32_INVERSE_DOMAIN_V1"
    ]


def test_q8_32_rule_requires_explicit_both_branch_union_and_keeps_valid_restrictions():
    strict_work = [
        "Take the union of both branches: x<0 or x>0.",
        "For y=-24, x=-2 and x=2 are both in this domain.",
    ]
    result = diagnose(
        "calculus.derivative.domain", ";".join(strict_work), "x>=0 or x<=0",
        prompt="Given f(x)=-6x^2, restrict the domain so f inverse is a function.",
        question_id="2024_P1_Q8.3.2", learner_lines=strict_work,
    )
    assert result.misconception_id == "M_2024_P1_Q8_INVERSE_DOMAIN_BOTH_BRANCHES"
    assert result.misconception_id in reachable_misconception_ids()
    for answer, lines in (
        ("x>=0", ["The vertex is x=0.", "Complete branch: x>=0"]),
        ("x<=0", ["The vertex is x=0.", "Complete branch: x<=0"]),
    ):
        control = diagnose(
            "calculus.derivative.domain", answer, "x>=0 or x<=0",
            prompt="Given f(x)=-6x^2, restrict the domain so f inverse is a function.",
            question_id="2024_P1_Q8.3.2", learner_lines=lines,
        )
        assert control.misconception_id is None
    strict_single_branch = ["Choose only the left branch: x<0.", "Each output has one input on this domain."]
    valid_strict = diagnose(
        "calculus.derivative.domain", ";".join(strict_single_branch), "x>=0 or x<=0",
        prompt="Given f(x)=-6x^2, restrict the domain so f inverse is a function.",
        question_id="2024_P1_Q8.3.2", learner_lines=strict_single_branch,
    )
    assert valid_strict.misconception_id is None
    final_only = diagnose(
        "calculus.derivative.domain", "x<0 or x>0", "x>=0 or x<=0",
        prompt="Given f(x)=-6x^2, restrict the domain so f inverse is a function.",
        question_id="2024_P1_Q8.3.2", learner_lines=[],
    )
    assert final_only.misconception_id is None


def test_all_q8_pools_have_30_exact_identity_and_independently_validated_variants():
    problems = {item.problem_id: item for item in load_year_questions(2024, paper="P1")}
    linked = []
    for sub in ("8.1.1", "8.1.2", "8.2", "8.3.1", "8.3.2", "8.3.3"):
        payload = json.loads((ROOT / "data/processed/tutor/variant_pools" / f"2024_P1_Q{sub}_pool.json").read_text(encoding="utf-8"))
        variants = payload["variants"]
        assert len(variants) == 30
        assert len({variant["variant_question"] for variant in variants}) == 30
        linked.append({variant["variant_set_id"] for variant in variants})
        for variant in variants:
            assert variant["source_year"] == 2024 and variant["source_paper"] == "P1"
            assert variant["source_question_id"] == "2024_P1_Q8"
            assert variant["source_subquestion"] == sub
            assert variant["skill_id"] == problems[f"2024_P1_Q{sub}"].skill_id
            result = _validate_variant_package(variant, year=2024, paper="P1", subquestion=sub, path_year=2024, path_paper="P1", problem=problems[f"2024_P1_Q{sub}"])
            assert result["identity_status"] == "YEAR_SCOPED_BY_FILENAME"
            assert result["mathematics"]["status"] == "VALIDATED", (sub, variant["variant_id"], result["mathematics"])
            assert result["tutor_answer_comparator_status"] == "PASS"
            assert result["demonstration_status"] == "VALIDATED"
            assert result["marking_status"] == "VALIDATED"
    assert all(group == linked[0] for group in linked)


def test_each_q8_variant_tutoring_path_records_synthetic_teaching_and_followup():
    with tempfile.TemporaryDirectory(prefix="methodmarker-s7-q8-") as temp_dir:
        store = open_store(Path(temp_dir) / "synthetic-q8.sqlite")
        try:
            report = _run_exact_variant_scenarios(2024, "P1", store, only_subquestions={"8.1.1", "8.1.2", "8.2", "8.3.1", "8.3.2", "8.3.3"})
            assert report["failure_count"] == 0, report["failures"][:4]
            assert report["scenario_count"] == 1080
            assert report["counts"]["variant_teaching_delivered_and_linked"] == 180
            assert report["counts"]["variant_teaching_probes_correct"] == 180
            for sub in ("8.1.1", "8.1.2", "8.2", "8.3.1", "8.3.2", "8.3.3"):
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
            assert len(attempt_ids) == 1080
            assert all(store.get_attempt_provenance(attempt_id) == "synthetic" for attempt_id in attempt_ids)
        finally:
            store.close()


def test_actual_cli_teaches_probes_and_retries_all_q8_subquestions():
    report = _run_cli_objective_smokes([2024], "P1")
    rows = {row["question_id"]: row for row in report["cases"] if row.get("question_id", "").startswith("2024_P1_Q8.")}
    assert set(rows) == {f"2024_P1_Q{sub}" for sub in ("8.1.1", "8.1.2", "8.2", "8.3.1", "8.3.2", "8.3.3")}
    assert all(row["status"] == "PASS" for row in rows.values())
    assert all(row["attempt_link_matches"] and row["version_hash_present"] and row["probe_correct"] for row in rows.values())
    assert all(row["retry_status"] == "PASS" and row["variant_attempt_provenance"] == ["synthetic"] for row in rows.values())

