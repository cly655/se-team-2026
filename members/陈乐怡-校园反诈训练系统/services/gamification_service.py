"""成就徽章、排行榜与学习证书。"""
from __future__ import annotations

import sqlite3
from datetime import datetime

from services.stats_service import class_stats


def achievements(db, user_id: int) -> dict:
    rows = db.execute(
        "SELECT r.*, s.fraud_type FROM training_records r "
        "JOIN scenarios s ON s.id = r.scenario_id "
        "WHERE r.user_id = ? AND r.status = 'finished'",
        (user_id,),
    ).fetchall()
    total = len(rows)
    risky = sum(row["risky_count"] for row in rows)
    perfect = any(row["score"] == 100 for row in rows)
    scenario_ids = {row["scenario_id"] for row in rows}
    fraud_types = {row["fraud_type"] for row in rows}
    active_count = db.execute(
        "SELECT COUNT(*) AS c FROM scenarios WHERE status = 1"
    ).fetchone()["c"]

    try:
        quiz_best = db.execute(
            "SELECT COALESCE(MAX(score), 0) AS best FROM quiz_attempts WHERE user_id = ?",
            (user_id,),
        ).fetchone()["best"]
    except sqlite3.OperationalError:
        quiz_best = 0

    badges = [
        ("first", "初出茅庐", "完成第一次情景训练", "初", "blue", total >= 1),
        ("perfect", "火眼金睛", "任意情景获得 100 分", "眼", "green", perfect),
        (
            "all",
            "全场景通关",
            "完成全部上架情景",
            "全",
            "teal",
            active_count > 0 and len(scenario_ids) >= active_count,
        ),
        ("zero", "零风险达人", "累计 3 次训练且没有高风险选择", "零", "amber", total >= 3 and risky == 0),
        ("quiz", "知识达人", "知识测验最高分达到 80 分", "知", "purple", quiz_best >= 80),
        ("diligent", "勤奋训练", "累计完成 5 次情景训练", "勤", "blue", total >= 5),
        ("explorer", "多面手", "训练覆盖 3 类以上诈骗", "多", "teal", len(fraud_types) >= 3),
    ]
    items = [
        {
            "code": code,
            "name": name,
            "desc": desc,
            "icon": icon,
            "tone": tone,
            "earned": bool(earned),
        }
        for code, name, desc, icon, tone, earned in badges
    ]
    return {
        "badges": items,
        "earned_count": sum(1 for item in items if item["earned"]),
        "total": len(items),
        "quiz_best": quiz_best,
    }


def leaderboard(db, class_name: str, limit: int = 10) -> list:
    data = class_stats(db, class_name)
    rows = [dict(row) for row in data["students"] if row["total"] > 0]
    rows.sort(key=lambda item: (-item["avg_score"], -item["best_score"], item["id"]))
    result = []
    for index, row in enumerate(rows[:limit], 1):
        row["rank"] = index
        result.append(row)
    return result


def certificate_status(db, user_id: int) -> dict:
    rows = db.execute(
        "SELECT r.*, s.title FROM training_records r "
        "JOIN scenarios s ON s.id = r.scenario_id "
        "WHERE r.user_id = ? AND r.status = 'finished'",
        (user_id,),
    ).fetchall()
    scenario_ids = {row["scenario_id"] for row in rows}
    scores = [row["score"] for row in rows]
    avg = round(sum(scores) / len(scores), 1) if scores else 0
    required_scenarios = 3
    required_avg = 80
    eligible = len(scenario_ids) >= required_scenarios and avg >= required_avg
    return {
        "eligible": eligible,
        "completed": len(scenario_ids),
        "required_scenarios": required_scenarios,
        "avg": avg,
        "required_avg": required_avg,
        "certificate_no": f"CAFSTS-{datetime.now().year}-{user_id:04d}",
        "scenarios": rows,
    }
