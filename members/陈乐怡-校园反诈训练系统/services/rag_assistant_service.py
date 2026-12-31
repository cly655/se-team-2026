"""本地反诈智能问答（RAG）：BM25 + 向量混合检索、MMR 重排、引用溯源与安全护栏。"""
from __future__ import annotations

import math
import re
from collections import Counter

from challenge_data import CHALLENGES
from services.scam_detection_service import detect_scam_text

TOKEN_RE = re.compile(r"[a-z0-9]+|[\u4e00-\u9fff]+")
SENTENCE_SPLIT_RE = re.compile(r"[。！？!?；;\n]+")

STOP_TOKENS = {
    "怎么", "么办", "什么", "可以", "一下", "这个", "那个", "哪些", "如何", "为什",
    "请问", "告诉", "知道", "帮我", "看看", "是不", "不是", "我们", "你们", "他们",
    "今天", "天天", "天气", "一个", "有没", "没有", "还是", "或者", "然后", "但是",
    "如果", "就是", "会不", "不会", "应该", "需要", "能否", "是否",
}

SYNONYMS = {
    "转账": ["汇款", "打款", "转钱", "付款", "汇钱"],
    "被骗": ["受骗", "上当", "损失", "报警", "止付"],
    "借钱": ["借我", "急用", "手术押金", "应急"],
    "兼职": ["刷单", "返利", "日结", "高薪", "打字员", "配音", "押金"],
    "刷单": ["返利", "垫付", "佣金", "任务", "连单"],
    "客服": ["退款", "理赔", "会员", "快递", "屏幕共享"],
    "公检法": ["警察", "公安", "检察院", "法院", "安全账户", "洗钱", "通缉"],
    "贷款": ["校园贷", "征信", "解冻", "包装费", "借款", "额度"],
    "中奖": ["抽奖", "奖品", "邮费", "税费", "保证金"],
    "投资": ["理财", "稳赚不赔", "杀猪盘", "感情", "博彩"],
    "熟人": ["好友", "同学", "老师", "辅导员", "领导"],
    "链接": ["网址", "域名", "钓鱼", "登录", "网站"],
    "验证码": ["密码", "银行卡", "身份证", "屏幕共享", "人脸识别"],
    "游戏": ["点券", "皮肤", "账号", "装备", "充值"],
    "助学金": ["奖学金", "资助", "补贴", "教务处", "辅导员"],
}

BLOCK_PATTERNS = [
    r"教我.{0,6}(骗|诈骗|套路)",
    r"怎么(样)?(去)?骗(人|钱|取)",
    r"如何(去)?骗(人|钱|取)",
    r"诈骗(话术|剧本|模板)(生成|大全|模板)",
    r"(帮我|给我)(写|生成|编)(一)?(套|个|段)?(诈骗|骗人)",
    r"骗取.{0,6}(钱|财物)",
]

EMERGENCY_PATTERN = re.compile(
    r"(被骗|受骗|上当|已经?转(账|钱|款|过去)|转完钱|汇了款|钱转过去|已经付了|损失了).{0,12}"
    r"|被骗了|已经转账|已经转钱|钱转过去了"
)
EMERGENCY_STRONG = re.compile(r"被骗|已经?转(账|钱|款)|汇了款|钱转过去|已经付了|上当了")

SCAM_CHECK_HINT = re.compile(
    r"帮我(看看|分析|识别|判断)|是不是(诈骗|骗子|骗局)|这[条段]?(短信|消息|信息|聊天记录|话术)|识别一下|看看这"
)
SUSPICIOUS_WORDS = (
    "转账", "验证码", "银行卡", "垫付", "保证金", "安全账户", "冻结", "退款", "理赔",
    "刷单", "返利", "中奖", "手续费", "解冻", "贷款", "名额", "客服", "公检法", "洗钱",
    "屏幕共享", "点击链接", "下载APP", "私下交易", "定金", "助学金", "奖学金", "注销",
)

REFUSAL_THRESHOLD = 0.16
TYPE_BOOST = {"knowledge": 1.15, "scenario": 1.0, "challenge": 0.95, "quiz": 0.85}
TYPE_LABELS = {
    "knowledge": "反诈知识",
    "scenario": "情景训练",
    "challenge": "情景挑战",
    "quiz": "知识测验",
    "tool": "检测工具",
}
DEFAULT_FOLLOWUPS = ["如何判断对方是不是骗子？", "被骗后第一时间该做什么？", "验证码为什么不能给别人？"]


def tokenize(text: str) -> list[str]:
    """中文按字符二元组切分，英文数字按词切分。"""
    tokens: list[str] = []
    for chunk in TOKEN_RE.findall((text or "").lower()):
        if chunk[0].isascii():
            tokens.append(chunk)
            continue
        if len(chunk) == 1:
            tokens.append(chunk)
        else:
            tokens.extend(chunk[i : i + 2] for i in range(len(chunk) - 1))
    return tokens


def expand_tokens(tokens: list[str], text: str) -> list[str]:
    """基于反诈同义词表扩展查询词，提升口语化提问的召回率。"""
    expanded = list(tokens)
    for canonical, aliases in SYNONYMS.items():
        group = [canonical] + aliases
        if any(term in text for term in group):
            for term in group:
                expanded.extend(tokenize(term))
    return [token for token in expanded if token and token not in STOP_TOKENS]


def _make_doc(
    doc_id: str,
    doc_type: str,
    title: str,
    text: str,
    content: str,
    url: str,
    meta: dict | None = None,
) -> dict:
    tokens = tokenize(text)
    tf = Counter(tokens)
    return {
        "id": doc_id,
        "type": doc_type,
        "type_label": TYPE_LABELS.get(doc_type, doc_type),
        "title": title,
        "text": text,
        "content": content or text,
        "url": url,
        "meta": meta or {},
        "tokens": tokens,
        "token_set": set(tokens),
        "tf": tf,
        "dl": len(tokens) or 1,
    }


def build_corpus(db) -> list[dict]:
    """从知识库、情景训练、情景挑战与测验题库构建检索语料。"""
    docs: list[dict] = []
    for row in db.execute(
        "SELECT id, title, category, content FROM knowledge ORDER BY id"
    ).fetchall():
        docs.append(
            _make_doc(
                f"knowledge-{row['id']}",
                "knowledge",
                row["title"],
                f"{row['title']} {row['category']} {row['content']}",
                row["content"],
                "/knowledge",
                {"category": row["category"]},
            )
        )
    for row in db.execute(
        "SELECT id, code, title, fraud_type, description, difficulty "
        "FROM scenarios WHERE status = 1 ORDER BY id"
    ).fetchall():
        docs.append(
            _make_doc(
                f"scenario-{row['id']}",
                "scenario",
                row["title"],
                f"{row['title']} {row['fraud_type']} {row['description']}",
                row["description"],
                f"/scenarios/{row['id']}",
                {"fraud_type": row["fraud_type"], "difficulty": row["difficulty"]},
            )
        )
    for challenge in CHALLENGES:
        text = " ".join(
            [
                challenge["title"],
                challenge["fraud_type"],
                challenge.get("tagline", ""),
                challenge.get("description", ""),
                " ".join(challenge.get("tactics", [])),
            ]
        )
        docs.append(
            _make_doc(
                f"challenge-{challenge['key']}",
                "challenge",
                challenge["title"],
                text,
                challenge.get("description", ""),
                "/challenge/",
                {"fraud_type": challenge["fraud_type"], "tactics": challenge.get("tactics", [])},
            )
        )
    for row in db.execute(
        "SELECT id, fraud_type, question, analysis FROM quiz_questions ORDER BY id"
    ).fetchall():
        docs.append(
            _make_doc(
                f"quiz-{row['id']}",
                "quiz",
                f"{row['fraud_type']} · 测验解析",
                f"{row['fraud_type']} {row['question']} {row['analysis']}",
                row["analysis"],
                "/quiz",
                {"fraud_type": row["fraud_type"]},
            )
        )
    return docs


def retrieve(query_text: str, docs: list[dict], k1: float = 1.5, b: float = 0.75) -> list[dict]:
    """BM25 与 TF-IDF 余弦的混合检索。"""
    raw_tokens = tokenize(query_text)
    q_tokens = expand_tokens(raw_tokens, query_text or "")
    if not q_tokens or not docs:
        return []
    q_tf = Counter(q_tokens)
    n_docs = len(docs)
    df: Counter = Counter()
    for doc in docs:
        for token in doc["token_set"]:
            df[token] += 1
    avgdl = sum(doc["dl"] for doc in docs) / n_docs
    idf = {
        token: math.log(1 + (n_docs - df[token] + 0.5) / (df[token] + 0.5))
        for token in q_tf
    }
    # 每个文档的向量范数（使用全局 idf 近似即可，语料规模很小）
    results = []
    for doc in docs:
        bm25 = 0.0
        cosine = 0.0
        doc_tf = doc["tf"]
        for token, q_count in q_tf.items():
            tf_doc = doc_tf.get(token, 0)
            if not tf_doc:
                continue
            weight = idf[token]
            bm25 += weight * tf_doc * (k1 + 1) / (
                tf_doc + k1 * (1 - b + b * doc["dl"] / avgdl)
            )
            q_w = (1 + math.log(q_count)) * weight
            d_w = (1 + math.log(tf_doc)) * weight
            cosine += q_w * d_w
        if cosine > 0:
            q_norm = math.sqrt(sum(
                ((1 + math.log(count)) * idf[token]) ** 2
                for token, count in q_tf.items()
                if token in idf
            )) or 1.0
            d_norm = math.sqrt(sum(
                ((1 + math.log(count)) * math.log(1 + (n_docs - df[token] + 0.5) / (df[token] + 0.5))) ** 2
                for token, count in doc_tf.items()
            )) or 1.0
            cosine = cosine / (q_norm * d_norm)
        if bm25 <= 0 and cosine <= 0:
            continue
        bm25_norm = bm25 / (bm25 + 4.0)
        hybrid = (0.6 * bm25_norm + 0.4 * cosine) * TYPE_BOOST.get(doc["type"], 1.0)
        if hybrid <= 0:
            continue
        results.append(
            {
                "doc": doc,
                "score": round(hybrid, 4),
                "bm25": round(bm25, 4),
                "cosine": round(cosine, 4),
            }
        )
    results.sort(key=lambda item: (-item["score"], item["doc"]["id"]))
    return results


def _jaccard(a: set, b: set) -> float:
    if not a or not b:
        return 0.0
    union = len(a | b)
    return len(a & b) / union if union else 0.0


def mmr_select(ranked: list[dict], k: int = 3, lam: float = 0.72) -> list[dict]:
    """最大边际相关性重排，兼顾相关性与来源多样性。"""
    candidates = list(ranked[:12])
    selected: list[dict] = []
    while candidates and len(selected) < k:
        best = None
        best_score = -1e9
        for item in candidates:
            diversity = max(
                (_jaccard(item["doc"]["token_set"], chosen["doc"]["token_set"]) for chosen in selected),
                default=0.0,
            )
            value = lam * item["score"] - (1 - lam) * diversity
            if value > best_score:
                best_score = value
                best = item
        if best is None:
            break
        selected.append(best)
        candidates.remove(best)
    return selected


def best_sentences(text: str, limit: int = 2) -> str:
    """取内容中最靠前的若干句，保证回答简洁。"""
    parts = [part.strip() for part in SENTENCE_SPLIT_RE.split(text or "") if part.strip()]
    if not parts:
        return (text or "").strip()
    return "。".join(parts[:limit]) + "。"


def snippet(text: str, limit: int = 96) -> str:
    cleaned = re.sub(r"\s+", " ", text or "").strip()
    return cleaned[:limit] + ("…" if len(cleaned) > limit else "")


def is_blocked(question: str) -> bool:
    return any(re.search(pattern, question) for pattern in BLOCK_PATTERNS)


def extract_suspect_text(question: str) -> str:
    """去掉“帮我看看是不是诈骗”等提问外壳，保留待检测文本。"""
    text = (question or "").strip()
    text = re.sub(
        r"^(帮我|请|麻烦)?(看看|分析|识别|判断)(一下)?(这[条段]?(短信|消息|信息|聊天记录|话术|链接)?)?"
        r"(是不是|是)?(诈骗|骗子|骗局)?(吗|嘛)?[：:,，\s]*",
        "",
        text,
    )
    text = re.sub(r"^(是不是|是)?(诈骗|骗子|骗局)(吗|嘛)?[：:,，\s]*", "", text)
    text = re.sub(r"(这[条段]?(短信|消息|信息|话术))?(是不是|是)?(诈骗|骗子|骗局)(吗|嘛)?[？?。!！]*$", "", text)
    return text.strip() or question


def detect_intent(question: str) -> str:
    if is_blocked(question):
        return "blocked"
    if EMERGENCY_STRONG.search(question):
        return "emergency"
    suspicious_hits = sum(1 for word in SUSPICIOUS_WORDS if word in question)
    if SCAM_CHECK_HINT.search(question) or (len(question) >= 24 and suspicious_hits >= 2):
        return "scam_check"
    return "consult"


def contextualize_question(question: str, history) -> str:
    """短追问结合上一轮问题改写检索 query。"""
    question = (question or "").strip()
    if not history or not isinstance(history, list):
        return question
    followup_markers = ("那", "如果", "还有", "然后", "可是", "但是", "为什么", "真的", "怎么", "会不")
    if len(question) > 14 and not question.startswith(followup_markers):
        return question
    previous = ""
    for item in reversed(history):
        if isinstance(item, dict) and item.get("role") == "user" and item.get("content"):
            previous = str(item["content"]).strip()
            break
    if previous:
        return f"{previous} {question}"
    return question


def _citation(item: dict, index: int) -> dict:
    doc = item["doc"]
    return {
        "index": index,
        "id": doc["id"],
        "type": doc["type"],
        "type_label": doc.get("type_label", ""),
        "title": doc["title"],
        "snippet": snippet(doc["content"], 90),
        "url": doc["url"],
        "score": round(item["score"], 3),
    }


def _confidence_label(confidence: float) -> str:
    if confidence >= 0.55:
        return "高"
    if confidence >= 0.3:
        return "中"
    return "低"


def _tool_citation(scam_result: dict, index: int) -> dict:
    return {
        "index": index,
        "id": "tool-scam-lab",
        "type": "tool",
        "type_label": "检测工具",
        "title": "AI 话术检测实验室",
        "snippet": scam_result["summary"],
        "url": "/scam-lab",
        "score": 1.0,
    }


def _result(
    answer: str,
    intent: str,
    citations: list[dict],
    confidence: float,
    followups: list[str],
    *,
    blocked: bool = False,
    used_scam_tool: bool = False,
    scam_result: dict | None = None,
) -> dict:
    intent_labels = {
        "blocked": "安全拦截",
        "emergency": "被骗紧急处置",
        "scam_check": "可疑信息检测",
        "consult": "反诈咨询",
        "fallback": "知识库未命中",
    }
    payload = {
        "answer": answer,
        "intent": intent,
        "intent_label": intent_labels.get(intent, intent),
        "confidence": round(confidence, 2),
        "confidence_label": _confidence_label(confidence),
        "citations": citations,
        "followups": followups,
        "blocked": blocked,
        "used_scam_tool": used_scam_tool,
    }
    if scam_result is not None:
        payload["scam_result"] = {
            "risk_score": scam_result["risk_score"],
            "level": scam_result["level"],
            "tone": scam_result["tone"],
            "summary": scam_result["summary"],
            "top_type": scam_result["top_type"],
            "tactics": [item["category"] for item in scam_result.get("tactics", [])],
        }
    return payload


def answer_question(db, question: str, history=None) -> dict:
    """回答反诈问题：安全拦截 → 紧急处置 → 可疑信息检测 → 检索问答。"""
    raw = (question or "").strip()
    if not raw:
        raise ValueError("请输入你想咨询的反诈问题")
    if len(raw) > 300:
        raise ValueError("问题最多 300 字，请精简后再试")

    if is_blocked(raw):
        return _result(
            "我不能提供诈骗方法、话术或相关教程。如果你或身边的人遇到可疑情况，可以把短信或聊天内容发给我，我帮你识别风险并给出应对建议。",
            "blocked",
            [],
            1.0,
            ["我想举报一条可疑短信", "怎么识别诈骗话术？", "被骗后第一时间该做什么？"],
            blocked=True,
        )

    query_text = contextualize_question(raw, history)
    docs = build_corpus(db)
    ranked = retrieve(query_text, docs)
    selected = mmr_select(ranked, k=3, lam=0.72)
    intent = detect_intent(raw)

    if intent == "emergency":
        answer = (
            "先别慌，第一时间按下面顺序处理：\n"
            "1. 立即拨打 110 或全国反诈专线 96110 报警，说明转账时间、金额和对方账号。\n"
            "2. 保存聊天记录、转账凭证、对方账号或链接，不要删除、不要清空记录。\n"
            "3. 马上联系银行或支付平台客服申请紧急止付/冻结，越早越好。\n"
            "4. 如果泄露过验证码或密码，立即修改密码并关闭免密支付。"
        )
        citations = []
        if selected:
            top = selected[0]["doc"]
            citations.append(_citation(selected[0], 1))
            answer += f"\n\n补充参考：「{top['title']}」中提到：{snippet(top['content'], 80)} [1]"
        return _result(
            answer,
            "emergency",
            citations,
            0.92,
            ["被骗后需要保留哪些证据？", "已经转账怎么申请紧急止付？", "96110 是什么电话？"],
        )

    if intent == "scam_check":
        suspect = extract_suspect_text(raw)
        try:
            scam_result = detect_scam_text(db, suspect)
        except ValueError:
            scam_result = None
        if scam_result is not None:
            tactics = "、".join(item["category"] for item in scam_result.get("tactics", [])[:4])
            answer = (
                f"模型判断：{scam_result['summary']}\n"
                f"- 综合风险分：{scam_result['risk_score']} / 100（{scam_result['level']}）\n"
                f"- 主要操控手法：{tactics or '暂未识别到明显操控标签'}\n"
                f"- 首要建议：{scam_result['advice'][0] if scam_result['advice'] else '不要转账或透露验证码。'}\n\n"
                "下方引用了相关知识库与情景剧本作为依据，也可以前往「AI 话术检测」查看逐句高亮和相似案例。"
            )
            citations = [_tool_citation(scam_result, 1)]
            for offset, item in enumerate(selected, start=2):
                citations.append(_citation(item, offset))
            return _result(
                answer,
                "scam_check",
                citations,
                0.9,
                ["这类骗局还有哪些套路？", "如何核实对方身份？", "点击了可疑链接怎么办？"],
                used_scam_tool=True,
                scam_result=scam_result,
            )

    if not selected or selected[0]["score"] < REFUSAL_THRESHOLD:
        return _result(
            "我暂时没有在反诈知识库中找到足够可靠的依据，不敢随便回答你。可以换个说法，或直接描述你遇到的情况（例如是否被要求转账、验证码、下载 APP），也可以拨打 96110 咨询。",
            "fallback",
            [],
            0.05,
            ["刷单返利有哪些套路？", "冒充客服退款怎么识别？", "被骗后怎么办？"],
        )

    top_item = selected[0]
    top_doc = top_item["doc"]
    primary = best_sentences(top_doc["content"], 2)
    answer = f"根据反诈知识库中「{top_doc['title']}」的内容：{primary} [1]"
    citations = [_citation(top_item, 1)]
    if len(selected) > 1:
        lines = []
        for index, item in enumerate(selected[1:], start=2):
            doc = item["doc"]
            if doc["type"] == "scenario":
                detail = f"{doc['title']}（{doc['meta'].get('fraud_type', '')}）：{snippet(doc['content'], 78)}"
            else:
                detail = f"{doc['title']}：{best_sentences(doc['content'], 1)}"
            lines.append(f"- {detail} [{index}]")
            citations.append(_citation(item, index))
        answer += "\n\n相关要点：\n" + "\n".join(lines)
    answer += "\n\n以上内容来自系统反诈知识库与情景剧本；遇到真实可疑情况，请通过官方渠道核实或拨打 96110。"
    confidence = max(0.0, min(0.98, top_item["score"]))
    return _result(
        answer,
        "consult",
        citations,
        confidence,
        DEFAULT_FOLLOWUPS,
    )
