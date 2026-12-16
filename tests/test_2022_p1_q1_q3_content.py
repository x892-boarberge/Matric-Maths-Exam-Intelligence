import json
from pathlib import Path


ROOT = Path(__file__).resolve().parents[1]
TEMPLATES = ROOT / "data/processed/tutor/question_templates"
PLAYBOOKS = ROOT / "data/processed/tutor/playbooks"
OBJECTIVES = ROOT / "data/processed/tutor/teaching_objectives"
EXAM_SHA256 = "4ACCF6359531A294ED93EFD23B6190FD857928CB86FA290543EFD4380C3551BC"
MEMO_SHA256 = "CEEF63FFDD41E709990DF8B81FCAFB4893745A5E7E9F2CA56516D4C72F70AE2A"


def read_json(path):
    return json.loads(path.read_text(encoding="utf-8"))


def by_number(template):
    return {item["n"]: item for item in template["subquestions"]}


def test_2022_p1_q1_q3_templates_and_playbooks_cover_source_subquestions():
    expected = {
        "Q1": {"1.1.1", "1.1.2", "1.1.3", "1.1.4", "1.2", "1.3", "1.4"},
        "Q2": {"2.1.1", "2.1.2", "2.1.3", "2.2"},
        "Q3": {"3.1", "3.2", "3.3", "3.4"},
    }
    marks = {"Q1": 25, "Q2": 14, "Q3": 10}

    for question, subquestions in expected.items():
        template = read_json(TEMPLATES / f"template_2022_P1_{question}.json")
        playbook = read_json(PLAYBOOKS / f"2022_P1_{question}.json")
        assert set(by_number(template)) == subquestions
        assert set(playbook["subquestions"]) == subquestions
        assert sum(item["marks"] for item in template["subquestions"]) == marks[question]
        assert sum(item["marks"] for item in playbook["subquestions"].values()) == marks[question]
        assert template["source"]["exam_sha256"] == EXAM_SHA256
        assert template["source"]["memo_sha256"] == MEMO_SHA256
        assert playbook["source"]["exam_sha256"] == EXAM_SHA256
        assert playbook["source"]["memo_sha256"] == MEMO_SHA256
        assert template["source"]["content_status"] == "draft_formative_only"
        assert playbook["content_status"] == "draft_formative_only"


def test_2022_p1_q1_q2_q3_objectives_join_by_question_and_skill():
    for question in ("Q1", "Q2", "Q3"):
        template = by_number(read_json(TEMPLATES / f"template_2022_P1_{question}.json"))
        playbook = read_json(PLAYBOOKS / f"2022_P1_{question}.json")["subquestions"]
        for number, item in playbook.items():
            template_item = template[number]
            assert template_item["skill_id"] == item["skill_id"]
            assert item["teaching_objective_ids"]
            for objective_id in item["teaching_objective_ids"]:
                filename = objective_id.removesuffix("_V1") + ".json"
                objective = read_json(OBJECTIVES / filename)
                assert objective["objective_id"] == objective_id
                assert objective["question_id"] == item["question_id"]
                assert objective["skill_id"] == item["skill_id"]
                assert objective["lesson"]["probe"]["expected"]
                assert objective["diagnostic_boundary"]


def test_2022_p1_q1_official_answers_and_marks_include_all_of_q1_4():
    template = by_number(read_json(TEMPLATES / "template_2022_P1_Q1.json"))
    playbook = read_json(PLAYBOOKS / "2022_P1_Q1.json")["subquestions"]
    expected = {
        "1.1.1": "x = 2 or x = -2",
        "1.1.2": "x = 2.82 or x = 0.18",
        "1.1.3": "x < -9 or x > 10",
        "1.1.4": "x = 16 or x = 9",
        "1.2": "(x, y) = (2, 2) or (x, y) = (-1, -4)",
        "1.3": "2*(11*5^n), which is even.",
        "1.4": "x = -2 and y = -2",
    }
    assert set(template) == set(expected)
    for number, answer in expected.items():
        assert answer in playbook[number]["expected"]
    assert len(playbook["1.2"]["official_memo_methods"]) == 4
    q12_demo = playbook["1.2"]["demonstration"]
    assert "Method C:" in q12_demo and "Method D:" in q12_demo
    assert "y is nonzero" in q12_demo and "x is nonzero" in q12_demo
    assert "y^2 + 2y - 8 = 0" in q12_demo
    assert "x^2 - x - 2 = 0" in q12_demo
    assert "sqrt(96^x)" in template["1.4"]["prompt_template"]
    assert "96^(x/2)" not in template["1.4"]["prompt_template"]


def test_2022_p1_q2_answers_and_source_mark_total_q2_1_3_is_three():
    template = by_number(read_json(TEMPLATES / "template_2022_P1_Q2.json"))
    playbook = read_json(PLAYBOOKS / "2022_P1_Q2.json")
    expected = {
        "2.1.1": "r = 2",
        "2.1.2": "7 additional terms (13 terms in total)",
        "2.1.3": "S_infinity = 896",
        "2.2": "k = 10",
    }
    for number, answer in expected.items():
        assert answer in playbook["subquestions"][number]["expected"]
        assert template[number]["marks"] == playbook["subquestions"][number]["marks"]
    assert playbook["subquestions"]["2.1.3"]["marks"] == 3
    assert "four 1-mark rows" in playbook["subquestions"]["2.1.3"]["integration_note"]
    assert playbook["runtime_marking_status"].startswith("blocked_")


def test_2022_p1_q3_uses_original_memo_content_and_preserves_mapping_blocker():
    template = by_number(read_json(TEMPLATES / "template_2022_P1_Q3.json"))
    playbook = read_json(PLAYBOOKS / "2022_P1_Q3.json")
    q3 = playbook["subquestions"]
    assert template["3.2"]["expected_fn"] == "T_60 = 3849"
    assert "3849" in q3["3.2"]["expected"]
    assert "2p + 5" in q3["3.3"]["expected"]
    assert "T_76 and T_77" in q3["3.4"]["expected"]
    assert q3["3.2"]["marks"] == 2
    assert q3["3.3"]["marks"] == 3
    blocker = playbook["integration_blocker"]
    assert blocker["affected_ids"] == ["2022_P1_Q3.2", "2022_P1_Q3.3", "2022_P1_Q3.4"]
    assert blocker["official_printed_page"] == 9
    assert playbook["source"]["memo_sha256"] == MEMO_SHA256
    assert "T_n=-n^2+26n-170" in blocker["export_conflict"]
    assert playbook["runtime_marking_status"].startswith("blocked_")
