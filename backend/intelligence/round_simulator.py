"""Round Simulator — win probability & what-if analysis.

Adapted from Sacrilege Engine's round_simulator module.
Analyzes:
  - Win probability changes per death (how much each death hurt)
  - Impact rating for each player
  - "What-if" scenarios — how the round would have changed if a death didn't happen

Works with flat-dict events from the Neurotact demo pipeline.
"""

from dataclasses import dataclass, field
import math

from backend.intelligence.base import (
    Feedback, FeedbackCategory, FeedbackSeverity,
    ModuleScore, ModuleResult,
)


# Base win-probability table: (ct_alive, t_alive) -> CT win probability
# From professional CS2 data (approximate).
WIN_PROB_TABLE: dict[tuple[int, int], float] = {
    # Even
    (5, 5): 0.53, (4, 4): 0.53, (3, 3): 0.53, (2, 2): 0.53, (1, 1): 0.55,
    # CT advantage
    (5, 4): 0.65, (5, 3): 0.80, (5, 2): 0.92, (5, 1): 0.97, (5, 0): 1.0,
    (4, 3): 0.68, (4, 2): 0.83, (4, 1): 0.94, (4, 0): 1.0,
    (3, 2): 0.67, (3, 1): 0.85, (3, 0): 1.0,
    (2, 1): 0.72, (2, 0): 1.0,
    (1, 0): 1.0,
    # T advantage
    (4, 5): 0.40, (3, 5): 0.22, (2, 5): 0.10, (1, 5): 0.04, (0, 5): 0.0,
    (3, 4): 0.38, (2, 4): 0.20, (1, 4): 0.08, (0, 4): 0.0,
    (2, 3): 0.37, (1, 3): 0.18, (0, 3): 0.0,
    (1, 2): 0.32, (0, 2): 0.0,
    (0, 1): 0.0,
    (0, 0): 0.5,
}

# Bomb modifiers
BOMB_PLANTED_CT_PENALTY = -0.20  # CT win prob drops when bomb is planted
BOMB_DEFUSE_KIT_BONUS = 0.05


@dataclass
class DeathImpact:
    """Impact of a single death on the round outcome."""
    round_num: int
    tick: int
    victim_name: str
    victim_team: str
    attacker_name: str

    # Probability swing
    win_prob_before: float = 0.5
    win_prob_after: float = 0.5
    prob_change: float = 0.0  # Positive = hurt victim's team

    # Context
    ct_alive_before: int = 5
    t_alive_before: int = 5
    was_entry: bool = False
    was_bomb_planted: bool = False


@dataclass
class RoundSimulation:
    """Simulation results for one round."""
    round_num: int
    winner: str = ""  # CT or TERRORIST

    death_impacts: list[DeathImpact] = field(default_factory=list)
    most_impactful_death: str = ""  # victim name
    biggest_swing: float = 0.0


@dataclass
class SimulationAnalysis:
    """Aggregate simulation analysis for a player."""
    rounds: list[RoundSimulation] = field(default_factory=list)

    total_deaths: int = 0
    high_impact_deaths: int = 0  # Deaths that swung >15% win prob
    low_impact_deaths: int = 0   # Deaths that swung <5% win prob

    avg_death_impact: float = 0.0
    total_impact_given: float = 0.0  # Sum of impact from kills player got

    economy_score: float = 50.0


class RoundSimulator:
    """Simulates round win probabilities and death impact.

    Uses a lookup table of win probabilities based on player counts
    and bomb status.
    """

    def analyze(
        self,
        kill_events: list[dict],
        round_boundaries: list[dict],
        player_name: str,
        player_team: str,
    ) -> ModuleResult:
        """Run round simulation analysis.

        Parameters
        ----------
        kill_events : list[dict]
            Kill events (event_type == "kill" only).
        round_boundaries : list[dict]
            ``[{"round_number": int, "start_tick": int}, …]``
        player_name : str
        player_team : str   CT or TERRORIST
        """
        analysis = self._simulate_rounds(
            kill_events, round_boundaries, player_name, player_team,
        )
        score = self._compute_score(analysis)
        feedbacks = self._generate_feedback(analysis, player_name)

        # Build per-round summary
        round_summaries = []
        for rs in analysis.rounds:
            entry = {
                "round": rs.round_num,
                "winner": rs.winner,
                "deaths": len(rs.death_impacts),
                "most_impactful": rs.most_impactful_death,
                "biggest_swing": round(rs.biggest_swing * 100, 1),
            }
            round_summaries.append(entry)

        return ModuleResult(
            module_name="round_simulator",
            score=score,
            feedbacks=feedbacks,
            raw_data={
                "total_deaths": analysis.total_deaths,
                "high_impact_deaths": analysis.high_impact_deaths,
                "low_impact_deaths": analysis.low_impact_deaths,
                "avg_death_impact_pct": round(analysis.avg_death_impact * 100, 1),
                "total_impact_given_pct": round(analysis.total_impact_given * 100, 1),
                "round_summaries": round_summaries,
            },
        )

    # ── internals ───────────────────────────────────────────────

    def _get_win_prob(self, ct_alive: int, t_alive: int, bomb_planted: bool = False) -> float:
        """Get CT win probability for given state."""
        ct_alive = max(0, min(5, ct_alive))
        t_alive = max(0, min(5, t_alive))

        prob = WIN_PROB_TABLE.get((ct_alive, t_alive), 0.5)

        if bomb_planted:
            prob = max(0, prob + BOMB_PLANTED_CT_PENALTY)

        return prob

    def _simulate_rounds(
        self,
        kill_events: list[dict],
        round_boundaries: list[dict],
        player_name: str,
        player_team: str,
    ) -> SimulationAnalysis:
        analysis = SimulationAnalysis()

        # Group kills by round
        rounds_map: dict[int, list[dict]] = {}
        for k in kill_events:
            if k.get("event_type") != "kill":
                continue
            rn = k.get("round_num", 0)
            rounds_map.setdefault(rn, []).append(k)

        player_death_impacts: list[float] = []
        player_kill_impacts: list[float] = []

        for rn in sorted(rounds_map.keys()):
            kills = sorted(rounds_map[rn], key=lambda e: e.get("tick", 0))

            sim = RoundSimulation(round_num=rn)
            ct_alive = 5
            t_alive = 5
            bomb_planted = False
            is_entry = True

            for kill in kills:
                attacker_team = kill.get("team", "")
                victim_team = kill.get("victim_team", "")
                victim = kill.get("victim_name", "") or kill.get("victim", "")
                attacker = kill.get("attacker_name", "") or kill.get("attacker", "") or kill.get("player_name", "")

                # Win prob before this death
                prob_before = self._get_win_prob(ct_alive, t_alive, bomb_planted)

                # Update alive counts
                if victim_team == "CT":
                    ct_alive = max(0, ct_alive - 1)
                elif victim_team == "TERRORIST" or victim_team == "T":
                    t_alive = max(0, t_alive - 1)
                else:
                    # Infer from attacker team
                    if attacker_team == "CT":
                        t_alive = max(0, t_alive - 1)
                    else:
                        ct_alive = max(0, ct_alive - 1)

                # Win prob after
                prob_after = self._get_win_prob(ct_alive, t_alive, bomb_planted)

                # Calculate impact from victim's team perspective
                prob_change = abs(prob_after - prob_before)

                impact = DeathImpact(
                    round_num=rn,
                    tick=kill.get("tick", 0),
                    victim_name=victim,
                    victim_team=victim_team,
                    attacker_name=attacker,
                    win_prob_before=prob_before,
                    win_prob_after=prob_after,
                    prob_change=prob_change,
                    ct_alive_before=ct_alive + (1 if victim_team == "CT" else 0),
                    t_alive_before=t_alive + (1 if victim_team in ("TERRORIST", "T") else 0),
                    was_entry=is_entry,
                    was_bomb_planted=bomb_planted,
                )

                sim.death_impacts.append(impact)

                # Track player-specific impacts
                if victim == player_name:
                    player_death_impacts.append(prob_change)
                    analysis.total_deaths += 1
                    if prob_change > 0.15:
                        analysis.high_impact_deaths += 1
                    elif prob_change < 0.05:
                        analysis.low_impact_deaths += 1

                if attacker == player_name:
                    player_kill_impacts.append(prob_change)

                # Track most impactful death
                if prob_change > sim.biggest_swing:
                    sim.biggest_swing = prob_change
                    sim.most_impactful_death = victim

                is_entry = False

            # Determine round winner from last kill
            if kills:
                last_team = kills[-1].get("team", "")
                sim.winner = last_team

            analysis.rounds.append(sim)

        # Compute aggregates
        if player_death_impacts:
            analysis.avg_death_impact = sum(player_death_impacts) / len(player_death_impacts)
        if player_kill_impacts:
            analysis.total_impact_given = sum(player_kill_impacts)

        analysis.economy_score = self._raw_score(analysis)
        return analysis

    def _raw_score(self, analysis: SimulationAnalysis) -> float:
        if analysis.total_deaths == 0:
            return 70.0  # Good — didn't die much

        # Lower avg impact = better (died in less impactful situations)
        impact_factor = 1 - min(analysis.avg_death_impact * 3, 1.0)

        # Kills impact bonus
        kill_bonus = min(analysis.total_impact_given * 20, 30)

        # High-impact death penalty
        high_impact_penalty = analysis.high_impact_deaths * 8

        score = impact_factor * 60 + kill_bonus - high_impact_penalty + 20
        return max(0, min(100, score))

    def _compute_score(self, analysis: SimulationAnalysis) -> ModuleScore:
        return ModuleScore(
            module_name="round_simulator",
            overall_score=analysis.economy_score,
            components={
                "total_deaths": analysis.total_deaths,
                "high_impact_deaths": analysis.high_impact_deaths,
                "low_impact_deaths": analysis.low_impact_deaths,
                "avg_death_impact_pct": round(analysis.avg_death_impact * 100, 1),
                "kill_impact_pct": round(analysis.total_impact_given * 100, 1),
            },
        )

    def _generate_feedback(
        self, analysis: SimulationAnalysis, player_name: str,
    ) -> list[Feedback]:
        feedbacks: list[Feedback] = []

        if analysis.high_impact_deaths >= 3:
            rounds = []
            for rs in analysis.rounds:
                for d in rs.death_impacts:
                    if d.victim_name == player_name and d.prob_change > 0.15:
                        rounds.append(d.round_num)

            feedbacks.append(Feedback(
                category=FeedbackCategory.TACTICAL,
                severity=FeedbackSeverity.CRITICAL,
                priority=1,
                title=f"High-impact deaths: {analysis.high_impact_deaths}x",
                description=(
                    f"Your deaths swung win probability by >{15}% in "
                    f"{analysis.high_impact_deaths} rounds. These are game-changing mistakes."
                ),
                fix="Avoid taking fights when your death would be catastrophic (e.g. in a 3v3 as the anchor).",
                rounds=rounds,
                source_module="round_simulator",
            ))

        if analysis.avg_death_impact > 0.12:
            feedbacks.append(Feedback(
                category=FeedbackCategory.TACTICAL,
                severity=FeedbackSeverity.MAJOR,
                priority=3,
                title=f"High avg death impact: {analysis.avg_death_impact * 100:.0f}%",
                description="On average, your deaths significantly reduced your team's win probability.",
                fix="Play safer in disadvantageous situations. Stay alive for retakes/post-plants.",
                source_module="round_simulator",
            ))

        if analysis.total_impact_given > 1.5:
            feedbacks.append(Feedback(
                category=FeedbackCategory.TACTICAL,
                severity=FeedbackSeverity.MINOR,
                priority=10,
                title=f"High kill impact: {analysis.total_impact_given * 100:.0f}% total",
                description="Your kills provided massive win probability swings for your team.",
                fix="Keep it up — your frags are winning rounds!",
                source_module="round_simulator",
            ))

        # Entry death pattern
        entry_death_rounds = []
        for rs in analysis.rounds:
            for d in rs.death_impacts:
                if d.victim_name == player_name and d.was_entry:
                    entry_death_rounds.append(d.round_num)

        if len(entry_death_rounds) >= 4:
            feedbacks.append(Feedback(
                category=FeedbackCategory.TACTICAL,
                severity=FeedbackSeverity.MAJOR,
                priority=4,
                title=f"First death in {len(entry_death_rounds)} rounds",
                description="You're dying first too often, giving the enemy an instant advantage.",
                fix="Let a teammate take first contact, or use utility to enter safer.",
                rounds=entry_death_rounds,
                source_module="round_simulator",
            ))

        return feedbacks
