from __future__ import annotations

import json
import tempfile
from pathlib import Path

from src.tutor.diagnosis import diagnose
from src.tutor.learner_store import open_store
from src.tutor.question_loader import load_year_questions
from src.tutor.step_grader import load_steps
from src.tutor.template_jitter import jitter_template
from src.tutor.teaching_objectives import find_for
from src.tutor.whole_paper_quality_gate import ROOT, _run_cli_objective_smokes, _run_exact_variant_scenarios, _validate_variant_package


SUBS=("5.1","5.2","5.3.1","5.3.2","5.4","5.5","5.6")
MIDS={
    "5.1":"M_2025_P1_Q5_1_INCLUDES_ASYMPTOTE",
    "5.2":"M_2025_P1_Q5_2_EXCLUDES_MAXIMUM",
    "5.3.1":"M_2025_P1_Q5_3_1_WRONG_INTERVAL_ENDPOINTS",
    "5.3.2":"M_2025_P1_Q5_3_2_AND_FOR_DISJOINT_INTERVALS",
    "5.4":"M_2025_P1_Q5_4_VERTEX_SIGN",
    "5.5":"M_2025_P1_Q5_5_USES_PARABOLA_ROOT_FOR_T",
    "5.6":"M_2025_P1_Q5_6_SECANT_AS_TANGENT_GRADIENT",
}


def test_q5_original_answers_mark_totals_and_linked_source_context():
    problems={problem.problem_id:problem for problem in load_year_questions(2025,paper="P1")}
    expected={
        "2025_P1_Q5.1":"x in R x not equal to 3",
        "2025_P1_Q5.2":"y <= 8",
        "2025_P1_Q5.3.1":"3 < x <= 5",
        "2025_P1_Q5.3.2":"x < 1 or x > 5",
        "2025_P1_Q5.4":"y = -1/2 x^2 + 3x + 7/2",
        "2025_P1_Q5.5":"M(-1;0); T(7/2;0); MT = 4.5",
        "2025_P1_Q5.6":"y = -2x + 16",
    }
    assert {qid:problems[qid].expected_answer for qid in expected}==expected
    assert (ROOT/"data/processed/diagrams/pages/2025_P1_p06.png").is_file()
    assert (ROOT/"data/raw/exams/2025_nov_p1_exam_maths.pdf").is_file()
    assert (ROOT/"data/raw/memos/2025_nov_p1_memo_maths.pdf").is_file()
    steps=load_steps(ROOT/"data/processed/memo_step_marks/memo_step_marks_2025_P1.csv")
    totals=[sum(row["marks"] for row in steps[qid]) for qid in expected]
    assert totals==[1,1,2,2,3,6,3]
    playbook=json.loads((ROOT/"data/processed/tutor/playbooks/2025_P1_Q5.json").read_text(encoding="utf-8"))
    assert all(playbook["subquestions"][sub]["teaching_objective_ids"] for sub in SUBS)
    assert all(playbook["subquestions"][sub]["diagram_status"]=="required" for sub in SUBS)
    assert "do not assume the equation" in playbook["foundation_text"].lower()


def test_q5_5_template_matches_official_intercepts_and_six_memo_marks():
    template = json.loads((ROOT / "data/processed/tutor/question_templates/template_2025_P1_Q5.json").read_text(encoding="utf-8"))
    row = next(item for item in template["subquestions"] if item["n"] == "5.5")

    assert row["marks"] == 6
    assert row["skill_id"] == "functions.parabola.intercepts"
    assert "ranges" not in row
    assert row["expected_fn"] == "M(-1;0); T(7/2;0); MT = 9/2"
    assert row["steps"] == [
        "Solve f(x)=0: x^2 - 6x - 7 = 0.",
        "State x = 7 or x = -1.",
        "Identify M = (-1;0).",
        "Solve g(x)=0 to get x_T = 7/2.",
        "Identify T = (7/2;0).",
        "Calculate MT = 9/2 units.",
    ]

    # This exact anchor has no free parameters; it must render without a
    # fabricated shift or an unresolved `{length}` placeholder.
    rendered = jitter_template(
        {"source": template["source"], "subquestions": [row]}, seed=20251205
    )["subquestions"][0]
    assert rendered["prompt"] == "Calculate the length of MT."
    assert rendered["expected"] == row["expected_fn"]
    assert rendered["steps"] == row["steps"]
    assert "jitter failed" not in rendered["prompt"]


def test_q5_visible_diagnoses_correct_controls_and_unknown_work():
    problems={problem.problem_id:problem for problem in load_year_questions(2025,paper="P1")}
    supported={
        "5.1":["g(x)=-4/(x-3)+8","Domain: all real x; no value is excluded."],
        "5.2":["P=(3;8), opens downward","Range y<8; the turning point is excluded."],
        "5.3.1":["Vertical asymptote x=3; intersection at x=5","Interval 3<x<5"],
        "5.3.2":["Critical values x=1 and x=5","x<1 and x>5"],
        "5.4":["P=(3;8)","f(x)=a(x+3)^2+8"],
        "5.5":["f(x)=0 gives roots -1 and 7","I used both roots of f for M and T"],
        "5.6":["Average gradient PD=-1","Use it as the tangent gradient"],
    }
    correct={
        "5.1":["x-3=0 is excluded","Domain x in R, x!=3"],
        "5.2":["The vertex maximum is 8","Range y<=8"],
        "5.3.1":["Exclude x=3; include x=5","3<x<=5"],
        "5.3.2":["Critical values x=1 and x=5","x<1 or x>5"],
        "5.4":["f(x)=a(x-3)^2+8","6=4a+8; a=-1/2","f(x)=-1/2x^2+3x+7/2"],
        "5.5":["M(-1;0)","T(7/2;0)","MT=9/2"],
        "5.6":["f'(x)=-x+3","f'(5)=-2","y=-2x+16"],
    }
    for sub in SUBS:
        problem=problems[f"2025_P1_Q{sub}"]
        diagnosis=diagnose(problem.skill_id,";".join(supported[sub]),problem.expected_answer,prompt=problem.prompt,question_id=problem.problem_id,learner_lines=supported[sub])
        assert diagnosis.misconception_id==MIDS[sub],(sub,diagnosis)
        assert find_for(MIDS[sub],question_id=problem.problem_id)
        diagnosis=diagnose(problem.skill_id,";".join(correct[sub]),problem.expected_answer,prompt=problem.prompt,question_id=problem.problem_id,learner_lines=correct[sub])
        assert diagnosis.misconception_id is None,(sub,diagnosis)
        assert diagnose(problem.skill_id,"wrong final only",problem.expected_answer,prompt=problem.prompt,question_id=problem.problem_id,learner_lines=["wrong final only"]).misconception_id is None


def test_all_linked_q5_variants_are_exact_and_independently_verified():
    problems={problem.problem_id:problem for problem in load_year_questions(2025,paper="P1")}
    set_ids=None
    for sub in SUBS:
        path=ROOT/"data/processed/tutor/variant_pools"/f"2025_P1_Q{sub}_pool.json"
        payload=json.loads(path.read_text(encoding="utf-8"))
        variants=payload["variants"]
        assert len(variants)==30
        assert len({item["variant_question"] for item in variants})==30
        current={item["variant_set_id"] for item in variants}
        set_ids=current if set_ids is None else set_ids & current
        assert len(current)==30
        problem=problems[f"2025_P1_Q{sub}"]
        for item in variants:
            assert item["source_year"]==2025 and item["source_paper"]=="P1"
            assert item["source_question_id"]=="2025_P1_Q5" and item["source_subquestion"]==sub
            assert item["skill_id"]==problem.skill_id
            result=_validate_variant_package(item,year=2025,paper="P1",subquestion=sub,path_year=2025,path_paper="P1",problem=problem)
            assert result["identity_status"]=="YEAR_SCOPED_BY_FILENAME"
            assert result["mathematics"]["status"]=="VALIDATED",(sub,item["variant_id"],result["mathematics"])
            assert result["tutor_answer_comparator_status"]=="PASS"
            assert result["demonstration_status"]=="VALIDATED",(sub,item["variant_id"],result["demonstration_reason"])
            assert result["marking_status"]=="VALIDATED"
    assert len(set_ids)==30


def test_q5_all_variants_run_marking_diagnosis_teaching_probe_and_evidence():
    with tempfile.TemporaryDirectory(prefix="methodmarker-s7-2025-q5-") as temp:
        store=open_store(Path(temp)/"synthetic.sqlite")
        try:
            report=_run_exact_variant_scenarios(2025,"P1",store,only_subquestions=set(SUBS))
            assert report["failure_count"]==0,report["failures"][:8]
            assert report["scenario_count"]>=1260
            for sub in SUBS:
                row=report["per_question"][f"2025_P1_Q{sub}"]
                assert row["correct_answers_accepted"]==30
                assert row["valid_alternatives_accepted"]==30
                assert row["supported_misconceptions_recognized"]>=30
                assert row["unsupported_work_not_misdiagnosed"]>=60
                assert row["variant_teaching_delivered_and_linked"]>=30
                assert row["variant_teaching_probes_correct"]>=30
            attempt_rows=store.conn.execute("SELECT attempt_id FROM attempt").fetchall()
            assert len(attempt_rows)==report["scenario_count"]
            assert all(store.get_attempt_provenance(row[0])=="synthetic" for row in attempt_rows)
        finally:
            store.close()


def test_actual_cli_q5_teaching_probe_and_variant_retry():
    targets={f"2025_P1_Q{sub}" for sub in SUBS}
    report=_run_cli_objective_smokes([2025],"P1",only_question_ids=targets)
    cases={row["question_id"]:row for row in report["cases"]}
    assert set(cases)==targets
    for qid,row in cases.items():
        assert row["attempt_link_matches"] and row["version_hash_present"] and row["probe_correct"],(qid,row)
        assert row["teaching_delivery_status"]=="PASS",(qid,row)
    blocked={"2025_P1_Q5.3.1","2025_P1_Q5.4","2025_P1_Q5.5"}
    for qid,row in cases.items():
        if qid in blocked:
            assert row["status"]=="CONTENT_BLOCKED",(qid,row)
            assert row["retry_status"]=="CONTENT_BLOCKED",(qid,row)
            assert row["retry_block_reason"]=="verified_exact_year_variant_pool_unavailable",(qid,row)
            assert not row["exact_year_variant_available"] and row["variant_attempt_count"]==0
        else:
            assert row["status"]=="PASS" and row["retry_status"]=="PASS",(qid,row)
            assert row["variant_attempt_provenance"]==["synthetic"]
