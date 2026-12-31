"""情景剧本与训练流程的核心业务逻辑。"""
from __future__ import annotations

from services.scoring import grade, normalize_score, summarize


class TrainingError(Exception):
    """训练流程中的业务异常。"""


def list_scenarios(
    db,
    include_disabled: bool = False,
    keyword: str = "",
    fraud_type: str = "",
    difficulty: str = "",
):
    sql = (
        "SELECT s.*, "
        " (SELECT COUNT(*) FROM training_records r WHERE r.scenario_id = s.id) AS training_count, "
        " (SELECT ROUND(AVG(rating), 1) FROM scenario_reviews sr WHERE sr.scenario_id = s.id) AS rating_avg, "
        " (SELECT COUNT(*) FROM scenario_reviews sr WHERE sr.scenario_id = s.id) AS rating_count "
        "FROM scenarios s"
    )
    conditions = []
    params: list = []
    if not include_disabled:
        conditions.append("s.status = 1")
    keyword = (keyword or "").strip()
    if keyword:
        conditions.append(
            "(s.title LIKE ? OR s.description LIKE ? OR s.fraud_type LIKE ?)"
        )
        like = f"%{keyword}%"
        params.extend([like, like, like])
    if fraud_type:
        conditions.append("s.fraud_type = ?")
        params.append(fraud_type)
    if difficulty:
        conditions.append("s.difficulty = ?")
        params.append(difficulty)
    if conditions:
        sql += " WHERE " + " AND ".join(conditions)
    sql += " ORDER BY s.id"
    return db.execute(sql, params).fetchall()


def list_user_records(db, user_id: int, status: str | None = None):
    sql = (
        "SELECT r.*, s.title, s.code, s.fraud_type, s.difficulty "
        "FROM training_records r JOIN scenarios s ON s.id = r.scenario_id "
        "WHERE r.user_id = ?"
    )
    params: list = [user_id]
    if status:
        sql += " AND r.status = ?"
        params.append(status)
    sql += (
        " ORDER BY CASE r.status WHEN 'ongoing' THEN 0 ELSE 1 END, "
        "r.started_at DESC, r.id DESC"
    )
    return db.execute(sql, params).fetchall()


def get_risk_answers(db, user_id: int, limit: int = 50):
    return db.execute(
        "SELECT a.*, o.option_text, s.title, s.fraud_type, r.finished_at "
        "FROM training_answers a "
        "JOIN training_records r ON r.id = a.record_id "
        "JOIN scene_options o ON o.id = a.option_id "
        "JOIN scenarios s ON s.id = r.scenario_id "
        "WHERE r.user_id = ? AND a.is_risky = 1 "
        "ORDER BY a.created_at DESC, a.id DESC LIMIT ?",
        (user_id, limit),
    ).fetchall()


def get_recommended_scenario(db, user_id: int):
    """优先推荐未训练过的情景，其次推荐平均分最低的情景。"""
    scenarios = list_scenarios(db)
    if not scenarios:
        return None
    stats = db.execute(
        "SELECT scenario_id, AVG(score) AS avg_score FROM training_records "
        "WHERE user_id = ? AND status = 'finished' GROUP BY scenario_id",
        (user_id,),
    ).fetchall()
    by_id = {row["scenario_id"]: row["avg_score"] for row in stats}
    untried = [scenario for scenario in scenarios if scenario["id"] not in by_id]
    if untried:
        return untried[0]
    return min(scenarios, key=lambda scenario: by_id.get(scenario["id"], 0))


def get_scenario(db, scenario_id: int):
    return db.execute("SELECT * FROM scenarios WHERE id = ?", (scenario_id,)).fetchone()


def get_node(db, scenario_id: int, node_key: str):
    return db.execute(
        "SELECT * FROM scene_nodes WHERE scenario_id = ? AND node_key = ?",
        (scenario_id, node_key),
    ).fetchone()


def get_options(db, node_id: int):
    return db.execute(
        "SELECT * FROM scene_options WHERE node_id = ? ORDER BY id", (node_id,)
    ).fetchall()


def get_first_node(db, scenario_id: int):
    return db.execute(
        "SELECT * FROM scene_nodes WHERE scenario_id = ? ORDER BY id LIMIT 1",
        (scenario_id,),
    ).fetchone()


def start_training(db, user_id: int, scenario_id: int) -> int:
    """创建一次训练记录，返回记录 ID。"""
    scenario = get_scenario(db, scenario_id)
    if scenario is None or scenario["status"] != 1:
        raise TrainingError("情景不存在或已下架")
    first_node = get_first_node(db, scenario_id)
    if first_node is None:
        raise TrainingError("该情景尚未配置剧情节点")
    if first_node["is_ending"]:
        raise TrainingError("该情景缺少有效的起始节点")

    cur = db.execute(
        "INSERT INTO training_records (user_id, scenario_id, current_node) VALUES (?, ?, ?)",
        (user_id, scenario_id, first_node["node_key"]),
    )
    db.commit()
    return cur.lastrowid


def get_record(db, record_id: int, user_id: int | None = None):
    sql = (
        "SELECT r.*, s.title, s.code, s.fraud_type, s.difficulty "
        "FROM training_records r JOIN scenarios s ON s.id = r.scenario_id "
        "WHERE r.id = ?"
    )
    params: list = [record_id]
    if user_id is not None:
        sql += " AND r.user_id = ?"
        params.append(user_id)
    return db.execute(sql, params).fetchone()


def get_answers(db, record_id: int):
    return db.execute(
        "SELECT a.*, o.option_text FROM training_answers a "
        "JOIN scene_options o ON o.id = a.option_id "
        "WHERE a.record_id = ? ORDER BY a.id",
        (record_id,),
    ).fetchall()


def submit_option(db, record_id: int, option_id: int, user_id: int) -> dict:
    """提交一次情景选择，推进剧情；到达结局时自动结算成绩。"""
    record = get_record(db, record_id, user_id)
    if record is None:
        raise TrainingError("训练记录不存在")
    if record["status"] != "ongoing":
        raise TrainingError("本次训练已结束，不能重复提交")

    node = get_node(db, record["scenario_id"], record["current_node"])
    if node is None:
        raise TrainingError("当前情景节点不存在")

    option = db.execute(
        "SELECT * FROM scene_options WHERE id = ? AND node_id = ?",
        (option_id, node["id"]),
    ).fetchone()
    if option is None:
        raise TrainingError("选项无效或不属于当前情景")

    next_node = get_node(db, record["scenario_id"], option["next_node_key"])
    if next_node is None:
        raise TrainingError("剧本配置错误：下一节点不存在")

    decisions = record["decisions"] + 1
    points = record["points"] + option["score"]
    risky_count = record["risky_count"] + option["is_risky"]
    finished = bool(next_node["is_ending"])
    score = normalize_score(points, decisions) if finished else 0
    level = grade(score) if finished else None

    with db:
        if finished:
            db.execute(
                "UPDATE training_records SET points = ?, score = ?, level = ?, status = 'finished', "
                "current_node = ?, decisions = ?, risky_count = ?, "
                "finished_at = datetime('now', 'localtime') WHERE id = ?",
                (
                    points,
                    score,
                    level,
                    next_node["node_key"],
                    decisions,
                    risky_count,
                    record_id,
                ),
            )
        else:
            db.execute(
                "UPDATE training_records SET points = ?, current_node = ?, decisions = ?, "
                "risky_count = ? WHERE id = ?",
                (points, next_node["node_key"], decisions, risky_count, record_id),
            )
        db.execute(
            "INSERT INTO training_answers (record_id, node_key, option_id, score, is_risky, feedback) "
            "VALUES (?, ?, ?, ?, ?, ?)",
            (
                record_id,
                record["current_node"],
                option_id,
                option["score"],
                option["is_risky"],
                option["feedback"],
            ),
        )

    return {
        "finished": finished,
        "option": option,
        "next_node": next_node,
        "score": score,
        "level": level,
    }


def build_training_result(db, record_id: int, user_id: int | None = None) -> dict:
    """汇总训练结果，供结果页展示。"""
    record = get_record(db, record_id, user_id)
    if record is None:
        raise TrainingError("训练记录不存在")
    answers = get_answers(db, record_id)
    if not answers:
        raise TrainingError("尚未产生答题记录")
    summary = summarize([dict(row) for row in answers])
    return {"record": record, "answers": answers, "summary": summary}


def validate_scenario_graph(db, scenario_id: int) -> bool:
    """校验情景剧情图的完整性，供后台管理与测试使用。

    规则：节点 key 唯一；非结局节点至少 2 个选项；选项指向的节点必须存在；
    结局节点不得有选项；选项分值在 0-20 之间。
    """
    nodes = db.execute(
        "SELECT * FROM scene_nodes WHERE scenario_id = ? ORDER BY id", (scenario_id,)
    ).fetchall()
    if not nodes:
        raise ValueError("情景没有节点")
    keys = {node["node_key"] for node in nodes}
    if len(keys) != len(nodes):
        raise ValueError("情景节点 key 重复")

    for node in nodes:
        options = get_options(db, node["id"])
        if node["is_ending"]:
            if options:
                raise ValueError(f"结局节点 {node['node_key']} 不应包含选项")
            continue
        if len(options) < 2:
            raise ValueError(f"节点 {node['node_key']} 至少需要 2 个选项")
        for option in options:
            if option["next_node_key"] not in keys:
                raise ValueError(
                    f"节点 {node['node_key']} 的选项指向不存在的节点 "
                    f"{option['next_node_key']}"
                )
            if not 0 <= option["score"] <= 20:
                raise ValueError(f"选项 {option['id']} 的分值超出 0-20 范围")
    return True
