"""Utility IQ — flash/smoke effectiveness scoring.

When flash metadata (enemies_blinded, self_flash) isn't available from
demoparser2, infers effectiveness from kill/death proximity analysis:
  - Flash thrown within 3s before a teammate kill → effective
  - Flash thrown with no nearby kills → wasted
  - Flash thrown within 3s before a teammate death → possible self/team flash
"""

from dataclasses import dataclass, field
from typing import Optional

from backend.intelligence.base import (
    Feedback, FeedbackCategory, FeedbackSeverity, ModuleScore, ModuleResult,
)


ENEMY_BLIND_POINTS = 20.0
TEAMMATE_BLIND_PENALTY = -15.0
SELF_FLASH_PENALTY = -25.0
FULL_BLIND_BONUS = 10.0


@dataclass
class FlashAnalysis:
    tick: int
    round_number: int
    thrower: str
    enemies_blinded: int = 0
    teammates_blinded: int = 0
    self_flash: bool = False
    avg_blind_duration: float = 0.0
    roi: float = 0.0
    inferred: bool = False  # True if computed from kill proximity

    def to_dict(self) -> dict:
        return {
            "tick": self.tick,
            "round": self.round_number,
            "thrower": self.thrower,
            "enemies_blinded": self.enemies_blinded,
            "teammates_blinded": self.teammates_blinded,
            "self_flash": self.self_flash,
            "roi": round(self.roi, 1),
            "inferred": self.inferred,
        }


@dataclass
class UtilityResult:
    total_flashes: int = 0
    effective_flashes: int = 0
    self_flashes: int = 0
    team_flashes: int = 0
    wasted_flashes: int = 0
    flash_roi: float = 0.0
    utility_score: float = 50.0


class UtilityIQAnalyzer:
    """Analyses utility effectiveness per player.

    Accepts both:
      1. Flash events with native metadata (enemies_blinded, self_flash)
      2. Flash events WITHOUT metadata + kill events for proximity inference
    """

    def analyze(
        self,
        events: list[dict],
        player_name: str,
        kill_events: list[dict] | None = None,
    ) -> ModuleResult:
        flash_analyses: list[FlashAnalysis] = []

        # Separate flash events for this player
        player_flashes = [
            ev for ev in events
            if ev.get("event_type") == "flash"
            and ev.get("player_name") == player_name
        ]

        # Check if metadata is available
        has_metadata = any(
            ev.get("enemies_blinded", 0) > 0
            or ev.get("self_flash") is True
            or ev.get("teammates_blinded", 0) > 0
            for ev in player_flashes
        )

        for ev in player_flashes:
            if has_metadata:
                # Use native metadata
                fa = self._analyze_with_metadata(ev, player_name)
            else:
                # Infer from kill proximity
                fa = self._analyze_from_proximity(
                    ev, player_name, events, kill_events or []
                )
            flash_analyses.append(fa)

        result = self._aggregate(flash_analyses)
        score = self._score(result)
        feedbacks = self._feedback(result, flash_analyses)

        return ModuleResult(
            module_name="utility_iq",
            score=score,
            feedbacks=feedbacks,
            raw_data={
                "flashes": [f.to_dict() for f in flash_analyses],
                "summary": {
                    "total": result.total_flashes,
                    "effective": result.effective_flashes,
                    "self_flashes": result.self_flashes,
                    "team_flashes": result.team_flashes,
                    "wasted": result.wasted_flashes,
                    "roi": round(result.flash_roi, 1),
                    "score": round(result.utility_score, 1),
                },
            },
        )

    def _analyze_with_metadata(self, ev: dict, player_name: str) -> FlashAnalysis:
        """Analyze flash using native demoparser metadata."""
        fa = FlashAnalysis(
            tick=ev.get("tick", 0),
            round_number=ev.get("round_num", 0),
            thrower=player_name,
            enemies_blinded=ev.get("enemies_blinded", 0),
            teammates_blinded=ev.get("teammates_blinded", 0),
            self_flash=ev.get("self_flash", False),
            avg_blind_duration=ev.get("avg_blind_duration", 0.0),
        )
        roi = fa.enemies_blinded * ENEMY_BLIND_POINTS
        roi += fa.teammates_blinded * TEAMMATE_BLIND_PENALTY
        if fa.self_flash:
            roi += SELF_FLASH_PENALTY
        if fa.avg_blind_duration > 2.0:
            roi += FULL_BLIND_BONUS * fa.enemies_blinded
        fa.roi = roi
        return fa

    def _analyze_from_proximity(
        self,
        flash_ev: dict,
        player_name: str,
        all_events: list[dict],
        kill_events: list[dict],
    ) -> FlashAnalysis:
        """Infer flash effectiveness from kill/death proximity.

        Logic:
        - If a teammate got a kill within 3s after flash → flash was effective
        - If the thrower died within 2s after flash → possible self-flash
        - If a teammate died within 2s after flash → possible team-flash
        - Otherwise → wasted flash
        """
        ftick = flash_ev.get("tick", 0)
        frn = flash_ev.get("round_num", 0)

        # Get the thrower's team
        thrower_team = ""
        for ev in all_events:
            if ev.get("player_name") == player_name and ev.get("team"):
                thrower_team = ev.get("team", "")
                break

        # Look at kills within 192 ticks (3s at 64 tick)
        nearby_kills = [
            k for k in kill_events
            if k.get("round_num") == frn
            and k.get("tick", 0) >= ftick
            and k.get("tick", 0) - ftick < 192
        ]

        enemies_killed_by_team = 0
        teammates_killed = 0
        self_died = False

        for k in nearby_kills:
            attacker = k.get("attacker_name", "")
            victim = k.get("victim_name", "")
            att_team = k.get("team", "")

            if att_team == thrower_team and attacker != player_name:
                # Teammate got a kill after our flash → likely effective
                enemies_killed_by_team += 1
            elif attacker == player_name:
                # We got a kill after our own flash → very effective
                enemies_killed_by_team += 1

            # Check if teammates died (team flashed)
            if victim != player_name and att_team != thrower_team:
                # Enemy killed a teammate right after our flash → they were probably flashed
                teammates_killed += 1

            if victim == player_name:
                self_died = True

        # Infer effectiveness
        is_effective = enemies_killed_by_team > 0
        is_self = self_died and not is_effective  # died without getting value
        is_team = teammates_killed > 0 and not is_effective

        fa = FlashAnalysis(
            tick=ftick,
            round_number=frn,
            thrower=player_name,
            enemies_blinded=enemies_killed_by_team,
            teammates_blinded=1 if is_team else 0,
            self_flash=is_self,
            avg_blind_duration=2.0 if is_effective else 0.0,
            inferred=True,
        )

        roi = enemies_killed_by_team * ENEMY_BLIND_POINTS
        if is_team:
            roi += TEAMMATE_BLIND_PENALTY
        if is_self:
            roi += SELF_FLASH_PENALTY
        fa.roi = roi
        return fa

    def _aggregate(self, flashes: list[FlashAnalysis]) -> UtilityResult:
        total = len(flashes)
        effective = sum(1 for f in flashes if f.enemies_blinded > 0)
        self_f = sum(1 for f in flashes if f.self_flash)
        team_f = sum(1 for f in flashes if f.teammates_blinded > 0 and not f.self_flash)
        wasted = total - effective - self_f - team_f
        avg_roi = sum(f.roi for f in flashes) / total if total else 0

        if total == 0:
            util_score = 50.0  # neutral
        else:
            eff_rate = effective / total
            sf_rate = self_f / total
            waste_rate = wasted / total
            util_score = max(0, min(100,
                eff_rate * 60 +
                (1 - sf_rate) * 20 +
                (1 - waste_rate) * 20
            ))

        return UtilityResult(
            total_flashes=total,
            effective_flashes=effective,
            self_flashes=self_f,
            team_flashes=team_f,
            wasted_flashes=wasted,
            flash_roi=avg_roi,
            utility_score=util_score,
        )

    def _score(self, r: UtilityResult) -> ModuleScore:
        return ModuleScore(
            module_name="utility_iq",
            overall_score=r.utility_score,
            components={
                "total_flashes": r.total_flashes,
                "effective_flashes": r.effective_flashes,
                "self_flashes": r.self_flashes,
                "team_flashes": r.team_flashes,
                "wasted_flashes": r.wasted_flashes,
                "flash_roi": r.flash_roi,
            },
        )

    def _feedback(self, r: UtilityResult, flashes: list[FlashAnalysis]) -> list[Feedback]:
        feedbacks = []
        if r.self_flashes >= 2:
            feedbacks.append(Feedback(
                category=FeedbackCategory.TACTICAL,
                severity=FeedbackSeverity.MAJOR,
                priority=3,
                title=f"Self-flashed {r.self_flashes}x",
                description=f"Blinded yourself {r.self_flashes} times.",
                fix="Turn from your flash before it pops, or delay your peek.",
                rounds=list(set(f.round_number for f in flashes if f.self_flash)),
                source_module="utility_iq",
            ))
        if r.team_flashes >= 3:
            feedbacks.append(Feedback(
                category=FeedbackCategory.TACTICAL,
                severity=FeedbackSeverity.MAJOR,
                priority=4,
                title=f"Flashed teammates {r.team_flashes}x",
                description="Consistently blinding your own team.",
                fix="Communicate flash timing. Use different pop angles.",
                rounds=list(set(f.round_number for f in flashes if f.teammates_blinded > 0)),
                source_module="utility_iq",
            ))
        if r.total_flashes >= 5 and r.effective_flashes / r.total_flashes < 0.3:
            feedbacks.append(Feedback(
                category=FeedbackCategory.TACTICAL,
                severity=FeedbackSeverity.MINOR,
                priority=6,
                title=f"Low flash effectiveness: {r.effective_flashes}/{r.total_flashes}",
                description="Most flashes aren't creating kill opportunities.",
                fix="Learn pop flash lineups for common positions.",
                source_module="utility_iq",
            ))
        if r.wasted_flashes >= 3:
            feedbacks.append(Feedback(
                category=FeedbackCategory.TACTICAL,
                severity=FeedbackSeverity.MINOR,
                priority=7,
                title=f"Wasted flashes: {r.wasted_flashes}x",
                description="Threw flashes with no follow-up kills or impact.",
                fix="Coordinate flash timing with peek timing.",
                source_module="utility_iq",
            ))
        if r.effective_flashes >= 3:
            feedbacks.append(Feedback(
                category=FeedbackCategory.TACTICAL,
                severity=FeedbackSeverity.MINOR,
                priority=9,
                title=f"Good utility: {r.effective_flashes} effective flashes",
                description="Your flashes consistently created kill opportunities.",
                fix="Keep this up. Consider learning advanced pop-flash lineups.",
                source_module="utility_iq",
            ))
        return feedbacks
