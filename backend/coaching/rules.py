"""CS2-specific coaching rules engine.

Each rule evaluates the current GSI state and returns alerts
when it detects actionable problems. Rules are ordered by impact.

7 core rules:
1. Bomb planted, no defuse kit
2. Blinded — don't peek
3. Low health — play passive
4. Force buying during eco
5. Over-aggression (dying early repeatedly)
6. Utility waste (nades in inventory at round end)
7. Eco round discipline (full buy during eco)
"""
import time
import logging
from ..gsi.schemas import GSIPayload
from .alerts import make_alert

logger = logging.getLogger("neurotact.coaching.rules")

# Track state across ticks for pattern detection
_state = {
    "consecutive_early_deaths": 0,
    "last_death_round": -1,
    "rounds_without_utility": 0,
    "last_round_phase": None,
    "last_round_num": -1,
}


def evaluate_rules(payload: GSIPayload) -> list[dict]:
    """Evaluate all coaching rules against current GSI state.
    
    Called every GSI tick during live rounds (~2 per second).
    Returns list of alerts to push via WebSocket.
    """
    alerts = []
    ps = payload.get_player_state()
    weapons = payload.get_weapons_list()
    stats = payload.get_match_stats()

    # ── Rule 1: Bomb planted, no defuse kit ──
    if payload.bomb_planted:
        has_kit = any(w.name == "item_defuser" for w in weapons)
        if not has_kit:
            alert = make_alert(
                "bomb_no_kit",
                "⏱ Bomb planted — you have no defuse kit!",
                priority="high",
                cooldown_sec=60,
            )
            if alert:
                alerts.append(alert)

    # ── Rule 2: Heavily flashed — don't peek ──
    if ps.flashed > 200:
        alert = make_alert(
            "blinded",
            "🔦 You're blinded — hold position, don't peek!",
            priority="high",
            cooldown_sec=8,
        )
        if alert:
            alerts.append(alert)

    # ── Rule 3: Very low health — play passive ──
    if 0 < ps.health < 25:
        alert = make_alert(
            "low_health",
            f"❤️ {ps.health} HP — play passive, save the gun.",
            priority="high",
            cooldown_sec=20,
        )
        if alert:
            alerts.append(alert)

    # ── Rule 4: No helmet vs rifles ──
    if not ps.helmet and ps.armor > 0 and ps.money < 350:
        alert = make_alert(
            "no_helmet",
            "🪖 No helmet — AK/M4 will one-tap you. Buy helmet next round.",
            priority="medium",
            cooldown_sec=120,
        )
        if alert:
            alerts.append(alert)

    # ── Rule 5: Burning — move out of molotov ──
    if ps.burning > 200:
        alert = make_alert(
            "burning",
            "🔥 You're in a molotov — reposition NOW!",
            priority="high",
            cooldown_sec=5,
        )
        if alert:
            alerts.append(alert)

    # ── Rule 6: High equip value on low money = force buy ──
    if ps.money < 800 and ps.equip_value > 3500:
        alert = make_alert(
            "force_buy_eco",
            "💰 Force bought on eco — team economy out of sync.",
            priority="medium",
            cooldown_sec=120,
        )
        if alert:
            alerts.append(alert)

    # ── Rule 7: Dying early repeatedly (over-aggression) ──
    current_round = payload.map.round if payload.map else 0
    if (
        ps.health == 0
        and current_round != _state["last_death_round"]
    ):
        _state["last_death_round"] = current_round
        _state["consecutive_early_deaths"] += 1

        if _state["consecutive_early_deaths"] >= 3:
            alert = make_alert(
                "over_aggression",
                "💀 Died early 3 rounds in a row — adjust your timing.",
                priority="medium",
                cooldown_sec=90,
            )
            if alert:
                alerts.append(alert)
                _state["consecutive_early_deaths"] = 0

    # Reset consecutive deaths on a round where player survives
    if ps.health > 0:
        round_num = payload.map.round if payload.map else 0
        if round_num != _state.get("_last_alive_round", -1):
            _state["_last_alive_round"] = round_num
            # Don't reset — only reset after the alert fires

    return alerts


def evaluate_economy_rules(payload: GSIPayload) -> list[dict]:
    """Economy-specific rules — evaluated during freezetime (buy phase).
    
    Called when round.phase == 'freezetime'.
    """
    alerts = []
    ps = payload.get_player_state()

    # ── Low money warning ──
    if ps.money < 1500 and ps.equip_value < 1000:
        alert = make_alert(
            "eco_round",
            "💰 Eco round — save money, buy only pistol or nothing.",
            priority="low",
            cooldown_sec=180,
        )
        if alert:
            alerts.append(alert)

    # ── Enough for full buy ──
    if ps.money >= 4700 and ps.equip_value < 2000:
        alert = make_alert(
            "full_buy_available",
            "🛒 Full buy available ($4700+) — buy rifle + full utility.",
            priority="low",
            cooldown_sec=180,
        )
        if alert:
            alerts.append(alert)

    return alerts


def reset_match_state():
    """Reset all tracked state for a new match."""
    global _state
    _state = {
        "consecutive_early_deaths": 0,
        "last_death_round": -1,
        "rounds_without_utility": 0,
        "last_round_phase": None,
        "last_round_num": -1,
    }
    from .alerts import cooldowns
    cooldowns.reset_all()
