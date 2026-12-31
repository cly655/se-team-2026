"""钓鱼链接与仿冒域名检测：URL 特征工程、品牌仿冒相似度与可解释风险归因。"""
from __future__ import annotations

import ipaddress
import math
import re
from urllib.parse import unquote, urlsplit

MULTI_SUFFIXES = (
    "edu.cn", "com.cn", "net.cn", "org.cn", "gov.cn", "ac.cn",
    "com.hk", "com.tw", "co.uk", "com.au", "co.jp",
)

BRANDS = [
    {"brand": "暨南大学", "official": "jnu.edu.cn", "aliases": ["jnu", "jinandaxue"]},
    {"brand": "微信", "official": "weixin.qq.com", "aliases": ["weixin", "wechat"]},
    {"brand": "QQ", "official": "qq.com", "aliases": ["qq"]},
    {"brand": "支付宝", "official": "alipay.com", "aliases": ["alipay", "zhifubao"]},
    {"brand": "淘宝", "official": "taobao.com", "aliases": ["taobao", "tmall"]},
    {"brand": "京东", "official": "jd.com", "aliases": ["jingdong"]},
    {"brand": "拼多多", "official": "pinduoduo.com", "aliases": ["pinduoduo"]},
    {"brand": "中国工商银行", "official": "icbc.com.cn", "aliases": ["icbc"]},
    {"brand": "中国建设银行", "official": "ccb.com", "aliases": ["ccb"]},
    {"brand": "中国银行", "official": "boc.cn", "aliases": ["boc"]},
    {"brand": "中国农业银行", "official": "abchina.com", "aliases": ["abchina"]},
    {"brand": "中国邮政储蓄银行", "official": "psbc.com", "aliases": ["psbc"]},
    {"brand": "中国移动", "official": "10086.cn", "aliases": ["10086"]},
    {"brand": "中国联通", "official": "10010.com", "aliases": ["10010"]},
    {"brand": "铁路 12306", "official": "12306.cn", "aliases": ["12306"]},
    {"brand": "学信网", "official": "chsi.com.cn", "aliases": ["chsi"]},
]
OFFICIAL_DOMAINS = tuple(brand["official"] for brand in BRANDS)

SHORTENERS = {
    "t.cn", "bit.ly", "tinyurl.com", "dwz.cn", "url.cn", "suo.im", "rebrand.ly",
    "is.gd", "cutt.ly", "goo.gl", "s.id", "shorturl.at", "sohu.gg", "mrw.so",
}
SUSPICIOUS_TLDS = {
    "xyz", "top", "tk", "ml", "ga", "cf", "gq", "work", "click", "loan",
    "buzz", "icu", "vip", "link", "online", "site", "club", "shop", "ltd", "xin",
}
CREDENTIAL_WORDS = (
    "login", "signin", "sign-in", "verify", "verification", "account", "secure",
    "security", "update", "confirm", "password", "passwd", "bank", "wallet",
    "pay", "auth", "sso", "oauth", "reset", "unlock",
    "登录", "登陆", "验证", "认证", "安全", "银行卡", "密码", "找回", "冻结",
    "退款", "理赔", "助学金", "奖学金", "成绩", "教务", "邮箱", "申诉", "解封",
)
RISKY_EXTENSIONS = (".exe", ".apk", ".scr", ".bat", ".cmd", ".msi", ".vbs", ".jar")
LEET_TABLE = str.maketrans({
    "0": "o", "1": "l", "3": "e", "4": "a", "5": "s", "7": "t", "8": "b", "9": "g",
    "$": "s", "@": "a",
})
HOST_RE = re.compile(r"^[a-z0-9\u00a1-\uffff._-]+$")


def registrable_domain(host: str) -> str:
    host = (host or "").strip(".").lower()
    labels = host.split(".")
    if len(labels) < 2:
        return host
    last_two = ".".join(labels[-2:])
    if last_two in MULTI_SUFFIXES and len(labels) >= 3:
        return ".".join(labels[-3:])
    return last_two


def skeleton(label: str) -> str:
    """去除易混淆字符与连字符，得到品牌骨架。"""
    text = (label or "").lower().translate(LEET_TABLE)
    return text.replace("rn", "m").replace("vv", "w").replace("-", "").replace("_", "")


def levenshtein(a: str, b: str) -> int:
    if a == b:
        return 0
    if not a:
        return len(b)
    if not b:
        return len(a)
    previous = list(range(len(b) + 1))
    for i, ca in enumerate(a, start=1):
        current = [i]
        for j, cb in enumerate(b, start=1):
            current.append(
                min(
                    current[j - 1] + 1,
                    previous[j] + 1,
                    previous[j - 1] + (ca != cb),
                )
            )
        previous = current
    return previous[-1]


def _entropy(text: str) -> float:
    if not text:
        return 0.0
    counts: dict[str, int] = {}
    for ch in text:
        counts[ch] = counts.get(ch, 0) + 1
    total = len(text)
    return -sum((c / total) * math.log2(c / total) for c in counts.values())


def _parse(raw: str):
    text = (raw or "").strip()
    if not text:
        raise ValueError("请输入需要检测的链接或域名")
    if len(text) > 2048:
        raise ValueError("链接不能超过 2048 个字符")
    candidate = re.sub(r"\s+", "", text)
    if "://" not in candidate:
        candidate = "http://" + candidate
    try:
        parts = urlsplit(candidate)
        port = parts.port
    except ValueError as exc:
        raise ValueError("无法解析为有效链接，请检查格式") from exc
    host = (parts.hostname or "").strip(".")
    if not host:
        raise ValueError("无法解析为有效链接，请检查格式")
    is_ip = False
    try:
        ipaddress.ip_address(host)
        is_ip = True
    except ValueError:
        is_ip = False
    if not is_ip:
        if "." not in host or not HOST_RE.match(host) or ".." in host:
            raise ValueError("无法解析为有效链接，请检查格式")
    return parts, host.lower(), port, is_ip, candidate


def _brand_finding(host: str, reg_domain: str) -> dict | None:
    host_lower = host.lower()
    for official in OFFICIAL_DOMAINS:
        if host_lower == official or host_lower.endswith("." + official):
            return None
    reg_label = reg_domain.split(".")[0] if "." in reg_domain else reg_domain
    host_labels = [label for label in host_lower.split(".") if label]
    best = None
    for brand in BRANDS:
        official = brand["official"]
        official_label = registrable_domain(official).split(".")[0]
        if official in host_lower:
            finding = {
                "brand": brand["brand"],
                "official": official,
                "target": reg_domain,
                "reason": "official_in_subdomain",
                "detail": f"把官方域名 {official} 藏在子域名里，真实主域是 {reg_domain}",
                "distance": 0,
                "points": 45,
            }
            return finding
        aliases = [alias for alias in brand["aliases"] if len(alias) >= 3]
        for label in [reg_label] + host_labels:
            parts = [part for part in re.split(r"[-_]", label) if part]
            joined = "".join(parts)
            norm = skeleton(label)
            if not norm:
                continue
            if joined in aliases or joined == official_label:
                finding = {
                    "brand": brand["brand"],
                    "official": official,
                    "target": label,
                    "reason": "brand_in_other_domain",
                    "detail": f"域名中出现「{brand['brand']}」品牌标识，但官网是 {official}",
                    "distance": 0,
                    "points": 42,
                }
                if best is None or finding["points"] > best["points"]:
                    best = finding
                continue
            for alias in aliases + ([official_label] if len(official_label) >= 4 else []):
                if alias in joined and len(joined) > len(alias):
                    finding = {
                        "brand": brand["brand"],
                        "official": official,
                        "target": label,
                        "reason": "brand_keyword_embedded",
                        "detail": f"域名「{label}」中嵌入了「{alias}」品牌关键词，官网是 {official}",
                        "distance": 0,
                        "points": 38,
                    }
                    if best is None or finding["points"] > best["points"]:
                        best = finding
                    continue
                if len(alias) < 4 or len(norm) < 4 or abs(len(norm) - len(alias)) > 2:
                    continue
                distance = levenshtein(norm, alias)
                threshold = 1 if len(alias) <= 5 else 2
                if distance <= threshold:
                    finding = {
                        "brand": brand["brand"],
                        "official": official,
                        "target": label,
                        "reason": "typosquatting",
                        "detail": f"域名「{label}」与「{brand['brand']}」品牌词 {alias} 仅相差 {distance} 个字符，疑似仿冒官网 {official}",
                        "distance": distance,
                        "points": 40 if distance == 0 else 36,
                    }
                    if best is None or finding["points"] > best["points"]:
                        best = finding
    return best


def detect_url(raw_url: str) -> dict:
    """检测可疑链接，返回风险分、命中特征与处置建议。"""
    parts, host, port, is_ip, candidate = _parse(raw_url)
    scheme = parts.scheme.lower()
    path = unquote(parts.path or "")
    query = unquote(parts.query or "")
    netloc = parts.netloc or ""
    reg_domain = host if is_ip else registrable_domain(host)

    features: list[dict] = []
    safe_signals: list[str] = []

    def add(key: str, label: str, points: int, detail: str):
        features.append({"key": key, "label": label, "points": points, "detail": detail})

    official_match = None
    if not is_ip:
        for brand in BRANDS:
            official = brand["official"]
            if host == official or host.endswith("." + official):
                official_match = brand
                break

    brand = None if is_ip else _brand_finding(host, reg_domain)

    if is_ip:
        add("ip_host", "IP 地址直连", 35, "链接直接使用 IP 地址访问，绕过域名备案与信任体系")
    if "xn--" in host or any(ord(ch) > 127 for ch in host):
        add("punycode", "国际化/转码域名", 26, "域名包含转码或非 ASCII 字符，可能伪装成近似字母")
    if "@" in netloc:
        add("at_symbol", "URL 中的 @ 混淆", 30, "链接包含 @ 符号，@ 前面的内容可能是伪装，真实主机在 @ 之后")
    if brand:
        add("brand_impersonation", "品牌域名仿冒", brand["points"], brand["detail"])
    if host in SHORTENERS or reg_domain in SHORTENERS:
        add("shortener", "短链接隐藏目标", 20, "使用短链接服务隐藏真实跳转地址")
    tld = host.rsplit(".", 1)[-1] if "." in host and not is_ip else ""
    if tld in SUSPICIOUS_TLDS:
        add("suspicious_tld", "高风险后缀域名", 18, f"域名后缀 .{tld} 常被批量用于钓鱼站点")
    labels = [label for label in host.split(".") if label]
    if not is_ip and len(labels) >= 4:
        add("subdomain_depth", "子域名层级过多", 12, f"域名包含 {len(labels)} 级标签，可能伪造官方子域名")
    if not is_ip and (host.count("-") >= 2 or any(
        part in host for part in ("login", "verify", "secure", "safe", "update")
    ) and "-" in host):
        add("hyphen_host", "域名含可疑连字符/诱导词", 10, "域名使用多个连字符或安全类词汇，常用于仿冒站点")
    path_query = f"{path} {query}".lower()
    hit_words = [word for word in CREDENTIAL_WORDS if word in host or word in path_query]
    if hit_words:
        add(
            "credential_keywords",
            "索要登录/验证信息的关键词",
            15,
            f"链接中出现「{'、'.join(hit_words[:4])}」等诱导登录或验证的关键词",
        )
    if len(candidate) >= 90 or len(path) >= 60:
        add("long_url", "超长链接", 10, "链接过长，可能隐藏跳转目标或大量参数")
    if port is not None and port not in (80, 443):
        add("nonstandard_port", "非常规端口", 12, f"链接使用非标准端口 {port}，正规网站通常使用 80/443")
    if scheme == "http":
        add("http_no_tls", "未加密的 HTTP 连接", 8, "未使用 HTTPS 加密传输，输入的账号密码可能被窃听")
    elif scheme == "https":
        safe_signals.append("使用 HTTPS 加密传输")
    if re.search(r"(https?://|url=|redirect=|next=|target=|to=)", query, re.I):
        add("redirect_param", "参数内嵌跳转地址", 12, "查询参数中携带其他网址或跳转参数，可能被用于钓鱼跳转")
    main_label = labels[0] if labels and not is_ip else ""
    if main_label and len(main_label) >= 10:
        digits = sum(1 for ch in main_label if ch.isdigit())
        if digits / len(main_label) >= 0.35 or _entropy(main_label) >= 3.1:
            add("random_domain", "疑似随机生成域名", 10, "主域名由较长随机字符或大量数字组成，常见于批量注册域名")
    lowered_path = path.lower()
    if lowered_path.endswith(RISKY_EXTENSIONS):
        add("risky_file", "指向可执行文件", 24, "链接指向可执行程序下载，可能传播木马或诈骗 App")
    if brand and (tld in SUSPICIOUS_TLDS or hit_words or scheme == "http" or "@" in netloc):
        add(
            "compound_risk",
            "品牌仿冒 + 多重风险叠加",
            16,
            "同时命中品牌仿冒与可疑后缀/登录关键词/未加密连接等特征，钓鱼风险显著升高",
        )
    if official_match:
        safe_signals.insert(0, f"属于已收录的「{official_match['brand']}」官方域名 {official_match['official']}")

    if official_match:
        for item in features:
            item["points"] = max(0, int(round(item["points"] * 0.5)))
        features = [item for item in features if item["points"] > 0]

    features.sort(key=lambda item: -item["points"])
    raw_score = sum(item["points"] for item in features)
    risk_score = max(0, min(100, raw_score))
    if risk_score >= 70:
        level, tone = "高危", "high"
    elif risk_score >= 45:
        level, tone = "中危", "medium"
    elif risk_score >= 20:
        level, tone = "低危", "low"
    else:
        level, tone = "安全", "safe"

    if risk_score >= 70:
        summary = f"该链接高度疑似钓鱼或仿冒链接，命中 {len(features)} 项风险特征，请勿访问或输入任何个人信息。"
    elif risk_score >= 45:
        summary = "该链接存在多项可疑特征，建议不要直接打开，更不要输入账号密码或验证码。"
    elif risk_score >= 20:
        summary = "该链接存在少量可疑特征，访问前请核对域名是否为官方地址。"
    else:
        summary = "暂未发现明显钓鱼特征；涉及登录、支付时仍请核对浏览器地址栏中的官方域名。"

    advice = []
    if brand:
        advice.append(f"「{brand['brand']}」的官方域名是 {brand['official']}，请核对地址栏后通过官方 App 或收藏夹进入。")
    if risk_score >= 20:
        advice.append("不要直接点击该链接输入账号、密码、验证码或银行卡信息。")
        advice.append("可通过官方 App、官网或搜索引擎官方入口重新查找服务。")
    else:
        advice.append("即使链接看起来正常，涉及登录或支付时也请确认域名拼写与证书。")
    advice.append("遇到可疑链接可截图保存，向辅导员、学校保卫处反映或拨打 96110 咨询。")

    return {
        "input": (raw_url or "").strip(),
        "url": candidate,
        "host": host,
        "registrable_domain": reg_domain,
        "scheme": scheme,
        "is_official": bool(official_match),
        "official_brand": official_match["brand"] if official_match else None,
        "risk_score": risk_score,
        "level": level,
        "tone": tone,
        "summary": summary,
        "features": features,
        "safe_signals": safe_signals,
        "similar_brand": brand,
        "advice": advice,
    }
