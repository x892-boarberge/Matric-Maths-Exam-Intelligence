from __future__ import annotations

import json
import math
import tempfile
from pathlib import Path
from fractions import Fraction

from src.tutor.diagnosis import diagnose
from src.tutor.learner_store import open_store
from src.tutor.question_loader import load_year_questions
from src.tutor.step_grader import load_steps
from src.tutor.whole_paper_quality_gate import (
    ROOT,
    _run_cli_objective_smokes,
    _run_exact_variant_scenarios,
    _validate_variant_package,
)


def test_official_q10_q11_sources_answers_and_mark_totals_are_reconciled():
    problems = {p.problem_id: p for p in load_year_questions(2024, paper="P1")}
    expected = {
        "2024_P1_Q10.1": "t = 3; s'(3) = 27",
        "2024_P1_Q10.2": "s(t) = -t^3+9t^2; s(6) = 108",
        "2024_P1_Q11.1": "2; 3;4;5; 6;9;11",
        "2024_P1_Q11.2": "7/20 = 0.35",
        "2024_P1_Q11.3": "not independent",
    }
    assert set(expected).issubset(problems)
    assert {qid: problems[qid].expected_answer for qid in expected} == expected
    assert "s'(t)=-3t^2+18t" in problems["2024_P1_Q10.1"].prompt
    assert "s'(t)=-3t^2+18t" in problems["2024_P1_Q10.2"].prompt
    assert "M and T but not G=5" in problems["2024_P1_Q11.1"].prompt
    assert (ROOT / "data/processed/diagrams/pages/2024_P1_p08.png").is_file()
    assert (ROOT / "data/processed/diagrams/pages/2024_P1_p09.png").is_file()
    assert (ROOT / "data/raw/memos/2024_nov_p1_memo_maths.pdf").is_file()
    marks = load_steps(ROOT / "data/processed/memo_step_marks/memo_step_marks_2024_P1.csv")
    assert [sum(s["marks"] for s in marks[qid]) for qid in expected] == [3, 5, 3, 2, 4]
    q10 = json.loads((ROOT / "data/processed/tutor/playbooks/2024_P1_Q10.json").read_text(encoding="utf-8"))
    q11 = json.loads((ROOT / "data/processed/tutor/playbooks/2024_P1_Q11.json").read_text(encoding="utf-8"))
    assert set(q10["subquestions"]) == {"10.1", "10.2"}
    assert set(q11["subquestions"]) == {"11.1", "11.2", "11.3"}
    assert q11["subquestions"]["11.1"]["diagram_status"] == "required"


def test_original_q10_and_q11_arithmetic_recomputes_independently():
    # The speed v(t)=-3t^2+18t is a concave quadratic with vertex t=3.
    t_vertex = 18 / (2 * 3)
    max_speed = -3 * t_vertex**2 + 18 * t_vertex
    # Integrating v over [0,6] gives the distance travelled.
    distance = (-6**3 / 1 + 9 * 6**2) - 0
    assert t_vertex == 3 and max_speed == 27 and distance == 108

    mt_only, mg_only, tg_only, t_only = 5, 4, 3, 6
    triple = 16 - mt_only - tg_only - t_only
    m_only = 22 - mt_only - mg_only - triple
    g_only = 18 - mg_only - tg_only - triple
    regions = [m_only, t_only, g_only, mt_only, mg_only, tg_only, triple]
    population = sum(regions)
    assert regions == [11, 6, 9, 5, 4, 3, 2]
    assert population == 40
    assert (mt_only + mg_only + tg_only + triple) / population == 0.35
    product = Fraction(22, 40) * Fraction(16, 40)
    intersection = Fraction(mt_only + triple, population)
    assert product == Fraction(11, 50)
    assert intersection == Fraction(7, 40)
    assert product != intersection


def test_q10_q11_specific_diagnoses_need_visible_supported_working():
    problems = {p.problem_id: p for p in load_year_questions(2024, paper="P1")}
    supported = [
        ("2024_P1_Q10.1", ["s'(t)=0 gives t=0 or t=6", "Maximum speed occurs at t=6"], "M_2024_P1_Q10_MAX_SPEED_STOP_TIME"),
        ("2024_P1_Q10.2", ["maximum speed=27 km/h", "distance=maximum speed*6"], "M_2024_P1_Q10_MAX_SPEED_AS_DISTANCE"),
        ("2024_P1_Q11.1", ["MT only=5", "MTG=5"], "M_2024_P1_Q11_PAIR_ONLY_AS_TRIPLE"),
        ("2024_P1_Q11.2", ["pair-only total=12", "P(at least two)=12/40"], "M_2024_P1_Q11_OMIT_TRIPLE_FOR_AT_LEAST_TWO"),
        ("2024_P1_Q11.3", ["MT only=5", "P(M and T)=5/40"], "M_2024_P1_Q11_PAIR_ONLY_FOR_INTERSECTION"),
    ]
    for qid, lines, expected_id in supported:
        problem = problems[qid]
        result = diagnose(problem.skill_id, ";".join(lines), problem.expected_answer,
                          prompt=problem.prompt, question_id=qid, learner_lines=lines)
        assert result.misconception_id == expected_id, (qid, result)

    controls = [
        ("2024_P1_Q10.1", ["-6t+18=0", "t=3", "s'(3)=27"]),
        ("2024_P1_Q10.2", ["t=0 or t=6", "s(t)=-t^3+9t^2", "s(6)=108"]),
        ("2024_P1_Q11.1", ["MTG=2", "MT only=5; MG only=4; TG only=3", "M only=11; T only=6; G only=9"]),
        ("2024_P1_Q11.2", ["14=5+4+3+2", "14/40=7/20"]),
        ("2024_P1_Q11.3", ["P(M)P(T)=11/50", "P(M and T)=7/40", "not independent"]),
    ]
    for qid, lines in controls:
        problem = problems[qid]
        result = diagnose(problem.skill_id, ";".join(lines), problem.expected_answer,
                          prompt=problem.prompt, question_id=qid, learner_lines=lines)
        assert result.misconception_id is None, (qid, result)
    for qid, _, _ in supported:
        problem = problems[qid]
        result = diagnose(problem.skill_id, "wrong final only", problem.expected_answer,
                          prompt=problem.prompt, question_id=qid, learner_lines=["wrong final only"])
        assert result.misconception_id is None, (qid, result)


def test_all_q10_q11_linked_variant_packages_are_exact_and_verified():
    problems = {p.problem_id: p for p in load_year_questions(2024, paper="P1")}
    set_ids = {"10": [], "11": []}
    for sub in ("10.1", "10.2", "11.1", "11.2", "11.3"):
        payload = json.loads((ROOT / "data/processed/tutor/variant_pools" / f"2024_P1_Q{sub}_pool.json").read_text(encoding="utf-8"))
        variants = payload["variants"]
        assert len(variants) == 30
        assert len({v["variant_question"] for v in variants}) == 30
        set_ids[sub.split(".")[0]].append({v["variant_set_id"] for v in variants})
        for variant in variants:
            assert variant["source_year"] == 2024 and variant["source_paper"] == "P1"
            assert variant["source_question_id"] == f"2024_P1_Q{sub.split('.')[0]}"
            assert variant["source_subquestion"] == sub
            assert variant["skill_id"] == problems[f"2024_P1_Q{sub}"].skill_id
            result = _validate_variant_package(
                variant, year=2024, paper="P1", subquestion=sub,
                path_year=2024, path_paper="P1", problem=problems[f"2024_P1_Q{sub}"],
            )
            assert result["identity_status"] == "YEAR_SCOPED_BY_FILENAME"
            assert result["mathematics"]["status"] == "VALIDATED", (sub, variant["variant_id"], result["mathematics"])
            assert result["tutor_answer_comparator_status"] == "PASS"
            assert result["demonstration_status"] == "VALIDATED"
            assert result["marking_status"] == "VALIDATED"
    assert all(group == set_ids["10"][0] for group in set_ids["10"])
    assert all(group == set_ids["11"][0] for group in set_ids["11"])


def test_each_q10_q11_variant_runs_synthetic_diagnosis_teaching_and_followup():
    subs = {"10.1", "10.2", "11.1", "11.2", "11.3"}
    with tempfile.TemporaryDirectory(prefix="methodmarker-s7-q10-q11-") as temp_dir:
        store = open_store(Path(temp_dir) / "synthetic.sqlite")
        try:
            report = _run_exact_variant_scenarios(2024, "P1", store, only_subquestions=subs)
            assert report["failure_count"] == 0, report["failures"][:5]
            assert report["scenario_count"] == 900
            assert report["counts"]["variant_teaching_delivered_and_linked"] == 150
            assert report["counts"]["variant_teaching_probes_correct"] == 150
            for sub in subs:
                row = report["per_question"][f"2024_P1_Q{sub}"]
                assert row["correct_answers_accepted"] == 30
                assert row["valid_alternatives_accepted"] == 30
                assert row["valid_alternative_full_marks"] == 30
                assert row["partial_method_below_full"] == 30
                assert row["supported_misconceptions_recognized"] == 30
                assert row["unsupported_work_not_misdiagnosed"] >= 60
                assert row["variant_teaching_delivered_and_linked"] == 30
                assert row["variant_teaching_probes_correct"] == 30
            attempts = store.conn.execute("SELECT attempt_id FROM attempt").fetchall()
            assert len(attempts) == 900
            assert all(store.get_attempt_provenance(row[0]) == "synthetic" for row in attempts)
        finally:
            store.close()


def test_actual_cli_delivers_q10_q11_specific_teaching_probe_and_variant_retry():
    target = {f"2024_P1_Q{sub}" for sub in ("10.1", "10.2", "11.1", "11.2", "11.3")}
    report = _run_cli_objective_smokes([2024], "P1", only_question_ids=target)
    cases = {row["question_id"]: row for row in report["cases"]}
    assert set(cases) == target
    assert all(row["status"] == "PASS" for row in cases.values()), cases
    assert all(row["attempt_link_matches"] and row["version_hash_present"] and row["probe_correct"] for row in cases.values())
    assert all(row["retry_status"] == "PASS" and row["variant_attempt_provenance"] == ["synthetic"] for row in cases.values())
