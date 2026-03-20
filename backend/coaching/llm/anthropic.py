"""Anthropic Claude LLM — stub for future paid tier."""
import logging
from .base import BaseLLM

logger = logging.getLogger("neurotact.coaching.llm.anthropic")


class AnthropicLLM(BaseLLM):
    """Anthropic Claude integration — requires API key."""

    def __init__(self):
        import os
        self.model = os.getenv("ANTHROPIC_MODEL", "claude-3-5-sonnet-20241022")
        self._client = None

    def _get_client(self):
        if self._client is None:
            try:
                import anthropic
                self._client = anthropic.Anthropic()
            except ImportError:
                raise RuntimeError("pip install anthropic")
        return self._client

    def is_available(self) -> bool:
        try:
            self._get_client()
            return True
        except Exception:
            return False

    def get_model_name(self) -> str:
        return f"anthropic/{self.model}"

    def analyze_match(self, match_summary: dict) -> str:
        client = self._get_client()
        msg = client.messages.create(
            model=self.model,
            max_tokens=400,
            messages=[{
                "role": "user",
                "content": (
                    "You are a CS2 coach. Analyze this match data. "
                    "Give top 3 mistakes with round references, "
                    "1 utility fix, 1 economy fix, 1 position fix. "
                    f"Under 250 words. Data: {match_summary}"
                )
            }]
        )
        return msg.content[0].text

    def analyze_round(self, round_data: dict) -> str:
        import json
        client = self._get_client()
        msg = client.messages.create(
            model=self.model,
            max_tokens=100,
            messages=[{
                "role": "user",
                "content": (
                    "You are a CS2 coach. Review this round data and give ONE specific "
                    "fixing action. Under 60 words. Be specific to CS2. "
                    f"Round: {json.dumps(round_data)}"
                )
            }]
        )
        return msg.content[0].text
