"""Steam Web API client — player summaries, vanity URL resolution."""
import httpx
import logging
from ..config import get_settings

logger = logging.getLogger("neurotact.external.steam")

BASE_URL = "https://api.steampowered.com"


async def get_player_summary(steam_id: str) -> dict:
    """Fetch Steam player profile."""
    settings = get_settings()
    if not settings.steam_api_key:
        return {"error": "Steam API key not configured"}

    async with httpx.AsyncClient(timeout=10) as client:
        r = await client.get(
            f"{BASE_URL}/ISteamUser/GetPlayerSummaries/v2/",
            params={
                "key": settings.steam_api_key,
                "steamids": steam_id,
            }
        )
        data = r.json()
        players = data.get("response", {}).get("players", [])
        if players:
            p = players[0]
            return {
                "steam_id": p.get("steamid", ""),
                "display_name": p.get("personaname", ""),
                "avatar_url": p.get("avatarfull", ""),
                "profile_url": p.get("profileurl", ""),
                "country": p.get("loccountrycode", ""),
            }
        return {}


async def resolve_vanity_url(vanity_name: str) -> str | None:
    """Convert a Steam vanity URL name to a Steam ID."""
    settings = get_settings()
    if not settings.steam_api_key:
        return None

    async with httpx.AsyncClient(timeout=10) as client:
        r = await client.get(
            f"{BASE_URL}/ISteamUser/ResolveVanityURL/v1/",
            params={
                "key": settings.steam_api_key,
                "vanityurl": vanity_name,
            }
        )
        data = r.json()
        resp = data.get("response", {})
        if resp.get("success") == 1:
            return resp.get("steamid")
        return None


async def get_cs2_stats(steam_id: str) -> dict:
    """Fetch CS2 player stats from Steam (limited data)."""
    settings = get_settings()
    if not settings.steam_api_key:
        return {}

    async with httpx.AsyncClient(timeout=10) as client:
        try:
            r = await client.get(
                f"{BASE_URL}/ISteamUserStats/GetUserStatsForGame/v2/",
                params={
                    "key": settings.steam_api_key,
                    "steamid": steam_id,
                    "appid": 730,  # CS2 app ID
                }
            )
            data = r.json()
            stats = data.get("playerstats", {}).get("stats", [])
            return {s["name"]: s["value"] for s in stats}
        except Exception as e:
            logger.debug(f"Could not fetch CS2 stats: {e}")
            return {}
