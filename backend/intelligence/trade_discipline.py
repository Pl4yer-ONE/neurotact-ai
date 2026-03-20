"""Trade Discipline — analyses trade timing for every teammate death.

Classifications: PERFECT (≤1.5s), LATE (≤3s), MISSED, IMPOSSIBLE.
"""

from dataclasses import dataclass, field
from enum import Enum
from typing import Optional

from backend.intelligence.base import (
    Feedback, FeedbackCategory, FeedbackSeverity, ModuleScore, ModuleResult,
)


class TradeClassification(Enum):
    PERFECT = "perfect"
    LATE = "late"
    MISSED = "missed"
    IMPOSSIBLE = "impossible"


PERFECT_WINDOW_MS = 1500
LATE_WINDOW_MS = 3000
TICK_RATE = 64


@dataclass
class TradeAnalysis:
    death_tick: int
    round_number: int
    victim_name: str
    killer_name: str
    classification: TradeClassification = TradeClassification.IMPOSSIBLE
    delay_ms: Optional[int] = None
    reason: str = ""

    def to_dict(self) -> dict:
        return {
            "round": self.round_number,
            "victim": self.victim_name,
            "killer": self.killer_name,
            "classification": self.classification.value,
            "delay_ms": self.delay_ms,
            "reason": self.reason,
        }


class TradeDisciplineAnalyzer:
    """Analyses trade discipline for every death."""

    def analyze(self, kills: list[dict], player_name: str, player_team: str) -> ModuleResult:
        analyses: list[TradeAnalysis] = []
        kills_by_round: dict[int, list[dict]] = {}
        for k in kills:
            r = k.get("round_num", 0)
            kills_by_round.setdefault(r, []).append(k)

        for rnd, rnd_kills in kills_by_round.items():
            sorted_kills = sorted(rnd_kills, key=lambda k: k.get("tick", 0))
            for i, kill in enumerate(sorted_kills):
                victim = kill.get("victim_name", "")
                victim_team = kill.get("victim_team", "")

                # Only analyze teammate deaths
                if victim_team != player_team or victim == player_name:
                    continue

                analysis = self._analyze_trade(kill, sorted_kills, i)
                analyses.append(analysis)

        score = self._score(analyses)
        feedbacks = self._feedback(analyses)
        return ModuleResult(
            module_name="trade_discipline",
            score=score,
            feedbacks=feedbacks,
            raw_data={"analyses": [a.to_dict() for a in analyses]},
        )

    def _analyze_trade(self, death: dict, kills: list[dict], idx: int) -> TradeAnalysis:
        death_tick = death.get("tick", 0)
        killer_name = death.get("attacker_name", "?")
        victim_name = death.get("victim_name", "?")

        # Find trade kill — someone on victim's team killing the killer
        for k in kills[idx + 1:]:
            if k.get("victim_name") == killer_name:
                trade_tick = k.get("tick", 0)
                if trade_tick > death_tick + (LATE_WINDOW_MS * TICK_RATE / 1000):
                    break
                delay_ms = int((trade_tick - death_tick) * (1000 / TICK_RATE))
                cls = (
                    TradeClassification.PERFECT if delay_ms <= PERFECT_WINDOW_MS
                    else TradeClassification.LATE
                )
                return TradeAnalysis(
                    death_tick=death_tick, round_number=death.get("round_num", 0),
                    victim_name=victim_name, killer_name=killer_name,
                    classification=cls, delay_ms=delay_ms,
                )

        return TradeAnalysis(
            death_tick=death_tick, round_number=death.get("round_num", 0),
            victim_name=victim_name, killer_name=killer_name,
            classification=TradeClassification.MISSED, reason="no_trade",
        )

    def _score(self, analyses: list[TradeAnalysis]) -> ModuleScore:
        if not analyses:
            return ModuleScore(module_name="trade_discipline", overall_score=100.0)

        perfect = sum(1 for a in analyses if a.classification == TradeClassification.PERFECT)
        late = sum(1 for a in analyses if a.classification == TradeClassification.LATE)
        missed = sum(1 for a in analyses if a.classification == TradeClassification.MISSED)
        tradeable = perfect + late + missed
        if tradeable == 0:
            return ModuleScore(module_name="trade_discipline", overall_score=100.0)

        score = ((perfect * 100) + (late * 60)) / tradeable
        return ModuleScore(
            module_name="trade_discipline",
            overall_score=score,
            components={"perfect": perfect, "late": late, "missed": missed},
        )

    def _feedback(self, analyses: list[TradeAnalysis]) -> list[Feedback]:
        feedbacks = []
        missed = [a for a in analyses if a.classification == TradeClassification.MISSED]
        if len(missed) >= 2:
            feedbacks.append(Feedback(
                category=FeedbackCategory.TACTICAL,
                severity=FeedbackSeverity.CRITICAL if len(missed) >= 3 else FeedbackSeverity.MAJOR,
                priority=2,
                title=f"Missed trades: {len(missed)} opportunities",
                description=f"Teammate died {len(missed)}x without being traded.",
                fix="Position closer to teammates or call out before peeking.",
                rounds=[a.round_number for a in missed],
                source_module="trade_discipline",
            ))

        late = [a for a in analyses if a.classification == TradeClassification.LATE]
        if len(late) >= 2:
            avg = sum(a.delay_ms or 0 for a in late) / len(late)
            feedbacks.append(Feedback(
                category=FeedbackCategory.MECHANICAL,
                severity=FeedbackSeverity.MAJOR,
                priority=4,
                title=f"Late trades: {avg:.0f}ms average delay",
                description=f"Traded {len(late)}x but reaction was slow (target: <{PERFECT_WINDOW_MS}ms).",
                fix="Improve reaction time and pre-aim common angles.",
                rounds=[a.round_number for a in late],
                source_module="trade_discipline",
            ))

        return feedbacks
