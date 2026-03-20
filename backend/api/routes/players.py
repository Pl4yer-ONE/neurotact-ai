"""Player API routes — profiles, stats, search."""
import logging
from fastapi import APIRouter, Depends, HTTPException, Query
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy import select, func

from ...db.postgres import get_db
from ...db.models import Player, Match, PlayerMatchStats
from ...external import steam, faceit

logger = logging.getLogger("neurotact.api.players")
router = APIRouter(prefix="/api/players", tags=["Players"])


@router.get("/search")
async def search_player(
    q: str = Query(..., description="Steam ID, Steam vanity URL, or FACEIT nick"),
    db: AsyncSession = Depends(get_db),
):
    """Search for a player across Steam and FACEIT."""
    results = {}

    # Try as Steam ID (numeric)
    if q.isdigit() and len(q) >= 10:
        steam_data = await steam.get_player_summary(q)
        if steam_data and "error" not in steam_data:
            results["steam"] = steam_data

        faceit_data = await faceit.get_player_by_steam_id(q)
        if faceit_data and "error" not in faceit_data:
            results["faceit"] = faceit_data
    else:
        # Try as Steam vanity URL
        steam_id = await steam.resolve_vanity_url(q)
        if steam_id:
            steam_data = await steam.get_player_summary(steam_id)
            results["steam"] = steam_data

            faceit_data = await faceit.get_player_by_steam_id(steam_id)
            if faceit_data and "error" not in faceit_data:
                results["faceit"] = faceit_data

    if not results:
        # Try as FACEIT nickname
        faceit_data = await faceit.get_player_by_nickname(q)
        if faceit_data and "error" not in faceit_data:
            results["faceit"] = faceit_data

    return results


@router.get("/{player_id}")
async def get_player(
    player_id: str,
    db: AsyncSession = Depends(get_db),
):
    """Get player profile with aggregated stats."""
    result = await db.execute(select(Player).where(Player.id == player_id))
    player = result.scalar_one_or_none()

    # If not in DB, try to fetch from Steam
    if not player:
        steam_data = await steam.get_player_summary(player_id)
        if steam_data and "error" not in steam_data:
            player = Player(
                id=player_id,
                display_name=steam_data.get("display_name", "Unknown"),
                avatar_url=steam_data.get("avatar_url", ""),
            )
            # Try FACEIT
            faceit_data = await faceit.get_player_by_steam_id(player_id)
            if faceit_data and "error" not in faceit_data:
                player.faceit_id = faceit_data.get("faceit_id", "")
                player.faceit_elo = faceit_data.get("faceit_elo", 0)
                player.faceit_level = faceit_data.get("faceit_level", 0)

            db.add(player)
            await db.flush()

    if not player:
        raise HTTPException(status_code=404, detail="Player not found")

    # Get match count and avg stats
    stats_result = await db.execute(
        select(
            func.count(PlayerMatchStats.id).label("match_count"),
            func.avg(PlayerMatchStats.kills).label("avg_kills"),
            func.avg(PlayerMatchStats.deaths).label("avg_deaths"),
            func.avg(PlayerMatchStats.adr).label("avg_adr"),
            func.avg(PlayerMatchStats.kast).label("avg_kast"),
            func.avg(PlayerMatchStats.rating_2).label("avg_rating"),
            func.avg(PlayerMatchStats.headshot_pct).label("avg_hs"),
        ).where(PlayerMatchStats.player_id == player_id)
    )
    agg = stats_result.one()

    return {
        "player": {
            "id": player.id,
            "display_name": player.display_name,
            "avatar_url": player.avatar_url,
            "faceit_id": player.faceit_id,
            "faceit_elo": player.faceit_elo,
            "faceit_level": player.faceit_level,
        },
        "aggregate_stats": {
            "match_count": agg.match_count or 0,
            "avg_kills": round(agg.avg_kills or 0, 1),
            "avg_deaths": round(agg.avg_deaths or 0, 1),
            "avg_adr": round(agg.avg_adr or 0, 1),
            "avg_kast": round(agg.avg_kast or 0, 1),
            "avg_rating": round(agg.avg_rating or 0, 2),
            "avg_headshot_pct": round(agg.avg_hs or 0, 1),
        },
    }


@router.get("/{player_id}/matches")
async def get_player_matches(
    player_id: str,
    limit: int = Query(20, le=50),
    db: AsyncSession = Depends(get_db),
):
    """Get a player's match history."""
    result = await db.execute(
        select(Match)
        .where(Match.player_id == player_id)
        .order_by(Match.played_at.desc())
        .limit(limit)
    )
    matches = result.scalars().all()

    return {
        "matches": [
            {
                "id": m.id,
                "map_name": m.map_name,
                "score_ct": m.score_ct,
                "score_t": m.score_t,
                "result": m.result,
                "total_rounds": m.total_rounds,
                "played_at": m.played_at.isoformat() if m.played_at else None,
                "source": m.source,
            }
            for m in matches
        ],
    }


@router.post("/{player_id}/sync-faceit")
async def sync_faceit_matches(
    player_id: str,
    db: AsyncSession = Depends(get_db),
):
    """Sync recent FACEIT matches for a player."""
    result = await db.execute(select(Player).where(Player.id == player_id))
    player = result.scalar_one_or_none()

    if not player or not player.faceit_id:
        raise HTTPException(status_code=400, detail="Player has no FACEIT ID linked")

    # Fetch FACEIT matches
    matches = await faceit.get_match_history(player.faceit_id, limit=20)

    synced = 0
    for m in matches:
        match_id = m.get("match_id", "")
        # Check if already stored
        existing = await db.execute(select(Match).where(Match.id == match_id))
        if existing.scalar_one_or_none():
            continue

        # Fetch detailed stats
        stats = await faceit.get_match_stats(match_id)

        match = Match(
            id=match_id,
            player_id=player_id,
            map_name=m.get("game_map_id", "unknown"),
            source="faceit",
            played_at=None,
            raw_stats=stats,
        )
        db.add(match)
        synced += 1

    return {"synced": synced, "total_faceit_matches": len(matches)}
