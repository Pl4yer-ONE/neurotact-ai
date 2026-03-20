"""Tilt Detector — detects mental state degradation across rounds.

Tracks solo pushes, early deaths, and consecutive bad rounds to
identify the tilt onset point.
"""

from dataclasses import dataclass, field
from typing import Optional

from backend.intelligence.base import (
    Feedback, FeedbackCategory, FeedbackSeverity, ModuleScore, ModuleResult,
)


EARLY_DEATH_TICKS = 30 * 64  # First 30s at 64 tick
TILT_THRESHOLD = 60.0
CONSECUTIVE_BAD = 3


@dataclass
class RoundTilt:
    round_number: int
    solo_pushes: int = 0
    deaths_early: int = 0
    tilt_score: float = 0.0


@dataclass
class TiltResult:
    rounds: list[RoundTilt] = field(default_factory=list)
    tilt_detected: bool = False
    tilt_start_round: Optional[int] = None
    severity_pct: float = 0.0
    solo_push_rounds: list[int] = field(default_factory=list)
    early_death_rounds: list[int] = field(default_factory=list)


class TiltDetector:
    """Detects mental degradation from round-by-round patterns."""

    def analyze(self, kills: list[dict], round_boundaries: list[dict], player_name: str, player_team: str) -> ModuleResult:
        indicators: list[RoundTilt] = []

        for rb in round_boundaries:
            rn = rb.get("round_number", 0)
            start_tick = rb.get("start_tick", 0)
            rnd_kills = [
                k for k in kills
                if k.get("round_num", 0) == rn
            ]

            solo_pushes = 0
            deaths_early = 0

            # Deaths of this player
            player_deaths = [k for k in rnd_kills if k.get("victim_name") == player_name]
            for death in player_deaths:
                time_since = death.get("tick", 0) - start_tick
                if time_since < EARLY_DEATH_TICKS:
                    deaths_early += 1
                # Check if traded (-> solo push if not)
                death_tick = death.get("tick", 0)
                attacker = death.get("attacker_name", "")
                trade_window = 3 * 64
                teammate_trades = [
                    k for k in rnd_kills
                    if k.get("victim_name") == attacker
                    and k.get("attacker_name") != player_name
                    and abs(k.get("tick", 0) - death_tick) < trade_window
                ]
                if not teammate_trades:
                    solo_pushes += 1

            tilt_score = min(100, solo_pushes * 30 + deaths_early * 25)
            indicators.append(RoundTilt(
                round_number=rn,
                solo_pushes=solo_pushes,
                deaths_early=deaths_early,
                tilt_score=tilt_score,
            ))

        result = self._detect_onset(indicators)
        score = self._score(result)
        feedbacks = self._feedback(result)

        return ModuleResult(
            module_name="tilt_detector",
            score=score,
            feedbacks=feedbacks,
            raw_data={
                "tilt_detected": result.tilt_detected,
                "tilt_start_round": result.tilt_start_round,
                "severity_pct": round(result.severity_pct, 1),
                "round_scores": [{"round": r.round_number, "score": r.tilt_score} for r in result.rounds],
                "solo_push_rounds": result.solo_push_rounds,
                "early_death_rounds": result.early_death_rounds,
            },
        )

    def _detect_onset(self, indicators: list[RoundTilt]) -> TiltResult:
        if not indicators:
            return TiltResult()

        tilt_start = None
        consecutive = 0
        for ind in indicators:
            if ind.tilt_score >= TILT_THRESHOLD:
                consecutive += 1
                if consecutive >= CONSECUTIVE_BAD and tilt_start is None:
                    tilt_start = ind.round_number - CONSECUTIVE_BAD + 1
            else:
                consecutive = 0

        severity = 0.0
        if tilt_start:
            post = [i for i in indicators if i.round_number >= tilt_start]
            severity = min(100, sum(i.tilt_score for i in post) / len(post)) if post else 0

        return TiltResult(
            rounds=indicators,
            tilt_detected=tilt_start is not None,
            tilt_start_round=tilt_start,
            severity_pct=severity,
            solo_push_rounds=[i.round_number for i in indicators if i.solo_pushes > 0],
            early_death_rounds=[i.round_number for i in indicators if i.deaths_early > 0],
        )

    def _score(self, r: TiltResult) -> ModuleScore:
        if r.tilt_detected:
            s = 100 - r.severity_pct
        else:
            avg = sum(i.tilt_score for i in r.rounds) / len(r.rounds) if r.rounds else 0
            s = 100 - avg
        return ModuleScore(
            module_name="tilt_detector",
            overall_score=max(0, s),
            components={
                "tilt_detected": 1 if r.tilt_detected else 0,
                "tilt_start_round": r.tilt_start_round or 0,
                "severity_pct": r.severity_pct,
            },
        )

    def _feedback(self, r: TiltResult) -> list[Feedback]:
        feedbacks = []
        if r.tilt_detected and r.tilt_start_round:
            feedbacks.append(Feedback(
                category=FeedbackCategory.MENTAL,
                severity=FeedbackSeverity.CRITICAL,
                priority=2,
                title=f"Tilt detected at Round {r.tilt_start_round}",
                description=f"Play degraded significantly after R{r.tilt_start_round}. Severity: {r.severity_pct:.0f}%",
                fix="Take a breath after bad rounds. Don't change your playstyle when losing.",
                rounds=[r.tilt_start_round],
                source_module="tilt_detector",
            ))
        if len(r.solo_push_rounds) >= 3:
            feedbacks.append(Feedback(
                category=FeedbackCategory.MENTAL,
                severity=FeedbackSeverity.MAJOR,
                priority=3,
                title=f"Solo push pattern: {len(r.solo_push_rounds)} rounds",
                description="Repeatedly pushed alone without team support.",
                fix="Wait for teammates. Call your pushes.",
                rounds=r.solo_push_rounds[:5],
                source_module="tilt_detector",
            ))
        if len(r.early_death_rounds) >= 3:
            feedbacks.append(Feedback(
                category=FeedbackCategory.TACTICAL,
                severity=FeedbackSeverity.MAJOR,
                priority=4,
                title=f"Early deaths: {len(r.early_death_rounds)} rounds",
                description="Died in the first 30 seconds too often.",
                fix="Play slower in early round. Let entries go first.",
                rounds=r.early_death_rounds[:5],
                source_module="tilt_detector",
            ))
        return feedbacks
