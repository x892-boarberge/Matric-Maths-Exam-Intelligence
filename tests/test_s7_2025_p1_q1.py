from __future__ import annotations

import json
import math
import tempfile
from fractions import Fraction
from pathlib import Path

from src.tutor.diagnosis import diagnose
from src.tutor.learner_store import open_store
from src.tutor.question_loader import load_year_questions
from src.tutor.step_grader import grade_steps, load_steps
from src.tutor.teaching_objectives import find_for
from src.tutor.whole_paper_quality_gate import (
    ROOT,
    _run_cli_objective_smokes,
    _run_exact_variant_scenarios,
    _validate_variant_package,
)


SUBS = ("1.1.1", "1.1.2", "1.1.3", "1.1.4", "1.1.5", "1.2")
MID = {
    "1.1.1": "M_SIGN_ERROR_READING_ROOT",
    "1.1.2": "M_2025_P1_Q1_112_STANDARD_FORM_ROUNDING",
    "1.1.3": "M_2025_P1_Q1_113_INTERVALS",
    "1.1.4": "M_2025_P1_Q1_114_BACK_SUBSTITUTION",
    "1.1.5": "M_2025_P1_Q1_115_SURD_SQUARING",
    "1.2": "M_2025_P1_Q1_2_WORD_RELATIONS",
}


def test_official_2025_q1_text_answers_memo_and_scoped_marks():
    problems={p.problem_id:p for p in load_year_questions(2025,paper="P1")}
    expected={
        "2025_P1_Q1.1.1":"x = -5 or x = 2",
        "2025_P1_Q1.1.2":"x = -0.26 or x = -1.54",
        "2025_P1_Q1.1.3":"x < 0 or x > 1/4",
        "2025_P1_Q1.1.4":"x = -1 or x = 2",
        "2025_P1_Q1.1.5":"x = 1/4",
        "2025_P1_Q1.2":"x = -1/2 , y = -5/2 or x = 3 , y = 1",
    }
    assert {qid:problems[qid].expected_answer for qid in expected}==expected
    assert "2*2^(2x)-9*2^x+4=0" in problems["2025_P1_Q1.1.4"].prompt.replace(" ","")
    assert "sqrt(1/sqrt(x)+2)=1/sqrt(x)" in problems["2025_P1_Q1.1.5"].prompt.replace(" ","")
    assert (ROOT/"data/processed/diagrams/pages/2025_P1_p03.png").is_file()
    assert (ROOT/"data/raw/memos/2025_nov_p1_memo_maths.pdf").is_file()
    assert [grade_steps(qid,[])["total_marks"] for qid in expected] == [2,4,4,4,5,6]
    assert len(load_steps(question_id="2025_P1_Q1.1.5")["2025_P1_Q1.1.5"])==10
    playbook=json.loads((ROOT/"data/processed/tutor/playbooks/2025_P1_Q1.json").read_text(encoding="utf-8"))
    q112=playbook["subquestions"]["1.1.2"]
    assert "b=+9" in q112["hack"] and "b=+9" in q112["trap"]
    assert "NEGATIVE 7" not in q112["hack"]


def test_original_2025_q1_computations_recalculate_independently():
    roots=sorted([(-9+math.sqrt(41))/10,(-9-math.sqrt(41))/10],reverse=True)
    assert [round(r,2) for r in roots]==[-0.26,-1.54]
    assert 8*Fraction(1,2)**2>2*Fraction(1,2)
    assert 2*2**(-2)-9*2**(-1)+4==0
    assert 2*2**4-9*2**2+4==0
    k=Fraction(1,2);assert 2*k*k-9*k+4==0
    k=Fraction(4);assert 2*k*k-9*k+4==0
    assert math.sqrt(1/math.sqrt(Fraction(1,4))+2)==1/math.sqrt(Fraction(1,4))
    assert 5*Fraction(-1,2)*Fraction(-5,2)==Fraction(1,4)+6
    assert 5*3*1==3**2+6


def test_q1_1_5_invalid_isolation_steps_do_not_receive_full_marks():
    qid = "2025_P1_Q1.1.5"
    problem = next(item for item in load_year_questions(2025, paper="P1") if item.problem_id == qid)
    # Direct substitution in the original equation distinguishes the valid
    # x=1/4 root from x=1. The prior rubric mistakenly accepted two invalid
    # rearrangements as if they followed from the squared equation.
    assert not math.isclose(math.sqrt(1 / math.sqrt(1) + 2), 1 / math.sqrt(1))
    assert math.isclose(math.sqrt(1 / math.sqrt(0.25) + 2), 1 / math.sqrt(0.25))

    invalid_work = [
        "1/sqrt(x)+2=(1/sqrt(x))^2",
        "1/sqrt(x)=1/sqrt(x)-2",
        "(1/sqrt(x))^2=(1/sqrt(x)-2)^2",
        "4x^2-5x+1=0",
        "x=1/4",
    ]
    invalid = grade_steps(qid, invalid_work)
    assert invalid["awarded_marks"] < invalid["total_marks"] == 5

    groups = {}
    for step in load_steps(question_id=qid)[qid]:
        groups.setdefault(step["method_group"], []).append(step)
    valid_alternative = [step["forms"][0] for step in groups["B"]]
    valid = grade_steps(qid, valid_alternative)
    assert valid["awarded_marks"] == valid["total_marks"] == 5


def test_2025_q1_supported_diagnoses_and_correct_work_controls():
    problems={p.problem_id:p for p in load_year_questions(2025,paper="P1")}
    supported=[
        ("1.1.1",["x+5=0","x=5 or x=2"],MID["1.1.1"]),
        ("1.1.2",["5x^2+2=-9x","5x^2-9x+2=0; b=-9"],MID["1.1.2"]),
        ("1.1.3",["critical values 0 and 1/4","0<x<1/4"],MID["1.1.3"]),
        ("1.1.4",["k=1/2 or k=4","these are my answers"],MID["1.1.4"]),
        ("1.1.4",["2k^2-9k+4=0","factorise as (2k-9)(k+4)=0"],"M_2025_P1_Q1_114_FACTORISATION"),
        ("1.1.5",["1/sqrt(x)+2=1/x","(1/sqrt(x)+2)^2=(1/sqrt(x))^2"],MID["1.1.5"]),
        ("1.2",["x=y+2","5xy=x^2"],MID["1.2"]),
    ]
    for sub,lines,expected_mid in supported:
        qid=f"2025_P1_Q{sub}";p=problems[qid]
        result=diagnose(p.skill_id,";".join(lines),p.expected_answer,prompt=p.prompt,question_id=qid,learner_lines=lines)
        assert result.misconception_id==expected_mid,(qid,result)
    controls=[
        ("1.1.1",["x+5=0 or x-2=0","x=-5 or x=2"]),
        ("1.1.2",["5x^2+9x+2=0","a=5,b=9,c=2","x=-0.26 or x=-1.54"]),
        ("1.1.3",["critical values 0 and 1/4","x<0 or x>1/4"]),
        ("1.1.4",["k=1/2 or k=4","2^x=1/2 gives x=-1","2^x=4 gives x=2"]),
        ("1.1.5",["k=2; reject k=-1","x=1/4"]),
        ("1.2",["x=y+2","5xy=x^2+6","x=-1/2,y=-5/2 or x=3,y=1"]),
    ]
    for sub,lines in controls:
        qid=f"2025_P1_Q{sub}";p=problems[qid]
        result=diagnose(p.skill_id,";".join(lines),p.expected_answer,prompt=p.prompt,question_id=qid,learner_lines=lines)
        assert result.misconception_id is None,(qid,result)
    for sub in SUBS:
        qid=f"2025_P1_Q{sub}";p=problems[qid]
        result=diagnose(p.skill_id,"wrong final only",p.expected_answer,prompt=p.prompt,question_id=qid,learner_lines=["wrong final only"])
        assert result.misconception_id is None,(qid,result)


def test_2025_q1_teaching_provenance_is_question_scoped_and_dbe_grounded():
    documented={"1.1.2","1.1.3","1.1.4","1.1.5","1.2"}
    for sub in SUBS:
        obj=find_for(MID[sub],question_id=f"2025_P1_Q{sub}")
        assert obj and obj["question_id"]==f"2025_P1_Q{sub}"
        if sub in documented:
            assert obj["dbe_source"]["source_dataset"]=="data/processed/diagnostics/diagnostic_errors_v9.csv"
            assert obj["dbe_source"]["year"]==2025 and obj["dbe_source"]["paper"]=="P1"
            assert obj["dbe_source"]["subquestion_ref"]==sub
        else:
            assert obj["dbe_source"] is None
            assert obj["authoring_provenance"]=="educator_authored_hypothetical"
    assert find_for("M_2025_P1_Q1_114_FACTORISATION",question_id="2025_P1_Q1.1.4")


def test_all_2025_q1_exact_variant_packages_validate_math_demo_and_marking():
    problems={p.problem_id:p for p in load_year_questions(2025,paper="P1")}
    for sub in SUBS:
        payload=json.loads((ROOT/"data/processed/tutor/variant_pools"/f"2025_P1_Q{sub}_pool.json").read_text(encoding="utf-8"))
        variants=payload["variants"]
        expected_count = 10 if sub == "1.1.1" else 30
        assert len(variants)==expected_count
        assert len({v["variant_question"] for v in variants})==expected_count
        for v in variants:
            assert v["source_year"]==2025 and v["source_paper"]=="P1"
            assert v["source_question_id"]=="2025_P1_Q1" and v["source_subquestion"]==sub
            assert v["skill_id"]==problems[f"2025_P1_Q{sub}"].skill_id
            result=_validate_variant_package(v,year=2025,paper="P1",subquestion=sub,path_year=2025,path_paper="P1",problem=problems[f"2025_P1_Q{sub}"])
            assert result["identity_status"]=="YEAR_SCOPED_BY_FILENAME"
            assert result["mathematics"]["status"]=="VALIDATED",(sub,v["variant_id"],result["mathematics"])
            assert result["tutor_answer_comparator_status"]=="PASS"
            assert result["demonstration_status"]=="VALIDATED"
            assert result["marking_status"]=="VALIDATED"


def test_every_2025_q1_variant_runs_synthetic_diagnosis_teaching_and_followup():
    with tempfile.TemporaryDirectory(prefix="methodmarker-s7-2025-q1-") as temp:
        store=open_store(Path(temp)/"synthetic.sqlite")
        try:
            report=_run_exact_variant_scenarios(2025,"P1",store,only_subquestions=set(SUBS))
            assert report["failure_count"]==0,report["failures"][:5]
            assert report["scenario_count"]==960
            for sub in SUBS:
                expected_count = 10 if sub == "1.1.1" else 30
                row=report["per_question"][f"2025_P1_Q{sub}"]
                assert row["correct_answers_accepted"]==expected_count
                assert row["valid_alternatives_accepted"]==expected_count
                assert row["valid_alternative_full_marks"]==expected_count
                assert row["partial_method_below_full"]==expected_count
                assert row["supported_misconceptions_recognized"]==expected_count
                assert row["unsupported_work_not_misdiagnosed"]>=expected_count*2
                assert row["variant_teaching_delivered_and_linked"]>=expected_count
                assert row["variant_teaching_probes_correct"]>=expected_count
            attempts=store.conn.execute("SELECT attempt_id FROM attempt").fetchall()
            assert len(attempts)==960
            assert all(store.get_attempt_provenance(row[0])=="synthetic" for row in attempts)
        finally: store.close()


def test_actual_2025_q1_cli_delivers_scoped_teaching_probe_and_retry():
    targets={f"2025_P1_Q{sub}" for sub in SUBS}
    report=_run_cli_objective_smokes([2025],"P1",only_question_ids=targets)
    cases={row["question_id"]:row for row in report["cases"]}
    assert set(cases)==targets
    assert all(row["status"]=="PASS" for row in cases.values()),cases
    assert all(row["attempt_link_matches"] and row["version_hash_present"] and row["probe_correct"] for row in cases.values())
    assert all(row["retry_status"]=="PASS" and row["variant_attempt_provenance"]==["synthetic"] for row in cases.values())
