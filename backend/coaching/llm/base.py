"""Abstract LLM interface for provider-agnostic coaching reports."""
from abc import ABC, abstractmethod


class BaseLLM(ABC):
    """Interface all LLM providers must implement."""

    @abstractmethod
    def analyze_match(self, match_summary: dict) -> str:
        """Generate a coaching report from match data.
        
        Args:
            match_summary: Dict with player stats, round events, etc.
            
        Returns:
            Plain text coaching report.
        """
        pass

    @abstractmethod
    def analyze_round(self, round_data: dict) -> str:
        """Generate a quick coaching note from a single round's data.
        
        Returns:
            Short plain text note (under 60 words).
        """
        pass

    @abstractmethod
    def is_available(self) -> bool:
        """Check if this LLM provider is currently accessible."""
        pass

    @abstractmethod
    def get_model_name(self) -> str:
        """Return the model name being used."""
        pass
