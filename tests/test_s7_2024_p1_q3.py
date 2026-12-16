from __future__ import annotations

import json
import math
import tempfile
from decimal import Decimal, ROUND_HALF_UP
from pathlib import Path

from src.tutor.diagnosis import diagnose
from src.tutor.learner_store import open_store
from src.tutor.question_loader import load_year_questions
from src.tutor.whole_paper_quality_gate import ROOT, _validate_variant_package, _run_exact_variant_scenarios, _run_cli_objective_smokes


def test_q3_original_prompts_answers_and_diagram_context_are_exactly_scoped():
    questions = {item.problem_id: item for item in load_year_questions(2024, paper="P1") if item.problem_id.startswith("2024_P1_Q3.")}
    assert set(questions) == {"2024_P1_Q3.1", "2024_P1_Q3.2", "2024_P1_Q3.3"}
    assert "radius of the third circle" in questions["2024_P1_Q3.1"].prompt.lower()
    assert "first 10 circles" in questions["2024_P1_Q3.2"].prompt.lower()
    assert "diameter of 3/128 cm" in questions["2024_P1_Q3.3"].prompt.lower()
    assert questions["2024_P1_Q3.1"].expected_answer == "r_3 = 1.5 cm"
    assert questions["2024_P1_Q3.2"].expected_answer == "S_10 = 150.80"
    assert questions["2024_P1_Q3.3"].expected_answer == "n = 10"
    assert (ROOT / "data/raw/exams/2024_nov_p1_exam_maths.pdf").is_file()
    assert (ROOT / "data/raw/memos/2024_nov_p1_memo_maths.pdf").is_file()


def test_original_q3_answers_recompute_from_the_nested_circle_contract():
    assert 6 * (1 / 2) ** (3 - 1) == 1.5
    area = Decimal("3.1415926535897932384626433832795028841971") * 36
    area *= (Decimal(1) - Decimal(1) / Decimal(4) ** 10) / (Decimal(1) - Decimal(1) / Decimal(4))
    assert area.quantize(Decimal("0.01"), rounding=ROUND_HALF_UP) == Decimal("150.80")
    assert 6 * (1 / 2) ** (10 - 1) * 2 == 3 / 128


def test_q3_diagnoses_require_explicit_question_specific_working():
    cases = [
        ("2024_P1_Q3.1", "The first circle has radius 5 cm. Find the radius of the third circle.", ["r_1=5", "r_3=5(1/2)^3=0.625"], "M_2024_P1_Q3_RADIUS_INDEX"),
        ("2024_P1_Q3.2", "Find the area sum of the first 5 circles.", ["r=1/2", "area ratio q_A=1/2", "S_5=A_1(1-(1/2)^5)/(1-1/2)"], "M_2024_P1_Q3_AREA_RATIO"),
        ("2024_P1_Q3.3", "Which circle has a diameter of 3/128 cm?", ["r_n=6(1/2)^(n-1)", "r_n=3/128", "n=9"], "M_2024_P1_Q3_DIAMETER_RADIUS"),
    ]
    for qid, prompt, lines, expected_mid in cases:
        result = diagnose("sequences.gp.term", lines[-1], "expected different", prompt=prompt, question_id=qid, learner_lines=lines)
        assert result.misconception_id == expected_mid
        assert result.confidence < 1

    controls = [
        ("2024_P1_Q3.1", "radius of the third circle", "1.5", ["r_1=6", "r_3=6(1/2)^2=1.5"]),
        ("2024_P1_Q3.2", "first 10 circles", "150.80", ["q_radius=1/2", "q_area=(1/2)^2=1/4", "S_10=150.80"]),
        ("2024_P1_Q3.3", "diameter of 3/128 cm", "10", ["r_n=6(1/2)^(n-1)", "r_target=(3/128)/2=3/256", "n=10"]),
    ]
    for qid, prompt, answer, lines in controls:
        result = diagnose("sequences.gp.term", answer, answer, prompt=prompt, question_id=qid, learner_lines=lines)
        assert result.misconception_id is None

    uncertain = diagnose("sequences.gp.term", "9", "10", prompt="Which circle has a diameter of 3/128 cm?", question_id="2024_P1_Q3.3", learner_lines=["9"])
    assert uncertain.misconception_id is None


def test_all_q3_pools_have_30_unique_linked_variants_and_validate_math_and_memo_steps():
    questions = {item.problem_id: item for item in load_year_questions(2024, paper="P1")}
    set_ids: dict[str, set[int]] = {sub: set() for sub in ("3.1", "3.2", "3.3")}
    for sub in set_ids:
        path = ROOT / "data/processed/tutor/variant_pools" / f"2024_P1_Q{sub}_pool.json"
        payload = json.loads(path.read_text(encoding="utf-8"))
        assert payload["pool_id"] == f"2024_P1_Q{sub}_S7"
        variants = payload["variants"]
        assert len(variants) == 30
        assert len({item["variant_question"] for item in variants}) == 30
        assert all(item["source_year"] == 2024 and item["source_paper"] == "P1" and item["source_subquestion"] == sub for item in variants)
        assert all(item["skill_id"] == questions[f"2024_P1_Q{sub}"].skill_id for item in variants)
        set_ids[sub] = {int(item["variant_set_id"].rsplit("_", 1)[-1]) for item in variants}
        for item in variants:
            package = _validate_variant_package(item, year=2024, paper="P1", subquestion=sub, path_year=2024, path_paper="P1", problem=questions[f"2024_P1_Q{sub}"])
            assert package["identity_status"] in {"YEAR_SCOPED_BY_FILENAME", "YEAR_SCOPED_BY_ITEM_METADATA"}
            assert package["mathematics"]["status"] == "VALIDATED", (sub, item["variant_id"], package["mathematics"])
            assert package["tutor_answer_comparator_status"] == "PASS"
            assert package["demonstration_status"] == "VALIDATED"
            assert package["marking_status"] == "VALIDATED"
    assert set_ids["3.1"] == set_ids["3.2"] == set_ids["3.3"] == set(range(1, 31))


def test_every_q3_variant_runs_correct_alternative_partial_error_ambiguous_teaching_and_probe_paths():
    with tempfile.TemporaryDirectory(prefix="methodmarker-s7-q3-") as temp_dir:
        store = open_store(Path(temp_dir) / "synthetic-q3.sqlite")
        try:
            report = _run_exact_variant_scenarios(2024, "P1", store, only_subquestions={"3.1", "3.2", "3.3"})
            assert report["failure_count"] == 0, report["failures"][:3]
            assert report["scenario_count"] == 540
            assert report["counts"]["synthetic_attempt_record_failures"] == 0
            assert report["counts"]["variant_teaching_delivered_and_linked"] == 90
            assert report["counts"]["variant_teaching_probes_attempted"] == 90
            assert report["counts"]["variant_teaching_probes_correct"] == 90
            assert report["counts"]["correct_answer_not_misdiagnosed"] == 90
            assert report["counts"]["valid_alternative_not_misdiagnosed"] == 90
            for sub in ("3.1", "3.2", "3.3"):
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


def test_q3_actual_cli_anchor_teaching_probe_and_variant_retry_use_2024_content():
    report = _run_cli_objective_smokes([2024], "P1")
    q3 = {row["question_id"]: row for row in report["cases"] if row.get("question_id", "").startswith("2024_P1_Q3.")}
    assert set(q3) == {"2024_P1_Q3.1", "2024_P1_Q3.2", "2024_P1_Q3.3"}
    assert all(row["status"] == "PASS" for row in q3.values())
    assert all(row["delivered"] and row["attempt_link_matches"] and row["version_hash_present"] for row in q3.values())
    assert all(row["probe_correct"] and row["retry_status"] == "PASS" for row in q3.values())
    assert all(row["variant_attempt_provenance"] == ["synthetic"] for row in q3.values())

