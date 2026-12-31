"""教师数据驾驶舱：班级概览、类型分布、训练趋势、风险热力图与诊断建议。"""
from __future__ import annotations

from collections import defaultdict
from datetime import date, timedelta


def _class_list(db) -> list[str]:
    rows = db.execute(
        "SELECT name AS class_name FROM classes "
        "UNION SELECT DISTINCT class_name FROM users "
        "WHERE class_name IS NOT NULL AND class_name != '' "
        "ORDER BY class_name"
    ).fetchall()
    return [row["class_name"] for row in rows]


def _student_filter(class_name: str, alias: str = "u"):
    if class_name:
        return f" AND {alias}.class_name = ? ", [class_name]
    return "", []


def build_cockpit(db, class_name: str = "") -> dict:
    """构建教师数据驾驶舱所需的聚合数据。"""
    all_classes = _class_list(db)
    cond, params = _student_filter(class_name)
    if class_name and class_name not in all_classes:
        all_classes = [class_name] + all_classes

    student_rows = db.execute(
        "SELECT u.id, u.real_name, u.username, u.class_name FROM users u "
        "WHERE u.role = 'student'" + cond + " ORDER BY u.id",
        params,
    ).fetchall()
    student_ids = [row["id"] for row in student_rows]
    id_placeholders = ",".join("?" for _ in student_ids) if student_ids else "NULL"
    id_params = student_ids

    # 训练记录概览
    record_rows = db.execute(
        "SELECT r.*, s.fraud_type, s.title FROM training_records r "
        "JOIN scenarios s ON s.id = r.scenario_id "
        "WHERE r.status = 'finished' AND r.user_id IN (" + id_placeholders + ")",
        id_params,
    ).fetchall()
    scores = [row["score"] for row in record_rows]
    trained_students = {row["user_id"] for row in record_rows}
    overview = {
        "student_count": len(student_rows),
        "trained_students": len(trained_students),
        "training_count": len(record_rows),
        "avg_score": round(sum(scores) / len(scores), 1) if scores else 0,
        "pass_rate": round(sum(1 for s in scores if s >= 60) / len(scores) * 100, 1) if scores else 0,
        "excellent_rate": round(sum(1 for s in scores if s >= 80) / len(scores) * 100, 1) if scores else 0,
    }

    quiz_rows = db.execute(
        "SELECT user_id, score FROM quiz_attempts WHERE user_id IN (" + id_placeholders + ")",
        id_params,
    ).fetchall()
    quiz_scores = [row["score"] for row in quiz_rows]
    overview["quiz_count"] = len(quiz_rows)
    overview["quiz_avg"] = round(sum(quiz_scores) / len(quiz_scores), 1) if quiz_scores else 0
    challenge_count = db.execute(
        "SELECT COUNT(*) AS c FROM challenge_runs WHERE status = 'finished' "
        "AND user_id IN (" + id_placeholders + ")",
        id_params,
    ).fetchone()["c"]
    overview["challenge_count"] = challenge_count

    # 各诈骗类型平均分 / 训练次数
    type_bucket = defaultdict(lambda: {"count": 0, "total": 0, "pass": 0})
    for row in record_rows:
        item = type_bucket[row["fraud_type"]]
        item["count"] += 1
        item["total"] += row["score"]
        item["pass"] += 1 if row["score"] >= 60 else 0
    type_stats = [
        {
            "fraud_type": fraud_type,
            "count": item["count"],
            "avg_score": round(item["total"] / item["count"], 1) if item["count"] else 0,
            "pass_rate": round(item["pass"] / item["count"] * 100, 1) if item["count"] else 0,
        }
        for fraud_type, item in type_bucket.items()
    ]
    type_stats.sort(key=lambda item: -item["count"])

    # 近 7 天训练趋势
    days = [(date.today() - timedelta(days=i)).isoformat() for i in range(6, -1, -1)]
    daily = {day: {"count": 0, "total": 0} for day in days}
    for row in record_rows:
        day = (row["finished_at"] or "")[:10]
        if day in daily:
            daily[day]["count"] += 1
            daily[day]["total"] += row["score"]
    trend = [
        {
            "date": day[5:],
            "count": daily[day]["count"],
            "avg_score": round(daily[day]["total"] / daily[day]["count"], 1) if daily[day]["count"] else 0,
        }
        for day in days
    ]

    # 班级 × 诈骗类型风险热力图（平均分；无数据为 None）
    heat_classes = [class_name] if class_name else [
        name for name in all_classes
        if any(row["class_name"] == name for row in student_rows)
    ] or all_classes
    heat_types = []
    for row in db.execute("SELECT DISTINCT fraud_type FROM scenarios ORDER BY id").fetchall():
        if row["fraud_type"] not in heat_types:
            heat_types.append(row["fraud_type"])
    heat_map = {}
    if heat_classes:
        placeholders = ",".join("?" for _ in heat_classes)
        rows = db.execute(
            "SELECT u.class_name, s.fraud_type, COUNT(*) AS c, ROUND(AVG(r.score), 1) AS avg_score "
            "FROM training_records r JOIN scenarios s ON s.id = r.scenario_id "
            "JOIN users u ON u.id = r.user_id "
            "WHERE r.status = 'finished' AND u.class_name IN (" + placeholders + ") "
            "GROUP BY u.class_name, s.fraud_type",
            heat_classes,
        ).fetchall()
        for row in rows:
            heat_map[(row["class_name"], row["fraud_type"])] = {
                "avg": row["avg_score"],
                "count": row["c"],
            }
    heatmap = {
        "classes": heat_classes,
        "types": heat_types,
        "cells": [
            {
                "class_name": cls,
                "fraud_type": fraud_type,
                "avg": (heat_map.get((cls, fraud_type)) or {}).get("avg"),
                "count": (heat_map.get((cls, fraud_type)) or {}).get("count", 0),
            }
            for cls in heat_classes
            for fraud_type in heat_types
        ],
    }

    # 高频高风险选项
    risky_rows = db.execute(
        "SELECT s.title AS scenario_title, o.option_text, COUNT(*) AS times "
        "FROM training_answers a JOIN training_records r ON r.id = a.record_id "
        "JOIN scene_options o ON o.id = a.option_id "
        "JOIN scene_nodes n ON n.id = o.node_id "
        "JOIN scenarios s ON s.id = r.scenario_id "
        "WHERE a.is_risky = 1 AND r.user_id IN (" + id_placeholders + ") "
        "GROUP BY a.option_id ORDER BY times DESC, o.id LIMIT 6",
        id_params,
    ).fetchall()
    top_risky = [dict(row) for row in risky_rows]

    # 学生明细与薄弱学生
    student_summary = []
    for row in student_rows:
        own = [item for item in record_rows if item["user_id"] == row["id"]]
        own_scores = [item["score"] for item in own]
        own_risky = db.execute(
            "SELECT COALESCE(SUM(a.is_risky), 0) AS c FROM training_answers a "
            "JOIN training_records r ON r.id = a.record_id WHERE r.user_id = ?",
            (row["id"],),
        ).fetchone()["c"]
        best_quiz = db.execute(
            "SELECT COALESCE(MAX(score), 0) AS best FROM quiz_attempts WHERE user_id = ?",
            (row["id"],),
        ).fetchone()["best"]
        avg = round(sum(own_scores) / len(own_scores), 1) if own_scores else 0
        if not own:
            status, tone = "未开始", "gray"
        elif avg < 60:
            status, tone = "需关注", "red"
        elif avg >= 80:
            status, tone = "优秀", "green"
        else:
            status, tone = "一般", "amber"
        student_summary.append(
            {
                "id": row["id"],
                "real_name": row["real_name"],
                "username": row["username"],
                "class_name": row["class_name"] or "未加入班级",
                "total": len(own),
                "avg_score": avg,
                "risky_count": own_risky,
                "quiz_best": best_quiz,
                "status": status,
                "tone": tone,
            }
        )
    student_summary.sort(key=lambda item: (item["total"] == 0, item["avg_score"], -item["risky_count"]))
    weak_students = student_summary[:6]

    # 诊断建议
    advice = []
    if not record_rows:
        advice.append("当前班级还没有完成的训练记录，建议先组织学生完成 1 个入门情景。")
    else:
        weakest_type = min(type_stats, key=lambda item: item["avg_score"])
        advice.append(
            f"薄弱诈骗类型是「{weakest_type['fraud_type']}」，平均分 {weakest_type['avg_score']} 分，建议安排专项复习与情景训练。"
        )
        if overview["pass_rate"] < 80:
            advice.append(f"班级及格率 {overview['pass_rate']}%，仍有提升空间，可重点关注平均分低于 60 分的学生。")
        else:
            advice.append(f"班级及格率 {overview['pass_rate']}%，整体掌握情况良好，可继续挑战更高难度情景。")
        if top_risky:
            advice.append(
                f"最常见的高风险选择出现在《{top_risky[0]['scenario_title']}》，累计出现 {top_risky[0]['times']} 次，建议课堂重点讲解。"
            )
    if overview["trained_students"] < overview["student_count"]:
        unfinished = overview["student_count"] - overview["trained_students"]
        advice.append(f"还有 {unfinished} 名学生未开始情景训练，建议提醒他们尽快完成首次训练。")

    return {
        "class_name": class_name or "全部班级",
        "classes": all_classes,
        "selected_class": class_name,
        "overview": overview,
        "type_stats": type_stats,
        "trend": trend,
        "heatmap": heatmap,
        "top_risky": top_risky,
        "weak_students": weak_students,
        "advice": advice,
    }
