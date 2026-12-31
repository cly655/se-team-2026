"""AI 反诈话术检测：本地 TF-IDF + 朴素贝叶斯分类、话术高亮、心理操控识别与相似案例检索。"""
from __future__ import annotations

import html
import json
import math
import os
import re
from functools import lru_cache

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
MODEL_PATH = os.environ.get(
    "SCAM_MODEL_PATH", os.path.join(ROOT, "models", "scam_model.json")
)
NORMAL_CLASS = "正常消息"

TACTIC_RULES = {
    "索要敏感信息": {
        "weight": 20,
        "words": ["验证码", "密码", "银行卡号", "身份证", "屏幕共享", "共享屏幕", "备用金", "学生证", "收款码", "人脸识别", "网贷", "微粒贷"],
    },
    "诱导转账": {
        "weight": 18,
        "words": ["垫付", "转账", "汇款", "打款", "扫码", "充值", "付款", "先付", "定金", "转给我", "转过去"],
    },
    "沉没成本": {
        "weight": 13,
        "words": ["卡单", "解冻", "激活", "保证金", "追加", "补单", "再转", "手续费", "税费", "押金", "包装费", "流水", "验证金"],
    },
    "隔离控制": {
        "weight": 12,
        "words": ["保密", "别告诉", "不要告诉", "不能告诉", "不得告诉", "不准告诉", "别声张", "不要声张", "单独联系", "私下交易"],
    },
    "紧急求助": {
        "weight": 10,
        "words": ["借我", "借钱", "不方便接电话", "手机坏了", "换号", "急用", "手术押金", "帮我转", "应个急"],
    },
    "权威伪装": {
        "weight": 9,
        "words": ["客服", "警察", "公安", "检察院", "法院", "银保监", "老师", "教务处", "银行", "官方理赔", "辅导员", "安全账户", "清算账户", "涉案", "洗钱", "逮捕", "传票", "通缉"],
    },
    "利诱诱导": {
        "weight": 10,
        "words": ["返利", "佣金", "日赚", "高薪", "免费", "低价", "半价", "中奖", "稳赚不赔", "内部渠道", "内部价", "红包", "福利", "回馈"],
    },
    "紧迫施压": {
        "weight": 9,
        "words": ["今天", "今晚", "最后", "马上", "立刻", "限时", "名额有限", "过时", "来不及", "24小时", "十分钟", "赶紧", "立即"],
    },
}

TYPE_ADVICE = {
    "刷单返利": "不要垫付任何资金，刷单本身违法；保存聊天截图并退出群聊，可向平台和 96110 举报。",
    "冒充客服": "挂断电话，通过购物平台官方 APP 或官方客服核实；不下载陌生 APP、不共享屏幕、不给验证码。",
    "冒充公检法": "公检法不会电话办案，也没有“安全账户”；立即挂断并拨打 110 核实。",
    "虚假贷款": "正规贷款不会在放款前收取包装费、解冻金；不要借款转账，有资金需求请走银行或持牌机构。",
    "虚假交易/购物": "坚持当面验货或走正规平台担保交易，不私下转定金，不向陌生人充值“激活保证金”。",
    "情感投资": "先谈感情再谈投资是“杀猪盘”的典型套路；不点击陌生投资平台，不追加任何资金。",
    "冒充熟人": "涉及借钱一定要通过旧号码、电话或当面核实本人；不要为他人网贷或提供验证码。",
    "虚假中奖": "正规抽奖不会让中奖者先付邮费、税费或保证金；不要提供个人信息，停止转账并举报。",
    "虚假兼职": "正规兼职不会先收培训费、押金，也不会要求垫付资金；不要轻信“先学后付”“日入过百”。",
    "资助诈骗": "奖助学金不会私下收费或索要验证码；请通过辅导员、学校官网或资助中心核实。",
    NORMAL_CLASS: "暂未发现明显诈骗话术，但涉及转账、验证码、个人信息时仍要保持警惕。",
}


def normalize(text: str) -> str:
    text = (text or "").lower()
    text = re.sub(r"\d+", "0", text)
    return re.sub(r"\s+", "", text)


def ngrams(text: str):
    text = normalize(text)
    result = []
    for n in (1, 2, 3):
        for i in range(len(text) - n + 1):
            result.append(text[i : i + n])
    return result


@lru_cache(maxsize=1)
def load_model() -> dict:
    with open(MODEL_PATH, "r", encoding="utf-8") as fh:
        return json.load(fh)


def _vectorize(text: str, model: dict) -> list[float]:
    vocab = model["vocab"]
    idf = model["idf"]
    counts: dict[int, int] = {}
    for gram in ngrams(text):
        idx = vocab.get(gram)
        if idx is not None:
            counts[idx] = counts.get(idx, 0) + 1
    vec = [0.0] * len(idf)
    norm_sq = 0.0
    for idx, count in counts.items():
        value = (1.0 + math.log(count)) * idf[idx]
        vec[idx] = value
        norm_sq += value * value
    if norm_sq > 0:
        norm = math.sqrt(norm_sq)
        vec = [v / norm for v in vec]
    return vec


def _softmax(logits: list[float]) -> list[float]:
    top = max(logits)
    exps = [math.exp(v - top) for v in logits]
    total = sum(exps) or 1.0
    return [v / total for v in exps]


def predict_probabilities(text: str) -> dict[str, float]:
    model = load_model()
    vec = _vectorize(text, model)
    weights = model["weights"]
    bias = model["bias"]
    logits = []
    for row, b in zip(weights, bias):
        total = b
        for idx, value in enumerate(vec):
            if value:
                total += row[idx] * value
        logits.append(total)
    probs = _softmax(logits)
    return {label: float(prob) for label, prob in zip(model["classes"], probs)}


def find_tactics(text: str):
    source = text or ""
    lower = source.lower()
    spans = []
    for category, rule in TACTIC_RULES.items():
        for word in rule["words"]:
            start = 0
            while True:
                idx = lower.find(word.lower(), start)
                if idx < 0:
                    break
                spans.append((idx, idx + len(word), word, category))
                start = idx + len(word)
    spans.sort(key=lambda item: (item[0], -(item[1] - item[0])))
    selected = []
    occupied = []
    for start, end, word, category in spans:
        if any(not (end <= left or start >= right) for left, right in occupied):
            continue
        selected.append((start, end, word, category))
        occupied.append((start, end))
    selected.sort(key=lambda item: item[0])
    grouped: dict[str, list[str]] = {}
    for _start, _end, word, category in selected:
        grouped.setdefault(category, [])
        if word not in grouped[category]:
            grouped[category].append(word)
    tactics = [
        {"category": category, "words": words, "weight": TACTIC_RULES[category]["weight"]}
        for category, words in grouped.items()
    ]
    tactics.sort(key=lambda item: -item["weight"])
    return tactics, selected


def build_highlight_html(text: str, spans) -> str:
    if not spans:
        return html.escape(text).replace("\n", "<br>")
    parts = []
    cursor = 0
    for start, end, _word, category in spans:
        if start > cursor:
            parts.append(html.escape(text[cursor:start]))
        safe = html.escape(text[start:end])
        parts.append(
            f'<mark class="scam-mark" data-category="{html.escape(category)}" title="{html.escape(category)}">{safe}</mark>'
        )
        cursor = end
    if cursor < len(text):
        parts.append(html.escape(text[cursor:]))
    return "".join(parts).replace("\n", "<br>")


def _cosine(a: list[float], b: list[float]) -> float:
    total = sum(x * y for x, y in zip(a, b))
    return total


def find_similar_cases(db, text: str, model: dict, limit: int = 3) -> list[dict]:
    query = _vectorize(text, model)
    if not any(query):
        return []
    candidates = []
    for row in db.execute(
        "SELECT id, title, fraud_type, description FROM scenarios ORDER BY id"
    ).fetchall():
        content = f"{row['title']} {row['fraud_type']} {row['description']}"
        score = _cosine(query, _vectorize(content, model))
        candidates.append(
            {
                "kind": "情景训练",
                "title": row["title"],
                "fraud_type": row["fraud_type"],
                "snippet": row["description"][:78] + ("…" if len(row["description"]) > 78 else ""),
                "score": round(score * 100, 1),
                "url": f"/scenarios/{row['id']}",
            }
        )
    for row in db.execute("SELECT id, title, category, content FROM knowledge ORDER BY id").fetchall():
        content = f"{row['title']} {row['category']} {row['content']}"
        score = _cosine(query, _vectorize(content, model))
        candidates.append(
            {
                "kind": "反诈知识",
                "title": row["title"],
                "fraud_type": row["category"],
                "snippet": row["content"][:78] + ("…" if len(row["content"]) > 78 else ""),
                "score": round(score * 100, 1),
                "url": "/knowledge",
            }
        )
    candidates.sort(key=lambda item: -item["score"])
    return [item for item in candidates if item["score"] > 0][:limit]


def detect_scam_text(db, text: str) -> dict:
    """对一段可疑文本进行综合检测。"""
    cleaned = (text or "").strip()
    if not cleaned:
        raise ValueError("请输入需要检测的短信或聊天内容")
    if len(cleaned) > 2000:
        raise ValueError("检测内容不能超过 2000 字")
    model = load_model()
    probs = predict_probabilities(cleaned)
    normal_prob = probs.get(NORMAL_CLASS, 0.0)
    scam_items = sorted(
        ((label, prob) for label, prob in probs.items() if label != NORMAL_CLASS),
        key=lambda item: -item[1],
    )
    top_type, top_prob = scam_items[0]
    scam_prob = max(0.0, 1.0 - normal_prob)
    if top_prob < 0.08:
        top_type = NORMAL_CLASS
    tactics, spans = find_tactics(cleaned)
    tactic_score = sum(item["weight"] for item in tactics)
    if not tactics and top_prob < 0.35:
        top_type = NORMAL_CLASS
        scam_prob = min(scam_prob, 0.15)
    risk_score = min(
        100,
        int(
            round(
                scam_prob * 100 * 0.55
                + min(55, tactic_score)
                + (8 if len(tactics) >= 3 else 0)
            )
        ),
    )
    if not tactics and normal_prob > 0.6:
        risk_score = min(risk_score, 12)
    if risk_score >= 65:
        level, tone = "高危", "high"
    elif risk_score >= 35:
        level, tone = "中危", "medium"
    elif risk_score >= 15:
        level, tone = "低危", "low"
    else:
        level, tone = "安全", "safe"

    if top_type == NORMAL_CLASS or scam_prob < 0.35:
        summary = "暂未识别到明显诈骗特征，如涉及转账或验证码请继续核实。"
        advice = [TYPE_ADVICE[NORMAL_CLASS], "遇到可疑情况可拨打全国反诈专线 96110 咨询。"]
    else:
        summary = f"疑似「{top_type}」类诈骗话术，模型置信度 {round(top_prob * 100)}%，请提高警惕。"
        advice = [
            TYPE_ADVICE.get(top_type, "不要转账、不要透露验证码和个人信息，通过官方渠道核实。"),
            "不要点击陌生链接或下载陌生 APP，不要开启屏幕共享。",
            "保存聊天记录和转账凭证，必要时拨打 110 报警或 96110 咨询。",
        ]
    if tactics:
        categories = "、".join(item["category"] for item in tactics[:3])
        advice.insert(0, f"检测到「{categories}」等操控手法，请立即停止与对方交易或提供信息。")

    type_probs = {
        label: round(prob * 100, 1) for label, prob in scam_items
    }
    return {
        "text": cleaned,
        "risk_score": risk_score,
        "level": level,
        "tone": tone,
        "summary": summary,
        "top_type": top_type,
        "top_confidence": round(top_prob * 100, 1),
        "scam_probability": round(scam_prob * 100, 1),
        "type_probs": type_probs,
        "top_types": [
            {"label": label, "prob": round(prob * 100, 1)}
            for label, prob in scam_items[:5]
        ],
        "tactics": tactics,
        "highlighted_html": build_highlight_html(cleaned, spans),
        "similar_cases": find_similar_cases(db, cleaned, model),
        "advice": advice,
        "model_metrics": model.get("metrics", {}),
    }
