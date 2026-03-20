"""CS2 demo parser wrapper using demoparser2.

demoparser2 is a Rust-backed Python library that parses CS2 .dem files
~10x faster than pure Python alternatives.
"""
import logging
from pathlib import Path
from typing import Optional

logger = logging.getLogger("neurotact.demo")

try:
    from demoparser2 import DemoParser as _DemoParser
    DEMOPARSER_AVAILABLE = True
except ImportError:
    DEMOPARSER_AVAILABLE = False
    logger.warning("demoparser2 not installed — demo parsing disabled. pip install demoparser2")

try:
    import pandas as pd
    PANDAS_AVAILABLE = True
except ImportError:
    PANDAS_AVAILABLE = False

from .maps import world_to_pixel, get_map_meta

# Fields to extract per tick
POSITION_FIELDS = [
    "X", "Y", "Z", "pitch", "yaw",
    "is_alive", "health", "armor",
    "team_name", "name"
]

# Events to parse from demos
EVENTS_TO_PARSE = [
    "player_death",
    "bomb_planted", "bomb_defused", "bomb_exploded",
    "hegrenade_detonate", "smokegrenade_detonate",
    "inferno_startburn", "flashbang_detonate",
    "player_hurt", "round_start", "round_end",
    "weapon_fire",
]


class CS2DemoParser:
    """Wraps demoparser2 with CS2-specific extraction methods."""

    def __init__(self, demo_path: str):
        if not DEMOPARSER_AVAILABLE:
            raise RuntimeError("demoparser2 not installed. Run: pip install demoparser2")
        if not PANDAS_AVAILABLE:
            raise RuntimeError("pandas not installed. Run: pip install pandas")

        self.demo_path = Path(demo_path)
        if not self.demo_path.exists():
            raise FileNotFoundError(f"Demo file not found: {demo_path}")

        self.parser = _DemoParser(str(self.demo_path))
        self._header: Optional[dict] = None
        self._map_name: Optional[str] = None

    @property
    def header(self) -> dict:
        if self._header is None:
            self._header = self.parser.parse_header()
        return self._header

    @property
    def map_name(self) -> str:
        if self._map_name is None:
            self._map_name = self.header.get("map_name", "unknown")
        return self._map_name

    def get_positions(self) -> "pd.DataFrame":
        """Get every tick's player positions with pixel coordinates."""
        df = self.parser.parse_ticks(["X", "Y", "Z", "pitch", "yaw", "is_alive", "health", "armor", "team_name", "name"])

        # Normalize column names to lowercase to handle demoparser2 version differences
        df.columns = [c.lower() if c in ("X", "Y", "Z") else c for c in df.columns]

        # Add pixel coordinates
        pixels = df.apply(
            lambda r: world_to_pixel(r["x"], r["y"], self.map_name),
            axis=1, result_type="expand"
        )
        df["px"] = pixels[0]
        df["py"] = pixels[1]

        return df

    def get_kills(self) -> "pd.DataFrame":
        """Extract all kill events with attacker/victim positions."""
        kills = self.parser.parse_event(
            "player_death",
            player=["X", "Y", "Z", "team_name", "name"],
            other=[
                "attacker_name", "attacker_team_name", "assister_name",
                "weapon", "headshot", "noscope",
                "thrusmoke", "attackerblind", "assistedflash"
            ]
        )

        # demoparser2 prefixes player fields: user_X, attacker_X etc.
        # Lowercase ALL column names for consistency
        kills.columns = [c.lower() for c in kills.columns]

        if len(kills) > 0 and "user_x" in kills.columns:
            pixels = kills.apply(
                lambda r: world_to_pixel(r["user_x"], r["user_y"], self.map_name),
                axis=1, result_type="expand"
            )
            kills["px"] = pixels[0]
            kills["py"] = pixels[1]
        else:
            kills["px"] = 0
            kills["py"] = 0

        return kills

    def get_round_boundaries(self) -> "pd.DataFrame":
        """Get round start/end events for timeline construction."""
        starts = self.parser.parse_event("round_start")
        ends = self.parser.parse_event("round_end")
        return starts, ends

    def get_utility_events(self) -> dict:
        """Extract all utility (grenade) events."""
        result = {}
        utility_events = [
            "hegrenade_detonate",
            "smokegrenade_detonate",
            "inferno_startburn",
            "flashbang_detonate"
        ]

        for event_name in utility_events:
            try:
                df = self.parser.parse_event(
                    event_name,
                    player=["X", "Y", "name", "team_name"]
                )
                df.columns = [c.lower() for c in df.columns]
                if len(df) > 0 and "user_x" in df.columns:
                    pixels = df.apply(
                        lambda r: world_to_pixel(r["user_x"], r["user_y"], self.map_name),
                        axis=1, result_type="expand"
                    )
                    df["px"] = pixels[0]
                    df["py"] = pixels[1]
                else:
                    df["px"] = 0
                    df["py"] = 0
                result[event_name] = df
            except Exception as e:
                logger.debug(f"Could not parse {event_name}: {e}")
                result[event_name] = pd.DataFrame()

        return result

    def get_bomb_events(self) -> dict:
        """Extract bomb plant/defuse/explode events."""
        result = {}
        for event_name in ["bomb_planted", "bomb_defused", "bomb_exploded"]:
            try:
                df = self.parser.parse_event(event_name, player=["X", "Y", "name"])
                df.columns = [c.lower() for c in df.columns]
                result[event_name] = df
            except Exception:
                result[event_name] = pd.DataFrame()
        return result

    def get_player_hurt(self) -> "pd.DataFrame":
        """Extract damage events for ADR calculation."""
        try:
            df = self.parser.parse_event(
                "player_hurt",
                player=["X", "Y", "name", "team_name"],
                other=["attacker_name", "weapon", "dmg_health", "dmg_armor", "hitgroup"]
            )
            df.columns = [c.lower() for c in df.columns]
            return df
        except Exception as e:
            logger.warning(f"Could not parse player_hurt: {e}")
            return pd.DataFrame()

    def get_weapon_fires(self) -> "pd.DataFrame":
        """Extract weapon fire events for accuracy tracking."""
        try:
            df = self.parser.parse_event(
                "weapon_fire",
                player=["X", "Y", "name", "team_name"],
                other=["weapon"]
            )
            df.columns = [c.lower() for c in df.columns]
            return df
        except Exception:
            return pd.DataFrame()

    def parse_full(self) -> dict:
        """Parse everything — returns all data in a single dict."""
        logger.info(f"Full parse of {self.demo_path.name} (map: {self.map_name})")

        return {
            "map": self.map_name,
            "header": self.header,
            "kills": self.get_kills(),
            "utility": self.get_utility_events(),
            "bombs": self.get_bomb_events(),
            "hurt": self.get_player_hurt(),
        }

    def get_player_names(self) -> list[str]:
        """Get unique player names from the demo."""
        kills = self.get_kills()
        names = set()
        if "name" in kills.columns:
            names.update(kills["name"].unique())
        if "attacker_name" in kills.columns:
            names.update(kills["attacker_name"].unique())
        return sorted([n for n in names if n])
