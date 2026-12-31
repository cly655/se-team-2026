"""技术亮点功能测试：AI 话术检测、反诈知识图谱、BKT 学习路径、教师数据驾驶舱。"""
import pytest

from services.cockpit_service import build_cockpit
from services.knowledge_graph_service import build_knowledge_graph
from services.learning_path_service import bkt_update, build_learning_path
from services.scam_detection_service import detect_scam_text, find_tactics, load_model


class TestScamDetectionService:
    def test_scam_text_is_detected_as_high_risk(self, db):
        text = (
            "【高薪兼职】关注公众号点赞视频一单返利10元，先垫付本金，"
            "完成后本金佣金一起返，添加客服领取任务。"
        )
        result = detect_scam_text(db, text)
        assert result["level"] == "高危"
        assert result["risk_score"] >= 80
        assert result["top_type"] == "刷单返利"
        categories = {item["category"] for item in result["tactics"]}
        assert "诱导转账" in categories
        assert "利诱诱导" in categories
        assert "<mark" in result["highlighted_html"]
        assert result["similar_cases"]
        assert result["advice"]
        assert result["top_types"]

    def test_impersonation_text_and_privacy_tactics(self, db):
        text = (
            "我是公安局陈警官，您涉嫌一起洗钱案件，请配合调查并把资金转入安全账户，"
            "不得告诉任何人，否则立即逮捕。"
        )
        result = detect_scam_text(db, text)
        assert result["level"] == "高危"
        assert result["top_type"] == "冒充公检法"
        categories = {item["category"] for item in result["tactics"]}
        assert "权威伪装" in categories
        assert "隔离控制" in categories

    def test_normal_message_is_safe(self, db):
        result = detect_scam_text(db, "明天上午八点在教室开班会，记得带笔记本和课件，不要迟到。")
        assert result["level"] == "安全"
        assert result["risk_score"] <= 15

    def test_verification_code_request_highlights_sensitive_info(self, db):
        result = detect_scam_text(db, "把验证码发给我")
        assert result["risk_score"] >= 60
        assert any(t["category"] == "索要敏感信息" for t in result["tactics"])
        assert "验证码" in result["highlighted_html"]

    def test_empty_and_too_long_text_rejected(self, db):
        with pytest.raises(ValueError, match="请输入"):
            detect_scam_text(db, "   ")
        with pytest.raises(ValueError, match="2000"):
            detect_scam_text(db, "诈" * 2001)

    def test_find_tactics_merges_overlapping_words(self):
        tactics, spans = find_tactics("先垫付保证金，再发验证码并共享屏幕")
        categories = {item["category"] for item in tactics}
        assert "诱导转账" in categories
        assert "沉没成本" in categories
        assert "索要敏感信息" in categories
        assert spans and spans == sorted(spans, key=lambda s: s[0])

    def test_model_metrics_exported(self):
        model = load_model()
        assert model["metrics"]["classes"] == len(model["classes"])
        assert model["metrics"]["accuracy"] > 0.7
        assert model["metrics"]["macro_f1"] > 0.65
        assert model["metrics"]["features"] > 500


class TestScamLabRoutes:
    def test_scam_lab_requires_login(self, client):
        response = client.get("/scam-lab")
        assert response.status_code == 302
        assert "/auth/login" in response.headers["Location"]

    def test_scam_lab_page_renders(self, client, login):
        login()
        response = client.get("/scam-lab")
        text = response.get_data(as_text=True)
        assert response.status_code == 200
        assert "AI 反诈话术检测实验室" in text
        assert "开始 AI 检测" in text
        assert "ComplementNB" in text

    def test_detect_api_returns_analysis(self, client, login):
        login()
        response = client.post(
            "/api/scam/detect",
            json={"text": "我是客服，您的快递破损可三倍赔付，请开启屏幕共享并把验证码发我。"},
        )
        payload = response.get_json()
        assert response.status_code == 200
        assert payload["risk_score"] >= 60
        assert payload["level"] in ("中危", "高危")
        assert payload["top_types"]
        assert payload["tactics"]

    def test_detect_api_empty_text_returns_400(self, client, login):
        login()
        response = client.post("/api/scam/detect", json={"text": "  "})
        assert response.status_code == 400
        assert "error" in response.get_json()


class TestKnowledgeGraph:
    def test_graph_structure_and_pagerank(self, db):
        graph = build_knowledge_graph(db)
        nodes = graph["nodes"]
        links = graph["links"]
        assert len(nodes) >= 30
        assert len(links) >= 30
        ids = {node["id"] for node in nodes}
        for link in links:
            assert link["source"] in ids and link["target"] in ids
            assert link["source"] != link["target"]
        groups = {node["group"] for node in nodes}
        assert groups == {"type", "scenario", "challenge", "tactic", "knowledge"}
        assert all(node["rank"] > 0 for node in nodes)
        tactic_labels = {node["label"] for node in nodes if node["group"] == "tactic"}
        assert "验证码" in tactic_labels
        assert graph["stats"]["top_tactics"]
        assert graph["stats"]["node_count"] == len(nodes)
        assert graph["stats"]["link_count"] == len(links)

    def test_graph_route_requires_login(self, client):
        response = client.get("/knowledge-graph")
        assert response.status_code == 302
        assert "/auth/login" in response.headers["Location"]

    def test_graph_page_renders_data(self, client, login):
        login()
        response = client.get("/knowledge-graph")
        text = response.get_data(as_text=True)
        assert response.status_code == 200
        assert "反诈知识图谱" in text
        assert 'id="graphData"' in text
        assert "PageRank" in text


class TestLearningPath:
    def test_bkt_update_direction(self):
        assert bkt_update(0.3, True) > 0.3
        assert bkt_update(0.6, False) < 0.6

    def test_learning_path_structure(self, db):
        data = build_learning_path(db, 4)
        assert len(data["types"]) == 12
        assert len(data["radar"]["labels"]) == 12
        assert 0 <= data["overall"] <= 100
        assert data["weakest"] and len(data["weakest"]) <= 3
        assert len(data["path"]) >= 3
        assert data["path"][0]["step"] == 1
        assert data["algorithm"].startswith("BKT")

    def test_training_improves_mastery(self, db):
        before = {
            item["fraud_type"]: item["mastery"]
            for item in build_learning_path(db, 4)["types"]
        }
        row = db.execute(
            "SELECT id, fraud_type FROM scenarios WHERE fraud_type = '刷单返利' LIMIT 1"
        ).fetchone()
        db.execute(
            "INSERT INTO training_records (user_id, scenario_id, points, score, level, status, "
            "current_node, decisions, risky_count, finished_at) VALUES (4, ?, 20, 100, '优秀', "
            "'finished', 'end_safe', 1, 0, datetime('now', 'localtime'))",
            (row["id"],),
        )
        db.commit()
        after = {
            item["fraud_type"]: item["mastery"]
            for item in build_learning_path(db, 4)["types"]
        }
        assert after["刷单返利"] > before["刷单返利"]

    def test_learning_path_route(self, client, login):
        assert client.get("/learning-path").status_code == 302
        login()
        response = client.get("/learning-path")
        text = response.get_data(as_text=True)
        assert response.status_code == 200
        assert "个性化学习路径" in text
        assert "掌握度雷达图" in text
        assert 'id="pathData"' in text


class TestCockpit:
    def _seed_training(self, db):
        row = db.execute(
            "SELECT id FROM scenarios WHERE fraud_type = '刷单返利' LIMIT 1"
        ).fetchone()
        cur = db.execute(
            "INSERT INTO training_records (user_id, scenario_id, points, score, level, status, "
            "current_node, decisions, risky_count, finished_at) VALUES (4, ?, 18, 90, '优秀', "
            "'finished', 'end_safe', 1, 1, datetime('now', 'localtime'))",
            (row["id"],),
        )
        record_id = cur.lastrowid
        opt = db.execute(
            "SELECT o.id, n.node_key FROM scene_options o JOIN scene_nodes n ON n.id = o.node_id "
            "WHERE n.scenario_id = ? AND o.score = 0 ORDER BY o.id LIMIT 1",
            (row["id"],),
        ).fetchone()
        if opt:
            db.execute(
                "INSERT INTO training_answers (record_id, node_key, option_id, score, is_risky, feedback) "
                "VALUES (?, ?, ?, 0, 1, '高风险选择')",
                (record_id, opt["node_key"], opt["id"]),
            )
        db.commit()

    def test_empty_class_cockpit_still_builds(self, db):
        data = build_cockpit(db, "1班")
        assert data["class_name"] == "1班"
        assert len(data["trend"]) == 7
        assert data["guidance"] if False else data["advice"]

    def test_cockpit_aggregates_training_data(self, db):
        self._seed_training(db)
        data = build_cockpit(db, "网络空间安全2024级1班")
        assert data["overview"]["training_count"] >= 1
        assert data["overview"]["avg_score"] >= 80
        assert data["type_stats"][0]["fraud_type"] == "刷单返利"
        assert data["heatmap"]["classes"]
        assert data["heatmap"]["cells"]
        assert data["top_risky"]
        assert data["weak_students"]
        assert data["advice"]

    def test_cockpit_routes_permissions(self, client, login):
        assert client.get("/admin/cockpit").status_code == 302
        login()
        assert client.get("/admin/cockpit").status_code == 403
        login("teacher01", "Teacher@123")
        response = client.get("/admin/cockpit")
        text = response.get_data(as_text=True)
        assert response.status_code == 200
        assert "教师数据驾驶舱" in text
        assert "班级反诈训练态势" in text
        login("admin", "Admin@123")
        admin_text = client.get("/admin/cockpit?class=网络空间安全2024级1班").get_data(as_text=True)
        assert "教师数据驾驶舱" in admin_text
        assert 'id="cockpitData"' in admin_text
