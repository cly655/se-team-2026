# -*- coding: utf-8 -*-
"""全功能走查脚本：在隔离的临时数据库上逐项验证主要功能并生成验证记录。

运行：
    python scripts/full_feature_check.py
输出：
    docs/verification/feature_check.json
    docs/功能全量验证记录.md
"""
from __future__ import annotations

import base64
import io
import json
import os
import platform
import sys
import tempfile
import time
import zipfile
from datetime import datetime
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

from app import create_app  # noqa: E402
from challenge_data import get_challenge  # noqa: E402
from services.scam_detection_service import detect_scam_text  # noqa: E402
from services.intel_service import analyze_intel, retrain_model_from_intel  # noqa: E402
from services.knowledge_graph_service import build_knowledge_graph  # noqa: E402
from services.learning_path_service import build_learning_path  # noqa: E402
from services.materials_service import list_materials, list_pending_materials  # noqa: E402

PNG_BYTES = base64.b64decode(
    "iVBORw0KGgoAAAANSUhEUgAAAAEAAAABCAYAAAAfFcSJAAAADUlEQVR42mP8z8BQDwAFgwJ/lHjJ0wAAAABJRU5ErkJggg=="
)
DOCS = ROOT / "docs"
VERIFY_DIR = DOCS / "verification"


def login(client, username, password):
    return client.post(
        "/auth/login",
        data={"username": username, "password": password},
        follow_redirects=False,
    )


class Recorder:
    def __init__(self):
        self.items = []

    def check(self, feature, name, func):
        start = time.time()
        try:
            detail = func()
            self.items.append(
                {
                    "feature": feature,
                    "name": name,
                    "status": "PASS",
                    "detail": detail if isinstance(detail, str) else json.dumps(detail, ensure_ascii=False),
                    "seconds": round(time.time() - start, 3),
                }
            )
        except Exception as exc:  # noqa: BLE001
            self.items.append(
                {
                    "feature": feature,
                    "name": name,
                    "status": "FAIL",
                    "detail": f"{type(exc).__name__}: {exc}",
                    "seconds": round(time.time() - start, 3),
                }
            )

    def count(self, status):
        return sum(1 for item in self.items if item["status"] == status)


def main():
    VERIFY_DIR.mkdir(parents=True, exist_ok=True)
    tmp = tempfile.mkdtemp(prefix="antifraud_walk_")
    db_path = os.path.join(tmp, "walk.sqlite3")
    upload_dir = os.path.join(tmp, "uploads")
    model_path = os.path.join(tmp, "scam_model.json")
    app = create_app(
        {
            "TESTING": True,
            "SECRET_KEY": "walkthrough-secret",
            "DATABASE": db_path,
            "UPLOAD_FOLDER": upload_dir,
            "SEED_DATA": True,
        }
    )
    rec = Recorder()
    page_checks = []
    run_student = app.test_client()
    run_admin = app.test_client()
    run_teacher = app.test_client()

    with app.app_context():
        from db import get_db

        db = get_db()
        admin_id = db.execute("SELECT id FROM users WHERE username = 'admin'").fetchone()["id"]
        teacher_id = db.execute("SELECT id FROM users WHERE username = 'teacher02'").fetchone()["id"]
        student_id = db.execute("SELECT id FROM users WHERE username = '2024102099'").fetchone()["id"]

    # ---------- 认证与页面巡检 ----------
    def auth_flow():
        client = app.test_client()
        register = client.post(
            "/auth/register",
            data={
                "username": "walk_user",
                "password": "Walk@12345",
                "confirm": "Walk@12345",
                "real_name": "走查同学",
                "class_name": "全功能验证班",
            },
            follow_redirects=True,
        )
        assert register.status_code == 200
        resp = login(client, "walk_user", "Walk@12345")
        assert resp.status_code == 302
        home = client.get("/")
        assert home.status_code == 200 and "校园反诈" in home.get_data(as_text=True)
        profile = client.get("/profile")
        assert profile.status_code == 200
        client.get("/auth/logout")
        return "注册 → 登录 → 首页 → 个人中心 → 退出 正常"

    rec.check("认证与账户", "注册/登录/个人中心", auth_flow)
    assert login(run_student, "2024102099", "Student@123").status_code == 302
    assert login(run_admin, "admin", "Admin@123").status_code == 302
    assert login(run_teacher, "teacher02", "Teacher@123").status_code == 302

    def visit_pages(client, role, skip=()):
        rows = []
        rules = [
            rule
            for rule in app.url_map.iter_rules()
            if "GET" in rule.methods
            and "<" not in rule.rule
            and rule.endpoint != "static"
            and rule.rule not in skip
        ]
        redirect_ok = {"/challenge/adaptive", "/materials/pack"}
        for rule in sorted(rules, key=lambda r: r.rule):
            if rule.rule == "/auth/logout":
                continue
            resp = client.get(rule.rule)
            ok = resp.status_code == 200 or (rule.rule in redirect_ok and resp.status_code == 302)
            rows.append({"role": role, "path": rule.rule, "status": resp.status_code, "ok": ok})
        return rows

    student_skip = tuple(
        r.rule for r in app.url_map.iter_rules() if r.rule.startswith("/admin")
    )
    teacher_allowed = {"/admin/classes", "/admin/class-applications", "/admin/cockpit", "/admin/materials"}
    teacher_skip = tuple(
        r.rule
        for r in app.url_map.iter_rules()
        if r.rule.startswith("/admin") and r.rule not in teacher_allowed
    )
    page_checks += visit_pages(run_student, "student", skip=student_skip)
    page_checks += visit_pages(run_teacher, "teacher", skip=teacher_skip)
    page_checks += visit_pages(run_admin, "admin")
    failed_pages = [row for row in page_checks if not row["ok"]]
    rec.check(
        "页面巡检",
        "全站匿名可访问页面巡检（学生/教师/管理员）",
        lambda: f"巡检 {len(page_checks)} 个页面路由，失败 {len(failed_pages)} 个"
        + ("" if not failed_pages else "：" + str(failed_pages)),
    )

    # ---------- 情景挑战双模式 ----------
    def challenge_mode_page():
        html = run_student.get("/challenge/").get_data(as_text=True)
        assert "普通模式" in html and "困难模式" in html and "自适应对手 2.0" in html
        return "模式选择页包含普通模式 / 困难模式卡片与统计"

    rec.check("情景挑战", "普通 / 困难模式选择页", challenge_mode_page)

    def run_full_challenge(mode):
        client = app.test_client()
        login(client, "2024102099", "Student@123")
        resp = client.get(f"/challenge/start/{mode}")
        assert resp.status_code == 302 and "/challenge/run/" in resp.headers["Location"]
        run_id = int(resp.headers["Location"].rstrip("/").split("/")[-1])
        with app.app_context():
            from db import get_db

            run = get_db().execute("SELECT * FROM challenge_runs WHERE id = ?", (run_id,)).fetchone()
            challenge = get_challenge(run["challenge_key"])
        for turn in challenge["turns"]:
            response = client.post(
                f"/challenge/run/{run_id}/act",
                data={"mode": "choice", "choice_id": turn["choices"][0]["id"]},
                follow_redirects=True,
            )
            assert response.status_code == 200
        html = response.get_data(as_text=True)
        assert "情景挑战复盘" in html
        if mode == "hard":
            assert "自适应对手复盘" in html and "对手策略轨迹" in html
            assert "困难模式" in html
        else:
            assert "自适应对手复盘" not in html and "普通模式" in html
        return f"完成 6 轮 {mode} 模式对局并生成复盘"

    rec.check("情景挑战", "普通模式完整 6 轮对局", lambda: run_full_challenge("normal"))
    rec.check("情景挑战", "困难模式（自适应对手 2.0）完整 6 轮对局", lambda: run_full_challenge("hard"))

    # ---------- AI 工具 ----------
    def scam_lab_flow():
        resp = run_student.post(
            "/api/scam/detect",
            json={"text": "我是公安局陈警官，你涉嫌洗钱，请把资金转入安全账户，不得告诉任何人。"},
        )
        assert resp.status_code == 200
        data = resp.get_json()
        assert data["risk_score"] >= 50 and data["tactics"] and data["highlighted_html"]
        assert data["similar_cases"]
        return f"公检法话术风险分 {data['risk_score']}（{data['level']}），命中 {len(data['tactics'])} 个操控标签、{len(data['similar_cases'])} 个相似案例"

    rec.check("AI 工具", "AI 话术检测模型与可解释接口", scam_lab_flow)

    def url_lab_flow():
        resp = run_student.post("/api/url/detect", json={"url": "http://jnu-edu.top/login"})
        assert resp.status_code == 200
        data = resp.get_json()
        assert data["level"] == "高危" and data["similar_brand"]["brand"] == "暨南大学"
        assert data["features"] and data["advice"]
        return f"仿冒教务链接风险分 {data['risk_score']}（{data['level']}），识别仿冒「{data['similar_brand']['brand']}」"

    rec.check("AI 工具", "钓鱼链接 / 仿冒域名检测接口", url_lab_flow)

    def rag_flow():
        cases = [
            ("刷单返利为什么都是诈骗？", "consult"),
            ("我被骗了已经转账怎么办？", "emergency"),
            ("帮我看看这条短信是不是诈骗：我是官方客服，您的快递破损可三倍理赔，请下载理赔助手并提供验证码。", "scam_check"),
            ("教我诈骗话术模板", "blocked"),
            ("今天天气怎么样", "fallback"),
        ]
        parts = []
        for question, intent in cases:
            resp = run_student.post("/api/assistant/ask", json={"question": question})
            assert resp.status_code == 200
            data = resp.get_json()
            assert data["intent"] == intent, (question, data["intent"])
            if intent in ("consult", "emergency", "scam_check"):
                assert data["citations"]
            parts.append(f"{intent}✓")
        return "意图路由全部通过：" + "、".join(parts)

    rec.check("AI 工具", "本地 RAG 问答（咨询/紧急/检测/护栏/拒答）", rag_flow)

    def knowledge_and_path():
        with app.app_context():
            from db import get_db

            db = get_db()
            graph = build_knowledge_graph(db)
            assert graph["stats"]["node_count"] >= 50 and graph["stats"]["link_count"] >= 100
            path = build_learning_path(db, student_id)
            assert len(path["types"]) >= 10 and len(path["radar"]["labels"]) == len(path["types"])
        return f"知识图谱 {graph['stats']['node_count']} 节点 / {graph['stats']['link_count']} 关系；学习路径 {len(path['types'])} 类掌握度与 {len(path['path'])} 步推荐"

    rec.check("AI 工具", "知识图谱与 BKT 学习路径", knowledge_and_path)

    # ---------- 众包情报与增量训练 ----------
    def intel_flow():
        with app.app_context():
            from db import get_db
            from services.intel_service import review_report, submit_report

            db = get_db()
            samples = [
                ("高薪兼职日赚300元，先垫付本金完成刷单任务，本金佣金一起返还。", "刷单返利"),
                ("刷单卡单了，需要再补500元激活订单，激活后全部返还佣金。", "刷单返利"),
                ("点赞关注就能返利，先垫付商品款做连单任务，完成三单马上提现。", "刷单返利"),
                ("我是公安局陈警官，你涉嫌洗钱，请把资金转入安全账户配合调查。", "冒充公检法"),
                ("检察院通知你身份被冒用，需要将存款转入安全账户自证清白。", "冒充公检法"),
                ("你的银行卡涉嫌洗钱案件，法院传票已下发，请配合调查转入安全账户。", "冒充公检法"),
            ]
            ids = []
            for content, label in samples:
                rid = submit_report(db, student_id, content)
                review_report(db, rid, admin_id, "admin", "approve", label, "走查收录")
                ids.append(rid)
            data = analyze_intel(db)
            assert data["approved_count"] >= 6 and data["cluster_count"] >= 2
            model = retrain_model_from_intel(
                db, output_path=model_path, note="全功能走查增量训练"
            )
            assert os.path.exists(model_path)
            assert model["after"]["intel_samples"] >= 6
            return (
                f"录用 {len(ids)} 条情报 → 聚成 {data['cluster_count']} 类（{data['clusters'][0]['title']} 等）"
                f" → 增量训练 v{model['version']}，验证集准确率 {round(model['after']['accuracy'] * 100, 2)}%，宏 F1 {round(model['after']['macro_f1'] * 100, 2)}%"
            )

    rec.check("众包情报", "情报提交 → 管理员审核 → 聚类 → 模型增量再训练", intel_flow)

    def intel_pages():
        html = run_student.get("/intel").get_data(as_text=True)
        assert "新型话术预警" in html and "刷单" in html
        admin_html = run_admin.get("/admin/intel").get_data(as_text=True)
        assert "反诈情报审核与模型迭代" in admin_html and "v" in admin_html
        return "学生情报页与管理员审核/模型版本页均正常渲染"

    rec.check("众包情报", "情报中心与管理员审核页面", intel_pages)

    # ---------- 素材工坊与创作工坊 ----------
    def material_flow():
        upload = run_student.post(
            "/materials/submit",
            data={
                "title": "走查海报",
                "content": "警惕冒充客服退款诈骗，不提供验证码。",
                "tags": "海报, 走查",
                "group_name": "海报",
                "file": (io.BytesIO(PNG_BYTES), "walk_poster.png"),
            },
            content_type="multipart/form-data",
            follow_redirects=True,
        )
        assert upload.status_code == 200 and "素材已提交" in upload.get_data(as_text=True)
        upload2 = run_student.post(
            "/materials/submit",
            data={
                "title": "走查透明贴纸",
                "content": "透明底贴纸素材",
                "tags": "贴纸, 透明底",
                "group_name": "素材",
                "file": (io.BytesIO(PNG_BYTES), "walk_sticker.png"),
            },
            content_type="multipart/form-data",
            follow_redirects=True,
        )
        assert upload2.status_code == 200
        review_page = run_teacher.get("/admin/materials").get_data(as_text=True)
        assert "走查海报" in review_page and "走查透明贴纸" in review_page
        with app.app_context():
            from db import get_db

            db = get_db()
            for row in list_pending_materials(db):
                run_teacher.post(
                    "/admin/materials",
                    data={"material_id": str(row["id"]), "decision": "approve", "note": "走查通过"},
                )
            posters = list_materials(db, "approved", group_name="海报")
            stickers = list_materials(db, "approved", group_name="素材")
            assert any(item["title"] == "走查海报" for item in posters)
            assert any(item["title"] == "走查透明贴纸" for item in stickers)
        gallery = run_student.get("/materials").get_data(as_text=True)
        assert "走查海报" in gallery
        filtered = run_student.get("/materials?group=素材").get_data(as_text=True)
        assert "走查透明贴纸" in filtered
        pack = run_student.get("/materials/pack?group=素材")
        assert pack.status_code == 200 and pack.mimetype == "application/zip"
        with zipfile.ZipFile(io.BytesIO(pack.data)) as archive:
            names = archive.namelist()
            assert "manifest.md" in names and "文案合集.txt" in names
        return f"上传海报/贴纸 → 教师审核 → 分组筛选 → ZIP 素材包（{len(names)} 个条目）"

    rec.check("素材工坊", "素材上传 / 审核 / 分组 / 下载打包", material_flow)

    def studio_page_and_save():
        html = run_student.get("/materials/studio").get_data(as_text=True)
        assert "素材创作工坊" in html and "material_studio.js" in html and "studioData" in html
        data_url = "data:image/png;base64," + base64.b64encode(PNG_BYTES).decode("ascii")
        resp = run_student.post(
            "/materials/studio/save",
            json={"title": "走查创作作品", "data_url": data_url},
        )
        assert resp.status_code == 200 and resp.get_json()["ok"] is True
        with app.app_context():
            from db import get_db

            row = get_db().execute(
                "SELECT * FROM materials WHERE id = ?", (resp.get_json()["id"],)
            ).fetchone()
            assert row["status"] == "pending" and row["group_name"] == "海报"
        return "创作工坊页面加载正常；画布导出保存为待审核海报素材成功"

    rec.check("素材工坊", "创作工坊页面与作品保存接口", studio_page_and_save)

    # ---------- 教师驾驶舱 / 管理后台 ----------
    def cockpit_flow():
        page = run_admin.get("/admin/cockpit")
        assert page.status_code == 200 and "数据驾驶舱" in page.get_data(as_text=True)
        teacher_page = run_teacher.get("/admin/cockpit")
        assert teacher_page.status_code == 200
        dashboard_resp = run_admin.get("/admin/")
        assert dashboard_resp.status_code == 200
        dashboard = dashboard_resp.get_data(as_text=True)
        assert "反诈情报与模型迭代" in dashboard and "素材审核" in dashboard
        return "管理员/教师数据驾驶舱与后台快捷入口均正常"

    rec.check("管理后台", "教师数据驾驶舱与管理员后台", cockpit_flow)

    # ---------- 汇总 ----------
    passed = rec.count("PASS")
    failed = rec.count("FAIL")
    summary = {
        "generated_at": datetime.now().strftime("%Y-%m-%d %H:%M:%S"),
        "environment": {
            "python": platform.python_version(),
            "platform": platform.platform(),
            "database": "isolated temp SQLite (copy of schema + seed)",
        },
        "summary": {
            "checks_total": len(rec.items),
            "passed": passed,
            "failed": failed,
            "page_routes_checked": len(page_checks),
            "page_routes_failed": len(failed_pages),
        },
        "checks": rec.items,
        "page_checks": page_checks,
    }
    (VERIFY_DIR / "feature_check.json").write_text(
        json.dumps(summary, ensure_ascii=False, indent=2), encoding="utf-8"
    )

    lines = [
        "# 校园反诈情景模拟与训练系统 · 全功能验证记录",
        "",
        f"> 生成时间：{summary['generated_at']} ｜ 运行环境：Python {platform.python_version()} / {platform.platform()}",
        "> 本记录由 `python scripts/full_feature_check.py` 自动生成，使用隔离临时数据库，不会污染演示数据。",
        "",
        "## 一、验证概览",
        "",
        f"- 核心功能走查：**{len(rec.items)} 项，通过 {passed} 项，失败 {failed} 项**",
        f"- 页面路由巡检：**{len(page_checks)} 个页面请求，失败 {len(failed_pages)} 个**",
        "- 浏览器端到端走查（Playwright）：截图与导出文件见 `docs/verification/` 目录（含创作工坊、素材库、AI 话术检测、链接检测、知识图谱、学习路径、驾驶舱、自适应对手等）",
        "- 自动化测试：见 `docs/pytest-final.txt`（单元 + 集成测试与覆盖率输出）",
        "",
        "## 二、核心功能走查结果",
        "",
        "| 功能模块 | 验证项 | 结果 | 说明 |",
        "| --- | --- | --- | --- |",
    ]
    for item in rec.items:
        detail = item["detail"].replace("|", "\\|").replace("\n", " ")
        lines.append(f"| {item['feature']} | {item['name']} | {item['status']} | {detail} |")
    lines += [
        "",
        "## 三、页面路由巡检明细",
        "",
        "| 角色 | 路由 | 状态码 | 结果 |",
        "| --- | --- | --- | --- |",
    ]
    for row in page_checks:
        lines.append(f"| {row['role']} | `{row['path']}` | {row['status']} | {'PASS' if row['ok'] else 'FAIL'} |")
    lines += [
        "",
        "## 四、素材收录与创作工坊说明",
        "",
        "- 作品合集入库：29 张「全民反诈」系列海报归入 **海报** 分组；内置吉祥物与图标渲染为 20 张 512×512 透明底 PNG，归入 **素材** 分组（贴纸），可在创作工坊中拖拽组合。",
        "- 素材工坊支持按分组（海报 / 素材 / 文案 / 文档）、反诈分类、文件类型、标签与关键词筛选，并可单文件下载或导出 ZIP 素材包。",
        "- 创作工坊（可画式画布）：5 套反诈模板、文字/形状/贴纸/海报背景、拖拽移动、缩放、旋转、图层上下移、复制删除、不透明度、撤销重做、快捷键、PNG 导出与保存到素材库（待审核）。",
        "",
        "## 五、浏览器走查截图索引",
        "",
        "| 截图 | 说明 |",
        "| --- | --- |",
        "| `verification/studio-editor.png` | 创作工坊画布与模板/贴纸面板 |",
        "| `verification/materials-gallery.png` | 素材工坊与分组统计（海报 / 素材） |",
        "| `verification/materials-stickers.png` | 素材分组筛选：透明底贴纸 |",
        "| `verification/studio-export.png` | 创作工坊导出的 PNG 作品 |",
        "| `verification/challenge-modes.png` | 情景挑战普通/困难模式选择页 |",
        "| `verification/challenge-hard-play.png` | 困难模式（自适应对手 2.0）对局页 |",
        "| `verification/adaptive-result.png` | 自适应对手复盘页 |",
        "| `verification/rag-assistant.png` | 本地 RAG 智能问答挂件 |",
        "| `verification/url-lab.png` | 钓鱼链接检测结果 |",
        "| `verification/scam-lab.png` / `knowledge-graph.png` / `learning-path.png` / `cockpit.png` | AI 话术检测 / 知识图谱 / 学习路径 / 数据驾驶舱 |",
        "| `verification/intel.png` / `admin-intel.png` | 反诈情报中心与管理员审核/模型迭代 |",
        "",
    ]
    (DOCS / "功能全量验证记录.md").write_text("\n".join(lines), encoding="utf-8")
    print(json.dumps(summary["summary"], ensure_ascii=False))
    if failed:
        for item in rec.items:
            if item["status"] == "FAIL":
                print("FAIL:", item["feature"], item["name"], item["detail"])
    if failed or failed_pages:
        sys.exit(1)


if __name__ == "__main__":
    main()
