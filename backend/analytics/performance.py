"""CS2 performance metrics — the numbers that actually matter.

ADR, KAST, utility efficiency, economy sync, headshot %,
first kill/death ratios, and HLTV 2.0-style rating.
"""
from typing import Any


def calculate_adr(total_damage: float, total_rounds: int) -> float:
    """Average Damage per Round."""
    return round(total_damage / max(total_rounds, 1), 1)


def calculate_kast(rounds_data: list[dict], player_name: str) -> float:
    """Percentage of rounds with at least one Kill, Assist, Survived, or Trade.
    
    This is the single most predictive metric for CS2 impact.
    Pro average: ~70%. Below 60% = consistent problem.
    """
    if not rounds_data:
        return 0.0

    kast_rounds = 0
    for r in rounds_data:
        kills = r.get("kills", [])
        players = r.get("players", [])

        killed = any(k.get("killer") == player_name for k in kills)
        assisted = any(k.get("assister") == player_name for k in kills)
        survived = any(
            p.get("name") == player_name and p.get("survived", False)
            for p in players
        )
        traded = any(
            k.get("victim") == player_name and k.get("traded", False)
            for k in kills
        )

        if killed or assisted or survived or traded:
            kast_rounds += 1

    return round(kast_rounds / len(rounds_data) * 100, 1)


def calculate_headshot_pct(headshot_kills: int, total_kills: int) -> float:
    """Headshot percentage."""
    if total_kills == 0:
        return 0.0
    return round(headshot_kills / total_kills * 100, 1)


def calculate_first_kill_ratio(first_kills: int, first_deaths: int) -> float:
    """First kill / first death ratio. >1.0 is good."""
    if first_deaths == 0:
        return float(first_kills) if first_kills > 0 else 0.0
    return round(first_kills / first_deaths, 2)


def calculate_utility_efficiency(utility_events: dict) -> dict:
    """Utility usage breakdown and efficiency metrics."""
    smokes = utility_events.get("smokegrenade_detonate", [])
    flashes = utility_events.get("flashbang_detonate", [])
    he = utility_events.get("hegrenade_detonate", [])
    mollies = utility_events.get("inferno_startburn", [])

    smoke_count = len(smokes) if hasattr(smokes, '__len__') else 0
    flash_count = len(flashes) if hasattr(flashes, '__len__') else 0
    he_count = len(he) if hasattr(he, '__len__') else 0
    molly_count = len(mollies) if hasattr(mollies, '__len__') else 0

    total = smoke_count + flash_count + he_count + molly_count

    return {
        "smokes_thrown": smoke_count,
        "flashes_thrown": flash_count,
        "he_thrown": he_count,
        "molotovs_thrown": molly_count,
        "total_utility": total,
        "utility_per_round": 0.0,  # Set by caller with round count
    }


def calculate_economy_sync(rounds_data: list[dict]) -> float:
    """Percentage of rounds where player's buy aligned with team strategy.
    
    Force buying during eco or saving during force = desync.
    Target: >85% sync rate.
    """
    if not rounds_data:
        return 0.0

    synced = 0
    for r in rounds_data:
        team_avg_spend = r.get("team_avg_spend", 0)
        player_spend = r.get("player_spend", 0)

        # Force buy: spent 3000+ when team avg was under 1500
        force_when_eco = team_avg_spend < 1500 and player_spend > 3000
        # Eco when team is buying: spent <1000 when team avg was >3500
        eco_when_force = team_avg_spend > 3500 and player_spend < 1000

        if not force_when_eco and not eco_when_force:
            synced += 1

    return round(synced / len(rounds_data) * 100, 1)


def calculate_rating_2(
    kills: int, deaths: int, assists: int,
    adr: float, kast: float,
    first_kills: int, first_deaths: int,
    total_rounds: int
) -> float:
    """HLTV 2.0-style rating approximation.
    
    This is a simplified version. The actual HLTV formula is proprietary,
    but this approximation is close enough for coaching purposes.
    
    Average = 1.00. Pro-level cutoffs:
    - >1.20 = star player
    - 1.00–1.20 = solid
    - 0.80–1.00 = below average
    - <0.80 = struggling
    """
    if total_rounds == 0:
        return 0.0

    kpr = kills / total_rounds
    dpr = deaths / total_rounds
    apr = assists / total_rounds
    fk_diff = (first_kills - first_deaths) / total_rounds

    # Weighted components (approximation of HLTV 2.0)
    rating = (
        0.0073 * kast +
        0.3591 * kpr +
        -0.5329 * dpr +
        0.2372 * (adr / 100) +  # Normalize ADR
        0.0032 * apr +
        0.1587 * fk_diff +
        0.2 +  # Base adjustment
        0.0
    )

    return round(max(0.0, rating), 2)


def calculate_clutch_rating(clutch_wins: int, clutch_attempts: int) -> float:
    """Clutch win rate — 1vX situations."""
    if clutch_attempts == 0:
        return 0.0
    return round(clutch_wins / clutch_attempts * 100, 1)


def calculate_trade_rate(traded_deaths: int, total_deaths: int) -> float:
    """Percentage of deaths that were traded by teammates.
    Higher = better team coordination.
    """
    if total_deaths == 0:
        return 0.0
    return round(traded_deaths / total_deaths * 100, 1)


def full_match_report(
    kills: int, deaths: int, assists: int,
    headshot_kills: int,
    total_damage: float, total_rounds: int,
    first_kills: int, first_deaths: int,
    rounds_data: list[dict],
    utility_events: dict,
    player_name: str,
) -> dict[str, Any]:
    """Aggregate all metrics into one comprehensive report."""
    adr = calculate_adr(total_damage, total_rounds)
    kast = calculate_kast(rounds_data, player_name)
    hs_pct = calculate_headshot_pct(headshot_kills, kills)
    fk_ratio = calculate_first_kill_ratio(first_kills, first_deaths)
    util = calculate_utility_efficiency(utility_events)
    eco_sync = calculate_economy_sync(rounds_data)

    util["utility_per_round"] = round(
        util["total_utility"] / max(total_rounds, 1), 1
    )

    rating = calculate_rating_2(
        kills, deaths, assists,
        adr, kast,
        first_kills, first_deaths,
        total_rounds
    )

    return {
        "kills": kills,
        "deaths": deaths,
        "assists": assists,
        "kd_ratio": round(kills / max(deaths, 1), 2),
        "headshot_pct": hs_pct,
        "adr": adr,
        "kast": kast,
        "first_kills": first_kills,
        "first_deaths": first_deaths,
        "fk_ratio": fk_ratio,
        "utility": util,
        "economy_sync": eco_sync,
        "rating_2": rating,
        "total_rounds": total_rounds,
    }
