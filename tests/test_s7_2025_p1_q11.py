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


SUBS=("11.1.1","11.1.2","11.2","11.3.1","11.3.2")
MIDS={
    "11.1.1":"M_2025_P1_Q11_1_1_ASSUMES_TARGET_VALUE",
    "11.1.2":"M_2025_P1_Q11_1_2_USES_CONDITIONAL_DENOMINATOR",
    "11.2":"M_2025_P1_Q11_2_REVERSES_CONDITIONAL_WEIGHTS",
    "11.3.1":"M_2025_P1_Q11_3_1_DOES_NOT_BLOCK_ADJACENT_RUNNERS",
    "11.3.2":"M_2025_P1_Q11_3_2_COUNTS_ONE_GAP_ONLY",
}


def test_q11_original_answers_and_official_mark_totals():
    problems={problem.problem_id:problem for problem in load_year_questions(2025,paper="P1")}
    expected={
        "2025_P1_Q11.1.1":"e = 84",
        "2025_P1_Q11.1.2":"12/35",
        "2025_P1_Q11.2":"x = 28 cups",
        "2025_P1_Q11.3.1":"5040",
        "2025_P1_Q11.3.2":"15/56",
    }
    assert {qid:problems[qid].expected_answer for qid in expected}==expected
    assert (ROOT/"data/processed/diagrams/pages/2025_P1_p11.png").is_file()
    marks=load_steps(ROOT/"data/processed/memo_step_marks/memo_step_marks_2025_P1.csv")
    assert [sum(row["marks"] for row in marks[qid]) for qid in expected]==[3,3,4,2,4]
    playbook=json.loads((ROOT/"data/processed/tutor/playbooks/2025_P1_Q11.json").read_text(encoding="utf-8"))["subquestions"]
    assert all(playbook[sub]["teaching_objective_ids"] for sub in SUBS)


def test_q11_supported_probability_and_counting_errors():
    problems={problem.problem_id:problem for problem in load_year_questions(2025,paper="P1")}
    supported={
        "11.1.1":["I assume e=84","P(M and J)=P(M)P(J), then I claim independence."],
        "11.1.2":["Female total=120","P(energy|female)=72/120"],
        "11.2":["P(coffee)=1/4*3x+3/4*x","I reversed the weather weights."],
        "11.3.1":["There are 8 runners","I count 8! orders without grouping the adjacent pair."],
        "11.3.2":["At least two runners must be between Andrew and Bongi","I count only exactly two runners between them; only one gap."],
    }
    correct={
        "11.1.1":["P(M)=90/210=3/7","36/210=(90/210)(e/210)","e=84"],
        "11.1.2":["Female energy=72","Whole group=210","P=72/210=12/35"],
        "11.2":["P(rain)=3/4; P(coffee|rain)=3x","P(coffee)=(3/4)(3x)+(1/4)x=7/12","x=7/30; cups=28"],
        "11.3.1":["Group Andrew and Bongi as one unit","7 units","7!=5040"],
        "11.3.2":["Position pairs 5+4+3+2+1=15","Arrange remaining runners in 6! ways","Total outcomes=8!","P=15*6!/8!=15/56"],
    }
    for sub in SUBS:
        problem=problems[f"2025_P1_Q{sub}"]
        result=diagnose(problem.skill_id,";".join(supported[sub]),problem.expected_answer,prompt=problem.prompt,question_id=problem.problem_id,learner_lines=supported[sub])
        assert result.misconception_id==MIDS[sub],(sub,result)
        assert find_for(MIDS[sub],question_id=problem.problem_id)
        result=diagnose(problem.skill_id,";".join(correct[sub]),problem.expected_answer,prompt=problem.prompt,question_id=problem.problem_id,learner_lines=correct[sub])
        assert result.misconception_id is None,(sub,result)
        assert diagnose(problem.skill_id,"wrong final only",problem.expected_answer,prompt=problem.prompt,question_id=problem.problem_id,learner_lines=["wrong final only"]).misconception_id is None


def test_q11_exact_pools_have_independent_probability_and_counting_checks():
    problems={problem.problem_id:problem for problem in load_year_questions(2025,paper="P1")}
    payloads={}
    for sub in SUBS:
        path=ROOT/"data/processed/tutor/variant_pools"/f"2025_P1_Q{sub}_pool.json"
        variants=json.loads(path.read_text(encoding="utf-8"))["variants"]
        payloads[sub]=variants
        assert len(variants)==30 and len({item["variant_question"] for item in variants})==30
        problem=problems[f"2025_P1_Q{sub}"]
        for item in variants:
            assert item["source_year"]==2025 and item["source_paper"]=="P1"
            assert item["source_question_id"]=="2025_P1_Q11" and item["source_subquestion"]==sub
            assert item["skill_id"]==problem.skill_id
            result=_validate_variant_package(item,year=2025,paper="P1",subquestion=sub,path_year=2025,path_paper="P1",problem=problem)
            assert result["identity_status"]=="YEAR_SCOPED_BY_FILENAME"
            assert result["mathematics"]["status"]=="VALIDATED",(sub,item["variant_id"],result["mathematics"])
            assert result["tutor_answer_comparator_status"]=="PASS"
            assert result["demonstration_status"]=="VALIDATED",(sub,item["variant_id"],result["demonstration_reason"])
            assert result["marking_status"]=="VALIDATED"
    for left,right in (("11.1.1","11.1.2"),("11.3.1","11.3.2")):
        left_sets={item["variant_set_id"] for item in payloads[left]}
        right_sets={item["variant_set_id"] for item in payloads[right]}
        assert left_sets==right_sets


def test_q11_variant_tutoring_records_only_synthetic_evidence():
    with tempfile.TemporaryDirectory(prefix="methodmarker-s7-2025-q11-") as temp:
        store=open_store(Path(temp)/"synthetic.sqlite")
        try:
            report=_run_exact_variant_scenarios(2025,"P1",store,only_subquestions=set(SUBS))
            assert report["failure_count"]==0,report["failures"][:8]
            assert report["scenario_count"]==900
            for sub in SUBS:
                row=report["per_question"][f"2025_P1_Q{sub}"]
                assert row["correct_answers_accepted"]==30
                assert row["valid_alternatives_accepted"]==30
                assert row["supported_misconceptions_recognized"]==30
                assert row["unsupported_work_not_misdiagnosed"]>=60
                assert row["variant_teaching_delivered_and_linked"]>=30
                assert row["variant_teaching_probes_correct"]>=30
            attempts=store.conn.execute("SELECT attempt_id FROM attempt").fetchall()
            assert len(attempts)==900
            assert all(store.get_attempt_provenance(row[0])=="synthetic" for row in attempts)
        finally:store.close()


def test_actual_cli_q11_teaching_probe_and_variant_retry():
    targets={f"2025_P1_Q{sub}" for sub in SUBS}
    report=_run_cli_objective_smokes([2025],"P1",only_question_ids=targets)
    cases={row["question_id"]:row for row in report["cases"]}
    assert set(cases)==targets
    assert all(row["status"]=="PASS" for row in cases.values()),cases
    assert all(row["attempt_link_matches"] and row["version_hash_present"] and row["probe_correct"] for row in cases.values())
    assert all(row["retry_status"]=="PASS" and row["variant_attempt_provenance"]==["synthetic"] for row in cases.values())
