"""学习互动服务：收藏、情景评价、公告。"""
from __future__ import annotations


def toggle_favorite(db, user_id: int, scenario_id: int) -> bool:
    """收藏/取消收藏，返回操作后是否已收藏。"""
    scenario = db.execute(
        "SELECT id FROM scenarios WHERE id = ?", (scenario_id,)
    ).fetchone()
    if scenario is None:
        raise ValueError("情景不存在")
    exists = db.execute(
        "SELECT 1 FROM favorites WHERE user_id = ? AND scenario_id = ?",
        (user_id, scenario_id),
    ).fetchone()
    with db:
        if exists:
            db.execute(
                "DELETE FROM favorites WHERE user_id = ? AND scenario_id = ?",
                (user_id, scenario_id),
            )
            return False
        db.execute(
            "INSERT INTO favorites (user_id, scenario_id) VALUES (?, ?)",
            (user_id, scenario_id),
        )
        return True


def favorite_ids(db, user_id: int) -> set:
    rows = db.execute(
        "SELECT scenario_id FROM favorites WHERE user_id = ?", (user_id,)
    ).fetchall()
    return {row["scenario_id"] for row in rows}


def is_favorite(db, user_id: int, scenario_id: int) -> bool:
    return db.execute(
        "SELECT 1 FROM favorites WHERE user_id = ? AND scenario_id = ?",
        (user_id, scenario_id),
    ).fetchone() is not None


def list_favorites(db, user_id: int):
    return db.execute(
        "SELECT s.*, "
        " (SELECT ROUND(AVG(rating), 1) FROM scenario_reviews sr WHERE sr.scenario_id = s.id) AS rating_avg, "
        " (SELECT COUNT(*) FROM scenario_reviews sr WHERE sr.scenario_id = s.id) AS rating_count, "
        " f.created_at AS favorited_at "
        "FROM favorites f JOIN scenarios s ON s.id = f.scenario_id "
        "WHERE f.user_id = ? ORDER BY f.created_at DESC",
        (user_id,),
    ).fetchall()


def add_review(db, scenario_id: int, user_id: int, rating, comment: str = "") -> None:
    """新增或更新情景评价；只有完成过该情景训练的学生可以评价。"""
    try:
        rating = int(rating)
    except (TypeError, ValueError):
        raise ValueError("评分必须是 1-5 的整数")
    if not 1 <= rating <= 5:
        raise ValueError("评分必须在 1-5 之间")

    finished = db.execute(
        "SELECT 1 FROM training_records WHERE user_id = ? AND scenario_id = ? "
        "AND status = 'finished' LIMIT 1",
        (user_id, scenario_id),
    ).fetchone()
    if finished is None:
        raise ValueError("完成该情景训练后才能评价")

    db.execute(
        "INSERT INTO scenario_reviews (scenario_id, user_id, rating, comment) "
        "VALUES (?, ?, ?, ?) "
        "ON CONFLICT (scenario_id, user_id) DO UPDATE SET "
        "rating = excluded.rating, comment = excluded.comment, "
        "created_at = datetime('now', 'localtime')",
        (scenario_id, user_id, rating, (comment or "").strip()),
    )
    db.commit()


def get_review(db, scenario_id: int, user_id: int):
    return db.execute(
        "SELECT * FROM scenario_reviews WHERE scenario_id = ? AND user_id = ?",
        (scenario_id, user_id),
    ).fetchone()


def list_reviews(db, scenario_id: int, limit: int = 20):
    return db.execute(
        "SELECT sr.*, u.real_name FROM scenario_reviews sr "
        "JOIN users u ON u.id = sr.user_id "
        "WHERE sr.scenario_id = ? ORDER BY sr.created_at DESC LIMIT ?",
        (scenario_id, limit),
    ).fetchall()


def rating_summary(db, scenario_id: int) -> dict:
    row = db.execute(
        "SELECT ROUND(AVG(rating), 1) AS avg, COUNT(*) AS count "
        "FROM scenario_reviews WHERE scenario_id = ?",
        (scenario_id,),
    ).fetchone()
    return {"avg": row["avg"] or 0, "count": row["count"] or 0}


def list_announcements(db, active_only: bool = True, limit: int | None = None):
    sql = "SELECT * FROM announcements"
    params: list = []
    if active_only:
        sql += " WHERE active = 1"
    sql += " ORDER BY created_at DESC, id DESC"
    if limit:
        sql += " LIMIT ?"
        params.append(limit)
    return db.execute(sql, params).fetchall()


def add_announcement(db, title: str, content: str) -> int:
    title = (title or "").strip()
    content = (content or "").strip()
    if not title or not content:
        raise ValueError("公告标题和内容不能为空")
    cur = db.execute(
        "INSERT INTO announcements (title, content) VALUES (?, ?)", (title, content)
    )
    db.commit()
    return cur.lastrowid


def toggle_announcement(db, announcement_id: int) -> int:
    row = db.execute(
        "SELECT active FROM announcements WHERE id = ?", (announcement_id,)
    ).fetchone()
    if row is None:
        raise ValueError("公告不存在")
    new_status = 0 if row["active"] == 1 else 1
    db.execute(
        "UPDATE announcements SET active = ? WHERE id = ?",
        (new_status, announcement_id),
    )
    db.commit()
    return new_status


def list_all_reviews(db, limit: int = 50):
    return db.execute(
        "SELECT sr.*, s.title, u.real_name FROM scenario_reviews sr "
        "JOIN scenarios s ON s.id = sr.scenario_id "
        "JOIN users u ON u.id = sr.user_id "
        "ORDER BY sr.created_at DESC LIMIT ?",
        (limit,),
    ).fetchall()
