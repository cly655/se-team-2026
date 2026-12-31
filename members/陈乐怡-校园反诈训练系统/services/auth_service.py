"""用户注册、登录与权限查询。"""
from __future__ import annotations

import re

from werkzeug.security import check_password_hash, generate_password_hash

USERNAME_PATTERN = re.compile(r"^[A-Za-z0-9_]{3,20}$")
VALID_ROLES = {"student", "teacher", "admin"}


class AuthError(Exception):
    """认证或注册过程中的业务异常。"""


def validate_username(username: str) -> str:
    username = (username or "").strip()
    if not USERNAME_PATTERN.match(username):
        raise AuthError("用户名需为 3-20 位字母、数字或下划线")
    return username


def validate_password(password: str) -> str:
    password = password or ""
    if len(password) < 8:
        raise AuthError("密码长度不能少于 8 位")
    if not re.search(r"[A-Za-z]", password) or not re.search(r"\d", password):
        raise AuthError("密码必须同时包含字母和数字")
    return password


def register(
    db,
    username: str,
    password: str,
    real_name: str,
    class_name: str = "",
    role: str = "student",
) -> int:
    """注册新用户，返回用户 ID。"""
    username = validate_username(username)
    password = validate_password(password)
    real_name = (real_name or "").strip()
    if not real_name:
        raise AuthError("真实姓名不能为空")
    if role not in VALID_ROLES:
        raise AuthError("用户角色不合法")

    exists = db.execute("SELECT id FROM users WHERE username = ?", (username,)).fetchone()
    if exists:
        raise AuthError("用户名已存在")

    cur = db.execute(
        "INSERT INTO users (username, password_hash, real_name, role, class_name) "
        "VALUES (?, ?, ?, ?, ?)",
        (username, generate_password_hash(password), real_name, role, class_name.strip() or None),
    )
    db.commit()
    return cur.lastrowid


def authenticate(db, username: str, password: str):
    """校验账号密码，成功返回用户字典，失败返回 None。"""
    username = (username or "").strip()
    row = db.execute("SELECT * FROM users WHERE username = ?", (username,)).fetchone()
    if row is None:
        return None
    if not check_password_hash(row["password_hash"], password or ""):
        return None
    return dict(row)


def get_user(db, user_id: int):
    row = db.execute("SELECT * FROM users WHERE id = ?", (user_id,)).fetchone()
    return dict(row) if row else None


def list_users(db):
    return db.execute(
        "SELECT id, username, real_name, role, class_name, created_at "
        "FROM users ORDER BY role, id"
    ).fetchall()
