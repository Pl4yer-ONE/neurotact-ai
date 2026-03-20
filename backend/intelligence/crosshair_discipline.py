"""Crosshair Discipline Analyzer — evaluates aim fundamentals.

Adapted from Sacrilege Engine's crosshair_discipline module.
Analyzes:
  - Head-level tracking (headshot rate per weapon class)
  - Pre-aim accuracy (first-bullet hit rate)
  - Flick dependency (how often the player relies on flicks vs pre-aim)

Works with flat-dict events from the Neurotact demo pipeline.
"""

from dataclasses import dataclass, field

from backend.intelligence.base import (
    Feedback, FeedbackCategory, FeedbackSeverity,
    ModuleScore, ModuleResult,
)


# Weapon classifications
RIFLE_WEAPONS = {
    "ak47", "m4a1", "m4a1_silencer", "m4a1_silencer_off",
    "aug", "sg556", "galil", "famas",
}
SMG_WEAPONS = {
    "mp9", "mac10", "mp7", "mp5sd", "ump45", "p90", "bizon",
}
SNIPER_WEAPONS = {"awp", "ssg08", "scar20", "g3sg1"}
PISTOL_WEAPONS = {
    "glock", "usp_silencer", "hkp2000", "p250", "tec9",
    "fiveseven", "cz75a", "deagle", "revolver",
}


def _weapon_class(weapon: str) -> str:
    w = weapon.lower().replace(" ", "")
    if w in RIFLE_WEAPONS:
        return "rifle"
    if w in SMG_WEAPONS:
        return "smg"
    if w in SNIPER_WEAPONS:
        return "sniper"
    if w in PISTOL_WEAPONS:
        return "pistol"
    return "other"


@dataclass
class CrosshairAnalysis:
    """Aggregate crosshair discipline for one player."""
    total_kills: int = 0
    headshot_kills: int = 0

    # Breakdowns by weapon class
    rifle_kills: int = 0
    rifle_hs: int = 0
    smg_kills: int = 0
    smg_hs: int = 0
    pistol_kills: int = 0
    pistol_hs: int = 0
    sniper_kills: int = 0
    sniper_hs: int = 0

    # Pre-aim (first kill of a round = entry frag indicator)
    entry_kills: int = 0
    entry_hs: int = 0

    # Flick dependency — kills where the player was NOT pre-aimed
    # (approximated: non-headshot rifle kills at close range)
    flick_kills: int = 0

    crosshair_score: float = 50.0


class CrosshairDisciplineAnalyzer:
    """Analyzes crosshair discipline for a player."""

    # Benchmark headshot rates (approximate for context)
    RIFLE_HS_BENCHMARK = 0.50   # Good players: ~50 % rifle HS
    PISTOL_HS_BENCHMARK = 0.35
    ENTRY_HS_BENCHMARK = 0.40

    def analyze(
        self,
        kill_events: list[dict],
        player_name: str,
    ) -> ModuleResult:
        """Run crosshair discipline analysis.

        Parameters
        ----------
        kill_events : list[dict]
            Kill-type events for the whole match.
        player_name : str
            Player to analyze.
        """
        result = self._analyze_discipline(kill_events, player_name)
        score = self._compute_score(result)
        feedbacks = self._generate_feedback(result)

        return ModuleResult(
            module_name="crosshair_discipline",
            score=score,
            feedbacks=feedbacks,
            raw_data={
                "total_kills": result.total_kills,
                "headshot_kills": result.headshot_kills,
                "overall_hs_pct": round(
                    result.headshot_kills / max(1, result.total_kills) * 100, 1
                ),
                "rifle_hs_pct": round(
                    result.rifle_hs / max(1, result.rifle_kills) * 100, 1
                ),
                "pistol_hs_pct": round(
                    result.pistol_hs / max(1, result.pistol_kills) * 100, 1
                ),
                "entry_hs_pct": round(
                    result.entry_hs / max(1, result.entry_kills) * 100, 1
                ),
                "flick_dependency": round(
                    result.flick_kills / max(1, result.rifle_kills) * 100, 1
                ),
                "rifle_kills": result.rifle_kills,
                "pistol_kills": result.pistol_kills,
                "sniper_kills": result.sniper_kills,
            },
        )

    # ── internals ───────────────────────────────────────────────

    def _analyze_discipline(
        self, kill_events: list[dict], player_name: str,
    ) -> CrosshairAnalysis:
        analysis = CrosshairAnalysis()

        # Group kills by round for entry-frag detection
        rounds_map: dict[int, list[dict]] = {}
        for k in kill_events:
            if k.get("event_type") != "kill":
                continue
            rn = k.get("round_num", 0)
            rounds_map.setdefault(rn, []).append(k)

        # Track first kill per round
        first_kill_per_round: dict[int, dict] = {}
        for rn, kills in rounds_map.items():
            sorted_kills = sorted(kills, key=lambda e: e.get("tick", 0))
            if sorted_kills:
                first_kill_per_round[rn] = sorted_kills[0]

        # Analyze player's kills
        for k in kill_events:
            if k.get("event_type") != "kill":
                continue

            attacker = k.get("attacker_name", "") or k.get("attacker", "") or k.get("player_name", "")
            if attacker != player_name:
                continue

            analysis.total_kills += 1
            hs = k.get("headshot", False)
            weapon = k.get("weapon", "")
            wclass = _weapon_class(weapon)

            if hs:
                analysis.headshot_kills += 1

            # Per weapon class
            if wclass == "rifle":
                analysis.rifle_kills += 1
                if hs:
                    analysis.rifle_hs += 1
                else:
                    # Non-HS rifle kill = potential flick
                    analysis.flick_kills += 1
            elif wclass == "smg":
                analysis.smg_kills += 1
                if hs:
                    analysis.smg_hs += 1
            elif wclass == "pistol":
                analysis.pistol_kills += 1
                if hs:
                    analysis.pistol_hs += 1
            elif wclass == "sniper":
                analysis.sniper_kills += 1
                if hs:
                    analysis.sniper_hs += 1

            # Entry frag check
            rn = k.get("round_num", 0)
            if rn in first_kill_per_round:
                fk = first_kill_per_round[rn]
                fk_attacker = fk.get("attacker_name", "") or fk.get("attacker", "") or fk.get("player_name", "")
                if fk_attacker == player_name:
                    analysis.entry_kills += 1
                    if hs:
                        analysis.entry_hs += 1

        analysis.crosshair_score = self._raw_score(analysis)
        return analysis

    def _raw_score(self, a: CrosshairAnalysis) -> float:
        if a.total_kills == 0:
            return 50.0

        overall_hs = a.headshot_kills / a.total_kills

        # Weight rifle HS more heavily
        rifle_hs = a.rifle_hs / max(1, a.rifle_kills)
        rifle_weight = min(a.rifle_kills / max(1, a.total_kills), 0.7)

        # Flick penalty
        flick_rate = a.flick_kills / max(1, a.rifle_kills)
        flick_penalty = max(0, (flick_rate - 0.5)) * 20  # Penalize >50% body shots

        score = (
            overall_hs * 40
            + rifle_hs * rifle_weight * 40
            + (1 - flick_rate) * 20
            - flick_penalty
        )

        # Normalize to 0-100
        return max(0, min(100, score * 100 / 80))

    def _compute_score(self, result: CrosshairAnalysis) -> ModuleScore:
        return ModuleScore(
            module_name="crosshair_discipline",
            overall_score=result.crosshair_score,
            components={
                "overall_hs_pct": round(
                    result.headshot_kills / max(1, result.total_kills) * 100, 1
                ),
                "rifle_hs_pct": round(
                    result.rifle_hs / max(1, result.rifle_kills) * 100, 1
                ),
                "pistol_hs_pct": round(
                    result.pistol_hs / max(1, result.pistol_kills) * 100, 1
                ),
                "entry_hs_pct": round(
                    result.entry_hs / max(1, result.entry_kills) * 100, 1
                ),
                "flick_dependency": round(
                    result.flick_kills / max(1, result.rifle_kills) * 100, 1
                ),
            },
        )

    def _generate_feedback(self, result: CrosshairAnalysis) -> list[Feedback]:
        feedbacks: list[Feedback] = []

        if result.total_kills == 0:
            return feedbacks

        overall_hs = result.headshot_kills / result.total_kills

        # Low overall HS rate
        if result.total_kills >= 5 and overall_hs < 0.30:
            feedbacks.append(Feedback(
                category=FeedbackCategory.MECHANICAL,
                severity=FeedbackSeverity.MAJOR,
                priority=2,
                title=f"Low headshot rate: {overall_hs:.0%}",
                description="Your crosshair placement needs work — aim at head level.",
                fix="Practice pre-aiming head level on common angles. Use workshop maps like Aim Botz.",
                source_module="crosshair_discipline",
            ))

        # High rifle HS = good
        if result.rifle_kills >= 5:
            rifle_hs = result.rifle_hs / result.rifle_kills
            if rifle_hs >= 0.55:
                feedbacks.append(Feedback(
                    category=FeedbackCategory.MECHANICAL,
                    severity=FeedbackSeverity.MINOR,
                    priority=10,
                    title=f"Excellent rifle HS: {rifle_hs:.0%}",
                    description="Your crosshair placement with rifles is above average.",
                    fix="Keep it up!",
                    source_module="crosshair_discipline",
                ))
            elif rifle_hs < 0.35:
                feedbacks.append(Feedback(
                    category=FeedbackCategory.MECHANICAL,
                    severity=FeedbackSeverity.MAJOR,
                    priority=3,
                    title=f"Low rifle HS: {rifle_hs:.0%}",
                    description="You're spraying for body shots too often with rifles.",
                    fix="Focus on first-bullet accuracy. Tap/burst at head level before spraying.",
                    source_module="crosshair_discipline",
                ))

        # Flick dependency
        if result.rifle_kills >= 5:
            flick_rate = result.flick_kills / result.rifle_kills
            if flick_rate > 0.65:
                feedbacks.append(Feedback(
                    category=FeedbackCategory.MECHANICAL,
                    severity=FeedbackSeverity.MINOR,
                    priority=5,
                    title=f"High flick dependency: {flick_rate:.0%}",
                    description="You're relying on reactive aim instead of pre-aiming.",
                    fix="Pre-aim common angles and clear them methodically instead of flicking.",
                    source_module="crosshair_discipline",
                ))

        # Entry frag precision
        if result.entry_kills >= 3:
            entry_hs = result.entry_hs / result.entry_kills
            if entry_hs < 0.25:
                feedbacks.append(Feedback(
                    category=FeedbackCategory.MECHANICAL,
                    severity=FeedbackSeverity.MINOR,
                    priority=6,
                    title=f"Low entry frag HS: {entry_hs:.0%}",
                    description="Your first-bullet placement on entries is poor.",
                    fix="Pre-aim typical hold angles when entering sites.",
                    source_module="crosshair_discipline",
                ))

        return feedbacks
