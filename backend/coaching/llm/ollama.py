"""Ollama LLM integration — free, local inference.

Uses Ollama's REST API to generate coaching reports.
Default model: mistral (7B, fast, good at structured analysis).
"""
import requests
import json
import logging
from .base import BaseLLM

logger = logging.getLogger("neurotact.coaching.llm.ollama")

MATCH_ANALYSIS_PROMPT = """You are a professional Counter-Strike 2 coach with deep knowledge of CS2 mechanics, economy, utility usage, and positioning.

Analyze this player's match performance data and provide a focused coaching report.

## Your analysis MUST include:
1. **Top 3 Mistakes** — Be specific. Reference round numbers if available. Explain WHY it's a mistake in CS2 terms.
2. **Utility Improvement** — One concrete thing they can improve about their grenade usage immediately.
3. **Economy Habit** — One economy decision pattern to fix (force buying, not dropping, eco discipline).
4. **Positioning Note** — Based on death locations, where are they getting caught?
5. **Session Focus** — One sentence: what should they focus on in their next 3 games?

## Rules:
- Be direct. No fluff. Under 250 words total.
- Use CS2 terminology (peek, rotate, lurk, entry, trade, etc.)
- If a metric is significantly below benchmark, call it out
- Don't say "good job" unless something is genuinely exceptional

## Match Data:
{match_data}"""

ROUND_REVIEW_PROMPT = """You are a CS2 coach reviewing a specific round. Analyze what went wrong and give ONE specific fixing action.

Round data:
{round_data}

Be under 60 words. Be specific to CS2."""


class OllamaLLM(BaseLLM):
    """Ollama local LLM client."""

    def __init__(
        self,
        model: str = "mistral",
        base_url: str = "http://localhost:11434"
    ):
        self.model = model
        self.base_url = base_url.rstrip("/")

    def is_available(self) -> bool:
        """Check if Ollama server is running and model is available."""
        try:
            r = requests.get(f"{self.base_url}/api/tags", timeout=3)
            if r.status_code != 200:
                return False
            models = r.json().get("models", [])
            model_names = [m.get("name", "").split(":")[0] for m in models]
            return self.model in model_names or f"{self.model}:latest" in [m.get("name", "") for m in models]
        except Exception as e:
            logger.debug(f"Ollama not available: {e}")
            return False

    def get_model_name(self) -> str:
        return f"ollama/{self.model}"

    def analyze_match(self, match_summary: dict) -> str:
        """Generate coaching report from match data."""
        # Format match data as readable text
        formatted = self._format_match_data(match_summary)
        prompt = MATCH_ANALYSIS_PROMPT.format(match_data=formatted)

        return self._generate(prompt)

    def analyze_round(self, round_data: dict) -> str:
        """Quick analysis of a single round."""
        prompt = ROUND_REVIEW_PROMPT.format(round_data=json.dumps(round_data, indent=2))
        return self._generate(prompt, max_tokens=100)

    def _generate(self, prompt: str, max_tokens: int = 400) -> str:
        """Send prompt to Ollama and get response."""
        try:
            r = requests.post(
                f"{self.base_url}/api/generate",
                json={
                    "model": self.model,
                    "prompt": prompt,
                    "stream": False,
                    "options": {
                        "temperature": 0.3,
                        "num_predict": max_tokens,
                        "top_p": 0.9,
                    }
                },
                timeout=120
            )

            if r.status_code != 200:
                logger.error(f"Ollama error {r.status_code}: {r.text}")
                return "Analysis unavailable — Ollama returned an error."

            return r.json().get("response", "Analysis unavailable.")

        except requests.Timeout:
            logger.error("Ollama request timed out (120s)")
            return "Analysis timed out — try a smaller model or check Ollama."
        except requests.ConnectionError:
            logger.error("Cannot connect to Ollama")
            return "Cannot connect to Ollama. Is it running? (ollama serve)"
        except Exception as e:
            logger.error(f"Ollama error: {e}")
            return f"Analysis error: {str(e)}"

    def _format_match_data(self, data: dict) -> str:
        """Format match summary dict into readable text for the prompt."""
        lines = []

        # Basic stats
        lines.append(f"Map: {data.get('map', 'unknown')}")
        lines.append(f"Result: {data.get('result', 'unknown')}")
        lines.append(f"Score: {data.get('score_ct', 0)}-{data.get('score_t', 0)}")
        lines.append(f"Rounds played: {data.get('total_rounds', 0)}")
        lines.append("")

        # Player stats
        stats = data.get("stats", {})
        lines.append(f"K/D/A: {stats.get('kills', 0)}/{stats.get('deaths', 0)}/{stats.get('assists', 0)}")
        lines.append(f"ADR: {stats.get('adr', 0)}")
        lines.append(f"KAST: {stats.get('kast', 0)}%")
        lines.append(f"Headshot %: {stats.get('headshot_pct', 0)}%")
        lines.append(f"Rating 2.0: {stats.get('rating_2', 0)}")
        lines.append(f"First kills: {stats.get('first_kills', 0)}")
        lines.append(f"First deaths: {stats.get('first_deaths', 0)}")
        lines.append("")

        # Utility
        util = stats.get("utility", {})
        if util:
            lines.append(f"Smokes: {util.get('smokes_thrown', 0)}")
            lines.append(f"Flashes: {util.get('flashes_thrown', 0)}")
            lines.append(f"HE grenades: {util.get('he_thrown', 0)}")
            lines.append(f"Molotovs: {util.get('molotovs_thrown', 0)}")
            lines.append("")

        # Economy
        lines.append(f"Economy sync: {stats.get('economy_sync', 0)}%")
        lines.append("")

        # Positioning
        positioning = data.get("positioning", {})
        if positioning:
            lines.append(f"Positioning score: {positioning.get('overall_score', 'N/A')}")
            lines.append(f"Positioning grade: {positioning.get('grade', 'N/A')}")
            timing = positioning.get("timing", {})
            if timing:
                lines.append(f"Early deaths %: {timing.get('early_pct', 0)}%")
                if timing.get("over_aggression_flag"):
                    lines.append("⚠️ Over-aggression detected")

        # Benchmark comparison
        benchmark = data.get("benchmark", {})
        if benchmark:
            lines.append(f"\nBenchmark (FACEIT Level {benchmark.get('faceit_level', 5)}):")
            for weakness in benchmark.get("weaknesses", []):
                comp = benchmark.get("comparisons", {}).get(weakness, {})
                lines.append(
                    f"  ↓ {weakness}: {comp.get('value', 0)} "
                    f"(expected {comp.get('benchmark', 0)}, {comp.get('pct_diff', 0)}% below)"
                )

        return "\n".join(lines)
