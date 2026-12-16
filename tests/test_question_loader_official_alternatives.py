from src.tutor import question_loader


def test_subquestion_info_preserves_structured_official_alternative_routes(monkeypatch):
    routes = [
        {
            "answer": "R216 455.60",
            "method_group": "A",
            "route": "substitution_using_displayed_rounded_regression_line",
            "marks": 2,
            "method_evidence_required": True,
        },
        {
            "answer": "R216 455.61",
            "method_group": "B",
            "route": "direct_calculator_regression",
            "marks": 2,
            "method_evidence_required": False,
        },
    ]
    template = {
        "subquestions": [{
            "n": "1.2",
            "skill_id": "stats.regression.predict",
            "prompt_template": "Predict the selling price of a 5-year-old car.",
            "expected_fn": "R216 455.60",
            "official_acceptable_answers": routes,
            "given_from": ["1.1"],
            "requires_skills": ["stats.regression"],
        }]
    }
    monkeypatch.setattr(question_loader, "load_template_for", lambda _: template)

    result = question_loader.subquestion_info("2025_P2_Q1.2")

    assert result["official_acceptable_answers"] == routes
    assert result["official_acceptable_answers"] is not routes


def test_subquestion_info_preserves_source_supplied_data(monkeypatch):
    supplied = {
        "player_count": 9,
        "known_score_count": 8,
        "known_scores": [11, 14, 19, 20, 8, 10, 2, 14],
        "mean": 12,
    }
    template = {"subquestions": [{"n": "2.2", "provided_data": supplied}]}
    monkeypatch.setattr(question_loader, "load_template_for", lambda _: template)

    result = question_loader.subquestion_info("2025_P2_Q2.2")

    assert result["provided_data"] == supplied
    assert result["provided_data"] is not supplied


def test_integrated_2025_p2_templates_load_alternative_answers_and_question_data():
    q12 = question_loader.subquestion_info("2025_P2_Q1.2")
    assert q12["marks"] == 2
    assert q12["official_acceptable_answers"] == [
        {
            "answer": "R216 455.60",
            "method_group": "A",
            "route": "substitution_using_displayed_rounded_regression_line",
            "marks": 2,
            "method_evidence_required": True,
        },
        {
            "answer": "R216 455.61",
            "method_group": "B",
            "route": "direct_calculator_regression",
            "marks": 2,
            "method_evidence_required": False,
        },
    ]

    q22 = question_loader.subquestion_info("2025_P2_Q2.2")
    assert q22["provided_data"] == {
        "player_count": 9,
        "known_score_count": 8,
        "known_scores": [11, 14, 19, 20, 8, 10, 2, 14],
        "mean": 12,
    }
    assert "The 9th player scored 10" not in q22["prompt_template"]
