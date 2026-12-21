"""Behavioural tests use actual approved variant content; no authorization bypass."""
import json

from scripts import cli_tutor
from src.tutor import teaching_objectives
from src.tutor.learner_store import open_production_store
from src.tutor.question_loader import load_year_questions
from src.tutor.variant_assessment import assess_variant
from src.tutor.whole_paper_quality_gate import create_fresh_database
from src.tutor.schemas import WorkingStep, WorkingSubmission


def _question(qid):
    year, paper, _ = qid.split("_", 2)
    return next(p for p in load_year_questions(int(year), paper=paper) if p.problem_id == qid)


def _approved(qid):
    problem = _question(qid)
    pool = cli_tutor._load_variant_pool_for_problem(problem)
    assert pool, qid
    return problem, pool


def _store(tmp_path, problem):
    db = tmp_path / "synthetic.sqlite"
    create_fresh_database(db)
    store = open_production_store(db)
    store.load_learner("synthetic")
    store.start_session("synthetic", problem.skill_id, session_id="session")
    return store


def test_variant_misconception_requires_variant_prompt_and_working():
    # Approved Q3.2 explicitly uses radius-versus-area-ratio evidence.
    problem, pool = _approved("2024_P1_Q3.2")
    item = pool[0]
    fixture = item["misconception_examples"][0]
    result = assess_variant(problem, item, fixture["working"])
    assert result.diagnosis.misconception_id == fixture["expected_misconception_id"]
    assert result.status == "MISCONCEPTION_EVIDENCED"
    assert not result.method_complete
    assert not result.may_return_to_anchor
    # A bare wrong number cannot prove this method misconception.
    assert assess_variant(problem, item, ["9"]).diagnosis.misconception_id is None
    assert assess_variant(problem, item, ["I don't know yet"]).diagnosis.misconception_id is None
    # A complete alternative route is as eligible for marks as the standard route.
    alternative = assess_variant(problem, item, item["alternative_working"])
    assert alternative.method_complete, alternative
    assert alternative.diagnosis.misconception_id is None
    bare = assess_variant(problem, item, [item["expected_answer"]])
    assert bare.answer_correct and bare.status == "CORRECT_ANSWER_INCOMPLETE_METHOD"
    assert not bare.method_complete and bare.diagnosis.misconception_id is None


def test_same_runtime_assessment_persists_exact_rule_and_delivers_probe(tmp_path, monkeypatch, capsys):
    problem, pool = _approved("2024_P1_Q3.2")
    item = pool[0]
    fixture = item["misconception_examples"][0]
    expected_mid = fixture["expected_misconception_id"]
    objective = teaching_objectives.find_for(expected_mid, problem.problem_id)
    monkeypatch.setattr("builtins.input", lambda _: objective["lesson"]["probe"]["expected"])
    store = _store(tmp_path, problem)
    try:
        result, attempt_id = cli_tutor._assess_and_record_variant(
            store, "synthetic", "session", problem, item, fixture["working"], source_provenance="synthetic"
        )
        cli_tutor._deliver_variant_feedback(store, attempt_id, problem, item, result)
        row = store.conn.execute("SELECT misconception_id, diagnosis_rule_id, evidence_json, error_type FROM attempt WHERE attempt_id=?", (attempt_id,)).fetchone()
        assert row[0] == expected_mid and row[1] == result.diagnosis.rule_id
        assert row[3] == result.diagnosis.error_type.value
        ev = json.loads(row[2])
        assert ev["raw"]["source_question"] == problem.problem_id
        assert ev["raw"]["learner_lines"] == fixture["working"]
        assert ev["variant_identity"]["variant_id"] == item["variant_id"]
        assert ev["variant_identity"]["prompt_snapshot"] == item["variant_question"]
        assert ev["variant_identity"]["independent_assessment"] is False
        assert ev["intervention_selection"]["provenance"] == "n08_backed"
        assert ev["intervention_selection"]["n08_intervention_id"] is not None
        assert ev["interpretation"]["full_method"] is False
        deliveries = [json.loads(row[0]) for row in store.conn.execute("SELECT context FROM intervention")]
        assert len(deliveries) == 1
        delivery = deliveries[0]
        assert delivery["attempt_id"] == attempt_id
        assert delivery["objective_id"] == objective["objective_id"]
        assert delivery["post_teaching_assessment"]["correct"] is True
        assert objective["lesson"]["concept"] in capsys.readouterr().out
    finally:
        store.close()


def test_five_optional_practice_items_are_actually_graded_and_persisted(tmp_path, monkeypatch, capsys):
    problem, pool = _approved("2024_P1_Q3.2")
    selected = pool[:5]
    monkeypatch.setattr("random.sample", lambda items, n: items[:n])
    submits = iter(selected)
    def collect(*args, **kwargs):
        item = next(submits)
        lines = item["demonstration"].splitlines()
        return WorkingSubmission(steps=[WorkingStep(index=i, raw_text=line) for i,line in enumerate(lines,1)], source="synthetic", final_answer=lines[-1])
    monkeypatch.setattr(cli_tutor, "collect_working", collect)
    store = _store(tmp_path, problem)
    try:
        cli_tutor._run_optional_variant_practice(store, "synthetic", "session", problem, source_provenance="synthetic")
        rows = [json.loads(row[0]) for row in store.conn.execute("SELECT evidence_json FROM attempt ORDER BY rowid")]
        assert len(rows) == 5
        assert len({row["variant_identity"]["variant_id"] for row in rows}) == 5
        assert all(row["interpretation"]["full_method"] and row["diagnosis"]["misconception_id"] is None for row in rows)
        assert all(row["variant_identity"]["independent_assessment"] is False for row in rows)
        assert capsys.readouterr().out.count("method earns full marks") == 5
    finally:
        store.close()


def test_blocked_pool_remains_unavailable_to_optional_practice(tmp_path, capsys):
    problem = _question("2024_P1_Q3.3")
    assert cli_tutor._load_variant_pool_for_problem(problem) == []
    store = _store(tmp_path, problem)
    try:
        cli_tutor._run_optional_variant_practice(store, "synthetic", "session", problem, source_provenance="synthetic")
        assert store.conn.execute("SELECT COUNT(*) FROM attempt").fetchone()[0] == 0
        assert "No validated variants" in capsys.readouterr().out
    finally:
        store.close()


def test_real_automatic_retry_teaches_variant_error_and_records_full_retry(tmp_path, monkeypatch, capsys):
    import random
    from src.tutor.whole_paper_quality_gate import _objective_smoke_cases
    from src.tutor.step_grader import load_steps

    problem, pool = _approved("2024_P1_Q3.2")
    item = pool[0]
    fixture = item["misconception_examples"][0]
    mid = fixture["expected_misconception_id"]
    objective = teaching_objectives.find_for(mid, problem.problem_id)
    probe = objective["lesson"]["probe"]["expected"]
    anchor_lines = next(lines for _,qid,lines,_ in _objective_smoke_cases() if qid == problem.problem_id)
    rubric = load_steps(question_id=problem.problem_id)[problem.problem_id]
    group = rubric[0].get("method_group", "A")
    anchor_correct = [step["forms"][0] for step in rubric if step.get("method_group", "A") == group]
    if anchor_correct[-1] != problem.expected_answer:
        anchor_correct.append(problem.expected_answer)
    def submission(lines):
        return WorkingSubmission(steps=[WorkingStep(index=i, raw_text=line) for i,line in enumerate(lines,1)], source="synthetic", final_answer=lines[-1])
    original_inputs = iter([submission(anchor_lines), submission(anchor_correct)])
    monkeypatch.setattr(cli_tutor, "collect_working", lambda *args, **kwargs: next(original_inputs))
    monkeypatch.setattr(random, "choice", lambda seq: seq[0])
    monkeypatch.setattr(cli_tutor, "_PLAN_RUNNER_OK", False)
    # Original teaching probe, wrong variant method, variant probe, a full
    # demonstration on retry, then decline additional practice.
    inputs = iter([probe, *fixture["working"], "done", probe, *item["demonstration"].splitlines(), "done", "3"])
    monkeypatch.setattr("builtins.input", lambda _: next(inputs))
    store = _store(tmp_path, problem)
    try:
        cli_tutor._run_single_anchor(None, store, "synthetic", "session", problem, None,
                                    skip_diagram=True, skip_dependencies=True, source_provenance="synthetic")
        rows = store.conn.execute("SELECT attempt_id, misconception_id, evidence_json FROM attempt WHERE question_id LIKE 'VAR_Q%' ORDER BY rowid").fetchall()
        assert len(rows) == 2
        assert rows[0][1] == mid and rows[1][1] is None
        assert json.loads(rows[1][2])["interpretation"]["full_method"] is True
        contexts = [json.loads(row[0]) for row in store.conn.execute("SELECT context FROM intervention")]
        delivered = [ctx for ctx in contexts if ctx["attempt_id"] == rows[0][0]]
        assert len(delivered) == 1
        assert delivered[0]["objective_id"] == objective["objective_id"]
        assert delivered[0]["post_teaching_assessment"]["correct"] is True
        assert all(store.get_attempt_provenance(row[0]) == "synthetic" for row in rows)
        output = capsys.readouterr().out
        assert "VARIANT PRACTICE" in output and "method earns full marks" in output
    finally:
        store.close()


def test_finance_amount_roles_registered_and_year_independent():
    from src.tutor.diagnosis import diagnose, reachable_misconception_ids
    from src.tutor.intervention_selector import select_intervention_with_source
    from types import SimpleNamespace

    source, items = _approved("2025_P1_Q7.1")
    mid = "M_FIN_AMOUNT_ROLE_SWAP"
    assert mid in reachable_misconception_ids()
    for item in items:
        example = next(ex for ex in item["misconception_examples"] if ex["expected_misconception_id"] == mid)
        source_result = assess_variant(source, item, example["working"])
        assert source_result.diagnosis.misconception_id == mid
        selected, origin = select_intervention_with_source(source_result.diagnosis)
        assert origin == "csv" and selected.n08_intervention_id == "N08_FIN_AMOUNT_ROLE_SWAP"
        future = SimpleNamespace(problem_id="2099_P1_Q3.4a", skill_id=source.skill_id)
        future_result = assess_variant(future, item, example["working"])
        assert future_result.diagnosis.misconception_id == mid
    # A correct role assignment with an incomplete/incorrect final line
    # does not establish an amount-role swap.
    prompt = "A holiday costs R40000 now and will increase by 7.8% per annum. What will it cost in 5 years?"
    correct_roles = ["P=40000", "A=58230.94", "Not yet finished"]
    for qid in (source.problem_id, "2099_P2_Q4.1a"):
        result = diagnose(source.skill_id, "\n".join(correct_roles), "A = R58230.94",
                          prompt=prompt, question_id=qid, learner_lines=correct_roles)
        assert result.misconception_id != mid
    # Roles cannot be inferred from a lone wrong final answer.
    assert diagnose(source.skill_id, "40001", "58230.94", prompt=prompt,
                    question_id="2099_P1_Q3.4a", learner_lines=["40001"]).misconception_id != mid


def test_portable_finance_lesson_preserves_source_and_uses_independent_numbers():
    from decimal import Decimal
    mid = "M_FIN_AMOUNT_ROLE_SWAP"
    source = teaching_objectives.find_for(mid, "2025_P1_Q7.1")
    portable = teaching_objectives.find_for(mid, "2099_P2_Q4.1a")
    assert source["objective_id"] == "TO_2025_P1_Q7_1_AMOUNT_ROLE_SWAP_V1"
    assert portable["objective_id"] == "TO_FIN_AMOUNT_ROLE_SWAP_PORTABLE_V1"
    assert portable.get("question_id") is None
    assert source["dbe_source"] == portable["dbe_source"]
    assert Decimal(3000) * Decimal("1.10")**2 == Decimal(3630)
    assert Decimal(5000) * Decimal("1.04") == Decimal(5200)
    outcome = teaching_objectives.teach(portable, probe_reader=lambda _: "R5200")
    assert outcome["probe_correct"] is True


def test_general_solution_abstains_on_nonmathematical_response_but_keeps_explicit_error():
    from src.tutor.diagnosis import diagnose
    skill = "trig.equation.general"
    expected = "x=45+180k, k in Z"
    for response in ("I don't know yet", "27", "not sure"):
        result = diagnose(skill, response, expected, prompt="Determine the general solution.",
                          question_id="2099_P2_Q7.4", learner_lines=[response])
        assert result.misconception_id != "M_TRIG_GENERAL_INCOMPLETE"
    result = diagnose(skill, "x=45", expected, prompt="Determine the general solution.",
                      question_id="2099_P2_Q7.4", learner_lines=["x=45"])
    assert result.misconception_id == "M_TRIG_GENERAL_INCOMPLETE"

def test_derivative_condition_is_intermediate_and_does_not_compile_as_python():
    import warnings
    problem, pool = _approved("2025_P1_Q9.2")
    item = pool[0]
    from src.tutor.whole_paper_quality_gate import _best_incomplete_response
    lines, _ = _best_incomplete_response(item["step_scheme"])
    assert "f''(x)<0" in lines
    with warnings.catch_warnings(record=True) as caught:
        warnings.simplefilter("always", SyntaxWarning)
        result = assess_variant(problem, item, lines)
    assert not [w for w in caught if issubclass(w.category, SyntaxWarning)]
    assert not result.method_complete and not result.answer_correct
    assert result.marking["awarded_marks"] < result.marking["total_marks"]
