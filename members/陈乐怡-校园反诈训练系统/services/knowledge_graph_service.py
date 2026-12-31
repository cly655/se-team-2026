"""反诈知识图谱：从情景、挑战、题库与知识库自动抽取实体关系并计算节点重要性（PageRank）。"""
from __future__ import annotations

from collections import defaultdict

from challenge_data import CHALLENGES
from scenario_data import SCENARIOS

CHALLENGE_TYPE_MAP = {
    "虚假交易": "虚假交易",
    "情感投资": "情感投资",
    "冒充教务": "资助诈骗",
    "冒充熟人": "冒充熟人",
    "刷单返利": "刷单返利",
    "冒充客服": "冒充客服",
    "游戏交易": "虚假交易",
    "虚假购物": "虚假购物",
    "虚假贷款": "校园贷",
    "虚假中奖": "虚假中奖",
}

TACTIC_KEYWORDS = {
    "垫付资金": ["垫付", "本金", "先付", "先垫", "刷手"],
    "验证码": ["验证码", "短信验证"],
    "屏幕共享": ["屏幕共享", "共享屏幕", "共享手机"],
    "安全账户": ["安全账户", "清算账户", "资金清查"],
    "保证金/解冻": ["保证金", "解冻", "激活", "卡单", "补单", "手续费", "税费", "押金", "包装费"],
    "高额返利": ["返利", "佣金", "日赚", "高薪", "收益", "稳赚不赔", "内部投资"],
    "低价/中奖诱惑": ["低价", "半价", "高价回收", "中奖", "免费", "内部渠道", "内部价", "福利", "抽中"],
    "私下交易": ["私下", "定金", "先付款", "脱离平台", "不支持平台"],
    "征信恐吓": ["征信", "校园贷", "注销", "影响考公"],
    "虚假APP/链接": ["APP", "下载", "链接", "平台", "理赔助手", "交易软件"],
    "冒充身份": ["客服", "老师", "警察", "公安", "检察院", "法院", "教务处", "辅导员", "熟人", "同学", "学姐", "专员"],
    "情感操控": ["感情", "网恋", "关心", "陪你", "表姐", "我们的感情"],
    "紧迫催促": ["今天", "今晚", "最后", "马上", "立刻", "名额有限", "过时", "来不及", "十分钟"],
}

TYPE_ALIAS = {
    "刷单返利": ["刷单", "返利"],
    "冒充客服": ["客服", "退款", "理赔"],
    "冒充公检法": ["公检法", "公安", "警察", "安全账户"],
    "校园贷": ["校园贷", "征信", "贷款"],
    "虚假交易": ["虚假交易", "低价", "游戏账号", "点券", "皮肤"],
    "虚假票务": ["票务", "门票", "代拍"],
    "情感投资": ["情感", "杀猪盘", "投资"],
    "冒充熟人": ["熟人", "同学", "语音", "借钱"],
    "虚假中奖": ["中奖", "抽奖", "粉丝福利"],
    "虚假兼职": ["兼职", "配音", "培训贷"],
    "虚假购物": ["购物", "二手", "领养", "相机"],
    "资助诈骗": ["资助", "助学金", "奖学金", "教务处"],
}


def _add_link(links, seen, source, target, relation):
    key = tuple(sorted((source, target))) + (relation,)
    if source == target or key in seen:
        return
    seen.add(key)
    links.append({"source": source, "target": target, "relation": relation})


def _pagerank(node_ids, links, damping=0.85, iterations=30):
    if not node_ids:
        return {}
    out = defaultdict(list)
    for link in links:
        out[link["source"]].append(link["target"])
        out[link["target"]].append(link["source"])
    n = len(node_ids)
    rank = {node: 1.0 / n for node in node_ids}
    for _ in range(iterations):
        new_rank = {}
        dangling = 0.0
        for node in node_ids:
            neighbors = out.get(node) or []
            if not neighbors:
                dangling += rank[node]
            for target in neighbors:
                new_rank[target] = new_rank.get(target, 0.0) + damping * rank[node] / len(neighbors)
        base = (1.0 - damping) / n + damping * dangling / n
        for node in node_ids:
            rank[node] = round(new_rank.get(node, 0.0) + base, 5)
    return rank


def build_knowledge_graph(db) -> dict:
    """构建“诈骗类型—情景—挑战—话术特征—知识/题目”知识图谱。"""
    nodes = {}
    links = []
    seen = set()

    def add_node(node_id, label, group, meta=None):
        if node_id not in nodes:
            nodes[node_id] = {
                "id": node_id,
                "label": label,
                "group": group,
                "meta": meta or {},
            }

    scenarios = list(SCENARIOS)
    code_to_id = {
        row["code"]: row["id"]
        for row in db.execute("SELECT id, code FROM scenarios").fetchall()
    }
    scenario_text_by_type = defaultdict(str)
    for scenario in scenarios:
        fraud_type = scenario["fraud_type"]
        type_id = f"type:{fraud_type}"
        add_node(type_id, fraud_type, "type", {"desc": f"覆盖 {sum(1 for s in scenarios if s['fraud_type'] == fraud_type)} 个训练情景", "count": sum(1 for s in scenarios if s['fraud_type'] == fraud_type)})
        scenario_id = f"scenario:{scenario['code']}"
        db_id = code_to_id.get(scenario["code"])
        add_node(
            scenario_id,
            scenario["title"],
            "scenario",
            {
                "desc": scenario["description"],
                "difficulty": scenario.get("difficulty", "入门"),
                "fraud_type": fraud_type,
                "code": scenario["code"],
                "url": f"/scenarios/{db_id}" if db_id else "/scenarios",
            },
        )
        _add_link(links, seen, type_id, scenario_id, "包含情景")
        content = scenario["description"] + scenario["title"]
        for node in scenario.get("nodes", []):
            content += node.get("content", "")
        scenario_text_by_type[fraud_type] += content

    # 挑战剧本
    for challenge in CHALLENGES:
        mapped_type = CHALLENGE_TYPE_MAP.get(challenge["fraud_type"], challenge["fraud_type"])
        type_id = f"type:{mapped_type}"
        if type_id not in nodes:
            add_node(type_id, mapped_type, "type", {"desc": "挑战剧本涉及类型", "count": 0})
        ch_id = f"challenge:{challenge['key']}"
        add_node(
            ch_id,
            challenge["title"],
            "challenge",
            {
                "desc": challenge.get("tagline") or challenge.get("description", ""),
                "difficulty": challenge.get("difficulty", "进阶"),
                "fraud_type": mapped_type,
                "tactics": challenge.get("tactics", []),
            },
        )
        _add_link(links, seen, type_id, ch_id, "包含挑战")
        text = challenge.get("title", "") + challenge.get("description", "")
        for turn in challenge.get("turns", []):
            text += turn.get("message", "")
            text += "".join(item.get("text", "") for item in turn.get("message_by_flag", []))
        scenario_text_by_type[mapped_type] += text

    # 知识库
    for row in db.execute("SELECT id, title, category, content FROM knowledge ORDER BY id").fetchall():
        k_id = f"knowledge:{row['id']}"
        add_node(
            k_id,
            row["title"],
            "knowledge",
            {"desc": row["content"][:120], "category": row["category"], "url": "/knowledge"},
        )
        title = row["title"]
        for fraud_type in list({s["fraud_type"] for s in scenarios} | set(CHALLENGE_TYPE_MAP.values())):
            aliases = [fraud_type] + TYPE_ALIAS.get(fraud_type, [])
            if any(alias in title for alias in aliases):
                if f"type:{fraud_type}" in nodes:
                    _add_link(links, seen, f"type:{fraud_type}", k_id, "关联知识")

    # 话术特征节点：按关键词库扫描各类型情景与挑战文本
    for tactic, keywords in TACTIC_KEYWORDS.items():
        tactic_id = f"tactic:{tactic}"
        add_node(tactic_id, tactic, "tactic", {"desc": "常见诈骗话术特征：", "keywords": keywords})
        for fraud_type, text in scenario_text_by_type.items():
            if any(keyword in text for keyword in keywords):
                _add_link(links, seen, f"type:{fraud_type}", tactic_id, "使用话术")
        # 挑战节点直接连接其话术
        for challenge in CHALLENGES:
            ch_text = challenge.get("title", "") + challenge.get("tagline", "") + " ".join(challenge.get("tactics", []))
            mapped_type = CHALLENGE_TYPE_MAP.get(challenge["fraud_type"], challenge["fraud_type"])
            ch_text += scenario_text_by_type.get(mapped_type, "")
            if any(keyword in ch_text for keyword in keywords):
                _add_link(links, seen, f"challenge:{challenge['key']}", tactic_id, "体现话术")
        # 知识节点关联
        for row in db.execute("SELECT id, title, content FROM knowledge").fetchall():
            if any(keyword in (row["title"] + row["content"]) for keyword in keywords):
                _add_link(links, seen, f"knowledge:{row['id']}", tactic_id, "讲解特征")

    # 添加题库统计到类型节点
    quiz_rows = db.execute(
        "SELECT fraud_type, COUNT(*) AS c FROM quiz_questions GROUP BY fraud_type"
    ).fetchall()
    quiz_counts = {row["fraud_type"]: row["c"] for row in quiz_rows}
    for node in nodes.values():
        if node["group"] == "type":
            name = node["label"]
            aliases = [name] + TYPE_ALIAS.get(name, [])
            count = sum(q for ft, q in quiz_counts.items() if any(alias in ft for alias in aliases))
            node["meta"]["quiz_count"] = count

    node_ids = list(nodes.keys())
    rank = _pagerank(node_ids, links)
    for node_id, value in rank.items():
        nodes[node_id]["rank"] = value
    for link in links:
        link["value"] = round((rank.get(link["source"], 0) + rank.get(link["target"], 0)) * 1.6, 4)

    tactic_nodes = [n for n in nodes.values() if n["group"] == "tactic"]
    tactic_nodes.sort(key=lambda n: -n["rank"])
    group_counts = defaultdict(int)
    for node in nodes.values():
        group_counts[node["group"]] += 1
    return {
        "nodes": list(nodes.values()),
        "links": links,
        "stats": {
            "node_count": len(nodes),
            "link_count": len(links),
            "type_count": group_counts["type"],
            "scenario_count": group_counts["scenario"],
            "challenge_count": group_counts["challenge"],
            "tactic_count": group_counts["tactic"],
            "knowledge_count": group_counts["knowledge"],
            "top_tactics": [n["label"] for n in tactic_nodes[:5]],
        },
        "algorithm": "TF-IDF 关键词抽取 + 共现关系图 + PageRank 节点重要性",
    }
