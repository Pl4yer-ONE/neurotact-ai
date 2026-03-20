"""Rank-based benchmark comparisons for CS2 metrics.

CS2 doesn't expose rank data via GSI, but FACEIT levels give us
a good proxy. These benchmarks are derived from community data
and represent average values per skill tier.
"""

# FACEIT level → approximate metric benchmarks
BENCHMARKS = {
    # Level: {"metric": (average, description)}
    1: {
        "adr": 55.0,
        "kast": 55.0,
        "headshot_pct": 30.0,
        "rating_2": 0.75,
        "utility_per_round": 0.5,
        "economy_sync": 60.0,
        "first_kill_ratio": 0.6,
    },
    3: {
        "adr": 65.0,
        "kast": 60.0,
        "headshot_pct": 38.0,
        "rating_2": 0.85,
        "utility_per_round": 0.8,
        "economy_sync": 68.0,
        "first_kill_ratio": 0.7,
    },
    5: {
        "adr": 72.0,
        "kast": 65.0,
        "headshot_pct": 42.0,
        "rating_2": 0.95,
        "utility_per_round": 1.2,
        "economy_sync": 74.0,
        "first_kill_ratio": 0.85,
    },
    7: {
        "adr": 78.0,
        "kast": 68.0,
        "headshot_pct": 48.0,
        "rating_2": 1.05,
        "utility_per_round": 1.5,
        "economy_sync": 80.0,
        "first_kill_ratio": 0.95,
    },
    10: {
        "adr": 85.0,
        "kast": 73.0,
        "headshot_pct": 55.0,
        "rating_2": 1.15,
        "utility_per_round": 2.0,
        "economy_sync": 88.0,
        "first_kill_ratio": 1.1,
    },
}


def get_benchmark(faceit_level: int = 5) -> dict:
    """Get benchmark values for a given FACEIT level.
    
    Interpolates between defined levels if needed.
    """
    if faceit_level in BENCHMARKS:
        return BENCHMARKS[faceit_level]

    # Find surrounding levels
    levels = sorted(BENCHMARKS.keys())
    if faceit_level <= levels[0]:
        return BENCHMARKS[levels[0]]
    if faceit_level >= levels[-1]:
        return BENCHMARKS[levels[-1]]

    # Interpolate
    lower = max(l for l in levels if l <= faceit_level)
    upper = min(l for l in levels if l >= faceit_level)

    if lower == upper:
        return BENCHMARKS[lower]

    t = (faceit_level - lower) / (upper - lower)
    result = {}
    for key in BENCHMARKS[lower]:
        low_val = BENCHMARKS[lower][key]
        high_val = BENCHMARKS[upper][key]
        result[key] = round(low_val + (high_val - low_val) * t, 1)

    return result


def compare_to_benchmark(
    player_stats: dict,
    faceit_level: int = 5
) -> dict:
    """Compare player stats against their rank benchmark.
    
    Returns a dict with each metric's comparison:
    - value: player's value
    - benchmark: expected value
    - diff: difference (positive = above average)
    - percentile_estimate: rough percentile for their rank
    - verdict: "above" | "at" | "below"
    """
    benchmark = get_benchmark(faceit_level)
    comparisons = {}

    for metric, expected in benchmark.items():
        actual = player_stats.get(metric, 0)
        diff = actual - expected
        pct_diff = (diff / max(expected, 1)) * 100

        if pct_diff > 10:
            verdict = "above"
        elif pct_diff < -10:
            verdict = "below"
        else:
            verdict = "at"

        comparisons[metric] = {
            "value": actual,
            "benchmark": expected,
            "diff": round(diff, 1),
            "pct_diff": round(pct_diff, 1),
            "verdict": verdict,
        }

    return {
        "faceit_level": faceit_level,
        "comparisons": comparisons,
        "strengths": [k for k, v in comparisons.items() if v["verdict"] == "above"],
        "weaknesses": [k for k, v in comparisons.items() if v["verdict"] == "below"],
    }
