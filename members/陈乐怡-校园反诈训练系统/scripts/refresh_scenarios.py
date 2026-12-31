"""刷新演示数据库中的情景剧本。

保留用户、知识库、题库、公告；清空情景及其训练记录后重新写入。
运行前会自动备份原数据库。
"""
from __future__ import annotations

import shutil
import sqlite3
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

from config import Config  # noqa: E402
from seed_data import seed_scenarios  # noqa: E402


def main() -> None:
    db_path = Path(Config.DATABASE)
    if not db_path.exists():
        raise SystemExit(f"数据库不存在：{db_path}")

    backup_path = db_path.with_name(db_path.stem + ".backup" + db_path.suffix)
    shutil.copy2(db_path, backup_path)

    conn = sqlite3.connect(db_path)
    conn.row_factory = sqlite3.Row
    conn.execute("PRAGMA foreign_keys = ON")
    with conn:
        conn.execute("DELETE FROM training_records")
        conn.execute("DELETE FROM favorites")
        conn.execute("DELETE FROM scenario_reviews")
        conn.execute("DELETE FROM scene_options")
        conn.execute("DELETE FROM scene_nodes")
        conn.execute("DELETE FROM scenarios")
        seed_scenarios(conn)

    counts = conn.execute(
        "SELECT "
        "(SELECT COUNT(*) FROM scenarios) AS scenarios, "
        "(SELECT COUNT(*) FROM scene_nodes) AS nodes, "
        "(SELECT COUNT(*) FROM scene_options) AS options"
    ).fetchone()
    print(
        f"已刷新：{counts['scenarios']} 个情景，"
        f"{counts['nodes']} 个节点，{counts['options']} 个选项；"
        f"备份在 {backup_path}"
    )


if __name__ == "__main__":
    main()
