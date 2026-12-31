"""知识追踪与个性化学习路径：用 BKT（贝叶斯知识追踪）估计各诈骗类型掌握概率并推荐下一步。"""
from __future__ import annotations

from collections import defaultdict

from challenge_data import CHALLENGES

P_INIT = 0.25
P_LEARN = 0.12
P_SLIP = 0.12
P_GUESS = 0.22

CHALLENGE_TYPE_MAP = {
    "冒充教务": "资助诈骗",
    "游戏交易": "虚假交易",
    "虚假贷款": "校园贷",
    "虚假交易": "虚假交易",
}

KNOWLEDGE_HINTS = {
    "刷单返利": "刷单",
    "冒充客服": "客服",
    "冒充公检法": "公检法",
    "校园贷": "校园贷",
    "虚假交易": "游戏",
    "虚假票务": "票务",
    "情感投资": "杀猪盘",
    "冒充熟人": "个人信息",
    "虚假中奖": "个人信息",
    "虚假兼职": "刷单",
    "虚假购物": "客服",
    "资助诈骗": "助学金",
}


def bkt_update(mastery: float, success: bool) -> float:
    """一次答题/训练后的 BKT 后验更新。"""
    if success:
        observed = mastery * (1 - P_SLIP) / (
            mastery * (1 - P_SLIP) + (1 - mastery) * P_GUESS
        )
    else:
        observed = mastery * P_SLIP / (
            mastery * P_SLIP + (1 - mastery) * (1 - P_GUESS)
        )
    return round(min(0.98, observed + (1 - observed) * P_LEARN), 4)


def build_learning_path(db, user_id: int) -> dict:
    """汇总训练、挑战等证据，估计 12 类骗局掌握度，输出雷达图数据与个性化路径。"""
    scenarios = db.execute(
        "SELECT id, title, fraud_type FROM scenarios WHERE status = 1 ORDER BY id"
    ).fetchall()
    types = []
    seen = set()
    for row in scenarios:
        if row["fraud_type"] not in seen:
            seen.add(row["fraud_type"])
            types.append(row["fraud_type"])
    knowledge_rows = db.execute("SELECT id, title, category FROM knowledge ORDER BY id").fetchall()

    mastery = {fraud_type: P_INIT for fraud_type in types}
    attempts = defaultdict(int)
    scores = defaultdict(list)

    # 训练证据（按完成时间先后做 BKT 更新）
    records = db.execute(
        "SELECT r.score, s.fraud_type FROM training_records r "
        "JOIN scenarios s ON s.id = r.scenario_id "
        "WHERE r.user_id = ? AND r.status = 'finished' ORDER BY r.finished_at, r.id",
        (user_id,),
    ).fetchall()
    for row in records:
        fraud_type = row["fraud_type"]
        if fraud_type not in mastery:
            continue
        attempts[fraud_type] += 1
        scores[fraud_type].append(row["score"])
        mastery[fraud_type] = bkt_update(mastery[fraud_type], row["score"] >= 80)

    # 情景挑战证据
    challenge_map = {
        item["key"]: CHALLENGE_TYPE_MAP.get(item["fraud_type"], item["fraud_type"])
        for item in CHALLENGES
    }
    runs = db.execute(
        "SELECT challenge_key, score FROM challenge_runs "
        "WHERE user_id = ? AND status = 'finished' ORDER BY finished_at, id",
        (user_id,),
    ).fetchall()
    for run in runs:
        fraud_type = challenge_map.get(run["challenge_key"])
        if fraud_type in mastery:
            attempts[fraud_type] += 1
            mastery[fraud_type] = bkt_update(mastery[fraud_type], run["score"] >= 70)

    # 测验与学习记录给全局微小提升（表示知识迁移）
    quiz_best = db.execute(
        "SELECT COALESCE(MAX(score), 0) AS best FROM quiz_attempts WHERE user_id = ?",
        (user_id,),
    ).fetchone()["best"]
    if quiz_best >= 80:
        for fraud_type in mastery:
            mastery[fraud_type] = round(min(0.98, mastery[fraud_type] + 0.02), 4)

    # 按诈骗类型匹配知识条目和待加强情景
    scenario_by_type = defaultdict(list)
    for row in scenarios:
        scenario_by_type[row["fraud_type"]].append(row)
    finished_ids = {
        row["scenario_id"]
        for row in db.execute(
            "SELECT DISTINCT scenario_id FROM training_records WHERE user_id = ? AND status = 'finished'",
            (user_id,),
        ).fetchall()
    }

    detail = []
    for fraud_type in types:
        value = mastery[fraud_type]
        if value >= 0.8:
            status, tone = "已掌握", "high"
        elif value >= 0.5:
            status, tone = "巩固中", "medium"
        else:
            status, tone = "待加强", "low"
        knowledge_title = ""
        hint = KNOWLEDGE_HINTS.get(fraud_type, fraud_type[:2])
        for row in knowledge_rows:
            if hint in row["title"] or hint in row["category"]:
                knowledge_title = row["title"]
                break
        candidates = scenario_by_type.get(fraud_type, [])
        candidates_sorted = sorted(
            candidates, key=lambda row: (row["id"] in finished_ids, row["id"])
        )
        recommended = candidates_sorted[0] if candidates_sorted else None
        avg_score = round(sum(scores[fraud_type]) / len(scores[fraud_type]), 1) if scores[fraud_type] else 0
        detail.append(
            {
                "fraud_type": fraud_type,
                "mastery": value,
                "percent": round(value * 100),
                "status": status,
                "tone": tone,
                "attempts": attempts[fraud_type],
                "avg_score": avg_score,
                "knowledge_title": knowledge_title or "反诈知识库",
                "scenario_id": recommended["id"] if recommended else None,
                "scenario_title": recommended["title"] if recommended else "暂无情景",
                "finished": bool(recommended and recommended["id"] in finished_ids),
            }
        )

    detail_sorted = sorted(detail, key=lambda item: (item["mastery"], item["fraud_type"]))
    weakest = detail_sorted[:3]
    strongest = sorted(detail, key=lambda item: -item["mastery"])[:3]
    overall = round(sum(item["mastery"] for item in detail) / len(detail) * 100) if detail else 0

    path = []
    if weakest:
        top_weak = weakest[0]
        path.append(
            {
                "step": 1,
                "title": f"复习知识：{top_weak['fraud_type']}",
                "desc": f"先看《{top_weak['knowledge_title']}》，掌握高发话术与识别要点。",
                "url": "/knowledge",
                "action": "去知识库",
            }
        )
        path.append(
            {
                "step": 2,
                "title": f"专项训练：{top_weak['scenario_title']}",
                "desc": f"当前掌握度 {top_weak['percent']}%，通过情景训练补齐高频风险点。",
                "url": f"/scenarios/{top_weak['scenario_id']}" if top_weak["scenario_id"] else "/scenarios",
                "action": "开始训练",
            }
        )
    if len(weakest) > 1:
        second = weakest[1]
        path.append(
            {
                "step": 3,
                "title": f"巩固训练：{second['fraud_type']}",
                "desc": f"掌握度 {second['percent']}%，建议再完成 1 个相关情景或挑战。",
                "url": f"/scenarios/{second['scenario_id']}" if second["scenario_id"] else "/scenarios",
                "action": "继续巩固",
            }
        )
    path.append(
        {
            "step": len(path) + 1,
            "title": "随机情景挑战",
            "desc": "6 轮渐进诱惑对话，支持自由回答与反套路 AI 评分。",
            "url": "/challenge/",
            "action": "进入挑战",
        }
    )
    path.append(
        {
            "step": len(path) + 1,
            "title": "知识测验检验",
            "desc": "10 题四部分混考：单选、多选、填空、自由回答。",
            "url": "/quiz",
            "action": "去测验",
        }
    )

    return {
        "overall": overall,
        "types": detail,
        "radar": {
            "labels": [item["fraud_type"] for item in detail],
            "values": [item["percent"] for item in detail],
        },
        "weakest": weakest,
        "strongest": strongest,
        "path": path,
        "evidence": {
            "training_count": len(records),
            "challenge_count": len(runs),
            "quiz_best": quiz_best,
        },
        "algorithm": "BKT 贝叶斯知识追踪（P_init=0.25, P_learn=0.12, P_slip=0.12, P_guess=0.22）",
    }
