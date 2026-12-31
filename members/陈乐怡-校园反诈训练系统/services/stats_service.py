"""训练数据统计与后台管理服务。"""
from __future__ import annotations

import sqlite3
from collections import Counter


def personal_stats(db, user_id: int) -> dict:
    """个人训练统计。"""
    rows = db.execute(
        "SELECT r.*, s.title, s.fraud_type FROM training_records r "
        "JOIN scenarios s ON s.id = r.scenario_id "
        "WHERE r.user_id = ? AND r.status = 'finished' "
        "ORDER BY r.finished_at DESC",
        (user_id,),
    ).fetchall()
    total = len(rows)
    scores = [row["score"] for row in rows]
    try:
        quiz = db.execute(
            "SELECT COUNT(*) AS count, COALESCE(MAX(score), 0) AS best "
            "FROM quiz_attempts WHERE user_id = ?",
            (user_id,),
        ).fetchone()
        quiz_count, quiz_best = quiz["count"], quiz["best"]
    except sqlite3.OperationalError:
        quiz_count, quiz_best = 0, 0
    return {
        "total": total,
        "avg": round(sum(scores) / total, 1) if total else 0,
        "best": max(scores) if scores else 0,
        "risky_total": sum(row["risky_count"] for row in rows),
        "quiz_count": quiz_count,
        "quiz_best": quiz_best,
        "levels": dict(Counter(row["level"] for row in rows)),
        "types": dict(Counter(row["fraud_type"] for row in rows)),
        "records": rows,
    }


def class_stats(db, class_name: str) -> dict:
    """班级训练统计（教师/管理员视角）。"""
    students = db.execute(
        "SELECT u.id, u.real_name, u.username, COUNT(r.id) AS total, "
        " COALESCE(ROUND(AVG(r.score), 1), 0) AS avg_score, "
        " COALESCE(MAX(r.score), 0) AS best_score "
        "FROM users u LEFT JOIN training_records r "
        " ON r.user_id = u.id AND r.status = 'finished' "
        "WHERE u.role = 'student' AND u.class_name = ? "
        "GROUP BY u.id ORDER BY avg_score DESC, u.id",
        (class_name,),
    ).fetchall()
    active = [row for row in students if row["total"] > 0]
    class_avg = round(sum(row["avg_score"] for row in active) / len(active), 1) if active else 0
    pass_rate = (
        round(
            sum(1 for row in active if row["avg_score"] >= 60) / len(active) * 100, 1
        )
        if active
        else 0
    )

    types = db.execute(
        "SELECT s.fraud_type, COUNT(*) AS total, ROUND(AVG(r.score), 1) AS avg_score "
        "FROM training_records r JOIN scenarios s ON s.id = r.scenario_id "
        "JOIN users u ON u.id = r.user_id "
        "WHERE u.class_name = ? AND r.status = 'finished' "
        "GROUP BY s.fraud_type ORDER BY total DESC",
        (class_name,),
    ).fetchall()

    risks = db.execute(
        "SELECT s.title, o.option_text, COUNT(*) AS times "
        "FROM training_answers a "
        "JOIN training_records r ON r.id = a.record_id "
        "JOIN users u ON u.id = r.user_id "
        "JOIN scene_options o ON o.id = a.option_id "
        "JOIN scenarios s ON s.id = r.scenario_id "
        "WHERE u.class_name = ? AND a.is_risky = 1 "
        "GROUP BY a.option_id ORDER BY times DESC, o.id LIMIT 5",
        (class_name,),
    ).fetchall()

    return {
        "class_name": class_name,
        "students": students,
        "active_count": len(active),
        "class_avg": class_avg,
        "pass_rate": pass_rate,
        "types": types,
        "risks": risks,
    }


def overview(db) -> dict:
    """管理员首页概览。"""
    def scalar(sql, params=()):
        row = db.execute(sql, params).fetchone()
        return row[0] if row else 0

    return {
        "user_count": scalar("SELECT COUNT(*) FROM users"),
        "student_count": scalar("SELECT COUNT(*) FROM users WHERE role = 'student'"),
        "scenario_count": scalar("SELECT COUNT(*) FROM scenarios"),
        "training_count": scalar(
            "SELECT COUNT(*) FROM training_records WHERE status = 'finished'"
        ),
        "avg_score": scalar(
            "SELECT COALESCE(ROUND(AVG(score), 1), 0) FROM training_records "
            "WHERE status = 'finished'"
        ),
        "review_count": scalar("SELECT COUNT(*) FROM scenario_reviews"),
        "announcement_count": scalar("SELECT COUNT(*) FROM announcements WHERE active = 1"),
        "recent": db.execute(
            "SELECT r.*, u.real_name, s.title FROM training_records r "
            "JOIN users u ON u.id = r.user_id JOIN scenarios s ON s.id = r.scenario_id "
            "WHERE r.status = 'finished' ORDER BY r.finished_at DESC LIMIT 8"
        ).fetchall(),
    }


def list_knowledge(db):
    return db.execute("SELECT * FROM knowledge ORDER BY category, id").fetchall()


def add_knowledge(db, title: str, category: str, content: str) -> int:
    title = (title or "").strip()
    category = (category or "").strip()
    content = (content or "").strip()
    if not title or not category or not content:
        raise ValueError("标题、分类和内容均不能为空")
    cur = db.execute(
        "INSERT INTO knowledge (title, category, content) VALUES (?, ?, ?)",
        (title, category, content),
    )
    db.commit()
    return cur.lastrowid


def toggle_scenario(db, scenario_id: int) -> int:
    row = db.execute("SELECT status FROM scenarios WHERE id = ?", (scenario_id,)).fetchone()
    if row is None:
        raise ValueError("情景不存在")
    new_status = 0 if row["status"] == 1 else 1
    db.execute("UPDATE scenarios SET status = ? WHERE id = ?", (new_status, scenario_id))
    db.commit()
    return new_status
