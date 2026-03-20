# LLM Coaching Providers
import os


def get_llm():
    """Factory: returns the configured LLM provider."""
    provider = os.getenv("LLM_PROVIDER", "ollama")
    if provider == "anthropic":
        from .anthropic import AnthropicLLM
        return AnthropicLLM()
    from .ollama import OllamaLLM
    return OllamaLLM(model=os.getenv("OLLAMA_MODEL", "mistral"))
