"""反诈知识测验：抽题、判分（单选 / 多选 / 自由回答）、记录与统计。"""
from __future__ import annotations

import json
import random

from services.reply_analyzer import analyze_reply

DEFAULT_QUIZ_COUNT = 10
TYPE_QUOTA = {"single": 4, "multi": 3, "blank": 2, "free": 1}


def _field(row, key, default=None):
    """兼容 sqlite3.Row 与 dict，读取可能不存在的字段。"""
    try:
        value = row[key]
    except (KeyError, IndexError):
        return default
    return default if value is None else value


def _question_type(row) -> str:
    return _field(row, "question_type", "single") or "single"


def _category(row) -> str:
    return _field(row, "category", "knowledge") or "knowledge"


def _options(row) -> dict:
    return {
        letter: _field(row, f"option_{letter.lower()}")
        for letter in "ABCD"
        if _field(row, f"option_{letter.lower()}")
    }


def get_quiz_questions(db, count: int = DEFAULT_QUIZ_COUNT):
    """随机抽题；默认按 10 题混考配额：4 单选 + 3 多选 + 2 填空 + 1 自由回答。"""
    rows = list(db.execute("SELECT * FROM quiz_questions ORDER BY id").fetchall())
    if not rows:
        return []

    if count == DEFAULT_QUIZ_COUNT:
        buckets = {
            qtype: [row for row in rows if _question_type(row) == qtype]
            for qtype in TYPE_QUOTA
        }
        if all(len(buckets[qtype]) >= quota for qtype, quota in TYPE_QUOTA.items()):
            picked = []
            for qtype, quota in TYPE_QUOTA.items():
                picked.extend(random.sample(buckets[qtype], quota))
            random.shuffle(picked)
            return picked

    count = max(1, min(count, len(rows)))
    return random.sample(rows, count)


def get_questions_by_ids(db, question_ids):
    """按给定顺序返回题目，用于提交后判分。"""
    ids = [int(item) for item in question_ids]
    if not ids:
        return []
    placeholders = ",".join("?" for _ in ids)
    rows = db.execute(
        f"SELECT * FROM quiz_questions WHERE id IN ({placeholders})", ids
    ).fetchall()
    by_id = {row["id"]: row for row in rows}
    return [by_id[qid] for qid in ids if qid in by_id]


def _parse_keywords(question) -> list:
    raw = _field(question, "keywords", "")
    if not raw:
        return []
    if isinstance(raw, list):
        return raw
    try:
        data = json.loads(raw)
    except (TypeError, ValueError):
        return []
    return data if isinstance(data, list) else []


def _grade_keywords(question, raw_answer: str, points: int):
    """知识类自由回答：只有命中关键词才获得对应关键词的分数。"""
    keywords = _parse_keywords(question)
    if not keywords or not raw_answer.strip():
        hits, missed = [], [item.get("label", "") for item in keywords]
        return 0, hits, missed, "未命中关键词，不得分。"
    text = raw_answer.lower().replace(" ", "").replace("\n", "")
    got = 0
    hits, missed = [], []
    for item in keywords:
        words = item.get("words") or []
        matched = any(str(word).lower() in text for word in words if str(word).strip())
        if matched:
            got += int(item.get("points", 0))
            hits.append(item.get("label", ""))
        else:
            missed.append(item.get("label", ""))
    got = max(0, min(points, got))
    if hits:
        feedback = "命中关键词：" + "、".join(hits)
        if missed:
            feedback += "；未命中：" + "、".join(missed)
    else:
        feedback = "未命中关键词，不得分。"
    return got, hits, missed, feedback


def _grade_scenario(raw_answer: str, points: int):
    """情景类自由回答：复用情景挑战的 AI 语义评分，再折算为本题分值。"""
    if not raw_answer.strip():
        return 0, 0, "未作答，AI 无法评分。", []
    analysis = analyze_reply(raw_answer)
    ai_score = int(analysis["score"])
    got = max(0, min(points, int(round(ai_score * points / 100))))
    return got, ai_score, analysis["comment"], list(analysis.get("tags") or [])


def grade_quiz(questions, answers: dict) -> dict:
    """对答案进行判分，返回得分、全对题数与逐题解析。

    支持单选、多选、知识类自由回答（关键词）和情景类自由回答（AI 评分）。
    :param questions: 题目序列（sqlite3.Row 或 dict）
    :param answers: {题目ID字符串: 选项字母串或自由回答文本}
    """
    questions = list(questions)
    if not questions:
        return {"total": 0, "correct": 0, "score": 0, "details": []}

    details = []
    correct = 0
    total_points = 0
    earned_points = 0
    for question in questions:
        question_id = str(question["id"])
        raw_answer = str(answers.get(question_id) or "").strip()
        qtype = _question_type(question)
        category = _category(question)
        options = _options(question)
        points = int(_field(question, "points", 10) or 10)
        right = str(_field(question, "answer", "") or "").strip()
        total_points += points

        ai_score = None
        comment = ""
        keyword_hits, keyword_missed = [], []
        if qtype == "multi":
            selected = "".join(
                sorted({ch.upper() for ch in raw_answer if ch.upper() in "ABCD"})
            )
            expected = "".join(sorted({ch.upper() for ch in right if ch.upper() in "ABCD"}))
            is_correct = bool(expected) and selected == expected
            got = points if is_correct else 0
            selected_text = "、".join(
                f"{letter}. {options.get(letter, '')}" for letter in selected
            ) or "未作答"
            answer_text = "；".join(
                f"{letter}. {options.get(letter, '')}" for letter in expected
            )
        elif qtype in ("blank", "free"):
            selected = raw_answer
            is_correct = False
            if qtype == "free":
                got, ai_score, comment, _tags = _grade_scenario(raw_answer, points)
                is_correct = bool(raw_answer) and got == points
            else:
                got, keyword_hits, keyword_missed, comment = _grade_keywords(
                    question, raw_answer, points
                )
                is_correct = got == points
            selected_text = raw_answer or "未作答"
            answer_text = right
        else:
            selected = raw_answer.upper()
            expected = right.upper()
            is_correct = bool(expected) and selected == expected
            got = points if is_correct else 0
            selected_text = (
                f"{selected}. {options.get(selected, '')}" if selected else "未作答"
            )
            answer_text = f"{expected}. {options.get(expected, '')}"

        if is_correct:
            correct += 1
        earned_points += got
        details.append(
            {
                "id": question["id"],
                "question": question["question"],
                "fraud_type": question["fraud_type"],
                "category": category,
                "question_type": qtype,
                "points": points,
                "earned": got,
                "selected": selected,
                "selected_text": selected_text,
                "answer": right,
                "answer_text": answer_text,
                "is_correct": is_correct,
                "analysis": question["analysis"],
                "options": options,
                "ai_score": ai_score,
                "comment": comment,
                "keyword_hits": keyword_hits,
                "keyword_missed": keyword_missed,
            }
        )

    score = int(round(earned_points / total_points * 100)) if total_points else 0
    return {
        "total": len(questions),
        "correct": correct,
        "score": score,
        "details": details,
    }


def save_attempt(db, user_id: int, total: int, correct: int, score: int) -> int:
    cur = db.execute(
        "INSERT INTO quiz_attempts (user_id, total, correct, score) VALUES (?, ?, ?, ?)",
        (user_id, total, correct, score),
    )
    db.commit()
    return cur.lastrowid


def quiz_stats(db, user_id: int) -> dict:
    rows = db.execute(
        "SELECT * FROM quiz_attempts WHERE user_id = ? ORDER BY created_at DESC, id DESC",
        (user_id,),
    ).fetchall()
    total = len(rows)
    scores = [row["score"] for row in rows]
    return {
        "count": total,
        "best": max(scores) if scores else 0,
        "avg": round(sum(scores) / total, 1) if total else 0,
        "recent": rows[:5],
    }
