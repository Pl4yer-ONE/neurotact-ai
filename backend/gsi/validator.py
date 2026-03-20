"""GSI payload validation and auth token checking."""
from .schemas import GSIPayload
from ..config import get_settings


def validate_auth_token(payload: GSIPayload) -> bool:
    """Validate the GSI auth token if one is configured."""
    settings = get_settings()
    if not settings.gsi_auth_token:
        return True  # No token configured — accept all

    if payload.auth and isinstance(payload.auth, dict):
        token = payload.auth.get("token", "")
        return token == settings.gsi_auth_token

    return False  # Token expected but not provided


def sanitize_payload(raw: dict) -> dict:
    """Remove unnecessary nested data to reduce storage size."""
    # Strip the 'previously' and 'added' diff keys for storage
    # (we process them but don't need them in Redis/DB)
    cleaned = {k: v for k, v in raw.items() if k not in ("previously", "added")}
    return cleaned


def extract_round_number(payload: GSIPayload) -> int:
    """Extract the current round number from the payload."""
    if payload.map and payload.map.round is not None:
        return payload.map.round
    return 0


def detect_state_change(payload: GSIPayload) -> dict:
    """Detect what changed since the last GSI tick using 'previously' diff."""
    changes = {}
    if not payload.previously:
        return changes

    prev = payload.previously

    # Round phase changed
    if "round" in prev:
        round_prev = prev["round"]
        if "phase" in round_prev:
            changes["round_phase_changed"] = {
                "from": round_prev["phase"],
                "to": payload.round.phase if payload.round else None
            }
        if "bomb" in round_prev:
            changes["bomb_state_changed"] = {
                "from": round_prev.get("bomb"),
                "to": payload.round.bomb if payload.round else None
            }

    # Player state changed
    if "player" in prev and isinstance(prev["player"], dict):
        player_prev = prev["player"]
        if "state" in player_prev:
            changes["player_state_changed"] = player_prev["state"]
        if "match_stats" in player_prev:
            changes["match_stats_changed"] = player_prev["match_stats"]

    # Map phase changed
    if "map" in prev and isinstance(prev["map"], dict):
        if "phase" in prev["map"]:
            changes["map_phase_changed"] = {
                "from": prev["map"]["phase"],
                "to": payload.map.phase if payload.map else None
            }

    return changes
