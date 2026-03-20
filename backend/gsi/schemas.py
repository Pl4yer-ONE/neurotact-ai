"""Pydantic models for CS2 Game State Integration JSON payloads.

CS2's GSI JSON is nested and inconsistent — some fields only appear
in certain game phases. Every field is Optional with safe defaults.
"""
from pydantic import BaseModel
from typing import Optional


class PlayerState(BaseModel):
    health: int = 0
    armor: int = 0
    helmet: bool = False
    flashed: int = 0          # 0–255 intensity
    smoked: int = 0           # 0–255
    burning: int = 0          # 0–255
    money: int = 0
    round_kills: int = 0
    round_killhs: int = 0     # headshot kills this round
    round_totaldmg: int = 0
    equip_value: int = 0


class MatchStats(BaseModel):
    kills: int = 0
    assists: int = 0
    deaths: int = 0
    mvps: int = 0
    score: int = 0


class WeaponInfo(BaseModel):
    name: str = ""
    paintkit: Optional[str] = None
    type: Optional[str] = None       # Rifle / Pistol / Knife / Grenade / C4 etc
    ammo_clip: Optional[int] = None
    ammo_clip_max: Optional[int] = None
    ammo_reserve: Optional[int] = None
    state: Optional[str] = None      # active / holstered


class PlayerPosition(BaseModel):
    """Player world-space position and facing."""
    x: float = 0.0
    y: float = 0.0
    z: float = 0.0


class PlayerFacing(BaseModel):
    yaw: float = 0.0
    pitch: float = 0.0


class TeamInfo(BaseModel):
    score: int = 0
    consecutive_round_losses: int = 0
    timeouts_remaining: int = 0
    matches_won_this_series: int = 0
    name: Optional[str] = None


class MapInfo(BaseModel):
    mode: Optional[str] = None        # competitive / casual / deathmatch
    name: Optional[str] = None        # de_dust2 / de_mirage etc
    phase: Optional[str] = None       # warmup / live / intermission / gameover
    round: Optional[int] = None       # current round number
    team_ct: Optional[TeamInfo] = None
    team_t: Optional[TeamInfo] = None
    num_matches_to_win_series: Optional[int] = None


class RoundInfo(BaseModel):
    phase: Optional[str] = None       # freezetime / live / over / bomb
    bomb: Optional[str] = None        # planted / exploded / defused
    win_team: Optional[str] = None    # CT / T (only when phase == "over")


class ProviderInfo(BaseModel):
    name: Optional[str] = None
    appid: Optional[int] = None
    version: Optional[int] = None
    steamid: Optional[str] = None
    timestamp: Optional[int] = None


class PlayerInfo(BaseModel):
    steamid: Optional[str] = None
    name: Optional[str] = None
    team: Optional[str] = None        # CT / T
    clan: Optional[str] = None
    activity: Optional[str] = None    # playing / textinput / menu
    state: Optional[PlayerState] = None
    match_stats: Optional[MatchStats] = None
    weapons: Optional[dict] = None     # weapon_0, weapon_1 etc → WeaponInfo
    position: Optional[str] = None     # "x, y, z" string from GSI
    forward: Optional[str] = None      # "yaw, pitch" string from GSI


class GSIPayload(BaseModel):
    """Top-level GSI payload from CS2."""
    provider: Optional[ProviderInfo] = None
    map: Optional[MapInfo] = None
    round: Optional[RoundInfo] = None
    player: Optional[PlayerInfo] = None
    previously: Optional[dict] = None   # previous state for diffing
    added: Optional[dict] = None        # newly added keys
    auth: Optional[dict] = None         # auth token validation

    def get_player_state(self) -> PlayerState:
        """Safe accessor for player state."""
        if self.player and self.player.state:
            return self.player.state
        return PlayerState()

    def get_match_stats(self) -> MatchStats:
        """Safe accessor for match stats."""
        if self.player and self.player.match_stats:
            return self.player.match_stats
        return MatchStats()

    def get_weapons_list(self) -> list[WeaponInfo]:
        """Parse the weapons dict into a list of WeaponInfo."""
        if not self.player or not self.player.weapons:
            return []
        weapons = []
        for key, val in self.player.weapons.items():
            if isinstance(val, dict):
                try:
                    weapons.append(WeaponInfo(**val))
                except Exception:
                    pass
        return weapons

    def get_position(self) -> PlayerPosition:
        """Parse position string 'x, y, z' into PlayerPosition."""
        if self.player and self.player.position:
            try:
                parts = self.player.position.replace(",", " ").split()
                return PlayerPosition(
                    x=float(parts[0]),
                    y=float(parts[1]),
                    z=float(parts[2])
                )
            except (IndexError, ValueError):
                pass
        return PlayerPosition()

    def get_facing(self) -> PlayerFacing:
        """Parse forward string into PlayerFacing."""
        if self.player and self.player.forward:
            try:
                parts = self.player.forward.replace(",", " ").split()
                return PlayerFacing(
                    yaw=float(parts[0]),
                    pitch=float(parts[1])
                )
            except (IndexError, ValueError):
                pass
        return PlayerFacing()

    @property
    def is_live(self) -> bool:
        """Is the match currently live?"""
        return (
            self.map is not None
            and self.map.phase == "live"
        )

    @property
    def is_round_live(self) -> bool:
        """Is the current round in live play (not freezetime)?"""
        return (
            self.is_live
            and self.round is not None
            and self.round.phase == "live"
        )

    @property
    def is_freezetime(self) -> bool:
        return (
            self.is_live
            and self.round is not None
            and self.round.phase == "freezetime"
        )

    @property
    def bomb_planted(self) -> bool:
        return (
            self.round is not None
            and self.round.bomb == "planted"
        )
