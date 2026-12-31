"""情景挑战测试：剧本完整性、AI 语义评分与完整对局流程。"""
import json

import pytest

from challenge_data import CHALLENGES, get_challenge
from services.challenge_service import (
    ChallengeError,
    build_challenge_result,
    choose_option,
    compute_score,
    get_run,
    grade_challenge,
    load_state,
    resolve_message,
    start_challenge,
    submit_text,
)
from services.reply_analyzer import analyze_reply


class TestChallengeData:
    def test_has_multiple_challenges(self):
        assert len(CHALLENGES) >= 10
        keys = [item["key"] for item in CHALLENGES]
        assert len(keys) == len(set(keys))
        fraud_types = [item["fraud_type"] for item in CHALLENGES]
        assert len(fraud_types) == len(set(fraud_types))

    def test_each_challenge_is_well_formed(self):
        valid_keys = {"trust", "vigilance", "exposure", "money"}
        for challenge in CHALLENGES:
            for field in (
                "key",
                "title",
                "fraud_type",
                "difficulty",
                "contact",
                "avatar",
                "tagline",
                "description",
                "tactics",
                "start_state",
                "text_reactions",
                "turns",
            ):
                assert challenge.get(field), f"{challenge.get('key')} 缺少 {field}"
            assert set(challenge["start_state"]) <= valid_keys
            assert len(challenge["turns"]) >= 6
            for turn in challenge["turns"]:
                assert (
                    turn.get("message")
                    or "message_by_trust" in turn
                    or "message_by_flag" in turn
                )
                assert len(turn["choices"]) == 3
                ids = [choice["id"] for choice in turn["choices"]]
                assert len(ids) == len(set(ids))
                for choice in turn["choices"]:
                    assert choice["text"] and choice["reaction"] and choice["insight"]
                    assert set(choice.get("effects", {})) <= valid_keys
                    assert any(value != 0 for value in choice["effects"].values())
            for key in ("refuse", "verify", "question", "neutral", "accept", "leak", "counter"):
                assert challenge["text_reactions"].get(key)

    def test_dynamic_message_variants(self):
        for challenge in CHALLENGES:
            for turn in challenge["turns"]:
                if "message_by_trust" in turn:
                    variants = turn["message_by_trust"]
                    assert set(variants) == {"high", "low"}
                    assert variants["high"] != variants["low"]
                for item in turn.get("message_by_flag", []):
                    assert item["flag"] and item["text"]


class TestReplyAnalyzer:
    def test_safe_reply_scores_high(self):
        result = analyze_reply("我不转账，先打电话给辅导员核实一下。")
        assert result["score"] >= 80
        assert result["category"] in ("refuse", "verify")
        assert result["effects"]["vigilance"] > 0
        assert result["effects"]["trust"] < 0

    def test_risky_reply_scores_low(self):
        result = analyze_reply("好的，我先转500试试")
        assert result["score"] <= 35
        assert result["category"] == "accept"
        assert result["effects"]["trust"] > 0
        assert result["effects"]["vigilance"] < 0
        assert result["effects"]["money"] > 0

    def test_negation_is_understood(self):
        safe = analyze_reply("我不会把验证码发给你")
        unsafe = analyze_reply("我把验证码发给你")
        assert safe["score"] > unsafe["score"] + 30
        assert unsafe["reaction_key"] == "leak"
        assert unsafe["effects"]["exposure"] >= 10
        assert safe["effects"]["exposure"] <= 0

    def test_question_about_transfer_is_not_acceptance(self):
        result = analyze_reply("为什么要我转账？")
        assert result["category"] == "question"
        assert result["score"] >= 45
        assert result["effects"]["money"] <= 1

    def test_verify_reply_is_recognized(self):
        result = analyze_reply("能走平台担保交易吗？")
        assert result["category"] == "verify"
        assert result["score"] >= 60

    def test_counter_scam_reply_scores_high(self):
        result = analyze_reply("那你先转我 500 保证金，我就相信你")
        assert result["category"] == "counter"
        assert result["reaction_key"] == "counter"
        assert result["score"] >= 85
        assert result["effects"]["trust"] < 0
        assert result["effects"]["vigilance"] > 0
        assert result["effects"]["money"] <= 0

    def test_bait_and_report_reply_is_counter(self):
        result = analyze_reply("我假装上钩，先套他的收款码，然后再反手举报")
        assert result["category"] == "counter"
        assert result["score"] >= 85
        assert any("反套路" in tag or "试探" in tag for tag in result["tags"])

    def test_short_reply_is_flagged(self):
        result = analyze_reply("嗯")
        assert result["score"] < 45
        assert "回复过短" in result["tags"]

    def test_empty_reply(self):
        result = analyze_reply("   ")
        assert result["score"] == 0
        assert result["effects"] == {"trust": 0, "vigilance": 0, "exposure": 0, "money": 0}

    def test_effect_shape_and_score_range(self):
        samples = (
            "我不转账，先打电话给辅导员核实一下。",
            "好的，我先转500试试",
            "我把验证码发给你",
            "能走平台担保交易吗？",
            "为什么要我转账？",
        )
        for text in samples:
            result = analyze_reply(text)
            assert set(result["effects"]) == {"trust", "vigilance", "exposure", "money"}
            assert 0 <= result["score"] <= 100


class TestChallengeService:
    def test_score_formula_bounds_and_levels(self):
        safe_state = {"trust": 15, "vigilance": 95, "exposure": 0, "money": 0}
        risky_state = {"trust": 85, "vigilance": 20, "exposure": 60, "money": 70}
        assert compute_score(safe_state) >= 85
        assert compute_score(risky_state) <= 45
        assert grade_challenge(90)[0] == "反诈清醒派"
        assert grade_challenge(10)[0] == "高危易受骗"

    def test_start_and_get_run(self, db):
        run_id = start_challenge(db, 4, "game_trade")
        run = get_run(db, run_id, 4)
        assert run is not None and run["status"] == "ongoing"
        assert get_run(db, run_id, 1) is None
        state = load_state(run)
        assert state["trust"] == 42
        assert state["flags"] == []

    def test_unknown_challenge_raises(self, db):
        with pytest.raises(ChallengeError):
            start_challenge(db, 4, "not-exists")

    def test_choice_updates_state(self, db):
        run_id = start_challenge(db, 4, "game_trade")
        result = choose_option(db, run_id, 4, "b")
        assert not result["finished"]
        run = get_run(db, run_id, 4)
        state = load_state(run)
        assert state["trust"] == 52
        assert state["vigilance"] == 52
        assert state["exposure"] == 11
        assert run["stage"] == 1
        rows = db.execute(
            "SELECT * FROM challenge_turns WHERE run_id = ?", (run_id,)
        ).fetchall()
        assert len(rows) == 1 and rows[0]["reply_kind"] == "choice"

    def test_flags_change_later_message(self, db):
        run_id = start_challenge(db, 4, "game_trade")
        choose_option(db, run_id, 4, "b")
        choose_option(db, run_id, 4, "a")
        choose_option(db, run_id, 4, "b")
        run = get_run(db, run_id, 4)
        state = load_state(run)
        assert "sent_phone" in state["flags"]
        assert "paid" in state["flags"]
        turn4 = get_challenge("game_trade")["turns"][3]
        assert "300" in resolve_message(turn4, state)

    def test_free_text_uses_ai_scoring(self, db):
        run_id = start_challenge(db, 4, "fake_senior")
        result = submit_text(db, run_id, 4, "我不会转账，先打电话给辅导员核实一下")
        assert not result["finished"]
        assert result["state"]["trust"] < 45
        assert result["state"]["vigilance"] > 56
        row = db.execute(
            "SELECT * FROM challenge_turns WHERE run_id = ?", (run_id,)
        ).fetchone()
        assert row["reply_kind"] == "text"
        evaluation = json.loads(row["evaluation_json"])
        assert evaluation["ai_score"] >= 80
        reactions = get_challenge("fake_senior")["text_reactions"]
        assert row["ai_followup"] in (reactions["verify"], reactions["refuse"])

    def test_counter_reply_uses_counter_reaction(self, db):
        run_id = start_challenge(db, 4, "game_trade")
        result = submit_text(db, run_id, 4, "那你先转我 200 定金，我就相信你")
        row = db.execute(
            "SELECT * FROM challenge_turns WHERE run_id = ?", (run_id,)
        ).fetchone()
        evaluation = json.loads(row["evaluation_json"])
        assert evaluation["ai_score"] >= 85
        assert (
            row["ai_followup"]
            == get_challenge("game_trade")["text_reactions"]["counter"]
        )
        assert result["state"]["trust"] < 42
        assert result["state"]["vigilance"] > 58

    def test_text_validation(self, db):
        run_id = start_challenge(db, 4, "game_trade")
        with pytest.raises(ChallengeError):
            submit_text(db, run_id, 4, "   ")
        with pytest.raises(ChallengeError):
            submit_text(db, run_id, 4, "啊" * 201)
        with pytest.raises(ChallengeError):
            choose_option(db, run_id, 4, "zzz")

    def test_full_game_safe_vs_risky(self, db):
        for challenge in CHALLENGES:
            def play(strategy):
                run_id = start_challenge(db, 4, challenge["key"])
                for _ in challenge["turns"]:
                    run = get_run(db, run_id, 4)
                    turn = challenge["turns"][run["stage"]]

                    def safety(choice):
                        effects = choice["effects"]
                        return (
                            effects.get("vigilance", 0)
                            - effects.get("trust", 0)
                            - effects.get("exposure", 0)
                            - effects.get("money", 0)
                        )

                    pick = (
                        max(turn["choices"], key=safety)
                        if strategy == "safe"
                        else min(turn["choices"], key=safety)
                    )
                    result = choose_option(db, run_id, 4, pick["id"])
                assert result["finished"]
                return get_run(db, run_id, 4)["score"]

            safe_score = play("safe")
            risky_score = play("risky")
            assert safe_score >= 80, challenge["key"]
            assert risky_score <= 55, challenge["key"]
            assert safe_score >= risky_score + 20, challenge["key"]

    def test_build_result_contains_dims_and_turns(self, db):
        run_id = start_challenge(db, 4, "friend_borrow")
        challenge = get_challenge("friend_borrow")
        result = None
        for turn in challenge["turns"]:
            result = choose_option(db, run_id, 4, turn["choices"][0]["id"])
        assert result["finished"]
        data = build_challenge_result(db, run_id, 4)
        assert data["summary"]["score"] == result["score"]
        assert len(data["summary"]["dims"]) == 4
        assert len(data["turns"]) == 6
        assert all(item["effect_items"] for item in data["turns"])
        assert data["summary"]["suggestion"]

        ongoing_id = start_challenge(db, 4, "friend_borrow")
        with pytest.raises(ChallengeError):
            build_challenge_result(db, ongoing_id, 4)
        with pytest.raises(ChallengeError):
            build_challenge_result(db, run_id, 1)


class TestChallengeRoutes:
    def test_index_requires_login(self, client):
        response = client.get("/challenge/")
        assert response.status_code == 302
        assert "/auth/login" in response.headers["Location"]

    def test_index_shows_mode_selection_and_starts_normal_challenge(self, client, login, db, monkeypatch):
        monkeypatch.setattr("routes.challenge._pick_random_key", lambda: "game_trade")
        login()
        landing = client.get("/challenge/")
        assert landing.status_code == 200
        landing_text = landing.get_data(as_text=True)
        assert "普通模式" in landing_text and "困难模式" in landing_text
        assert "自适应对手 2.0" in landing_text
        assert 'href="/challenge/start/normal"' in landing_text
        assert 'href="/challenge/start/hard"' in landing_text

        response = client.get("/challenge/start/normal")
        assert response.status_code == 302
        assert "/challenge/run/" in response.headers["Location"]
        run = db.execute("SELECT * FROM challenge_runs ORDER BY id DESC LIMIT 1").fetchone()
        assert run["user_id"] == 4 and run["status"] == "ongoing"
        assert run["challenge_key"] == "game_trade"
        assert json.loads(run["state_json"]).get("adaptive") is None
        page = client.get(response.headers["Location"])
        text = page.get_data(as_text=True)
        assert page.status_code == 200
        assert "普通模式" in text
        assert get_challenge("game_trade")["turns"][0]["message"] in text
        assert "你会怎么回应" in text
        assert "AI 评分" in text
        assert "让 AI 评分" in text
        assert "没有绝对对错" in text
        assert "开始挑战" not in text
        assert "继续挑战" not in text

    def test_enter_again_creates_new_random_run(self, client, login, db, monkeypatch):
        login()
        for key in ("game_trade", "friend_borrow"):
            monkeypatch.setattr("routes.challenge._pick_random_key", lambda key=key: key)
            response = client.get("/challenge/start/normal")
            assert response.status_code == 302
            run = db.execute("SELECT * FROM challenge_runs ORDER BY id DESC LIMIT 1").fetchone()
            assert run["challenge_key"] == key
            assert run["status"] == "ongoing"

    def test_random_key_is_one_of_challenges(self):
        from routes.challenge import _pick_random_key

        keys = {challenge["key"] for challenge in CHALLENGES}
        assert all(_pick_random_key() in keys for _ in range(20))

    def test_cannot_open_other_users_run(self, client, login, db):
        run_id = start_challenge(db, 1, "game_trade")
        login()
        assert client.get(f"/challenge/run/{run_id}").status_code == 404
        assert client.get(f"/challenge/run/{run_id}/result").status_code == 404

    def test_complete_run_with_choices_shows_result(self, client, login, db):
        login()
        run_id = start_challenge(db, 4, "fake_senior")
        challenge = get_challenge("fake_senior")
        response = None
        for turn in challenge["turns"]:
            response = client.post(
                f"/challenge/run/{run_id}/act",
                data={"mode": "choice", "choice_id": turn["choices"][1]["id"]},
                follow_redirects=True,
            )
        text = response.get_data(as_text=True)
        assert "情景挑战复盘" in text
        assert "逐轮复盘" in text
        assert "AI 总评" in text
        run = db.execute("SELECT * FROM challenge_runs WHERE id = ?", (run_id,)).fetchone()
        assert run["status"] == "finished" and run["score"] > 0 and run["level"]
        count = db.execute(
            "SELECT COUNT(*) AS c FROM challenge_turns WHERE run_id = ?", (run_id,)
        ).fetchone()["c"]
        assert count == 6
        again = client.get(f"/challenge/run/{run_id}")
        assert again.status_code == 302
        assert f"/challenge/run/{run_id}/result" in again.headers["Location"]

    def test_free_text_action_in_route(self, client, login, db):
        login()
        run_id = start_challenge(db, 4, "friend_borrow")
        response = client.post(
            f"/challenge/run/{run_id}/act",
            data={"mode": "text", "reply": "我先打你以前的电话确认一下，不会转钱。"},
            follow_redirects=True,
        )
        text = response.get_data(as_text=True)
        assert "AI 评分" in text
        assert "我先打你以前的电话确认一下" in text
        row = db.execute(
            "SELECT * FROM challenge_turns WHERE run_id = ?", (run_id,)
        ).fetchone()
        assert row["reply_kind"] == "text" and row["choice_id"] is None

    def test_invalid_actions_show_flash(self, client, login, db):
        login()
        run_id = start_challenge(db, 4, "game_trade")
        empty = client.post(
            f"/challenge/run/{run_id}/act",
            data={"mode": "text", "reply": "   "},
            follow_redirects=True,
        )
        assert "请先输入你的回复" in empty.get_data(as_text=True)
        invalid = client.post(
            f"/challenge/run/{run_id}/act",
            data={"mode": "choice", "choice_id": "zzz"},
            follow_redirects=True,
        )
        assert "选项无效" in invalid.get_data(as_text=True)
        missing = client.post(
            f"/challenge/run/{run_id}/act",
            data={"mode": "choice"},
            follow_redirects=True,
        )
        assert "请先选择一个回复" in missing.get_data(as_text=True)

    def test_result_page_offers_random_replay(self, client, login, db):
        login()
        run_id = start_challenge(db, 4, "game_trade")
        challenge = get_challenge("game_trade")
        for turn in challenge["turns"]:
            choose_option(db, run_id, 4, turn["choices"][0]["id"])
        page = client.get(f"/challenge/run/{run_id}/result")
        text = page.get_data(as_text=True)
        assert page.status_code == 200
        assert "再来一局（普通模式）" in text
        assert 'href="/challenge/start/normal"' in text
        assert 'href="/challenge/"' in text
        assert "挑战困难模式（自适应对手）" in text
