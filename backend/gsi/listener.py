"""GSI listener — POST /gsi endpoint.

CS2 sends JSON to this endpoint every ~0.5–1 second during a live match.
We validate, store in Redis, and trigger coaching rules.
"""
from fastapi import APIRouter, Request
import json
import logging

from .schemas import GSIPayload
from .validator import validate_auth_token, sanitize_payload, detect_state_change
from ..db.redis import set_gsi_state, publish_alert
from ..coaching.rules import evaluate_rules

logger = logging.getLogger("neurotact.gsi")
router = APIRouter(tags=["GSI"])


@router.post("/gsi")
async def receive_gsi(request: Request):
    """Receive CS2 Game State Integration data.
    
    This endpoint is called by CS2 automatically based on the
    gamestate_integration_neurotact.cfg config file.
    """
    try:
        raw = await request.json()
    except Exception:
        return {"status": "error", "detail": "Invalid JSON"}

    # Parse into structured model
    try:
        payload = GSIPayload(**raw)
    except Exception as e:
        logger.warning(f"GSI parse error: {e}")
        return {"status": "error", "detail": "Parse error"}

    # Store latest state in Redis (60s TTL)
    cleaned = sanitize_payload(raw)
    await set_gsi_state(json.dumps(cleaned), ttl=60)

    # Detect state changes for coaching
    changes = detect_state_change(payload)
    if changes:
        logger.debug(f"State changes: {list(changes.keys())}")

    # Evaluate coaching rules during live rounds
    alerts = []
    if payload.is_round_live or payload.bomb_planted:
        alerts = evaluate_rules(payload)
        if alerts:
            await publish_alert(
                "coaching:alerts",
                json.dumps(alerts)
            )
            logger.info(f"Fired {len(alerts)} coaching alerts")

    # Also fire economy rules during freezetime
    if payload.is_freezetime:
        from ..coaching.rules import evaluate_economy_rules
        eco_alerts = evaluate_economy_rules(payload)
        if eco_alerts:
            alerts.extend(eco_alerts)
            await publish_alert(
                "coaching:alerts",
                json.dumps(eco_alerts)
            )

    return {
        "status": "ok",
        "alerts": len(alerts),
        "phase": payload.map.phase if payload.map else None,
        "round_phase": payload.round.phase if payload.round else None,
    }


@router.get("/gsi/status")
async def gsi_status():
    """Check if GSI data is being received."""
    from ..db.redis import get_latest_gsi
    latest = await get_latest_gsi()
    if latest:
        data = json.loads(latest)
        return {
            "connected": True,
            "map": data.get("map", {}).get("name"),
            "phase": data.get("map", {}).get("phase"),
        }
    return {"connected": False}
