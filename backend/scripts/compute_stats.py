import asyncio
import os
import sys
import pandas as pd

# Add backend to path
sys.path.append(os.path.abspath(os.path.join(os.path.dirname(__file__), '..')))

from backend.db.postgres import get_async_session_factory
from backend.db.models import Match, RoundEvent, PlayerMatchStats, Player
from sqlalchemy import select

async def main():
    factory = get_async_session_factory()
    async with factory() as db:
        # Get all matches
        result = await db.execute(select(Match))
        matches = result.scalars().all()
        
        for match in matches:
            print(f"Processing match {match.id} from demo {match.demo_path}...")
            if not match.demo_path or not os.path.exists(match.demo_path):
                print("  Demo file not found, skipping...")
                continue
                
            try:
                from backend.demo.parser import CS2DemoParser
                try:
                    parser = CS2DemoParser(match.demo_path)
                    data = parser.parse_full()
                except Exception as e:
                    print(f"  Error parsing demo: {e}")
                    continue
                    
                from backend.demo.events import get_all_events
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
                    
                # ADR & Utility Damage from hurt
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
                            
                print(f"  Extracted damage for {len(player_damage)} players")

                # Update match score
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
                        
                match.total_rounds = total_rounds
                match.score_ct = ct_wins
                match.score_t = t_wins
                
                uploader_team = player_teams.get(match.player_id)
                if not uploader_team and len(player_teams) > 0:
                    for p, t in player_teams.items():
                        if match.player_id in p:
                            uploader_team = t
                            break
                            
                if uploader_team == "CT" and ct_wins > t_wins: match.result = "win"
                elif uploader_team == "TERRORIST" and t_wins > ct_wins: match.result = "win"
                else: match.result = "loss" if ct_wins != t_wins else "draw"
                
                # Clear old stats
                await db.execute(PlayerMatchStats.__table__.delete().where(PlayerMatchStats.match_id == match.id))
                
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
                    
                    p_result = await db.execute(select(Player).where(Player.id == p_name))
                    if p_result.scalar_one_or_none() is None:
                        db.add(Player(id=p_name, display_name=p_name))
                        await db.flush()
                    
                    rating = 1.0 + (k * 0.02) + (a * 0.01) - (d * 0.02) + (adr * 0.001)
                    db.add(PlayerMatchStats(
                        match_id=match.id,
                        player_id=p_name,
                        kills=k,
                        deaths=d,
                        assists=a,
                        headshot_pct=hs_pct,
                        adr=adr,
                        utility_damage=util_dmg,
                        rating_2=max(0.1, rating),
                    ))
                
                print(f"  Added thorough stats for {len(players_set)} players")
            except Exception as e:
                import traceback
                print(f"  CRASH processing match {match.id}: {e}")
                traceback.print_exc()

            
        await db.commit()
        print("Done.")

if __name__ == "__main__":
    asyncio.run(main())
