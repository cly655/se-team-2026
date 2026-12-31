"""用户服务单元测试：注册校验、重复注册、登录认证。"""
import pytest
from werkzeug.security import check_password_hash

from services.auth_service import (
    AuthError,
    authenticate,
    get_user,
    list_users,
    register,
    validate_password,
    validate_username,
)


class TestValidation:
    def test_username_is_stripped(self):
        assert validate_username("  student_1  ") == "student_1"

    @pytest.mark.parametrize("username", ["ab", "a" * 21, "中文用户名", "user-1", ""])
    def test_invalid_username(self, username):
        with pytest.raises(AuthError, match="用户名"):
            validate_username(username)

    @pytest.mark.parametrize("password", ["1234567", "abcdefgh", "A1", "!@#$%^&*"])
    def test_weak_password(self, password):
        with pytest.raises(AuthError):
            validate_password(password)

    def test_valid_password(self):
        assert validate_password("Student@123") == "Student@123"


class TestRegister:
    def test_register_success(self, db):
        user_id = register(db, "new_student", "Passw0rd", "张三", "网安2401")
        row = db.execute("SELECT * FROM users WHERE id = ?", (user_id,)).fetchone()
        assert row["username"] == "new_student"
        assert row["role"] == "student"
        assert row["password_hash"] != "Passw0rd"
        assert check_password_hash(row["password_hash"], "Passw0rd")

    def test_duplicate_username_raises(self, db):
        with pytest.raises(AuthError, match="已存在"):
            register(db, "student01", "Passw0rd", "李四")

    def test_empty_real_name_raises(self, db):
        with pytest.raises(AuthError, match="姓名"):
            register(db, "new_student", "Passw0rd", "   ")

    def test_invalid_role_raises(self, db):
        with pytest.raises(AuthError, match="角色"):
            register(db, "new_student", "Passw0rd", "张三", role="guest")


class TestAuthenticate:
    def test_login_success(self, db):
        user = authenticate(db, "2024102099", "Student@123")
        assert user is not None
        assert user["real_name"] == "陈乐怡"

    def test_wrong_password(self, db):
        assert authenticate(db, "2024102099", "wrong-password") is None

    def test_unknown_user(self, db):
        assert authenticate(db, "nobody", "Student@123") is None

    def test_empty_password(self, db):
        assert authenticate(db, "2024102099", "") is None


class TestQuery:
    def test_get_user(self, db):
        user = db.execute("SELECT id FROM users WHERE username = 'teacher01'").fetchone()
        assert get_user(db, user["id"])["role"] == "teacher"

    def test_get_missing_user(self, db):
        assert get_user(db, 99999) is None

    def test_list_users(self, db):
        users = list_users(db)
        assert len(users) >= 4
        assert {row["role"] for row in users} == {"student", "teacher", "admin"}
