"""Event extraction helpers for demo data.

Higher-level functions that process raw demo DataFrames
into structured event data for database storage and analytics.
"""
import logging
import math
from typing import Optional

logger = logging.getLogger("neurotact.demo.events")

try:
    import pandas as pd
    PANDAS_AVAILABLE = True
except ImportError:
    PANDAS_AVAILABLE = False


def safe_float(val, default=0.0):
    """Convert a value to float, replacing NaN/Infinity with default."""
    try:
        f = float(val) if val is not None else default
        if math.isnan(f) or math.isinf(f):
            return default
        return f
    except (TypeError, ValueError):
        return default


def safe_int(val, default=0):
    """Convert a value to int, handling NaN/None gracefully."""
    try:
        f = float(val) if val is not None else default
        if math.isnan(f) or math.isinf(f):
            return default
        return int(f)
    except (TypeError, ValueError):
        return default


def extract_kill_events(kills_df: "pd.DataFrame", round_num: int = 0) -> list[dict]:
    """Convert kills DataFrame into list of RoundEvent-compatible dicts."""
    events = []
    if kills_df is None or len(kills_df) == 0:
        return events

    for _, row in kills_df.iterrows():
        event = {
            "round_num": row.get("round", round_num),
            "tick": row.get("tick", 0),
            "event_type": "kill",
            # demoparser2 prefixes: attacker_name, user_name (victim)
            "player_name": row.get("attacker_name", ""),
            "victim_name": row.get("user_name", ""),
            "team": row.get("attacker_team_name", ""),
            "weapon": row.get("weapon", ""),
            # attacker position — sanitize NaN/Inf
            "x": safe_float(row.get("attacker_x", 0.0)),
            "y": safe_float(row.get("attacker_y", 0.0)),
            "z": safe_float(row.get("attacker_z", 0.0)),
            "px": safe_int(row.get("px", 0)),
            "py": safe_int(row.get("py", 0)),
            "headshot": bool(row.get("headshot", False)),
            "metadata_json": {
                "assister_name": row.get("assister_name", ""),
                "noscope": bool(row.get("noscope", False)),
                "thrusmoke": bool(row.get("thrusmoke", False)),
                "attackerblind": bool(row.get("attackerblind", False)),
                "assistedflash": bool(row.get("assistedflash", False)),
            }
        }
        events.append(event)

    return events


def extract_death_events(kills_df: "pd.DataFrame") -> list[dict]:
    """Extract death events (victim perspective) from kills DataFrame."""
    events = []
    if kills_df is None or len(kills_df) == 0:
        return events

    for _, row in kills_df.iterrows():
        event = {
            "round_num": row.get("round", 0),
            "tick": row.get("tick", 0),
            "event_type": "death",
            # victim perspective — user_name, user_x, user_y
            "player_name": row.get("user_name", ""),
            "victim_name": row.get("user_name", ""),
            "team": row.get("user_team_name", ""),
            "weapon": row.get("weapon", ""),
            "x": safe_float(row.get("user_x", 0.0)),
            "y": safe_float(row.get("user_y", 0.0)),
            "px": safe_int(row.get("px", 0)),
            "py": safe_int(row.get("py", 0)),
            "headshot": bool(row.get("headshot", False)),
            "metadata_json": {
                "killer": row.get("attacker_name", ""),
            }
        }
        events.append(event)

    return events


def extract_utility_events(utility_dict: dict) -> list[dict]:
    """Convert utility events dict into flat list of RoundEvent dicts."""
    events = []

    event_type_map = {
        "hegrenade_detonate": "he",
        "smokegrenade_detonate": "smoke",
        "inferno_startburn": "molotov",
        "flashbang_detonate": "flash",
    }

    for raw_event, df in utility_dict.items():
        if df is None or len(df) == 0:
            continue

        event_type = event_type_map.get(raw_event, raw_event)

        for _, row in df.iterrows():
            meta = {}

            # Preserve flash-specific metadata for UtilityIQ analyzer
            if event_type == "flash":
                meta["enemies_blinded"] = safe_int(row.get("enemies_blinded", 0))
                meta["teammates_blinded"] = safe_int(row.get("teammates_blinded", 0))
                meta["self_flash"] = bool(row.get("self_flash", False))
                meta["avg_blind_duration"] = safe_float(row.get("avg_blind_duration", 0.0))
                meta["entityid"] = safe_int(row.get("entityid", 0))

            event = {
                "round_num": row.get("round", 0),
                "tick": row.get("tick", 0),
                "event_type": event_type,
                "player_name": row.get("user_name", ""),
                "team": row.get("user_team_name", ""),
                "x": safe_float(row.get("user_x", 0.0)),
                "y": safe_float(row.get("user_y", 0.0)),
                "px": safe_int(row.get("px", 0)),
                "py": safe_int(row.get("py", 0)),
                "metadata_json": meta,
            }
            events.append(event)

    return events


def extract_bomb_events(bomb_dict: dict) -> list[dict]:
    """Extract bomb plant/defuse/explode events."""
    events = []

    event_type_map = {
        "bomb_planted": "plant",
        "bomb_defused": "defuse",
        "bomb_exploded": "explode",
    }

    for raw_event, df in bomb_dict.items():
        if df is None or len(df) == 0:
            continue

        event_type = event_type_map.get(raw_event, raw_event)

        for _, row in df.iterrows():
            event = {
                "round_num": row.get("round", 0),
                "tick": row.get("tick", 0),
                "event_type": event_type,
                "player_name": row.get("user_name", ""),
                "x": safe_float(row.get("user_x", 0.0)),
                "y": safe_float(row.get("user_y", 0.0)),
                "px": safe_int(row.get("px", 0)),
                "py": safe_int(row.get("py", 0)),
                "metadata_json": {}
            }
            events.append(event)

    return events


def compute_round_data(kills_df, hurt_df, total_rounds: int) -> list[dict]:
    """Build per-round summary data for KAST and economy calculations."""
    rounds = []
    for rnd in range(1, total_rounds + 1):
        round_kills = kills_df[kills_df.get("round", pd.Series()) == rnd] if kills_df is not None and len(kills_df) > 0 else []
        round_hurt = hurt_df[hurt_df.get("round", pd.Series()) == rnd] if hurt_df is not None and len(hurt_df) > 0 else []

        round_data = {
            "round_num": rnd,
            "kills": [],
            "players": [],
        }

        if len(round_kills) > 0:
            for _, k in round_kills.iterrows() if hasattr(round_kills, 'iterrows') else []:
                round_data["kills"].append({
                    "killer": k.get("attacker_name", ""),
                    "victim": k.get("name", ""),
                    "assister": k.get("assister_name", ""),
                    "weapon": k.get("weapon", ""),
                })

        rounds.append(round_data)

    return rounds


def get_all_events(parser) -> list[dict]:
    """Parse a demo and return all events as a flat list."""
    data = parser.parse_full()

    all_events = []
    all_events.extend(extract_kill_events(data["kills"]))
    all_events.extend(extract_death_events(data["kills"]))
    all_events.extend(extract_utility_events(data["utility"]))
    all_events.extend(extract_bomb_events(data["bombs"]))

    # Sort by tick
    all_events.sort(key=lambda e: e.get("tick", 0))

    return all_events
