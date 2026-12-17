from __future__ import annotations

import json
import tempfile
from pathlib import Path

from src.tutor.diagnosis import diagnose
from src.tutor.learner_store import open_store
from src.tutor.question_loader import load_year_questions
from src.tutor.step_grader import load_steps
from src.tutor.teaching_objectives import find_for
from src.tutor.whole_paper_quality_gate import ROOT, _run_cli_objective_smokes, _run_exact_variant_scenarios, _validate_variant_package


SUBS=("8.1","8.2.1","8.2.2")
MIDS={
    "8.1":("M_2025_P1_Q8_1_MISSING_H_DENOMINATOR","M_2025_P1_Q8_1_CHANGES_LINEAR_TO_QUADRATIC"),
    "8.2.1":("M_2025_P1_Q8_POWER_COEFFICIENT","M_2025_P1_Q8_POWER_EXPONENT_NOT_REDUCED"),
    "8.2.2":("M_2025_P1_Q8_2_2_INVALID_POWER_REWRITE",),
}


def test_q8_official_answers_and_memo_marks():
    problems={problem.problem_id:problem for problem in load_year_questions(2025,paper="P1")}
    assert problems["2025_P1_Q8.1"].expected_answer=="f'(x) = -2"
    assert problems["2025_P1_Q8.2.1"].expected_answer=="g'(x) = -12x^3 + 2"
    assert problems["2025_P1_Q8.2.2"].expected_answer=="dy/dx = 4x - 2x^(-3)"
    assert (ROOT/"data/processed/diagrams/pages/2025_P1_p08.png").is_file()
    assert (ROOT/"data/raw/memos/2025_nov_p1_memo_maths.pdf").is_file()
    rows=load_steps(ROOT/"data/processed/memo_step_marks/memo_step_marks_2025_P1.csv")
    groups={}
    assert {sub for sub in problems if sub.startswith("2025_P1_Q8.")} == {
        "2025_P1_Q8.1", "2025_P1_Q8.2.1", "2025_P1_Q8.2.2"
    }
    for sub in SUBS:
        grouped={}
        for row in rows[f"2025_P1_Q{sub}"]:
            grouped[row["method_group"]]=grouped.get(row["method_group"],0)+row["marks"]
        groups[sub]=max(grouped.values())
    assert [groups[sub] for sub in SUBS]==[4,2,4]
    assert {row["method_group"] for row in rows["2025_P1_Q8.1"]}=={"A","B"}
    playbook=json.loads((ROOT/"data/processed/tutor/playbooks/2025_P1_Q8.json").read_text(encoding="utf-8"))["subquestions"]
    assert set(playbook)=={"8.1","8.2.1","8.2.2"}
    assert playbook["8.1"]["expected_answer"]=="f'(x)=-2"
    assert playbook["8.2.1"]["teaching_objective_ids"]
    assert playbook["8.2.2"]["teaching_objective_ids"]


def test_q8_playbook_has_only_official_subquestions_and_source_provenance():
    path=ROOT/"data/processed/tutor/playbooks/2025_P1_Q8.json"
    playbook=json.loads(path.read_text(encoding="utf-8"))
    # The examination has 8.1, 8.2.1 and 8.2.2 only. A stale 8.2 entry
    # described a different derivative question and must not be selectable.
    assert set(playbook["subquestions"])=={"8.1","8.2.1","8.2.2"}
    assert playbook["question_id"]=="2025_P1_Q8"


def test_q8_documented_errors_and_correct_working_controls():
    problems={problem.problem_id:problem for problem in load_year_questions(2025,paper="P1")}
    supported={
        "8.1":[
            (["f(x+h)=-2(x+h)+3","f'(x)=lim [f(x+h)-f(x)]/x"],MIDS["8.1"][0]),
            (["f(x)=-2x+3","f(x+h)=-2(x+h)^2+3"],MIDS["8.1"][1]),
        ],
        "8.2.1":[
            (["d/dx(-3x^4)=-3x^3","g'(x)=-3x^3+2"],MIDS["8.2.1"][0]),
            (["d/dx(-3x^4)=-12x^4","g'(x)=-12x^4+2"],MIDS["8.2.1"][1]),
        ],
        "8.2.2":[(["y=(2x^4+1)/x^2","y=2x^4+x^-2"],MIDS["8.2.2"][0])],
    }
    correct={
        "8.1":["f'(x)=lim(h->0)[f(x+h)-f(x)]/h","f(x+h)=-2(x+h)+3","f(x+h)-f(x)=-2h","f'(x)=-2"],
        "8.2.1":["d/dx(-3x^4)=-12x^3","d/dx(2x)=2","g'(x)=-12x^3+2"],
        "8.2.2":["y=(2x^4+1)/x^2","y=2x^2+x^-2","dy/dx=4x-2x^-3"],
    }
    for sub in SUBS:
        problem=problems[f"2025_P1_Q{sub}"]
        for lines,mid in supported[sub]:
            result=diagnose(problem.skill_id,";".join(lines),problem.expected_answer,prompt=problem.prompt,question_id=problem.problem_id,learner_lines=lines)
            assert result.misconception_id==mid,(sub,mid,result)
            assert find_for(mid,question_id=problem.problem_id)
        result=diagnose(problem.skill_id,";".join(correct[sub]),problem.expected_answer,prompt=problem.prompt,question_id=problem.problem_id,learner_lines=correct[sub])
        assert result.misconception_id is None,(sub,result)
        assert diagnose(problem.skill_id,"wrong final only",problem.expected_answer,prompt=problem.prompt,question_id=problem.problem_id,learner_lines=["wrong final only"]).misconception_id is None


def test_q8_exact_pools_have_independent_derivative_and_marking_validation():
    problems={problem.problem_id:problem for problem in load_year_questions(2025,paper="P1")}
    for sub in SUBS:
        path=ROOT/"data/processed/tutor/variant_pools"/f"2025_P1_Q{sub}_pool.json"
        variants=json.loads(path.read_text(encoding="utf-8"))["variants"]
        assert len(variants)==30 and len({item["variant_question"] for item in variants})==30
        problem=problems[f"2025_P1_Q{sub}"]
        for item in variants:
            assert item["source_year"]==2025 and item["source_paper"]=="P1"
            assert item["source_question_id"]=="2025_P1_Q8" and item["source_subquestion"]==sub
            assert item["skill_id"]==problem.skill_id
            result=_validate_variant_package(item,year=2025,paper="P1",subquestion=sub,path_year=2025,path_paper="P1",problem=problem)
            assert result["identity_status"]=="YEAR_SCOPED_BY_FILENAME"
            assert result["mathematics"]["status"]=="VALIDATED",(sub,item["variant_id"],result["mathematics"])
            assert result["tutor_answer_comparator_status"]=="PASS"
            assert result["demonstration_status"]=="VALIDATED"
            assert result["marking_status"]=="VALIDATED"


def test_q8_variant_teaching_probes_and_synthetic_records():
    with tempfile.TemporaryDirectory(prefix="methodmarker-s7-2025-q8-") as temp:
        store=open_store(Path(temp)/"synthetic.sqlite")
        try:
            report=_run_exact_variant_scenarios(2025,"P1",store,only_subquestions=set(SUBS))
            assert report["failure_count"]==0,report["failures"][:8]
            assert report["scenario_count"]==630
            for sub in SUBS:
                row=report["per_question"][f"2025_P1_Q{sub}"]
                assert row["correct_answers_accepted"]==30
                assert row["valid_alternatives_accepted"]==30
                assert row["supported_misconceptions_recognized"]>=30
                assert row["unsupported_work_not_misdiagnosed"]>=60
                assert row["variant_teaching_delivered_and_linked"]>=30
                assert row["variant_teaching_probes_correct"]>=30
            attempts=store.conn.execute("SELECT attempt_id FROM attempt").fetchall()
            # Each response scenario is a distinct synthetic submission, not a
            # teaching probe or a real learner observation.
            assert report["counts"]["synthetic_attempt_record_failures"] == 0
            assert len(attempts) == report["counts"]["synthetic_attempts_recorded"] == 630
            assert len({row[0] for row in attempts}) == 630
            expected_categories = {
                "correct_answer": 90, "valid_alternative": 90,
                "partial_method": 90, "incorrect_final_only": 90,
                "ambiguous": 90, "supported_misconception": 180,
            }
            from collections import Counter
            observed_categories = Counter(
                row[0].rsplit("-", 1)[-1] for row in attempts
            )
            assert observed_categories == expected_categories
            assert all(store.get_attempt_provenance(row[0])=="synthetic" for row in attempts)
        finally:store.close()


def test_actual_cli_q8_teaching_probe_and_variant_retry():
    targets={f"2025_P1_Q{sub}" for sub in SUBS}
    report=_run_cli_objective_smokes([2025],"P1",only_question_ids=targets)
    cases={row["question_id"]:row for row in report["cases"]}
    assert set(cases)==targets
    assert all(row["status"]=="PASS" for row in cases.values()),cases
    assert all(row["attempt_link_matches"] and row["version_hash_present"] and row["probe_correct"] for row in cases.values())
    assert all(row["retry_status"]=="PASS" and row["variant_attempt_provenance"]==["synthetic"] for row in cases.values())
