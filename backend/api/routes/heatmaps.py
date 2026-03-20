"""Heatmap API routes — generate heatmaps from match events."""
import logging
from fastapi import APIRouter, Depends, HTTPException, Query
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy import select

from ...db.postgres import get_db
from ...db.models import Match, RoundEvent
from ...analytics.heatmap import generate_heatmap

logger = logging.getLogger("neurotact.api.heatmaps")
router = APIRouter(prefix="/api/heatmaps", tags=["Heatmaps"])


@router.get("/{match_id}")
async def get_match_heatmap(
    match_id: str,
    team: str = Query("all", description="ct / t / all"),
    event_type: str = Query("death", description="death / kill / smoke / flash / molotov / he"),
    player_name: str = Query(None, description="Filter by player name"),
    round_min: int = Query(None, description="Min round number"),
    round_max: int = Query(None, description="Max round number"),
    db: AsyncSession = Depends(get_db),
):
    """Generate a heatmap for a match with filters."""
    # Get match info
    match_result = await db.execute(select(Match).where(Match.id == match_id))
    match = match_result.scalar_one_or_none()
    if not match:
        raise HTTPException(status_code=404, detail="Match not found")

    # Build event query
    query = select(RoundEvent).where(
        RoundEvent.match_id == match_id,
        RoundEvent.event_type == event_type,
    )

    if team != "all":
        query = query.where(RoundEvent.team == team.upper())
    if player_name:
        query = query.where(RoundEvent.player_name == player_name)
    if round_min is not None:
        query = query.where(RoundEvent.round_num >= round_min)
    if round_max is not None:
        query = query.where(RoundEvent.round_num <= round_max)

    result = await db.execute(query)
    events = result.scalars().all()

    if not events:
        return {
            "heatmap": "",
            "count": 0,
            "filters": {"team": team, "event_type": event_type},
        }

    # Generate heatmap
    positions = [(e.px, e.py) for e in events]
    heatmap_b64 = generate_heatmap(
        positions,
        match.map_name,
        event_type=event_type,
    )

    return {
        "heatmap": heatmap_b64,
        "count": len(positions),
        "map_name": match.map_name,
        "filters": {
            "team": team,
            "event_type": event_type,
            "player_name": player_name,
            "round_range": [round_min, round_max],
        },
    }


@router.get("/{match_id}/distribution")
async def get_death_distribution(
    match_id: str,
    db: AsyncSession = Depends(get_db),
):
    """Get death distribution data per zone/area for a match."""
    match_result = await db.execute(select(Match).where(Match.id == match_id))
    match = match_result.scalar_one_or_none()
    if not match:
        raise HTTPException(status_code=404, detail="Match not found")

    # Get all deaths
    result = await db.execute(
        select(RoundEvent).where(
            RoundEvent.match_id == match_id,
            RoundEvent.event_type == "death",
        )
    )
    deaths = result.scalars().all()

    # Analyze positioning
    from ...analytics.positioning import generate_positioning_report
    death_dicts = [
        {"px": d.px, "py": d.py, "tick": d.tick, "round_num": d.round_num}
        for d in deaths
    ]
    report = generate_positioning_report(
        death_dicts,
        match.map_name,
        match.total_rounds or 24,
    )

    return {
        "map_name": match.map_name,
        "total_deaths": len(deaths),
        "report": report,
    }


@router.get("/maps/supported")
async def get_supported_maps():
    """List all CS2 maps with minimap support."""
    from ...demo.maps import MAP_METADATA
    return {
        "maps": [
            {"name": k, "display_name": v["display_name"]}
            for k, v in MAP_METADATA.items()
        ]
    }
