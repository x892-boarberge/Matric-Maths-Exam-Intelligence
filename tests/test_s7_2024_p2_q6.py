from __future__ import annotations

import csv
import json
import math
from fractions import Fraction

import pytest

from scripts.cli_tutor import _load_variant_pool_for_problem
from src.tutor.diagnosis import diagnose
from src.tutor.question_loader import load_year_questions
from src.tutor.step_grader import grade_steps_inline, load_steps
from src.tutor.variant_pool_identity import validate_variant_identity
from src.tutor.whole_paper_quality_gate import ROOT


SUBS = ("6.1.1", "6.1.2", "6.2", "6.3.1", "6.3.2")
SKILLS = {
    "6.1.1": "trig.compound.prove",
    "6.1.2": "trig.identity.prove",
    "6.2": "trig.equation",
    "6.3.1": "trig.maximum",
    "6.3.2": "trig.equation",
}
OFFICIAL_MARKS = {"6.1.1": 2, "6.1.2": 6, "6.2": 6, "6.3.1": 3, "6.3.2": 1}


def _read(path):
    return json.loads(path.read_text(encoding="utf-8"))


def _pool(sub):
    return _read(ROOT / "data/processed/tutor/variant_pools" / f"2024_P2_Q{sub}_pool.json")


def _diagnostic_row(sub):
    refs = {"6.3.2": "6.3.1;6.3.2"}
    ref = refs.get(sub, sub)
    with (ROOT / "data/processed/diagnostics/diagnostic_errors_v9.csv").open(
        newline="", encoding="utf-8-sig"
    ) as stream:
        rows = csv.DictReader(stream)
        return next(
            row for row in rows
            if row["year"] == "2024"
            and row["paper"] == "P2"
            and row["question_number"] == "6"
            and row["subquestion_ref"] == ref
            and row["source_section"] == "errors"
        )


def _runtime_questions():
    return {item.problem_id: item for item in load_year_questions(2024, paper="P2")}


def _validate_variant(item, sub):
    assert item["source_year"] == 2024
    assert item["source_paper"] == "P2"
    assert item["source_question_id"] == "2024_P2_Q6"
    assert item["source_subquestion"] == sub
    assert item["skill_id"] == SKILLS[sub]
    assert validate_variant_identity(
        item, year=2024, paper="P2", subquestion=sub, skill_id=SKILLS[sub]
    ) is None


def test_q6_source_wording_marks_template_overrides_and_runtime_ids():
    playbook = _read(ROOT / "data/processed/tutor/playbooks/2024_P2_Q6.json")
    template = _read(ROOT / "data/processed/tutor/question_templates/template_2024_P2_Q6.json")
    assert (ROOT / "data/raw/exams/2024_nov_p2_exam_maths.pdf").is_file()
    assert (ROOT / "data/raw/memos/2024_nov_p2_memo_maths.pdf").is_file()
    assert (ROOT / "data/processed/diagrams/extracted/2024_P2_p08i1_1.png").is_file()
    assert playbook["source"]["exam_printed_page"] == 8
    assert playbook["source"]["memo_printed_pages"] == {"6.1.1-6.2": 14, "6.3.1-6.3.2": 15}
    assert playbook["source_question_text"].count("6.1.1") == 1
    assert "sqrt(6sin^2 x-11cos(90°+x)+7)" in playbook["source_question_text"]
    assert "(0°;360°)" in playbook["source_question_text"]
    assert "(0°;360°]" in playbook["source_question_text"]
    assert playbook["total_marks"] == sum(OFFICIAL_MARKS.values()) == 18
    assert {item["n"]: item["marks"] for item in template["subquestions"]} == OFFICIAL_MARKS
    assert playbook["diagram"]["status"].startswith("No source diagram is required")
    assert "no new teaching image" in playbook["diagram"]["visual_support_note"].lower()

    template_items = {item["n"]: item for item in template["subquestions"]}
    assert template_items["6.2"]["prompt_template"] == "Solve f(x) = 2 in [0;360]."
    assert template_items["6.3.2"]["prompt_template"] == "Smallest x for max in (0;360)."
    overrides = {(item["file"], item["field"]): item for item in playbook["template_source_overrides"]}
    q62 = overrides[("data/processed/tutor/question_templates/template_2024_P2_Q6.json", "subquestions[n=6.2].prompt_template")]
    q632 = overrides[("data/processed/tutor/question_templates/template_2024_P2_Q6.json", "subquestions[n=6.3.2].prompt_template")]
    assert "(0°;360°)" in q62["official_source_text"]
    assert "(0°;360°]" in q632["official_source_text"]
    compiled = _read(ROOT / "data/processed/tutor/templates/templates_2024_P2.json")
    compiled_q6 = next(question for question in compiled if question.get("source", {}).get("question_number") == "6")
    assert compiled_q6["stem_text_clean"] == ""
    assert compiled_q6["stem_text"].startswith("6.1.1 Use the compound angle identity")
    assert "6.3" not in compiled_q6["stem_text"]
    compiled_overrides = {
        item["field"]: item for item in playbook["template_source_overrides"]
        if item.get("file") == "data/processed/tutor/templates/templates_2024_P2.json"
    }
    assert compiled_overrides["question[n=6].stem_text_clean"]["compiled_value"] == ""
    assert "Q6.1.1 prompt" in compiled_overrides["question[n=6].stem_text"]["compiled_text_issue"]
    assert playbook["template_skill_id_differences"]
    assert {item["subquestion"]: item["runtime_skill_id"] for item in playbook["runtime_skill_alignment"]} == SKILLS
    assert set(playbook["subquestions"]) == set(SUBS)
    for sub in SUBS:
        item = playbook["subquestions"][sub]
        assert item["question_id"] == f"2024_P2_Q{sub}"
        assert item["skill_id"] == SKILLS[sub]
        assert item["memo_marks_total"] == OFFICIAL_MARKS[sub]
        assert item["teaching_objective_ids"]
        assert len(item["hint_ladder"]) == 3
        assert "See alternate" not in json.dumps(item)


def test_linked_q611_and_q612_pools_validate_all_variants_and_identities():
    pool11 = _pool("6.1.1")
    pool12 = _pool("6.1.2")
    assert pool11["activation_status"] == pool12["activation_status"] == "draft_only_pending_P2_completion_ledger_approval"
    assert len(pool11["variants"]) == len(pool12["variants"]) == 30
    ids11 = [item["variant_set_id"] for item in pool11["variants"]]
    ids12 = [item["variant_set_id"] for item in pool12["variants"]]
    assert ids11 == ids12 == [f"2024_P2_Q6_TRIG_LINKED_{i:02d}" for i in range(1, 31)]
    for index, (item11, item12) in enumerate(zip(pool11["variants"], pool12["variants"]), 1):
        k = item11["parameters"]["angle_multiplier"]
        assert k == item12["parameters"]["angle_multiplier"] == index
        _validate_variant(item11, "6.1.1")
        _validate_variant(item12, "6.1.2")
        assert "in the diagram" not in item11["variant_question"].lower()
        assert "in the diagram" not in item12["variant_question"].lower()
        Y = "y" if k == 1 else f"{k} y"
        assert f"cos(x+{Y})" in item11["expected_answer"]
        xdeg, ydeg = 5.0, 2.0
        yk = k * ydeg
        rad = math.pi / 180
        numerator = math.cos((90 - xdeg) * rad) * math.cos(yk * rad) + math.sin(-yk * rad) * math.cos((180 + xdeg) * rad)
        denominator = math.cos(xdeg * rad) * math.cos((360 + yk) * rad) + math.sin((360 - xdeg) * rad) * math.sin(yk * rad)
        assert math.isclose(numerator / denominator, math.tan((xdeg + yk) * rad), rel_tol=1e-12, abs_tol=1e-12)


def test_q62_pool_has_30_valid_factor_families_and_verified_interval_roots():
    pool = _pool("6.2")
    assert pool["activation_status"] == "draft_only_pending_P2_completion_ledger_approval"
    assert len(pool["variants"]) == 30
    assert len({item["variant_set_id"] for item in pool["variants"]}) == 30
    source = pool["variants"][0]["parameters"]
    assert (source["quadratic_sin_squared"], source["quadratic_sin"], source["radicand_constant"]) == (6, 11, 7)
    assert (source["factor_sin_valid_num"], source["factor_sin_valid_den"], source["factor_sin_impossible_num"], source["factor_sin_impossible_den"]) == (1, 3, 3, 2)
    for item in pool["variants"]:
        _validate_variant(item, "6.2")
        p = item["parameters"]
        u, v = p["factor_sin_valid_den"], p["factor_sin_valid_num"]
        w, z = p["factor_sin_impossible_den"], p["factor_sin_impossible_num"]
        a, b, d = p["quadratic_sin_squared"], p["quadratic_sin"], p["radicand_constant"]
        assert a == u * w
        assert b == u * z + v * w
        assert d == v * z + 4
        assert 0 < v / u < 1 and z / w > 1
        assert math.isclose(a * (-(v / u)) ** 2 + b * (-(v / u)) + d, 4.0, abs_tol=1e-12)
        assert "(0°;360°)" in item["variant_question"]
        ref = math.degrees(math.asin(v / u))
        roots = (180 + ref, 360 - ref)
        assert all(0 < root < 360 for root in roots)
        assert math.isclose(math.sin(math.radians(roots[0])), -v / u, abs_tol=1e-12)
        assert math.isclose(math.sin(math.radians(roots[1])), -v / u, abs_tol=1e-12)


def test_linked_q631_q632_maximum_pools_have_distinct_verified_coefficients():
    pool31, pool32 = _pool("6.3.1"), _pool("6.3.2")
    assert pool31["activation_status"] == pool32["activation_status"] == "draft_only_pending_P2_completion_ledger_approval"
    assert len(pool31["variants"]) == len(pool32["variants"]) == 30
    pairs31 = [(v["parameters"]["coefficient_numerator"], v["parameters"]["coefficient_denominator"]) for v in pool31["variants"]]
    pairs32 = [(v["parameters"]["coefficient_numerator"], v["parameters"]["coefficient_denominator"]) for v in pool32["variants"]]
    assert pairs31 == pairs32 and pairs31[0] == (4, 3)
    assert len({Fraction(n, d) for n, d in pairs31}) == 30
    ids31 = [v["variant_set_id"] for v in pool31["variants"]]
    ids32 = [v["variant_set_id"] for v in pool32["variants"]]
    assert ids31 == ids32 == [f"2024_P2_Q6_MAX_LINKED_{i:02d}" for i in range(1, 31)]
    for item31, item32, (n, d) in zip(pool31["variants"], pool32["variants"], pairs31):
        _validate_variant(item31, "6.3.1")
        _validate_variant(item32, "6.3.2")
        assert f"({n}-{2*n} sin^2 x)/{d}" in item31["variant_question"]
        assert f"({n}-{2*n} sin^2 x)/{d}" in item32["variant_question"]
        assert Fraction(item31["expected_answer"].split("=")[-1]) == Fraction(n, d)
        for x in (13.0, 41.0, 180.0):
            gx = (n - 2 * n * math.sin(math.radians(x)) ** 2) / d
            cosine_form = n * math.cos(math.radians(2 * x)) / d
            assert math.isclose(gx, cosine_form, rel_tol=1e-12, abs_tol=1e-12)
        assert item32["expected_answer"].startswith("x=180")


def test_all_150_pool_demonstrations_and_alternatives_score_their_declared_marks():
    for sub in SUBS:
        pool = _pool(sub)
        for item in pool["variants"]:
            result = grade_steps_inline(item["step_scheme"], item["demonstration"].splitlines())
            assert result["awarded_marks"] == result["total_marks"] == OFFICIAL_MARKS[sub]
            if item.get("alternative_working"):
                result = grade_steps_inline(item["step_scheme"], item["alternative_working"])
                assert result["awarded_marks"] == result["total_marks"] == OFFICIAL_MARKS[sub]
            if item.get("additional_alternative_working"):
                result = grade_steps_inline(item["step_scheme"], item["additional_alternative_working"])
                assert result["awarded_marks"] == result["total_marks"] == OFFICIAL_MARKS[sub]


def test_dbe_evidence_and_objectives_are_scoped_and_not_activated():
    playbook = _read(ROOT / "data/processed/tutor/playbooks/2024_P2_Q6.json")
    terms = {
        "6.1.1": "derive",
        "6.1.2": "reduction formulae",
        "6.2": "factorise",
        "6.3.1": "maximum",
        "6.3.2": "excluded",
    }
    for sub in SUBS:
        item = playbook["subquestions"][sub]
        objective_id = item["teaching_objective_ids"][0]
        objective_path = objective_id.removesuffix("_V1") + ".json"
        objective = _read(ROOT / "data/processed/tutor/teaching_objectives" / objective_path)
        row = _diagnostic_row(sub)
        assert objective["question_id"] == f"2024_P2_Q{sub}"
        assert objective["skill_id"] == SKILLS[sub]
        assert objective["trigger_misconception"] is None
        assert objective["dbe_source"]["source_dataset"] == "data/processed/diagnostics/diagnostic_errors_v9.csv"
        assert objective["dbe_source"]["page_reference_status"] == "not recorded in processed row"
        assert "hypothetical" in objective["authoring_note"].lower()
        assert row["source"] == "DBE diagnostic" and row["source_section"] == "errors"
        assert terms[sub] in row["error_text"].lower()


def test_current_interval_diagnosis_and_correct_answer_control():
    error = diagnose(
        "trig.equation",
        "x=199.47+360k",
        "x=199.47 or x=340.53",
        prompt="Solve the trigonometric equation in the interval (0°;360°).",
        question_id="2024_P2_Q6.2",
        learner_lines=["x=199.47+360k"],
    )
    assert error.misconception_id == "M_TRIG_EQ_GENERAL_WHEN_INTERVAL"
    correct = diagnose(
        "trig.equation",
        "x=199.47 or x=340.53",
        "x=199.47 or x=340.53",
        prompt="Solve in the interval (0°;360°).",
        question_id="2024_P2_Q6.2",
        learner_lines=["x=199.47", "x=340.53"],
    )
    assert correct.misconception_id is None


def test_runtime_skills_match_and_cli_keeps_all_q6_pools_hidden_pending_ledger():
    problems = _runtime_questions()
    for sub in SUBS:
        question = problems[f"2024_P2_Q{sub}"]
        assert question.skill_id == SKILLS[sub]
        assert _load_variant_pool_for_problem(question, sub) == []


@pytest.mark.xfail(strict=True, reason="Integrator-owned answer CSV has Q6.2 as 5 marks; official exam/memo assigns 6.")
def test_shared_q62_answer_total_matches_official_total():
    answer_csv = ROOT / "data/processed/memo_answers/memo_answers_2024_P2.csv"
    with answer_csv.open(encoding="utf-8-sig", newline="") as stream:
        row = next(row for row in csv.DictReader(stream) if row["question_number"] == "6" and row["subquestion"] == "6.2")
    assert int(row["marks"]) == OFFICIAL_MARKS["6.2"]


@pytest.mark.xfail(strict=True, reason="Integrator-owned proof-step CSV has Q6.2 as 5 marks; official exam/memo assigns 6.")
def test_shared_q62_proof_step_total_matches_official_total():
    steps = load_steps(question_id="2024_P2_Q6.2")["2024_P2_Q6.2"]
    assert sum(step["marks"] for step in steps) == OFFICIAL_MARKS["6.2"]


@pytest.mark.xfail(strict=True, reason="Compiled P2 aggregate reports Q6.2 as 5 marks; official exam/memo assigns 6.")
def test_compiled_q62_mark_total_matches_official_total():
    aggregate = _read(ROOT / "data/processed/tutor/templates/templates_2024_P2.json")
    q6 = next(question for question in aggregate if question.get("source", {}).get("question_number") == "6")
    q62 = next(item for item in q6["subquestions"] if item["n"] == "6.2")
    assert q62["marks"] == OFFICIAL_MARKS["6.2"]


@pytest.mark.xfail(strict=True, reason="Compiled P2 aggregate totals Q6 at 17; official exam page totals 18.")
def test_compiled_q6_total_marks_matches_official_total():
    aggregate = _read(ROOT / "data/processed/tutor/templates/templates_2024_P2.json")
    q6 = next(question for question in aggregate if question.get("source", {}).get("question_number") == "6")
    assert q6["total_marks"] == sum(OFFICIAL_MARKS.values())
