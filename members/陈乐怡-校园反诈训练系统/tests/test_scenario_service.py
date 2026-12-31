"""情景训练服务单元测试：剧本完整性、训练流程、异常与结算。"""
import pytest

from services.scenario_service import (
    TrainingError,
    build_training_result,
    get_answers,
    get_first_node,
    get_node,
    get_options,
    get_record,
    list_scenarios,
    start_training,
    submit_option,
    validate_scenario_graph,
)
from tests.conftest import option_id


class TestScenarioQuery:
    def test_list_active_scenarios(self, db):
        scenarios = list_scenarios(db)
        assert len(scenarios) == 12
        assert all(row["status"] == 1 for row in scenarios)
        fraud_types = {row["fraud_type"] for row in scenarios}
        assert len(fraud_types) >= 10

    def test_get_first_node(self, db):
        scenario = list_scenarios(db)[0]
        node = get_first_node(db, scenario["id"])
        assert node["node_key"] == "start"
        assert node["is_ending"] == 0
        assert len(get_options(db, node["id"])) >= 2

    def test_all_scenario_graphs_are_valid(self, db):
        for scenario in list_scenarios(db):
            assert validate_scenario_graph(db, scenario["id"]) is True

    def test_missing_node_returns_none(self, db):
        assert get_node(db, 1, "not-exists") is None


class TestStartTraining:
    def test_start_creates_ongoing_record(self, db):
        record_id = start_training(db, 1, 1)
        record = get_record(db, record_id, 1)
        assert record["status"] == "ongoing"
        assert record["current_node"] == "start"
        assert record["decisions"] == 0

    def test_start_unknown_scenario_raises(self, db):
        with pytest.raises(TrainingError, match="不存在"):
            start_training(db, 1, 9999)

    def test_start_disabled_scenario_raises(self, db):
        db.execute("UPDATE scenarios SET status = 0 WHERE id = 1")
        db.commit()
        with pytest.raises(TrainingError, match="已下架"):
            start_training(db, 1, 1)


class TestSubmitOption:
    def test_safe_path_finishes_with_full_score(self, db):
        record_id = start_training(db, 1, 1)
        result = submit_option(db, record_id, option_id(db, 1, "start", 20), 1)

        assert result["finished"] is True
        assert result["score"] == 100
        assert result["level"] == "优秀"

        record = get_record(db, record_id, 1)
        assert record["status"] == "finished"
        assert record["risky_count"] == 0
        assert len(get_answers(db, record_id)) == 1

    def test_risky_path_advances_to_next_node(self, db):
        record_id = start_training(db, 1, 1)
        result = submit_option(db, record_id, option_id(db, 1, "start", 0), 1)

        assert result["finished"] is False
        record = get_record(db, record_id, 1)
        assert record["status"] == "ongoing"
        assert record["current_node"] == "n2"
        assert record["decisions"] == 1
        assert record["risky_count"] == 1

    def test_invalid_option_raises(self, db):
        record_id = start_training(db, 1, 1)
        other_option = option_id(db, 2, "start", 0)
        with pytest.raises(TrainingError, match="选项无效"):
            submit_option(db, record_id, other_option, 1)

    def test_submit_after_finish_raises(self, db):
        record_id = start_training(db, 1, 1)
        submit_option(db, record_id, option_id(db, 1, "start", 20), 1)
        with pytest.raises(TrainingError, match="已结束"):
            submit_option(db, record_id, option_id(db, 1, "start", 20), 1)

    def test_other_user_cannot_submit(self, db):
        record_id = start_training(db, 1, 1)
        with pytest.raises(TrainingError, match="不存在"):
            submit_option(db, record_id, option_id(db, 1, "start", 20), 2)

    def test_build_result_summary(self, db):
        record_id = start_training(db, 1, 1)
        submit_option(db, record_id, option_id(db, 1, "start", 20), 1)
        data = build_training_result(db, record_id, 1)

        assert data["summary"]["score"] == 100
        assert data["summary"]["level"] == "优秀"
        assert len(data["answers"]) == 1

    def test_build_result_without_answers_raises(self, db):
        record_id = start_training(db, 1, 1)
        with pytest.raises(TrainingError, match="尚未产生"):
            build_training_result(db, record_id, 1)


class TestGraphValidation:
    def test_missing_next_node_is_rejected(self, db):
        db.execute(
            "UPDATE scene_options SET next_node_key = 'ghost' "
            "WHERE id = ?",
            (option_id(db, 1, "start", 20),),
        )
        db.commit()
        with pytest.raises(ValueError, match="不存在"):
            validate_scenario_graph(db, 1)

    def test_ending_node_with_options_is_rejected(self, db):
        ending = db.execute(
            "SELECT id FROM scene_nodes WHERE scenario_id = 1 AND is_ending = 1"
        ).fetchone()
        node = db.execute(
            "SELECT id FROM scene_nodes WHERE scenario_id = 1 AND node_key = 'start'"
        ).fetchone()
        db.execute(
            "UPDATE scene_options SET next_node_key = 'start' WHERE next_node_key = 'end_safe'"
        )
        db.execute("UPDATE scene_nodes SET is_ending = 1 WHERE id = ?", (node["id"],))
        db.commit()
        with pytest.raises(ValueError):
            validate_scenario_graph(db, 1)
