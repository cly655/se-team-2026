"""众包反诈情报：可疑信息提交、TF-IDF + KMeans 聚类发现新型话术、审核与模型增量再训练。"""
from __future__ import annotations

import math
import os
import random
import re
from collections import Counter
from datetime import date, timedelta

from services.rag_assistant_service import STOP_TOKENS, tokenize
from services.scam_detection_service import MODEL_PATH, find_tactics, load_model

FRAUD_LABELS = [
    "刷单返利",
    "冒充客服",
    "冒充公检法",
    "虚假贷款",
    "虚假交易/购物",
    "情感投资",
    "冒充熟人",
    "虚假中奖",
    "虚假兼职",
    "资助诈骗",
]
LABEL_OPTIONS = FRAUD_LABELS + ["待归类"]

FRAUD_KEYWORDS = {
    "刷单返利": ["刷单", "返利", "垫付", "佣金", "连单", "卡单", "点赞", "任务", "本金"],
    "冒充客服": ["客服", "退款", "理赔", "屏幕共享", "备用金", "会员", "快递", "订单", "赔付"],
    "冒充公检法": ["公安", "公检法", "检察院", "法院", "洗钱", "安全账户", "通缉", "逮捕", "涉案", "传票"],
    "虚假贷款": ["贷款", "校园贷", "征信", "解冻", "包装费", "额度", "放款", "借款", "清算账户"],
    "虚假交易/购物": ["游戏", "点券", "皮肤", "账号", "低价", "门票", "代拍", "定金", "二手", "私下交易", "保证金"],
    "情感投资": ["投资", "理财", "稳赚不赔", "杀猪盘", "感情", "博彩", "内幕", "收益", "提现"],
    "冒充熟人": ["熟人", "借钱", "手术押金", "换号", "手机坏了", "急用", "帮我转", "不方便接电话"],
    "虚假中奖": ["中奖", "抽奖", "奖品", "邮费", "税费", "幸运", "二等奖", "回馈"],
    "虚假兼职": ["兼职", "培训费", "押金", "配音", "打字员", "日结", "服装费", "高薪"],
    "资助诈骗": ["助学金", "奖学金", "资助", "教务处", "辅导员", "补贴", "材料费", "补助"],
}
LEXICON = sorted(
    {word for words in FRAUD_KEYWORDS.values() for word in words}
    | {
        "验证码", "银行卡", "密码", "转账", "汇款", "扫码", "点击链接", "下载", "APP", "名额",
        "最后", "限时", "保密", "别告诉", "安全账户", "冻结", "激活", "手续费", "解冻金",
        "身份证", "学生证", "收款码", "屏幕共享", "会议软件", "陌生人", "内部渠道", "内部价",
    }
)
LEXICON_SET = set(LEXICON)
FRAUD_TYPE_ALIASES = {"校园贷": "虚假贷款", "虚假交易": "虚假交易/购物", "虚假购物": "虚假交易/购物"}


class IntelError(Exception):
    """反诈情报提交、审核与再训练相关的业务异常。"""


# ---------- 文本特征与聚类 ----------

def _doc_tokens(text: str) -> list[str]:
    lower = (text or "").lower()
    tokens = [word for word in LEXICON if word in lower]
    tokens.extend(tokenize(lower))
    return tokens


def _tfidf_vectors(docs_tokens: list[list[str]]):
    n = len(docs_tokens)
    df: Counter = Counter()
    for tokens in docs_tokens:
        for token in set(tokens):
            df[token] += 1
    idf = {token: math.log((1 + n) / (1 + count)) + 1 for token, count in df.items()}
    vocab = sorted(df)
    index = {token: i for i, token in enumerate(vocab)}
    vectors = []
    for tokens in docs_tokens:
        tf = Counter(tokens)
        vec = [0.0] * len(vocab)
        norm_sq = 0.0
        for token, count in tf.items():
            weight = (1 + math.log(count)) * idf[token]
            vec[index[token]] = weight
            norm_sq += weight * weight
        if norm_sq > 0:
            norm = math.sqrt(norm_sq)
            vec = [value / norm for value in vec]
        vectors.append(vec)
    return vectors, idf


def _sqdist(a: list[float], b: list[float]) -> float:
    return sum((x - y) * (x - y) for x, y in zip(a, b))


def _kmeans(vectors: list[list[float]], k: int, seed: int = 42, max_iter: int = 30):
    n = len(vectors)
    if n == 0 or k <= 0:
        return [], 0.0
    k = min(k, n)
    dim = len(vectors[0])
    rng = random.Random(seed)
    centroids = [vectors[0][:]]
    while len(centroids) < k:
        dists = [min(_sqdist(vec, center) for center in centroids) for vec in vectors]
        total = sum(dists)
        if total <= 0:
            idx = len(centroids) % n
        else:
            target = rng.random() * total
            acc = 0.0
            idx = n - 1
            for i, dist in enumerate(dists):
                acc += dist
                if acc >= target:
                    idx = i
                    break
        centroids.append(vectors[idx][:])
    labels = [0] * n
    for _ in range(max_iter):
        changed = False
        for i, vec in enumerate(vectors):
            best = min(range(len(centroids)), key=lambda c: _sqdist(vec, centroids[c]))
            if labels[i] != best:
                labels[i] = best
                changed = True
        new_centroids = []
        for c in range(len(centroids)):
            members = [vectors[i] for i in range(n) if labels[i] == c]
            if members:
                new_centroids.append(
                    [sum(vec[j] for vec in members) / len(members) for j in range(dim)]
                )
            else:
                new_centroids.append(centroids[c])
        centroids = new_centroids
        if not changed:
            break
    inertia = sum(_sqdist(vectors[i], centroids[labels[i]]) for i in range(n))
    return labels, inertia


def _silhouette(vectors: list[list[float]], labels: list[int]) -> float:
    n = len(vectors)
    clusters = sorted(set(labels))
    if len(clusters) < 2 or len(clusters) >= n:
        return 0.0
    scores = []
    for i in range(n):
        same = [j for j in range(n) if j != i and labels[j] == labels[i]]
        if not same:
            scores.append(0.0)
            continue
        a = sum(math.sqrt(_sqdist(vectors[i], vectors[j])) for j in same) / len(same)
        b = min(
            sum(
                math.sqrt(_sqdist(vectors[i], vectors[j]))
                for j in range(n)
                if labels[j] == cluster
            )
            / sum(1 for j in range(n) if labels[j] == cluster)
            for cluster in clusters
            if cluster != labels[i]
        )
        denominator = max(a, b)
        scores.append((b - a) / denominator if denominator > 0 else 0.0)
    return sum(scores) / len(scores)


def _cluster_keywords(member_tokens: list[list[str]], idf: dict[str, float], top_n: int = 4) -> list[str]:
    scores: dict[str, float] = {}
    for tokens in member_tokens:
        tf = Counter(tokens)
        for token, count in tf.items():
            if len(token) < 2 or token in STOP_TOKENS:
                continue
            if re.fullmatch(r"[a-z0-9]+", token) and len(token) < 3:
                continue
            score = (1 + math.log(count)) * idf.get(token, 1.0)
            if token in LEXICON_SET:
                score *= 2.4
            scores[token] = scores.get(token, 0.0) + score
    ranked = sorted(
        scores.items(),
        key=lambda item: (-(item[1] + (5.0 if item[0] in LEXICON_SET else 0.0)), -len(item[0]), item[0]),
    )
    selected: list[str] = []
    for token, _score in ranked:
        if any(token in chosen or chosen in token for chosen in selected):
            continue
        selected.append(token)
        if len(selected) >= top_n:
            break
    return selected


def _guess_fraud_type(texts: list[str]) -> str:
    combined = " ".join(texts)
    scores = {}
    for label, words in FRAUD_KEYWORDS.items():
        scores[label] = sum(combined.count(word) for word in words)
    best_label, best_score = max(scores.items(), key=lambda item: (item[1], item[0]))
    return best_label if best_score > 0 else "待归类"


def _cluster_rows(rows: list[dict]) -> list[dict]:
    n = len(rows)
    if n == 0:
        return []
    docs_tokens = [_doc_tokens(row["content"]) for row in rows]
    vectors, idf = _tfidf_vectors(docs_tokens)
    labels = [0] * n
    if n >= 4:
        best_k, best_sil, best_labels = 1, -2.0, [0] * n
        for k in range(2, min(5, n - 1) + 1):
            trial_labels, _inertia = _kmeans(vectors, k, seed=42)
            if len(set(trial_labels)) < 2:
                continue
            sil = _silhouette(vectors, trial_labels)
            if sil > best_sil:
                best_k, best_sil, best_labels = k, sil, trial_labels
        if best_sil > 0.0:
            labels = best_labels
    elif n in (2, 3):
        trial_labels, _inertia = _kmeans(vectors, 2, seed=42)
        if len(set(trial_labels)) == 2:
            labels = trial_labels

    groups: dict[int, list[int]] = {}
    for idx, label in enumerate(labels):
        groups.setdefault(label, []).append(idx)
    cutoff = (date.today() - timedelta(days=6)).isoformat()
    clusters = []
    for members in groups.values():
        member_rows = [rows[i] for i in members]
        member_tokens = [docs_tokens[i] for i in members]
        keywords = _cluster_keywords(member_tokens, idf)
        combined = " ".join(row["content"] for row in member_rows)
        tactics, _spans = find_tactics(combined)
        label_counts: Counter = Counter()
        for row in member_rows:
            if row.get("label") and row["label"] != "待归类":
                label_counts[row["label"]] += 1
        guess = _guess_fraud_type([row["content"] for row in member_rows])
        examples = [
            {
                "id": row["id"],
                "content": row["content"],
                "created_at": row.get("created_at", ""),
                "submitter": row.get("submitter") or "匿名同学",
                "label": row.get("label") or "待归类",
            }
            for row in member_rows[:2]
        ]
        clusters.append(
            {
                "size": len(member_rows),
                "title": " · ".join(keywords[:3]) if keywords else "综合可疑话术",
                "keywords": keywords,
                "fraud_type_guess": guess,
                "label_counts": dict(label_counts),
                "tactics": [item["category"] for item in tactics[:4]],
                "examples": examples,
                "recent7": sum(1 for row in member_rows if (row.get("created_at") or "")[:10] >= cutoff),
                "latest_at": max((row.get("created_at") or "" for row in member_rows), default=""),
            }
        )
    clusters.sort(key=lambda item: (-item["size"], -item["recent7"], item["title"]))
    for index, cluster in enumerate(clusters, start=1):
        cluster["id"] = index
    return clusters


def analyze_intel(db) -> dict:
    """汇总已审核情报的聚类结果、近 7 天趋势与待审核数量。"""
    rows = [
        dict(row)
        for row in db.execute(
            "SELECT r.*, u.real_name AS submitter, u.username "
            "FROM intel_reports r LEFT JOIN users u ON u.id = r.user_id "
            "WHERE r.status = 'approved' ORDER BY r.id"
        ).fetchall()
    ]
    counts = {"pending": 0, "approved": 0, "rejected": 0}
    for row in db.execute("SELECT status, COUNT(*) AS c FROM intel_reports GROUP BY status"):
        counts[row["status"]] = row["c"]
    clusters = _cluster_rows(rows)
    today = date.today()
    days = [(today - timedelta(days=offset)).isoformat() for offset in range(6, -1, -1)]
    daily = Counter((row.get("created_at") or "")[:10] for row in rows)
    timeline = [
        {"date": day[5:], "count": daily.get(day, 0)}
        for day in days
    ]
    return {
        "total": sum(counts.values()),
        "pending_count": counts["pending"],
        "approved_count": counts["approved"],
        "rejected_count": counts["rejected"],
        "cluster_count": len(clusters),
        "clusters": clusters,
        "timeline": timeline,
        "recent_total": sum(item["count"] for item in timeline),
    }


# ---------- 提交与审核 ----------

def submit_report(db, user_id: int, content: str) -> int:
    content = (content or "").strip()
    if not content:
        raise IntelError("请输入可疑短信或聊天内容")
    if len(content) < 8:
        raise IntelError("内容太短，请至少输入 8 个字")
    if len(content) > 1000:
        raise IntelError("内容不能超过 1000 字")
    duplicate = db.execute(
        "SELECT id FROM intel_reports WHERE content = ? AND status IN ('pending', 'approved')",
        (content,),
    ).fetchone()
    if duplicate:
        raise IntelError("这条内容已经提交过了，感谢你的反馈")
    cur = db.execute(
        "INSERT INTO intel_reports (user_id, content) VALUES (?, ?)",
        (user_id, content),
    )
    db.commit()
    return cur.lastrowid


def list_my_reports(db, user_id: int, limit: int = 20):
    return db.execute(
        "SELECT * FROM intel_reports WHERE user_id = ? ORDER BY id DESC LIMIT ?",
        (user_id, limit),
    ).fetchall()


def list_pending_reports(db):
    return db.execute(
        "SELECT r.*, u.real_name AS submitter, u.username "
        "FROM intel_reports r LEFT JOIN users u ON u.id = r.user_id "
        "WHERE r.status = 'pending' ORDER BY r.id ASC"
    ).fetchall()


def review_report(
    db,
    report_id: int,
    reviewer_id: int,
    reviewer_role: str,
    decision: str,
    label: str = "",
    note: str = "",
) -> str:
    """管理员审核情报：approve / reject，并为通过的情报标注诈骗类型。"""
    if reviewer_role != "admin":
        raise IntelError("只有管理员可以审核反诈情报")
    if decision not in ("approve", "reject"):
        raise IntelError("审核操作不合法")
    row = db.execute("SELECT * FROM intel_reports WHERE id = ?", (report_id,)).fetchone()
    if row is None:
        raise IntelError("情报记录不存在")
    if row["status"] != "pending":
        raise IntelError("该情报已处理，无法重复审核")
    status = "approved" if decision == "approve" else "rejected"
    label = (label or "").strip()
    if status == "approved":
        if not label:
            label = "待归类"
        if label not in LABEL_OPTIONS:
            raise IntelError("请选择有效的诈骗类型标签")
    else:
        label = row["label"] or "待归类"
    note = (note or "").strip()[:120]
    db.execute(
        "UPDATE intel_reports SET status = ?, label = ?, review_note = ?, reviewed_by = ?, "
        "reviewed_at = datetime('now', 'localtime') WHERE id = ?",
        (status, label, note, reviewer_id, report_id),
    )
    db.commit()
    return status


# ---------- 模型增量再训练 ----------

def model_version_rows(db, limit: int = 10):
    return db.execute(
        "SELECT * FROM model_versions ORDER BY version DESC, id DESC LIMIT ?", (limit,)
    ).fetchall()


def retrain_model_from_intel(db, output_path: str | None = None, note: str = "") -> dict:
    """把已审核且带诈骗类型标签的情报加入训练集，增量训练并导出新模型。"""
    from services import scam_detection_service as detection
    from services import scam_model_trainer as trainer

    rows = db.execute(
        "SELECT content, label FROM intel_reports "
        "WHERE status = 'approved' AND label IS NOT NULL AND label != '' AND label != '待归类' "
        "ORDER BY id"
    ).fetchall()
    extra_samples = [
        (row["content"].strip(), row["label"])
        for row in rows
        if (row["content"] or "").strip() and row["label"] in trainer.CLASSES
    ]
    if not extra_samples:
        raise IntelError("暂无可用于再训练的已标注情报：请先审核通过至少一条带诈骗类型标签的情报")

    before: dict = {}
    current_version = 1
    try:
        current_model = load_model()
        before = dict(current_model.get("metrics", {}))
        current_version = int(current_model.get("version", 1))
    except (OSError, ValueError, KeyError):
        before = {}
    db_max = db.execute(
        "SELECT COALESCE(MAX(version), 0) AS v FROM model_versions"
    ).fetchone()["v"]
    next_version = max(int(db_max), current_version) + 1

    model = trainer.train_model(
        extra_samples=extra_samples,
        version=next_version,
        note=note or f"加入 {len(extra_samples)} 条众包情报增量训练",
    )
    target = output_path or MODEL_PATH
    trainer.export_model(model, target)
    if os.path.abspath(target) == os.path.abspath(MODEL_PATH):
        detection.load_model.cache_clear()
    after = model["metrics"]
    db.execute(
        "INSERT INTO model_versions (version, total_samples, intel_samples, accuracy, macro_f1, note) "
        "VALUES (?, ?, ?, ?, ?, ?)",
        (
            next_version,
            after["total_samples"],
            len(extra_samples),
            after["accuracy"],
            after["macro_f1"],
            note or f"加入 {len(extra_samples)} 条众包情报增量训练",
        ),
    )
    db.commit()
    return {
        "version": next_version,
        "before": before,
        "after": after,
        "intel_samples": len(extra_samples),
        "output_path": target,
        "trained_at": model["trained_at"],
    }
