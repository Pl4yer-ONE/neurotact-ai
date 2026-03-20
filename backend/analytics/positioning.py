"""Death positioning analysis.

Analyzes where players die and whether those positions are
commonly considered "bad" spots (exposed crossfires, predictable
angles) for each map.
"""
import logging
from typing import Optional

logger = logging.getLogger("neurotact.analytics.positioning")


# Per-map "danger zones" — areas where dying frequently indicates
# a positioning problem. These are pixel coordinate rectangles
# on a 1024x1024 minimap.
# Format: [(x_min, y_min, x_max, y_max, name, severity), ...]

DANGER_ZONES = {
    "de_dust2": [
        (400, 300, 500, 400, "Mid Doors (exposed)", "high"),
        (600, 150, 700, 250, "Long A open", "medium"),
        (200, 500, 350, 600, "B Tunnel exit", "medium"),
        (500, 400, 600, 500, "CT Mid", "high"),
        (650, 350, 750, 450, "A Short crossfire", "medium"),
    ],
    "de_mirage": [
        (400, 350, 500, 450, "Mid window peek", "high"),
        (600, 200, 700, 300, "A Ramp open", "medium"),
        (200, 400, 300, 500, "B Apartments push", "medium"),
        (500, 250, 600, 350, "Connector exposed", "high"),
    ],
    "de_inferno": [
        (350, 300, 450, 400, "Mid corridor", "high"),
        (600, 150, 700, 250, "A Long exposed", "medium"),
        (200, 500, 300, 600, "Banana choke", "high"),
    ],
}


def analyze_death_positions(
    deaths: list[dict],
    map_name: str,
    img_size: int = 1024,
) -> dict:
    """Analyze death positions against known danger zones.
    
    Returns:
        Dict with danger zone statistics and positioning score.
    """
    zones = DANGER_ZONES.get(map_name, [])
    if not zones:
        return {
            "score": 50.0,
            "total_deaths": len(deaths),
            "danger_zone_deaths": 0,
            "zones_hit": [],
            "message": f"No danger zone data for {map_name}"
        }

    total = len(deaths)
    if total == 0:
        return {
            "score": 100.0,
            "total_deaths": 0,
            "danger_zone_deaths": 0,
            "zones_hit": [],
        }

    zone_hits = {z[4]: 0 for z in zones}
    danger_deaths = 0

    for death in deaths:
        px = death.get("px", 0)
        py = death.get("py", 0)

        for x_min, y_min, x_max, y_max, name, severity in zones:
            if x_min <= px <= x_max and y_min <= py <= y_max:
                zone_hits[name] += 1
                danger_deaths += 1
                break

    # Positioning score: 100 = no danger zone deaths,
    # each danger zone death reduces score by ~5 points
    score = max(0, 100 - (danger_deaths / max(total, 1) * 100))

    # Sort zones by frequency
    zones_hit = sorted(
        [{"zone": k, "deaths": v} for k, v in zone_hits.items() if v > 0],
        key=lambda x: x["deaths"],
        reverse=True
    )

    return {
        "score": round(score, 1),
        "total_deaths": total,
        "danger_zone_deaths": danger_deaths,
        "danger_pct": round(danger_deaths / max(total, 1) * 100, 1),
        "zones_hit": zones_hit,
    }


def analyze_death_timing(deaths: list[dict], total_rounds: int) -> dict:
    """Analyze WHEN in the round the player typically dies.
    
    Early deaths (first 30s) = over-aggression.
    Late deaths (last 15s) = poor rotation/clutch pressure.
    """
    if not deaths:
        return {
            "early_deaths": 0,
            "mid_deaths": 0,
            "late_deaths": 0,
            "avg_death_time": 0,
        }

    early = 0  # First 30s of round
    mid = 0    # 30s–75s
    late = 0   # Last 40s

    for d in deaths:
        tick = d.get("tick", 0)
        # CS2: 64 ticks/sec on Valve, ~30s = ~1920 ticks into round
        # Rough: early < 2000 ticks, late > 5000 ticks
        round_tick = tick % 7680  # ~2 min per round at 64 tick

        if round_tick < 1920:
            early += 1
        elif round_tick < 4800:
            mid += 1
        else:
            late += 1

    total = len(deaths)
    return {
        "early_deaths": early,
        "early_pct": round(early / max(total, 1) * 100, 1),
        "mid_deaths": mid,
        "mid_pct": round(mid / max(total, 1) * 100, 1),
        "late_deaths": late,
        "late_pct": round(late / max(total, 1) * 100, 1),
        "over_aggression_flag": early / max(total, 1) > 0.5,
    }


def generate_positioning_report(
    deaths: list[dict],
    map_name: str,
    total_rounds: int,
) -> dict:
    """Full positioning analysis report."""
    position_analysis = analyze_death_positions(deaths, map_name)
    timing_analysis = analyze_death_timing(deaths, total_rounds)

    # Overall grade
    score = position_analysis["score"]
    if timing_analysis["over_aggression_flag"]:
        score -= 15  # Penalty for dying too early too often

    grade = "A" if score >= 80 else "B" if score >= 65 else "C" if score >= 50 else "D" if score >= 35 else "F"

    return {
        "positioning": position_analysis,
        "timing": timing_analysis,
        "overall_score": round(max(0, score), 1),
        "grade": grade,
    }
