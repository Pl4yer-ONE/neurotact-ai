"""Intelligence modules for CS2 demo analysis — inspired by Sacrilege Engine.

8 analysis modules providing comprehensive match intelligence:
  - DeathAnalyzer:              15-category blame attribution
  - PeekIQAnalyzer:             Engagement quality classification
  - TradeDisciplineAnalyzer:    Trade timing evaluation
  - UtilityIQAnalyzer:          Flash/smoke effectiveness
  - TiltDetector:               Mental state degradation
  - RotationIQAnalyzer:         Rotation timing & decisions
  - CrosshairDisciplineAnalyzer: Aim fundamentals & HS tracking
  - RoundSimulator:             Win probability & death impact
"""

from backend.intelligence.base import (
    Feedback, FeedbackCategory, FeedbackSeverity,
    ModuleScore, ModuleResult,
)
from backend.intelligence.death_analyzer import DeathAnalyzer
from backend.intelligence.peek_iq import PeekIQAnalyzer
from backend.intelligence.trade_discipline import TradeDisciplineAnalyzer
from backend.intelligence.utility_iq import UtilityIQAnalyzer
from backend.intelligence.tilt_detector import TiltDetector
from backend.intelligence.rotation_iq import RotationIQAnalyzer
from backend.intelligence.crosshair_discipline import CrosshairDisciplineAnalyzer
from backend.intelligence.round_simulator import RoundSimulator

__all__ = [
    "Feedback", "FeedbackCategory", "FeedbackSeverity",
    "ModuleScore", "ModuleResult",
    "DeathAnalyzer",
    "PeekIQAnalyzer",
    "TradeDisciplineAnalyzer",
    "UtilityIQAnalyzer",
    "TiltDetector",
    "RotationIQAnalyzer",
    "CrosshairDisciplineAnalyzer",
    "RoundSimulator",
]
