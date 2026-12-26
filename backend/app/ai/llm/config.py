
"""Central configuration for OpenAI and Gemini."""

from dataclasses import dataclass

from app.config import get_settings


@dataclass(frozen=True)
class LLMConfig:
    provider: str
    api_key: str
    model: str
    embedding_model: str
    temperature: float
    max_tokens: int
    timeout: float
    retries: int


def llm_config() -> LLMConfig:
    s = get_settings()

    if s.llm_provider == "gemini":
        api_key = s.gemini_api_key
        model = s.gemini_chat_model
        embedding_model = s.gemini_embedding_model
    else:
        api_key = s.openai_api_key
        model = s.openai_chat_model
        embedding_model = s.openai_embedding_model

    return LLMConfig(
        provider=s.llm_provider,
        api_key=api_key,
        model=model,
        embedding_model=embedding_model,
        temperature=s.llm_temperature,
        max_tokens=s.llm_max_tokens,
        timeout=s.llm_timeout,
        retries=s.llm_retries,
    )
