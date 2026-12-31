"""评分引擎单元测试：正常场景、边界值与异常场景。"""
import pytest

from services.scoring import grade, normalize_score, summarize


class TestNormalizeScore:
    def test_full_score(self):
        assert normalize_score(60, 3) == 100

    def test_zero_score(self):
        assert normalize_score(0, 3) == 0

    def test_half_score(self):
        assert normalize_score(30, 3) == 50

    def test_rounding(self):
        assert normalize_score(28, 3) == 47

    def test_score_is_clamped_to_100(self):
        assert normalize_score(100, 3) == 100

    def test_zero_decisions_raises(self):
        with pytest.raises(ValueError, match="决策次数"):
            normalize_score(0, 0)

    def test_negative_points_raises(self):
        with pytest.raises(ValueError, match="不能为负数"):
            normalize_score(-1, 3)


class TestGrade:
    @pytest.mark.parametrize(
        "score,expected",
        [
            (100, "优秀"),
            (90, "优秀"),
            (89, "良好"),
            (75, "良好"),
            (74, "合格"),
            (60, "合格"),
            (59, "待提升"),
            (0, "待提升"),
        ],
    )
    def test_boundaries(self, score, expected):
        assert grade(score) == expected

    @pytest.mark.parametrize("score", [-1, 101])
    def test_invalid_score_raises(self, score):
        with pytest.raises(ValueError):
            grade(score)


class TestSummarize:
    def test_perfect_answers(self):
        result = summarize(
            [
                {"score": 20, "is_risky": 0},
                {"score": 20, "is_risky": 0},
                {"score": 20, "is_risky": 0},
            ]
        )
        assert result["score"] == 100
        assert result["level"] == "优秀"
        assert result["risky_count"] == 0
        assert result["max_points"] == 60

    def test_risky_answers(self):
        result = summarize(
            [
                {"score": 20, "is_risky": 0},
                {"score": 0, "is_risky": 1},
                {"score": 8, "is_risky": 0},
            ]
        )
        assert result["points"] == 28
        assert result["score"] == 47
        assert result["level"] == "待提升"
        assert result["risky_count"] == 1
        assert "高风险选择" in result["suggestion"]

    def test_missing_risky_field_defaults_to_zero(self):
        result = summarize([{"score": 20}])
        assert result["risky_count"] == 0

    def test_empty_answers_raises(self):
        with pytest.raises(ValueError, match="不能为空"):
            summarize([])
