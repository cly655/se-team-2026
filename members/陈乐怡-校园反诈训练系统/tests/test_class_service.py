"""个人资料与入班申请服务单元测试。"""
import pytest

from services.auth_service import register
from services.class_service import (
    ClassError,
    apply_class,
    list_applications_for_review,
    list_class_options,
    list_my_applications,
    pending_count,
    review_application,
    update_profile,
    withdraw_application,
)


def get_user_id(db, username):
    return db.execute("SELECT id FROM users WHERE username = ?", (username,)).fetchone()["id"]


def make_student(db, username="newstu", real_name="新同学"):
    return register(db, username, "Passw0rd", real_name)


class TestProfile:
    def test_update_profile_success(self, db):
        uid = make_student(db)
        updated = update_profile(
            db, uid, " 张三 ", "2024102001", "网络空间安全", "13800138000", "zhang@example.com"
        )
        assert updated["real_name"] == "张三"
        assert updated["student_no"] == "2024102001"
        assert updated["major"] == "网络空间安全"
        assert updated["phone"] == "13800138000"
        assert updated["email"] == "zhang@example.com"

    def test_update_profile_optional_fields_can_be_empty(self, db):
        uid = make_student(db)
        updated = update_profile(db, uid, "李四", "", "", "", "")
        assert updated["real_name"] == "李四"
        assert updated["phone"] == ""

    @pytest.mark.parametrize(
        "kwargs, message",
        [
            ({"real_name": "   "}, "真实姓名不能为空"),
            ({"real_name": "名字" * 11}, "不能超过 20"),
            ({"real_name": "张三", "student_no": "123"}, "学号 / 工号"),
            ({"real_name": "张三", "phone": "12345"}, "手机号格式不正确"),
            ({"real_name": "张三", "email": "bad-email"}, "邮箱格式不正确"),
        ],
    )
    def test_update_profile_validation(self, db, kwargs, message):
        uid = make_student(db)
        with pytest.raises(ClassError, match=message):
            update_profile(db, uid, **kwargs)

    def test_update_profile_missing_user(self, db):
        with pytest.raises(ClassError, match="用户不存在"):
            update_profile(db, 99999, "张三")


class TestClassOptions:
    def test_class_options_come_from_teachers(self, db):
        options = list_class_options(db)
        assert "1班" in options
        assert "2班" in options
        assert "网络空间安全2024级1班" in options


class TestApplyClass:
    def test_apply_creates_pending_application(self, db):
        uid = make_student(db)
        app_id = apply_class(db, uid, "1班", "我是 1 班学生")
        row = db.execute("SELECT * FROM class_applications WHERE id = ?", (app_id,)).fetchone()
        assert row["user_id"] == uid
        assert row["class_name"] == "1班"
        assert row["reason"] == "我是 1 班学生"
        assert row["status"] == "pending"
        user = db.execute("SELECT class_name FROM users WHERE id = ?", (uid,)).fetchone()
        assert user["class_name"] is None
        assert pending_count(db, get_user_id(db, "teacher02"), "teacher") == 1

    def test_apply_empty_or_unknown_class_rejected(self, db):
        uid = make_student(db)
        with pytest.raises(ClassError, match="请选择要申请的班级"):
            apply_class(db, uid, "  ")
        with pytest.raises(ClassError, match="暂未开放申请"):
            apply_class(db, uid, "9班")

    def test_duplicate_pending_application_rejected(self, db):
        uid = make_student(db)
        apply_class(db, uid, "1班")
        with pytest.raises(ClassError, match="待审核"):
            apply_class(db, uid, "2班")

    def test_already_in_class_rejected(self, db):
        uid = get_user_id(db, "student01")
        with pytest.raises(ClassError, match="无需重复申请"):
            apply_class(db, uid, "网络空间安全2024级1班")

    def test_non_student_cannot_apply(self, db):
        uid = get_user_id(db, "teacher02")
        with pytest.raises(ClassError, match="只有学生"):
            apply_class(db, uid, "1班")

    def test_reason_too_long_rejected(self, db):
        uid = make_student(db)
        with pytest.raises(ClassError, match="不能超过 100"):
            apply_class(db, uid, "1班", "说明" * 60)

    def test_withdraw_pending_application(self, db):
        uid = make_student(db)
        app_id = apply_class(db, uid, "1班")
        withdraw_application(db, uid, app_id)
        assert list_my_applications(db, uid) == []
        with pytest.raises(ClassError, match="申请记录不存在"):
            withdraw_application(db, uid, app_id)

    def test_withdraw_other_users_or_processed_rejected(self, db):
        uid = make_student(db)
        app_id = apply_class(db, uid, "1班")
        other = get_user_id(db, "student01")
        with pytest.raises(ClassError, match="申请记录不存在"):
            withdraw_application(db, other, app_id)
        review_application(db, app_id, get_user_id(db, "teacher02"), "teacher", "reject")
        with pytest.raises(ClassError, match="只能撤回待审核"):
            withdraw_application(db, uid, app_id)


class TestReviewApplications:
    def test_teacher_approves_updates_student_class(self, db):
        uid = make_student(db)
        app_id = apply_class(db, uid, "1班", "请老师通过")
        teacher_id = get_user_id(db, "teacher02")
        status = review_application(db, app_id, teacher_id, "teacher", "approve", "欢迎加入")
        assert status == "approved"
        row = db.execute("SELECT * FROM class_applications WHERE id = ?", (app_id,)).fetchone()
        assert row["status"] == "approved"
        assert row["reviewed_by"] == teacher_id
        assert row["review_note"] == "欢迎加入"
        assert row["reviewed_at"]
        user = db.execute("SELECT class_name FROM users WHERE id = ?", (uid,)).fetchone()
        assert user["class_name"] == "1班"
        assert pending_count(db, teacher_id, "teacher") == 0
        my = list_my_applications(db, uid)
        assert my[0]["reviewer_name"] == "赵老师"

    def test_teacher_cannot_review_other_class(self, db):
        uid = make_student(db)
        app_id = apply_class(db, uid, "2班")
        teacher_id = get_user_id(db, "teacher02")
        with pytest.raises(ClassError, match="只能审批自己所带班级"):
            review_application(db, app_id, teacher_id, "teacher", "approve")
        row = db.execute("SELECT status FROM class_applications WHERE id = ?", (app_id,)).fetchone()
        assert row["status"] == "pending"

    def test_teacher_rejects_application(self, db):
        uid = make_student(db)
        app_id = apply_class(db, uid, "1班")
        status = review_application(
            db, app_id, get_user_id(db, "teacher02"), "teacher", "reject", "信息不符"
        )
        assert status == "rejected"
        user = db.execute("SELECT class_name FROM users WHERE id = ?", (uid,)).fetchone()
        assert user["class_name"] is None
        row = db.execute("SELECT * FROM class_applications WHERE id = ?", (app_id,)).fetchone()
        assert row["review_note"] == "信息不符"

    def test_admin_can_review_any_class(self, db):
        uid = make_student(db)
        app_id = apply_class(db, uid, "2班")
        status = review_application(
            db, app_id, get_user_id(db, "admin"), "admin", "approve", "管理员通过"
        )
        assert status == "approved"
        user = db.execute("SELECT class_name FROM users WHERE id = ?", (uid,)).fetchone()
        assert user["class_name"] == "2班"

    def test_invalid_review_operations(self, db):
        uid = make_student(db)
        app_id = apply_class(db, uid, "1班")
        teacher_id = get_user_id(db, "teacher02")
        with pytest.raises(ClassError, match="操作不合法"):
            review_application(db, app_id, teacher_id, "teacher", "unknown")
        with pytest.raises(ClassError, match="无权审批"):
            review_application(db, app_id, uid, "student", "approve")
        with pytest.raises(ClassError, match="申请不存在"):
            review_application(db, 99999, teacher_id, "teacher", "approve")
        review_application(db, app_id, teacher_id, "teacher", "approve")
        with pytest.raises(ClassError, match="已处理"):
            review_application(db, app_id, teacher_id, "teacher", "reject")

    def test_approve_rejects_other_pending_applications(self, db):
        uid = make_student(db)
        first = apply_class(db, uid, "1班")
        cur = db.execute(
            "INSERT INTO class_applications (user_id, class_name) VALUES (?, ?)", (uid, "2班")
        )
        db.commit()
        second = cur.lastrowid
        review_application(db, first, get_user_id(db, "teacher02"), "teacher", "approve")
        other = db.execute("SELECT * FROM class_applications WHERE id = ?", (second,)).fetchone()
        assert other["status"] == "rejected"
        assert other["review_note"] == "已有其他入班申请通过"

    def test_review_list_scoping_and_status_filter(self, db):
        stu1 = make_student(db, "stu_one", "一班同学")
        stu2 = make_student(db, "stu_two", "二班同学")
        apply_class(db, stu1, "1班")
        apply_class(db, stu2, "2班")
        teacher2 = get_user_id(db, "teacher02")
        admin = get_user_id(db, "admin")
        teacher_rows = list_applications_for_review(db, teacher2, "teacher", "pending")
        assert [row["student_name"] for row in teacher_rows] == ["一班同学"]
        admin_rows = list_applications_for_review(db, admin, "admin", "all")
        assert {row["student_name"] for row in admin_rows} == {"一班同学", "二班同学"}
        assert list_applications_for_review(db, admin, "admin", "approved") == []
        assert pending_count(db, admin, "admin") == 2
        assert pending_count(db, 99999, "student") == 0
