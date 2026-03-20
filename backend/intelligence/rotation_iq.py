"""Rotation IQ Analyzer — evaluates rotation decisions and timing.

Adapted from Sacrilege Engine's rotation_iq module.
Analyzes:
  - Rotation timing (how quickly a player responds to info)
  - Over-rotations (leaving site too aggressively)
  - Ignored information (not rotating when evidence suggests they should)

Works with flat-dict events from the Neurotact demo pipeline.
"""

from dataclasses import dataclass, field
import math

from backend.intelligence.base import (
    Feedback, FeedbackCategory, FeedbackSeverity,
    ModuleScore, ModuleResult,
)


# Thresholds (in ticks at 64 tick-rate)
FAST_ROTATE_TICKS = 192    # ≤3 s
NORMAL_ROTATE_TICKS = 384  # ≤6 s
SLOW_ROTATE_TICKS = 640    # ≤10 s


@dataclass
class RotationEvent:
    """A single rotation decision."""
    round_num: int
    tick: int
    player_name: str

    trigger_event: str       # "kill", "plant", "death"
    trigger_tick: int
    reaction_ticks: int      # ticks until player appeared on the other side

    was_correct: bool = True
    was_over_rotation: bool = False
    was_ignored: bool = False

    @property
    def reaction_seconds(self) -> float:
        return self.reaction_ticks / 64.0


@dataclass
class RotationAnalysis:
    """Aggregate rotation analysis for one player."""
    rotations: list[RotationEvent] = field(default_factory=list)

    total_rotations: int = 0
    correct_rotations: int = 0
    over_rotations: int = 0
    ignored_info: int = 0

    avg_reaction_ticks: float = 0.0
    fast_rotations: int = 0
    slow_rotations: int = 0

    rotation_score: float = 50.0


class RotationIQAnalyzer:
    """Analyzes rotation decisions for a player.

    Uses kill / plant / death events to infer when rotations happen
    and whether the timing was appropriate.
    """

    # ── public API ──────────────────────────────────────────────

    def analyze(
        self,
        kill_events: list[dict],
        round_boundaries: list[dict],
        player_name: str,
        player_team: str,
    ) -> ModuleResult:
        """Run rotation analysis for *player_name*.

        Parameters
        ----------
        kill_events : list[dict]
            All kill events for the match (flat dicts with keys:
            tick, round_num, event_type, player_name, victim_name,
            team, attacker, victim_team, x, y …).
        round_boundaries : list[dict]
            ``[{"round_number": int, "start_tick": int}, …]``
        player_name : str
        player_team : str   CT or TERRORIST
        """
        result = self._analyze_rotations(
            kill_events, round_boundaries, player_name, player_team,
        )
        score = self._compute_score(result)
        feedbacks = self._generate_feedback(result)

        return ModuleResult(
            module_name="rotation_iq",
            score=score,
            feedbacks=feedbacks,
            raw_data={
                "total_rotations": result.total_rotations,
                "correct_rotations": result.correct_rotations,
                "over_rotations": result.over_rotations,
                "ignored_info": result.ignored_info,
                "avg_reaction_seconds": round(result.avg_reaction_ticks / 64.0, 1)
                    if result.avg_reaction_ticks else 0,
                "fast_rotations": result.fast_rotations,
                "slow_rotations": result.slow_rotations,
            },
        )

    # ── internals ───────────────────────────────────────────────

    def _analyze_rotations(
        self,
        kill_events: list[dict],
        round_boundaries: list[dict],
        player_name: str,
        player_team: str,
    ) -> RotationAnalysis:
        analysis = RotationAnalysis()

        rounds_map: dict[int, list[dict]] = {}
        for k in kill_events:
            rn = k.get("round_num", 0)
            rounds_map.setdefault(rn, []).append(k)

        for rn, round_kills in rounds_map.items():
            round_kills_sorted = sorted(round_kills, key=lambda e: e.get("tick", 0))

            # Track teammate deaths to detect when rotation info is available
            teammate_deaths: list[dict] = []
            player_kills: list[dict] = []

            for k in round_kills_sorted:
                victim = k.get("victim_name", "") or k.get("victim", "")
                attacker = k.get("attacker_name", "") or k.get("attacker", "")
                victim_team = k.get("victim_team", "")
                attacker_team = k.get("team", "")

                # Teammate died — info event
                if victim != player_name and victim_team == player_team:
                    teammate_deaths.append(k)

                # Player got a kill — might indicate rotation completed
                if attacker == player_name:
                    player_kills.append(k)

            # Detect rotation patterns
            for death in teammate_deaths:
                death_tick = death.get("tick", 0)
                death_x = death.get("x", 0)
                death_y = death.get("y", 0)

                # Did the player get a kill after this teammate death?
                subsequent_kills = [
                    pk for pk in player_kills
                    if pk.get("tick", 0) > death_tick
                    and pk.get("tick", 0) - death_tick < SLOW_ROTATE_TICKS * 2
                ]

                if subsequent_kills:
                    first_kill = subsequent_kills[0]
                    reaction = first_kill.get("tick", 0) - death_tick

                    # Check distance — did the player actually move?
                    kill_x = first_kill.get("x", 0)
                    kill_y = first_kill.get("y", 0)
                    dist = math.sqrt((kill_x - death_x) ** 2 + (kill_y - death_y) ** 2)

                    if dist > 500:  # Significant movement = rotation
                        rot = RotationEvent(
                            round_num=rn,
                            tick=first_kill.get("tick", 0),
                            player_name=player_name,
                            trigger_event="death",
                            trigger_tick=death_tick,
                            reaction_ticks=reaction,
                            was_correct=reaction < NORMAL_ROTATE_TICKS,
                        )

                        if reaction <= FAST_ROTATE_TICKS:
                            # Very fast — might be an over-rotation
                            rot.was_over_rotation = self._check_over_rotation(
                                death, first_kill, round_kills_sorted, player_team,
                            )
                            analysis.fast_rotations += 1
                        elif reaction > SLOW_ROTATE_TICKS:
                            analysis.slow_rotations += 1

                        analysis.rotations.append(rot)
                        analysis.total_rotations += 1

                        if rot.was_correct and not rot.was_over_rotation:
                            analysis.correct_rotations += 1
                        if rot.was_over_rotation:
                            analysis.over_rotations += 1

                elif len(teammate_deaths) >= 2:
                    # Player didn't rotate after multiple teammate deaths
                    analysis.ignored_info += 1

        # Compute averages
        if analysis.rotations:
            analysis.avg_reaction_ticks = sum(
                r.reaction_ticks for r in analysis.rotations
            ) / len(analysis.rotations)

        # Score
        analysis.rotation_score = self._raw_score(analysis)

        return analysis

    def _check_over_rotation(
        self,
        trigger_death: dict,
        player_kill: dict,
        round_kills: list[dict],
        player_team: str,
    ) -> bool:
        """Check if rotating left the original site undefended.

        An over-rotation is when the player leaves and then the
        original site gets hit (teammates die there after player left).
        """
        kill_tick = player_kill.get("tick", 0)

        post_kills = [
            k for k in round_kills
            if k.get("tick", 0) > kill_tick
            and (k.get("victim_team", "") == player_team)
        ]

        # If teammates die on the original site after the rotation, bad
        return len(post_kills) >= 2

    def _raw_score(self, analysis: RotationAnalysis) -> float:
        if analysis.total_rotations == 0:
            return 50.0  # Neutral — no data

        correct_pct = analysis.correct_rotations / analysis.total_rotations
        over_penalty = (analysis.over_rotations / analysis.total_rotations) * 30
        ignored_penalty = min(analysis.ignored_info * 10, 30)

        score = correct_pct * 80 - over_penalty - ignored_penalty + 20
        return max(0, min(100, score))

    def _compute_score(self, result: RotationAnalysis) -> ModuleScore:
        return ModuleScore(
            module_name="rotation_iq",
            overall_score=result.rotation_score,
            components={
                "total_rotations": result.total_rotations,
                "correct": result.correct_rotations,
                "over_rotations": result.over_rotations,
                "ignored_info": result.ignored_info,
                "fast": result.fast_rotations,
                "slow": result.slow_rotations,
            },
        )

    def _generate_feedback(self, result: RotationAnalysis) -> list[Feedback]:
        feedbacks: list[Feedback] = []

        if result.over_rotations >= 2:
            rounds = list({r.round_num for r in result.rotations if r.was_over_rotation})
            feedbacks.append(Feedback(
                category=FeedbackCategory.TACTICAL,
                severity=FeedbackSeverity.MAJOR,
                priority=3,
                title=f"Over-rotated {result.over_rotations}x",
                description="You left your site too aggressively, exposing it to the real execute.",
                fix="Hold your position until you have 2+ pieces of info confirming the rotation is correct.",
                rounds=rounds,
                source_module="rotation_iq",
            ))

        if result.ignored_info >= 2:
            feedbacks.append(Feedback(
                category=FeedbackCategory.TACTICAL,
                severity=FeedbackSeverity.MAJOR,
                priority=4,
                title=f"Ignored rotation info {result.ignored_info}x",
                description="Teammates died but you didn't adjust your position.",
                fix="Pay attention to the kill feed; rotate or reposition when teammates fall.",
                source_module="rotation_iq",
            ))

        if result.slow_rotations >= 3:
            feedbacks.append(Feedback(
                category=FeedbackCategory.TACTICAL,
                severity=FeedbackSeverity.MINOR,
                priority=6,
                title=f"Slow rotations ({result.slow_rotations}x >10s)",
                description="Your rotation timing is consistently late.",
                fix="Use shorter rotation paths and keep your knife out while rotating.",
                source_module="rotation_iq",
            ))

        if result.total_rotations > 0 and result.correct_rotations == result.total_rotations:
            feedbacks.append(Feedback(
                category=FeedbackCategory.TACTICAL,
                severity=FeedbackSeverity.MINOR,
                priority=10,
                title="Perfect rotations",
                description=f"All {result.total_rotations} rotations were well-timed.",
                fix="Keep it up!",
                source_module="rotation_iq",
            ))

        return feedbacks
