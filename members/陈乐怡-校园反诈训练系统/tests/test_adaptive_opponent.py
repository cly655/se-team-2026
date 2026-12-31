"""自适应诈骗对手 2.0：贝叶斯信念更新、UCB 策略选择与对局流程测试。"""
from challenge_data import get_challenge
from services import adaptive_opponent_service as adaptive_ai
from services.challenge_service import (
    build_challenge_result,
    choose_option,
    get_run,
    load_state,
    start_challenge,
)


def base_state(**overrides):
    state = {"trust": 30, "vigilance": 50, "exposure": 5, "money": 0, "flags": []}
    state.update(overrides)
    state["adaptive"] = adaptive_ai.init_adaptive_state(seed=123, total_turns=6)
    return state


class TestAdaptiveCore:
    def test_init_state_prior(self):
        adaptive = adaptive_ai.init_adaptive_state(seed=1, total_turns=6)
        assert set(adaptive["belief"]) == set(adaptive_ai.TACTICS)
        assert all(entry["alpha"] == 1.0 and entry["beta"] == 1.0 for entry in adaptive["belief"].values())
        assert adaptive["history"] == []

    def test_select_tactic_deterministic_for_same_seed(self):
        first = adaptive_ai.select_tactic(base_state(), 0)
        second = adaptive_ai.select_tactic(base_state(), 0)
        assert first["tactic"] == second["tactic"]
        assert first["tactic"] in adaptive_ai.TACTICS
        assert len(first["rows"]) == len(adaptive_ai.TACTICS)
        assert first["rows"][0]["utility"] >= first["rows"][-1]["utility"]
        assert "%" in first["explanation"]

    def test_different_seeds_produce_exploration_diversity(self):
        tactics = set()
        for seed in range(1, 30):
            state = base_state()
            state["adaptive"] = adaptive_ai.init_adaptive_state(seed=seed, total_turns=6)
            tactics.add(adaptive_ai.select_tactic(state, 0)["tactic"])
        assert len(tactics) >= 2

    def test_observe_success_and_failure_update_belief(self):
        state = base_state()
        record = adaptive_ai.observe_outcome(
            state, 0, "urgency", {"trust": 10, "vigilance": -8, "money": 15}
        )
        entry = state["adaptive"]["belief"]["urgency"]
        assert record["outcome"] == "success"
        assert entry["alpha"] == 2.0 and entry["beta"] == 1.0
        assert record["expected_after"] > record["expected_before"]

        record2 = adaptive_ai.observe_outcome(
            state, 1, "urgency", {"trust": -4, "vigilance": 10}, "choice", {"tags": ["拒绝"]}
        )
        assert record2["outcome"] == "failure"
        assert entry["beta"] == 2.0
        assert record2["expected_after"] < record2["expected_before"]
        assert len(state["adaptive"]["history"]) == 2
        assert state["adaptive"]["history"][0]["turn"] == 1

    def test_neutral_outcome_keeps_mean(self):
        state = base_state()
        record = adaptive_ai.observe_outcome(state, 0, "rapport", {"trust": 0, "vigilance": 0})
        assert record["outcome"] == "neutral"
        entry = state["adaptive"]["belief"]["rapport"]
        assert entry["alpha"] == 1.2 and entry["beta"] == 1.2
        assert abs(record["expected_after"] - 0.5) < 1e-6

    def test_ucb_exploits_high_susceptibility_tactic(self):
        state = base_state(trust=70, vigilance=30, exposure=10, money=30)
        for _ in range(3):
            adaptive_ai.observe_outcome(state, 0, "greed", {"trust": 8, "vigilance": -6, "money": 12})
        selection = adaptive_ai.select_tactic(state, 2)
        assert selection["tactic"] == "greed"
        assert selection["current"]["percent"] == 80

    def test_compose_message_appends_tactic_line(self):
        state = base_state()
        selection = adaptive_ai.compose_message("原始剧本话术", state, 0)
        assert selection["message"].startswith("原始剧本话术")
        assert selection["line"] in selection["message"]
        assert selection["tactic_label"] == adaptive_ai.TACTICS[selection["tactic"]]["label"]

    def test_ensure_state_repairs_missing_fields(self):
        state = {"adaptive": {"belief": {}, "seed": 5}}
        adaptive = adaptive_ai.ensure_adaptive_state(state, 6)
        assert set(adaptive["belief"]) == set(adaptive_ai.TACTICS)
        assert adaptive["history"] == []
        assert adaptive["total_turns"] == 6


class TestAdaptiveChallengeFlow:
    def test_classic_run_has_no_adaptive_review(self, db):
        run_id = start_challenge(db, 4, "game_trade")
        state = load_state(get_run(db, run_id))
        assert state["adaptive"] is None
        choose_option(db, run_id, 4, "b")
        challenge = get_challenge("game_trade")
        for turn in challenge["turns"][1:]:
            choose_option(db, run_id, 4, turn["choices"][0]["id"])
        data = build_challenge_result(db, run_id, 4)
        assert data["adaptive"] is None

    def test_adaptive_run_tracks_history_and_review(self, db):
        run_id = start_challenge(db, 4, "game_trade", adaptive=True)
        state = load_state(get_run(db, run_id))
        assert state["adaptive"]["belief"]
        challenge = get_challenge("game_trade")
        choose_option(db, run_id, 4, challenge["turns"][0]["choices"][1]["id"])
        after = load_state(get_run(db, run_id))
        assert len(after["adaptive"]["history"]) == 1
        first = after["adaptive"]["history"][0]
        assert first["tactic"] in adaptive_ai.TACTICS
        assert first["turn"] == 1
        for turn in challenge["turns"][1:]:
            choose_option(db, run_id, 4, turn["choices"][0]["id"])
        data = build_challenge_result(db, run_id, 4)
        review = data["adaptive"]
        assert review is not None
        assert len(review["belief_rows"]) == len(adaptive_ai.TACTICS)
        assert len(review["history"]) == len(challenge["turns"])
        assert review["analysis"]
        assert review["counterfactual"]
        assert review["top_tactic"]["percent"] >= review["low_tactic"]["percent"]

    def test_adaptive_free_text_updates_belief(self, db):
        from services.challenge_service import submit_text

        run_id = start_challenge(db, 4, "game_trade", adaptive=True)
        result = submit_text(db, run_id, 4, "我不转账，先打电话给辅导员核实一下")
        assert result["finished"] is False
        state = load_state(get_run(db, run_id))
        history = state["adaptive"]["history"]
        assert len(history) == 1
        assert history[0]["reply_kind"] == "text"
        assert history[0]["outcome"] in ("failure", "neutral", "success")


class TestAdaptiveRoutes:
    def test_adaptive_play_and_result_pages(self, client, db, login):
        login()
        start = client.get("/challenge/start/hard")
        assert start.status_code == 302
        location = start.headers["Location"]
        assert "/challenge/run/" in location
        run_id = int(location.rstrip("/").split("/")[-1])
        run = get_run(db, run_id, 4)
        challenge = get_challenge(run["challenge_key"])

        page = client.get(f"/challenge/run/{run_id}")
        html = page.get_data(as_text=True)
        assert page.status_code == 200
        assert "困难模式" in html and "自适应对手 2.0" in html
        assert "本轮策略" in html
        assert "换一局困难模式" in html

        response = None
        for index, turn in enumerate(challenge["turns"]):
            response = client.post(
                f"/challenge/run/{run_id}/act",
                data={"mode": "choice", "choice_id": turn["choices"][0]["id"]},
                follow_redirects=True,
            )
            text = response.get_data(as_text=True)
            if index < len(challenge["turns"]) - 1:
                assert "本轮策略" in text
        final = response.get_data(as_text=True)
        assert "情景挑战复盘" in final
        assert "困难模式 · 自适应对手 2.0" in final
        assert "自适应对手复盘" in final
        assert "对手策略轨迹" in final
        assert "最终策略易感后验" in final
        assert "再来一局（困难模式）" in final
        assert "试试普通模式" in final

    def test_legacy_adaptive_route_aliases_hard_mode(self, client, db, login):
        login()
        start = client.get("/challenge/adaptive")
        assert start.status_code == 302
        assert "/challenge/run/" in start.headers["Location"]
        run_id = int(start.headers["Location"].rstrip("/").split("/")[-1])
        run = get_run(db, run_id, 4)
        assert run is not None
        assert "adaptive" in db.execute(
            "SELECT state_json FROM challenge_runs WHERE id = ?", (run_id,)
        ).fetchone()["state_json"]

    def test_mode_selection_page_and_stats(self, client, db, login):
        classic_id = start_challenge(db, 4, "game_trade")
        hard_id = start_challenge(db, 4, "game_trade", adaptive=True)
        db.execute(
            "UPDATE challenge_runs SET status = 'finished', score = 80, level = '稳健观察员' WHERE id = ?",
            (classic_id,),
        )
        db.execute(
            "UPDATE challenge_runs SET status = 'finished', score = 70, level = '摇摆型选手' WHERE id = ?",
            (hard_id,),
        )
        db.commit()
        login()
        page = client.get("/challenge/")
        html = page.get_data(as_text=True)
        assert page.status_code == 200
        assert "选择挑战模式" in html
        assert "已通关 1 局 · 最高分 80" in html
        assert "已通关 1 局 · 最高分 70" in html
        assert client.get("/challenge/start/easy").status_code == 404

    def test_classic_play_page_links_to_hard_mode(self, client, db, login):
        login()
        run_id = start_challenge(db, 4, "game_trade")
        html = client.get(f"/challenge/run/{run_id}").get_data(as_text=True)
        assert "普通模式" in html
        assert "挑战困难模式（自适应对手 2.0）" in html
        assert "本轮策略" not in html
