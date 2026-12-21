import json
import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from src.tutor import teaching_objectives
from src.tutor.diagnosis import diagnose
from src.tutor.drill import (
    _analogue_to_problem,
    _load_pool_for_anchor,
    record_teaching_objective_delivery,
)
from src.tutor.math_grader import grade
from src.tutor.question_loader import load_template_for, load_year_questions
from src.tutor.step_grader import grade_steps, grade_steps_inline
from src.tutor.template_jitter import jitter_template
from src.tutor.variants_2024_p1_q2 import generate_pools


DATA = ROOT / "data" / "processed" / "tutor"
EXPECTED_SKILLS = {
    "2024_P1_Q2.1.1": "sequences.ap.sum",
    "2024_P1_Q2.1.2": "sequences.ap.sum",
    "2024_P1_Q2.2.1": "sequences.quadratic.difference",
    "2024_P1_Q2.2.2": "sequences.quadratic.general",
}


def test_official_question_loader_uses_correct_2024_q2_text_and_skills():
    problems = {
        problem.problem_id: problem
        for problem in load_year_questions(2024, paper="P1")
        if problem.problem_id in EXPECTED_SKILLS
    }
    assert set(problems) == set(EXPECTED_SKILLS)
    assert {qid: problem.skill_id for qid, problem in problems.items()} == EXPECTED_SKILLS
    assert "first term of an arithmetic series is 7" in problems["2024_P1_Q2.1.1"].prompt
    assert "20 terms" in problems["2024_P1_Q2.1.1"].prompt
    assert "sum of the terms added" in problems["2024_P1_Q2.1.2"].prompt
    assert "T_99" in problems["2024_P1_Q2.2.1"].prompt
    assert "T_98" in problems["2024_P1_Q2.2.1"].prompt
    assert "T_91" not in problems["2024_P1_Q2.2.1"].prompt
    assert problems["2024_P1_Q2.1.1"].expected_answer == "S_20 = 1090"
    assert problems["2024_P1_Q2.1.2"].expected_answer == "S = 13 310"
    assert problems["2024_P1_Q2.2.1"].expected_answer == "T_98 = 9437"
    assert problems["2024_P1_Q2.2.2"].expected_answer == "T_n = n^2 - 2n + 29"


def test_exact_question_template_jitters_to_official_answers_and_marks():
    template = load_template_for("2024_P1_Q2.1.1")
    filled = jitter_template(template, seed=20241124)
    by_subquestion = {part["n"]: part for part in filled["subquestions"]}
    assert filled["total_marks"] == 14
    assert by_subquestion["2.1.1"]["expected"] == "S_20 = 1090"
    assert by_subquestion["2.1.2"]["marks"] == 4
    assert "first term 7" in by_subquestion["2.1.2"]["prompt"]
    assert "common difference 5" in by_subquestion["2.1.2"]["prompt"]
    assert "13310" in by_subquestion["2.1.2"]["expected"]
    assert by_subquestion["2.2.1"]["expected"] == "T_98 = 9437"
    assert by_subquestion["2.2.1"]["marks"] == 3
    assert by_subquestion["2.2.2"]["expected"] == "T_n = n^2 - 2n + 29"
    assert by_subquestion["2.2.2"]["marks"] == 5
    assert "first differences of a quadratic pattern are 1; 3; 5" in by_subquestion["2.2.2"]["prompt"]
    assert [part["skill_id"] for part in filled["subquestions"]] == list(EXPECTED_SKILLS.values())


def test_question_specific_playbook_matches_official_answers_and_has_no_diagrams():
    playbook = json.loads((DATA / "playbooks" / "2024_P1_Q2.json").read_text(encoding="utf-8"))
    assert playbook["question_id"] == "2024_P1_Q2"
    assert playbook["question_version"] == "2024-11-P1-Q2-v1"
    assert set(playbook["subquestions"]) == {"2.1.1", "2.1.2", "2.2.1", "2.2.2"}
    assert {key: value["skill_id"] for key, value in playbook["subquestions"].items()} == {
        "2.1.1": EXPECTED_SKILLS["2024_P1_Q2.1.1"],
        "2.1.2": EXPECTED_SKILLS["2024_P1_Q2.1.2"],
        "2.2.1": EXPECTED_SKILLS["2024_P1_Q2.2.1"],
        "2.2.2": EXPECTED_SKILLS["2024_P1_Q2.2.2"],
    }
    expected = {
        "2.1.1": "S_20 = 1090",
        "2.1.2": ("sum from n=21 to 75 of (5n+2) = 13310", "sum from k=1 to 55 of (5k+102) = 13310"),
        "2.2.1": "T_98 = 9437",
        "2.2.2": "T_n = n^2 - 2n + 29",
    }
    for subquestion, entry in playbook["subquestions"].items():
        assert entry["diagram_status"] == "not_required"
        assert entry["paper_reads"]
        assert entry["demonstration"]
        assert entry["answer_book_layout"]
        assert entry["memo_marks"]
        if subquestion == "2.1.2":
            assert all(form in entry["demonstration"] for form in expected[subquestion])
            assert len(entry["memo_marks"]) == 4
        else:
            assert expected[subquestion] in entry["expected"]
            assert len(entry["memo_marks"]) == {"2.1.1": 2, "2.2.1": 3, "2.2.2": 5}[subquestion]
        assert "DBE says" not in entry["fatal_error"]


def test_both_official_sigma_methods_receive_all_four_marks():
    method_a = [
        "T_n=5n+2",
        "S75-S20=14400-1090",
        "sum from n=21 to 75 of (5n+2)",
        "13310",
    ]
    method_b = [
        "T_n=5n+2",
        "S75-S20=14400-1090",
        "sum from k=1 to 55 of (5k+102)",
        "13310",
    ]
    for working in (method_a, method_b):
        result = grade_steps("2024_P1_Q2.1.2", working)
        assert result["awarded_marks"] == 4
        assert result["total_marks"] == 4


def test_official_answers_and_partial_work_are_graded():
    assert grade("1090", "S_20=1090").kind.value == "match"
    q1 = grade_steps("2024_P1_Q2.1.1", ["S20=20/2[2(7)+(20-1)(5)]", "S20=1090"])
    assert q1["awarded_marks"] == 2 and q1["total_marks"] == 2
    q21_partial = grade_steps("2024_P1_Q2.2.1", ["=2(98)-1=195", "T98=9632-195"])
    assert q21_partial["awarded_marks"] == 2 and q21_partial["total_marks"] == 3
    q21_full = grade_steps("2024_P1_Q2.2.1", [
        "=2(98)-1=195", "T98=9632-195", "T98=9437"
    ])
    assert q21_full["awarded_marks"] == 3
    q22 = grade_steps("2024_P1_Q2.2.2", [
        "second difference=2", "2a=2", "a=1", "b=-2", "c=29",
        "Tn=n^2-2n+29",
    ])
    assert q22["awarded_marks"] == 5 and q22["total_marks"] == 5


def test_q2_specific_diagnosis_requires_explicit_supporting_working():
    teaching_objectives._CACHE = None
    cases = [
        (
            "2024_P1_Q2.1.1", "S_20=1090", "The first term ... calculate the sum.",
            ["T_20=7+19(5)=102", "T_20=102"], "M_SEQ_TERM_VS_SUM",
        ),
        (
            "2024_P1_Q2.1.2", "13310", "The first term of an arithmetic series is 7. The common difference is 5 and the original series contains 20 terms. The original series is extended to 75 terms.",
            ["T_75-T_20=398-102", "The difference is 296"], "M_SEQ_TERM_VS_SUM",
        ),
        (
            "2024_P1_Q2.1.2", "13310", "The first term of an arithmetic series is 7. The common difference is 5 and the original series contains 20 terms. The original series is extended to 75 terms.",
            ["sum_(k=1)^55(5k+2)=13310", "This uses 55 added terms"],
            "M_2024_P1_Q2_SIGMA_SHIFT",
        ),
        (
            "2024_P1_Q2.1.2", "13310", "The first term of an arithmetic series is 7. The common difference is 5 and the original series contains 20 terms. The original series is extended to 75 terms.",
            ["75-20-1=54", "There are 54 terms"], "M_SEQ_SIGMA_COUNT",
        ),
        (
            "2024_P1_Q2.2.1", "9437", "If T_99=9632, calculate T_98.",
            ["D_99=2(99)-1=197", "T_98=9632-197=9435"],
            "M_2024_P1_Q2_FIRST_DIFFERENCE_INDEX",
        ),
        (
            "2024_P1_Q2.2.2", "T_n=n^2-2n+29", "first differences 1;3;5; T_3=32",
            ["second difference=2", "2a=2", "a=2"], "M_SEQ_QUAD_SECOND_DIFF",
        ),
    ]
    for qid, answer, prompt, working, expected_mid in cases:
        result = diagnose(
            EXPECTED_SKILLS[qid], "\n".join(working), answer,
            prompt=prompt, question_id=qid, learner_lines=working,
        )
        assert result.misconception_id == expected_mid
    answer_only = diagnose(
        "sequences.ap.sum", "102", "1090", question_id="2024_P1_Q2.1.1",
        learner_lines=["102"],
    )
    assert answer_only.misconception_id != "M_SEQ_TERM_VS_SUM"
    expected_objectives = {
        ("M_SEQ_TERM_VS_SUM", "2024_P1_Q2.1.1"): "TO_2024_P1_Q2_21_1_TERM_SUM",
        ("M_SEQ_TERM_VS_SUM", "2024_P1_Q2.1.2"): "TO_2024_P1_Q2_21_2_TERM_SUM",
        ("M_2024_P1_Q2_SIGMA_SHIFT", "2024_P1_Q2.1.2"): "TO_2024_P1_Q2_21_2_SIGMA_SHIFT",
        ("M_SEQ_SIGMA_COUNT", "2024_P1_Q2.1.2"): "TO_2024_P1_Q2_21_2_SIGMA_COUNT",
        ("M_2024_P1_Q2_FIRST_DIFFERENCE_INDEX", "2024_P1_Q2.2.1"): "TO_2024_P1_Q2_22_1_DIFF_INDEX",
        ("M_SEQ_QUAD_SECOND_DIFF", "2024_P1_Q2.2.2"): "TO_2024_P1_Q2_22_2_SECOND_DIFF",
    }
    for (misconception_id, question_id), objective_id in expected_objectives.items():
        objective = teaching_objectives.find_for(misconception_id, question_id)
        assert objective["objective_id"] == objective_id
        assert objective["authoring_provenance"] == "educator_authored_hypothetical"
        assert objective["lesson"]["example"]["work"]
        assert objective["lesson"]["probe"]["expected"]


def test_scoped_teaching_wins_and_delivery_is_versioned_and_idempotent(tmp_path):
    teaching_objectives._CACHE = None
    objective = teaching_objectives.find_for(
        "M_SEQ_TERM_VS_SUM", question_id="2024_P1_Q2.1.1"
    )
    other_objective = teaching_objectives.find_for(
        "M_SEQ_TERM_VS_SUM", question_id="2024_P1_Q2.1.2"
    )
    assert objective["objective_id"] == "TO_2024_P1_Q2_21_1_TERM_SUM"
    assert other_objective["objective_id"] == "TO_2024_P1_Q2_21_2_TERM_SUM"
    assert objective["authoring_provenance"] == "educator_authored_hypothetical"
    assert objective["dbe_source"] is None

    from src.tutor.learner_store import open_store
    store = open_store(tmp_path / "brain-content-test.sqlite")
    try:
        store.load_learner("development-learner")
        session_id = store.start_session("development-learner", objective["skill_id"])
        attempt_id = store.save_attempt(
            session_id, "development-learner", objective["skill_id"],
            "T_20=102", "D_M_SEQ_TERM_VS_SUM", "M_SEQ_TERM_VS_SUM",
            None, "conceptual", question_id="2024_P1_Q2.1.1",
            provenance="development",
        )
        assert record_teaching_objective_delivery(
            store, attempt_id, objective, {"completed": False}
        ) is None
        outcome = teaching_objectives.teach(objective, probe_reader=lambda _prompt: "175")
        assert outcome["completed"] is True and outcome["probe_correct"] is True
        intervention_id = record_teaching_objective_delivery(
            store, attempt_id, objective, outcome
        )
        assert record_teaching_objective_delivery(
            store, attempt_id, objective, outcome
        ) == intervention_id
        rows = store.conn.execute(
            "SELECT intervention_id, question_id, context FROM intervention "
            "WHERE intervention_id=?", (intervention_id,),
        ).fetchall()
        assert len(rows) == 1
        context = json.loads(rows[0]["context"])
        assert rows[0]["question_id"] == "2024_P1_Q2.1.1"
        assert context["version"] == store.interventions.content_version(objective)
        assert context["version"].startswith("sha256:")
        assert context["objective_id"] == objective["objective_id"]
        assert context["post_teaching_assessment"]["correct"] is True
    finally:
        store.close()


def test_cli_question_flow_diagnoses_teaches_and_records_the_delivered_2024_lesson(tmp_path, monkeypatch):
    import scripts.cli_tutor as cli_tutor
    from src.tutor.learner_store import open_store
    from src.tutor.schemas import WorkingStep, WorkingSubmission

    problem = next(
        problem for problem in load_year_questions(2024, paper="P1")
        if problem.problem_id == "2024_P1_Q2.1.1"
    )
    from src.tutor.schema_migrations import apply_schema_migrations
    store = open_store(tmp_path / "cli-q2-evidence.sqlite")
    apply_schema_migrations(store.db_path)
    submissions = iter((
        WorkingSubmission(
            steps=[
                WorkingStep(index=1, raw_text="T_20=7+19(5)=102"),
                WorkingStep(index=2, raw_text="T_20=102"),
            ],
            final_answer="102",
        ),
    ))
    delivered_objectives = []
    original_teach = teaching_objectives.teach

    def teach_with_development_probe(objective):
        delivered_objectives.append(objective["objective_id"])
        return original_teach(objective, probe_reader=lambda _prompt: "175")

    cli_inputs = iter(("skip", "2"))
    monkeypatch.setattr(cli_tutor, "collect_working", lambda *_args, **_kwargs: next(submissions))
    monkeypatch.setattr(cli_tutor, "_show_dependencies", lambda *_args, **_kwargs: True)
    monkeypatch.setattr(teaching_objectives, "teach", teach_with_development_probe)
    monkeypatch.setattr("builtins.input", lambda *_args: next(cli_inputs))
    try:
        store.load_learner("development-learner")
        result = cli_tutor._run_single_anchor(
            None, store, "development-learner", store.start_session(
                "development-learner", problem.skill_id
            ), problem, None, skip_diagram=True, skip_dependencies=True,
        )
        assert result == "NEXT"
        assert delivered_objectives == ["TO_2024_P1_Q2_21_1_TERM_SUM"]
        attempt_rows = store.conn.execute(
            "SELECT attempt_id, question_id, misconception_id FROM attempt "
            "WHERE learner_id=? ORDER BY timestamp",
            ("development-learner",),
        ).fetchall()
        assert len(attempt_rows) == 1
        first_attempt = attempt_rows[0]
        assert first_attempt["question_id"] == "2024_P1_Q2.1.1"
        assert first_attempt["misconception_id"] == "M_SEQ_TERM_VS_SUM"
        interventions = []
        for row in store.conn.execute("SELECT question_id, context FROM intervention"):
            context = json.loads(row["context"])
            if context.get("attempt_id") == first_attempt["attempt_id"]:
                interventions.append((row["question_id"], context))
        assert len(interventions) == 2  # the displayed playbook and delivered objective
        objective_delivery = next(
            (qid, context) for qid, context in interventions
            if context.get("objective_id") == "TO_2024_P1_Q2_21_1_TERM_SUM"
        )
        assert objective_delivery[0] == "2024_P1_Q2.1.1"
        assert objective_delivery[1]["version"].startswith("sha256:")
        assert objective_delivery[1]["post_teaching_assessment"]["correct"] is True
    finally:
        store.close()


def test_variant_pools_are_30_correct_and_question_scoped():
    pools = generate_pools(count=30)
    assert set(pools) == {"2.1.1", "2.1.2", "2.2.1", "2.2.2"}
    for subquestion, items in pools.items():
        assert len(items) == 30
        assert len({item["variant_id"] for item in items}) == 30
        assert len({item["variant_question"] for item in items}) == 30
        assert all(item["source_question_id"] == "2024_P1_Q2" for item in items)
        assert all(item["source_year"] == 2024 and item["source_paper"] == "P1" for item in items)
        assert all(item["source_subquestion"] == subquestion for item in items)
        assert all(item["diagram_status"] == "not_required" for item in items)
        for item in items:
            marked = grade_steps_inline(item["step_scheme"], item["demonstration"].splitlines())
            assert marked["awarded_marks"] == marked["total_marks"], item["variant_id"]

    for item in pools["2.1.1"]:
        p = item["parameters"]
        assert int(item["expected_answer"].split("=")[-1]) == p["n"] * (2*p["a"] + (p["n"]-1)*p["d"]) // 2

    for item in pools["2.1.2"]:
        p = item["parameters"]
        expected = (p["extended_sum"] - p["original_sum"])
        assert int(item["expected_answer"]) == expected
        assert f"sum from n={p['original_terms']+1} to {p['extended_terms']}" in item["demonstration"]
        assert f"sum from k=1 to {p['added_terms']}" in item["demonstration"]
        assert len([s for s in item["step_scheme"] if s["method_group"] == "A"]) == 4
        assert len([s for s in item["step_scheme"] if s["method_group"] == "B"]) == 4
        sum_original_index = sum(
            p["d"]*n + p["a"]-p["d"]
            for n in range(p["original_terms"]+1, p["extended_terms"]+1)
        )
        sum_shifted_index = sum(
            p["d"]*k + p["a"]+(p["original_terms"]-1)*p["d"]
            for k in range(1, p["added_terms"]+1)
        )
        assert sum_original_index == sum_shifted_index == expected
        for group in ("A", "B"):
            group_scheme = [
                step for step in item["step_scheme"]
                if step["method_group"] == group
            ]
            marked = grade_steps_inline(group_scheme, item["demonstration"].splitlines())
            assert marked["awarded_marks"] == marked["total_marks"] == 4

    for item in pools["2.2.1"]:
        p = item["parameters"]
        assert p["difference"] == 2*p["target_index"]-1
        assert p["given_term"]-p["difference"] == p["target_term"]
        assert p["given_term"] == p["term_index"]**2 - 2*p["term_index"] + p["constant"]
        assert p["target_term"] == p["target_index"]**2 - 2*p["target_index"] + p["constant"]
        assert len([step for step in item["step_scheme"] if step["method_group"] == "A"]) == 3
        assert len([step for step in item["step_scheme"] if step["method_group"] == "B"]) == 3

    for item in pools["2.2.2"]:
        p = item["parameters"]
        assert p["second_difference"] == 2*p["a"] == 2
        assert 3*p["a"]+p["b"] == p["first_difference"]
        assert 9*p["a"]+3*p["b"]+p["c"] == p["third_term"]
        assert len([step for step in item["step_scheme"] if step["method_group"] == "A"]) == 5
        assert len([step for step in item["step_scheme"] if step["method_group"] == "B"]) == 5

    shifted_item = pools["2.1.2"][0]
    shifted_problem = _analogue_to_problem(
        shifted_item, "sequences.ap.sum", shifted_item["skill_id"]
    )
    p = shifted_item["parameters"]
    wrong_shift_work = [
        f"sum_(k=1)^{p['added_terms']}({p['d']}k+{p['a']-p['d']})",
        "0",
    ]
    shifted_diagnosis = diagnose(
        shifted_problem.skill_id, "\n".join(wrong_shift_work),
        shifted_problem.expected_answer, prompt=shifted_problem.prompt,
        question_id=shifted_problem.problem_id, learner_lines=wrong_shift_work,
    )
    assert shifted_diagnosis.misconception_id == "M_2024_P1_Q2_SIGMA_SHIFT"

    difference_item = pools["2.2.1"][0]
    difference_problem = _analogue_to_problem(
        difference_item, "sequences.quadratic.difference", difference_item["skill_id"]
    )
    p = difference_item["parameters"]
    wrong_difference = 2*p["term_index"]-1
    wrong_index_work = [
        f"D_{p['term_index']}=2({p['term_index']})-1={wrong_difference}",
        f"T_{p['target_index']}={p['given_term']}-{wrong_difference}",
    ]
    difference_diagnosis = diagnose(
        difference_problem.skill_id, "\n".join(wrong_index_work),
        difference_problem.expected_answer, prompt=difference_problem.prompt,
        question_id=difference_problem.problem_id, learner_lines=wrong_index_work,
    )
    assert difference_diagnosis.misconception_id == "M_2024_P1_Q2_FIRST_DIFFERENCE_INDEX"


def test_runtime_selects_exact_year_and_subquestion_pools_only(monkeypatch, tmp_path, capsys):
    pool_dir = DATA / "variant_pools"
    for question_id, skill_id in EXPECTED_SKILLS.items():
        subquestion = "2." + question_id.split("Q2.", 1)[1]
        anchor = type("Anchor", (), {
            "problem_id": question_id,
            "skill_id": skill_id,
        })()
        pool = _load_pool_for_anchor(anchor, "generic-sequence-pool")
        assert len(pool) == 30
        assert all(item["source_subquestion"] == subquestion for item in pool)
        variant = _analogue_to_problem(pool[0], "generic-sequence-pool", skill_id)
        assert variant.problem_id.startswith(f"drill_2024_P1_Q2.{subquestion[2:]}_")
        assert pool[0]["variant_id"].startswith(f"2024_P1_Q2.{subquestion[2:]}:")
        assert variant.skill_id == skill_id
        assert variant.expected_answer

    import scripts.cli_tutor as cli_tutor
    anchor = type("Anchor", (), {
        "problem_id": "2024_P1_Q2.1.2", "skill_id": EXPECTED_SKILLS["2024_P1_Q2.1.2"]
    })()
    selected = cli_tutor._load_variant_pool_for_problem(anchor)
    assert len(selected) == 30
    assert all(item["source_question_id"] == "2024_P1_Q2" for item in selected)
    assert all(item["source_subquestion"] == "2.1.2" for item in selected)

    displayed = cli_tutor._show_playbook_if_available(anchor)
    capsys.readouterr()
    assert displayed["playbook"]["question_id"] == "2024_P1_Q2.1.2"
    assert "source_year" not in displayed["playbook"]
    assert "Method A" in displayed["example_demonstration"]
    assert "Method B" in displayed["example_demonstration"]
    other_year_anchor = type("Anchor", (), {
        "problem_id": "2023_P1_Q2.1.1", "skill_id": "sequences.ap.sum"
    })()
    assert cli_tutor._show_playbook_if_available(other_year_anchor) is False
    capsys.readouterr()

    other_pool_dir = tmp_path / "data" / "processed" / "tutor" / "variant_pools"
    other_pool_dir.mkdir(parents=True)
    (other_pool_dir / "2.1.2_pool.json").write_text(
        json.dumps([{"source_year": 2023, "source_question_id": "2023_P1_Q2"}]),
        encoding="utf-8",
    )
    monkeypatch.setattr(cli_tutor, "ROOT", tmp_path)
    assert cli_tutor._load_variant_pool_for_problem(anchor) == []

    monkeypatch.setattr("src.tutor.drill.ROOT", tmp_path)
    monkeypatch.setattr("src.tutor.drill._load_pool", lambda _template: pytest.fail("generic pool fallback"))
    missing_anchor = type("Anchor", (), {
        "problem_id": "2024_P1_Q2.1.2", "skill_id": EXPECTED_SKILLS["2024_P1_Q2.1.2"]
    })()
    assert _load_pool_for_anchor(missing_anchor, "generic-sequence-pool") == []

