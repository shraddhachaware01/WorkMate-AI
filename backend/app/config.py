
from functools import lru_cache
from pathlib import Path

from pydantic import field_validator
from pydantic_settings import BaseSettings, SettingsConfigDict

ROOT = Path(__file__).resolve().parents[2]


class Settings(BaseSettings):
    model_config = SettingsConfigDict(
        env_file=ROOT / ".env",
        extra="ignore"
    )

    jwt_secret: str
    database_url: str
    demo_password: str = ""

    qdrant_url: str = ""
    qdrant_path: str = str(ROOT / "data" / "qdrant")

    # OpenAI settings
    openai_api_key: str = ""
    openai_chat_model: str = "gpt-4o-mini"
    openai_embedding_model: str = "text-embedding-3-small"

    # Gemini settings
    gemini_api_key: str = ""
    gemini_chat_model: str = "gemini-3.5-flash-lite"
    gemini_embedding_model: str = "gemini-embedding-001"

    # General LLM settings
    llm_provider: str = "gemini"
    llm_temperature: float = 0.0
    llm_max_tokens: int = 500
    llm_timeout: float = 30
    llm_retries: int = 2

    # RAG settings
    chunk_size: int = 700
    chunk_overlap: int = 100
    retrieval_top_k: int = 3
    min_semantic_score: float = 0.30
    llm_rerank: bool = False

    # Public demo guard: when true, HR cannot upload/archive/re-index documents
    # (leave approval still works). Set DEMO_READONLY_DOCS=true on the demo host.
    demo_readonly_docs: bool = False

    # Only enable behind Render/Cloudflare, which sets CF-Connecting-IP.
    # Default off: client-IP headers from direct clients are spoofable, so
    # rate limiting keys on the real connection IP unless this is set.
    trust_proxy_headers: bool = False

    # Demo repair: when true, startup reactivates archived seed policies
    # (e.g. archived by a public-demo visitor before the document lock).
    # Default off; set RESTORE_SEED_DOCS=true on the demo host to restore.
    restore_seed_docs: bool = False

    cors_origins: str = "http://localhost:5173"
    token_minutes: int = 120

    @field_validator("jwt_secret")
    @classmethod
    def strong_secret(cls, value: str) -> str:
        if len(value) < 32 or value.startswith("replace-"):
            raise ValueError(
                "Set JWT_SECRET (run python scripts/setup_env.py)"
            )
        return value


@lru_cache
def get_settings() -> Settings:
    return Settings()
