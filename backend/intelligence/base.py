"""Base classes for intelligence modules.

Provides the common Feedback / ModuleScore / ModuleResult types
that every analysis module returns.
"""

from dataclasses import dataclass, field
from enum import Enum
from typing import Any


class FeedbackCategory(Enum):
    MECHANICAL = "mechanical"
    TACTICAL = "tactical"
    MENTAL = "mental"


class FeedbackSeverity(Enum):
    CRITICAL = "critical"
    MAJOR = "major"
    MINOR = "minor"


@dataclass
class Feedback:
    """Actionable coaching feedback item."""
    category: FeedbackCategory
    severity: FeedbackSeverity
    priority: int  # 1-10, 1 = highest

    title: str
    description: str
    fix: str

    rounds: list[int] = field(default_factory=list)
    ticks: list[int] = field(default_factory=list)
    source_module: str = ""

    def to_dict(self) -> dict:
        return {
            "category": self.category.value,
            "severity": self.severity.value,
            "priority": self.priority,
            "title": self.title,
            "description": self.description,
            "fix": self.fix,
            "rounds": self.rounds,
            "source_module": self.source_module,
        }


@dataclass
class ModuleScore:
    """Score from an intelligence module (0-100)."""
    module_name: str
    overall_score: float = 0.0
    components: dict[str, float] = field(default_factory=dict)

    def to_dict(self) -> dict:
        return {
            "module": self.module_name,
            "score": round(self.overall_score, 1),
            "components": self.components,
        }


@dataclass
class ModuleResult:
    """Result from an intelligence module analysis."""
    module_name: str
    score: ModuleScore
    feedbacks: list[Feedback] = field(default_factory=list)
    raw_data: dict[str, Any] = field(default_factory=dict)

    def to_dict(self) -> dict:
        return {
            "module": self.module_name,
            "score": self.score.to_dict(),
            "feedbacks": [f.to_dict() for f in self.feedbacks],
            "raw_data": self.raw_data,
        }
