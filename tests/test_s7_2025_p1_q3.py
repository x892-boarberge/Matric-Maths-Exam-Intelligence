from __future__ import annotations

import json
import tempfile
from pathlib import Path

from src.tutor.diagnosis import diagnose
from src.tutor.learner_store import open_store
from src.tutor.question_loader import load_year_questions
from src.tutor.step_grader import grade_steps, load_steps
from src.tutor.teaching_objectives import find_for
from src.tutor.whole_paper_quality_gate import ROOT, _run_cli_objective_smokes, _run_exact_variant_scenarios, _validate_variant_package


SUBS=("3.1","3.2","3.3","3.4")
MIDS={
    "3.1":"M_2025_P1_Q3_1_DIFFERENCE_SIGN",
    "3.2":"M_2025_P1_Q3_2_WRONG_FIRST_DIFFERENCE_INDEX",
    "3.3":"M_2025_P1_Q3_3_STOPS_AT_TIME",
    "3.4":"M_2025_P1_Q3_4_BOTH_ROOTS_NOT_SECOND",
}


def test_official_q3_source_answers_and_memo_marks_are_reconciled():
    problems={p.problem_id:p for p in load_year_questions(2025,paper="P1")}
    expected={
        "2025_P1_Q3.1":"T_5 = 164",
        "2025_P1_Q3.2":"T_n = -n^2 + 38n - 1",
        "2025_P1_Q3.3":"T_19 = 360",
        "2025_P1_Q3.4":"n = 35",
    }
    assert {qid:problems[qid].expected_answer for qid in expected}==expected
    assert "36 m" in problems["2025_P1_Q3.1"].prompt and "71 m" in problems["2025_P1_Q3.1"].prompt
    assert "T_n=-n^2+38n-1" in problems["2025_P1_Q3.2"].prompt.replace(" ","")
    assert (ROOT/"data/processed/diagrams/pages/2025_P1_p04.png").is_file()
    assert (ROOT/"data/raw/memos/2025_nov_p1_memo_maths.pdf").is_file()
    steps=load_steps(ROOT/"data/processed/memo_step_marks/memo_step_marks_2025_P1.csv")
    totals=[]
    for qid in expected:
        groups={step["method_group"] for step in steps[qid]}
        totals.append(max(sum(step["marks"] for step in steps[qid] if step["method_group"]==group) for group in groups))
    assert totals==[2,3,3,2]
    playbook=json.loads((ROOT/"data/processed/tutor/playbooks/2025_P1_Q3.json").read_text(encoding="utf-8"))
    assert all(playbook["subquestions"][sub]["teaching_objective_ids"] for sub in SUBS)


def test_original_q3_values_recompute():
    terms=[-n*n+38*n-1 for n in range(1,6)]
    assert terms[:3]==[36,71,104]
    assert terms[4]==164
    assert -19**2+38*19-1==360
    assert terms[2]==104
    assert -35**2+38*35-1==104


def test_q3_diagnosis_uses_visible_reasoning_and_keeps_correct_methods():
    problems={p.problem_id:p for p in load_year_questions(2025,paper="P1")}
    supported=[
        ("3.1",["T_1=36, T_2=71, T_3=104","First differences: -35, -33 (using T1-T2 and T2-T3)","Continue reversed differences: T_5=44"],MIDS["3.1"]),
        ("3.2",["2a=-2","2a+b=35"],MIDS["3.2"]),
        ("3.3",["n=19","maximum time=19 seconds"],MIDS["3.3"]),
        ("3.4",["n=3 or n=35","both are answers"],MIDS["3.4"]),
    ]
    for sub,lines,mid in supported:
        p=problems[f"2025_P1_Q{sub}"]
        result=diagnose(p.skill_id,";".join(lines),p.expected_answer,prompt=p.prompt,question_id=p.problem_id,learner_lines=lines)
        assert result.misconception_id==mid,(sub,result)
    correct=[
        ("3.1",["first differences 35,33","next differences 31,29","T_5=164"]),
        ("3.1",["T_n=-n^2+38n-1","T_5=164"]),
        ("3.2",["2a=-2; a=-1","3a+b=35; b=38","T_n=-n^2+38n-1"]),
        ("3.3",["n=19","T_19=360 m"]),
        ("3.4",["n=3 is first time","n=35 is the second time"]),
    ]
    for sub,lines in correct:
        p=problems[f"2025_P1_Q{sub}"]
        result=diagnose(p.skill_id,";".join(lines),p.expected_answer,prompt=p.prompt,question_id=p.problem_id,learner_lines=lines)
        assert result.misconception_id is None,(sub,result)
    q31=problems["2025_P1_Q3.1"]
    formula_only=["T_n=-n^2+38n-1","T_5=164"]
    memo_marks=grade_steps(q31.problem_id,formula_only,ROOT/"data/processed/memo_step_marks/memo_step_marks_2025_P1.csv")
    assert memo_marks["awarded_marks"]<memo_marks["total_marks"]
    sign_error=["T_1=36, T_2=71, T_3=104","First differences: -35, -33 (using T1-T2 and T2-T3)","Continue the reversed differences: T_5=44"]
    result=diagnose(q31.skill_id,";".join(sign_error),q31.expected_answer,prompt=q31.prompt,question_id=q31.problem_id,learner_lines=sign_error)
    assert result.misconception_id==MIDS["3.1"]
    for sub in SUBS:
        p=problems[f"2025_P1_Q{sub}"]
        result=diagnose(p.skill_id,"wrong final only",p.expected_answer,prompt=p.prompt,question_id=p.problem_id,learner_lines=["wrong final only"])
        assert result.misconception_id is None,(sub,result)
        assert find_for(MIDS[sub],question_id=p.problem_id)


def test_all_q3_linked_variants_have_independent_math_and_marking_checks():
    problems={p.problem_id:p for p in load_year_questions(2025,paper="P1")}
    linked=[]
    for sub in SUBS:
        payload=json.loads((ROOT/"data/processed/tutor/variant_pools"/f"2025_P1_Q{sub}_pool.json").read_text(encoding="utf-8"))
        variants=payload["variants"]
        assert len(variants)==30 and len({v["variant_question"] for v in variants})==30
        linked.append({v["variant_set_id"] for v in variants})
        for variant in variants:
            assert variant["source_year"]==2025 and variant["source_paper"]=="P1"
            assert variant["source_question_id"]=="2025_P1_Q3" and variant["source_subquestion"]==sub
            assert variant["skill_id"]==problems[f"2025_P1_Q{sub}"].skill_id
            result=_validate_variant_package(variant,year=2025,paper="P1",subquestion=sub,path_year=2025,path_paper="P1",problem=problems[f"2025_P1_Q{sub}"])
            assert result["identity_status"]=="YEAR_SCOPED_BY_FILENAME"
            assert result["mathematics"]["status"]=="VALIDATED",(sub,variant["variant_id"],result["mathematics"])
            assert result["tutor_answer_comparator_status"]=="PASS"
            assert result["demonstration_status"]=="VALIDATED"
            assert result["marking_status"]=="VALIDATED"
    assert all(group==linked[0] for group in linked)


def test_q3_variant_tutoring_delivers_linked_objective_and_probe():
    with tempfile.TemporaryDirectory(prefix="methodmarker-s7-2025-q3-") as temp:
        store=open_store(Path(temp)/"synthetic.sqlite")
        try:
            report=_run_exact_variant_scenarios(2025,"P1",store,only_subquestions=set(SUBS))
            assert report["failure_count"]==0,report["failures"][:5]
            assert report["scenario_count"]==720
            for sub in SUBS:
                row=report["per_question"][f"2025_P1_Q{sub}"]
                assert row["correct_answers_accepted"]==30
                assert row["valid_alternatives_accepted"]==30
                assert row["valid_alternative_full_marks"]==30
                assert row["partial_method_below_full"]==30
                assert row["supported_misconceptions_recognized"]==30
                assert row["unsupported_work_not_misdiagnosed"]>=60
                assert row["variant_teaching_delivered_and_linked"]>=30
                assert row["variant_teaching_probes_correct"]>=30
            attempts=store.conn.execute("SELECT attempt_id FROM attempt").fetchall()
            assert len(attempts)==720 and all(store.get_attempt_provenance(x[0])=="synthetic" for x in attempts)
        finally:store.close()


def test_actual_cli_q3_teaching_probe_and_variant_retry():
    targets={f"2025_P1_Q{sub}" for sub in SUBS}
    report=_run_cli_objective_smokes([2025],"P1",only_question_ids=targets)
    cases={row["question_id"]:row for row in report["cases"]}
    assert set(cases)==targets
    assert all(row["status"]=="PASS" for row in cases.values()),cases
    assert all(row["attempt_link_matches"] and row["version_hash_present"] and row["probe_correct"] for row in cases.values())
    assert all(row["retry_status"]=="PASS" and row["variant_attempt_provenance"]==["synthetic"] for row in cases.values())
