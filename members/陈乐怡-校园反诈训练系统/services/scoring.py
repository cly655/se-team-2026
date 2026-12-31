"""情景训练评分引擎。

设计为纯函数，不依赖 Flask 与数据库，便于单元测试和复用。
"""
from __future__ import annotations

from typing import Iterable, Mapping

MAX_SCORE_PER_DECISION = 20
LEVEL_RULES = ((90, "优秀"), (75, "良好"), (60, "合格"), (0, "待提升"))


def normalize_score(points: int, decisions: int) -> int:
    """将累计得分归一化为百分制。

    :param points: 学生累计获得的分数
    :param decisions: 已完成的决策次数
    :raises ValueError: 决策次数不大于 0，或得分为负数
    """
    if decisions <= 0:
        raise ValueError("决策次数必须大于 0")
    if points < 0:
        raise ValueError("得分不能为负数")
    max_points = decisions * MAX_SCORE_PER_DECISION
    return int(round(min(points / max_points, 1.0) * 100))


def grade(score: int) -> str:
    """根据百分制成绩返回等级。"""
    if not 0 <= score <= 100:
        raise ValueError("成绩必须在 0 到 100 之间")
    for threshold, label in LEVEL_RULES:
        if score >= threshold:
            return label
    return "待提升"


def summarize(answers: Iterable[Mapping]) -> dict:
    """汇总一次训练的答题记录，生成成绩与改进建议。

    每条 answer 至少包含 ``score``、``is_risky`` 两个字段。
    """
    answers = list(answers)
    if not answers:
        raise ValueError("答案列表不能为空")

    decisions = len(answers)
    points = sum(int(item["score"]) for item in answers)
    risky_count = sum(int(item.get("is_risky", 0)) for item in answers)
    score = normalize_score(points, decisions)
    level = grade(score)

    if score >= 90:
        suggestion = "反诈意识很强，能够识别常见话术并作出正确处置，请继续保持。"
    elif score >= 75:
        suggestion = "整体判断较好，但个别环节仍有风险，建议复习对应骗局的典型话术。"
    elif score >= 60:
        suggestion = "基本能够识别骗局，但容易被“小额返利”“订单信息”等话术影响，建议加强训练。"
    else:
        suggestion = "风险识别能力不足，建议系统学习反诈知识后重新训练，并牢记“不轻信、不转账、不泄露”。"

    if risky_count:
        suggestion += f" 本次训练出现 {risky_count} 次高风险选择，请重点复盘。"

    return {
        "decisions": decisions,
        "points": points,
        "max_points": decisions * MAX_SCORE_PER_DECISION,
        "score": score,
        "level": level,
        "risky_count": risky_count,
        "suggestion": suggestion,
    }
