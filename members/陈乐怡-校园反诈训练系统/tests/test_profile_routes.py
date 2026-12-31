"""个人中心与入班审批路由集成测试。"""
from services.auth_service import register
from services.class_service import apply_class, list_my_applications
from services.class_service import list_applications_for_review


def make_student(db, username="newstu", real_name="新同学"):
    return register(db, username, "Passw0rd", real_name)


def user_id(db, username):
    return db.execute("SELECT id FROM users WHERE username = ?", (username,)).fetchone()["id"]


class TestProfileRoutes:
    def test_profile_requires_login(self, client):
        response = client.get("/profile")
        assert response.status_code == 302
        assert "/auth/login" in response.headers["Location"]

    def test_new_student_sees_profile_and_class_forms(self, client, db, login):
        make_student(db)
        login("newstu", "Passw0rd")
        response = client.get("/profile")
        text = response.get_data(as_text=True)
        assert response.status_code == 200
        assert "个人中心" in text
        assert "基本信息" in text
        assert "申请加入班级" in text
        assert "尚未加入班级" in text
        assert "1班" in text
        assert "个人中心" in text  # 导航入口

    def test_update_profile_via_route(self, client, db, login):
        uid = make_student(db)
        login("newstu", "Passw0rd")
        response = client.post(
            "/profile",
            data={
                "action": "profile",
                "real_name": "张三",
                "student_no": "2024102001",
                "major": "网络空间安全",
                "phone": "13800138000",
                "email": "zhang@example.com",
            },
            follow_redirects=True,
        )
        text = response.get_data(as_text=True)
        assert "个人信息已保存" in text
        assert "张三" in text
        row = db.execute("SELECT * FROM users WHERE id = ?", (uid,)).fetchone()
        assert row["real_name"] == "张三"
        assert row["student_no"] == "2024102001"
        assert row["major"] == "网络空间安全"
        assert row["phone"] == "13800138000"

    def test_invalid_profile_phone_shows_error(self, client, db, login):
        make_student(db)
        login("newstu", "Passw0rd")
        response = client.post(
            "/profile",
            data={"action": "profile", "real_name": "张三", "phone": "123"},
            follow_redirects=True,
        )
        assert "手机号格式不正确" in response.get_data(as_text=True)

    def test_apply_and_withdraw_class_via_route(self, client, db, login):
        uid = make_student(db)
        login("newstu", "Passw0rd")
        response = client.post(
            "/profile",
            data={"action": "apply", "class_name": "1班", "reason": "我是 1 班学生"},
            follow_redirects=True,
        )
        text = response.get_data(as_text=True)
        assert "入班申请已提交" in text
        assert "申请审核中" in text
        assert "1班" in text
        apps = list_my_applications(db, uid)
        assert len(apps) == 1 and apps[0]["status"] == "pending"

        response = client.post(
            "/profile", data={"action": "apply", "class_name": "2班"}, follow_redirects=True
        )
        assert "待审核的入班申请" in response.get_data(as_text=True)

        response = client.post(
            "/profile",
            data={"action": "withdraw", "application_id": str(apps[0]["id"])},
            follow_redirects=True,
        )
        assert "入班申请已撤回" in response.get_data(as_text=True)
        assert list_my_applications(db, uid) == []

    def test_student_cannot_access_review_page(self, client, login):
        login()
        assert client.get("/admin/class-applications").status_code == 403


class TestClassReviewRoutes:
    def test_teacher_approves_application(self, client, db, login):
        uid = make_student(db)
        app_id = apply_class(db, uid, "1班", "我想加入 1 班")
        login("teacher02", "Teacher@123")
        page = client.get("/admin/class-applications")
        text = page.get_data(as_text=True)
        assert page.status_code == 200
        assert "入班审批" in text
        assert "新同学" in text
        assert "我想加入 1 班" in text
        assert "待审核" in text

        response = client.post(
            "/admin/class-applications",
            data={
                "application_id": str(app_id),
                "decision": "approve",
                "note": "欢迎加入 1 班",
                "status_filter": "pending",
            },
            follow_redirects=True,
        )
        text = response.get_data(as_text=True)
        assert "已同意该生加入班级" in text
        row = db.execute("SELECT * FROM class_applications WHERE id = ?", (app_id,)).fetchone()
        assert row["status"] == "approved"
        assert row["review_note"] == "欢迎加入 1 班"
        student = db.execute("SELECT class_name FROM users WHERE id = ?", (uid,)).fetchone()
        assert student["class_name"] == "1班"

    def test_teacher_rejects_application_and_scope(self, client, db, login):
        uid = make_student(db)
        app_other = apply_class(db, uid, "2班", "想去 2 班")
        login("teacher02", "Teacher@123")
        page_text = client.get("/admin/class-applications").get_data(as_text=True)
        assert "新同学" not in page_text

        response = client.post(
            "/admin/class-applications",
            data={"application_id": str(app_other), "decision": "approve"},
            follow_redirects=True,
        )
        assert "只能审批自己所带班级的申请" in response.get_data(as_text=True)
        row = db.execute(
            "SELECT status FROM class_applications WHERE id = ?", (app_other,)
        ).fetchone()
        assert row["status"] == "pending"

        # 重新以本班申请验证拒绝流程
        db.execute("DELETE FROM class_applications WHERE id = ?", (app_other,))
        db.commit()
        app_id = apply_class(db, uid, "1班", "想加入 1 班")
        response = client.post(
            "/admin/class-applications",
            data={
                "application_id": str(app_id),
                "decision": "reject",
                "note": "信息不完整",
                "status_filter": "pending",
            },
            follow_redirects=True,
        )
        assert "已拒绝该入班申请" in response.get_data(as_text=True)
        row = db.execute("SELECT * FROM class_applications WHERE id = ?", (app_id,)).fetchone()
        assert row["status"] == "rejected"
        student = db.execute("SELECT class_name FROM users WHERE id = ?", (uid,)).fetchone()
        assert student["class_name"] is None

    def test_admin_sees_all_classes_and_can_approve(self, client, db, login):
        stu1 = make_student(db, "stu_one", "一班同学")
        stu2 = make_student(db, "stu_two", "二班同学")
        apply_class(db, stu1, "1班")
        app_two = apply_class(db, stu2, "2班")
        login("admin", "Admin@123")
        text = client.get("/admin/class-applications?status=all").get_data(as_text=True)
        assert "一班同学" in text and "二班同学" in text
        assert "管理员可查看全部班级" in text

        response = client.post(
            "/admin/class-applications",
            data={
                "application_id": str(app_two),
                "decision": "approve",
                "status_filter": "all",
            },
            follow_redirects=True,
        )
        assert "已同意该生加入班级" in response.get_data(as_text=True)
        student = db.execute("SELECT class_name FROM users WHERE id = ?", (stu2,)).fetchone()
        assert student["class_name"] == "2班"

    def test_review_page_requires_teacher_or_admin(self, client, login):
        response = client.get("/admin/class-applications")
        assert response.status_code == 302
        assert "/auth/login" in response.headers["Location"]
        login()
        assert client.get("/admin/class-applications").status_code == 403

    def test_teacher_profile_links_to_review(self, client, login):
        login("teacher02", "Teacher@123")
        text = client.get("/profile").get_data(as_text=True)
        assert "个人中心" in text
        assert "前往入班审批" in text
        assert "1班" in text
