"""Peek IQ — classifies peek/engagement quality.

Every kill or death is classified as SMART, INFO_BASED, FORCED, EGO, or PANIC
based on actual event context: headshot, weapon, flash state, timing, trade
potential, and recent team activity.
"""

from dataclasses import dataclass, field
from enum import Enum
from typing import Optional

from backend.intelligence.base import (
    Feedback, FeedbackCategory, FeedbackSeverity, ModuleScore, ModuleResult,
)


class PeekClassification(Enum):
    SMART = "smart"
    INFO_BASED = "info"
    FORCED = "forced"
    EGO = "ego"
    PANIC = "panic"


PEEK_SCORES = {
    PeekClassification.SMART: 100,
    PeekClassification.INFO_BASED: 80,
    PeekClassification.FORCED: 60,
    PeekClassification.EGO: 30,
    PeekClassification.PANIC: 10,
}


@dataclass
class PeekAnalysis:
    tick: int
    round_number: int
    player_name: str
    classification: PeekClassification

    pre_aim_score: float = 0.0
    info_score: float = 0.0
    trade_score: float = 0.0

    resulted_in_kill: bool = False
    resulted_in_death: bool = False

    weapon: str = ""
    headshot: bool = False

    def to_dict(self) -> dict:
        return {
            "tick": self.tick,
            "round": self.round_number,
            "player": self.player_name,
            "classification": self.classification.value,
            "resulted_in_kill": self.resulted_in_kill,
            "resulted_in_death": self.resulted_in_death,
            "weapon": self.weapon,
            "headshot": self.headshot,
            "pre_aim": round(self.pre_aim_score, 2),
            "info": round(self.info_score, 2),
            "trade": round(self.trade_score, 2),
        }


# Weapons that indicate intentional aggressive positioning
AGGRO_WEAPONS = {"awp", "ssg08", "scar20", "g3sg1"}
# Pistol / close-range weapons that suggest forced engagement
FORCED_WEAPONS = {"knife", "taser", "molotov", "incgrenade", "hegrenade"}


class PeekIQAnalyzer:
    """Classifies every peek for decision quality using event context."""

    def analyze_engagements(self, kills: list[dict], player_name: str) -> ModuleResult:
        analyses: list[PeekAnalysis] = []

        # Pre-compute round-level context: teammate kills, deaths, flash usage
        rounds_data: dict[int, dict] = {}
        for k in kills:
            rn = k.get("round_num", 0)
            if rn not in rounds_data:
                rounds_data[rn] = {"kills": [], "deaths_before": {}}
            rounds_data[rn]["kills"].append(k)

        for kill in kills:
            rn = kill.get("round_num", 0)
            rd = rounds_data.get(rn, {"kills": []})

            if kill.get("attacker_name") == player_name:
                analyses.append(self._offensive(kill, player_name, rd, kills))
            elif kill.get("victim_name") == player_name:
                analyses.append(self._defensive(kill, player_name, rd, kills))

        score = self._score(analyses)
        feedbacks = self._feedback(analyses)
        return ModuleResult(
            module_name="peek_iq",
            score=score,
            feedbacks=feedbacks,
            raw_data={"analyses": [a.to_dict() for a in analyses]},
        )

    def _offensive(self, kill: dict, name: str, rd: dict, all_kills: list[dict]) -> PeekAnalysis:
        """Classify an offensive engagement (player got a kill)."""
        tick = kill.get("tick", 0)
        rn = kill.get("round_num", 0)
        weapon = (kill.get("weapon") or "").lower()
        is_hs = bool(kill.get("headshot"))
        is_flashed = bool(kill.get("flashed"))

        # --- Pre-aim score: Did the player have good crosshair placement? ---
        pre_aim = 0.4  # baseline
        if is_hs:
            pre_aim += 0.35  # headshot = good crosshair placement
        if weapon in AGGRO_WEAPONS and is_hs:
            pre_aim += 0.15  # AWP headshot = precise pre-aim
        if is_flashed:
            pre_aim -= 0.2  # killing while flashed = lucky, not pre-aimed

        # --- Info score: Did the player have information? ---
        info = 0.2  # baseline
        # Check if a teammate died nearby recently (info from death callout)
        same_round = rd.get("kills", [])
        teammate_deaths_before = [
            k for k in same_round
            if k.get("victim_name") != name
            and k.get("team") != kill.get("team")
            and k.get("tick", 0) < tick
            and tick - k.get("tick", 0) < 640  # 10s at 64 tick
        ]
        if teammate_deaths_before:
            info += 0.3  # had info from teammate death / callout

        # Check if enemy was flashed before this kill (utility-assisted)
        flash_kills_near = [
            k for k in all_kills
            if k.get("event_type") == "flash"
            and k.get("round_num") == rn
            and abs(k.get("tick", 0) - tick) < 192  # 3s window
        ]
        if flash_kills_near or is_flashed:
            info += 0.2  # utility was used nearby

        # --- Trade score: Was a teammate available to trade? ---
        trade = 0.3  # baseline
        # Check if a teammate got a kill within 3s of this kill
        teammate_kills_near = [
            k for k in same_round
            if k.get("attacker_name") != name
            and k.get("team") == kill.get("team")
            and abs(k.get("tick", 0) - tick) < 192
        ]
        if teammate_kills_near:
            trade += 0.4  # teammate was co-peeking / trading

        # --- Classify ---
        total = pre_aim + info + trade
        if total >= 1.8:
            cls = PeekClassification.SMART
        elif info >= 0.5:
            cls = PeekClassification.INFO_BASED
        elif total >= 1.2:
            cls = PeekClassification.FORCED
        elif trade < 0.4 and info < 0.3:
            cls = PeekClassification.EGO
        else:
            cls = PeekClassification.FORCED

        return PeekAnalysis(
            tick=tick,
            round_number=rn,
            player_name=name,
            classification=cls,
            pre_aim_score=pre_aim,
            info_score=info,
            trade_score=trade,
            resulted_in_kill=True,
            weapon=weapon,
            headshot=is_hs,
        )

    def _defensive(self, kill: dict, name: str, rd: dict, all_kills: list[dict]) -> PeekAnalysis:
        """Classify a defensive engagement (player died)."""
        tick = kill.get("tick", 0)
        rn = kill.get("round_num", 0)
        weapon = (kill.get("weapon") or "").lower()
        is_hs = bool(kill.get("headshot"))
        is_flashed = bool(kill.get("flashed"))

        same_round = rd.get("kills", [])

        # --- Pre-aim: Dying generally means poor crosshair placement ---
        pre_aim = 0.25  # baseline for death
        if is_hs:
            pre_aim += 0.15  # at least opponent had to hit a hard shot

        # --- Info: Did the player know the enemy was there? ---
        info = 0.15  # baseline
        # If a teammate died at same position recently → player had info but still died
        teammate_deaths_close = [
            k for k in same_round
            if k.get("victim_name") != name
            and k.get("tick", 0) < tick
            and tick - k.get("tick", 0) < 384  # 6s window
        ]
        if teammate_deaths_close:
            info += 0.25  # had info but peeked anyway (EGO)

        if is_flashed:
            info -= 0.1  # was flashed = didn't know

        # --- Trade: Was a teammate in position to trade? ---
        trade = 0.2  # baseline
        was_traded = any(
            k.get("attacker_name") != name
            and k.get("team") != kill.get("team")
            and k.get("tick", 0) > tick
            and k.get("tick", 0) - tick < 192
            for k in same_round
        )
        if was_traded:
            trade += 0.5  # death was traded = team play was correct

        team_nearby = any(
            k.get("attacker_name") != name
            and k.get("team") == kill.get("team", "")
            and abs(k.get("tick", 0) - tick) < 320
            for k in same_round
        )
        if team_nearby:
            trade += 0.2

        # --- Classify ---
        total = pre_aim + info + trade

        # Key logic: if player had info (teammate just died) and still peeked → EGO
        if info >= 0.35 and trade < 0.5:
            cls = PeekClassification.EGO
        elif is_flashed and total < 0.8:
            cls = PeekClassification.PANIC
        elif total < 0.6:
            cls = PeekClassification.PANIC
        elif was_traded:
            cls = PeekClassification.FORCED  # died but was traded = acceptable
        elif trade >= 0.6:
            cls = PeekClassification.INFO_BASED
        elif total >= 1.2:
            cls = PeekClassification.FORCED
        else:
            cls = PeekClassification.EGO

        return PeekAnalysis(
            tick=tick,
            round_number=rn,
            player_name=name,
            classification=cls,
            pre_aim_score=pre_aim,
            info_score=info,
            trade_score=trade,
            resulted_in_death=True,
            weapon=weapon,
            headshot=is_hs,
        )

    def _score(self, analyses: list[PeekAnalysis]) -> ModuleScore:
        if not analyses:
            return ModuleScore(module_name="peek_iq", overall_score=100.0)

        total = sum(PEEK_SCORES[a.classification] for a in analyses)
        by_type = {}
        for a in analyses:
            by_type[a.classification.value] = by_type.get(a.classification.value, 0) + 1

        return ModuleScore(
            module_name="peek_iq",
            overall_score=total / len(analyses),
            components=by_type,
        )

    def _feedback(self, analyses: list[PeekAnalysis]) -> list[Feedback]:
        feedbacks = []
        ego = [a for a in analyses if a.classification == PeekClassification.EGO]
        panic = [a for a in analyses if a.classification == PeekClassification.PANIC]
        smart = [a for a in analyses if a.classification == PeekClassification.SMART]

        if len(ego) >= 2:
            deaths = sum(1 for a in ego if a.resulted_in_death)
            feedbacks.append(Feedback(
                category=FeedbackCategory.TACTICAL,
                severity=FeedbackSeverity.CRITICAL if deaths >= 2 else FeedbackSeverity.MAJOR,
                priority=1,
                title=f"Ego peeks: {len(ego)} dry peeks without info",
                description=f"You took {len(ego)} unnecessary peeks. {deaths} resulted in death.",
                fix="Wait for utility or info before peeking. Check if trade is available.",
                rounds=list(set(a.round_number for a in ego)),
                source_module="peek_iq",
            ))

        if len(panic) >= 2:
            feedbacks.append(Feedback(
                category=FeedbackCategory.MENTAL,
                severity=FeedbackSeverity.MAJOR,
                priority=3,
                title=f"Panic aim: {len(panic)} reactive engagements",
                description="You reacted poorly in engagements — crosshair misplacement.",
                fix="Pre-aim common angles. Don't over-peek when surprised.",
                rounds=list(set(a.round_number for a in panic)),
                source_module="peek_iq",
            ))

        if smart and len(smart) >= 3:
            feedbacks.append(Feedback(
                category=FeedbackCategory.TACTICAL,
                severity=FeedbackSeverity.MINOR,
                priority=8,
                title=f"Strong: {len(smart)} smart peeks with utility/info",
                description="Your best engagements used pre-aim + team info + trade support.",
                fix="Keep this up. Replicate this approach in other rounds.",
                rounds=list(set(a.round_number for a in smart)),
                source_module="peek_iq",
            ))

        return feedbacks
