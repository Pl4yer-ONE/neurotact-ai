"""Unit tests for all 8 Neurotact intelligence modules.

Run with:
    cd /Users/batman/.gemini/antigravity/scratch/neurotact
    python -m pytest tests/test_intelligence.py -v
"""
import sys
import os

# Add project root to path so `backend.*` imports resolve
sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))

from backend.intelligence.base import Feedback, ModuleScore, ModuleResult
from backend.intelligence.death_analyzer import DeathAnalyzer, MistakeType
from backend.intelligence.peek_iq import PeekIQAnalyzer
from backend.intelligence.trade_discipline import TradeDisciplineAnalyzer
from backend.intelligence.utility_iq import UtilityIQAnalyzer
from backend.intelligence.tilt_detector import TiltDetector
from backend.intelligence.rotation_iq import RotationIQAnalyzer
from backend.intelligence.crosshair_discipline import CrosshairDisciplineAnalyzer
from backend.intelligence.round_simulator import RoundSimulator


# ── Test Data Fixtures ──────────────────────────────────────────

def _make_kill(tick, attacker, victim, att_team="CT", hs=False, weapon="ak47", rn=1, x=0, y=0):
    return {
        "tick": tick,
        "round_num": rn,
        "event_type": "kill",
        "player_name": attacker,
        "attacker_name": attacker,
        "attacker": attacker,
        "victim_name": victim,
        "victim": victim,
        "team": att_team,
        "victim_team": "TERRORIST" if att_team == "CT" else "CT",
        "weapon": weapon,
        "headshot": hs,
        "x": x,
        "y": y,
    }


def _make_flash(tick, player, rn=1, enemies=0, team_flashed=0, self_flash=False):
    return {
        "event_type": "flash",
        "tick": tick,
        "round_num": rn,
        "player_name": player,
        "x": 100,
        "y": 200,
        "enemies_blinded": enemies,
        "teammates_blinded": team_flashed,
        "self_flash": self_flash,
        "avg_blind_duration": 2.0 if enemies > 0 else 0,
    }


SAMPLE_KILLS = [
    _make_kill(1000, "Alice", "Charlie", "CT", hs=True, weapon="ak47", rn=1, x=100, y=200),
    _make_kill(1050, "Bob", "Alice", "TERRORIST", hs=False, weapon="awp", rn=1, x=300, y=400),
    _make_kill(1100, "Dave", "Bob", "CT", hs=True, weapon="m4a1", rn=1, x=500, y=600),
    # Round 2
    _make_kill(5000, "Alice", "Dave", "CT", hs=False, weapon="ak47", rn=2, x=150, y=250),
    _make_kill(5200, "Charlie", "Alice", "TERRORIST", hs=True, weapon="glock", rn=2, x=350, y=450),
    _make_kill(5300, "Bob", "Charlie", "CT", hs=False, weapon="m4a1", rn=2, x=550, y=650),
    # Round 3
    _make_kill(9000, "Alice", "Bob", "CT", hs=True, weapon="ak47", rn=3, x=200, y=300),
    _make_kill(9050, "Charlie", "Dave", "TERRORIST", hs=False, weapon="ak47", rn=3, x=600, y=700),
    _make_kill(9100, "Alice", "Charlie", "CT", hs=True, weapon="ak47", rn=3, x=250, y=350),
]

SAMPLE_BOUNDARIES = [
    {"round_number": 1, "start_tick": 900},
    {"round_number": 2, "start_tick": 4900},
    {"round_number": 3, "start_tick": 8900},
]

SAMPLE_FLASHES = [
    _make_flash(980, "Alice", rn=1, enemies=2),
    _make_flash(4950, "Alice", rn=2, enemies=0, self_flash=True),
    _make_flash(8950, "Bob", rn=3, enemies=1, team_flashed=1),
]


# ── Tests ───────────────────────────────────────────────────────

class TestDeathAnalyzer:
    def test_basic_analysis(self):
        analyzer = DeathAnalyzer()
        for kill in SAMPLE_KILLS:
            analyzer.analyze_death(
                kill_event=kill, players=[], smokes=[], mollies=[], flashes=[],
                recent_kills=[], tick=kill["tick"], round_num=kill["round_num"],
            )
        summary = analyzer.get_summary()
        assert "death_details" in summary
        assert "player_rankings" in summary
        assert "mistake_distribution" in summary

    def test_empty_events(self):
        analyzer = DeathAnalyzer()
        summary = analyzer.get_summary()
        assert summary["total_deaths_analyzed"] == 0

    def test_updates_kills(self):
        analyzer = DeathAnalyzer()
        analyzer.update_kill("Alice", "CT")
        analyzer.update_kill("Alice", "CT")
        summary = analyzer.get_summary()
        rankings = summary["player_rankings"]
        alice = next((r for r in rankings if r["name"] == "Alice"), None)
        assert alice is not None
        assert alice["kills"] == 2


class TestPeekIQ:
    def test_analyze_engagements(self):
        analyzer = PeekIQAnalyzer()
        result = analyzer.analyze_engagements(SAMPLE_KILLS, "Alice")
        assert isinstance(result, ModuleResult)
        assert result.module_name == "peek_iq"
        assert 0 <= result.score.overall_score <= 100

    def test_empty_player(self):
        analyzer = PeekIQAnalyzer()
        result = analyzer.analyze_engagements(SAMPLE_KILLS, "NonExistent")
        assert isinstance(result, ModuleResult)
        assert result.score.overall_score >= 0

    def test_result_has_components(self):
        analyzer = PeekIQAnalyzer()
        result = analyzer.analyze_engagements(SAMPLE_KILLS, "Alice")
        d = result.to_dict()
        assert "score" in d
        assert "feedbacks" in d


class TestTradeDiscipline:
    def test_analyze(self):
        analyzer = TradeDisciplineAnalyzer()
        result = analyzer.analyze(SAMPLE_KILLS, "Alice", "CT")
        assert isinstance(result, ModuleResult)
        assert result.module_name == "trade_discipline"

    def test_empty_player(self):
        analyzer = TradeDisciplineAnalyzer()
        result = analyzer.analyze(SAMPLE_KILLS, "NonExistent", "CT")
        assert isinstance(result, ModuleResult)


class TestUtilityIQ:
    def test_analyze(self):
        analyzer = UtilityIQAnalyzer()
        result = analyzer.analyze(SAMPLE_FLASHES, "Alice")
        assert isinstance(result, ModuleResult)
        assert result.module_name == "utility_iq"

    def test_empty(self):
        analyzer = UtilityIQAnalyzer()
        result = analyzer.analyze([], "Alice")
        assert isinstance(result, ModuleResult)
        assert result.score.overall_score == 50.0  # Neutral for no data


class TestTiltDetector:
    def test_analyze(self):
        detector = TiltDetector()
        result = detector.analyze(SAMPLE_KILLS, SAMPLE_BOUNDARIES, "Alice", "CT")
        assert isinstance(result, ModuleResult)
        assert result.module_name == "tilt_detector"

    def test_no_tilt_few_rounds(self):
        detector = TiltDetector()
        result = detector.analyze(SAMPLE_KILLS[:2], [SAMPLE_BOUNDARIES[0]], "Alice", "CT")
        assert isinstance(result, ModuleResult)


class TestRotationIQ:
    def test_analyze(self):
        analyzer = RotationIQAnalyzer()
        result = analyzer.analyze(SAMPLE_KILLS, SAMPLE_BOUNDARIES, "Alice", "CT")
        assert isinstance(result, ModuleResult)
        assert result.module_name == "rotation_iq"
        assert 0 <= result.score.overall_score <= 100

    def test_empty_events(self):
        analyzer = RotationIQAnalyzer()
        result = analyzer.analyze([], SAMPLE_BOUNDARIES, "Alice", "CT")
        assert isinstance(result, ModuleResult)
        assert result.score.overall_score == 50.0  # Neutral

    def test_result_structure(self):
        analyzer = RotationIQAnalyzer()
        result = analyzer.analyze(SAMPLE_KILLS, SAMPLE_BOUNDARIES, "Alice", "CT")
        d = result.to_dict()
        assert "raw_data" in d
        assert "total_rotations" in d["raw_data"]
        assert "correct_rotations" in d["raw_data"]


class TestCrosshairDiscipline:
    def test_analyze(self):
        analyzer = CrosshairDisciplineAnalyzer()
        result = analyzer.analyze(SAMPLE_KILLS, "Alice")
        assert isinstance(result, ModuleResult)
        assert result.module_name == "crosshair_discipline"
        assert 0 <= result.score.overall_score <= 100

    def test_headshot_tracking(self):
        analyzer = CrosshairDisciplineAnalyzer()
        result = analyzer.analyze(SAMPLE_KILLS, "Alice")
        d = result.to_dict()
        raw = d["raw_data"]
        # Alice has 4 kills: 3 HS (tick 1000, 9000, 9100) + 1 non-HS (tick 5000)
        assert raw["total_kills"] == 4
        assert raw["headshot_kills"] == 3

    def test_empty_player(self):
        analyzer = CrosshairDisciplineAnalyzer()
        result = analyzer.analyze(SAMPLE_KILLS, "NonExistent")
        assert result.score.overall_score == 50.0  # Neutral


class TestRoundSimulator:
    def test_analyze(self):
        sim = RoundSimulator()
        result = sim.analyze(SAMPLE_KILLS, SAMPLE_BOUNDARIES, "Alice", "CT")
        assert isinstance(result, ModuleResult)
        assert result.module_name == "round_simulator"
        assert 0 <= result.score.overall_score <= 100

    def test_death_impact_tracked(self):
        sim = RoundSimulator()
        result = sim.analyze(SAMPLE_KILLS, SAMPLE_BOUNDARIES, "Alice", "CT")
        d = result.to_dict()
        raw = d["raw_data"]
        # Alice dies in rounds 1 and 2
        assert raw["total_deaths"] >= 1
        assert "round_summaries" in raw

    def test_empty_events(self):
        sim = RoundSimulator()
        result = sim.analyze([], SAMPLE_BOUNDARIES, "Alice", "CT")
        assert isinstance(result, ModuleResult)
        assert result.score.overall_score == 70.0  # Good — didn't die


class TestModuleResult:
    def test_to_dict(self):
        result = ModuleResult(
            module_name="test",
            score=ModuleScore(module_name="test", overall_score=75.0, components={"x": 1}),
            feedbacks=[],
            raw_data={"key": "value"},
        )
        d = result.to_dict()
        assert d["module"] == "test"
        assert d["score"]["score"] == 75.0
        assert d["raw_data"]["key"] == "value"

    def test_feedback_serialization(self):
        from backend.intelligence.base import FeedbackCategory, FeedbackSeverity
        fb = Feedback(
            category=FeedbackCategory.TACTICAL,
            severity=FeedbackSeverity.MAJOR,
            priority=3,
            title="Test",
            description="Desc",
            fix="Fix it",
            rounds=[1, 2],
            source_module="test",
        )
        d = fb.to_dict()
        assert d["category"] == "tactical"
        assert d["severity"] == "major"
        assert d["rounds"] == [1, 2]
