"""Match API routes — CRUD, demo upload, match detail."""
import hashlib
import math
import os
import json
import logging
from datetime import datetime
from pathlib import Path
from fastapi import APIRouter, UploadFile, File, Depends, HTTPException, Query
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy import select, desc

from ...db.postgres import get_db
from ...db.models import Match, RoundEvent, PlayerMatchStats, Player
from ...config import get_settings

logger = logging.getLogger("neurotact.api.matches")
router = APIRouter(prefix="/api/matches", tags=["Matches"])


def _safe(v, default=0.0):
    """Return default if v is None, NaN, or Infinity."""
    if v is None:
        return default
    try:
        f = float(v)
        return default if (math.isnan(f) or math.isinf(f)) else f
    except (TypeError, ValueError):
        return default


@router.get("")
async def list_matches(
    player_id: str = Query(None, description="Filter by player Steam ID"),
    map_name: str = Query(None, description="Filter by map"),
    limit: int = Query(20, le=100),
    offset: int = Query(0),
    db: AsyncSession = Depends(get_db),
):
    """List matches with optional filters."""
    query = select(Match).order_by(desc(Match.played_at))

    if player_id:
        query = query.where(Match.player_id == player_id)
    if map_name:
        query = query.where(Match.map_name == map_name)

    query = query.limit(limit).offset(offset)
    result = await db.execute(query)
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
        "total": len(matches),
    }


@router.get("/{match_id}")
async def get_match(
    match_id: str,
    db: AsyncSession = Depends(get_db),
):
    """Get detailed match data including events and stats."""
    result = await db.execute(select(Match).where(Match.id == match_id))
    match = result.scalar_one_or_none()
    if not match:
        raise HTTPException(status_code=404, detail="Match not found")

    # Get events
    events_result = await db.execute(
        select(RoundEvent)
        .where(RoundEvent.match_id == match_id)
        .order_by(RoundEvent.tick)
    )
    events = events_result.scalars().all()

    # Get player stats
    stats_result = await db.execute(
        select(PlayerMatchStats).where(PlayerMatchStats.match_id == match_id)
    )
    stats = stats_result.scalars().all()

    return {
        "match": {
            "id": match.id,
            "map_name": match.map_name,
            "score_ct": match.score_ct,
            "score_t": match.score_t,
            "result": match.result,
            "total_rounds": match.total_rounds,
            "duration_secs": match.duration_secs,
            "played_at": match.played_at.isoformat() if match.played_at else None,
            "source": match.source,
        },
        "events": [
            {
                "id": e.id,
                "round_num": e.round_num,
                "tick": e.tick,
                "event_type": e.event_type,
                "player_name": e.player_name,
                "victim_name": e.victim_name,
                "team": e.team,
                "weapon": e.weapon,
                "x": _safe(e.x), "y": _safe(e.y),
                "px": int(_safe(e.px, 0)), "py": int(_safe(e.py, 0)),
                "headshot": e.headshot,
                "metadata": e.metadata_json,
            }
            for e in events
        ],
        "stats": [
            {
                "player_id": s.player_id,
                "kills": s.kills,
                "deaths": s.deaths,
                "assists": s.assists,
                "headshot_pct": s.headshot_pct,
                "adr": s.adr,
                "kast": s.kast,
                "rating_2": s.rating_2,
                "utility_damage": s.utility_damage,
                "first_kills": s.first_kills,
                "first_deaths": s.first_deaths,
                "economy_rating": s.economy_rating,
            }
            for s in stats
        ],
    }


@router.post("/upload")
async def upload_demo(
    file: UploadFile = File(..., description="CS2 .dem file"),
    player_steam_id: str = Query(..., description="Player's Steam ID"),
    db: AsyncSession = Depends(get_db),
):
    """Upload a CS2 demo file for parsing and analysis."""
    if not file.filename or not file.filename.endswith(".dem"):
        raise HTTPException(status_code=400, detail="Only .dem files accepted")

    settings = get_settings()
    upload_dir = Path(settings.demo_upload_dir)
    upload_dir.mkdir(parents=True, exist_ok=True)

    # Save file
    content = await file.read()
    file_hash = hashlib.sha256(content).hexdigest()[:16]
    demo_path = upload_dir / f"{file_hash}_{file.filename}"

    with open(demo_path, "wb") as f:
        f.write(content)

    # Parse demo
    try:
        from ...demo.parser import CS2DemoParser
        parser = CS2DemoParser(str(demo_path))
        data = parser.parse_full()

        # Upsert player — must exist before match (FK constraint)
        from sqlalchemy import select as sa_select
        from ...db.models import Player
        existing_player = await db.execute(
            sa_select(Player).where(Player.id == player_steam_id)
        )
        if existing_player.scalar_one_or_none() is None:
            db.add(Player(
                id=player_steam_id,
                display_name=f"Player {player_steam_id[-6:]}",
            ))
            await db.flush()

        # Create match record
        match = Match(
            id=file_hash,
            player_id=player_steam_id,
            map_name=data["map"],
            source="demo_upload",
            demo_path=str(demo_path),
            played_at=datetime.utcnow(),
            raw_stats=data.get("header", {}),
        )
        db.add(match)

        # Store events and calculate stats
        from ...demo.events import get_all_events
        raw_events = get_all_events(parser)
        
        events = list(raw_events)
        is_all_zero = all(e.get("round_num", 0) == 0 for e in events)
        if is_all_zero:
            events.sort(key=lambda x: x.get("tick", 0))
            current_round = 1
            last_event_tick = events[0].get("tick", 0) if events else 0
            for e in events:
                if e.get("event_type") in ["kill", "plant", "defuse", "explode", "death"]:
                    if e.get("tick", 0) - last_event_tick >= 2000:
                        current_round += 1
                    last_event_tick = e.get("tick", 0)
                e["round_num"] = current_round
                
        total_rounds = max((e.get("round_num", 0) for e in events), default=0)
        match.total_rounds = total_rounds
        
        player_teams = {}
        for e in events:
            if e.get("event_type") == "kill" and e.get("player_name") and e.get("team"):
                player_teams[e.get("player_name")] = e.get("team")
                victim = e.get("victim_name")
                if victim:
                    opp = "TERRORIST" if e.get("team") == "CT" else "CT"
                    player_teams[victim] = opp

        players_set = set()
        for e in events:
            if e.get("player_name"): players_set.add(e.get("player_name"))
            if e.get("event_type") == "kill" and e.get("victim_name"): players_set.add(e.get("victim_name"))
            
        ct_wins, t_wins = 0, 0
        rounds_dict = {}
        for e in events:
            r = e.get("round_num", 0)
            if r not in rounds_dict: rounds_dict[r] = []
            rounds_dict[r].append(e)
            
        for r, revents in rounds_dict.items():
            kills = [e for e in revents if e.get("event_type") == "kill"]
            if kills:
                winner_team = kills[-1].get("team")
                if winner_team == "CT": ct_wins += 1
                elif winner_team == "TERRORIST": t_wins += 1
                
        match.score_ct = ct_wins
        match.score_t = t_wins
        
        uploader_team = player_teams.get(player_steam_id)
        if not uploader_team and len(player_teams) > 0:
            for p, t in player_teams.items():
                if player_steam_id in p:
                    uploader_team = t
                    break
                    
        if uploader_team == "CT" and ct_wins > t_wins: match.result = "win"
        elif uploader_team == "TERRORIST" and t_wins > ct_wins: match.result = "win"
        else: match.result = "loss" if ct_wins != t_wins else "draw"

        for ev in events:
            db.add(RoundEvent(
                match_id=file_hash,
                round_num=ev.get("round_num", 0),
                tick=ev.get("tick", 0),
                event_type=ev.get("event_type", ""),
                player_name=ev.get("player_name", ""),
                victim_name=ev.get("victim_name"),
                team=ev.get("team", ""),
                weapon=ev.get("weapon"),
                x=ev.get("x", 0),
                y=ev.get("y", 0),
                px=ev.get("px", 0),
                py=ev.get("py", 0),
                headshot=ev.get("headshot", False),
                metadata_json=ev.get("metadata_json"),
            ))

        import pandas as pd
        hurt_df = data.get("hurt")
        if hurt_df is None or not hasattr(hurt_df, "iterrows"):
            hurt_df = pd.DataFrame()

        player_damage = {p: 0 for p in players_set}
        utility_damage = {p: 0 for p in players_set}

        if len(hurt_df) > 0:
            for _, r in hurt_df.iterrows():
                attacker = r.get("attacker_name", "")
                dmg = int(r.get("dmg_health", 0))
                weapon = r.get("weapon", "")
                
                if attacker in player_damage:
                    player_damage[attacker] += dmg
                if weapon in ["hegrenade", "inferno", "molotov", "incgrenade"] and attacker in utility_damage:
                    utility_damage[attacker] += dmg

        from ...db.models import PlayerMatchStats
        for p_name in players_set:
            if not p_name: continue
            k = sum(1 for e in events if e.get("event_type") == "kill" and e.get("player_name") == p_name)
            d = sum(1 for e in events if e.get("event_type") == "death" and e.get("player_name") == p_name)
            d_kills = sum(1 for e in events if e.get("event_type") == "kill" and e.get("victim_name") == p_name)
            d = max(d, d_kills)
            
            a = sum(1 for e in events if e.get("event_type") == "kill" and e.get("metadata_json", {}).get("assister_name") == p_name)
            
            hss = sum(1 for e in events if e.get("event_type") == "kill" and e.get("player_name") == p_name and e.get("headshot"))
            hs_pct = (hss / k * 100) if k > 0 else 0
            
            dmg_dealt = player_damage.get(p_name, 0)
            adr = (dmg_dealt / max(1, total_rounds)) if total_rounds > 0 else 0
            util_dmg = utility_damage.get(p_name, 0)
            
            p_result = await db.execute(sa_select(Player).where(Player.id == p_name))
            if p_result.scalar_one_or_none() is None:
                db.add(Player(id=p_name, display_name=p_name))
                
            rating = 1.0 + (k * 0.02) + (a * 0.01) - (d * 0.02) + (adr * 0.001)
            db.add(PlayerMatchStats(
                match_id=file_hash,
                player_id=p_name,
                kills=k,
                deaths=d,
                assists=a,
                headshot_pct=hs_pct,
                adr=adr,
                utility_damage=util_dmg,
                rating_2=max(0.1, rating),
            ))

        await db.flush()

        return {
            "status": "ok",
            "match_id": file_hash,
            "map": data["map"],
            "events_count": len(events),
            "players": parser.get_player_names(),
        }

    except Exception as e:
        import traceback
        logger.error(f"Demo parse error: {e}\n{traceback.format_exc()}")
        raise HTTPException(status_code=500, detail=f"Demo parse failed: {str(e)}")


@router.get("/{match_id}/timeline")
async def get_round_timeline(
    match_id: str,
    db: AsyncSession = Depends(get_db),
):
    """Get round-by-round timeline for a match."""
    result = await db.execute(
        select(RoundEvent)
        .where(RoundEvent.match_id == match_id)
        .order_by(RoundEvent.round_num, RoundEvent.tick)
    )
    events = result.scalars().all()

    # Group by round
    rounds = {}
    for e in events:
        rnd = e.round_num
        if rnd not in rounds:
            rounds[rnd] = {"round": rnd, "events": []}
        rounds[rnd]["events"].append({
            "tick": e.tick,
            "type": e.event_type,
            "player": e.player_name,
            "victim": e.victim_name,
            "weapon": e.weapon,
            "headshot": e.headshot,
        })

    return {"rounds": list(rounds.values())}
