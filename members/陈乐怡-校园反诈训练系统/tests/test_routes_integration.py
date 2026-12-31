"""集成测试：路由、权限、模块间接口与完整业务流程。"""
from services.scenario_service import start_training
from tests.conftest import option_id


class TestPublicAccess:
    def test_health_endpoint(self, client):
        response = client.get("/api/health")
        assert response.status_code == 200
        assert response.get_json()["status"] == "ok"
        assert response.get_json()["active_scenarios"] == 12

    def test_index_requires_login(self, client):
        response = client.get("/")
        assert response.status_code == 302
        assert "/auth/login" in response.headers["Location"]

    def test_login_page_renders(self, client):
        response = client.get("/auth/login")
        assert response.status_code == 200
        assert "登录训练营" in response.get_data(as_text=True)

    def test_unknown_page_returns_404(self, client):
        assert client.get("/not-exists").status_code == 404


class TestAuthFlow:
    def test_register_then_login(self, client):
        response = client.post(
            "/auth/register",
            data={
                "username": "newuser",
                "real_name": "新同学",
                "class_name": "网安2402",
                "password": "Passw0rd",
                "confirm": "Passw0rd",
            },
            follow_redirects=True,
        )
        assert "注册成功" in response.get_data(as_text=True)

        response = client.post(
            "/auth/login",
            data={"username": "newuser", "password": "Passw0rd"},
            follow_redirects=True,
        )
        assert "欢迎回来" in response.get_data(as_text=True)
        assert "新同学" in response.get_data(as_text=True)

    def test_register_password_mismatch(self, client):
        response = client.post(
            "/auth/register",
            data={
                "username": "newuser",
                "real_name": "新同学",
                "password": "Passw0rd",
                "confirm": "Passw0rd2",
            },
            follow_redirects=True,
        )
        assert "两次输入的密码不一致" in response.get_data(as_text=True)

    def test_duplicate_register(self, client):
        response = client.post(
            "/auth/register",
            data={
                "username": "student01",
                "real_name": "重复用户",
                "password": "Passw0rd",
                "confirm": "Passw0rd",
            },
            follow_redirects=True,
        )
        assert "用户名已存在" in response.get_data(as_text=True)

    def test_wrong_password(self, client):
        response = client.post(
            "/auth/login",
            data={"username": "student01", "password": "wrong-password"},
            follow_redirects=True,
        )
        assert "用户名或密码错误" in response.get_data(as_text=True)

    def test_logout_clears_session(self, client, login):
        login()
        response = client.get("/auth/logout", follow_redirects=True)
        assert "安全退出" in response.get_data(as_text=True)
        assert client.get("/").status_code == 302


class TestTrainingFlow:
    def test_complete_training_and_view_result(self, client, login, db):
        login()
        client.post("/training/start/1")
        record_id = db.execute(
            "SELECT MAX(id) AS id FROM training_records WHERE user_id = 4"
        ).fetchone()["id"]

        response = client.post(
            f"/training/{record_id}/choose",
            data={"option_id": option_id(db, 1, "start", 20)},
            follow_redirects=True,
        )
        text = response.get_data(as_text=True)
        assert "训练结果" in text
        assert "优秀" in text
        assert "100" in text

        record = db.execute(
            "SELECT * FROM training_records WHERE id = ?", (record_id,)
        ).fetchone()
        assert record["status"] == "finished"
        assert record["score"] == 100

    def test_training_progress_page(self, client, login):
        login()
        response = client.post("/training/start/1", follow_redirects=True)
        text = response.get_data(as_text=True)
        assert "第 1 个决策" in text
        assert "你会怎么做" in text

    def test_invalid_option_shows_error(self, client, login, db):
        login()
        client.post("/training/start/1")
        record_id = db.execute(
            "SELECT MAX(id) AS id FROM training_records WHERE user_id = 4"
        ).fetchone()["id"]
        response = client.post(
            f"/training/{record_id}/choose",
            data={"option_id": 999999},
            follow_redirects=True,
        )
        assert "选项无效" in response.get_data(as_text=True)

    def test_cannot_view_another_users_record(self, client, login, db):
        login()
        record_id = start_training(db, 1, 1)
        response = client.get(f"/training/{record_id}/result")
        assert response.status_code == 302

    def test_unknown_scenario_returns_404(self, client, login):
        login()
        assert client.get("/scenarios/9999").status_code == 404


class TestPermissions:
    def test_student_cannot_open_admin(self, client, login):
        login()
        assert client.get("/admin/").status_code == 403

    def test_admin_can_open_dashboard(self, client, login):
        login("admin", "Admin@123")
        response = client.get("/admin/")
        assert response.status_code == 200
        assert "后台管理" in response.get_data(as_text=True)

    def test_teacher_can_view_class_stats(self, client, login):
        login("teacher01", "Teacher@123")
        response = client.get("/stats")
        assert response.status_code == 200
        assert "班级训练概览" in response.get_data(as_text=True)
        assert "网络空间安全2024级1班" in response.get_data(as_text=True)


class TestAdminOperations:
    def test_toggle_scenario_status(self, client, login, db):
        login("admin", "Admin@123")
        client.post("/admin/scenarios/1/toggle", follow_redirects=True)
        status = db.execute("SELECT status FROM scenarios WHERE id = 1").fetchone()["status"]
        assert status == 0

        client.post("/admin/scenarios/1/toggle", follow_redirects=True)
        status = db.execute("SELECT status FROM scenarios WHERE id = 1").fetchone()["status"]
        assert status == 1

    def test_add_knowledge(self, client, login, db):
        login("admin", "Admin@123")
        response = client.post(
            "/admin/knowledge",
            data={
                "title": "测试知识条目",
                "category": "基础防护",
                "content": "这是一条用于集成测试的知识内容。",
            },
            follow_redirects=True,
        )
        assert "知识条目已添加" in response.get_data(as_text=True)
        count = db.execute(
            "SELECT COUNT(*) AS c FROM knowledge WHERE title = '测试知识条目'"
        ).fetchone()["c"]
        assert count == 1

    def test_new_knowledge_visible_to_student(self, client, login):
        login("admin", "Admin@123")
        client.post(
            "/admin/knowledge",
            data={"title": "快递理赔诈骗", "category": "校园周边", "content": "谨防陌生理赔电话。"},
        )
        client.get("/auth/logout")
        login()
        response = client.get("/knowledge")
        assert "快递理赔诈骗" in response.get_data(as_text=True)


class TestCrossModuleIntegration:
    def test_training_result_appears_in_class_stats(self, client, login, db):
        login()
        client.post("/training/start/1")
        record_id = db.execute(
            "SELECT MAX(id) AS id FROM training_records WHERE user_id = 4"
        ).fetchone()["id"]
        client.post(
            f"/training/{record_id}/choose",
            data={"option_id": option_id(db, 1, "start", 20)},
        )

        client.get("/auth/logout")
        login("teacher01", "Teacher@123")
        response = client.get("/stats")
        text = response.get_data(as_text=True)
        assert "班级训练概览" in text
        assert "陈乐怡" in text
        assert "100" in text
