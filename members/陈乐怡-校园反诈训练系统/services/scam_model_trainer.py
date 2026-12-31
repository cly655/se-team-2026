"""本地反诈话术分类模型训练器：TF-IDF 字符 n-gram + ComplementNB。

仅训练阶段使用 scikit-learn；训练完成后导出 JSON，运行时由
``services.scam_detection_service`` 用纯 Python 推理。
"""
from __future__ import annotations

import json
import os
import random
import re
from datetime import datetime

from challenge_data import CHALLENGES
from scenario_data import SCENARIOS

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
DEFAULT_MODEL_PATH = os.environ.get(
    "SCAM_MODEL_PATH", os.path.join(ROOT, "models", "scam_model.json")
)
SEED = 42

CLASSES = [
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
    "正常消息",
]

TYPE_MAP = {
    "刷单返利": "刷单返利",
    "冒充客服": "冒充客服",
    "冒充公检法": "冒充公检法",
    "校园贷": "虚假贷款",
    "虚假贷款": "虚假贷款",
    "虚假交易": "虚假交易/购物",
    "虚假购物": "虚假交易/购物",
    "游戏交易": "虚假交易/购物",
    "虚假票务": "虚假交易/购物",
    "情感投资": "情感投资",
    "冒充熟人": "冒充熟人",
    "虚假中奖": "虚假中奖",
    "虚假兼职": "虚假兼职",
    "资助诈骗": "资助诈骗",
    "冒充教务": "资助诈骗",
}

SLOTS = {
    "num": ["300", "500", "98", "2000", "8600", "15000", "128", "39"],
    "name": ["小王", "同学", "客服小李", "张老师", "陈警官", "客服专员"],
    "app": ["理赔助手", "某交易平台", "刷单平台", "贷款APP", "内部投资平台"],
}

TEMPLATES = {
    "刷单返利": [
        "高薪兼职日赚{num}元，动动手指就能赚钱，学生党优先，添加客服领取任务。",
        "关注公众号点赞视频一单返利{num}元，先垫付本金，完成后本金佣金一起返。",
        "你的三连单卡单了，需要再补{num}元激活订单，激活后全部返还。",
        "群里姐妹都晒到账截图了，你先做一单试试，任务加码佣金更高。",
        "兼职刷单先做任务后结算，动动手指日入过百，群友晒单真实可靠。",
        "点赞评论关注就能领红包，完成连单任务返利更高，需先垫付商品款。",
        "系统提示任务未完成，需补单才能提现，财务说再转一笔就全部返还。",
        "招募淘宝刷手，自备本金拍下商品，确认收货后本金佣金秒到账。",
    ],
    "冒充客服": [
        "您好，我是官方客服，您的快递破损可以三倍理赔，请下载{app}并开启屏幕共享。",
        "您购买的商品有质量问题，我们将为您办理退款，请提供银行卡号和短信验证码。",
        "您的账户被误开通了会员，需要把备用金转到指定账户验证后才能关闭。",
        "客服提醒：您的订单异常，需要先激活微粒贷额度验证流水，验证完原路退回。",
        "我是平台售后客服，检测到您误开通了年度会员，不取消每月自动扣费。",
        "快递丢失我们双倍赔偿，请添加理赔专员微信，提供收款码和验证码。",
        "商品甲醛超标可申请三倍赔付，请下载理赔软件并开启屏幕共享验证。",
        "您的订单物流异常，需要先缴纳保证金解冻退款通道，否则无法退款。",
    ],
    "冒充公检法": [
        "我是公安局陈警官，您涉嫌一起洗钱案件，请配合调查并把资金转入安全账户。",
        "检察院通知：您的身份信息被冒用，需要将名下存款转入清算账户自证清白。",
        "这是机密案件，不得告诉任何人，请下载会议软件共享屏幕接受远程询问。",
        "法院传票已下发，如果不在今天处理，将冻结您的银行卡并追究法律责任。",
        "这里是市公安局刑侦支队，您的身份证涉嫌非法洗钱，请立刻配合调查。",
        "最高人民检察院通知：请将资金转入国家安全账户进行资金清查。",
        "案件涉密不能告诉家人，请到酒店开房接受电话询问并共享屏幕。",
        "您的银行卡已被列为涉案账户，不转保证金将立即被冻结并逮捕。",
    ],
    "虚假贷款": [
        "大学生专享低息贷款，不看征信秒下款，最高可借{num}元，先交包装费即可放款。",
        "您的贷款已审批通过，但银行卡号填错导致资金冻结，需交{num}元解冻金。",
        "财务提示：需要先转{num}元验证还款能力，验证完贷款和保证金一起到账。",
        "注销校园贷否则影响征信，请按指引借款转入清算账户，我们帮您修复征信。",
        "无抵押免担保，凭学生证就能借5000元，当天到账，不看征信。",
        "贷款额度已批，提现时卡号填写错误被冻结，需缴纳解冻费才能放款。",
        "注销校园贷否则影响考公考研，按客服指引把额度提现转入指定账户。",
        "低息学生贷只需先交包装费，交完马上放款，不交就取消额度。",
    ],
    "虚假交易/购物": [
        "毕业学姐急出二手相机，九成新只要半价，先付{num}元定金我给你留着。",
        "演唱会门票内部渠道代拍，先付定金锁定名额，错过今天就没有了。",
        "平台高价回收游戏账号，你的账号能卖{num}元，但提现需要先充激活保证金。",
        "低价出限定皮肤，学生价私下交易，先付款再发货，不支持平台担保。",
        "二手平台低价出售九成新手机，学生党福利，先付定金锁定。",
        "演唱会内场票内部渠道代拍，先交定金和加急费，保证有票。",
        "游戏账号高价回收，平台余额已到账，充值激活保证金即可提现。",
        "低价点券限时出售，学生内部价，先转账后发券，不支持平台交易。",
    ],
    "情感投资": [
        "最近在做一个稳赚不赔的投资平台，我表姐也在投，你先小额试水试试。",
        "我们的感情你还信不过吗？再追加一笔就能提现了，我陪你一起投。",
        "平台显示你收益不错，但需要先交{num}元保证金才能提现，我帮你垫一部分。",
        "每天关心你、陪你聊天，就是想带你一起赚钱，错过这波行情要等半年。",
        "我在海外做金融，发现一个内部投资漏洞，稳赚不赔，带你一起。",
        "刚开始我也怕，你先投500试试，我陪你一起，收益马上到账。",
        "平台提示需要交税费才能提现，你再追加一点，我们一起把钱拿出来。",
        "网友每天嘘寒问暖，推荐内部投资APP，先小额返利后鼓励加大投入。",
    ],
    "冒充熟人": [
        "在吗？我手机坏了不方便接电话，能不能先借我{num}元应个急，明天还你。",
        "我是你高中同桌，微信换号了，先用语音给你发消息，帮我转一下钱。",
        "医院要交手术押金，我实在借不到了，你再帮我最后一次，钱打到新卡号。",
        "能不能用你的身份信息帮我网贷一笔？额度我明天就还上，真的求你了。",
        "我是你室友，手机没电了，帮我给这个账号转200元交话费。",
        "老同学，我遇到急事不方便接电话，先借我3000，明天一定还。",
        "我的微信号换了，这是新号，帮我转笔钱，语音不方便发。",
        "我在医院交押金差钱，别告诉我家里人，用你的网贷帮我周转。",
    ],
    "虚假中奖": [
        "恭喜你在粉丝群抽中新款手机和签名专辑，领奖需要先付{num}元邮费。",
        "您已被抽中幸运观众，请先缴纳税费{num}元，奖品马上安排发货。",
        "领奖前需要交保证金证明不是机器人，验证完马上退，不交就作废。",
        "最后十分钟！再转{num}元就能把奖品和之前费用一起退给你。",
        "恭喜您成为幸运用户，抽中笔记本电脑，请支付邮费领奖。",
        "粉丝回馈抽奖中奖名单公布，你中了签名照，先交税点领取。",
        "直播抽奖恭喜中奖，联系客服登记，交保证金证明不是机器人。",
        "综艺活动您被抽中二等奖，奖品需先缴个人所得税和手续费。",
    ],
    "虚假兼职": [
        "零基础配音兼职，先学后付，学会接单再还款，动动嘴就能日入过百。",
        "招募线上打字员，无需经验日结工资，先交培训费和服装费{num}元。",
        "高薪兼职名额有限，先交押金保留名额，做满三单全额退还。",
        "兼职刷好评轻松赚钱，只要先垫付一点本金，马上返现。",
        "零基础兼职配音，先学后付，课程分期付款，学完接单赚钱。",
        "高薪兼职日结，无需经验，在家可做，先交服装费和押金。",
        "招募短视频点赞员，轻松日入200，任务前需垫付小额本金。",
        "兼职模特卡拍摄，先交资料费和包装费，承诺很快接单回本。",
    ],
    "资助诈骗": [
        "同学你好，我是教务处张老师，你有一笔助学金可以补录，需要先交材料费。",
        "奖学金名额只剩最后几个，今天先交{num}元保证金才能出名单，要保密。",
        "财务说补贴已经审批通过，请把银行卡号、密码和短信验证码发我激活。",
        "我是辅导员，助学金发放需要绑定银行卡，请把验证码发给我，名额有限。",
        "我是教务处老师，你有一笔助学金漏发，需要提供银行卡号激活。",
        "国家奖学金补录名额有限，先交材料费保证金，不要告诉同学。",
        "资助中心通知：助学金发放需要绑定家长银行卡，请提供验证码。",
        "我是辅导员，学校补贴今天截止，先转手续费我给你加急办理。",
    ],
    "正常消息": [
        "明天上午八点在教室开班会，记得带上笔记本，不要迟到。",
        "社团活动改到周五晚上七点，地点在大学生活动中心，欢迎大家参加。",
        "您的快递已到菜鸟驿站，请凭取件码及时领取。",
        "食堂二楼新开了麻辣烫窗口，中午一起去尝尝吗？",
        "图书馆周末正常开放，考试周延长到晚上十点闭馆。",
        "课程调课通知：本周四的算法课调到周三下午，请同学们查收。",
        "辅导员发来就业讲座报名链接，感兴趣的同学可以报名参加。",
        "你今天体育课别忘了带运动鞋，操场集合。",
        "宿舍查寝时间调整到晚上九点，请大家保持卫生。",
        "校园卡充值成功，余额已到账，可在食堂和图书馆正常使用。",
        "小组作业我们周六下午讨论一下吧，我把资料发到群里。",
        "今天天气降温，出门记得多穿一件外套，注意保暖。",
        "下午三点在图书馆门口集合，一起去自习。",
        "这是老师发的课件，我已经上传到班级群文件了。",
        "校园网今晚维护，可能会短暂断网，请提前保存资料。",
        "篮球赛周六下午开打，有空来操场给我们加油。",
        "宿管阿姨提醒：明天上午检查宿舍卫生，请提前整理。",
        "学生会招新面试地点在实验楼302，请准时参加。",
        "快递站营业时间改为早上八点到晚上八点。",
        "这次期中考试范围是前三章，老师已经划了重点。",
    ],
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


def _fill(template: str, rng: random.Random) -> str:
    text = template
    for key, values in SLOTS.items():
        while "{" + key + "}" in text:
            text = text.replace("{" + key + "}", rng.choice(values), 1)
    return text


def collect_samples(extra_samples=None, seed: int = SEED, rng: random.Random | None = None) -> list[tuple[str, str]]:
    """收集剧本真实话术 + 模板合成样本 + 额外情报样本，去重后返回。"""
    if rng is None:
        rng = random.Random(seed)
    samples: list[tuple[str, str]] = []
    for scenario in SCENARIOS:
        label = TYPE_MAP.get(scenario["fraud_type"])
        if not label:
            continue
        samples.append((scenario["title"] + "。" + scenario["description"], label))
        for node in scenario.get("nodes", []):
            for line in re.split(r"[\n。！？!?]", node.get("content", "")):
                line = line.strip()
                if len(line) >= 8:
                    samples.append((line, label))
    for challenge in CHALLENGES:
        label = TYPE_MAP.get(challenge["fraud_type"])
        if not label:
            continue
        samples.append((challenge["title"] + "。" + challenge.get("tagline", ""), label))
        for turn in challenge.get("turns", []):
            texts = [turn.get("message", "")]
            texts += [item.get("text", "") for item in turn.get("message_by_flag", [])]
            trust = turn.get("message_by_trust") or {}
            texts += [trust.get("high", ""), trust.get("low", "")]
            for text in texts:
                for line in re.split(r"[\n。！？!?]", text or ""):
                    line = line.strip()
                    if len(line) >= 8:
                        samples.append((line, label))
    for label, templates in TEMPLATES.items():
        rounds = 4 if label != "正常消息" else 5
        for _ in range(rounds):
            for template in templates:
                samples.append((_fill(template, rng), label))
    for item in extra_samples or []:
        try:
            text, label = item
        except (TypeError, ValueError):
            continue
        text = (text or "").strip()
        label = (label or "").strip()
        if text and label in CLASSES:
            samples.append((text, label))

    unique: dict[tuple[str, str], tuple[str, str]] = {}
    for text, label in samples:
        key = (label, normalize(text))
        if key not in unique:
            unique[key] = (text, label)
    return list(unique.values())


def _fit_pipeline(texts, labels):
    from sklearn.feature_extraction.text import TfidfVectorizer
    from sklearn.naive_bayes import ComplementNB

    vectorizer = TfidfVectorizer(
        analyzer="char",
        ngram_range=(1, 3),
        min_df=1,
        max_features=4000,
        sublinear_tf=True,
        norm="l2",
    )
    matrix = vectorizer.fit_transform(texts)
    clf = ComplementNB(alpha=0.3)
    clf.fit(matrix, labels)
    return vectorizer, clf


def train_model(
    extra_samples=None,
    seed: int = SEED,
    version: int = 1,
    note: str = "",
    max_features: int = 4000,
) -> dict:
    """训练并返回模型字典（不写文件）。extra_samples 为 [(text, label)]。"""
    from sklearn.metrics import accuracy_score, f1_score
    from sklearn.model_selection import train_test_split

    rng = random.Random(seed)
    samples = collect_samples(extra_samples=extra_samples, seed=seed, rng=rng)
    by_class: dict[str, list[str]] = {label: [] for label in CLASSES}
    for text, label in samples:
        by_class[label].append(text)
    ordered_train: list[str] = []
    ordered_train_labels: list[str] = []
    ordered_test: list[str] = []
    ordered_test_labels: list[str] = []
    for label in CLASSES:
        items = by_class[label][:]
        rng.shuffle(items)
        cut = max(1, int(len(items) * 0.8))
        for text in items[:cut]:
            ordered_train.append(text)
            ordered_train_labels.append(label)
        for text in items[cut:]:
            ordered_test.append(text)
            ordered_test_labels.append(label)
    all_norm = [normalize(text) for text in ordered_train + ordered_test]
    all_labels = ordered_train_labels + ordered_test_labels
    train_texts, test_texts, train_labels, test_labels = train_test_split(
        all_norm, all_labels, test_size=0.2, random_state=seed, stratify=all_labels
    )
    vectorizer_eval, clf_eval = _fit_pipeline(train_texts, train_labels)
    pred = clf_eval.predict(vectorizer_eval.transform(test_texts))
    accuracy = float(accuracy_score(test_labels, pred))
    macro_f1 = float(f1_score(test_labels, pred, average="macro"))

    vectorizer, clf = _fit_pipeline(all_norm, all_labels)
    classes = [str(name) for name in clf.classes_]
    vocab = {str(gram): int(idx) for gram, idx in vectorizer.vocabulary_.items()}
    idf = [round(float(v), 4) for v in vectorizer.idf_]
    weights = [[round(float(v), 4) for v in row] for row in clf.feature_log_prob_.tolist()]
    bias = [round(float(v), 4) for v in clf.class_log_prior_.tolist()]
    return {
        "version": int(version),
        "trained_at": datetime.now().strftime("%Y-%m-%d %H:%M:%S"),
        "classes": classes,
        "vocab": vocab,
        "idf": idf,
        "weights": weights,
        "bias": bias,
        "metrics": {
            "train_samples": len(train_texts),
            "test_samples": len(test_texts),
            "total_samples": len(all_norm),
            "intel_samples": len(extra_samples or []),
            "accuracy": round(accuracy, 4),
            "macro_f1": round(macro_f1, 4),
            "features": len(vocab),
            "classes": len(classes),
        },
        "note": note,
    }


def export_model(model: dict, out_path: str = DEFAULT_MODEL_PATH) -> str:
    os.makedirs(os.path.dirname(os.path.abspath(out_path)), exist_ok=True)
    with open(out_path, "w", encoding="utf-8") as fh:
        json.dump(model, fh, ensure_ascii=False)
    return out_path


def main(out_path: str = DEFAULT_MODEL_PATH) -> dict:
    model = train_model()
    export_model(model, out_path)
    samples = collect_samples()
    counts: dict[str, int] = {}
    for _text, label in samples:
        counts[label] = counts.get(label, 0) + 1
    print("MODEL", out_path)
    print("SAMPLES", {label: counts.get(label, 0) for label in CLASSES})
    print("METRICS", model["metrics"])
    return model
