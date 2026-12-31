"""学习互动、成就、排行与证书服务测试。"""
import pytest

from services.engagement_service import (
    add_announcement,
    add_review,
    favorite_ids,
    is_favorite,
    list_announcements,
    list_favorites,
    rating_summary,
    toggle_announcement,
    toggle_favorite,
)
from services.gamification_service import (
    achievements,
    certificate_status,
    leaderboard,
)
from services.scenario_service import get_node, get_record, start_training, submit_option
from tests.conftest import option_id


def complete_scenario(db, user_id, scenario_id):
    record_id = start_training(db, user_id, scenario_id)
    for _ in range(10):
        record = get_record(db, record_id, user_id)
        if record["status"] == "finished":
            return record_id
        node = get_node(db, record["scenario_id"], record["current_node"])
        option = db.execute(
            "SELECT id FROM scene_options WHERE node_id = ? AND score = 20 LIMIT 1",
            (node["id"],),
        ).fetchone()
        submit_option(db, record_id, option["id"], user_id)
    raise AssertionError("训练未在预期步数内结束")


class TestFavorites:
    def test_toggle_favorite(self, db):
        assert toggle_favorite(db, 4, 1) is True
        assert is_favorite(db, 4, 1) is True
        assert favorite_ids(db, 4) == {1}
        assert len(list_favorites(db, 4)) == 1

        assert toggle_favorite(db, 4, 1) is False
        assert is_favorite(db, 4, 1) is False

    def test_toggle_missing_scenario(self, db):
        with pytest.raises(ValueError, match="不存在"):
            toggle_favorite(db, 4, 9999)


class TestReviews:
    def test_review_requires_finished_training(self, db):
        with pytest.raises(ValueError, match="完成"):
            add_review(db, 1, 4, 5, "很好")

    def test_add_and_update_review(self, db):
        complete_scenario(db, 4, 1)
        add_review(db, 1, 4, 5, "很有帮助")
        summary = rating_summary(db, 1)
        assert summary["count"] == 1
        assert summary["avg"] == 5.0

        add_review(db, 1, 4, 3, "更新评价")
        summary = rating_summary(db, 1)
        assert summary["count"] == 1
        assert summary["avg"] == 3.0

    def test_invalid_rating(self, db):
        complete_scenario(db, 4, 1)
        with pytest.raises(ValueError, match="1-5"):
            add_review(db, 1, 4, 6, "")


class TestAnnouncements:
    def test_add_and_toggle(self, db):
        announcement_id = add_announcement(db, "测试公告", "公告内容")
        assert len(list_announcements(db)) >= 1
        assert toggle_announcement(db, announcement_id) == 0
        ids = [row["id"] for row in list_announcements(db)]
        assert announcement_id not in ids

    def test_empty_announcement(self, db):
        with pytest.raises(ValueError):
            add_announcement(db, "", "内容")


class TestAchievements:
    def test_initial_badges_locked(self, db):
        data = achievements(db, 4)
        assert data["earned_count"] == 0
        assert data["quiz_best"] == 0

    def test_perfect_training_unlocks_badges(self, db):
        complete_scenario(db, 4, 1)
        data = achievements(db, 4)
        names = {item["name"] for item in data["badges"] if item["earned"]}
        assert "初出茅庐" in names
        assert "火眼金睛" in names

    def test_leaderboard_contains_active_student(self, db):
        complete_scenario(db, 4, 1)
        rows = leaderboard(db, "网络空间安全2024级1班")
        assert rows
        assert rows[0]["rank"] == 1
        assert rows[0]["avg_score"] == 100

    def test_certificate_requires_three_scenarios(self, db):
        complete_scenario(db, 4, 1)
        assert certificate_status(db, 4)["eligible"] is False
        complete_scenario(db, 4, 2)
        complete_scenario(db, 4, 3)
        status = certificate_status(db, 4)
        assert status["eligible"] is True
        assert status["avg"] == 100
        assert status["completed"] == 3
