"""FACEIT Data API client — player lookup, match history, match stats.

Free tier: 10 requests/second. Register at developers.faceit.com.
"""
import httpx
import logging
from ..config import get_settings

logger = logging.getLogger("neurotact.external.faceit")

BASE_URL = "https://open.faceit.com/data/v4"


def _headers() -> dict:
    settings = get_settings()
    return {
        "Authorization": f"Bearer {settings.faceit_api_key}",
        "Content-Type": "application/json",
    }


async def get_player_by_steam_id(steam_id: str) -> dict:
    """Look up a FACEIT player by their Steam ID."""
    settings = get_settings()
    if not settings.faceit_api_key:
        return {"error": "FACEIT API key not configured"}

    async with httpx.AsyncClient(timeout=10) as client:
        r = await client.get(
            f"{BASE_URL}/players",
            params={"game": "cs2", "game_player_id": steam_id},
            headers=_headers()
        )
        if r.status_code == 404:
            return {"error": "Player not found on FACEIT"}
        data = r.json()
        return {
            "faceit_id": data.get("player_id", ""),
            "nickname": data.get("nickname", ""),
            "avatar": data.get("avatar", ""),
            "country": data.get("country", ""),
            "faceit_url": data.get("faceit_url", ""),
            "faceit_elo": data.get("games", {}).get("cs2", {}).get("faceit_elo", 0),
            "faceit_level": data.get("games", {}).get("cs2", {}).get("skill_level", 0),
        }


async def get_player_by_nickname(nickname: str) -> dict:
    """Look up a FACEIT player by nickname."""
    settings = get_settings()
    if not settings.faceit_api_key:
        return {"error": "FACEIT API key not configured"}

    async with httpx.AsyncClient(timeout=10) as client:
        r = await client.get(
            f"{BASE_URL}/players",
            params={"nickname": nickname, "game": "cs2"},
            headers=_headers()
        )
        if r.status_code == 404:
            return {"error": "Player not found"}
        return r.json()


async def get_match_history(faceit_id: str, limit: int = 20) -> list[dict]:
    """Get a player's recent CS2 matches from FACEIT."""
    settings = get_settings()
    if not settings.faceit_api_key:
        return []

    async with httpx.AsyncClient(timeout=10) as client:
        r = await client.get(
            f"{BASE_URL}/players/{faceit_id}/history",
            params={"game": "cs2", "limit": limit, "offset": 0},
            headers=_headers()
        )
        return r.json().get("items", [])


async def get_match_stats(match_id: str) -> dict:
    """Get detailed stats for a specific FACEIT match."""
    async with httpx.AsyncClient(timeout=10) as client:
        r = await client.get(
            f"{BASE_URL}/matches/{match_id}/stats",
            headers=_headers()
        )
        return r.json()


async def get_player_stats(faceit_id: str) -> dict:
    """Get a player's CS2 lifetime stats from FACEIT."""
    async with httpx.AsyncClient(timeout=10) as client:
        r = await client.get(
            f"{BASE_URL}/players/{faceit_id}/stats/cs2",
            headers=_headers()
        )
        return r.json()
