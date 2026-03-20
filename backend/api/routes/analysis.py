"""Deep Analysis API — runs Sacrilege-inspired analysis pipeline on stored match data.

Endpoints:
  POST /api/analysis/{match_id}/deep     — Run full analysis
  GET  /api/analysis/{match_id}/results  — Get cached results
  GET  /api/analysis/{match_id}/radar-data — Tick positions for radar replayer
"""

import json
import logging
import math

from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy import select, text

from backend.db.postgres import get_db
from backend.db.models import Match, RoundEvent, PlayerMatchStats, MatchAnalysis
from backend.intelligence.death_analyzer import DeathAnalyzer, MISTAKE_LABELS, MISTAKE_COLORS, GRADE_COLORS
from backend.intelligence.peek_iq import PeekIQAnalyzer
from backend.intelligence.trade_discipline import TradeDisciplineAnalyzer
from backend.intelligence.utility_iq import UtilityIQAnalyzer
from backend.intelligence.tilt_detector import TiltDetector
from backend.intelligence.rotation_iq import RotationIQAnalyzer
from backend.intelligence.crosshair_discipline import CrosshairDisciplineAnalyzer
from backend.intelligence.round_simulator import RoundSimulator
from backend.world.map_geometry import get_map, get_available_maps

logger = logging.getLogger("neurotact.api.analysis")
router = APIRouter(prefix="/api/analysis", tags=["Analysis"])


def _safe(v, default=0.0):
    if v is None:
        return default
    try:
        f = float(v)
        return default if (math.isnan(f) or math.isinf(f)) else f
    except (TypeError, ValueError):
        return default


def _to_bool(v) -> bool:
    """Convert DB value to bool — handles 't'/'f' strings, bools, None."""
    if isinstance(v, bool):
        return v
    if isinstance(v, str):
        return v.lower() in ("t", "true", "1", "yes")
    return bool(v) if v is not None else False


# Minimum tick gap between rounds (>3s at 64 tick rate)
ROUND_GAP_TICKS = 3000


def _infer_rounds(events: list) -> list:
    """If all events have round_num=0, infer round boundaries from tick gaps.
    Returns events with corrected round_num."""
    distinct_rounds = set()
    for e in events:
        distinct_rounds.add(e.round_num)
    
    # Only infer if everything is round 0
    if distinct_rounds != {0} or len(events) == 0:
        return events

    # Sort by tick
    sorted_events = sorted(events, key=lambda e: e.tick)
    
    current_round = 0
    last_kill_tick = sorted_events[0].tick
    round_map = {}  # tick -> inferred round
    
    # Find kill/death events to detect round boundaries
    kill_ticks = [e.tick for e in sorted_events if e.event_type in ("kill", "death", "plant", "defuse", "explode")]
    
    if len(kill_ticks) < 2:
        return events
    
    # Detect gaps in kill ticks
    round_starts = [kill_ticks[0]]
    for i in range(1, len(kill_ticks)):
        if kill_ticks[i] - kill_ticks[i-1] > ROUND_GAP_TICKS:
            current_round += 1
            round_starts.append(kill_ticks[i])
    
    # Assign rounds to all events based on which round start they're closest to
    for e in sorted_events:
        assigned = 0
        for r, start_tick in enumerate(round_starts):
            if e.tick >= start_tick:
                assigned = r
        e.round_num = assigned
    
    return sorted_events


def _player_team_map(events) -> dict[str, str]:
    """Build name → team mapping from events. For kill events,
    player_name is attacker with attacker's team; victim_name is the victim."""
    teams = {}
    for e in events:
        if e.event_type == "kill":
            # player_name = attacker, team = attacker's team
            if e.player_name and e.team:
                teams[e.player_name] = e.team
            # victim is on the opposite team
            if e.victim_name and e.team:
                opp = "TERRORIST" if e.team == "CT" else "CT"
                teams[e.victim_name] = opp
        elif e.event_type == "death":
            if e.player_name and e.team:
                teams[e.player_name] = e.team
        else:
            if e.player_name and e.team:
                teams.setdefault(e.player_name, e.team)
    return teams


@router.post("/{match_id}/deep")
async def run_deep_analysis(match_id: str, db: AsyncSession = Depends(get_db)):
    """Run full Sacrilege-style analysis pipeline on a match."""
    # 1. Load match
    result = await db.execute(select(Match).where(Match.id == match_id))
    match = result.scalar_one_or_none()
    if not match:
        raise HTTPException(404, "Match not found")

    # 2. Load events
    ev_result = await db.execute(
        select(RoundEvent)
        .where(RoundEvent.match_id == match_id)
        .order_by(RoundEvent.tick)
    )
    events = ev_result.scalars().all()
    if not events:
        raise HTTPException(404, "No events found for this match")

    # 2b. Infer rounds from tick gaps if round_num is all 0
    events = _infer_rounds(list(events))

    # 3. Build team mapping from all events
    team_map = _player_team_map(events)

    # 4. Build kill list and all events for analysis
    kills = []
    all_events = []
    round_ticks = {}  # round_num -> min_tick
    utility_events = []  # flash/smoke/molly events

    for e in events:
        headshot = _to_bool(e.headshot)
        meta = e.metadata_json or {}
        rn = e.round_num

        ev_dict = {
            "tick": e.tick,
            "round_num": rn,
            "event_type": e.event_type,
            "player_name": e.player_name or "",
            "victim_name": e.victim_name or "",
            "team": e.team or "",
            "weapon": e.weapon or "",
            "headshot": headshot,
            "x": _safe(e.x),
            "y": _safe(e.y),
        }

        if e.event_type == "kill":
            # For kill events: player_name = attacker, victim_name = victim
            attacker_name = e.player_name or ""
            victim_name = e.victim_name or ""
            attacker_team = e.team or ""
            victim_team = "TERRORIST" if attacker_team == "CT" else "CT"

            ev_dict["attacker"] = attacker_name
            ev_dict["attacker_name"] = attacker_name
            ev_dict["victim"] = victim_name
            ev_dict["victim_team"] = victim_team
            ev_dict["victim_pos"] = None
            kills.append(ev_dict)

        elif e.event_type == "death":
            # For death events: player_name = victim
            victim_name = e.player_name or ""
            victim_team = e.team or team_map.get(victim_name, "")
            attacker_name = meta.get("killer", "")

            ev_dict["victim"] = victim_name
            ev_dict["victim_name"] = victim_name
            ev_dict["attacker"] = attacker_name
            ev_dict["attacker_name"] = attacker_name
            ev_dict["victim_team"] = victim_team
            kills.append(ev_dict)

        elif e.event_type == "flash":
            utility_events.append({
                "event_type": "flash",
                "tick": e.tick,
                "round_num": rn,
                "player_name": e.player_name or "",
                "x": _safe(e.x),
                "y": _safe(e.y),
                "enemies_blinded": meta.get("enemies_blinded", 0),
                "teammates_blinded": meta.get("teammates_blinded", 0),
                "self_flash": meta.get("self_flash", False),
                "avg_blind_duration": meta.get("avg_blind_duration", 0),
            })

        all_events.append(ev_dict)

        # Track round boundaries
        if rn not in round_ticks or e.tick < round_ticks[rn]:
            round_ticks[rn] = e.tick

    # 5. Build round boundaries
    round_boundaries = [
        {"round_number": rn, "start_tick": tick}
        for rn, tick in sorted(round_ticks.items())
    ]

    # 6. Run Death Analyzer — only analyze kill events (not death events to avoid double counting)
    death_analyzer = DeathAnalyzer()
    kill_only = [k for k in kills if k["event_type"] == "kill"]

    for kill in kill_only:
        tick = kill["tick"]
        rn = kill["round_num"]

        # Build player list at this tick
        players_at_tick = _build_player_context(all_events, tick, rn, team_map)

        # Extract utility near this kill
        flash_events = [
            {"start": f["tick"], "x": f["x"], "y": f["y"]}
            for f in utility_events
            if f["event_type"] == "flash"
            and f["round_num"] == rn
            and abs(f["tick"] - tick) < 192
        ]

        death_analyzer.analyze_death(
            kill_event=kill,
            players=players_at_tick,
            smokes=[], mollies=[], flashes=flash_events,
            recent_kills=[k for k in kill_only if k["round_num"] == rn and abs(k["tick"] - tick) < 192],
            tick=tick, round_num=rn,
        )

        # Track kills for ranking
        attacker = kill.get("attacker", "")
        if attacker:
            death_analyzer.update_kill(attacker, kill.get("team", ""))

    death_summary = death_analyzer.get_summary()

    # 7. Run Peek IQ
    peek_analyzer = PeekIQAnalyzer()
    player_names = set()
    for k in kill_only:
        player_names.add(k.get("attacker_name", ""))
        player_names.add(k.get("victim_name", ""))
    player_names.discard("")

    peek_results = {}
    for pname in player_names:
        r = peek_analyzer.analyze_engagements(kill_only, pname)
        peek_results[pname] = r.to_dict()

    # 8. Run Trade Discipline (per player)
    trade_analyzer = TradeDisciplineAnalyzer()
    trade_results = {}
    for pname in player_names:
        pteam = team_map.get(pname, "")
        if pteam:
            r = trade_analyzer.analyze(kill_only, pname, pteam)
            trade_results[pname] = r.to_dict()

    # 9. Run Utility IQ (per player) — pass kill_events for proximity inference
    util_analyzer = UtilityIQAnalyzer()
    util_results = {}
    for pname in player_names:
        r = util_analyzer.analyze(utility_events, pname, kill_events=kill_only)
        util_results[pname] = r.to_dict()

    # 10. Run Tilt Detector (per player)
    tilt_detector = TiltDetector()
    tilt_results = {}
    for pname in player_names:
        pteam = team_map.get(pname, "")
        r = tilt_detector.analyze(kill_only, round_boundaries, pname, pteam)
        tilt_results[pname] = r.to_dict()

    # 11. Run Rotation IQ (per player)
    rotation_analyzer = RotationIQAnalyzer()
    rotation_results = {}
    for pname in player_names:
        pteam = team_map.get(pname, "")
        if pteam:
            r = rotation_analyzer.analyze(kill_only, round_boundaries, pname, pteam)
            rotation_results[pname] = r.to_dict()

    # 12. Run Crosshair Discipline (per player)
    crosshair_analyzer = CrosshairDisciplineAnalyzer()
    crosshair_results = {}
    for pname in player_names:
        r = crosshair_analyzer.analyze(kill_only, pname)
        crosshair_results[pname] = r.to_dict()

    # 13. Run Round Simulator (per player)
    round_sim = RoundSimulator()
    economy_results = {}
    for pname in player_names:
        pteam = team_map.get(pname, "")
        if pteam:
            r = round_sim.analyze(kill_only, round_boundaries, pname, pteam)
            economy_results[pname] = r.to_dict()

    # 14. Map geometry info
    map_geo = get_map(match.map_name)
    map_info = map_geo.to_dict() if map_geo else {"name": match.map_name, "display_name": match.map_name}

    # 15. Build timeline data (adapted from Sacrilege timeline.py)
    timeline_rounds = []
    for rb in round_boundaries:
        rn = rb["round_number"]
        round_kills = [k for k in kill_only if k["round_num"] == rn]
        ct_kills = sum(1 for k in round_kills if k.get("team") == "CT")
        t_kills = sum(1 for k in round_kills if k.get("team") == "TERRORIST")
        events_in_round = []
        for k in round_kills:
            impact = 50.0
            if round_kills and round_kills[0]["tick"] == k["tick"]:
                impact += 20  # first blood
            if k.get("headshot"):
                impact += 10
            events_in_round.append({
                "tick": k["tick"],
                "time": round((k["tick"] - rb["start_tick"]) / 64.0, 1),
                "type": "kill",
                "actor": k.get("attacker_name", ""),
                "actor_team": k.get("team", ""),
                "target": k.get("victim_name", ""),
                "target_team": k.get("victim_team", ""),
                "weapon": k.get("weapon", ""),
                "headshot": bool(k.get("headshot")),
                "impact": min(100, impact),
            })
        timeline_rounds.append({
            "number": rn,
            "ct_kills": ct_kills,
            "t_kills": t_kills,
            "events": events_in_round,
        })

    timeline_data = {
        "map": match.map_name,
        "score": {"ct": match.score_ct, "t": match.score_t},
        "total_kills": len(kill_only),
        "rounds": timeline_rounds,
    }

    # 16. Build team synergy data (adapted from Sacrilege team_synergy.py)
    TRADE_WINDOW = 192  # 3s at 64 tick
    synergy_data = {}
    for team_name in ["CT", "TERRORIST"]:
        team_players = [p for p in player_names if team_map.get(p) == team_name]
        connections = []
        for i, p1 in enumerate(team_players):
            for p2 in team_players[i+1:]:
                trades_given = 0
                trades_received = 0
                combo_rounds = 0
                for rb in round_boundaries:
                    rn = rb["round_number"]
                    rk = [k for k in kill_only if k["round_num"] == rn]
                    p1_death = next((k["tick"] for k in rk if k.get("victim_name") == p1), None)
                    p2_death = next((k["tick"] for k in rk if k.get("victim_name") == p2), None)
                    p1_kills = [k["tick"] for k in rk if k.get("attacker_name") == p1]
                    p2_kills = [k["tick"] for k in rk if k.get("attacker_name") == p2]
                    if p1_death and any(0 < kt - p1_death < TRADE_WINDOW for kt in p2_kills):
                        trades_given += 1
                    if p2_death and any(0 < kt - p2_death < TRADE_WINDOW for kt in p1_kills):
                        trades_received += 1
                    if p1_kills and p2_kills:
                        if any(abs(t1 - t2) < TRADE_WINDOW for t1 in p1_kills for t2 in p2_kills):
                            combo_rounds += 1
                syn_score = min(100, max(0, (trades_given + trades_received) * 10 + combo_rounds * 5))
                connections.append({
                    "player1": p1, "player2": p2,
                    "trades_given": trades_given, "trades_received": trades_received,
                    "combo_rounds": combo_rounds,
                    "synergy_score": syn_score,
                })
        avg_syn = sum(c["synergy_score"] for c in connections) / max(1, len(connections))
        best = max(connections, key=lambda c: c["synergy_score"]) if connections else None
        worst = min(connections, key=lambda c: c["synergy_score"]) if connections else None
        synergy_data[team_name] = {
            "players": team_players,
            "avg_synergy": round(avg_syn, 1),
            "best_pair": [best["player1"], best["player2"]] if best else [],
            "worst_pair": [worst["player1"], worst["player2"]] if worst else [],
            "connections": connections,
        }

    # 17. Combine results
    analysis_data = {
        "match_id": match_id,
        "map": map_info,
        "death_analysis": death_summary,
        "peek_iq": peek_results,
        "trade_discipline": trade_results,
        "utility_iq": util_results,
        "tilt_detection": tilt_results,
        "rotation_iq": rotation_results,
        "crosshair_discipline": crosshair_results,
        "round_simulator": economy_results,
        "timeline": timeline_data,
        "team_synergy": synergy_data,
        "grade_colors": GRADE_COLORS,
        "mistake_labels": {k.value: v for k, v in MISTAKE_LABELS.items()},
        "mistake_colors": {k.value: v for k, v in MISTAKE_COLORS.items()},
        "total_events": len(all_events),
        "total_kills": len(kill_only),
        "total_rounds": len(round_boundaries),
        "players": sorted(list(player_names)),
    }

    # 13. Cache results in DB
    existing = await db.execute(
        select(MatchAnalysis).where(MatchAnalysis.match_id == match_id)
    )
    existing_row = existing.scalar_one_or_none()
    if existing_row:
        existing_row.analysis_json = analysis_data
    else:
        db.add(MatchAnalysis(match_id=match_id, analysis_json=analysis_data))
    await db.commit()

    return analysis_data


@router.get("/{match_id}/results")
async def get_analysis_results(match_id: str, db: AsyncSession = Depends(get_db)):
    """Get cached analysis results."""
    result = await db.execute(
        select(MatchAnalysis).where(MatchAnalysis.match_id == match_id)
    )
    row = result.scalar_one_or_none()
    if not row:
        raise HTTPException(404, "No analysis found. Run POST /api/analysis/{match_id}/deep first.")
    return row.analysis_json


@router.get("/{match_id}/radar-data")
async def get_radar_data(match_id: str, db: AsyncSession = Depends(get_db)):
    """Get event data formatted for radar replayer."""
    # Load match
    result = await db.execute(select(Match).where(Match.id == match_id))
    match = result.scalar_one_or_none()
    if not match:
        raise HTTPException(404, "Match not found")

    # Load events
    ev_result = await db.execute(
        select(RoundEvent)
        .where(RoundEvent.match_id == match_id)
        .order_by(RoundEvent.tick)
    )
    events = ev_result.scalars().all()

    # Infer rounds from tick gaps if round_num is all 0
    events = _infer_rounds(list(events))

    # Map geometry
    map_geo = get_map(match.map_name)

    # Group events by round
    rounds: dict[int, list[dict]] = {}
    for e in events:
        rn = e.round_num
        if rn not in rounds:
            rounds[rn] = []

        headshot = _to_bool(e.headshot)
        ev = {
            "tick": e.tick,
            "type": e.event_type,
            "player": e.player_name or "",
            "victim": e.victim_name or "",
            "team": e.team or "",
            "weapon": e.weapon or "",
            "headshot": headshot,
            "x": _safe(e.x), "y": _safe(e.y),
            "metadata": e.metadata_json or {},
        }

        # Convert to radar coordinates
        if map_geo and e.x and e.y:
            rx, ry = map_geo.world_to_radar(_safe(e.x), _safe(e.y))
            ev["radar_x"] = round(rx, 1)
            ev["radar_y"] = round(ry, 1)

        rounds[rn].append(ev)

    # Compute total rounds from event data
    total_rounds = max(rounds.keys()) + 1 if rounds else 0

    return {
        "match_id": match_id,
        "map_name": match.map_name,
        "map_geometry": map_geo.to_dict() if map_geo else None,
        "total_rounds": total_rounds or match.total_rounds,
        "score_ct": match.score_ct,
        "score_t": match.score_t,
        "rounds": {str(k): v for k, v in sorted(rounds.items())},
    }


@router.get("/{match_id}/timeline")
async def get_timeline(match_id: str, db: AsyncSession = Depends(get_db)):
    """Get timeline data for a match (kill feed, round events)."""
    result = await db.execute(
        select(MatchAnalysis).where(MatchAnalysis.match_id == match_id)
    )
    row = result.scalar_one_or_none()
    if not row or not row.analysis_json:
        raise HTTPException(404, "No analysis found. Run deep analysis first.")
    data = row.analysis_json
    return {
        "match_id": match_id,
        "timeline": data.get("timeline", {}),
        "map": data.get("map", {}),
    }


@router.get("/{match_id}/team-synergy")
async def get_team_synergy(match_id: str, db: AsyncSession = Depends(get_db)):
    """Get team synergy web data (trades, combos, connections)."""
    result = await db.execute(
        select(MatchAnalysis).where(MatchAnalysis.match_id == match_id)
    )
    row = result.scalar_one_or_none()
    if not row or not row.analysis_json:
        raise HTTPException(404, "No analysis found. Run deep analysis first.")
    data = row.analysis_json
    return {
        "match_id": match_id,
        "team_synergy": data.get("team_synergy", {}),
        "map": data.get("map", {}),
    }


@router.get("/maps")
async def list_maps():
    """List available maps with geometry data."""
    maps = get_available_maps()
    result = []
    for name in maps:
        geo = get_map(name)
        if geo:
            result.append(geo.to_dict())
    return {"maps": result}


def _build_player_context(all_events: list[dict], tick: int, round_num: int, team_map: dict) -> list[dict]:
    """Build approximate player context at a given tick from event data."""
    # Get all events in this round up to this tick
    round_events = [
        e for e in all_events
        if e["round_num"] == round_num and e["tick"] <= tick
    ]

    # Track which players are alive
    dead_players = set()
    player_info: dict[str, dict] = {}

    for e in round_events:
        pname = e.get("player_name", "")
        if pname:
            team = e.get("team", "") or team_map.get(pname, "")
            if pname not in player_info:
                player_info[pname] = {
                    "name": pname,
                    "team": team,
                    "x": _safe(e.get("x", 0)),
                    "y": _safe(e.get("y", 0)),
                    "alive": True,
                }
            else:
                # Update position if this event has position data
                x = _safe(e.get("x", 0))
                y = _safe(e.get("y", 0))
                if x != 0 or y != 0:
                    player_info[pname]["x"] = x
                    player_info[pname]["y"] = y
                # Update team if we have better info
                if team and not player_info[pname].get("team"):
                    player_info[pname]["team"] = team

        # Also track victim names from kill events
        vname = e.get("victim_name", "")
        if vname and e.get("event_type") == "kill":
            vteam = e.get("victim_team", "") or team_map.get(vname, "")
            if vname not in player_info:
                player_info[vname] = {
                    "name": vname,
                    "team": vteam,
                    "x": 0, "y": 0,
                    "alive": True,
                }

        # Track deaths
        if e.get("event_type") == "kill":
            victim = e.get("victim_name", "") or e.get("victim", "")
            if victim:
                dead_players.add(victim)
        elif e.get("event_type") == "death":
            victim = e.get("player_name", "")
            if victim:
                dead_players.add(victim)

    # Mark dead players
    for pname in dead_players:
        if pname in player_info:
            player_info[pname]["alive"] = False

    return list(player_info.values())
