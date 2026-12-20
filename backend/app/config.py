"""Application configuration, loaded from environment / .env (never hardcoded secrets)."""
from __future__ import annotations

from functools import lru_cache
from pathlib import Path

from pydantic import Field
from pydantic_settings import BaseSettings, SettingsConfigDict

ROOT_DIR = Path(__file__).resolve().parents[2]


class Settings(BaseSettings):
    model_config = SettingsConfigDict(env_file=str(ROOT_DIR / ".env"), env_prefix="RM_", extra="ignore")

    data_dir: Path = ROOT_DIR / "data"
    database_url: str | None = None  # defaults to sqlite file in data_dir
    secret_key: str | None = None  # generated into data_dir/.secret on first run if unset
    token_ttl_hours: int = 24 * 14

    host: str = "127.0.0.1"
    port: int = 8000
    cors_origins: str = "http://localhost:5173,http://127.0.0.1:5173"
    frontend_dist: Path = ROOT_DIR / "frontend" / "dist"

    # LLM provider selection & defaults (no hardcoded cloud model names)
    llm_provider: str = "ollama"  # ollama | gemini
    llm_provider_answer: str | None = None
    llm_provider_extraction: str | None = None
    llm_provider_embed: str | None = None
    llm_provider_discovery: str | None = None
    llm_provider_judge: str | None = None
    llm_provider_brief: str | None = None
    llm_provider_topic: str | None = None
    llm_provider_survey: str | None = None

    # Ollama defaults (user-editable afterwards in Settings; stored in the database)
    ollama_url: str = "http://localhost:11434"
    answer_model: str = "qwen2.5:7b"
    embed_model: str = "nomic-embed-text"

    # Gemini (opt-in cloud provider; key read from GEMINI_API_KEY env, keyring, or data/.gemini_key)
    gemini_api_key: str | None = Field(default=None, validation_alias="GEMINI_API_KEY")
    gemini_model: str = ""
    gemini_embed_model: str = ""

    # Three separate privacy opt-ins (all OFF by default)
    cloud_enabled: bool = False
    online_discovery: bool = False
    pdf_fetch: bool = False
    contact_email: str = ""
    debug_log_prompts: bool = False

    # Pipeline & jobs
    max_upload_mb: int = 100
    max_pdf_pages: int = 400
    max_pdf_fetch_mb: int = 50
    chunk_chars: int = 900
    chunk_overlap: int = 150
    process_inline: bool = False  # tests set this to run the pipeline synchronously

    # Retrieval / grounding
    retrieve_k: int = 8
    min_semantic_score: float = 0.35
    min_keyword_coverage: float = 0.34

    @property
    def db_url(self) -> str:
        return self.database_url or f"sqlite:///{(self.data_dir / 'researchmind.db').as_posix()}"

    @property
    def papers_dir(self) -> Path:
        return self.data_dir / "papers"

    @property
    def cors_list(self) -> list[str]:
        return [o.strip() for o in self.cors_origins.split(",") if o.strip()]

    def task_provider_overrides(self) -> dict[str, str]:
        mapping = {
            "answer": self.llm_provider_answer,
            "extraction": self.llm_provider_extraction,
            "embed": self.llm_provider_embed,
            "discovery": self.llm_provider_discovery,
            "judge": self.llm_provider_judge,
            "brief": self.llm_provider_brief,
            "topic": self.llm_provider_topic,
            "survey": self.llm_provider_survey,
        }
        return {k: v for k, v in mapping.items() if v}


@lru_cache
def get_settings() -> Settings:
    s = Settings()
    s.data_dir.mkdir(parents=True, exist_ok=True)
    s.papers_dir.mkdir(parents=True, exist_ok=True)
    return s
