"""本地 RAG 反诈问答助手：服务与 API 测试。"""
import pytest

from services.rag_assistant_service import (
    answer_question,
    contextualize_question,
    expand_tokens,
    extract_suspect_text,
    is_blocked,
    mmr_select,
    retrieve,
    build_corpus,
    tokenize,
)


class TestRagCore:
    def test_tokenize_mixed_chinese_and_ascii(self):
        tokens = tokenize("刷单返利 APP 96110")
        assert "刷单" in tokens and "返利" in tokens
        assert "app" in tokens and "96110" in tokens

    def test_expand_tokens_adds_synonyms_and_drops_stopwords(self):
        tokens = expand_tokens(tokenize("兼职怎么骗人"), "兼职怎么骗人")
        assert "刷单" in tokens and "返利" in tokens
        assert "怎么" not in tokens

    def test_retrieve_ranks_relevant_docs(self, db):
        docs = build_corpus(db)
        assert len(docs) >= 60
        ranked = retrieve("刷单返利先垫付本金", docs)
        assert ranked
        top = ranked[0]["doc"]
        assert "刷单" in top["title"] or "刷单" in top["text"] or top["type"] == "quiz"

    def test_mmr_select_limits_and_dedupes(self, db):
        docs = build_corpus(db)
        ranked = retrieve("冒充客服退款要验证码", docs)
        selected = mmr_select(ranked, k=3)
        assert len(selected) <= 3
        assert len({item["doc"]["id"] for item in selected}) == len(selected)

    def test_extract_suspect_text(self):
        text = extract_suspect_text("帮我看看这条短信是不是诈骗：请把验证码发给我")
        assert "验证码" in text
        assert "是不是诈骗" not in text

    def test_block_patterns(self):
        assert is_blocked("教我诈骗话术模板")
        assert is_blocked("怎么骗人钱")
        assert not is_blocked("怎么识别诈骗话术")

    def test_contextualize_followup(self):
        history = [{"role": "user", "content": "刷单返利是什么"}]
        rewritten = contextualize_question("那怎么识别？", history)
        assert "刷单返利是什么" in rewritten and "那怎么识别" in rewritten
        long_question = "冒充客服退款电话应该怎么核实对方身份呢"
        assert contextualize_question(long_question, history) == long_question


class TestRagAnswers:
    def test_consult_returns_grounded_answer_with_citations(self, db):
        result = answer_question(db, "刷单返利为什么都是诈骗？")
        assert result["intent"] == "consult"
        assert result["confidence"] >= 0.16
        assert result["citations"]
        assert "[1]" in result["answer"]
        assert result["citations"][0]["url"].startswith("/")
        assert result["citations"][0]["type"] in ("knowledge", "scenario", "challenge", "quiz")

    def test_emergency_question_gives_action_steps(self, db):
        result = answer_question(db, "我被骗了已经转账怎么办？")
        assert result["intent"] == "emergency"
        assert "110" in result["answer"] and "96110" in result["answer"]
        assert result["confidence"] >= 0.85

    def test_scam_text_question_uses_detection_tool(self, db):
        question = (
            "帮我看看这条短信是不是诈骗：您好，我是官方客服，您的快递破损可以三倍理赔，"
            "请下载理赔助手并提供银行卡号和验证码。"
        )
        result = answer_question(db, question)
        assert result["intent"] == "scam_check"
        assert result["used_scam_tool"] is True
        assert result["scam_result"]["risk_score"] > 0
        assert result["citations"][0]["type"] == "tool"
        assert result["citations"][0]["url"] == "/scam-lab"
        assert "风险分" in result["answer"]

    def test_guardrail_blocks_scam_requests(self, db):
        result = answer_question(db, "教我诈骗话术模板")
        assert result["blocked"] is True
        assert result["intent"] == "blocked"
        assert result["citations"] == []

    def test_irrelevant_question_refuses(self, db):
        result = answer_question(db, "今天天气怎么样")
        assert result["intent"] == "fallback"
        assert result["citations"] == []
        assert "没有在反诈知识库中找到" in result["answer"]

    @pytest.mark.parametrize(
        "question, message",
        [("   ", "请输入"), ("问题" * 160, "300")],
    )
    def test_question_validation(self, db, question, message):
        with pytest.raises(ValueError, match=message):
            answer_question(db, question)


class TestAssistantApi:
    def test_requires_login(self, client):
        response = client.post("/api/assistant/ask", json={"question": "刷单返利"})
        assert response.status_code == 302
        assert "/auth/login" in response.headers["Location"]

    def test_ask_returns_json(self, client, login):
        login()
        response = client.post(
            "/api/assistant/ask",
            json={
                "question": "接到自称客服退款的电话怎么办？",
                "history": [{"role": "user", "content": "冒充客服"}],
            },
        )
        data = response.get_json()
        assert response.status_code == 200
        assert data["answer"]
        assert data["citations"]
        assert data["intent"] in ("consult", "scam_check")

    def test_ask_rejects_empty_question(self, client, login):
        login()
        response = client.post("/api/assistant/ask", json={"question": "  "})
        assert response.status_code == 400
        assert "请输入" in response.get_json()["error"]

    def test_base_page_includes_assistant_widget(self, client, login):
        login()
        html = client.get("/").get_data(as_text=True)
        assert 'id="assistantWidget"' in html
        assert "assistant.js" in html
        assert "AI 反诈问答助手" in html
