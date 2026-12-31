"""初始化数据：演示账号、情景剧本、反诈知识库。"""
import json

from werkzeug.security import generate_password_hash

from quiz_data import QUIZ_BANK
from scenario_data import SCENARIOS

KNOWLEDGE = [
    ("刷单返利诈骗", "高发类型", "刷单本身是违法行为。骗子通常以“小额返利”建立信任，再诱导大额垫付。牢记：凡是要求先垫付资金的兼职都是诈骗。"),
    ("冒充客服退款诈骗", "高发类型", "正规平台退款会原路返回，不需要下载陌生APP、不需要屏幕共享、不需要提供验证码，更不会要求先交保证金。"),
    ("冒充公检法诈骗", "高发类型", "公检法机关不会通过电话、QQ、微信办案，不会要求“保密”，也不存在“安全账户”。遇到此类来电，直接挂断并拨打110。"),
    ("注销校园贷诈骗", "高发类型", "征信记录由中国人民银行征信中心统一管理，不会因“未注销校园贷”而受影响。凡是要求借款转入“清算账户”的都是诈骗。"),
    ("杀猪盘（网络交友投资）", "高发类型", "骗子通过婚恋、交友软件建立感情，再诱导受害人在虚假平台投资、赌博。涉及转账、投资、博彩的“网恋对象”都要高度警惕。"),
    ("游戏账号交易诈骗", "校园周边", "低价充值、私下交易、脱离平台担保是游戏交易诈骗的常见套路。交易应选择官方或正规第三方平台，不轻信“客服”私下退款。"),
    ("助学金、奖学金诈骗", "校园周边", "冒充老师、资助中心工作人员，以发放助学金、奖学金为由索要银行卡号、验证码或收取手续费。遇到此类情况，先向辅导员当面核实。"),
    ("个人信息保护", "基础防护", "不随意填写来历不明的问卷，不授权无关APP读取通讯录、短信和位置，不向陌生人透露身份证号、银行卡号、验证码。"),
]

QUIZ_QUESTIONS = [
    (
        "刷单返利",
        "兼职刷单时，对方要求先垫付98元，承诺返还128元。正确做法是？",
        "先垫付试试，反正金额不大",
        "拒绝并举报，刷单本身就是违法行为",
        "先做一单，拿到返利后再报警",
        "叫上同学一起做，分摊风险",
        "B",
        "所有要求先垫付的兼职都高度可疑，刷单本身也违法。小额返利只是诱饵。",
    ),
    (
        "冒充客服",
        "自称电商客服称商品有质量问题可三倍赔付，要求下载陌生APP并共享屏幕。你应该？",
        "按对方要求下载并共享屏幕",
        "挂断电话，通过官方APP联系客服核实",
        "把银行卡号和验证码发给对方",
        "先共享屏幕看看对方怎么说",
        "B",
        "正规退款原路返回，不需要下载陌生APP、共享屏幕或提供验证码。",
    ),
    (
        "冒充公检法",
        "自称警察的人称你涉嫌洗钱，要求把资金转入“安全账户”自证清白。正确做法是？",
        "按对方要求转账",
        "严格保密，不告诉任何人",
        "挂断电话并拨打110核实",
        "先转一小笔试试",
        "C",
        "公检法不会电话办案，也不存在“安全账户”。挂断并拨打110是最稳妥的做法。",
    ),
    (
        "校园贷",
        "自称银保监会工作人员称你的校园贷账户未注销会影响征信，要求借款转入“清算账户”。你应该？",
        "按对方指引借款并转账",
        "拒绝操作，停止联系并报警",
        "只转200元手续费",
        "提供身份证号和验证码",
        "B",
        "征信不会因“未注销校园贷”受影响，凡是要求借款转账的都是诈骗。",
    ),
    (
        "验证码",
        "陌生人索要你的短信验证码，称用于退款验证。你会？",
        "直接提供验证码",
        "绝不提供，验证码是账户最后一道防线",
        "只提供前三位",
        "截图发给对方",
        "B",
        "验证码等同于账户钥匙，任何情况下都不要告诉陌生人。",
    ),
    (
        "反诈专线",
        "96110是什么电话？",
        "快递客服电话",
        "银行客服电话",
        "全国反诈劝阻专线",
        "推销电话",
        "C",
        "96110是全国反诈劝阻专线，接到该号码来电应认真接听。",
    ),
    (
        "杀猪盘",
        "网恋对象推荐一个“稳赚不赔”的投资平台，你会？",
        "小额投入试试",
        "拒绝并保持警惕",
        "把全部积蓄投入",
        "拉同学一起投资",
        "B",
        "网恋+投资是杀猪盘的典型组合，所谓“稳赚不赔”都是骗局。",
    ),
    (
        "游戏交易",
        "有人在游戏外低价卖装备，要求微信私下转账。你会？",
        "直接微信转账",
        "先付定金",
        "走官方或正规第三方交易平台",
        "让对方先发货",
        "C",
        "脱离平台担保的私下交易风险极高，应选择官方或正规第三方平台。",
    ),
    (
        "助学金",
        "自称老师的人加你微信，称发放助学金需提供银行卡号和验证码。你会？",
        "按要求提供",
        "当面或电话向辅导员核实",
        "先发验证码",
        "转发给同学一起领",
        "B",
        "助学金发放不会索要验证码，遇到此类情况先向辅导员核实。",
    ),
    (
        "屏幕共享",
        "开启屏幕共享的最大风险是什么？",
        "手机发热",
        "泄露验证码、银行卡号和账户操作",
        "网速变慢",
        "无法拍照",
        "B",
        "屏幕共享会让对方看到你的全部操作，包括验证码和银行卡信息。",
    ),
    (
        "个人信息",
        "来历不明的问卷要求填写身份证号和银行卡号，你会？",
        "不填写，直接关闭",
        "只填身份证号",
        "只填银行卡号",
        "全部填写",
        "A",
        "来历不明的问卷可能用于收集个人信息，身份证号和银行卡号绝不能随意填写。",
    ),
    (
        "冒充熟人",
        "微信好友突然借钱，称着急用。你会？",
        "立即转账",
        "通过电话或当面核实身份",
        "先转一半",
        "发个红包表示支持",
        "B",
        "社交账号可能被盗，涉及转账必须通过电话或当面核实。",
    ),
    (
        "虚假购物",
        "看到超低价手机，卖家要求脱离平台私下转账。你会？",
        "立即转账",
        "坚持在平台内交易",
        "先付定金",
        "找朋友一起买",
        "B",
        "脱离平台交易失去担保，超低价往往是诱饵。",
    ),
    (
        "被骗处置",
        "发现自己被骗后，第一步应该？",
        "立即报警并保留聊天、转账证据",
        "删除聊天记录",
        "继续联系骗子要求退款",
        "自认倒霉不声张",
        "A",
        "被骗后应第一时间报警，并保存聊天记录、转账凭证等证据。",
    ),
    (
        "刷单返利",
        "刷单返利行为本身是否违法？",
        "不违法",
        "违法",
        "看金额大小",
        "看平台规定",
        "B",
        "刷单属于违法行为，参与刷单还可能承担法律责任。",
    ),
]

ANNOUNCEMENTS = [
    ("新生反诈训练营开放", "2026 级新生反诈情景训练已开放，完成 3 个情景即可在“成就徽章”页面查看学习证书领取资格。"),
    ("12 月反诈主题月", "本月主题为“刷单返利与冒充客服”，建议先完成对应情景，再参加知识测验巩固。"),
    ("96110 提醒", "接到 96110 来电请及时接听；如遇可疑情况，可拨打 110 或向辅导员、保卫处求助。"),
]


def seed_users(db) -> None:
    """写入演示账号（幂等）。"""
    users = [
        ("admin", "Admin@123", "系统管理员", "admin", None),
        ("teacher01", "Teacher@123", "王老师", "teacher", "网络空间安全2024级1班"),
        ("student01", "Student@123", "李同学", "student", "网络空间安全2024级1班"),
        ("2024102099", "Student@123", "陈乐怡", "student", "网络空间安全2024级1班"),
        ("teacher02", "Teacher@123", "赵老师", "teacher", "1班"),
        ("teacher03", "Teacher@123", "钱老师", "teacher", "2班"),
    ]
    for username, password, real_name, role, class_name in users:
        db.execute(
            "INSERT OR IGNORE INTO users (username, password_hash, real_name, role, class_name) "
            "VALUES (?, ?, ?, ?, ?)",
            (username, generate_password_hash(password), real_name, role, class_name),
        )


def seed_classes(db) -> None:
    """为演示教师写入初始班级与班级码（幂等）。"""
    demo_classes = [
        ("网络空间安全2024级1班", "WLAQ01", "teacher01", "网络空间安全专业 2024 级 1 班"),
        ("1班", "BAN101", "teacher02", "反诈训练 1 班"),
        ("2班", "BAN102", "teacher03", "反诈训练 2 班"),
    ]
    for name, code, teacher_username, description in demo_classes:
        teacher = db.execute(
            "SELECT id FROM users WHERE username = ? AND role = 'teacher'",
            (teacher_username,),
        ).fetchone()
        if teacher is None:
            continue
        db.execute(
            "INSERT OR IGNORE INTO classes (name, code, teacher_id, description) "
            "VALUES (?, ?, ?, ?)",
            (name, code, teacher["id"], description),
        )


def seed_scenarios(db) -> None:
    """写入情景剧本（幂等）。"""
    for scenario in SCENARIOS:
        row = db.execute(
            "SELECT id FROM scenarios WHERE code = ?", (scenario["code"],)
        ).fetchone()
        if row:
            continue
        cur = db.execute(
            "INSERT INTO scenarios (code, title, fraud_type, description, difficulty) "
            "VALUES (?, ?, ?, ?, ?)",
            (
                scenario["code"],
                scenario["title"],
                scenario["fraud_type"],
                scenario["description"],
                scenario["difficulty"],
            ),
        )
        scenario_id = cur.lastrowid
        for node in scenario["nodes"]:
            node_cur = db.execute(
                "INSERT INTO scene_nodes (scenario_id, node_key, speaker, content, is_ending, risk_tip) "
                "VALUES (?, ?, ?, ?, ?, ?)",
                (
                    scenario_id,
                    node["key"],
                    node["speaker"],
                    node["content"],
                    node.get("is_ending", 0),
                    node.get("risk_tip"),
                ),
            )
            for option in node["options"]:
                db.execute(
                    "INSERT INTO scene_options (node_id, option_text, score, next_node_key, feedback, is_risky) "
                    "VALUES (?, ?, ?, ?, ?, ?)",
                    (
                        node_cur.lastrowid,
                        option["text"],
                        option["score"],
                        option["next"],
                        option["feedback"],
                        option["risky"],
                    ),
                )


def seed_knowledge(db) -> None:
    """写入反诈知识库（幂等）。"""
    if db.execute("SELECT COUNT(*) AS c FROM knowledge").fetchone()["c"]:
        return
    db.executemany(
        "INSERT INTO knowledge (title, category, content) VALUES (?, ?, ?)",
        KNOWLEDGE,
    )


def seed_quiz(db) -> None:
    """写入知识测验题库（单选 / 多选 / 自由回答，幂等）。"""
    if db.execute("SELECT COUNT(*) AS c FROM quiz_questions").fetchone()["c"]:
        return
    for item in QUIZ_BANK:
        options = item.get("options") or {}
        db.execute(
            "INSERT INTO quiz_questions "
            "(fraud_type, category, question_type, question, option_a, option_b, "
            " option_c, option_d, answer, keywords, analysis, points) "
            "VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)",
            (
                item["fraud_type"],
                item.get("category", "knowledge"),
                item.get("question_type", "single"),
                item["question"],
                options.get("A"),
                options.get("B"),
                options.get("C"),
                options.get("D"),
                item["answer"],
                json.dumps(item.get("keywords", []), ensure_ascii=False),
                item["analysis"],
                item.get("points", 10),
            ),
        )


def seed_announcements(db) -> None:
    """写入公告（幂等）。"""
    if db.execute("SELECT COUNT(*) AS c FROM announcements").fetchone()["c"]:
        return
    db.executemany(
        "INSERT INTO announcements (title, content) VALUES (?, ?)",
        ANNOUNCEMENTS,
    )


def seed_all(db) -> None:
    """执行全部初始化数据。"""
    seed_users(db)
    seed_classes(db)
    seed_scenarios(db)
    seed_knowledge(db)
    seed_quiz(db)
    seed_announcements(db)
