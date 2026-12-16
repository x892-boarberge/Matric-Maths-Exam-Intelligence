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


SUBS=("7.2","7.3.1","7.3.2")
EXPECTED_VARIANT_COUNTS={"7.2":10,"7.3.1":30,"7.3.2":30}
MIDS={
    "7.2":("M_2025_P1_Q7_2_WRONG_DEPOSIT_COUNT","M_2025_P1_Q7_2_OMITS_FINAL_QUARTER","M_2025_P1_Q7_2_USES_PRESENT_VALUE"),
    "7.3.1":("M_2025_P1_Q7_3_1_OMITS_MISSED_MONTHS","M_2025_P1_Q7_3_1_USES_FUTURE_VALUE","M_2025_P1_Q7_3_1_OMITS_MISSED_MONTHS_FROM_TOTAL"),
    "7.3.2":("M_2025_P1_Q7_3_2_WRONG_BALANCE_PERIODS","M_2025_P1_Q7_3_2_OMITS_FINAL_MONTH_INTEREST"),
}


def test_q7_original_answers_official_mark_totals_and_calendar_context():
    problems={problem.problem_id:problem for problem in load_year_questions(2025,paper="P1")}
    expected={
        "2025_P1_Q7.2":"F = R66 411.60",
        "2025_P1_Q7.3.1":"n = 133 months",
        "2025_P1_Q7.3.2":"Final payment = R4 197.21",
    }
    assert {qid:problems[qid].expected_answer for qid in expected}==expected
    assert (ROOT/"data/processed/diagrams/pages/2025_P1_p08.png").is_file()
    assert (ROOT/"data/raw/memos/2025_nov_p1_memo_maths.pdf").is_file()
    marks=load_steps(ROOT/"data/processed/memo_step_marks/memo_step_marks_2025_P1.csv")
    expected_marks=[4,5,4]
    for qid, total in zip(expected, expected_marks):
        method_totals={}
        for row in marks[qid]:
            method_totals.setdefault(row.get("method_group") or "A",0)
            method_totals[row.get("method_group") or "A"]+=row["marks"]
        assert set(method_totals.values())=={total},(qid,method_totals)
    q72=json.loads((ROOT/"data/processed/tutor/playbooks/2025_P1_Q7.json").read_text(encoding="utf-8"))["subquestions"]["7.2"]
    assert "24 deposits" in q72["demonstration"] and "one quarter before withdrawal" in q72["demonstration"] and "(1+0.0145)" in q72["demonstration"]
    q731=json.loads((ROOT/"data/processed/tutor/playbooks/2025_P1_Q7.json").read_text(encoding="utf-8"))["subquestions"]["7.3.1"]
    assert "three missed months" in q731["demonstration"] and "133 completed months" in q731["demonstration"]
    q732=json.loads((ROOT/"data/processed/tutor/playbooks/2025_P1_Q7.json").read_text(encoding="utf-8"))["subquestions"]["7.3.2"]
    assert "one month" in q732["demonstration"] and "4 197.21" in q732["demonstration"]


def test_q7_documented_finance_errors_and_correct_controls():
    problems={problem.problem_id:problem for problem in load_year_questions(2025,paper="P1")}
    supported={
        "7.2":[
            (["24 quarterly deposits","I counted n=23 deposits"],MIDS["7.2"][0]),
            (["Ordinary annuity formula","The last deposit gets no extra quarter"],MIDS["7.2"][1]),
            (["P=2300[1-(1+i)^-24]/i","I used present value for the future balance"],MIDS["7.2"][2]),
        ],
        "7.3.1":[
            (["First three payments are missed","Use the original principal; no interest accrues during those months"],MIDS["7.3.1"][0]),
            (["F=10000[((1+i)^n-1)/i]","I used a future value formula for the loan repayment"],MIDS["7.3.1"][1]),
            (["n=129.419 payment months","Total=ceil(n)=130 months only; the three missed months are not added"],MIDS["7.3.1"][2]),
        ],
        "7.3.2":[
            (["Balance formula uses n=133 months","The missed months are included as payment periods"],MIDS["7.3.2"][0]),
            (["Outstanding balance before final payment is R4 173.55","Final payment equals the balance; no extra month interest"],MIDS["7.3.2"][1]),
        ],
    }
    correct={
        "7.2":["i=0.058/4=0.0145","n=24 deposits","FV annuity formula times (1+i)","F=R66 411.60"],
        "7.3.1":["Balance after three missed months=R915386.86","Present value of repayments","n=129.419","Total=133 months"],
        "7.3.2":["Use 129 regular payments","Balance before final=4173.552","Final payment=balance*(1+i)=4197.21"],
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


def test_all_q7_variants_are_exact_and_independently_recomputed():
    problems={problem.problem_id:problem for problem in load_year_questions(2025,paper="P1")}
    set_ids={}
    for sub in SUBS:
        path=ROOT/"data/processed/tutor/variant_pools"/f"2025_P1_Q{sub}_pool.json"
        variants=json.loads(path.read_text(encoding="utf-8"))["variants"]
        expected_count=EXPECTED_VARIANT_COUNTS[sub]
        assert len(variants)==expected_count and len({item["variant_question"] for item in variants})==expected_count
        current={item["variant_set_id"] for item in variants}
        set_ids[sub]=current
        assert len(current)==expected_count
        problem=problems[f"2025_P1_Q{sub}"]
        for item in variants:
            assert item["source_year"]==2025 and item["source_paper"]=="P1"
            assert item["source_question_id"]=="2025_P1_Q7" and item["source_subquestion"]==sub
            assert item["skill_id"]==problem.skill_id
            result=_validate_variant_package(item,year=2025,paper="P1",subquestion=sub,path_year=2025,path_paper="P1",problem=problem)
            assert result["identity_status"]=="YEAR_SCOPED_BY_FILENAME"
            assert result["mathematics"]["status"]=="VALIDATED",(sub,item["variant_id"],result["mathematics"])
            assert result["tutor_answer_comparator_status"]=="PASS"
            assert result["demonstration_status"]=="VALIDATED",(sub,item["variant_id"],result["demonstration_reason"])
            assert result["marking_status"]=="VALIDATED"
    assert set_ids["7.2"] and len(set_ids["7.2"])==10
    assert set_ids["7.3.1"]==set_ids["7.3.2"] and len(set_ids["7.3.1"])==30


def test_q7_variant_scenarios_preserve_finance_diagnosis_teaching_and_provenance():
    with tempfile.TemporaryDirectory(prefix="methodmarker-s7-2025-q7-") as temp:
        store=open_store(Path(temp)/"synthetic.sqlite")
        try:
            report=_run_exact_variant_scenarios(2025,"P1",store,only_subquestions=set(SUBS))
            assert report["failure_count"]==0,report["failures"][:8]
            assert report["scenario_count"]>0
            for sub in SUBS:
                row=report["per_question"][f"2025_P1_Q{sub}"]
                expected_count=EXPECTED_VARIANT_COUNTS[sub]
                assert row["correct_answers_accepted"]==expected_count
                assert row["valid_alternatives_accepted"]==expected_count
                assert row["supported_misconceptions_recognized"]>=expected_count
                assert row["unsupported_work_not_misdiagnosed"]>=2*expected_count
                assert row["variant_teaching_delivered_and_linked"]>=expected_count
                assert row["variant_teaching_probes_correct"]>=expected_count
            attempts=store.conn.execute("SELECT attempt_id FROM attempt").fetchall()
            assert len(attempts)==report["scenario_count"]
            assert all(store.get_attempt_provenance(row[0])=="synthetic" for row in attempts)
        finally:store.close()


def test_actual_cli_q7_teaching_probe_and_variant_retry():
    targets={f"2025_P1_Q{sub}" for sub in SUBS}
    report=_run_cli_objective_smokes([2025],"P1",only_question_ids=targets)
    cases={row["question_id"]:row for row in report["cases"]}
    assert set(cases)==targets
    for qid,row in cases.items():
        assert row["attempt_link_matches"] and row["version_hash_present"] and row["probe_correct"],(qid,row)
        assert row["teaching_delivery_status"]=="PASS",(qid,row)
    assert cases["2025_P1_Q7.3.1"]["status"]=="PASS"
    assert cases["2025_P1_Q7.3.1"]["retry_status"]=="PASS"
    assert cases["2025_P1_Q7.3.1"]["variant_attempt_provenance"]==["synthetic"]
    for qid in ("2025_P1_Q7.2","2025_P1_Q7.3.2"):
        row=cases[qid]
        assert row["status"]=="CONTENT_BLOCKED",(qid,row)
        assert row["retry_status"]=="CONTENT_BLOCKED",(qid,row)
        assert row["retry_block_reason"]=="verified_exact_year_variant_pool_unavailable",(qid,row)
        assert not row["exact_year_variant_available"] and row["variant_attempt_count"]==0
