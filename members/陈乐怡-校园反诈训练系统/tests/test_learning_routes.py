"""学习互动路由集成测试。"""
from services.scenario_service import get_node, get_record, start_training, submit_option
from tests.conftest import option_id
from tests.test_engagement_service import complete_scenario


class TestHistoryAndReview:
    def test_history_shows_ongoing_and_finished(self, client, login, db):
        login()
        start_training(db, 4, 1)
        complete_scenario(db, 4, 2)
        response = client.get("/training/history")
        text = response.get_data(as_text=True)
        assert response.status_code == 200
        assert "进行中" in text
        assert "已完成" in text

    def test_risk_book_shows_risky_choice(self, client, login, db):
        login()
        record_id = start_training(db, 4, 1)
        submit_option(db, record_id, option_id(db, 1, "start", 0), 4)
        response = client.get("/review")
        text = response.get_data(as_text=True)
        assert "错题本" in text
        assert "添加客服" in text


class TestFavorites:
    def test_toggle_and_list(self, client, login, db):
        login()
        response = client.post("/favorites/1/toggle", follow_redirects=True)
        assert "已加入收藏" in response.get_data(as_text=True)
        response = client.get("/favorites")
        assert "兼职刷单" in response.get_data(as_text=True)

        client.post("/favorites/1/toggle", follow_redirects=True)
        response = client.get("/favorites")
        assert "还没有收藏任何情景" in response.get_data(as_text=True)


class TestGamificationRoutes:
    def test_achievements_page(self, client, login, db):
        login()
        complete_scenario(db, 4, 1)
        response = client.get("/achievements")
        text = response.get_data(as_text=True)
        assert "成就徽章" in text
        assert "初出茅庐" in text
        assert "已解锁" in text

    def test_leaderboard_page(self, client, login, db):
        login()
        complete_scenario(db, 4, 1)
        response = client.get("/leaderboard")
        text = response.get_data(as_text=True)
        assert "班级训练排行" in text
        assert "陈乐怡" in text

    def test_certificate_ineligible(self, client, login):
        login()
        response = client.get("/certificate")
        assert "还差一点点" in response.get_data(as_text=True)

    def test_certificate_eligible(self, client, login, db):
        login()
        for scenario_id in (1, 2, 3):
            complete_scenario(db, 4, scenario_id)
        response = client.get("/certificate")
        text = response.get_data(as_text=True)
        assert "学习证书" in text
        assert "证书编号" in text


class TestReviewAndExport:
    def test_scenario_review(self, client, login, db):
        login()
        complete_scenario(db, 4, 1)
        response = client.post(
            "/scenarios/1/review",
            data={"rating": "5", "comment": "很有帮助"},
            follow_redirects=True,
        )
        text = response.get_data(as_text=True)
        assert "评价已保存" in text
        assert "5.0 分（1 人评价）" in text
        assert "很有帮助" in text

    def test_export_csv(self, client, login, db):
        login()
        complete_scenario(db, 4, 1)
        response = client.get("/stats/export")
        assert response.status_code == 200
        assert "text/csv" in response.headers["Content-Type"]
        content = response.get_data(as_text=True)
        assert "情景,诈骗类型,得分" in content
        assert "兼职刷单" in content


class TestAnnouncements:
    def test_announcement_page(self, client, login):
        login()
        response = client.get("/announcements")
        assert "训练营公告" in response.get_data(as_text=True)
        assert "新生反诈训练营开放" in response.get_data(as_text=True)

    def test_admin_publish_announcement(self, client, login):
        login("admin", "Admin@123")
        response = client.post(
            "/admin/announcements",
            data={"title": "测试公告标题", "content": "测试公告内容"},
            follow_redirects=True,
        )
        assert "公告已发布" in response.get_data(as_text=True)
        assert "测试公告标题" in response.get_data(as_text=True)


class TestApis:
    def test_scenarios_api(self, client):
        response = client.get("/api/scenarios")
        assert response.status_code == 200
        data = response.get_json()
        assert len(data) == 12
        assert data[0]["title"]

    def test_knowledge_api(self, client):
        response = client.get("/api/knowledge")
        assert response.status_code == 200
        assert len(response.get_json()) >= 8

    def test_stats_api_requires_login(self, client):
        assert client.get("/api/stats/summary").status_code == 401 or client.get(
            "/api/stats/summary"
        ).status_code == 302

    def test_stats_api(self, client, login, db):
        login()
        complete_scenario(db, 4, 1)
        response = client.get("/api/stats/summary")
        assert response.status_code == 200
        assert response.get_json()["avg"] == 100
