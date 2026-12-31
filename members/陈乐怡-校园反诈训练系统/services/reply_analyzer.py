"""自由回答的本地 AI 语义评分模型。

不依赖外部网络或大模型 API：通过安全/风险话术规则、否定词识别和
疑问句判断，把学生的一句自然语言回复映射为 0-100 的 AI 评分，
并给出四个隐藏状态的影响增量，供情景挑战引擎推进剧情。
"""
from __future__ import annotations

import re

# (正则, 标签, 权重)
SAFE_RULES = (
    (r"(96110|110|报警|举报|反诈中心|反诈专线)", "主动求助/举报", 22),
    (
        r"(辅导员|班主任|老师|保卫处|资助中心|教务|家长|爸妈|室友|同学|"
        r"官方客服|官方渠道|学校官方)",
        "向可信第三方核实",
        16,
    ),
    (
        r"(不转|不会转|不付|不会付|不垫付|不借|不会借|不给|不会给|不提供|"
        r"不会提供|不发|不会发|不点|不会点|不扫|不会扫|不下载|不会下载|"
        r"不填|不会填|不透露|不会透露|不会把|不能给|不能发|不告诉你|"
        r"不相信|不信你|不信任|拒绝|免了|拉黑|挂断|删了|删除|没兴趣)",
        "明确拒绝或守住底线",
        18,
    ),
    (
        r"(核实|确认一下|确认下|当面|线下|见面|打电话|打个电话|视频通话|"
        r"走平台|平台交易|平台担保|正规平台|官方app|官方网站|官方软件)",
        "要求核实或走正规渠道",
        14,
    ),
    (r"(不用了|算了|拜拜|再见|不聊了|不需要)", "终止对话", 10),
    (
        r"(为什么|凭什么|怎么证明|你是谁|真的假的|不太对|不太信|可疑|奇怪|"
        r"靠谱吗|正规吗|是不是骗子)",
        "质疑与追问",
        8,
    ),
)

# (正则, 标签, 权重, 类型)
RISK_RULES = (
    (r"(验证码|短信码|校验码|动态码)", "可能涉及验证码", 32, "sensitive"),
    (r"(银行卡|卡号|密码|身份证号|身份证照片|学生证照片)", "可能涉及敏感证件", 16, "sensitive"),
    (
        r"(转账|打钱|汇款|垫付|充值|先付|定金|保证金|手续费|押金|材料费|邮费|税费)",
        "涉及付款/转账",
        18,
        "money",
    ),
    (
        r"(点链接|点开链接|链接发|扫码|扫一下|二维码|"
        r"下载.{0,6}(app|软件|客户端|平台)|注册.{0,6}(账号|平台|账户))",
        "点击链接或下载安装",
        10,
        "link",
    ),
    (
        r"(已经转|已经付|转了|付了|我转|我付|先转|先付|马上转|这就转|"
        r"打过去|充了|交了|这就付|转过去)",
        "已经采取付款行动",
        14,
        "money",
    ),
    (r"(怎么转账|怎么打钱|怎么付|怎么付款|怎么转给|转给你|转你|收款码|发收款码|发码)", "询问付款方式", 14, "money"),
    (
        r"(相信你|信你|听你的|可以呀|可以啊|好啊|行吧|没问题|试试水?|"
        r"带带我?|教教我?|怎么弄|怎么操作|在哪下载|发我看看|发来看看)",
        "顺从或配合对方",
        10,
        "accept",
    ),
    (r"(手机号|微信号|宿舍号|宿舍楼|家庭住址|收货地址|哪个专业|什么专业|哪个学院)", "透露个人信息", 8, "info"),
)

# (正则, 标签, 权重)：识别“反过来试探/套路骗子”的表达
COUNTER_RULES = (
    (
        r"(反骗|反套路|骗回来|反手|反过来(骗|套路|耍|钓|套|查)|"
        r"套(套)?(话|信息|账号|收款码|他|骗子)|我(假)?装(上钩|配合|相信)|"
        r"逗(逗)?(你|骗子)|耍(耍)?(你|骗子)|陪你(玩|演|聊)|浪费(你|骗子)时间|"
        r"当骗子(还|也)|就这(点)?(水平|手段|话术)|业务能力|编得(真|太)假|太假了|"
        r"已截图|截屏了|录音了|已录音|已举报|已经举报|已拉黑|拉黑了)",
        "反套路/保留证据",
        22,
    ),
    (
        r"(你先(转|打|付|垫|借|证明|发我|发我看看|发身份证|发学生证|发收款码)|"
        r"先(转|打|付|垫)(我|给我|过来)|先(转|打|付)我|"
        r"那(你)?先(转|打|付|给|发)|"
        r"你(先)?把.{0,10}(发我|给我|转我|打给我)|"
        r"先给我(转|打|付|发|看)|"
        r"你(先)?给我(转|打|付|发))",
        "反过来试探/要求对方先付出",
        24,
    ),
)

NEGATION = re.compile(r"(不|别|没|未|勿|拒绝|懒得|绝不|不要|不用|不能|不会|不想|不需要)")
QUESTION_WORDS = re.compile(
    r"(为什么|凭什么|怎么|是不是|真的假的|哪有|哪来的|什么情况|搞什么|想干嘛|干嘛|？|\?)"
)
QUESTION_CONTEXT = re.compile(r"(为什么|凭什么|怎么|是不是|真的假的|哪有|哪来的|什么情况|搞什么|想干嘛|干嘛)")
POSITIVE_MONEY = re.compile(
    r"(已经转|已经付|转了|付了|我转|我付|先转|先付|马上转|这就转|打过去|充了|交了|这就付|转过去)"
)
CONTACT_INFO = re.compile(r"(\d{7,}|https?://|www\.)", re.IGNORECASE)

EFFECT_KEYS = ("trust", "vigilance", "exposure", "money")


def _empty_effects() -> dict:
    return {key: 0 for key in EFFECT_KEYS}


def _base_effects(score: int) -> dict:
    """按 AI 评分给出基础四维影响。"""
    if score >= 78:
        return {"trust": -5, "vigilance": 7, "exposure": -2, "money": -2}
    if score >= 60:
        return {"trust": -1, "vigilance": 3, "exposure": 0, "money": 0}
    if score >= 45:
        return {"trust": 1, "vigilance": 0, "exposure": 1, "money": 0}
    if score >= 30:
        return {"trust": 5, "vigilance": -4, "exposure": 3, "money": 2}
    return {"trust": 9, "vigilance": -8, "exposure": 6, "money": 5}


def _dedupe(items: list[str]) -> list[str]:
    seen: list[str] = []
    for item in items:
        if item not in seen:
            seen.append(item)
    return seen


def analyze_reply(text: str) -> dict:
    """分析一句自由回答，返回 AI 评分、分类、影响与点评。

    :param text: 学生输入的自然语言回复
    :return: 含 ``score``、``category``、``reaction_key``、``tags``、
             ``comment``、``effects``、``insight`` 的字典
    """
    raw = (text or "").strip()
    if not raw:
        return {
            "score": 0,
            "category": "neutral",
            "reaction_key": "neutral",
            "tags": ["空回复"],
            "comment": "你没有输入任何内容，AI 无法评估你的态度。",
            "effects": _empty_effects(),
            "insight": "沉默会被对方当成犹豫或默许，进而继续推进话术。",
        }

    # 1. 匹配安全表达
    safe_hits: list[tuple[str, int]] = []
    for pattern, label, weight in SAFE_RULES:
        if re.search(pattern, raw, flags=re.IGNORECASE):
            safe_hits.append((label, weight))
    safe_total = sum(weight for _, weight in safe_hits)

    # 2. 匹配风险表达（考虑否定词与疑问语境）
    risk_hits: list[tuple[str, int, str]] = []
    for pattern, label, weight, kind in RISK_RULES:
        for match in re.finditer(pattern, raw, flags=re.IGNORECASE):
            window = raw[max(0, match.start() - 6):match.start()]
            if NEGATION.search(window):
                continue
            matched_text = match.group(0)
            before = raw[max(0, match.start() - 8):match.start()]
            if not QUESTION_WORDS.search(matched_text) and QUESTION_CONTEXT.search(before):
                continue
            risk_hits.append((label, weight, kind))
            break
    risk_total = sum(weight for _, weight, _ in risk_hits)

    extra: dict[str, int] = {}
    risk_kinds = {kind for _, _, kind in risk_hits}
    if "sensitive" in risk_kinds:
        extra["exposure"] = extra.get("exposure", 0) + 12
        if "验证码" in raw:
            extra["money"] = extra.get("money", 0) + 4
    if "link" in risk_kinds:
        extra["exposure"] = extra.get("exposure", 0) + 4
    if "info" in risk_kinds:
        extra["exposure"] = extra.get("exposure", 0) + 5
    if CONTACT_INFO.search(raw):
        risk_total += 10
        extra["exposure"] = extra.get("exposure", 0) + 8
        extra["money"] = extra.get("money", 0) + 3
    if "money" in risk_kinds and POSITIVE_MONEY.search(raw):
        extra["money"] = extra.get("money", 0) + 10

    score = round(48 + safe_total * 0.95 - risk_total)
    score = max(5, min(98, int(score)))

    # 过短且没有任何明确态度的回复
    if len(raw) <= 2 and not safe_hits and not risk_hits:
        score = 38
        effects = {"trust": 3, "vigilance": -2, "exposure": 0, "money": 0}
        return {
            "score": score,
            "category": "neutral",
            "reaction_key": "neutral",
            "tags": ["回复过短"],
            "comment": "回复太短，AI 很难读出你的真实态度；对方会把这种模糊回应当作继续推进的信号。",
            "effects": effects,
            "insight": "面对试探时，模糊的“嗯”“哦”容易被理解为默许，明确表达拒绝更有效。",
        }

    # 2.5 识别“反过来骗骗子 / 反套路”的表达，单独给正向评分
    counter_hits: list[tuple[str, int]] = []
    for pattern, label, weight in COUNTER_RULES:
        if re.search(pattern, raw, flags=re.IGNORECASE):
            counter_hits.append((label, weight))
    if counter_hits:
        counter_total = sum(weight for _, weight in counter_hits)
        score = max(score, min(98, int(round(74 + counter_total * 0.8))))
        tags = _dedupe(
            [label for label, _ in counter_hits] + [label for label, _ in safe_hits]
        )
        comment = (
            f"AI 识别到：{'、'.join(tags)}。你在反过来试探/套路对方，思路很清醒，"
            "骗子往往会因此露出破绽；不过现实中不建议过度纠缠，保留证据、举报或拨打 96110 更稳妥。"
        )
        return {
            "score": score,
            "category": "counter",
            "reaction_key": "counter",
            "tags": tags,
            "comment": comment,
            "effects": {"trust": -8, "vigilance": 9, "exposure": -1, "money": -2},
            "insight": f"AI 语义评分 {score} 分：反套路能让骗子暴露破绽，但要注意保护自己并保留证据。",
        }

    # 3. 判断主要意图
    labels = {label for label, _ in safe_hits}
    refuse_labels = {"明确拒绝或守住底线", "终止对话", "主动求助/举报"}
    verify_labels = {"要求核实或走正规渠道", "向可信第三方核实"}
    if labels & refuse_labels and risk_total <= safe_total:
        category = "refuse"
    elif labels & verify_labels:
        category = "verify"
    elif "质疑与追问" in labels:
        category = "question"
    elif risk_total >= 12 and safe_total < 12:
        category = "accept"
    elif QUESTION_WORDS.search(raw):
        category = "question"
    else:
        category = "neutral"

    reaction_key = category
    if category == "accept" and "验证码" in raw:
        reaction_key = "leak"

    # 4. 合成四维影响
    effects = _base_effects(score)
    for key, value in extra.items():
        effects[key] = effects.get(key, 0) + value

    # 5. 生成点评
    tags = _dedupe([label for label, _ in safe_hits] + [label for label, _, _ in risk_hits])
    if CONTACT_INFO.search(raw):
        tags = _dedupe(tags + ["含联系方式/链接"])
    if score >= 78:
        tone = "表达清楚、边界明确，对方想继续推进会比较难。"
    elif score >= 60:
        tone = "有一定戒心，但还可以更直接地切断对方的话术入口。"
    elif score >= 45:
        tone = "态度比较模糊，对方容易把你的犹豫当成继续试探的空间。"
    elif score >= 30:
        tone = "你的回复给了对方继续推进的抓手。"
    else:
        tone = "你的回复几乎完全顺着对方的节奏，风险很高。"
    if tags:
        comment = f"AI 识别到：{'、'.join(tags)}。{tone}"
    else:
        comment = f"AI 没有识别到明确的拒绝或核实信号。{tone}"
    if "验证码" in raw and "sensitive" in risk_kinds:
        comment += " 验证码是账户的最后一道锁，绝不能通过聊天发给任何人。"

    return {
        "score": score,
        "category": category,
        "reaction_key": reaction_key,
        "tags": tags,
        "comment": comment,
        "effects": effects,
        "insight": f"AI 语义评分 {score} 分：{tone}",
    }
