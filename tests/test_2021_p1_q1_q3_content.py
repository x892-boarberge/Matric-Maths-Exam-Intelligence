import hashlib
import json
from pathlib import Path


ROOT = Path(__file__).resolve().parents[1]
PLAYBOOKS = ROOT / "data/processed/tutor/playbooks"
OBJECTIVES = ROOT / "data/processed/tutor/teaching_objectives"
POOLS = ROOT / "data/processed/tutor/variant_pools"
MANIFEST = ROOT / "docs/content-reviews/2021_P1_Q1_Q3_source_manifest.json"
EXAM_SHA256 = "C8ED5E69B594C2FA82A2F2377BA449BDAB55FDB5CC2401BB02C35A7632B330E5"
MEMO_SHA256 = "F7200245C6DC0EA0B22489EAC95F2AE7977E55D4877D9788291DA5FF6ECF4610"
EXPECTED = {
    "Q1": {
        "marks": 24,
        "answers": {
            "1.1.1": "x = 6 or x = -4",
            "1.1.2": "x = 2.19 or x = -0.69",
            "1.1.3": "-4 <= x <= -1",
            "1.1.4": "x = -3",
            "1.2": "(x, y) = (-2, 1/2)",
            "1.3": "n^2 - 4mp = -3mp < 0",
        },
    },
    "Q2": {
        "marks": 6,
        "answers": {
            "2.1": "x = 100",
            "2.2": "S_n = 1,000(1 - (0.9)^n)",
            "2.3": "S_infinity = 1,000",
        },
    },
    "Q3": {
        "marks": 11,
        "answers": {
            "3.1": "T_4 = -82",
            "3.2": "T_n = -n^2 + 26n - 170",
            "3.3": "T_73 and T_74",
            "3.4": "Add 2",
        },
    },
}


def read_json(path):
    return json.loads(path.read_text(encoding="utf-8"))


def test_source_manifest_pins_official_dbe_sources_and_total_coverage():
    manifest = read_json(MANIFEST)
    assert manifest["content_status"] == "draft_formative_only"
    assert manifest["independent_math_review_status"] == "pending"
    assert manifest["activation_status"].startswith("inactive_")
    assert manifest["official_sources"]["exam"]["sha256"] == EXAM_SHA256
    assert manifest["official_sources"]["memorandum"]["sha256"] == MEMO_SHA256
    assert hashlib.sha256((ROOT / manifest["official_sources"]["exam"]["local_path"]).read_bytes()).hexdigest().upper() == EXAM_SHA256
    assert hashlib.sha256((ROOT / manifest["official_sources"]["memorandum"]["local_path"]).read_bytes()).hexdigest().upper() == MEMO_SHA256
    coverage = manifest["official_question_coverage"]
    assert sum(coverage[question]["official_marks"] for question in ("Q1", "Q2", "Q3")) == 41
    assert manifest["official_question_coverage"]["batch_total"] == {
        "official_question_families": 3,
        "official_subquestions": 13,
        "official_marks": 41,
    }


def test_playbooks_cover_each_source_subquestion_and_preserve_mark_totals():
    for question, contract in EXPECTED.items():
        playbook = read_json(PLAYBOOKS / f"2021_P1_{question}.json")
        assert playbook["content_status"] == "draft_formative_only"
        assert playbook["assessment_eligibility"] == "formative_only"
        assert playbook["formal_mastery_eligible"] is False
        assert playbook["source"]["exam_sha256"] == EXAM_SHA256
        assert playbook["source"]["memo_sha256"] == MEMO_SHA256
        assert playbook["question_marks_source_total"] == contract["marks"]
        assert set(playbook["subquestions"]) == set(contract["answers"])
        assert sum(item["marks"] for item in playbook["subquestions"].values()) == contract["marks"]
        for number, answer in contract["answers"].items():
            item = playbook["subquestions"][number]
            assert answer in item["expected"]
            if number == "1.2":
                assert "(x, y) = (-1, 1)" in item["expected"]
            if number == "1.3":
                assert "Since m > 0 and p > 0" in item["demonstration"]
                assert "Delta < 0" in item["demonstration"]
                assert "roots x are non-real" in item["expected"]
            assert item["question_id"] == f"2021_P1_Q{number}"
            assert item["official_memo_methods"]
            assert item["memo_marks"]
            assert item["teaching_objective_ids"]
            assert item["diagnosis_contract"]["missing_evidence"]
            assert item["diagnosis_contract"]["possible_foundation_probe"]
            for objective_id in item["teaching_objective_ids"]:
                filename = objective_id.removesuffix("_V1") + ".json"
                objective = read_json(OBJECTIVES / filename)
                assert objective["objective_id"] == objective_id
                assert objective["question_id"] == item["question_id"]
                assert objective["skill_id"] == item["skill_id"]
                assert objective["lesson"]["probe"]["expected"]
                assert objective["diagnostic_boundary"]


def test_q1_1_1_factor_variants_are_distinct_correct_and_mark_equivalent():
    pool = read_json(POOLS / "2021_P1_Q1.1.1_pool.json")
    variants = pool["variants"]
    assert pool["content_status"] == "draft_formative_only"
    assert pool["formal_mastery_eligible"] is False
    assert pool["independent_math_review_status"] == "pending"
    assert len(variants) == 10
    assert len({item["variant_id"] for item in variants}) == 10
    for item in variants:
        k = item["parameters"]["k"]
        n = item["parameters"]["n"]
        assert n == k * k - 1
        assert item["variant_question"].endswith(f"- {n} = 0.")
        assert sum(step["marks"] for step in item["step_scheme"]) == 3
        assert item["source_question_id"] == "2021_P1_Q1"
        assert item["source_subquestion"] == "1.1.1"
        assert item["skill_id"] == "algebra.quadratic"
        assert f"x = {k + 1}" in item["expected_answer"]
        assert f"x = {1 - k}" in item["expected_answer"]
        assert (k + 1) ** 2 - 2 * (k + 1) - n == 0
        assert (1 - k) ** 2 - 2 * (1 - k) - n == 0


def test_q1_1_3_inequality_variants_have_correct_closed_intervals_and_marks():
    pool = read_json(POOLS / "2021_P1_Q1.1.3_pool.json")
    variants = pool["variants"]
    assert len(variants) == 10
    assert len({item["variant_id"] for item in variants}) == 10
    assert pool["formal_mastery_eligible"] is False
    for item in variants:
        b = item["parameters"]["b"]
        c = item["parameters"]["c"]
        r1, r2 = item["parameters"]["positive_root_magnitudes"]
        lower, upper = -r2, -r1
        assert b == r1 + r2
        assert c == r1 * r2
        assert f"x^2 + {b}x <= -{c}" in item["variant_question"]
        assert item["expected_answer"] == f"{lower} <= x <= {upper}"
        assert (lower**2 + b * lower + c) == 0
        assert (upper**2 + b * upper + c) == 0
        assert sum(step["marks"] for step in item["step_scheme"]) == 4
        assert item["source_subquestion"] == "1.1.3"


def test_q3_1_next_term_variants_extend_constant_second_difference():
    pool = read_json(POOLS / "2021_P1_Q3.1_pool.json")
    variants = pool["variants"]
    assert len(variants) == 10
    assert len({item["variant_id"] for item in variants}) == 10
    assert pool["formal_mastery_eligible"] is False
    for item in variants:
        p = item["parameters"]
        d1 = p["T2"] - p["T1"]
        d2 = p["T3"] - p["T2"]
        dd = d2 - d1
        d3 = d2 + dd
        expected = p["T3"] + d3
        assert (p["d1"], p["d2"], p["dd"], p["d3"]) == (d1, d2, dd, d3)
        assert item["expected_answer"] == f"T_4 = {expected}"
        assert sum(step["marks"] for step in item["step_scheme"]) == 1
        assert item["source_subquestion"] == "3.1"


def test_existing_templates_are_not_misrepresented_as_new_or_activated():
    manifest = read_json(MANIFEST)
    reused = {entry["path"] for entry in manifest["existing_templates_reused_without_modification"]}
    assert reused == {
        "data/processed/tutor/question_templates/template_2021_P1_Q1.json",
        "data/processed/tutor/question_templates/template_2021_P1_Q2.json",
        "data/processed/tutor/question_templates/template_2021_P1_Q3.json",
    }
    identities = manifest["proposed_variant_pool_identities"]
    assert sum(item["variant_count"] for item in identities) == 30
    for identity in identities:
        pool_path = ROOT / identity["path"]
        assert hashlib.sha256(pool_path.read_bytes()).hexdigest().upper() == identity["sha256"]
        pool = read_json(pool_path)
        assert [item["variant_id"] for item in pool["variants"]] == identity["variant_ids"]
        assert pool["independent_math_review_status"] == "pending"
        assert pool["formal_mastery_eligible"] is False
    assert any("Q2 template's parameter ranges" in note for note in manifest["known_integration_limitations"])
