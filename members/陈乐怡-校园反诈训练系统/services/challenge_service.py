"""情景挑战核心业务逻辑：状态推进、AI 评分接入与复盘汇总。"""
from __future__ import annotations

import json

from challenge_data import CHALLENGES, get_challenge
from services import adaptive_opponent_service as adaptive_ai
from services.reply_analyzer import analyze_reply


class ChallengeError(Exception):
    """挑战流程中的业务异常。"""


STATE_KEYS = ("trust", "vigilance", "exposure", "money")
STATE_META = (
    {"key": "trust", "label": "信任建立", "tone": "pink", "hint": "越高，对方越容易带你走"},
    {"key": "vigilance", "label": "你的警惕", "tone": "mint", "hint": "越高，越容易识破话术"},
    {"key": "exposure", "label": "信息暴露", "tone": "lavender", "hint": "越高，对方掌握你越多信息"},
    {"key": "money", "label": "资金风险", "tone": "yellow", "hint": "越高，越接近转钱"},
)
EFFECT_LABELS = {
    "trust": "信任",
    "vigilance": "警惕",
    "exposure": "暴露",
    "money": "资金风险",
}
LEVELS = (
    (85, "反诈清醒派", "你几乎没被带进对方的节奏，关键时刻懂得停下来核实。"),
    (75, "稳健观察员", "整体保持理性，个别环节还可以更果断、更早止损。"),
    (60, "摇摆型选手", "你有警觉，但对方的话术几次让你动摇，需要复盘转折点。"),
    (45, "高风险易感", "你在关键节点放松了警惕，现实中很可能已经造成损失。"),
    (0, "高危易受骗", "你几乎跟着对方的剧本走了，请重点复盘每一轮话术。"),
)
ADVICE = {
    "trust": "不要因为对方“像好人”“有内部关系”就放下戒心，身份和收益都可以伪造。",
    "vigilance": "遇到催促、稀缺、私下交易时，先停三秒，主动通过官方渠道核实。",
    "exposure": "手机号、微信号、验证码、身份证和银行卡信息不要通过聊天发给陌生人。",
    "money": "任何要求先转账、交保证金、追加才能提现的说法，都先停下来问问辅导员或拨打 96110。",
}


def default_state(challenge: dict) -> dict:
    """根据挑战初始配置生成隐藏状态。"""
    raw = challenge.get("start_state", {})
    state = {key: int(raw.get(key, 0)) for key in STATE_KEYS}
    state["flags"] = []
    state["adaptive"] = None
    return state


def load_state(run) -> dict:
    """从数据库记录中还原隐藏状态。"""
    try:
        data = json.loads(run["state_json"] or "{}")
    except (TypeError, ValueError):
        data = {}
    state = {key: int(data.get(key, 0)) for key in STATE_KEYS}
    flags = data.get("flags", [])
    state["flags"] = list(flags) if isinstance(flags, list) else []
    adaptive = data.get("adaptive")
    state["adaptive"] = adaptive if isinstance(adaptive, dict) and adaptive else None
    return state


def dump_state(state: dict) -> str:
    payload = {key: int(state.get(key, 0)) for key in STATE_KEYS}
    payload["flags"] = list(state.get("flags", []))
    if state.get("adaptive"):
        payload["adaptive"] = state["adaptive"]
    return json.dumps(payload, ensure_ascii=False)


def resolve_message(turn: dict, state: dict) -> str:
    """按状态标记和信任度选择 AI 本轮话术，让对话会“看人下菜碟”。"""
    for item in turn.get("message_by_flag", []):
        if item.get("flag") in state.get("flags", []):
            return item["text"]
    if "message_by_trust" in turn:
        variants = turn["message_by_trust"]
        return variants["high"] if state.get("trust", 0) >= 55 else variants["low"]
    return turn.get("message", "")


def resolve_ai_message(challenge: dict, turn: dict, state: dict, stage: int):
    """返回本轮 AI 话术；自适应模式下附带 UCB 选择的策略话术面板。"""
    base = resolve_message(turn, state)
    if state.get("adaptive"):
        selection = adaptive_ai.compose_message(
            base, state, int(stage), len(challenge["turns"])
        )
        return selection["message"], selection
    return base, None


def current_turn(challenge: dict, run) -> dict | None:
    turns = challenge["turns"]
    stage = int(run["stage"])
    if 0 <= stage < len(turns):
        return turns[stage]
    return None


def get_run(db, run_id: int, user_id: int | None = None):
    sql = "SELECT * FROM challenge_runs WHERE id = ?"
    params: list = [run_id]
    if user_id is not None:
        sql += " AND user_id = ?"
        params.append(user_id)
    return db.execute(sql, params).fetchone()


def get_turn_rows(db, run_id: int):
    return db.execute(
        "SELECT * FROM challenge_turns WHERE run_id = ? ORDER BY turn_no, id",
        (run_id,),
    ).fetchall()


def start_challenge(db, user_id: int, key: str, adaptive: bool = False) -> int:
    """创建一局新的挑战记录，返回记录 ID；adaptive=True 时启用自适应对手 2.0。"""
    challenge = get_challenge(key)
    if challenge is None:
        raise ChallengeError("情景不存在或已下线")
    state = default_state(challenge)
    if adaptive:
        state["adaptive"] = adaptive_ai.init_adaptive_state(
            total_turns=len(challenge["turns"])
        )
    cur = db.execute(
        "INSERT INTO challenge_runs (user_id, challenge_key, state_json) VALUES (?, ?, ?)",
        (user_id, key, dump_state(state)),
    )
    db.commit()
    return cur.lastrowid


def apply_effects(state: dict, effects: dict) -> None:
    """把四维影响叠加到状态上，并限制在 0-100。"""
    for key in STATE_KEYS:
        if key in effects:
            state[key] = max(0, min(100, int(state.get(key, 0)) + int(effects[key])))


def compute_score(state: dict) -> int:
    """按四个维度综合计算百分制得分。"""
    raw = (
        0.4 * state["vigilance"]
        + 0.2 * (100 - state["trust"])
        + 0.2 * (100 - state["exposure"])
        + 0.2 * (100 - state["money"])
    )
    return max(0, min(100, int(round(raw))))


def grade_challenge(score: int) -> tuple[str, str]:
    """返回挑战等级名称与说明。"""
    for threshold, name, desc in LEVELS:
        if score >= threshold:
            return name, desc
    return LEVELS[-1][1], LEVELS[-1][2]


def state_rows(state: dict) -> list[dict]:
    """把状态转成页面展示用的列表。"""
    return [
        {**meta, "value": int(state.get(meta["key"], 0))}
        for meta in STATE_META
    ]


def decorate_turns(rows) -> list[dict]:
    """解析数据库中的回合记录，补充效果标签供模板展示。"""
    items: list[dict] = []
    for row in rows:
        item = dict(row)
        try:
            effects = json.loads(item.get("effects_json") or "{}")
        except (TypeError, ValueError):
            effects = {}
        try:
            evaluation = json.loads(item.get("evaluation_json") or "{}")
        except (TypeError, ValueError):
            evaluation = {}
        effect_items = []
        for key in STATE_KEYS:
            delta = int(effects.get(key, 0))
            if not delta:
                continue
            good = delta >= 0 if key == "vigilance" else delta <= 0
            effect_items.append(
                {
                    "key": key,
                    "label": EFFECT_LABELS[key],
                    "delta": delta,
                    "good": good,
                }
            )
        item["effects"] = effects
        item["evaluation"] = evaluation
        item["effect_items"] = effect_items
        items.append(item)
    return items


def _advance(
    db,
    run,
    challenge: dict,
    turn: dict,
    state: dict,
    *,
    ai_message: str,
    user_reply: str,
    reply_kind: str,
    choice_id: str | None,
    effects: dict,
    followup: str,
    evaluation: dict,
) -> dict:
    """写入本回合记录、更新状态，并在最后一轮结算成绩。"""
    apply_effects(state, effects)
    stage = int(run["stage"])
    turn_no = stage + 1
    next_stage = stage + 1
    total = len(challenge["turns"])
    finished = next_stage >= total
    score = compute_score(state) if finished else 0
    level = grade_challenge(score)[0] if finished else None

    with db:
        db.execute(
            "INSERT INTO challenge_turns (run_id, turn_no, ai_message, user_reply, reply_kind, "
            "choice_id, ai_followup, effects_json, evaluation_json) "
            "VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)",
            (
                run["id"],
                turn_no,
                ai_message,
                user_reply,
                reply_kind,
                choice_id,
                followup,
                json.dumps(effects, ensure_ascii=False),
                json.dumps(evaluation, ensure_ascii=False),
            ),
        )
        if finished:
            db.execute(
                "UPDATE challenge_runs SET stage = ?, status = 'finished', state_json = ?, "
                "score = ?, level = ?, finished_at = datetime('now', 'localtime') WHERE id = ?",
                (next_stage, dump_state(state), score, level, run["id"]),
            )
        else:
            db.execute(
                "UPDATE challenge_runs SET stage = ?, state_json = ? WHERE id = ?",
                (next_stage, dump_state(state), run["id"]),
            )
    return {
        "finished": finished,
        "score": score if finished else None,
        "level": level,
        "effects": effects,
        "state": state,
    }


def _active_context(db, run_id: int, user_id: int):
    run = get_run(db, run_id, user_id)
    if run is None:
        raise ChallengeError("挑战记录不存在")
    if run["status"] != "ongoing":
        raise ChallengeError("本局挑战已结束，不能重复提交")
    challenge = get_challenge(run["challenge_key"])
    if challenge is None:
        raise ChallengeError("挑战剧本不存在")
    turn = current_turn(challenge, run)
    if turn is None:
        raise ChallengeError("挑战进度异常，请重新开始")
    state = load_state(run)
    ai_message, adaptive_panel = resolve_ai_message(
        challenge, turn, state, int(run["stage"])
    )
    return run, challenge, turn, state, ai_message, adaptive_panel


def choose_option(db, run_id: int, user_id: int, choice_id: str) -> dict:
    """提交一个预设选项，推进到下一轮。"""
    run, challenge, turn, state, ai_message, adaptive_panel = _active_context(
        db, run_id, user_id
    )
    choice = next((item for item in turn["choices"] if item["id"] == choice_id), None)
    if choice is None:
        raise ChallengeError("选项无效，请重新选择")
    for flag in choice.get("flags", []):
        if flag not in state["flags"]:
            state["flags"].append(flag)
    effects = {key: int(choice.get("effects", {}).get(key, 0)) for key in STATE_KEYS}
    evaluation = {
        "kind": "choice",
        "insight": choice.get("insight", ""),
        "choice_text": choice.get("text", ""),
    }
    if adaptive_panel is not None:
        adaptive_ai.observe_outcome(
            state, int(run["stage"]), adaptive_panel["tactic"], effects, "choice", evaluation
        )
    return _advance(
        db,
        run,
        challenge,
        turn,
        state,
        ai_message=ai_message,
        user_reply=choice["text"],
        reply_kind="choice",
        choice_id=choice["id"],
        effects=effects,
        followup=choice.get("reaction", ""),
        evaluation=evaluation,
    )


def submit_text(db, run_id: int, user_id: int, text: str) -> dict:
    """提交一句自由回答，由本地 AI 语义模型评分并推进剧情。"""
    run, challenge, turn, state, ai_message, adaptive_panel = _active_context(
        db, run_id, user_id
    )
    raw = (text or "").strip()
    if not raw:
        raise ChallengeError("请先输入你的回复")
    if len(raw) > 200:
        raise ChallengeError("回复最多 200 字，请精简一下")
    if len(raw) == 1 and raw in "?？":
        raise ChallengeError("只输入问号很难判断态度，试着写出你的真实想法")

    analysis = analyze_reply(raw)
    reactions = challenge.get("text_reactions", {})
    followup = (
        reactions.get(analysis["reaction_key"])
        or reactions.get("neutral")
        or "对方停顿了一下，继续顺着你的话往下说。"
    )
    evaluation = {
        "kind": "text",
        "ai_score": analysis["score"],
        "tags": analysis["tags"],
        "comment": analysis["comment"],
        "insight": turn.get("text_tip") or analysis["insight"],
        "reaction_key": analysis.get("reaction_key", ""),
        "category": analysis.get("category", ""),
    }
    if adaptive_panel is not None:
        adaptive_ai.observe_outcome(
            state, int(run["stage"]), adaptive_panel["tactic"], analysis["effects"], "text", evaluation
        )
    return _advance(
        db,
        run,
        challenge,
        turn,
        state,
        ai_message=ai_message,
        user_reply=raw,
        reply_kind="text",
        choice_id=None,
        effects=analysis["effects"],
        followup=followup,
        evaluation=evaluation,
    )


def list_challenges_with_progress(db, user_id: int) -> list[dict]:
    """返回所有挑战定义，并附带当前用户的最好成绩与进行中的记录。"""
    rows = db.execute(
        "SELECT id, challenge_key, status, score, level FROM challenge_runs WHERE user_id = ?",
        (user_id,),
    ).fetchall()
    agg: dict[str, dict] = {}
    for row in rows:
        item = agg.setdefault(
            row["challenge_key"],
            {"attempts": 0, "best_score": None, "best_level": None, "ongoing_run_id": None},
        )
        if row["status"] == "finished":
            item["attempts"] += 1
            if item["best_score"] is None or row["score"] > item["best_score"]:
                item["best_score"] = row["score"]
                item["best_level"] = row["level"]
        elif item["ongoing_run_id"] is None:
            item["ongoing_run_id"] = row["id"]

    items: list[dict] = []
    for challenge in CHALLENGES:
        record = agg.get(challenge["key"], {})
        items.append(
            {
                "key": challenge["key"],
                "title": challenge["title"],
                "fraud_type": challenge["fraud_type"],
                "difficulty": challenge["difficulty"],
                "contact": challenge["contact"],
                "avatar": challenge["avatar"],
                "tagline": challenge["tagline"],
                "description": challenge["description"],
                "turn_count": len(challenge["turns"]),
                "attempts": record.get("attempts", 0),
                "best_score": record.get("best_score"),
                "best_level": record.get("best_level"),
                "ongoing_run_id": record.get("ongoing_run_id"),
            }
        )
    return items


def build_challenge_result(db, run_id: int, user_id: int) -> dict:
    """汇总一局已结束挑战的得分、四维表现与逐轮复盘。"""
    run = get_run(db, run_id, user_id)
    if run is None:
        raise ChallengeError("挑战记录不存在")
    if run["status"] != "finished":
        raise ChallengeError("本局挑战尚未结束")
    challenge = get_challenge(run["challenge_key"])
    if challenge is None:
        raise ChallengeError("挑战剧本不存在")

    state = load_state(run)
    turns = decorate_turns(get_turn_rows(db, run_id))
    score = int(run["score"])
    level_name, level_desc = grade_challenge(score)
    dims = [
        {
            "key": "vigilance",
            "label": "警惕度",
            "value": state["vigilance"],
            "tone": "mint",
            "note": "是否主动核实、敢于拒绝",
        },
        {
            "key": "trust",
            "label": "信任防线",
            "value": 100 - state["trust"],
            "tone": "pink",
            "note": "是否轻易相信对方的身份和故事",
        },
        {
            "key": "exposure",
            "label": "信息保护",
            "value": 100 - state["exposure"],
            "tone": "lavender",
            "note": "手机号、验证码、证件等信息的保护",
        },
        {
            "key": "money",
            "label": "资金安全",
            "value": 100 - state["money"],
            "tone": "yellow",
            "note": "是否在未核实前转账或追加资金",
        },
    ]
    weakest = min(dims, key=lambda item: item["value"])
    suggestion = (
        f"本局最需要补强的是「{weakest['label']}」。{ADVICE[weakest['key']]} "
        f"对方在本局使用了{'、'.join(challenge.get('tactics', []))}等套路，"
        "建议结合逐轮复盘再挑战一次。"
    )
    summary = {
        "score": score,
        "level": level_name,
        "level_desc": level_desc,
        "dims": dims,
        "suggestion": suggestion,
        "turns_count": len(turns),
    }
    return {
        "run": run,
        "challenge": challenge,
        "turns": turns,
        "state": state,
        "summary": summary,
        "adaptive": adaptive_ai.build_review(state) if state.get("adaptive") else None,
    }
