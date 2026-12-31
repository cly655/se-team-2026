"""SQLite 连接管理。"""
import sqlite3
from pathlib import Path

from flask import current_app, g


def get_db() -> sqlite3.Connection:
    """获取当前请求上下文中的数据库连接（不存在则创建）。"""
    if "db" not in g:
        db_path = Path(current_app.config["DATABASE"])
        db_path.parent.mkdir(parents=True, exist_ok=True)
        conn = sqlite3.connect(db_path)
        conn.row_factory = sqlite3.Row
        conn.execute("PRAGMA foreign_keys = ON")
        g.db = conn
    return g.db


def close_db(_exception=None) -> None:
    """请求结束时关闭数据库连接。"""
    db = g.pop("db", None)
    if db is not None:
        db.close()


def _migrate_quiz_schema(db) -> None:
    """旧版题库表缺少题型字段或未包含填空题时，重建题库表以支持四种题型。"""
    columns = {row["name"] for row in db.execute("PRAGMA table_info(quiz_questions)").fetchall()}
    if not columns:
        return
    row = db.execute(
        "SELECT sql FROM sqlite_master WHERE type = 'table' AND name = 'quiz_questions'"
    ).fetchone()
    table_sql = (row["sql"] or "") if row else ""
    if "question_type" not in columns:
        db.executescript(
            "DROP TABLE IF EXISTS quiz_attempts; DROP TABLE IF EXISTS quiz_questions;"
        )
        with current_app.open_resource("schema.sql") as f:
            db.executescript(f.read().decode("utf-8"))
    elif "'blank'" not in table_sql:
        db.executescript("DROP TABLE IF EXISTS quiz_questions;")
        with current_app.open_resource("schema.sql") as f:
            db.executescript(f.read().decode("utf-8"))


USER_EXTRA_COLUMNS = {
    "student_no": "TEXT",
    "major": "TEXT",
    "phone": "TEXT",
    "email": "TEXT",
}


def _migrate_user_schema(db) -> None:
    """旧版用户表缺少详细资料字段时，自动补列。"""
    columns = {row["name"] for row in db.execute("PRAGMA table_info(users)").fetchall()}
    for name, column_type in USER_EXTRA_COLUMNS.items():
        if name not in columns:
            db.execute(f"ALTER TABLE users ADD COLUMN {name} {column_type}")


def _migrate_material_schema(db) -> None:
    """旧版素材表缺少分组字段时自动补列。"""
    columns = {row["name"] for row in db.execute("PRAGMA table_info(materials)").fetchall()}
    if columns and "group_name" not in columns:
        db.execute("ALTER TABLE materials ADD COLUMN group_name TEXT NOT NULL DEFAULT '文案'")


def init_db(seed: bool = True) -> None:
    """执行建表脚本，并按需写入初始化数据。"""
    db = get_db()
    with current_app.open_resource("schema.sql") as f:
        db.executescript(f.read().decode("utf-8"))
    _migrate_quiz_schema(db)
    _migrate_user_schema(db)
    _migrate_material_schema(db)
    if seed:
        from seed_data import seed_all

        seed_all(db)
    db.commit()


def init_app(app) -> None:
    """注册数据库生命周期钩子。"""
    app.teardown_appcontext(close_db)
