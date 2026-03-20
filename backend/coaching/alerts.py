"""Alert formatting, priority levels, and cooldown management.

Each coaching alert has:
- rule: which rule fired
- message: one-line plain English message
- priority: high / medium / low
- icon: emoji indicator
- cooldown: seconds before this rule can fire again
"""
import time
from dataclasses import dataclass
from typing import Optional


@dataclass
class CoachingAlert:
    rule: str
    message: str
    priority: str = "medium"    # high / medium / low
    icon: str = "⚡"
    cooldown_sec: int = 30
    timestamp: float = 0.0

    def to_dict(self) -> dict:
        return {
            "rule": self.rule,
            "message": self.message,
            "priority": self.priority,
            "icon": self.icon,
            "ts": self.timestamp or time.time(),
        }


# Priority → display configuration
PRIORITY_CONFIG = {
    "high": {
        "color": "#ef4444",     # Red
        "icon": "🚨",
        "sound": True,
        "duration_ms": 8000,
    },
    "medium": {
        "color": "#f59e0b",     # Amber
        "icon": "⚠️",
        "sound": False,
        "duration_ms": 6000,
    },
    "low": {
        "color": "#3b82f6",     # Blue
        "icon": "💡",
        "sound": False,
        "duration_ms": 4000,
    },
}


class CooldownManager:
    """Tracks when each rule last fired to prevent alert spam."""

    def __init__(self):
        self._last_fired: dict[str, float] = {}

    def can_fire(self, rule_name: str, cooldown_sec: int = 30) -> bool:
        """Check if enough time has passed since this rule last fired."""
        now = time.time()
        last = self._last_fired.get(rule_name, 0)
        if now - last >= cooldown_sec:
            self._last_fired[rule_name] = now
            return True
        return False

    def reset(self, rule_name: Optional[str] = None):
        """Reset cooldown for a specific rule or all rules."""
        if rule_name:
            self._last_fired.pop(rule_name, None)
        else:
            self._last_fired.clear()

    def reset_all(self):
        """Reset all cooldowns (e.g. on new match)."""
        self._last_fired.clear()


# Global cooldown manager
cooldowns = CooldownManager()


def make_alert(
    rule: str,
    message: str,
    priority: str = "medium",
    cooldown_sec: int = 30,
) -> Optional[dict]:
    """Create an alert if the cooldown allows it.
    
    Returns the alert dict or None if still on cooldown.
    """
    if not cooldowns.can_fire(rule, cooldown_sec):
        return None

    config = PRIORITY_CONFIG.get(priority, PRIORITY_CONFIG["medium"])

    return {
        "rule": rule,
        "message": message,
        "priority": priority,
        "icon": config["icon"],
        "color": config["color"],
        "duration_ms": config["duration_ms"],
        "ts": time.time(),
    }
