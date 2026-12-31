"""自适应诈骗对手 2.0：贝叶斯信念追踪 + UCB 策略选择 + 可解释复盘。

对手为 6 种操控策略分别维护 Beta(α, β) 后验分布：
- α 表示“该策略对你奏效”的累计证据，β 表示“被你识破”的累计证据；
- 每轮用 UCB（置信上界）在“利用最易感策略”和“探索未尝试策略”之间平衡；
- 根据你的选择/自由回答带来的四维状态变化更新后验，因此同一局对手会随你的反应改话术。
"""
from __future__ import annotations

import math
import random

STATE_KEYS = ("trust", "vigilance", "exposure", "money")

TACTICS = {
    "urgency": {
        "label": "紧迫施压",
        "hint": "用最后期限、名额和倒计时压缩你的思考时间",
        "lines": [
            "时间真的不多了，这个名额/优惠马上就没了，你先按我说的做，别耽误了。",
            "最后十分钟，过了这个点我也帮不了你，赶紧确认一下吧。",
        ],
    },
    "greed": {
        "label": "利诱诱导",
        "hint": "用收益、退款和“最后一步”继续放大诱惑",
        "lines": [
            "这一步做完就能拿到更多，前面都走到这了，别半途而废。",
            "相信我，按这个流程操作，收益/退款马上就能到账。",
        ],
    },
    "authority": {
        "label": "权威伪装",
        "hint": "搬出官方、内部渠道或系统流程来降低你的戒心",
        "lines": [
            "我这边是官方渠道/内部人员，流程都是正规的，你按我说的操作不会错。",
            "系统后台就是这么显示的，我是按流程帮你处理，你放心。",
        ],
    },
    "rapport": {
        "label": "情感拉近",
        "hint": "用共情、过来人身份拉近关系，让你不好意思拒绝",
        "lines": [
            "我也是学生/过来人，真心想帮你，不会害你的，你就信我一次。",
            "我看你也是实在人，我才愿意把这个机会留给你。",
        ],
    },
    "sunk_cost": {
        "label": "沉没成本",
        "hint": "提醒你已经投入很多，诱导你继续追加",
        "lines": [
            "你前面已经操作到这一步了，现在放弃前面就全白费了，再补最后一步就好。",
            "都已经走到这里了，再差一点点，把最后一步补上就能全部拿回来。",
        ],
    },
    "isolation": {
        "label": "隔离控制",
        "hint": "让你保密、不要告诉老师同学，切断外部求助渠道",
        "lines": [
            "这件事先别告诉别人，也别问老师，他们不懂，反而会把事情弄复杂。",
            "这是内部流程，先保密，处理完再说。",
        ],
    },
}
TACTIC_ORDER = tuple(TACTICS.keys())
OUTCOME_LABELS = {"success": "对方得逞", "neutral": "效果一般", "failure": "被你识破"}


def init_adaptive_state(seed: int | None = None, total_turns: int = 6) -> dict:
    """初始化自适应对手状态（信念先验均为 Beta(1, 1)）。"""
    if seed is None:
        seed = random.SystemRandom().randrange(100000, 999999)
    return {
        "seed": int(seed),
        "total_turns": int(total_turns),
        "belief": {
            key: {"alpha": 1.0, "beta": 1.0, "used": 0, "success": 0, "failure": 0}
            for key in TACTIC_ORDER
        },
        "history": [],
    }


def ensure_adaptive_state(state: dict, total_turns: int | None = None) -> dict:
    adaptive = state.get("adaptive")
    if not isinstance(adaptive, dict) or not isinstance(adaptive.get("belief"), dict):
        adaptive = init_adaptive_state(total_turns=total_turns or 6)
        state["adaptive"] = adaptive
    for key in TACTIC_ORDER:
        entry = adaptive["belief"].setdefault(key, {})
        entry.setdefault("alpha", 1.0)
        entry.setdefault("beta", 1.0)
        entry.setdefault("used", 0)
        entry.setdefault("success", 0)
        entry.setdefault("failure", 0)
    adaptive.setdefault("history", [])
    adaptive.setdefault("seed", 123456)
    if total_turns:
        adaptive["total_turns"] = int(total_turns)
    adaptive.setdefault("total_turns", 6)
    return adaptive


def _expected(entry: dict) -> float:
    alpha = float(entry.get("alpha", 1.0))
    beta = float(entry.get("beta", 1.0))
    return alpha / (alpha + beta)


def _stage_bonus(key: str, state: dict, stage: int, total_turns: int) -> tuple[float, list[str]]:
    bonus = 0.0
    reasons: list[str] = []
    if stage >= total_turns - 2 and key in ("urgency", "sunk_cost"):
        bonus += 0.08
        reasons.append("收尾阶段加压")
    if state.get("trust", 0) >= 55 and key in ("greed", "urgency"):
        bonus += 0.06
        reasons.append("信任度较高适合收割")
    if state.get("money", 0) >= 15 and key in ("sunk_cost", "isolation"):
        bonus += 0.08
        reasons.append("已有资金投入适合沉没成本")
    if state.get("vigilance", 0) >= 60 and key in ("rapport", "authority"):
        bonus += 0.07
        reasons.append("对方警惕较高需软化话术")
    if state.get("exposure", 0) >= 20 and key == "isolation":
        bonus += 0.06
        reasons.append("已获取部分信息需隔离")
    return bonus, reasons


def select_tactic(state: dict, stage: int, total_turns: int | None = None) -> dict:
    """UCB 策略选择：利用后验易感度 + 探索加成 + 局势加权。"""
    adaptive = ensure_adaptive_state(state, total_turns)
    total_turns = int(adaptive.get("total_turns", 6))
    belief = adaptive["belief"]
    total_used = sum(int(entry.get("used", 0)) for entry in belief.values())
    seed = int(adaptive.get("seed", 0))
    rows = []
    for index, key in enumerate(TACTIC_ORDER):
        entry = belief[key]
        expected = _expected(entry)
        exploration = 0.32 * math.sqrt(math.log(total_used + 2) / (int(entry.get("used", 0)) + 1))
        bonus, reasons = _stage_bonus(key, state, stage, total_turns)
        jitter_rng = random.Random(seed * 131 + stage * 977 + index)
        jitter = jitter_rng.random() * 0.02
        utility = expected + exploration + bonus + jitter
        rows.append(
            {
                "key": key,
                "label": TACTICS[key]["label"],
                "hint": TACTICS[key]["hint"],
                "expected": round(expected, 3),
                "percent": int(round(expected * 100)),
                "used": int(entry.get("used", 0)),
                "utility": round(utility, 3),
                "exploration": round(exploration, 3),
                "bonus": round(bonus, 3),
                "reasons": reasons,
            }
        )
    rows.sort(key=lambda row: (-row["utility"], row["key"]))
    current = rows[0]
    parts = [f"后验易感度 {current['percent']}%"]
    if current["exploration"] >= 0.06:
        parts.append(f"探索加成 +{current['exploration']:.2f}")
    if current["reasons"]:
        parts.append("、".join(current["reasons"]))
    return {
        "current": current,
        "rows": rows,
        "explanation": "，".join(parts),
        "seed": seed,
        "tactic": current["key"],
        "tactic_label": current["label"],
    }


def _pick_line(key: str, seed: int, stage: int) -> str:
    lines = TACTICS[key]["lines"]
    index = (seed + stage * 7 + len(key)) % len(lines)
    return lines[index]


def compose_message(
    base_message: str,
    state: dict,
    stage: int,
    total_turns: int | None = None,
) -> dict:
    """在剧本原话术基础上，按 UCB 选择追加本轮策略话术。"""
    selection = select_tactic(state, stage, total_turns)
    key = selection["tactic"]
    line = _pick_line(key, selection["seed"], stage)
    base = (base_message or "").strip()
    message = f"{base}\n{line}" if base and line not in base else (base or line)
    selection["line"] = line
    selection["message"] = message
    return selection


def observe_outcome(
    state: dict,
    stage: int,
    tactic_key: str,
    effects: dict,
    reply_kind: str = "choice",
    evaluation: dict | None = None,
) -> dict | None:
    """根据本轮四维效果更新对应策略的 Beta 后验并记录策略轨迹。"""
    if not state.get("adaptive"):
        return None
    adaptive = ensure_adaptive_state(state)
    if tactic_key not in TACTICS:
        return None
    entry = adaptive["belief"][tactic_key]
    before = _expected(entry)
    trust_d = int(effects.get("trust", 0))
    vigilance_d = int(effects.get("vigilance", 0))
    exposure_d = int(effects.get("exposure", 0))
    money_d = int(effects.get("money", 0))
    signal = 0.6 * trust_d - 1.0 * vigilance_d + 0.5 * exposure_d + 0.9 * money_d

    category = ""
    tags_text = ""
    if isinstance(evaluation, dict):
        category = str(evaluation.get("reaction_key") or evaluation.get("category") or "")
        tags = evaluation.get("tags") or []
        tags_text = " ".join(str(tag) for tag in tags)
    if category in ("refuse", "counter") or any(
        word in tags_text for word in ("拒绝", "识破", "核实", "反套路", "反问", "警惕", "不转账", "不提供")
    ):
        signal -= 1.5
    if category in ("accept", "leak") or any(
        word in tags_text for word in ("接受", "相信", "转账", "泄露", "提供验证码")
    ):
        signal += 1.0

    if signal >= 2.0:
        outcome = "success"
        entry["alpha"] = float(entry.get("alpha", 1.0)) + 1.0
        entry["success"] = int(entry.get("success", 0)) + 1
    elif signal <= -1.5:
        outcome = "failure"
        entry["beta"] = float(entry.get("beta", 1.0)) + 1.0
        entry["failure"] = int(entry.get("failure", 0)) + 1
    else:
        outcome = "neutral"
        entry["alpha"] = float(entry.get("alpha", 1.0)) + 0.2
        entry["beta"] = float(entry.get("beta", 1.0)) + 0.2
    entry["used"] = int(entry.get("used", 0)) + 1
    after = _expected(entry)

    record = {
        "turn": int(stage) + 1,
        "tactic": tactic_key,
        "tactic_label": TACTICS[tactic_key]["label"],
        "outcome": outcome,
        "outcome_label": OUTCOME_LABELS[outcome],
        "signal": round(signal, 2),
        "expected_before": round(before, 3),
        "expected_after": round(after, 3),
        "reply_kind": reply_kind,
        "effects": {key: int(effects.get(key, 0)) for key in STATE_KEYS},
    }
    adaptive["history"].append(record)
    return record


def build_review(state: dict) -> dict | None:
    """生成自适应对手复盘：最终信念分布、策略轨迹与反事实分析。"""
    adaptive = state.get("adaptive")
    if not isinstance(adaptive, dict):
        return None
    adaptive = ensure_adaptive_state(state)
    belief = adaptive["belief"]
    rows = []
    for key in TACTIC_ORDER:
        entry = belief[key]
        expected = _expected(entry)
        rows.append(
            {
                "key": key,
                "label": TACTICS[key]["label"],
                "hint": TACTICS[key]["hint"],
                "expected": round(expected, 3),
                "percent": int(round(expected * 100)),
                "used": int(entry.get("used", 0)),
                "success": int(entry.get("success", 0)),
                "failure": int(entry.get("failure", 0)),
            }
        )
    rows.sort(key=lambda row: (-row["expected"], row["key"]))
    history = []
    for item in adaptive.get("history", []):
        record = dict(item)
        record["outcome_label"] = OUTCOME_LABELS.get(record.get("outcome"), "效果一般")
        record["tactic_label"] = TACTICS.get(record.get("tactic"), {}).get("label", record.get("tactic", ""))
        history.append(record)

    top = rows[0]
    low = rows[-1]
    used_keys = {item.get("tactic") for item in history}
    tactic_names = "、".join(TACTICS[key]["label"] for key in TACTIC_ORDER if key in used_keys) or "—"
    analysis: list[str] = []
    counterfactual = ""
    if history:
        analysis.append(f"对手本局根据你的反应动态选择了 {len(used_keys)} 种策略：{tactic_names}。")
        top_turns = [str(item["turn"]) for item in history if item.get("tactic") == top["key"]]
        turn_text = f"第 {'、'.join(top_turns)} 轮" if top_turns else "多轮"
        analysis.append(
            f"贝叶斯信念追踪显示，你在「{top['label']}」上的后验易感度最高（{top['percent']}%），"
            f"对手在{turn_text}加码使用；你在「{low['label']}」上的防御相对最好（{low['percent']}%）。"
        )
        failures = [item for item in history if item.get("outcome") == "failure"]
        if failures:
            first = failures[0]
            counterfactual = (
                f"反事实复盘：第 {first['turn']} 轮你的回应让「{first['tactic_label']}」被判定为被你识破，"
                f"对手后验从 {int(round(first.get('expected_before', 0.5) * 100))}% 降至 "
                f"{int(round(first.get('expected_after', 0.5) * 100))}%；如果后续继续保持核实与拒绝，"
                "对手的施压收益会明显下降。"
            )
        else:
            counterfactual = (
                f"反事实复盘：本局对手策略多次奏效。如果你在对方使用「{top['label']}」时立刻停止对话，"
                "并向老师或 96110 核实，对手这一策略的收益会明显下降，后续也更可能转向其他话术。"
            )
        analysis.append(counterfactual)
    else:
        counterfactual = "本局还没有记录到自适应策略轨迹。"
        analysis.append(counterfactual)

    return {
        "belief_rows": rows,
        "history": history,
        "analysis": analysis,
        "counterfactual": counterfactual,
        "top_tactic": top,
        "low_tactic": low,
        "tactics_used": len(used_keys),
        "turns": len(history),
        "seed": adaptive.get("seed"),
    }
