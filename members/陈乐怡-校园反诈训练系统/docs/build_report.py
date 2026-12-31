"""生成《软件工程实验》课程设计报告（实验1-6、8-10）。"""
from __future__ import annotations

import os
import re

from docx.shared import Cm, Pt

from docx_helpers import (
    add_image,
    add_table,
    body,
    bullet,
    code_block,
    cover_page,
    heading,
    note_box,
    page_break,
    setup_document,
)

BASE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
DIA = os.path.join(BASE, "diagrams", "img")
SHOT = os.path.join(BASE, "docs", "screenshots")
OUT = os.path.join(os.path.dirname(BASE), "校园反诈情景模拟与训练系统-软件工程实验报告（1-10）.docx")


def read(relative: str) -> str:
    with open(os.path.join(BASE, relative), encoding="utf-8") as handle:
        return handle.read()


def extract_function(source: str, name: str) -> str:
    pattern = rf"(def {name}\(.*?)(?=\ndef |\nclass |\Z)"
    match = re.search(pattern, source, re.S)
    return match.group(1).rstrip() if match else source


def title_page(doc):
    paragraph = doc.add_paragraph()
    paragraph.alignment = 1
    paragraph.paragraph_format.space_before = Pt(100)
    run = paragraph.add_run("《软件工程实验》课程设计报告")
    from docx_helpers import HEAD_FONT, set_run_font

    set_run_font(run, HEAD_FONT, 26, bold=True)

    subtitle = doc.add_paragraph()
    subtitle.alignment = 1
    subtitle.paragraph_format.space_before = Pt(18)
    run = subtitle.add_run("校园反诈情景模拟与训练系统")
    set_run_font(run, HEAD_FONT, 20, bold=True)

    english = doc.add_paragraph()
    english.alignment = 1
    english.paragraph_format.space_after = Pt(46)
    run = english.add_run("Campus Anti-Fraud Scenario Simulation and Training System（CAFSTS）")
    set_run_font(run, "Times New Roman", 12)

    info = [
        ("学    院", "网络空间安全学院"),
        ("专    业", "网络空间安全"),
        ("学生姓名", "陈乐怡"),
        ("学    号", "2024102099"),
        ("指导教师", "甘文生"),
        ("完成日期", "2026年12月8日"),
    ]
    table = doc.add_table(rows=len(info), cols=2)
    table.alignment = 1
    for index, (label, value) in enumerate(info):
        table.cell(index, 0).width = Cm(3.2)
        table.cell(index, 1).width = Cm(8.0)
        for col, text in enumerate((label, value)):
            cell = table.cell(index, col)
            cell.text = ""
            paragraph = cell.paragraphs[0]
            paragraph.alignment = 2 if col == 0 else 0
            run = paragraph.add_run(text)
            set_run_font(run, "宋体", 12)

    doc.add_paragraph()
    note_box(
        doc,
        "说明：本报告包含实验1-10。实验7《版本控制与团队协作》在个人项目中模拟 2 人协作完成，"
        "真实创建了 dev、feature/quiz、feature/engagement 分支，并完成了一次包含代码冲突的合并。"
        "配套文档包括《软件需求规格说明书》与《需求调研提纲（问卷+访谈）》；"
        "问卷与访谈的正式数据由本人实施后回填。代码仓库为本地 Git 仓库 campus_antifraud，"
        "GitHub 远程仓库地址待推送后填写。",
    )
    page_break(doc)


def experiment_1(doc):
    cover_page(
        doc,
        "课程基础与实验环境搭建",
        1,
        "课程基础与实验环境搭建",
        "2026年9月20日",
    )
    heading(doc, "1.1 实验目的", 2)
    body(doc, "熟悉软件工程课程设计的工具链，理解实验体系与软件开发流程；完成开发环境、版本控制工具和建模工具的安装配置；确定课程设计选题，制定个人实验计划。")

    heading(doc, "1.2 实验环境与工具链", 2)
    body(doc, "本次实验在 Windows 11 环境下完成，主要工具及版本如下表所示。所有工具均通过实际运行命令验证可用。")
    add_table(
        doc,
        ["工具", "版本", "用途", "验证方式"],
        [
            ["Python", "3.13.0", "后端开发语言", "python --version"],
            ["Flask", "3.1.3", "Web 应用框架", "python -c \"import flask\""],
            ["pytest / pytest-cov", "9.2.0 / 7.1.0", "单元测试与覆盖率统计", "python -m pytest --version"],
            ["Git", "2.56.1", "版本控制", "git --version"],
            ["PlantUML", "1.2024.8", "UML 建模与图片导出", "java -jar plantuml.jar -version"],
            ["Java", "17.0.13", "PlantUML 运行环境", "java -version"],
            ["Chrome / Edge", "最新稳定版", "系统功能演示与截图", "浏览器访问 127.0.0.1:5000"],
        ],
        "表1-1 实验工具链",
        widths=[3.0, 3.0, 4.5, 4.8],
    )
    body(doc, "环境中原本未安装 Git，本实验通过 winget 安装了 Git 2.56.1；PlantUML 以 jar 包方式下载，配合已安装的 JDK 17 使用。Python 依赖通过 requirements.txt 统一管理，便于复现实验环境。")

    heading(doc, "1.3 选题背景与系统简介", 2)
    body(doc, "近年来，针对大学生的电信网络诈骗案件持续高发，刷单返利、冒充客服退款、冒充公检法、注销校园贷等骗局不断翻新。传统反诈宣传多以讲座、海报和短视频为主，学生处于被动接收状态，遇到真实话术时仍容易上当。")
    body(doc, "本课题拟开发“校园反诈情景模拟与训练系统”（CAFSTS）。系统以第一人称分支剧情还原真实骗局，让学生在安全环境中经历“被诱导—做选择—看后果”的完整过程，并通过量化评分、答题复盘和班级统计，帮助学校掌握学生的反诈薄弱点。")
    body(doc, "系统的主要用户包括学生、教师/辅导员和系统管理员。学生完成情景训练并查看个人报告；教师查看班级训练统计；管理员维护情景剧本、用户和知识库。")

    heading(doc, "1.4 实验仓库与 Hello World", 2)
    body(doc, "按照实验要求，创建课程设计代码仓库，编写 Hello World 程序并完成首次提交。仓库采用分层结构，后续实验将在同一仓库中持续迭代。")
    code_block(
        doc,
        """campus_antifraud/
├── app.py                 # 应用工厂与错误处理
├── config.py              # 配置
├── db.py                  # SQLite 连接管理
├── schema.sql             # 12 张表的建表脚本
├── seed_data.py           # 账号、4 个情景、8 条知识、15 道测验题、3 条公告
├── hello.py               # 实验1 Hello World
├── services/              # 业务逻辑层（认证、情景、评分、统计、测验、互动、激励）
├── routes/                # 控制层（认证、主页、训练、测验、学习、后台）
├── templates/             # 26 个 Jinja2 页面
├── static/                # CSS / JavaScript
├── tests/                 # 119 项单元测试与集成测试
├── diagrams/              # UML 源文件与导出图片
└── docs/                  # 测试记录、缺陷记录、截图""",
        "代码1-1 项目目录结构",
    )
    code_block(
        doc,
        read("hello.py"),
        "代码1-2 hello.py",
    )
    body(doc, "运行结果如下：")
    code_block(
        doc,
        """PS> python hello.py
Hello, Software Engineering!
校园反诈情景模拟与训练系统（CAFSTS）环境搭建成功。""",
        "代码1-3 Hello World 运行结果",
    )
    body(doc, "仓库的主要提交记录如下（后续文档微调未逐一列出），提交信息采用“类型: 说明”的规范格式。")
    add_table(
        doc,
        ["提交号", "提交信息", "主要内容"],
        [
            ["8cd5100", "chore: 初始化实验仓库并提交 Hello World", "仓库初始化、.gitignore、hello.py"],
            ["58e08a3", "feat: 搭建 Flask 应用工厂与 SQLite 数据层", "应用工厂、配置、建表脚本、初始化数据"],
            ["5227704", "feat: 实现认证、情景训练、评分与统计核心模块", "服务层、路由、页面、样式"],
            ["06d797f", "test: 添加 80 项单元测试与集成测试", "单元测试、集成测试、pytest 配置"],
            ["0483443", "docs: 添加 UML 建模、界面截图与测试记录", "UML 图、截图、测试记录"],
            ["6448e08", "feat: 增加反诈知识测验模块", "题库、判分、测验页面"],
            ["c11953a", "feat: 增加学习互动与激励功能", "历史、错题本、收藏、评价、成就、排行、证书"],
            ["a1af14e", "merge: 合并学习互动功能到 dev", "解决 app/schema/seed 冲突"],
            ["1e892e4", "merge: 发布 v2.0", "dev 合并到 master"],
        ],
        "表1-2 主要 Git 提交记录",
        widths=[2.3, 7.5, 5.5],
    )
    note_box(doc, "GitHub 远程仓库：受课程账号与网络条件限制，当前已完成本地仓库与提交历史，远程地址预留为 https://github.com/<username>/campus-antifraud 。推送命令：git remote add origin <仓库地址>；git push -u origin master。")

    heading(doc, "1.5 实验计划", 2)
    body(doc, "结合课程进度与个人课表，制定如下实验计划。计划以“每周 6-8 小时”为投入基准，预留机动时间处理环境与调试问题。")
    add_table(
        doc,
        ["时间", "阶段", "主要任务", "交付物"],
        [
            ["9.20-9.26", "环境搭建", "安装 Python、Flask、Git、PlantUML；创建仓库；确定选题", "环境清单、Hello World、实验计划"],
            ["9.27-10.13", "需求分析", "设计问卷与访谈提纲；整理功能/非功能需求；撰写 SRS", "需求清单、SRS"],
            ["10.14-10.20", "UML 建模", "绘制学生端、管理端用例图；编写用例描述", "2 张用例图、用例描述"],
            ["10.21-10.27", "概要设计", "三层架构、模块划分、接口定义、依赖图", "架构图、模块表、接口表"],
            ["10.28-11.3", "详细设计", "类图、时序图、E-R 图、表结构、活动图", "类图、时序图、E-R 图"],
            ["11.4-11.10", "编码实现", "实现认证、情景训练、评分、统计、后台模块", "可运行系统、核心代码"],
            ["11.11-11.17", "实验7 团队协作", "创建 dev/feature 分支；模拟双人开发；合并与冲突解决", "分支图、冲突记录、协作规范"],
            ["11.18-11.24", "单元测试", "设计测试用例；运行 pytest；修复缺陷", "测试代码、覆盖率报告"],
            ["11.25-12.1", "集成测试", "接口测试、跨模块流程、缺陷跟踪", "集成测试报告、Issue 记录"],
            ["12.2-12.8", "项目实战", "功能完善、演示截图、答辩准备", "完整系统、实验报告"],
        ],
        "表1-3 实验计划与时间分配",
        widths=[2.6, 2.6, 7.2, 4.2],
        font_size=8.5,
    )
    body(doc, "个人学习目标包括：掌握 Flask 分层开发与 SQLite 数据建模；能够使用 PlantUML 绘制规范 UML 图；掌握 pytest 单元测试与覆盖率分析；形成可复用的需求分析与文档写作方法。")

    heading(doc, "1.6 实验总结", 2)
    body(doc, "本实验完成了工具链安装、仓库初始化、选题确定和计划制定。过程中遇到的主要问题包括：本机未安装 Git，改用 winget 安装；PlantUML 直接输出中文时需指定 UTF-8 编码与中文字体；Flask 3.x 的部分接口与旧教程存在差异。通过查阅官方文档和实际验证，上述问题均已解决，为后续实验打下基础。")
    page_break(doc)


def experiment_2(doc):
    cover_page(
        doc,
        "需求分析",
        2,
        "需求分析",
        "2026年9月22日、9月29日、10月13日",
    )
    heading(doc, "2.1 实验目的", 2)
    body(doc, "掌握需求获取方法，学会定义需求、描述需求；能够通过问卷与访谈整理用户需求，形成无歧义、可验证的需求清单，并按照参考模板撰写《软件需求规格说明书》。")

    heading(doc, "2.2 需求获取方法与调研设计", 2)
    body(doc, "本系统面向校园反诈场景，需求来源包括三类：一是对学生、辅导员和保卫处的问卷与访谈；二是对刷单、冒充客服、冒充公检法、校园贷等公开案例的分析；三是同类反诈学习产品的功能对比。")
    body(doc, "问卷采用线上匿名形式，计划面向本校本科生发放不少于 100 份，覆盖大一至大四不同年级；访谈采用半结构化方式，计划访谈学生 8-10 人、辅导员 2-3 人、保卫处或反诈民警 1-2 人、任课教师 2 人。问卷与访谈提纲见配套文档《需求调研提纲（问卷+访谈）》。")
    add_table(
        doc,
        ["调研对象", "计划样本", "实际发放", "有效回收", "有效率"],
        [
            ["在校学生", "≥100 份", "待回填", "待回填", "待回填"],
            ["辅导员/班主任", "2-3 人", "待回填", "待回填", "—"],
            ["保卫处/反诈民警", "1-2 人", "待回填", "待回填", "—"],
            ["任课教师", "2 人", "待回填", "待回填", "—"],
        ],
        "表2-1 调研样本与回收情况",
        widths=[4.2, 3.2, 3.0, 3.0, 2.2],
    )
    note_box(doc, "说明：截至本报告完成时，问卷与访谈工具已设计完成，正式调研由本人后续实施。表中“待回填”数据将在调研完成后补入；本报告的需求条目先基于课程场景推演、公开案例和预调研假设整理，待正式数据验证。")

    heading(doc, "2.3 用户角色与典型场景", 2)
    add_table(
        doc,
        ["角色", "主要特征", "核心诉求", "使用频率"],
        [
            ["学生", "熟悉手机与 Web，反诈经验差异大", "在低压力环境中练习识别骗局，查看个人薄弱点", "每周 1-2 次"],
            ["教师/辅导员", "负责班级日常管理与安全教育", "了解班级整体反诈水平，定位高风险学生", "每月 1-2 次"],
            ["系统管理员", "负责内容与账号维护", "快速更新情景剧本和知识库，保证系统可用", "按需"],
        ],
        "表2-2 用户角色分析",
        widths=[3.0, 5.0, 5.5, 2.5],
    )
    body(doc, "典型用户故事：①作为一名大一学生，我希望通过类似聊天对话的情景训练，学会识别刷单返利的话术；②作为一名辅导员，我希望看到班级各诈骗类型的平均分，以便安排针对性班会；③作为一名管理员，我希望能够下架过时的情景剧本，而不影响历史训练记录。")

    heading(doc, "2.4 功能需求清单", 2)
    body(doc, "根据调研假设与业务流程，整理功能需求如下。每条需求均给出唯一编号、优先级和可验证的验收标准。")
    add_table(
        doc,
        ["编号", "模块", "需求描述", "优先级", "验收标准"],
        [
            ["FR-AUTH-01", "用户认证", "学生可使用用户名、密码注册账号", "高", "注册成功后可用新账号登录"],
            ["FR-AUTH-02", "用户认证", "用户登录后进入个人首页", "高", "错误密码提示失败，正确密码进入首页"],
            ["FR-AUTH-03", "用户认证", "按学生/教师/管理员分配访问权限", "高", "学生访问后台返回 403"],
            ["FR-SCN-01", "情景剧本", "展示已上架情景的标题、类型、难度和简介", "高", "列表仅显示 status=1 的情景"],
            ["FR-SCN-02", "情景剧本", "查看情景背景、训练规则和开始入口", "高", "点击开始后创建训练记录"],
            ["FR-SCN-03", "情景训练", "以对话形式展示剧情节点和 2-4 个选项", "高", "每次只展示当前节点"],
            ["FR-SCN-04", "情景训练", "选择后给出即时反馈并推进剧情", "高", "反馈与选项配置一致"],
            ["FR-TRN-01", "情景训练", "记录每次训练的选择、得分和风险标记", "高", "training_answers 有对应记录"],
            ["FR-TRN-02", "情景训练", "到达结局节点后自动结算成绩", "高", "成绩为 0-100 的整数"],
            ["FR-TRN-03", "情景训练", "按分数给出优秀/良好/合格/待提升等级", "高", "90 分显示优秀"],
            ["FR-TRN-04", "情景训练", "展示答题复盘和改进建议", "中", "结果页列出每次选择及反馈"],
            ["FR-KNW-01", "知识库", "按分类浏览反诈知识条目", "中", "知识页按分类分组展示"],
            ["FR-STA-01", "统计分析", "学生查看个人训练次数、平均分、最高分", "中", "统计值与数据库记录一致"],
            ["FR-STA-02", "统计分析", "教师查看班级平均分、及格率和学生明细", "中", "教师只能查看本班数据"],
            ["FR-ADM-01", "后台管理", "管理员上架/下架情景剧本", "中", "下架后学生端不可见"],
            ["FR-ADM-02", "后台管理", "管理员查看用户列表", "低", "列表包含角色和班级"],
            ["FR-ADM-03", "后台管理", "管理员新增反诈知识条目", "低", "新增后学生端可见"],
            ["FR-SCN-05", "情景剧本", "按关键词、类型、难度筛选情景", "中", "筛选结果符合条件"],
            ["FR-TRN-05", "训练管理", "查看训练历史并继续未完成训练", "高", "进行中记录可继续，已完成可复盘"],
            ["FR-TRN-06", "训练管理", "汇总高风险选择形成错题本", "中", "错题本展示风险选项与反馈"],
            ["FR-QUIZ-01", "知识测验", "随机抽取 5 道题生成测验", "高", "每次题目不固定，题量正确"],
            ["FR-QUIZ-02", "知识测验", "提交后判分并给出逐题解析", "高", "满分显示 100 分和解析"],
            ["FR-LRN-01", "学习互动", "收藏/取消收藏情景", "中", "收藏列表同步变化"],
            ["FR-LRN-02", "学习互动", "完成训练后对情景评分和评价", "中", "评分 1-5，详情页显示平均分"],
            ["FR-GAM-01", "激励", "根据训练与测验数据解锁成就徽章", "中", "徽章状态与规则一致"],
            ["FR-GAM-02", "激励", "查看班级训练排行榜", "低", "按平均分排序，仅本班可见"],
            ["FR-GAM-03", "激励", "满足条件后生成学习证书", "低", "完成 3 个情景且平均分 ≥80"],
            ["FR-ANN-01", "公告", "学生查看训练营公告", "低", "首页展示最新公告"],
            ["FR-STA-03", "统计分析", "导出个人训练记录 CSV", "低", "下载文件包含全部记录"],
            ["FR-ADM-04", "后台管理", "管理员发布/停用公告", "低", "学生端同步展示"],
            ["FR-ADM-05", "后台管理", "管理员查看情景评价", "低", "评价列表包含评分与内容"],
        ],
        "表2-3 功能需求清单",
        widths=[2.6, 2.4, 5.8, 1.3, 4.0],
        font_size=8.5,
    )

    heading(doc, "2.5 非功能需求", 2)
    add_table(
        doc,
        ["编号", "类别", "需求描述", "验收标准"],
        [
            ["NFR-PERF-01", "性能", "常规页面在校园网环境下 2 秒内完成加载", "95% 请求响应时间 ≤2s"],
            ["NFR-PERF-02", "性能", "支持 50 名学生同时在线训练", "50 并发下无 5xx 错误"],
            ["NFR-SEC-01", "安全", "密码必须加盐哈希存储，不得明文保存", "数据库中无明文密码"],
            ["NFR-SEC-02", "安全", "会话 Cookie 设置 HttpOnly 与 SameSite=Lax", "浏览器开发者工具可验证"],
            ["NFR-SEC-03", "安全", "学生不能访问后台管理接口", "学生访问 /admin/ 返回 403"],
            ["NFR-PRI-01", "隐私", "仅收集姓名、班级等必要信息，不收集身份证号", "数据表字段可核查"],
            ["NFR-USE-01", "易用性", "页面在 1440px 与移动端宽度下均可正常使用", "响应式布局无横向滚动"],
            ["NFR-MAIN-01", "可维护性", "分层清晰，核心业务有单元测试", "语句覆盖率 ≥80%"],
            ["NFR-COMP-01", "兼容性", "支持 Chrome、Edge、Firefox 最新两个版本", "主流浏览器功能一致"],
        ],
        "表2-4 非功能需求",
        widths=[3.2, 2.0, 6.2, 4.2],
        font_size=8.5,
    )

    heading(doc, "2.6 核心业务流程", 2)
    body(doc, "系统核心业务是“选择情景—进入分支剧情—做出决策—结算成绩—查看报告”。学生每次选择都会写入训练答案表，并在到达结局节点时由评分引擎统一结算。训练结束后，学生还可以查看错题本、参加知识测验、解锁成就、参与班级排行并申请学习证书。业务流程如下图所示。")
    add_image(doc, os.path.join(DIA, "activity_training.png"), "图2-1 情景训练业务流程图")

    heading(doc, "2.7 需求规格说明书", 2)
    body(doc, "按照《软件需求规格说明书参考模版》的结构，独立撰写《校园反诈情景模拟与训练系统软件需求规格说明书》。文档包括引言、项目概述、功能需求描述、非功能需求、外部接口、其他需求、需求变更识别、功能列表和附件九部分，详细描述每个功能的业务规则、输入输出、流程与异常处理。")
    body(doc, "需求标识采用“模块缩写+序号”的层次化编号方法，例如 FR-TRN-01 表示训练模块的第 1 条功能需求；需求跟踪粒度到第二层功能点。优先级分为高、中、低三级，高优先级需求在一期实现。")

    heading(doc, "2.8 需求确认", 2)
    add_table(
        doc,
        ["检查项", "检查内容", "结论"],
        [
            ["无歧义", "每条需求使用“可执行动作+对象+结果”描述", "通过"],
            ["可验证", "每条需求均有可操作的验收标准", "通过"],
            ["完整性", "覆盖学生、教师、管理员三类角色", "通过"],
            ["一致性", "需求之间无冲突，术语统一", "通过"],
            ["可追踪", "需求编号可追踪到设计、代码与测试", "通过"],
        ],
        "表2-5 需求确认检查表",
        widths=[2.8, 9.5, 3.2],
    )

    heading(doc, "2.9 实验总结", 2)
    body(doc, "本实验完成了调研方案设计、用户角色分析、功能与非功能需求整理，并形成独立的 SRS。最大的体会是：需求描述必须可验证，例如“系统要安全”无法验收，而“学生访问后台返回 403”可以验收。由于正式问卷与访谈尚未实施，部分需求仍属于假设，后续将根据真实数据调整优先级和功能范围。")
    page_break(doc)


def experiment_3(doc):
    cover_page(doc, "UML建模", 3, "UML建模", "2026年10月20日")
    heading(doc, "3.1 实验目的", 2)
    body(doc, "掌握面向对象分析方法，学会使用 UML 用例图描述系统需求；能够识别参与者、用例及其关系，并编写规范的用例描述。")

    heading(doc, "3.2 建模工具与方法", 2)
    body(doc, "本实验采用 PlantUML 1.2024.8 作为建模工具，使用 Java 17 运行。PlantUML 以文本描述图形，便于版本控制和团队协作；源文件保存在 diagrams/src 目录，导出图片保存在 diagrams/img 目录。")
    code_block(
        doc,
        """java -Dfile.encoding=UTF-8 -jar plantuml.jar -tpng -o diagrams/img diagrams/src/*.puml""",
        "代码3-1 PlantUML 批量导出命令",
    )
    body(doc, "用例图遵循以下规范：参与者置于系统边界之外；用例使用“动词+名词”命名；包含关系箭头指向被包含用例；扩展关系箭头指向基础用例；泛化关系箭头指向父用例。")

    heading(doc, "3.3 学生端用例图", 2)
    body(doc, "学生端覆盖注册登录、浏览与搜索情景、开始/继续训练、做出决策、查看结果、查看统计、学习知识、参加知识测验、查看训练历史与错题本、收藏与评价情景、查看成就徽章、班级排行和学习证书等核心功能。其中训练、测验等关键用例均包含“身份认证”。")
    add_image(doc, os.path.join(DIA, "usecase_student.png"), "图3-1 学生端用例图")

    heading(doc, "3.4 教师与管理端用例图", 2)
    body(doc, "教师主要关注班级训练统计、学生报告和班级排行榜；管理员负责情景剧本、用户账号、知识库、公告和情景评价的维护。管理员管理情景时包含上架/下架操作。")
    add_image(doc, os.path.join(DIA, "usecase_admin.png"), "图3-2 教师与管理端用例图")

    heading(doc, "3.5 用例描述", 2)
    use_cases = [
        (
            "UC-01 开始情景训练",
            [
                ["用例编号", "UC-01"],
                ["用例名称", "开始情景训练"],
                ["参与者", "学生"],
                ["前置条件", "学生已登录，情景处于上架状态且配置了起始节点"],
                ["主流程", "1. 学生进入情景列表；2. 选择情景并查看详情；3. 点击“开始训练”；4. 系统创建状态为 ongoing 的训练记录；5. 跳转到第一个剧情节点。"],
                ["异常流程", "情景不存在或已下架：提示“情景不存在或已下架”；剧情缺少起始节点：提示配置错误。"],
                ["后置条件", "训练记录创建成功，current_node 指向起始节点。"],
            ],
        ),
        (
            "UC-02 提交情景决策",
            [
                ["用例编号", "UC-02"],
                ["用例名称", "提交情景决策"],
                ["参与者", "学生"],
                ["前置条件", "训练记录处于 ongoing 状态，当前节点存在且选项有效"],
                ["主流程", "1. 系统展示当前节点对话与选项；2. 学生选择一个选项；3. 系统校验选项归属；4. 写入训练答案并累加得分；5. 跳转到下一节点；6. 若到达结局节点，结算成绩与等级。"],
                ["异常流程", "选项不属于当前节点：提示“选项无效”；训练已结束：提示“本次训练已结束”；记录不属于当前用户：按记录不存在处理。"],
                ["后置条件", "训练答案写入成功，记录推进到下一节点或结束。"],
            ],
        ),
        (
            "UC-03 查看训练结果",
            [
                ["用例编号", "UC-03"],
                ["用例名称", "查看训练结果"],
                ["参与者", "学生"],
                ["前置条件", "训练已结束且存在答题记录"],
                ["主流程", "1. 学生进入结果页；2. 系统读取训练记录和答题明细；3. 评分引擎计算百分制成绩、等级和建议；4. 展示成绩环、等级、答题复盘和建议。"],
                ["异常流程", "训练未结束或没有答题记录：提示“尚未产生答题记录”并返回首页。"],
                ["后置条件", "学生可查看结果，也可再次训练。"],
            ],
        ),
        (
            "UC-04 管理情景剧本",
            [
                ["用例编号", "UC-04"],
                ["用例名称", "管理情景剧本"],
                ["参与者", "系统管理员"],
                ["前置条件", "管理员已登录"],
                ["主流程", "1. 管理员进入情景管理页；2. 查看情景列表及训练人次；3. 对目标情景执行上架或下架；4. 系统更新 scenarios.status。"],
                ["异常流程", "情景不存在：提示“情景不存在”。"],
                ["后置条件", "情景状态更新，学生端列表同步变化，历史训练记录保留。"],
            ],
        ),
        (
            "UC-05 参加知识测验",
            [
                ["用例编号", "UC-05"],
                ["用例名称", "参加知识测验"],
                ["参与者", "学生"],
                ["前置条件", "学生已登录，题库存在题目"],
                ["主流程", "1. 系统随机抽取 5 道题；2. 学生逐题选择答案；3. 提交后系统判分；4. 保存测验记录；5. 展示得分与逐题解析。"],
                ["异常流程", "题目已失效：提示重新开始；未作答：对应题目按错误处理。"],
                ["后置条件", "测验记录写入 quiz_attempts，学生可查看成绩与解析。"],
            ],
        ),
    ]
    for title, rows in use_cases:
        add_table(doc, ["项目", "内容"], rows, f"表3-{use_cases.index((title, rows)) + 1} {title}", widths=[3.2, 12.2], font_size=9)

    heading(doc, "3.6 建模规范检查", 2)
    add_table(
        doc,
        ["检查项", "检查结果"],
        [
            ["参与者均在系统边界外", "符合"],
            ["用例命名为动宾结构", "符合"],
            ["include 箭头指向被包含用例", "符合"],
            ["extend 箭头指向基础用例", "符合"],
            ["每个用例有明确参与者", "符合"],
            ["用例覆盖核心业务", "覆盖注册、训练、结果、统计、管理"],
        ],
        "表3-6 用例图规范检查",
        widths=[7.0, 8.0],
    )

    heading(doc, "3.7 实验总结", 2)
    body(doc, "通过本实验掌握了用例图的绘制方法和用例描述的写法。实践中发现，用例图只适合表达“谁做什么”，无法表达执行顺序和数据变化，因此后续还需要时序图、活动图和类图补充。PlantUML 的文本化建模方式便于修改和版本管理，适合课程设计场景。")
    page_break(doc)


def experiment_4(doc):
    cover_page(doc, "系统概要设计", 4, "系统概要设计", "2026年10月27日")
    heading(doc, "4.1 实验目的", 2)
    body(doc, "掌握软件架构设计与模块划分方法，能够根据需求设计分层架构，划分高内聚、低耦合的模块，并定义清晰的模块接口。")

    heading(doc, "4.2 设计原则", 2)
    bullet(doc, "采用三层架构（表现层、业务逻辑层、数据访问层），控制层负责请求分发，业务层封装规则，数据层只负责持久化。")
    bullet(doc, "遵循单一职责原则：认证、情景训练、评分、统计各自独立，评分引擎不依赖数据库和 Flask。")
    bullet(doc, "面向接口编程：路由只调用服务层函数，不直接拼接复杂 SQL。")
    bullet(doc, "高内聚低耦合：情景剧本、评分规则、统计口径分别封装，便于替换和测试。")

    heading(doc, "4.3 系统总体架构", 2)
    body(doc, "系统采用 Flask + Jinja2 + SQLite 的轻量级三层架构。浏览器发起请求后，由 Flask 路由进行参数校验和权限判断，再调用服务层；服务层通过 db.py 访问 SQLite。评分引擎作为纯函数模块，被情景服务调用。")
    add_image(doc, os.path.join(DIA, "architecture.png"), "图4-1 系统总体架构图")
    add_table(
        doc,
        ["层次", "主要职责", "对应实现"],
        [
            ["表现层", "页面渲染、表单提交、结果展示", "templates/、static/"],
            ["控制层", "路由分发、登录校验、角色校验、异常提示", "routes/auth.py、main.py、training.py、admin.py"],
            ["业务逻辑层", "注册登录、训练流程、评分、统计、内容管理", "services/"],
            ["数据访问层", "连接管理、SQL 执行、事务提交", "db.py、schema.sql"],
            ["数据存储", "用户、情景、节点、选项、记录、答案、知识", "SQLite antifraud.sqlite3"],
        ],
        "表4-1 分层职责",
        widths=[2.8, 7.2, 5.5],
    )

    heading(doc, "4.4 模块划分", 2)
    add_table(
        doc,
        ["模块", "职责", "主要子功能", "依赖"],
        [
            ["用户与认证模块", "账号注册、登录、角色权限", "注册校验、密码哈希、会话管理、角色装饰器", "数据访问层"],
            ["情景剧本模块", "维护情景、节点、选项及分支关系", "情景列表、详情、剧本完整性校验", "数据访问层"],
            ["训练与评分模块", "创建训练、推进剧情、结算成绩", "开始训练、提交选项、成绩归一化、等级评定、结果汇总", "情景模块、评分引擎"],
            ["知识库模块", "反诈知识分类展示与维护", "分类浏览、新增知识", "数据访问层"],
            ["知识测验模块", "随机抽题、判分与解析", "抽题、答案判分、测验记录、测验统计", "数据访问层"],
            ["学习互动模块", "训练历史、错题本、收藏、评价、公告", "历史与续训、风险选择汇总、收藏、评分评价、公告浏览", "数据访问层"],
            ["成就激励模块", "成就徽章、班级排行、学习证书", "徽章规则、排行榜、证书资格判定", "统计模块、数据访问层"],
            ["统计分析模块", "个人与班级训练数据分析", "个人统计、班级统计、类型分布、高频风险选择、CSV 导出", "数据访问层"],
            ["后台管理模块", "情景、用户、知识、公告、评价的内容管理", "上架/下架、用户列表、知识维护、公告管理、评价查看", "认证、情景、统计、互动模块"],
        ],
        "表4-2 模块划分",
        widths=[3.3, 4.2, 6.3, 3.0],
        font_size=8.5,
    )

    heading(doc, "4.5 系统功能结构图", 2)
    body(doc, "系统功能结构按“角色—功能—子功能”三层组织，如下图所示。")
    add_image(doc, os.path.join(DIA, "function_structure.png"), "图4-2 系统功能结构图")

    heading(doc, "4.6 模块依赖关系", 2)
    body(doc, "模块依赖保持单向：控制层依赖业务层，业务层依赖数据访问层；情景服务依赖评分引擎，但评分引擎不反向依赖任何模块。知识测验、学习互动和成就激励服务相互独立，通过用户与情景数据关联，避免形成循环依赖。该设计也方便对评分、判分和徽章规则做单元测试。")
    add_image(doc, os.path.join(DIA, "module_dependency.png"), "图4-3 模块依赖图")

    heading(doc, "4.7 模块接口定义", 2)
    add_table(
        doc,
        ["接口", "输入", "输出", "功能", "异常"],
        [
            ["register(db, username, password, real_name, class_name, role)", "账号、密码、姓名、班级、角色", "用户 ID", "校验并创建用户", "AuthError：用户名重复/密码不合规"],
            ["authenticate(db, username, password)", "账号、密码", "用户字典或 None", "校验密码哈希", "无（失败返回 None）"],
            ["list_scenarios(db, include_disabled=False)", "是否包含下架", "情景列表", "查询上架情景及训练人次", "无"],
            ["start_training(db, user_id, scenario_id)", "用户 ID、情景 ID", "训练记录 ID", "创建 ongoing 记录", "TrainingError：情景不存在/已下架/缺少节点"],
            ["submit_option(db, record_id, option_id, user_id)", "记录 ID、选项 ID、用户 ID", "包含 finished、score、level 的字典", "校验并推进剧情，必要时结算", "TrainingError：记录不存在/已结束/选项无效"],
            ["build_training_result(db, record_id, user_id)", "记录 ID、用户 ID", "记录、答案、汇总", "生成结果页数据", "TrainingError：无答题记录"],
            ["normalize_score(points, decisions)", "累计得分、决策次数", "0-100 整数", "百分制归一化", "ValueError：决策次数≤0/得分为负"],
            ["class_stats(db, class_name)", "班级名称", "班级统计字典", "统计班级训练表现", "无（无数据返回 0）"],
            ["grade_quiz(questions, answers)", "题目列表、答案字典", "得分、正确数、逐题解析", "知识测验判分", "无（空题目返回 0 分）"],
            ["toggle_favorite(db, user_id, scenario_id)", "用户 ID、情景 ID", "是否已收藏", "收藏/取消收藏", "ValueError：情景不存在"],
            ["add_review(db, scenario_id, user_id, rating, comment)", "用户 ID、情景 ID、评分、评价", "无", "新增或更新情景评价", "ValueError：未完成训练/评分非法"],
            ["achievements(db, user_id)", "用户 ID", "徽章列表与解锁数", "计算成就徽章", "无"],
            ["leaderboard(db, class_name)", "班级名称", "排行榜列表", "按平均分生成班级排行", "无（无数据返回空）"],
            ["certificate_status(db, user_id)", "用户 ID", "证书资格与统计", "判定学习证书资格", "无"],
            ["GET /api/scenarios", "无", "JSON 列表", "情景数据接口", "无"],
            ["GET /api/knowledge", "无", "JSON 列表", "知识库接口", "无"],
            ["GET /api/stats/summary", "登录会话", "JSON 统计", "个人统计接口", "未登录跳转登录页"],
            ["GET /api/health", "无", "JSON", "健康检查", "数据库异常时返回 500"],
        ],
        "表4-3 模块接口定义",
        widths=[4.8, 3.4, 3.2, 3.0, 4.0],
        font_size=8,
    )

    heading(doc, "4.8 部署结构", 2)
    body(doc, "系统采用单体部署：Flask 应用同时提供页面和接口，SQLite 以文件形式存放于 instance 目录，适合课程演示和小规模试点。若后续面向全校部署，可将 SQLite 替换为 MySQL/PostgreSQL，并在 Nginx 后运行 Gunicorn。")
    add_image(doc, os.path.join(DIA, "deployment.png"), "图4-4 系统部署图")

    heading(doc, "4.9 实验总结", 2)
    body(doc, "本实验完成了架构设计、模块划分和接口定义。设计过程中最重要的取舍是：不引入 ORM 和前端框架，以降低课程演示的部署成本；同时通过服务层隔离业务逻辑，保证后续替换数据库或前端时不需要改动评分规则。")
    page_break(doc)


def experiment_5(doc):
    cover_page(doc, "系统详细设计", 5, "系统详细设计", "2026年11月3日")
    heading(doc, "5.1 实验目的", 2)
    body(doc, "掌握面向对象详细设计方法，能够绘制类图、时序图、E-R 图和活动图，完成数据库表结构设计，并保证设计满足第三范式。")

    heading(doc, "5.2 核心类图", 2)
    body(doc, "系统核心领域对象包括用户、情景剧本、剧情节点、情景选项、训练记录、训练答案和反诈知识。情景服务负责编排训练流程，评分引擎负责成绩计算。类图如下。")
    add_image(doc, os.path.join(DIA, "class_diagram.png"), "图5-1 系统核心类图")
    add_table(
        doc,
        ["类", "职责", "关键属性/方法"],
        [
            ["User", "系统用户", "username、password_hash、role、class_name"],
            ["Scenario", "情景剧本", "code、title、fraud_type、difficulty、status"],
            ["SceneNode", "剧情节点", "node_key、speaker、content、is_ending"],
            ["SceneOption", "情景选项", "option_text、score、next_node_key、is_risky"],
            ["TrainingRecord", "一次训练", "score、level、status、current_node、decisions"],
            ["TrainingAnswer", "一次选择", "node_key、score、is_risky、feedback"],
            ["Knowledge", "反诈知识", "title、category、content"],
            ["ScoreEngine", "成绩计算", "normalize_score()、grade()、summarize()"],
            ["ScenarioService", "训练流程编排", "start_training()、submit_option()、build_training_result()"],
        ],
        "表5-1 核心类职责",
        widths=[3.0, 4.5, 8.0],
    )
    body(doc, "v2.0 新增知识测验、收藏、情景评价、公告、成就与排行等能力，对应扩展类图如下。")
    add_image(doc, os.path.join(DIA, "class_diagram_extension.png"), "图5-2 扩展类图")
    add_table(
        doc,
        ["类", "职责", "关键属性/方法"],
        [
            ["QuizQuestion", "测验题目", "fraud_type、question、四个选项、answer、analysis"],
            ["QuizAttempt", "一次测验记录", "total、correct、score、created_at"],
            ["Favorite", "情景收藏", "user_id、scenario_id、created_at"],
            ["ScenarioReview", "情景评价", "rating、comment、created_at"],
            ["Announcement", "训练营公告", "title、content、active"],
            ["QuizService", "测验抽题与判分", "get_quiz_questions()、grade_quiz()、save_attempt()"],
            ["EngagementService", "收藏、评价、公告", "toggle_favorite()、add_review()、list_announcements()"],
            ["GamificationService", "成就、排行、证书", "achievements()、leaderboard()、certificate_status()"],
        ],
        "表5-2 扩展类职责",
        widths=[4.0, 4.5, 7.0],
    )

    heading(doc, "5.3 关键业务时序图", 2)
    body(doc, "以“学生完成一次情景训练”为例，时序图展示了页面、路由、情景服务、评分引擎和数据库之间的交互。每次选择先校验记录归属和选项归属，再写入答案；只有到达结局节点时才调用评分引擎，避免未完成训练产生成绩。")
    add_image(doc, os.path.join(DIA, "sequence_training.png"), "图5-3 情景训练时序图")

    heading(doc, "5.4 数据库 E-R 图", 2)
    body(doc, "数据库核心部分包含 7 张表：users、scenarios、scene_nodes、scene_options、training_records、training_answers、knowledge。其中 training_answers 同时关联训练记录和被选选项，用于保留答题历史。")
    add_image(doc, os.path.join(DIA, "er_diagram.png"), "图5-4 核心业务 E-R 图")
    body(doc, "v2.0 新增 5 张扩展表：quiz_questions、quiz_attempts、favorites、scenario_reviews、announcements，用于知识测验、收藏、评价与公告。扩展 E-R 图如下。")
    add_image(doc, os.path.join(DIA, "er_diagram_extension.png"), "图5-5 学习互动与测验扩展 E-R 图")

    heading(doc, "5.5 表结构设计", 2)
    add_table(
        doc,
        ["表名", "主要字段", "主键", "外键", "约束"],
        [
            ["users", "username、password_hash、real_name、role、class_name", "id", "无", "username 唯一；role 枚举"],
            ["scenarios", "code、title、fraud_type、description、difficulty、status", "id", "无", "code 唯一；status 0/1"],
            ["scene_nodes", "scenario_id、node_key、speaker、content、is_ending", "id", "scenario_id→scenarios.id", "(scenario_id,node_key) 唯一"],
            ["scene_options", "node_id、option_text、score、next_node_key、is_risky", "id", "node_id→scene_nodes.id", "score 0-20；is_risky 0/1"],
            ["training_records", "user_id、scenario_id、points、score、level、status、current_node", "id", "user_id→users.id；scenario_id→scenarios.id", "score 0-100；status 枚举"],
            ["training_answers", "record_id、node_key、option_id、score、is_risky", "id", "record_id→training_records.id；option_id→scene_options.id", "score 0-20"],
            ["knowledge", "title、category、content", "id", "无", "标题、分类、内容非空"],
            ["quiz_questions", "fraud_type、question、option_a~d、answer、analysis", "id", "无", "answer 限 A-D"],
            ["quiz_attempts", "user_id、total、correct、score", "id", "user_id→users.id", "score 0-100"],
            ["favorites", "user_id、scenario_id", "(user_id, scenario_id)", "user_id→users.id；scenario_id→scenarios.id", "联合主键，防重复收藏"],
            ["scenario_reviews", "scenario_id、user_id、rating、comment", "id", "scenario_id→scenarios.id；user_id→users.id", "(scenario_id,user_id) 唯一；rating 1-5"],
            ["announcements", "title、content、active", "id", "无", "active 0/1；标题内容非空"],
        ],
        "表5-3 数据库表结构",
        widths=[2.7, 6.2, 1.2, 4.2, 4.0],
        font_size=8,
    )
    body(doc, "以训练记录表和训练答案表为例，建表语句如下：")
    code_block(
        doc,
        """CREATE TABLE training_records (
    id            INTEGER PRIMARY KEY AUTOINCREMENT,
    user_id       INTEGER NOT NULL REFERENCES users (id) ON DELETE CASCADE,
    scenario_id   INTEGER NOT NULL REFERENCES scenarios (id) ON DELETE CASCADE,
    points        INTEGER NOT NULL DEFAULT 0,
    score         INTEGER NOT NULL DEFAULT 0 CHECK (score BETWEEN 0 AND 100),
    level         TEXT,
    status        TEXT NOT NULL DEFAULT 'ongoing'
                  CHECK (status IN ('ongoing', 'finished')),
    current_node  TEXT,
    decisions     INTEGER NOT NULL DEFAULT 0,
    risky_count   INTEGER NOT NULL DEFAULT 0,
    started_at    TEXT NOT NULL DEFAULT (datetime('now', 'localtime')),
    finished_at   TEXT
);

CREATE TABLE training_answers (
    id         INTEGER PRIMARY KEY AUTOINCREMENT,
    record_id  INTEGER NOT NULL REFERENCES training_records (id) ON DELETE CASCADE,
    node_key   TEXT NOT NULL,
    option_id  INTEGER NOT NULL REFERENCES scene_options (id),
    score      INTEGER NOT NULL,
    is_risky   INTEGER NOT NULL DEFAULT 0,
    feedback   TEXT NOT NULL,
    created_at TEXT NOT NULL DEFAULT (datetime('now', 'localtime'))
);""",
        "代码5-1 核心表建表语句",
    )

    heading(doc, "5.6 第三范式分析", 2)
    body(doc, "各表均满足第三范式：①每个表有单一主键；②所有非主属性完全依赖于主键，不存在部分依赖；③非主属性之间不存在传递依赖。例如 users 表中的 class_name 直接依赖用户主键，不依赖其他非主属性；scenarios 表中的 fraud_type 直接依赖情景主键。新增的 quiz_attempts、favorites、scenario_reviews 也均以用户/情景/题目主键为依赖，不存在部分依赖或传递依赖。")
    body(doc, "training_answers 表保留 node_key、score、feedback 的快照，属于有意的反规范化设计。原因是情景剧本可能修改或下架，历史训练记录必须保持当时的题目与评分，不能因为剧本更新而改变；该设计以少量冗余换取历史可追溯性，符合审计需求。")

    heading(doc, "5.7 关键流程活动图", 2)
    body(doc, "训练流程从登录开始，经过选择情景、创建记录、循环决策，最终结算成绩。活动图如下。")
    add_image(doc, os.path.join(DIA, "activity_training.png"), "图5-6 情景训练活动图")

    heading(doc, "5.8 训练记录状态图", 2)
    body(doc, "训练记录只有“进行中”和“已结束”两个状态。进行中可多次提交选择；到达结局后进入已结束状态，之后只允许查看复盘，不允许重复提交。")
    add_image(doc, os.path.join(DIA, "state_record.png"), "图5-7 训练记录状态图")

    heading(doc, "5.9 实验总结", 2)
    body(doc, "本实验完成了类图、时序图、E-R 图、活动图和状态图，并将设计落到 12 张数据库表。设计过程中重点解决了两个问题：一是选项必须校验是否属于当前节点，防止越权提交；二是训练记录必须具备所有权校验，防止学生查看他人成绩。新增的收藏、评价、公告和测验表通过外键与用户、情景关联，保证数据一致性。")
    page_break(doc)


def experiment_6(doc):
    cover_page(doc, "编码规范与模块化编程", 6, "编码规范与模块化编程", "2026年11月10日")
    heading(doc, "6.1 实验目的", 2)
    body(doc, "掌握 Python 编码规范，能够按照详细设计实现模块化代码；理解模块间接口调用方式，保证代码可读、可测试、可维护，并使用 Git 管理代码版本。")

    heading(doc, "6.2 编码规范", 2)
    add_table(
        doc,
        ["类别", "规范", "示例"],
        [
            ["命名", "模块/函数/变量使用 snake_case，类使用 PascalCase，常量全大写", "start_training、ScoreEngine、MAX_SCORE_PER_DECISION"],
            ["格式", "4 个空格缩进，单行不超过 88 字符，运算符两侧留空格", "points = record[\"points\"] + option[\"score\"]"],
            ["注释", "公共函数写 docstring，复杂逻辑写行内注释", "\"\"\"创建一次训练记录，返回记录 ID。\"\"\""],
            ["类型", "关键函数标注参数与返回类型", "def normalize_score(points: int, decisions: int) -> int:"],
            ["异常", "业务异常使用自定义异常类，路由层统一转换为用户提示", "raise TrainingError(\"选项无效或不属于当前情景\")"],
            ["提交", "采用 Conventional Commits：feat/fix/test/docs/chore", "test: 添加 80 项单元测试与集成测试"],
        ],
        "表6-1 编码规范",
        widths=[2.4, 7.8, 5.5],
        font_size=8.5,
    )

    heading(doc, "6.3 项目结构", 2)
    code_block(
        doc,
        """campus_antifraud/
├── app.py                 # 应用工厂、蓝图注册、错误处理
├── config.py              # SECRET_KEY、DATABASE 等配置
├── db.py                  # get_db / close_db / init_db
├── schema.sql             # 12 张表的建表脚本
├── seed_data.py           # 4 个情景、8 条知识、15 道测验题、3 条公告、4 个账号
├── services/
│   ├── auth_service.py    # 注册、登录、校验
│   ├── scenario_service.py# 训练流程、搜索、历史、错题本
│   ├── scoring.py         # 评分引擎（纯函数）
│   ├── stats_service.py    # 个人/班级统计与后台概览
│   ├── quiz_service.py     # 随机抽题、判分、测验统计
│   ├── engagement_service.py # 收藏、评价、公告
│   └── gamification_service.py # 成就、排行、证书
├── routes/
│   ├── auth.py            # /auth/*
│   ├── main.py            # 首页、情景、知识、统计
│   ├── training.py        # /training/*
│   ├── quiz.py            # /quiz
│   ├── learning.py        # 历史、错题本、收藏、成就、排行、公告、证书、导出、API
│   └── admin.py           # /admin/*
├── templates/             # 26 个 Jinja2 页面
├── static/css/style.css   # 响应式样式
└── tests/                 # 119 项测试""",
        "代码6-1 项目结构",
    )

    heading(doc, "6.4 核心模块实现", 2)
    body(doc, "本实验聚焦“训练与评分模块”。评分引擎被设计为纯函数，不依赖 Flask、数据库和全局状态，因此可以独立测试；情景服务负责数据库事务和流程编排。")
    code_block(doc, read("services/scoring.py"), "代码6-2 评分引擎 scoring.py")
    body(doc, "情景服务中的 submit_option 是训练流程的核心：校验记录状态、节点归属、选项归属，计算累计得分，写入答案，并在到达结局时结算。")
    scenario_source = read("services/scenario_service.py")
    code_block(doc, extract_function(scenario_source, "submit_option"), "代码6-3 submit_option 核心实现")
    body(doc, "知识测验模块同样将“判分”抽成纯函数，路由只负责收集题目与答案，便于单元测试。")
    quiz_source = read("services/quiz_service.py")
    code_block(doc, extract_function(quiz_source, "grade_quiz"), "代码6-4 知识测验判分")

    heading(doc, "6.5 模块间接口调用", 2)
    body(doc, "路由层不直接操作数据库，而是调用情景服务；服务层返回结构化结果，路由层负责转换为页面跳转和用户提示。示例代码如下。")
    training_route = read("routes/training.py")
    code_block(doc, extract_function(training_route, "choose"), "代码6-5 路由层调用服务层")

    heading(doc, "6.6 运行与自测", 2)
    body(doc, "完成编码后，启动系统并使用演示账号完成情景训练、知识测验、收藏评价、成就与证书等流程。启动命令与关键输出如下：")
    code_block(
        doc,
        """PS> python app.py
 * Serving Flask app 'app'
 * Running on http://127.0.0.1:5000

PS> python -m pytest -q
........................................................................ [ 60%]
...............................................                          [100%]
119 passed""",
        "代码6-6 系统启动与测试结果",
    )
    body(doc, "自测结果表明：系统可正常启动，4 个情景均可进入；知识测验可随机抽题并判分；训练历史、错题本、收藏、评价、成就、排行、证书和后台公告均能正常使用；学生无法访问后台。")

    heading(doc, "6.7 Git 提交记录", 2)
    body(doc, "代码按功能分阶段提交，提交信息清晰描述变更内容。主要提交如下：")
    add_table(
        doc,
        ["提交号", "类型", "说明"],
        [
            ["8cd5100", "chore", "初始化实验仓库并提交 Hello World"],
            ["58e08a3", "feat", "搭建 Flask 应用工厂与 SQLite 数据层"],
            ["5227704", "feat", "实现认证、情景训练、评分与统计核心模块"],
            ["06d797f", "test", "添加 80 项单元测试与集成测试"],
            ["0483443", "docs", "添加 UML 建模、界面截图与测试记录"],
            ["6448e08", "feat", "增加反诈知识测验模块"],
            ["c11953a", "feat", "增加学习互动与激励功能"],
            ["a1af14e", "merge", "合并学习互动功能到 dev，解决冲突"],
            ["1e892e4", "merge", "发布 v2.0，合并到 master"],
        ],
        "表6-2 主要 Git 提交记录",
        widths=[2.5, 2.0, 11.0],
    )

    heading(doc, "6.8 README 说明", 2)
    body(doc, "仓库根目录提供 README.md，说明项目功能、技术栈、目录结构、快速开始、演示账号、测试命令和评分规则。核心片段如下：")
    code_block(
        doc,
        """## 快速开始
python -m pip install -r requirements.txt
python app.py
# 浏览器访问 http://127.0.0.1:5000

## 演示账号
学生：student01 / Student@123
教师：teacher01 / Teacher@123
管理员：admin / Admin@123

## 运行测试
python -m pytest -q
python -m pytest --cov=services --cov=routes --cov=db --cov=app --cov=seed_data \
    --cov-report=term-missing --cov-report=html""",
        "代码6-7 README 核心片段",
    )

    heading(doc, "6.9 实验总结", 2)
    body(doc, "本实验完成了核心模块编码，体会到“可测试性”必须在设计阶段考虑：将评分规则抽成纯函数后，测试不需要启动 Flask，也不需要数据库；将数据库操作集中在服务层后，路由代码明显更薄。后续还可以补充日志、配置分层和更细的异常类型。")
    page_break(doc)


def experiment_7(doc):
    cover_page(doc, "版本控制与团队协作", 7, "版本控制与团队协作", "2026年11月17日")
    heading(doc, "7.1 实验目的", 2)
    body(doc, "掌握 Git 的核心操作，理解 master/dev/feature 分支策略；能够模拟团队协作完成不同模块开发、分支合并和冲突解决，并形成可执行的团队协作规范。")

    heading(doc, "7.2 团队与分支策略", 2)
    body(doc, "本课程设计主体为个人项目。为完成实验7，采用“模拟双人协作”的方式：成员 A 负责情景训练、统计与学习互动模块；成员 B 负责知识测验模块。两人共享同一个仓库，通过 dev 分支集成，功能开发在 feature 分支完成，最终由 master 发布。")
    add_table(
        doc,
        ["分支", "用途", "负责人", "合并目标"],
        [
            ["master", "稳定发布分支，只接受来自 dev 的合并", "成员 A", "—"],
            ["dev", "集成分支，汇总各功能分支", "成员 A", "master"],
            ["feature/quiz", "知识测验模块（题库、判分、页面）", "成员 B", "dev"],
            ["feature/engagement", "历史、错题本、收藏、评价、成就、排行、公告、证书", "成员 A", "dev"],
        ],
        "表7-1 分支规划",
        widths=[3.2, 7.5, 2.5, 2.3],
    )
    body(doc, "分支策略遵循三条原则：①master 始终保持可运行；②每个功能只在一个 feature 分支开发；③功能完成后先合并到 dev，经过测试再合并到 master。")

    heading(doc, "7.3 仓库与分支创建", 2)
    body(doc, "在已有本地仓库基础上创建 dev 与两个功能分支，主要命令如下：")
    code_block(
        doc,
        """git checkout -b dev
git checkout -b feature/quiz
# 完成知识测验模块开发与提交
git checkout dev
git checkout -b feature/engagement
# 完成学习互动与激励功能开发与提交
git checkout dev
git merge --no-ff feature/quiz
git merge --no-ff feature/engagement
# 解决冲突并提交
git checkout master
git merge --no-ff dev""",
        "代码7-1 分支创建与合并命令",
    )

    heading(doc, "7.4 功能分支开发", 2)
    body(doc, "成员 B 在 feature/quiz 分支完成题库表、判分服务、测验路由与页面，提交号为 6448e08；成员 A 在 feature/engagement 分支完成训练历史、错题本、收藏、评价、公告、成就、排行、证书和 CSV 导出，提交号为 c11953a。两个分支互不直接合并，统一汇入 dev。")
    add_table(
        doc,
        ["分支", "提交号", "主要变更", "新增文件（节选）"],
        [
            ["feature/quiz", "6448e08", "题库、判分、测验页面与测试", "quiz_service.py、routes/quiz.py、quiz.html、quiz_result.html"],
            ["feature/engagement", "c11953a", "历史、错题本、收藏、评价、成就、排行、公告、证书、导出", "engagement_service.py、gamification_service.py、routes/learning.py、多张页面"],
        ],
        "表7-2 功能分支提交",
        widths=[3.0, 2.2, 6.5, 4.0],
        font_size=8.5,
    )

    heading(doc, "7.5 合并与冲突解决", 2)
    body(doc, "先将 feature/quiz 合并到 dev，合并顺利；再将 feature/engagement 合并到 dev 时，由于两个分支都修改了应用工厂、建表脚本和初始化数据，Git 在 app.py、schema.sql、seed_data.py 三个文件中产生冲突。冲突属于“同一位置新增不同内容”，处理原则是“保留双方功能，不删除任何一方”。")
    body(doc, "以 app.py 为例，冲突标记如下：")
    code_block(
        doc,
        """<<<<<<< HEAD
    app.register_blueprint(quiz_bp)
=======
    app.register_blueprint(learning_bp)
>>>>>>> feature/engagement""",
        "代码7-2 app.py 冲突片段",
    )
    body(doc, "解决方式是同时保留两个蓝图注册，并保持先测验、后学习互动的顺序；schema.sql 同时保留测验表与互动表；seed_data.py 同时保留题库与公告的初始化函数。解决后的 app.py 如下：")
    code_block(
        doc,
        """app.register_blueprint(training_bp)
app.register_blueprint(quiz_bp)
app.register_blueprint(learning_bp)
app.register_blueprint(admin_bp)""",
        "代码7-3 冲突解决后的蓝图注册",
    )
    body(doc, "冲突解决后执行完整测试套件，确认 119 项测试全部通过，再提交合并。合并提交为 a1af14e（dev）与 1e892e4（master）。")

    heading(doc, "7.6 团队协作规范", 2)
    add_table(
        doc,
        ["规范项", "具体要求"],
        [
            ["分支命名", "feature/模块名；修复使用 fix/问题号；禁止直接在 master 开发"],
            ["提交信息", "采用 Conventional Commits：feat/fix/test/docs/chore/merge，首行不超过 50 字"],
            ["提交频率", "每完成一个可运行的小功能提交一次，避免超大提交"],
            ["合并频率", "每天至少同步一次 dev；功能完成后当天合并，减少冲突"],
            ["代码审查", "合并前检查命名、异常处理、权限校验、SQL 参数化、测试是否通过"],
            ["测试门禁", "合并到 dev/master 前必须运行 pytest，覆盖率不低于 80%"],
            ["冲突处理", "先理解双方意图，保留必要功能，解决后重新运行测试，不直接丢弃他人代码"],
            ["备份与回滚", "重要合并前打 tag；出现问题时通过 git revert 回滚，不强制推送"],
        ],
        "表7-3 团队协作规范",
        widths=[3.0, 12.0],
        font_size=9,
    )

    heading(doc, "7.7 结果验证", 2)
    body(doc, "最终仓库的分支历史如下图所示（git log --graph）：")
    code_block(
        doc,
        """*   1e892e4 (HEAD -> master) merge: 发布 v2.0，合并知识测验与学习互动功能
|\\
| *   a1af14e (dev) merge: 合并学习互动与激励功能到 dev（解决冲突）
| |\\
| | * c11953a (feature/engagement) feat: 增加学习互动与激励功能
| |/
|/|
| * fec446c merge: 合并知识测验模块到 dev
|/|
| * 6448e08 (feature/quiz) feat: 增加反诈知识测验模块
|/
* 2aa5baa docs: 修正报告中的页面、路由与测试用例数字""",
        "代码7-4 分支与合并历史",
    )
    add_table(
        doc,
        ["验证项", "结果"],
        [
            ["分支数量", "master、dev、feature/quiz、feature/engagement 共 4 个"],
            ["合并提交", "fec446c、a1af14e、1e892e4 三次合并"],
            ["冲突文件", "app.py、schema.sql、seed_data.py 共 3 个"],
            ["冲突解决后测试", "119 项全部通过"],
            ["覆盖率", "91%"],
        ],
        "表7-4 实验7验证结果",
        widths=[5.0, 10.5],
    )

    heading(doc, "7.8 实验总结", 2)
    body(doc, "本实验在个人项目中模拟了双人协作，完整走通了“建分支—开发—合并—冲突—解决—发布”的流程。最大的体会是：冲突并不可怕，可怕的是在冲突中丢失别人的功能；解决冲突前必须先理解双方修改意图，解决后必须重新运行全部测试。分支策略和提交规范能显著降低协作成本，也为后续多人开发打下基础。")
    page_break(doc)


def experiment_8(doc):
    cover_page(doc, "单元测试", 8, "单元测试", "2026年11月24日")
    heading(doc, "8.1 实验目的", 2)
    body(doc, "掌握单元测试方法，理解测试驱动开发思想；能够为实验6的核心代码设计正常、边界和异常场景的测试用例，使用 pytest 运行测试并生成覆盖率报告。")

    heading(doc, "8.2 测试环境与工具", 2)
    add_table(
        doc,
        ["项目", "配置"],
        [
            ["操作系统", "Windows 11"],
            ["Python", "3.13.0"],
            ["测试框架", "pytest 9.2.0"],
            ["覆盖率工具", "pytest-cov 7.1.0"],
            ["被测模块", "scoring、auth_service、scenario_service、quiz_service、engagement_service、gamification_service"],
            ["测试目录", "tests/"],
            ["执行命令", "python -m pytest -q --cov=services --cov=routes --cov=db --cov=app --cov=seed_data"],
        ],
        "表8-1 测试环境",
        widths=[4.0, 11.5],
    )

    heading(doc, "8.3 测试策略与用例设计", 2)
    body(doc, "单元测试采用等价类划分、边界值分析和错误猜测相结合的方法。正常场景验证主流程；边界场景验证 0 分、满分、90/89/75/74/60/59 等阈值；异常场景验证空答案、负数、非法选项、重复提交、越权访问等。")
    add_table(
        doc,
        ["用例编号", "被测对象", "输入/场景", "预期结果", "结果"],
        [
            ["UT-SC-01", "normalize_score", "60 分、3 次决策", "返回 100", "通过"],
            ["UT-SC-02", "normalize_score", "0 分、3 次决策", "返回 0", "通过"],
            ["UT-SC-03", "normalize_score", "28 分、3 次决策", "返回 47", "通过"],
            ["UT-SC-04", "normalize_score", "决策次数 0", "抛出 ValueError", "通过"],
            ["UT-SC-05", "normalize_score", "得分为 -1", "抛出 ValueError", "通过"],
            ["UT-SC-06", "grade", "90/89/75/74/60/59", "优秀/良好/良好/合格/合格/待提升", "通过"],
            ["UT-SC-07", "grade", "分数 -1 或 101", "抛出 ValueError", "通过"],
            ["UT-SC-08", "summarize", "3 次满分", "100 分、优秀、0 次风险", "通过"],
            ["UT-SC-09", "summarize", "20/0/8 分，含 1 次风险", "47 分、待提升、1 次风险", "通过"],
            ["UT-SC-10", "summarize", "空答案", "抛出 ValueError", "通过"],
            ["UT-AU-01", "register", "合法账号密码", "创建用户，密码非明文", "通过"],
            ["UT-AU-02", "register", "重复用户名", "抛出 AuthError", "通过"],
            ["UT-AU-03", "register", "弱密码/非法用户名", "抛出 AuthError", "通过"],
            ["UT-AU-04", "authenticate", "正确/错误密码", "返回用户/返回 None", "通过"],
            ["UT-SV-01", "start_training", "合法情景", "创建 ongoing 记录", "通过"],
            ["UT-SV-02", "start_training", "不存在/已下架情景", "抛出 TrainingError", "通过"],
            ["UT-SV-03", "submit_option", "安全路径选项", "结束、100 分、优秀", "通过"],
            ["UT-SV-04", "submit_option", "风险路径选项", "推进到 n2、风险数+1", "通过"],
            ["UT-SV-05", "submit_option", "非法选项/重复提交", "抛出 TrainingError", "通过"],
            ["UT-SV-06", "submit_option", "他人训练记录", "抛出 TrainingError", "通过"],
            ["UT-SV-07", "validate_graph", "所有内置剧本", "校验通过", "通过"],
            ["UT-SV-08", "validate_graph", "下一节点不存在", "抛出 ValueError", "通过"],
            ["UT-QZ-01", "grade_quiz", "全部答对", "100 分、全部正确", "通过"],
            ["UT-QZ-02", "grade_quiz", "全部答错/部分正确", "0 分/50 分", "通过"],
            ["UT-QZ-03", "get_questions_by_ids", "倒序 ID 列表", "按传入顺序返回", "通过"],
            ["UT-EG-01", "toggle_favorite", "收藏/取消收藏", "状态切换、列表同步", "通过"],
            ["UT-EG-02", "add_review", "未完成训练即评价", "抛出 ValueError", "通过"],
            ["UT-EG-03", "add_review", "完成训练后评分 5 星", "平均分 5.0，重复评价覆盖", "通过"],
            ["UT-EG-04", "achievements", "完成一次满分训练", "解锁“初出茅庐”“火眼金睛”", "通过"],
            ["UT-EG-05", "certificate_status", "完成 3 个情景且均满分", "具备证书资格", "通过"],
        ],
        "表8-2 单元测试代表性用例",
        widths=[2.4, 3.0, 4.5, 4.2, 1.4],
        font_size=8,
    )
    body(doc, "表8-2列出30个代表性用例；完整的79项单元测试用例分布在 tests/test_scoring.py、test_auth_service.py、test_scenario_service.py、test_quiz_service.py、test_engagement_service.py 中，可由 pytest 自动收集。")

    heading(doc, "8.4 单元测试代码", 2)
    body(doc, "评分引擎测试覆盖了正常、边界和异常三类场景，并使用参数化测试覆盖等级阈值。核心代码如下：")
    code_block(doc, read("tests/test_scoring.py"), "代码8-1 test_scoring.py")
    body(doc, "用户服务测试验证注册校验、重复注册和登录认证；密码哈希使用 werkzeug，测试中同时验证数据库中不保存明文密码。")
    code_block(doc, read("tests/test_auth_service.py"), "代码8-2 test_auth_service.py")
    body(doc, "知识测验与学习互动模块同样采用纯函数/服务层测试，覆盖判分、收藏、评价、成就和证书资格。测验判分测试代码节选如下：")
    quiz_test_source = read("tests/test_quiz_service.py")
    code_block(doc, extract_function(quiz_test_source, "test_all_correct"), "代码8-3 test_quiz_service.py 判分测试")

    heading(doc, "8.5 测试执行结果", 2)
    body(doc, "执行完整测试套件，119 项测试全部通过（单元测试 79 项，集成测试 40 项）。覆盖率统计如下：")
    code_block(
        doc,
        """Name                               Stmts   Miss  Cover
--------------------------------------------------------
app.py                                44      2    95%
db.py                                 26      0   100%
routes/admin.py                       66     14    79%
routes/auth.py                        44      1    98%
routes/learning.py                   102      7    93%
routes/main.py                        63      9    86%
routes/quiz.py                        24      1    96%
routes/training.py                    56     10    82%
routes/utils.py                       20      1    95%
seed_data.py                          38      4    89%
services/auth_service.py              45      0   100%
services/engagement_service.py        66      4    94%
services/gamification_service.py      37      2    95%
services/quiz_service.py              41      1    98%
services/scenario_service.py         130     19    85%
services/scoring.py                   37      3    92%
services/stats_service.py             45      4    91%
--------------------------------------------------------
TOTAL                                884     82    91%""",
        "代码8-4 覆盖率统计",
    )
    add_table(
        doc,
        ["指标", "结果"],
        [
            ["测试用例总数", "119（单元测试 79 + 集成测试 40）"],
            ["通过", "119"],
            ["失败", "0"],
            ["语句覆盖率", "91%"],
            ["核心服务层覆盖率", "auth 100%、quiz 98%、engagement 94%、scoring 92%、stats 91%"],
            ["执行时间", "约 25 秒"],
        ],
        "表8-3 测试结果汇总",
        widths=[5.0, 10.5],
    )

    heading(doc, "8.6 缺陷发现与修复", 2)
    add_table(
        doc,
        ["编号", "缺陷描述", "严重程度", "修复方式", "状态"],
        [
            ["BUG-01", "首页模板使用 personal 变量，但路由传入的是 stats，访问首页抛出 UndefinedError", "高", "统一路由与模板变量名为 personal", "已修复"],
            ["BUG-02", "教师统计页可通过 ?class= 参数查看其他班级数据", "中", "教师角色强制使用本人班级，忽略外部参数", "已修复"],
            ["BUG-03", "登录 next 参数未校验，存在开放重定向风险", "中", "仅允许以单个 / 开头的站内路径", "已修复"],
            ["BUG-04", "测试用例把包含字母和数字的密码误判为弱密码", "低", "修正测试数据，保留真正的弱密码样例", "已修复"],
        ],
        "表8-4 缺陷记录",
        widths=[2.0, 7.0, 2.2, 4.5, 1.8],
        font_size=8.5,
    )
    body(doc, "其中 BUG-01 是在首次启动系统时发现的：登录成功后首页直接报 500。通过 Flask 调试页定位到 Jinja2 UndefinedError，原因是路由传入 stats，模板却读取 personal。修复后重新执行全部测试并手工回归首页，问题不再出现。")

    heading(doc, "8.7 覆盖率分析", 2)
    body(doc, "整体语句覆盖率为 91%，核心服务层均超过 90%。未覆盖的 82 行主要集中在：后台管理的部分异常提示、路由参数解析异常、情景搜索的边界分支、初始化数据中未使用的分支以及部分错误处理页。这些分支对主流程影响较小，但仍可在后续补充测试。")
    body(doc, "覆盖率不是唯一目标。本实验更关注断言的有效性：例如不仅断言训练结束，还断言 score=100、level=优秀、risky_count=0，避免“只要不报错就算通过”的无效测试。")

    heading(doc, "8.8 实验总结", 2)
    body(doc, "通过本实验掌握了 pytest 的基本用法、参数化测试和覆盖率统计。最大的收获是理解了测试对设计的反向促进作用：为了让 submit_option 可测试，必须把数据库连接作为参数传入，而不是在函数内部创建连接；为了让评分可测试，必须把评分逻辑从路由中抽离。后续将继续补充边界场景和异常分支测试。")
    page_break(doc)


def experiment_9(doc):
    cover_page(doc, "集成测试", 9, "集成测试", "2026年12月1日")
    heading(doc, "9.1 实验目的", 2)
    body(doc, "掌握集成测试流程，能够针对模块接口和跨模块业务流程设计测试用例；学会使用接口测试工具验证 Web 模块，并使用 GitHub Issues 的格式记录和跟踪缺陷。")

    heading(doc, "9.2 集成策略", 2)
    body(doc, "系统采用“自底向上+接口驱动”的集成策略。先保证数据访问层和评分引擎可用，再集成认证、情景训练、测验、学习互动、统计和后台模块；重点验证三类接口：路由到服务的调用、服务到数据库的事务、模块之间的数据一致性。")
    bullet(doc, "接口完整性：路由调用的服务函数是否存在，参数与返回值是否匹配。")
    bullet(doc, "权限边界：未登录、学生、教师、管理员四种身份访问同一接口的结果。")
    bullet(doc, "数据一致性：训练结束后，个人统计和班级统计是否同步更新。")
    bullet(doc, "异常传播：服务层抛出的业务异常是否被路由正确转换为用户提示。")

    heading(doc, "9.3 集成测试用例", 2)
    add_table(
        doc,
        ["编号", "测试场景", "前置条件", "预期结果", "结果"],
        [
            ["IT-01", "健康检查接口", "系统启动", "返回 status=ok、active_scenarios=4", "通过"],
            ["IT-02", "未登录访问首页", "无会话", "302 跳转登录页", "通过"],
            ["IT-03", "注册后登录", "新用户名", "注册成功并可登录", "通过"],
            ["IT-04", "重复注册", "已存在用户名", "提示用户名已存在", "通过"],
            ["IT-05", "完整训练流程", "学生已登录", "创建记录→选择→结果页 100 分", "通过"],
            ["IT-06", "无效选项", "训练进行中", "提示选项无效，记录不推进", "通过"],
            ["IT-07", "越权查看他人结果", "学生 A 登录，访问 B 的记录", "302 返回首页并提示", "通过"],
            ["IT-08", "学生访问后台", "学生已登录", "返回 403", "通过"],
            ["IT-09", "教师查看班级统计", "教师已登录", "只显示本人班级", "通过"],
            ["IT-10", "管理员上下架情景", "管理员已登录", "状态切换，学生端同步变化", "通过"],
            ["IT-11", "管理员新增知识", "管理员已登录", "学生端知识页可见", "通过"],
            ["IT-12", "训练结果进入班级统计", "学生完成训练后教师查看", "班级统计出现该学生成绩", "通过"],
            ["IT-13", "知识测验完整流程", "学生已登录", "随机 5 题→提交→100 分与解析", "通过"],
            ["IT-14", "收藏与取消收藏", "学生已登录", "收藏列表同步变化", "通过"],
            ["IT-15", "完成训练后评价情景", "学生已完成该情景", "详情页显示平均分与评价", "通过"],
            ["IT-16", "成就与证书", "完成 3 个情景且均满分", "解锁徽章并生成证书", "通过"],
            ["IT-17", "CSV 导出", "学生有训练记录", "下载文件包含记录", "通过"],
            ["IT-18", "公告发布与展示", "管理员发布公告", "学生公告页可见", "通过"],
        ],
        "表9-1 集成测试用例",
        widths=[1.5, 4.2, 4.0, 5.5, 1.2],
        font_size=8.5,
    )

    heading(doc, "9.4 集成测试代码", 2)
    body(doc, "集成测试使用 Flask 的 test_client 模拟真实 HTTP 请求，每个测试使用独立的临时数据库，避免测试之间相互影响。跨模块测试代码如下：")
    integration_source = read("tests/test_routes_integration.py")
    code_block(
        doc,
        extract_function(integration_source, "test_training_result_appears_in_class_stats"),
        "代码9-1 训练结果进入班级统计的集成测试",
    )
    code_block(
        doc,
        extract_function(integration_source, "test_toggle_scenario_status"),
        "代码9-2 情景上下架集成测试",
    )
    learning_source = read("tests/test_learning_routes.py")
    code_block(
        doc,
        extract_function(learning_source, "test_certificate_eligible"),
        "代码9-3 成就与证书跨模块集成测试",
    )

    heading(doc, "9.5 接口测试", 2)
    body(doc, "使用浏览器和 curl 对健康检查接口进行验证。健康检查同时检查数据库连接和上架情景数量，便于部署后快速判断服务状态。")
    code_block(
        doc,
        """PS> curl.exe http://127.0.0.1:5000/api/health
{"active_scenarios":4,"database":"ok","status":"ok"}""",
        "代码9-4 健康检查接口测试",
    )
    body(doc, "登录—训练—结果流程通过 test_client 验证：POST /auth/login 返回 302 并建立会话；POST /training/start/1 创建记录；POST /training/{id}/choose 提交正确选项后跳转结果页；GET /training/{id}/result 返回 200，页面包含“优秀”和“100”。知识测验、收藏、评价、成就、证书与导出接口也通过 test_client 完成集成验证。")

    heading(doc, "9.6 缺陷跟踪", 2)
    body(doc, "集成测试期间发现的缺陷按 GitHub Issues 格式登记，记录复现步骤、预期结果、实际结果和状态。完整记录见仓库 docs/issues.md。")
    add_table(
        doc,
        ["Issue", "标题", "复现步骤", "预期结果", "实际结果", "状态"],
        [
            ["#1", "无效选项提示后训练页未定位到选项区", "训练中提交非法 option_id", "顶部提示错误并停留在当前节点", "提示正确，但页面回到顶部", "已修复（增加提示）"],
            ["#2", "教师可通过 class 参数切换班级", "教师访问 /stats?class=其他班级", "仅能查看本人班级", "修复前可查看其他班级", "已修复"],
            ["#3", "重复提交已结束训练提示不够明确", "训练结束后再次 POST choose", "明确提示训练已结束", "提示“本次训练已结束”", "已修复"],
            ["#4", "统计页无数据时平均分为空", "新用户首次进入统计页", "显示 0 分和空状态提示", "修复前表格为空", "已优化"],
        ],
        "表9-2 缺陷跟踪记录",
        widths=[1.4, 4.2, 4.5, 4.0, 3.2, 2.0],
        font_size=8,
    )

    heading(doc, "9.7 测试结果与分析", 2)
    body(doc, "集成测试 40 项与单元测试 79 项合计 119 项，全部通过，整体覆盖率 91%。18 类集成场景覆盖了认证、训练、测验、互动、结果、统计、后台和权限边界，未发现阻塞性缺陷。")
    body(doc, "测试也暴露了设计上的改进点：①统计页在无数据时的空状态需要更友好；②错误提示应尽量靠近操作区域；③后台管理目前只支持情景上下架，尚不支持在线编辑剧情节点，后续可增加可视化剧本编辑器。")

    heading(doc, "9.8 实验总结", 2)
    body(doc, "本实验验证了模块之间的接口和数据一致性。最大的体会是：单元测试通过不代表系统可用，集成测试必须覆盖真实用户路径和权限边界；同时，缺陷记录应包含可复现步骤和预期/实际结果，否则修复效率很低。")
    page_break(doc)


def experiment_10(doc):
    cover_page(doc, "综合项目实战", 10, "综合项目实战", "2026年12月8日")
    heading(doc, "10.1 项目概述", 2)
    body(doc, "本项目在实验1-9的基础上，完成了“校园反诈情景模拟与训练系统” v2.0 的核心功能开发，覆盖需求分析、概要设计、详细设计、编码实现、单元测试、集成测试、团队协作和演示验收的完整流程。系统包含 4 个情景剧本、8 条反诈知识、15 道测验题、3 条公告、12 张数据库表、26 个页面和 35 个路由接口。")

    heading(doc, "10.2 需求与设计回顾", 2)
    add_table(
        doc,
        ["需求", "实现位置", "完成情况"],
        [
            ["注册、登录、角色权限", "routes/auth.py、routes/utils.py", "完成"],
            ["情景列表与详情", "routes/main.py、templates/main/", "完成"],
            ["分支剧情训练", "services/scenario_service.py、templates/training/play.html", "完成"],
            ["成绩结算与等级", "services/scoring.py", "完成"],
            ["答题复盘与建议", "templates/training/result.html", "完成"],
            ["个人训练统计", "services/stats_service.py、templates/main/stats.html", "完成"],
            ["班级统计", "services/stats_service.py、教师角色", "完成"],
            ["知识库", "templates/main/knowledge.html、admin/knowledge.html", "完成"],
            ["知识测验", "services/quiz_service.py、routes/quiz.py、quiz.html", "完成"],
            ["训练历史与续训", "services/scenario_service.py、training/history.html", "完成"],
            ["错题本", "scenario_service.get_risk_answers()、main/review.html", "完成"],
            ["情景收藏", "services/engagement_service.py、main/favorites.html", "完成"],
            ["情景评价", "engagement_service.add_review()、scenario_detail.html", "完成"],
            ["成就徽章", "services/gamification_service.py、main/achievements.html", "完成"],
            ["班级排行", "gamification_service.leaderboard()、main/leaderboard.html", "完成"],
            ["学习证书", "gamification_service.certificate_status()、main/certificate.html", "完成"],
            ["公告", "engagement_service、main/announcements.html、admin/announcements.html", "完成"],
            ["CSV 导出与 JSON API", "routes/learning.py", "完成"],
            ["情景上下架", "routes/admin.py、templates/admin/scenarios.html", "完成"],
            ["用户管理", "routes/admin.py、templates/admin/users.html", "完成"],
            ["情景评价查看", "routes/admin.py、templates/admin/reviews.html", "完成"],
        ],
        "表10-1 需求实现对照",
        widths=[5.0, 7.8, 3.0],
        font_size=8.5,
    )

    heading(doc, "10.3 系统功能演示", 2)
    body(doc, "登录页提供演示账号；首页展示训练档案、最新公告、快捷入口、个性化推荐和推荐情景。")
    add_image(doc, os.path.join(SHOT, "01-login.png"), "图10-1 登录页面")
    add_image(doc, os.path.join(SHOT, "02-home.png"), "图10-2 学生首页（公告与快捷入口）")
    body(doc, "情景列表支持关键词搜索、类型和难度筛选，并展示评分与收藏状态；详情页展示情景背景、同学评价、收藏按钮和评价表单。")
    add_image(doc, os.path.join(SHOT, "03-scenarios.png"), "图10-3 情景列表与筛选")
    add_image(doc, os.path.join(SHOT, "04-scenario-detail.png"), "图10-4 情景详情、评价与收藏")
    body(doc, "训练页以聊天气泡呈现骗子话术，选项以卡片形式展示；到达结局后展示成绩、等级、复盘和改进建议，并可直接收藏和评价。")
    add_image(doc, os.path.join(SHOT, "05-training.png"), "图10-5 分支剧情训练")
    add_image(doc, os.path.join(SHOT, "06-result.png"), "图10-6 训练结果、复盘与评价")
    body(doc, "统计页展示训练次数、平均分、最高分、高风险选择、测验次数与最高分，并支持导出 CSV。")
    add_image(doc, os.path.join(SHOT, "07-stats.png"), "图10-7 个人训练统计")
    add_image(doc, os.path.join(SHOT, "08-knowledge.png"), "图10-8 反诈知识库")
    body(doc, "训练历史支持继续未完成训练和查看已完成记录；错题本汇总所有高风险选择，便于针对性复习。")
    add_image(doc, os.path.join(SHOT, "11-history.png"), "图10-9 训练历史与续训")
    add_image(doc, os.path.join(SHOT, "12-review.png"), "图10-10 错题本 / 风险选择")
    body(doc, "成就徽章根据训练与测验数据自动解锁；班级排行按平均分展示前 10 名；收藏页集中展示已收藏情景；满足条件后可生成并打印学习证书。")
    add_image(doc, os.path.join(SHOT, "13-achievements.png"), "图10-11 成就徽章")
    add_image(doc, os.path.join(SHOT, "14-leaderboard.png"), "图10-12 班级排行榜")
    add_image(doc, os.path.join(SHOT, "15-favorites.png"), "图10-13 我的收藏")
    add_image(doc, os.path.join(SHOT, "16-certificate.png"), "图10-14 学习证书")
    body(doc, "知识测验每次随机抽取 5 题，提交后立即判分并展示逐题解析，测验成绩同步进入个人统计和成就体系。")
    add_image(doc, os.path.join(SHOT, "17-quiz.png"), "图10-15 知识测验")
    add_image(doc, os.path.join(SHOT, "18-quiz-result.png"), "图10-16 测验结果与解析")
    body(doc, "后台管理提供系统概览、情景上下架、用户查看、知识维护、公告管理和情景评价查看。")
    add_image(doc, os.path.join(SHOT, "09-admin-dashboard.png"), "图10-17 后台管理概览")
    add_image(doc, os.path.join(SHOT, "10-admin-scenarios.png"), "图10-18 情景管理")
    add_image(doc, os.path.join(SHOT, "19-admin-announcements.png"), "图10-19 公告管理")
    add_image(doc, os.path.join(SHOT, "20-admin-reviews.png"), "图10-20 情景评价查看")

    heading(doc, "10.4 核心实现说明", 2)
    body(doc, "①评分算法：每次决策满分 20 分，按决策次数归一化为百分制；②知识测验：随机抽题，判分逻辑抽成纯函数，提交后保存测验记录并返回逐题解析；③学习互动：收藏使用联合主键防重复，评价使用唯一约束实现“一人一评”，公告支持启用/停用；④激励体系：成就、排行和证书均由训练与测验数据实时计算，规则可配置；⑤权限控制：训练与结果路由校验记录归属，后台路由使用 role_required；⑥数据一致性：submit_option 在同一事务中更新记录和写入答案；⑦历史可追溯：训练答案保存题目与反馈快照。")
    body(doc, "安全方面，密码使用 werkzeug 的 generate_password_hash 加盐哈希，会话 Cookie 设置 HttpOnly 和 SameSite=Lax；登录 next 参数只允许站内路径，避免开放重定向。隐私方面，系统只收集姓名和班级，不收集身份证号、手机号等敏感信息。")

    heading(doc, "10.5 测试与验收", 2)
    add_table(
        doc,
        ["验收项", "验收标准", "结果"],
        [
            ["系统启动", "python app.py 后 3 秒内可访问", "通过"],
            ["核心流程", "登录→选情景→训练→结果→统计", "通过"],
            ["知识测验", "随机 5 题，提交后判分并显示解析", "通过"],
            ["学习互动", "收藏、评价、公告、历史、错题本可用", "通过"],
            ["激励体系", "成就、排行、证书按规则生成", "通过"],
            ["权限", "学生访问后台返回 403", "通过"],
            ["数据一致性", "训练/测验结果同步进入统计与成就", "通过"],
            ["单元测试", "119 项全部通过", "通过"],
            ["覆盖率", "语句覆盖率 ≥80%", "91%，通过"],
            ["兼容性", "Chrome/Edge 正常显示", "通过"],
            ["异常处理", "非法选项、越权访问、重复评价有明确提示", "通过"],
        ],
        "表10-2 项目验收表",
        widths=[3.8, 8.5, 3.5],
    )

    heading(doc, "10.6 部署与运行", 2)
    code_block(
        doc,
        """# 1. 安装依赖
python -m pip install -r requirements.txt

# 2. 启动系统（首次启动自动建表并写入演示数据）
python app.py

# 3. 访问
http://127.0.0.1:5000

# 演示账号
学生：student01 / Student@123
教师：teacher01 / Teacher@123
管理员：admin / Admin@123""",
        "代码10-1 部署与运行说明",
    )

    heading(doc, "10.7 交付物清单", 2)
    add_table(
        doc,
        ["交付物", "形式", "说明"],
        [
            ["源代码", "campus_antifraud/", "Flask 应用、模板、静态资源、测试"],
            ["实验报告", "DOCX", "实验1-10"],
            ["软件需求规格说明书", "DOCX", "按参考模板撰写"],
            ["需求调研提纲", "DOCX", "问卷 26 题 + 四类访谈提纲"],
            ["UML 与设计图", "PNG + PUML", "用例图、类图、时序图、E-R、活动图、状态图等 14 张"],
            ["测试报告", "pytest 输出、覆盖率 HTML", "119 项测试，91% 覆盖率"],
            ["界面截图", "PNG", "20 张，覆盖训练、测验、互动、激励与后台"],
            ["Git 仓库", "本地仓库", "master/dev/feature 分支与合并记录，待推送 GitHub"],
        ],
        "表10-3 交付物清单",
        widths=[4.0, 4.0, 7.5],
    )

    heading(doc, "10.8 项目总结与展望", 2)
    body(doc, "本项目完成了从需求到测试的完整闭环，系统可以实际运行并演示。v2.0 在核心训练闭环之外，增加了知识测验、训练历史、错题本、收藏、评价、成就、排行、证书、公告、CSV 导出和 JSON API，功能覆盖“学—练—测—评—激励”完整链路。")
    body(doc, "不足与改进方向：①情景剧本目前为静态配置，后续可引入可视化剧本编辑器，让辅导员自行维护；②评分只考虑选项分值，未考虑反应时间与连续错误，可增加更细的维度；③可接入学校统一身份认证，支持班级批量导入；④可引入大模型生成个性化剧情，但需做好内容审核与安全边界；⑤可增加移动端 PWA 与离线训练。")

    heading(doc, "10.9 答辩准备", 2)
    add_table(
        doc,
        ["问题", "回答要点"],
        [
            ["为什么选择这个题目？", "校园诈骗高发，传统宣传参与度低；情景模拟能让学生在安全环境中体验骗局，数据可量化。"],
            ["为什么用 Flask + SQLite？", "课程演示需要零配置、易部署；Flask 分层清晰，SQLite 单文件便于携带。后续可替换 MySQL。"],
            ["评分算法如何保证公平？", "每次决策满分 20，按决策次数归一化；等级阈值固定；不同长度情景可横向比较。"],
            ["如何防止学生查看他人成绩？", "所有训练/结果路由都传入当前用户 ID，服务层用 user_id 过滤记录，查不到按不存在处理。"],
            ["如何保证历史记录不被剧本修改影响？", "training_answers 保存选项文本、分值和反馈快照，剧本更新不影响历史。"],
            ["系统有哪些安全措施？", "密码加盐哈希、会话 Cookie HttpOnly/SameSite、角色校验、站内跳转校验、参数化 SQL。"],
            ["测试覆盖了哪些场景？", "119 项测试，覆盖评分、认证、训练、测验、互动、成就、证书、权限与跨模块流程，覆盖率 91%。"],
            ["知识测验如何防止题目泄露？", "每次随机抽取 5 题，答案只保存在服务端；提交后才返回正确答案与解析。"],
            ["成就和证书如何判定？", "成就按训练次数、满分、场景覆盖、风险次数和测验最高分计算；证书要求完成 3 个情景且平均分 ≥80。"],
            ["实验7的团队协作怎么做的？", "模拟双人协作，创建 dev、feature/quiz、feature/engagement 分支，合并时在 app.py/schema.sql/seed_data.py 产生冲突，保留双方功能并重新跑通 119 项测试。"],
            ["项目最大的难点？", "训练流程的状态推进与越权校验；以及把评分、判分逻辑从路由中抽离，保证可测试性。"],
            ["如果继续做，优先做什么？", "可视化剧本编辑器、班级批量导入、移动端适配、更多真实案例与 AI 个性化剧情。"],
        ],
        "表10-4 答辩问题准备",
        widths=[5.5, 10.0],
        font_size=8.5,
    )
    body(doc, "演示建议：先用学生账号完成一局刷单情景，展示结果页；再切换到教师账号查看班级统计；最后用管理员账号演示情景上下架。整个演示控制在 8 分钟以内。")
    page_break(doc)


def main():
    doc = setup_document("校园反诈情景模拟与训练系统-软件工程实验报告")
    title_page(doc)
    experiment_1(doc)
    experiment_2(doc)
    experiment_3(doc)
    experiment_4(doc)
    experiment_5(doc)
    experiment_6(doc)
    experiment_7(doc)
    experiment_8(doc)
    experiment_9(doc)
    experiment_10(doc)
    doc.save(OUT)
    print("saved", OUT)


if __name__ == "__main__":
    main()
