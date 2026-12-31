"""pytest 公共夹具。"""
import os
import sys

import pytest

sys.path.insert(0, os.path.abspath(os.path.join(os.path.dirname(__file__), "..")))

from app import create_app  # noqa: E402


@pytest.fixture()
def app(tmp_path):
    application = create_app(
        {
            "TESTING": True,
            "DATABASE": str(tmp_path / "test.sqlite3"),
            "SECRET_KEY": "test-secret-key",
            "SEED_DATA": True,
            "UPLOAD_FOLDER": str(tmp_path / "uploads"),
        }
    )
    yield application


@pytest.fixture()
def client(app):
    return app.test_client()


@pytest.fixture()
def db(app):
    with app.app_context():
        from db import get_db

        yield get_db()


@pytest.fixture()
def login(client):
    def _login(username="2024102099", password="Student@123"):
        return client.post(
            "/auth/login",
            data={"username": username, "password": password},
            follow_redirects=True,
        )

    return _login


def option_id(db, scenario_id: int, node_key: str, score: int) -> int:
    """按情景、节点和分值查找选项 ID，便于测试构造路径。"""
    row = db.execute(
        "SELECT o.id FROM scene_options o JOIN scene_nodes n ON n.id = o.node_id "
        "WHERE n.scenario_id = ? AND n.node_key = ? AND o.score = ?",
        (scenario_id, node_key, score),
    ).fetchone()
    assert row is not None, "测试数据中未找到匹配选项"
    return row["id"]
