"""Death Analyzer — 15-category blame attribution for every death.

Inspired by Sacrilege Engine's death analysis system.
Assigns blame scores and S-F performance grades in real time.
"""

from dataclasses import dataclass, field
from enum import Enum
from typing import List, Tuple, Dict, Optional
import math


class MistakeType(Enum):
    # CRITICAL (5)
    ISOLATED = "isolated"
    CROSSFIRE = "crossfire"
    SOLO_PUSH = "solo_push"
    # SEVERE (4)
    NO_TRADE = "no_trade"
    WIDE_PEEK = "wide_peek"
    UTILITY_DEATH = "utility"
    # MODERATE (3)
    FLASHED = "flashed"
    IN_MOLLY = "in_molly"
    OUTNUMBERED = "outnumbered"
    REPEEKER = "repeeker"
    # MINOR (2)
    FIRST_CONTACT = "first"
    BAD_TIMING = "timing"
    # NEUTRAL (1)
    CLUTCH_ATTEMPT = "clutch"
    FAIR_DUEL = "fair_duel"
    TRADED = "traded"


MISTAKE_LABELS = {
    MistakeType.ISOLATED: "ISOLATED",
    MistakeType.CROSSFIRE: "CROSSFIRE",
    MistakeType.SOLO_PUSH: "SOLO PUSH",
    MistakeType.NO_TRADE: "NO TRADE",
    MistakeType.WIDE_PEEK: "WIDE PEEK",
    MistakeType.UTILITY_DEATH: "UTIL DEATH",
    MistakeType.FLASHED: "FLASHED",
    MistakeType.IN_MOLLY: "IN FIRE",
    MistakeType.OUTNUMBERED: "OUTNUMBERED",
    MistakeType.REPEEKER: "REPEEK",
    MistakeType.FIRST_CONTACT: "ENTRY",
    MistakeType.BAD_TIMING: "BAD TIMING",
    MistakeType.CLUTCH_ATTEMPT: "CLUTCH",
    MistakeType.TRADED: "TRADED",
    MistakeType.FAIR_DUEL: "AIM DUEL",
}

MISTAKE_COLORS = {
    MistakeType.ISOLATED: "#ff3232",
    MistakeType.CROSSFIRE: "#ff1e1e",
    MistakeType.SOLO_PUSH: "#ff3c3c",
    MistakeType.NO_TRADE: "#ff8c28",
    MistakeType.WIDE_PEEK: "#ffa03c",
    MistakeType.UTILITY_DEATH: "#ff781e",
    MistakeType.FLASHED: "#ffe650",
    MistakeType.IN_MOLLY: "#ffb432",
    MistakeType.OUTNUMBERED: "#ffc864",
    MistakeType.REPEEKER: "#ffd250",
    MistakeType.FIRST_CONTACT: "#64a0ff",
    MistakeType.BAD_TIMING: "#78b4ff",
    MistakeType.CLUTCH_ATTEMPT: "#64c8ff",
    MistakeType.TRADED: "#50c878",
    MistakeType.FAIR_DUEL: "#969696",
}

MISTAKE_PRIORITY = [
    MistakeType.ISOLATED, MistakeType.CROSSFIRE, MistakeType.SOLO_PUSH,
    MistakeType.NO_TRADE, MistakeType.WIDE_PEEK, MistakeType.UTILITY_DEATH,
    MistakeType.FLASHED, MistakeType.IN_MOLLY, MistakeType.OUTNUMBERED,
    MistakeType.REPEEKER, MistakeType.FIRST_CONTACT, MistakeType.BAD_TIMING,
    MistakeType.CLUTCH_ATTEMPT, MistakeType.TRADED, MistakeType.FAIR_DUEL,
]


@dataclass
class DeathAnalysis:
    """Complete analysis of a single death."""
    victim_name: str
    victim_team: str
    attacker_name: str
    tick: int
    round_num: int
    position: Tuple[float, float]

    mistakes: List[MistakeType]
    reasons: List[str]
    severity: int  # 1-5

    was_tradeable: bool
    was_traded: bool
    teammate_distance: float
    was_flashed: bool
    in_utility: bool
    enemy_count: int
    teammate_count: int

    def primary_mistake(self) -> MistakeType:
        for m in MISTAKE_PRIORITY:
            if m in self.mistakes:
                return m
        return self.mistakes[0] if self.mistakes else MistakeType.FAIR_DUEL

    def blame_score(self) -> float:
        base = self.severity * 20
        if self.teammate_distance > 1000:
            base += 10
        if self.enemy_count >= 3:
            base -= 10
        if self.was_traded:
            base -= 15
        if self.was_flashed:
            base -= 5
        return max(0, min(100, base))

    def to_dict(self) -> dict:
        primary = self.primary_mistake()
        return {
            "victim": self.victim_name,
            "victim_team": self.victim_team,
            "attacker": self.attacker_name,
            "tick": self.tick,
            "round": self.round_num,
            "position": list(self.position),
            "primary_mistake": primary.value,
            "mistake_label": MISTAKE_LABELS.get(primary, primary.value),
            "mistake_color": MISTAKE_COLORS.get(primary, "#969696"),
            "all_mistakes": [m.value for m in self.mistakes],
            "reasons": self.reasons,
            "severity": self.severity,
            "blame_score": round(self.blame_score(), 1),
            "was_traded": self.was_traded,
            "was_flashed": self.was_flashed,
            "in_utility": self.in_utility,
            "teammate_distance": round(self.teammate_distance),
            "enemy_count": self.enemy_count,
            "teammate_count": self.teammate_count,
        }


@dataclass
class PlayerStats:
    """Live player performance stats."""
    name: str
    team: str
    kills: int = 0
    deaths: int = 0
    assists: int = 0
    total_blame: float = 0
    mistake_counts: Dict[str, int] = field(default_factory=dict)
    death_analyses: List[DeathAnalysis] = field(default_factory=list)

    @property
    def kd_ratio(self) -> float:
        return self.kills / max(1, self.deaths)

    @property
    def avg_blame(self) -> float:
        if not self.death_analyses:
            return 0
        return sum(d.blame_score() for d in self.death_analyses) / len(self.death_analyses)

    @property
    def performance_score(self) -> float:
        kd_component = self.kd_ratio * 40
        blame_penalty = self.avg_blame * 0.4
        return max(0, kd_component - blame_penalty + 20)

    @property
    def rank_grade(self) -> str:
        s = self.performance_score
        if s >= 80: return "S"
        if s >= 65: return "A"
        if s >= 50: return "B"
        if s >= 35: return "C"
        if s >= 20: return "D"
        return "F"

    def to_dict(self) -> dict:
        return {
            "name": self.name,
            "team": self.team,
            "kills": self.kills,
            "deaths": self.deaths,
            "assists": self.assists,
            "kd_ratio": round(self.kd_ratio, 2),
            "avg_blame": round(self.avg_blame, 1),
            "performance_score": round(self.performance_score, 1),
            "grade": self.rank_grade,
            "mistake_counts": self.mistake_counts,
        }


GRADE_COLORS = {
    "S": "#ffd700", "A": "#64ff64", "B": "#64c8ff",
    "C": "#ffff64", "D": "#ff9664", "F": "#ff5050",
}


class DeathAnalyzer:
    """Analyzes every death for tactical mistakes and blame attribution."""

    ISOLATED_DISTANCE = 900
    CLOSE_SUPPORT = 400
    SOLO_PUSH_DISTANCE = 1200
    TRADE_WINDOW_TICKS = 192   # ~3s at 64 tick
    FLASH_EFFECT_TICKS = 96    # ~1.5s

    def __init__(self):
        self.death_history: List[DeathAnalysis] = []
        self.round_deaths: List[DeathAnalysis] = []
        self.current_round = 0
        self.round_death_order = 0
        self.player_stats: Dict[str, PlayerStats] = {}
        self.round_kills: List[dict] = []

    def analyze_death(
        self,
        kill_event: dict,
        players: List[dict],
        smokes: List[dict],
        mollies: List[dict],
        flashes: List[dict],
        recent_kills: List[dict],
        tick: int,
        round_num: int,
    ) -> DeathAnalysis:
        if round_num != self.current_round:
            self.current_round = round_num
            self.round_deaths = []
            self.round_death_order = 0
            self.round_kills = []

        self.round_death_order += 1
        self.round_kills.extend(recent_kills)

        victim_name = kill_event.get("victim", "?")
        attacker_name = kill_event.get("attacker", "?")
        victim_team = kill_event.get("victim_team", "CT")

        victim_pos = self._victim_pos(kill_event, players, victim_name)

        teammates = [
            p for p in players
            if p.get("team") == victim_team
            and p.get("name") != victim_name
            and p.get("alive", False)
        ]
        enemies = [
            p for p in players
            if p.get("team") != victim_team and p.get("alive", False)
        ]

        tm_dist = self._nearest_tm_dist(victim_pos, teammates)
        enemy_count = len(enemies) + 1
        tm_count = len(teammates)

        mistakes: List[MistakeType] = []
        reasons: List[str] = []
        severity = 1

        # 1. ISOLATED
        if tm_dist > self.ISOLATED_DISTANCE:
            mistakes.append(MistakeType.ISOLATED)
            reasons.append(f"ISOLATED: {int(tm_dist)}u from team")
            severity = 5

        # 2. CROSSFIRE
        if enemy_count >= 2:
            angles = self._enemy_angles(victim_pos, enemies)
            if angles >= 2:
                mistakes.append(MistakeType.CROSSFIRE)
                reasons.append(f"CROSSFIRE: {angles} angles exposed")
                severity = max(severity, 5)

        # 3. SOLO PUSH
        if tm_dist > self.SOLO_PUSH_DISTANCE and tm_count >= 2:
            mistakes.append(MistakeType.SOLO_PUSH)
            reasons.append(f"SOLO PUSH: {int(tm_dist)}u ahead")
            severity = max(severity, 5)

        # 4. FLASHED
        was_flashed = self._was_flashed(victim_pos, flashes, tick)
        if was_flashed:
            mistakes.append(MistakeType.FLASHED)
            reasons.append("FLASHED: Killed while blind")
            severity = max(severity, 3)

        # 5. IN MOLLY
        in_util = self._in_molly(victim_pos, mollies, tick)
        if in_util:
            mistakes.append(MistakeType.IN_MOLLY)
            reasons.append("IN FIRE: Died in molly")
            severity = max(severity, 3)

        # 6. TRADE CHECK
        was_traded = self._check_traded(attacker_name, recent_kills, tick)
        was_tradeable = tm_dist < self.CLOSE_SUPPORT

        if was_traded:
            mistakes.append(MistakeType.TRADED)
            reasons.append("TRADED: Death got traded")
            severity = max(1, severity - 1)
        elif was_tradeable and tm_count > 0:
            if MistakeType.ISOLATED not in mistakes:
                mistakes.append(MistakeType.NO_TRADE)
                reasons.append(f"NO TRADE: {int(tm_dist)}u teammate didn't trade")
                severity = max(severity, 4)

        # 7. OUTNUMBERED / CLUTCH
        if enemy_count > tm_count + 2:
            if tm_count == 0:
                mistakes.append(MistakeType.CLUTCH_ATTEMPT)
                reasons.append(f"CLUTCH: 1v{enemy_count}")
                severity = max(severity, 1)
            else:
                mistakes.append(MistakeType.OUTNUMBERED)
                reasons.append(f"OUTNUMBERED: {enemy_count}v{tm_count + 1}")
                severity = max(severity, 3)

        # 8. FIRST CONTACT
        if self.round_death_order == 1 and not mistakes:
            mistakes.append(MistakeType.FIRST_CONTACT)
            reasons.append("ENTRY: First contact")
            severity = max(severity, 2)

        # 9. Fair duel fallback
        if not mistakes:
            mistakes.append(MistakeType.FAIR_DUEL)
            reasons.append("AIM DUEL: Lost fair fight")
            severity = 1

        analysis = DeathAnalysis(
            victim_name=victim_name,
            victim_team=victim_team,
            attacker_name=attacker_name,
            tick=tick,
            round_num=round_num,
            position=victim_pos,
            mistakes=mistakes,
            reasons=reasons,
            severity=severity,
            was_tradeable=was_tradeable,
            was_traded=was_traded,
            teammate_distance=tm_dist,
            was_flashed=was_flashed,
            in_utility=in_util,
            enemy_count=enemy_count,
            teammate_count=tm_count,
        )

        self.death_history.append(analysis)
        self.round_deaths.append(analysis)
        self._update_stats(analysis)
        return analysis

    def update_kill(self, attacker_name: str, team: str):
        if attacker_name not in self.player_stats:
            self.player_stats[attacker_name] = PlayerStats(name=attacker_name, team=team)
        self.player_stats[attacker_name].kills += 1

    def get_rankings(self) -> List[PlayerStats]:
        return sorted(self.player_stats.values(), key=lambda p: -p.performance_score)

    def get_summary(self) -> dict:
        rankings = self.get_rankings()
        mistakes_total: Dict[str, int] = {}
        for d in self.death_history:
            key = d.primary_mistake().value
            mistakes_total[key] = mistakes_total.get(key, 0) + 1

        return {
            "total_deaths_analyzed": len(self.death_history),
            "mistake_distribution": mistakes_total,
            "player_rankings": [p.to_dict() for p in rankings],
            "death_details": [d.to_dict() for d in self.death_history],
        }

    # --- private helpers ---

    def _update_stats(self, a: DeathAnalysis):
        n = a.victim_name
        if n not in self.player_stats:
            self.player_stats[n] = PlayerStats(name=n, team=a.victim_team)
        s = self.player_stats[n]
        s.deaths += 1
        s.total_blame += a.blame_score()
        s.death_analyses.append(a)
        key = a.primary_mistake().value
        s.mistake_counts[key] = s.mistake_counts.get(key, 0) + 1

    def _victim_pos(self, ev, players, name) -> Tuple[float, float]:
        if ev.get("victim_pos"):
            p = ev["victim_pos"]
            if hasattr(p, "x"):
                return (p.x, p.y)
        for p in players:
            if p.get("name") == name:
                return (p.get("x", 0), p.get("y", 0))
        return (0, 0)

    def _nearest_tm_dist(self, pos, teammates) -> float:
        if not teammates:
            return 9999
        return min(
            math.sqrt((pos[0] - t.get("x", 0)) ** 2 + (pos[1] - t.get("y", 0)) ** 2)
            for t in teammates
        )

    def _enemy_angles(self, pos, enemies) -> int:
        if len(enemies) < 2:
            return len(enemies)
        sectors = set()
        for e in enemies:
            dx = e.get("x", 0) - pos[0]
            dy = e.get("y", 0) - pos[1]
            if dx == 0 and dy == 0:
                continue
            angle = math.atan2(dy, dx)
            sectors.add(int((angle + math.pi) / (math.pi / 4)) % 8)
        return len(sectors)

    def _check_traded(self, attacker, kills, tick) -> bool:
        for k in kills:
            if k.get("victim") == attacker:
                kt = k.get("tick", 0)
                if tick < kt <= tick + self.TRADE_WINDOW_TICKS:
                    return True
        return False

    def _was_flashed(self, pos, flashes, tick) -> bool:
        for f in flashes:
            if f.get("start", 0) <= tick <= f.get("start", 0) + self.FLASH_EFFECT_TICKS:
                dx = pos[0] - f.get("x", 0)
                dy = pos[1] - f.get("y", 0)
                if math.sqrt(dx * dx + dy * dy) < 800:
                    return True
        return False

    def _in_molly(self, pos, mollies, tick) -> bool:
        for m in mollies:
            if m.get("start", 0) <= tick <= m.get("end", 0):
                dx = pos[0] - m.get("x", 0)
                dy = pos[1] - m.get("y", 0)
                if math.sqrt(dx * dx + dy * dy) < 180:
                    return True
        return False
