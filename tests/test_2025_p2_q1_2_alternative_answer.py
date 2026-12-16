from src.tutor import step_grader
from src.tutor.step_grader import grade_steps


def _isolate_q12_base_method_csv(tmp_path, monkeypatch):
    csv_path = tmp_path / "memo_step_marks_2025_P2.csv"
    csv_path.write_text(
        "question_id,method_group,step_index,step_description,marks,memo_line,"
        "acceptable_forms,skill_id,method_tag,is_final,match_mode\n"
        "2025_P2_Q1.2,A,1,Substitute 5,1,"
        "y_hat=331397.20-22988.32(5),"
        "y_hat=331397.20-22988.32(5),statistics.regression,regression,false,exact\n"
        "2025_P2_Q1.2,A,2,Answer,1,y_hat=216455.60,"
        "y_hat=216455.60|216455.60,statistics.regression,regression,true,exact\n",
        encoding="utf-8",
    )
    monkeypatch.setattr(step_grader, "CSV_DIR", tmp_path)


def test_direct_calculator_regression_result_uses_its_own_two_mark_method_group():
    result = grade_steps("2025_P2_Q1.2", ["R 216 455.61"])

    assert result["total_marks"] == 2
    assert result["awarded_marks"] == 2
    assert all(step["matched"] for step in result["steps"])


def test_nearby_unsupported_prediction_is_not_accepted_by_alternative_route():
    result = grade_steps("2025_P2_Q1.2", ["R 216 455.62"])

    assert result["total_marks"] == 2
    assert result["awarded_marks"] == 0


def test_template_official_answer_only_route_loads_without_alternative_csv(tmp_path, monkeypatch):
    _isolate_q12_base_method_csv(tmp_path, monkeypatch)

    result = grade_steps("2025_P2_Q1.2", ["R 216 455.61"])

    assert result["total_marks"] == 2
    assert result["awarded_marks"] == 2
    assert len(result["steps"]) == 1
    assert result["steps"][0]["desc"] == "Official alternative: direct_calculator_regression"
    assert result["steps"][0]["match_status"] == "MATCHED"


def test_template_official_answer_only_route_rejects_unsupported_near_miss(tmp_path, monkeypatch):
    _isolate_q12_base_method_csv(tmp_path, monkeypatch)

    result = grade_steps("2025_P2_Q1.2", ["R 216 455.62"])

    assert result["total_marks"] == 2
    assert result["awarded_marks"] == 0
    assert not any(step["matched"] for step in result["steps"])


def test_method_required_template_route_does_not_award_answer_only_full_marks(tmp_path, monkeypatch):
    _isolate_q12_base_method_csv(tmp_path, monkeypatch)

    result = grade_steps("2025_P2_Q1.2", ["216455.60"])

    assert result["total_marks"] == 2
    assert result["awarded_marks"] == 1
    assert result["steps"][-1]["desc"] == "Answer"
