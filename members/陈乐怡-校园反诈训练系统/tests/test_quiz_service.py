"""知识测验服务单元测试。"""
import json

from services.quiz_service import (
    get_questions_by_ids,
    get_quiz_questions,
    grade_quiz,
    quiz_stats,
    save_attempt,
)


def question(qid, answer, **kwargs):
    data = {
        "id": qid,
        "question": f"题目{qid}",
        "fraud_type": "刷单返利",
        "category": "knowledge",
        "question_type": "single",
        "option_a": "A",
        "option_b": "B",
        "option_c": "C",
        "option_d": "D",
        "answer": answer,
        "keywords": "",
        "points": 10,
        "analysis": "解析",
    }
    data.update(kwargs)
    return data


class TestGradeQuiz:
    def test_all_correct(self):
        questions = [question(1, "A"), question(2, "B")]
        result = grade_quiz(questions, {"1": "A", "2": "B"})
        assert result["score"] == 100
        assert result["correct"] == 2
        assert all(item["is_correct"] for item in result["details"])

    def test_all_wrong(self):
        questions = [question(1, "A"), question(2, "B")]
        result = grade_quiz(questions, {"1": "B", "2": "C"})
        assert result["score"] == 0
        assert result["correct"] == 0

    def test_partial_and_lowercase(self):
        questions = [question(1, "A"), question(2, "B")]
        result = grade_quiz(questions, {"1": "a", "2": "C"})
        assert result["score"] == 50
        assert result["correct"] == 1

    def test_empty_questions(self):
        result = grade_quiz([], {})
        assert result == {"total": 0, "correct": 0, "score": 0, "details": []}

    def test_multiple_choice_order_insensitive(self):
        item = question(1, "ABC", question_type="multi")
        full = grade_quiz([item], {"1": "CBA"})
        assert full["score"] == 100
        assert full["details"][0]["is_correct"] is True

        partial = grade_quiz([item], {"1": "AC"})
        assert partial["score"] == 0
        assert partial["details"][0]["is_correct"] is False

    def test_blank_requires_keywords(self):
        keywords = json.dumps(
            [
                {"label": "不转账", "words": ["不转账", "拒绝转账"], "points": 5},
                {"label": "验证码", "words": ["验证码"], "points": 5},
            ],
            ensure_ascii=False,
        )
        item = question(
            1, "不转账，也不提供验证码", question_type="blank", keywords=keywords
        )
        full = grade_quiz([item], {"1": "我不转账，也绝不提供验证码"})
        assert full["score"] == 100
        assert full["details"][0]["earned"] == 10
        assert full["details"][0]["question_type"] == "blank"
        assert full["details"][0]["keyword_hits"] == ["不转账", "验证码"]

        partial = grade_quiz([item], {"1": "我不转账"})
        assert partial["score"] == 50
        assert partial["details"][0]["earned"] == 5
        assert partial["details"][0]["keyword_hits"] == ["不转账"]

        none = grade_quiz([item], {"1": "这题我不会写，随便说点什么"})
        assert none["score"] == 0
        assert none["details"][0]["keyword_hits"] == []

    def test_scenario_free_uses_ai_scoring(self):
        item = question(1, "参考回答", question_type="free", category="scenario")
        safe = grade_quiz(
            [item],
            {"1": "我不转账也不提供验证码，先打电话给辅导员核实，然后拨打96110举报"},
        )
        detail = safe["details"][0]
        assert detail["ai_score"] >= 80
        assert detail["earned"] >= 8
        assert detail["comment"]
        assert safe["score"] >= 80

        risky = grade_quiz([item], {"1": "好的，我马上转过去，验证码也发给你"})
        assert risky["details"][0]["ai_score"] <= 40
        assert risky["score"] <= 40

        blank = grade_quiz([item], {"1": ""})
        assert blank["score"] == 0
        assert "未作答" in blank["details"][0]["comment"]


class TestQuestionQuery:
    def test_get_quiz_questions(self, db):
        questions = get_quiz_questions(db, 5)
        assert len(questions) == 5

    def test_default_quiz_is_ten_mixed_questions(self, db):
        questions = get_quiz_questions(db)
        assert len(questions) == 10
        types = [item["question_type"] for item in questions]
        assert types.count("single") == 4
        assert types.count("multi") == 3
        assert types.count("blank") == 2
        assert types.count("free") == 1
        blanks = [item for item in questions if item["question_type"] == "blank"]
        frees = [item for item in questions if item["question_type"] == "free"]
        assert all(item["category"] == "knowledge" for item in blanks)
        assert all(item["category"] == "scenario" for item in frees)

    def test_get_quiz_questions_limit(self, db):
        questions = get_quiz_questions(db, 100)
        assert len(questions) == 50

    def test_get_questions_by_ids_keeps_order(self, db):
        rows = db.execute("SELECT id FROM quiz_questions ORDER BY id LIMIT 3").fetchall()
        ids = [row["id"] for row in rows]
        questions = get_questions_by_ids(db, list(reversed(ids)))
        assert [item["id"] for item in questions] == list(reversed(ids))

    def test_get_questions_by_ids_empty(self, db):
        assert get_questions_by_ids(db, []) == []


class TestAttempts:
    def test_save_and_stats(self, db):
        save_attempt(db, 4, 5, 4, 80)
        save_attempt(db, 4, 5, 5, 100)
        stats = quiz_stats(db, 4)
        assert stats["count"] == 2
        assert stats["best"] == 100
        assert stats["avg"] == 90.0
        assert len(stats["recent"]) == 2
