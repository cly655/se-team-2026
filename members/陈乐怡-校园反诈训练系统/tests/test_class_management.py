"""教师创建班级、班级码加入与搜索申请：服务与路由测试。"""
import pytest

from services.auth_service import register
from services.class_service import (
    ClassError,
    apply_class,
    create_class,
    delete_class,
    get_teacher_classes,
    join_class_by_code,
    list_applications_for_review,
    list_class_options,
    list_my_applications,
    pending_count,
    regenerate_class_code,
    review_application,
    search_classes,
    teacher_class_names,
)


def uid(db, username):
    return db.execute("SELECT id FROM users WHERE username = ?", (username,)).fetchone()["id"]


def make_student(db, username="newstu", real_name="新同学"):
    return register(db, username, "Passw0rd", real_name)


def class_row(db, name):
    return db.execute("SELECT * FROM classes WHERE name = ?", (name,)).fetchone()


class TestClassManagementService:
    def test_seed_classes_have_unique_codes(self, db):
        assert teacher_class_names(db, uid(db, "teacher01")) == ["网络空间安全2024级1班"]
        assert teacher_class_names(db, uid(db, "teacher02")) == ["1班"]
        assert teacher_class_names(db, uid(db, "teacher03")) == ["2班"]
        rows = db.execute("SELECT code FROM classes").fetchall()
        codes = [row["code"] for row in rows]
        assert len(codes) == len(set(codes)) == 3
        assert all(len(code) == 6 for code in codes)
        assert class_row(db, "1班")["code"] == "BAN101"

    def test_teacher_creates_multiple_classes(self, db):
        teacher_id = uid(db, "teacher02")
        first = create_class(db, teacher_id, "3班", "周三训练班")
        second = create_class(db, teacher_id, " 4班 ", "")
        assert teacher_class_names(db, teacher_id) == ["1班", "3班", "4班"]
        row1, row2 = class_row(db, "3班"), class_row(db, "4班")
        assert row1["teacher_id"] == teacher_id
        assert row1["description"] == "周三训练班"
        assert row2["teacher_id"] == teacher_id
        assert row1["code"] != row2["code"]
        assert first != second
        options = list_class_options(db)
        assert "3班" in options and "4班" in options
        assert len(options) == 5

    @pytest.mark.parametrize(
        "name, description, message",
        [
            ("  ", "", "班级名称不能为空"),
            ("A", "", "2-30"),
            ("班" * 31, "", "2-30"),
            ("新班级", "说明" * 31, "不能超过 60"),
            ("1班", "", "已有同名班级"),
        ],
    )
    def test_create_class_validation(self, db, name, description, message):
        with pytest.raises(ClassError, match=message):
            create_class(db, uid(db, "teacher02"), name, description)

    def test_only_teacher_can_create_class(self, db):
        with pytest.raises(ClassError, match="只有教师账号"):
            create_class(db, uid(db, "student01"), "新班级")
        with pytest.raises(ClassError, match="只有教师账号"):
            create_class(db, uid(db, "admin"), "新班级")
        with pytest.raises(ClassError, match="用户不存在"):
            create_class(db, 99999, "新班级")

    def test_join_by_code_directly(self, db):
        student_id = make_student(db)
        result = join_class_by_code(db, student_id, " ban101 ")
        assert result["class_name"] == "1班"
        assert result["teacher_name"] == "赵老师"
        assert result["switched_from"] is None
        user = db.execute("SELECT class_name FROM users WHERE id = ?", (student_id,)).fetchone()
        assert user["class_name"] == "1班"
        apps = list_my_applications(db, student_id)
        assert len(apps) == 1
        assert apps[0]["status"] == "approved"
        assert apps[0]["review_note"] == "通过班级码加入"
        assert apps[0]["reviewer_name"] == "赵老师"
        assert pending_count(db, uid(db, "teacher02"), "teacher") == 0

    def test_join_by_code_validation(self, db):
        student_id = make_student(db)
        with pytest.raises(ClassError, match="请输入班级码"):
            join_class_by_code(db, student_id, "   ")
        with pytest.raises(ClassError, match="班级码不存在"):
            join_class_by_code(db, student_id, "ZZZZZZ")
        with pytest.raises(ClassError, match="只有学生账号"):
            join_class_by_code(db, uid(db, "teacher02"), "BAN101")
        join_class_by_code(db, student_id, "BAN101")
        with pytest.raises(ClassError, match="无需重复加入"):
            join_class_by_code(db, student_id, "BAN101")

    def test_join_by_code_switches_class_and_handles_pending(self, db):
        student_id = make_student(db)
        apply_class(db, student_id, "2班", "想去 2 班")
        result = join_class_by_code(db, student_id, "BAN101")
        assert result["switched_from"] is None
        apps = list_my_applications(db, student_id)
        by_class = {app["class_name"]: app for app in apps}
        assert by_class["2班"]["status"] == "rejected"
        assert by_class["2班"]["review_note"] == "已通过班级码加入其他班级"
        assert by_class["1班"]["status"] == "approved"

        switched = join_class_by_code(db, student_id, "BAN102")
        assert switched["switched_from"] == "1班"
        assert switched["class_name"] == "2班"
        user = db.execute("SELECT class_name FROM users WHERE id = ?", (student_id,)).fetchone()
        assert user["class_name"] == "2班"

    def test_join_pending_same_class_approves_existing_record(self, db):
        student_id = make_student(db)
        apply_class(db, student_id, "1班", "请通过")
        join_class_by_code(db, student_id, "BAN101")
        apps = list_my_applications(db, student_id)
        assert len(apps) == 1
        assert apps[0]["status"] == "approved"
        assert apps[0]["reason"] == "请通过"

    def test_regenerate_code_invalidates_old_code(self, db):
        teacher_id = uid(db, "teacher02")
        class_id = create_class(db, teacher_id, "3班")
        old_code = class_row(db, "3班")["code"]
        new_code = regenerate_class_code(db, class_id, teacher_id)
        assert new_code != old_code
        student_id = make_student(db)
        with pytest.raises(ClassError, match="班级码不存在"):
            join_class_by_code(db, student_id, old_code)
        assert join_class_by_code(db, student_id, new_code)["class_name"] == "3班"

    def test_manage_class_permissions(self, db):
        teacher2 = uid(db, "teacher02")
        teacher3 = uid(db, "teacher03")
        class_id = create_class(db, teacher2, "3班")
        with pytest.raises(ClassError, match="只能管理自己创建的班级"):
            regenerate_class_code(db, class_id, teacher3)
        with pytest.raises(ClassError, match="只能管理自己创建的班级"):
            delete_class(db, class_id, teacher3)
        with pytest.raises(ClassError, match="班级不存在"):
            delete_class(db, 99999, teacher2)

    def test_delete_class_clears_members_and_applications(self, db):
        teacher_id = uid(db, "teacher02")
        class_id = create_class(db, teacher_id, "3班")
        row = class_row(db, "3班")
        student_id = make_student(db)
        join_class_by_code(db, student_id, row["code"])
        make_student(db, "stu_pending", "待审批同学")
        other_id = uid(db, "stu_pending")
        apply_class(db, other_id, "3班", "想加入")
        name = delete_class(db, class_id, teacher_id)
        assert name == "3班"
        assert class_row(db, "3班") is None
        user = db.execute("SELECT class_name FROM users WHERE id = ?", (student_id,)).fetchone()
        assert user["class_name"] is None
        apps = db.execute(
            "SELECT COUNT(*) AS c FROM class_applications WHERE class_name = '3班'"
        ).fetchone()["c"]
        assert apps == 0

    def test_search_classes(self, db):
        by_name = [c["name"] for c in search_classes(db, "1班")]
        assert "1班" in by_name and "2班" not in by_name
        by_code = search_classes(db, "ban102")
        assert [c["name"] for c in by_code] == ["2班"]
        by_teacher = search_classes(db, "钱老师")
        assert [c["name"] for c in by_teacher] == ["2班"]
        assert search_classes(db, "不存在的班级") == []
        all_rows = search_classes(db, "")
        assert len(all_rows) == 3
        assert all_rows[0]["teacher_name"]

    def test_teacher_classes_include_rosters(self, db):
        items = get_teacher_classes(db, uid(db, "teacher01"))
        assert len(items) == 1
        item = items[0]
        assert item["name"] == "网络空间安全2024级1班"
        assert {member["username"] for member in item["members"]} >= {"student01", "2024102099"}
        all_items = get_teacher_classes(db)
        assert len(all_items) == 3

    def test_new_class_scoped_to_owner(self, db):
        teacher2 = uid(db, "teacher02")
        teacher3 = uid(db, "teacher03")
        create_class(db, teacher2, "3班")
        student_id = make_student(db)
        app_id = apply_class(db, student_id, "3班", "想加入新班")
        assert pending_count(db, teacher2, "teacher") == 1
        assert pending_count(db, teacher3, "teacher") == 0
        assert list_applications_for_review(db, teacher3, "teacher", "pending") == []
        assert len(list_applications_for_review(db, teacher2, "teacher", "pending")) == 1
        with pytest.raises(ClassError, match="只能审批自己所带班级"):
            review_application(db, app_id, teacher3, "teacher", "approve")
        assert review_application(db, app_id, teacher2, "teacher", "approve") == "approved"
        user = db.execute("SELECT class_name FROM users WHERE id = ?", (student_id,)).fetchone()
        assert user["class_name"] == "3班"


class TestClassManagementRoutes:
    def test_classes_page_permissions(self, client, db, login):
        response = client.get("/admin/classes")
        assert response.status_code == 302
        assert "/auth/login" in response.headers["Location"]
        login()
        assert client.get("/admin/classes").status_code == 403
        login("teacher02", "Teacher@123")
        page = client.get("/admin/classes")
        text = page.get_data(as_text=True)
        assert page.status_code == 200
        assert "我的班级" in text
        assert "创建新班级" in text
        assert "BAN101" in text
        assert "1班" in text
        login("admin", "Admin@123")
        admin_text = client.get("/admin/classes").get_data(as_text=True)
        assert "全部班级" in admin_text
        assert "创建新班级" not in admin_text
        assert "赵老师" in admin_text

    def test_teacher_creates_and_manages_class_via_route(self, client, db, login):
        login("teacher02", "Teacher@123")
        response = client.post(
            "/admin/classes",
            data={"action": "create", "name": "3班", "description": "周三训练班"},
            follow_redirects=True,
        )
        text = response.get_data(as_text=True)
        assert "班级已创建" in text
        assert "3班" in text
        assert "周三训练班" in text
        row = class_row(db, "3班")
        assert row is not None
        assert row["teacher_id"] == uid(db, "teacher02")
        old_code = row["code"]
        assert old_code in text

        response = client.post(
            "/admin/classes",
            data={"action": "regenerate", "class_id": str(row["id"])},
            follow_redirects=True,
        )
        assert "班级码已重新生成" in response.get_data(as_text=True)
        new_code = class_row(db, "3班")["code"]
        assert new_code != old_code

        response = client.post(
            "/admin/classes",
            data={"action": "delete", "class_id": str(row["id"])},
            follow_redirects=True,
        )
        assert "已删除" in response.get_data(as_text=True)
        assert class_row(db, "3班") is None

    def test_teacher_cannot_manage_other_teachers_class(self, client, db, login):
        class_id = create_class(db, uid(db, "teacher03"), "3班")
        login("teacher02", "Teacher@123")
        response = client.post(
            "/admin/classes",
            data={"action": "delete", "class_id": str(class_id)},
            follow_redirects=True,
        )
        assert "只能管理自己创建的班级" in response.get_data(as_text=True)
        assert class_row(db, "3班") is not None

    def test_create_class_duplicate_shows_error(self, client, db, login):
        login("teacher02", "Teacher@123")
        response = client.post(
            "/admin/classes",
            data={"action": "create", "name": "1班"},
            follow_redirects=True,
        )
        assert "已有同名班级" in response.get_data(as_text=True)

    def test_student_profile_joins_by_code_via_route(self, client, db, login):
        student_id = make_student(db)
        login("newstu", "Passw0rd")
        text = client.get("/profile").get_data(as_text=True)
        assert "输入班级码直接加入" in text
        assert "搜索班级并提交申请" in text
        assert "1班" in text
        assert "赵老师" in text
        response = client.post(
            "/profile",
            data={"action": "join_code", "class_code": "ban101"},
            follow_redirects=True,
        )
        page = response.get_data(as_text=True)
        assert "已通过班级码加入「1班」" in page
        assert "已加入：1班" in page
        user = db.execute("SELECT class_name FROM users WHERE id = ?", (student_id,)).fetchone()
        assert user["class_name"] == "1班"

    def test_student_switches_class_by_code_via_route(self, client, db, login):
        login("student01", "Student@123")
        response = client.post(
            "/profile",
            data={"action": "join_code", "class_code": "BAN102"},
            follow_redirects=True,
        )
        assert "已从「网络空间安全2024级1班」转入「2班」" in response.get_data(as_text=True)
        user = db.execute(
            "SELECT class_name FROM users WHERE username = 'student01'"
        ).fetchone()
        assert user["class_name"] == "2班"

    def test_student_searches_and_applies_via_route(self, client, db, login):
        make_student(db)
        login("newstu", "Passw0rd")
        text = client.get("/profile?q=BAN102").get_data(as_text=True)
        result_part = text.split('id="class-list"')[1]
        assert "2班" in result_part
        assert "钱老师" in result_part
        assert "赵老师" not in result_part
        response = client.post(
            "/profile",
            data={"action": "apply", "class_name": "2班"},
            follow_redirects=True,
        )
        assert "入班申请已提交" in response.get_data(as_text=True)

    def test_profile_without_teacher_classes_shows_hint(self, client, db, login):
        db.execute("DELETE FROM classes")
        db.commit()
        make_student(db)
        login("newstu", "Passw0rd")
        text = client.get("/profile").get_data(as_text=True)
        assert "暂无可申请班级，请联系老师先创建班级" in text
        assert "1班" not in text.split('id="class-list"')[1].split("</section>")[0]

    def test_teacher_cockpit_and_leaderboard_switch_own_classes(self, client, db, login):
        teacher_id = uid(db, "teacher02")
        create_class(db, teacher_id, "3班")
        login("teacher02", "Teacher@123")
        text = client.get("/admin/cockpit").get_data(as_text=True)
        assert "1班 · 班级反诈训练态势" in text
        assert "3班" in text
        text3 = client.get("/admin/cockpit?class=3班").get_data(as_text=True)
        assert "3班 · 班级反诈训练态势" in text3

        leader = client.get("/leaderboard").get_data(as_text=True)
        assert "3班" in leader
        leader3 = client.get("/leaderboard?class=3班").get_data(as_text=True)
        assert "3班" in leader3
        assert "1班 ·" not in leader3

    def test_teacher_profile_shows_owned_classes_and_links(self, client, login):
        login("teacher02", "Teacher@123")
        text = client.get("/profile").get_data(as_text=True)
        assert "负责班级：1班" in text
        assert "前往我的班级" in text
        assert "前往入班审批" in text
