"""知识测验路由集成测试。"""


class TestQuizRoutes:
    def test_quiz_requires_login(self, client):
        response = client.get("/quiz")
        assert response.status_code == 302
        assert "/auth/login" in response.headers["Location"]

    def test_quiz_page_renders(self, client, login):
        login()
        response = client.get("/quiz")
        text = response.get_data(as_text=True)
        assert response.status_code == 200
        assert "反诈知识测验" in text
        assert text.count('name="question_id"') == 10
        assert "一、单选题" in text and "二、多选题" in text
        assert "三、填空题" in text and "四、自由回答" in text
        assert "AI 语义评分" in text
        assert "关键词评分" in text

    def test_submit_all_correct(self, client, login, db):
        login()
        singles = db.execute(
            "SELECT * FROM quiz_questions WHERE question_type = 'single' ORDER BY id LIMIT 4"
        ).fetchall()
        multis = db.execute(
            "SELECT * FROM quiz_questions WHERE question_type = 'multi' ORDER BY id LIMIT 3"
        ).fetchall()
        blanks = db.execute(
            "SELECT * FROM quiz_questions WHERE question_type = 'blank' ORDER BY id LIMIT 2"
        ).fetchall()
        free_scenario = db.execute(
            "SELECT * FROM quiz_questions WHERE question_type = 'free' ORDER BY id LIMIT 1"
        ).fetchone()
        rows = list(singles) + list(multis) + list(blanks) + [free_scenario]
        assert len(rows) == 10

        data = {"question_id": [str(row["id"]) for row in rows]}
        for row in rows:
            field = f"q_{row['id']}"
            if row["question_type"] == "single":
                data[field] = row["answer"]
            elif row["question_type"] == "multi":
                data[field] = list(row["answer"])
            elif row["question_type"] == "blank":
                data[field] = row["answer"]
            else:
                data[field] = "我假装上钩，先套他的收款码，再反手举报，已经截图保存证据"

        response = client.post("/quiz", data=data)
        text = response.get_data(as_text=True)
        assert response.status_code == 200
        assert "100" in text
        assert "掌握良好" in text
        assert "关键词评分" in text
        assert "AI 语义评分" in text

        count = db.execute(
            "SELECT COUNT(*) AS c FROM quiz_attempts WHERE user_id = 4"
        ).fetchone()["c"]
        assert count == 1

    def test_blank_and_free_answers_scored_differently(self, client, login, db):
        login()
        blank = db.execute(
            "SELECT * FROM quiz_questions WHERE question_type = 'blank' ORDER BY id LIMIT 1"
        ).fetchone()
        free_scenario = db.execute(
            "SELECT * FROM quiz_questions WHERE question_type = 'free' ORDER BY id LIMIT 1"
        ).fetchone()
        data = {
            "question_id": [str(blank["id"]), str(free_scenario["id"])],
            f"q_{blank['id']}": "我不太清楚，随便猜一个吧",
            f"q_{free_scenario['id']}": "我不转账，先打电话给辅导员核实，并拨打96110举报",
        }
        response = client.post("/quiz", data=data)
        text = response.get_data(as_text=True)
        assert response.status_code == 200
        assert "关键词评分" in text
        assert "AI 语义评分" in text
        assert "未命中关键词" in text

    def test_submit_invalid_question_ids(self, client, login):
        login()
        response = client.post(
            "/quiz", data={"question_id": "999999"}, follow_redirects=True
        )
        assert "测验题目已失效" in response.get_data(as_text=True)
