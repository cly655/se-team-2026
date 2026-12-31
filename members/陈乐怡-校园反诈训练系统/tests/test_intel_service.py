"""众包反诈情报：聚类、审核、增量再训练与路由测试。"""
import json

import pytest

from services.auth_service import register
from services.intel_service import (
    IntelError,
    analyze_intel,
    list_my_reports,
    list_pending_reports,
    retrain_model_from_intel,
    review_report,
    submit_report,
)


def uid(db, username):
    return db.execute("SELECT id FROM users WHERE username = ?", (username,)).fetchone()["id"]


def make_student(db, username="reporter", real_name="情报员"):
    return register(db, username, "Passw0rd", real_name)


刷单_TEXTS = [
    "高薪兼职日赚300元，先垫付本金完成刷单任务，本金佣金一起返还。",
    "刷单卡单了，需要再补500元激活订单，激活后全部返还佣金。",
    "点赞关注就能返利，先垫付商品款做连单任务，完成三单马上提现。",
]
公检法_TEXTS = [
    "我是公安局陈警官，你涉嫌洗钱，请把资金转入安全账户配合调查。",
    "检察院通知你身份被冒用，需要将存款转入安全账户自证清白，不得告诉他人。",
    "你的银行卡涉嫌洗钱案件，法院传票已下发，请配合调查转入安全账户。",
]


class TestIntelClustering:
    def test_submit_validation_and_duplicate(self, db):
        student_id = make_student(db)
        with pytest.raises(IntelError, match="请输入"):
            submit_report(db, student_id, "   ")
        with pytest.raises(IntelError, match="至少输入 8 个字"):
            submit_report(db, student_id, "太短了")
        with pytest.raises(IntelError, match="不能超过 1000"):
            submit_report(db, student_id, "诈" * 1001)
        report_id = submit_report(db, student_id, 刷单_TEXTS[0])
        with pytest.raises(IntelError, match="已经提交过"):
            submit_report(db, student_id, 刷单_TEXTS[0])
        rows = list_my_reports(db, student_id)
        assert rows[0]["id"] == report_id and rows[0]["status"] == "pending"

    def test_review_permissions_and_validation(self, db):
        student_id = make_student(db)
        report_id = submit_report(db, student_id, 刷单_TEXTS[0])
        admin_id = uid(db, "admin")
        with pytest.raises(IntelError, match="只有管理员"):
            review_report(db, report_id, uid(db, "teacher02"), "teacher", "approve", "刷单返利")
        with pytest.raises(IntelError, match="操作不合法"):
            review_report(db, report_id, admin_id, "admin", "unknown", "刷单返利")
        with pytest.raises(IntelError, match="有效的诈骗类型"):
            review_report(db, report_id, admin_id, "admin", "approve", "不存在的类型")
        assert review_report(db, report_id, admin_id, "admin", "approve", "刷单返利", "确认是刷单") == "approved"
        with pytest.raises(IntelError, match="已处理"):
            review_report(db, report_id, admin_id, "admin", "reject")
        row = db.execute("SELECT * FROM intel_reports WHERE id = ?", (report_id,)).fetchone()
        assert row["status"] == "approved"
        assert row["label"] == "刷单返利"
        assert row["review_note"] == "确认是刷单"
        assert row["reviewed_by"] == admin_id
        assert row["reviewed_at"]
        assert list_pending_reports(db) == []

    def test_clusters_group_similar_new_scam_messages(self, db):
        student_id = make_student(db)
        for text in 刷单_TEXTS + 公检法_TEXTS:
            report_id = submit_report(db, student_id, text)
            review_report(db, report_id, uid(db, "admin"), "admin", "approve", "待归类")
        data = analyze_intel(db)
        assert data["approved_count"] == 6
        assert data["cluster_count"] == 2
        assert sorted(c["size"] for c in data["clusters"]) == [3, 3]
        for cluster in data["clusters"]:
            assert cluster["keywords"]
            assert cluster["examples"] and len(cluster["examples"]) <= 2
            assert cluster["fraud_type_guess"] in ("刷单返利", "冒充公检法")
        guesses = {c["fraud_type_guess"] for c in data["clusters"]}
        assert guesses == {"刷单返利", "冒充公检法"}
        assert len(data["timeline"]) == 7
        assert data["recent_total"] == 6

    def test_empty_intel_analysis(self, db):
        data = analyze_intel(db)
        assert data["total"] == 0
        assert data["clusters"] == []
        assert data["cluster_count"] == 0


class TestRetrain:
    def test_retrain_requires_labeled_reports(self, db, tmp_path):
        student_id = make_student(db)
        report_id = submit_report(db, student_id, 刷单_TEXTS[0])
        review_report(db, report_id, uid(db, "admin"), "admin", "approve", "待归类")
        with pytest.raises(IntelError, match="暂无可用于再训练"):
            retrain_model_from_intel(db, output_path=str(tmp_path / "m.json"))

    def test_retrain_exports_new_model_and_records_version(self, db, tmp_path):
        student_id = make_student(db)
        samples = [(刷单_TEXTS[0], "刷单返利"), (公检法_TEXTS[0], "冒充公检法")]
        for text, label in samples:
            report_id = submit_report(db, student_id, text)
            review_report(db, report_id, uid(db, "admin"), "admin", "approve", label)
        output = tmp_path / "retrained.json"
        result = retrain_model_from_intel(db, output_path=str(output), note="测试增量训练")
        assert result["version"] >= 2
        assert result["intel_samples"] == 2
        assert output.exists()
        model = json.loads(output.read_text(encoding="utf-8"))
        assert len(model["classes"]) == 11
        assert model["metrics"]["total_samples"] >= 431
        assert model["metrics"]["intel_samples"] == 2
        assert 0 <= model["metrics"]["accuracy"] <= 1
        versions = db.execute("SELECT * FROM model_versions ORDER BY version DESC").fetchall()
        assert versions[0]["version"] == result["version"]
        assert versions[0]["intel_samples"] == 2
        assert versions[0]["note"] == "测试增量训练"


class TestIntelRoutes:
    def test_student_submits_and_sees_alerts(self, client, db, login):
        make_student(db)
        login("reporter", "Passw0rd")
        page = client.get("/intel")
        html = page.get_data(as_text=True)
        assert page.status_code == 200
        assert "反诈情报中心" in html
        response = client.post("/intel", data={"content": 刷单_TEXTS[0]}, follow_redirects=True)
        text = response.get_data(as_text=True)
        assert "情报已提交" in text
        assert 刷单_TEXTS[0][:20] in text
        assert client.get("/admin/intel").status_code == 403

    def test_admin_reviews_via_route(self, client, db, login):
        student_id = make_student(db)
        report_id = submit_report(db, student_id, 公检法_TEXTS[0])
        login("admin", "Admin@123")
        page = client.get("/admin/intel")
        html = page.get_data(as_text=True)
        assert page.status_code == 200
        assert "反诈情报审核与模型迭代" in html
        assert "通过并入库" in html
        response = client.post(
            "/admin/intel",
            data={
                "action": "review",
                "report_id": str(report_id),
                "decision": "approve",
                "label": "冒充公检法",
                "note": "典型公检法话术",
            },
            follow_redirects=True,
        )
        text = response.get_data(as_text=True)
        assert "情报已通过审核" in text
        row = db.execute("SELECT * FROM intel_reports WHERE id = ?", (report_id,)).fetchone()
        assert row["status"] == "approved" and row["label"] == "冒充公检法"

    def test_admin_retrain_route_reports_no_data(self, client, login):
        login("admin", "Admin@123")
        response = client.post(
            "/admin/intel",
            data={"action": "retrain"},
            follow_redirects=True,
        )
        assert "暂无可用于再训练" in response.get_data(as_text=True)
