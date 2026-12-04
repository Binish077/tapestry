# settings for source URLs, User-Agent/contact, request delay, cache location, LLM model, and output path. Read credentials from environment variables; never commit secrets.
from pathlib import Path

from pydantic import Field
from pydantic_settings import BaseSettings, SettingsConfigDict

BACKEND_ROOT = Path(__file__).resolve().parents[2]
ENV_FILE = BACKEND_ROOT / ".env"

class ScraperSettings(BaseSettings):
    api_url: str = "https://awoiaf.westeros.org/api.php"
    user_agent: str = Field(min_length=1)
    request_delay_seconds: float = 5.0
    timeout_seconds: float = 30.0
    cache_dir: Path = BACKEND_ROOT / "data" / "wiki_cache"
    sources_file: Path = BACKEND_ROOT / "data" / "dance_of_dragons_sources.json"
    allow_html_fallback: bool = False
    llm_model: str = "gpt-4.1-mini"
    staging_path: Path = BACKEND_ROOT / "data" / "dance_of_dragons_staging.json"
    review_path: Path = BACKEND_ROOT / "data" / "dance_of_dragons_review.json"

    model_config = SettingsConfigDict(
        env_prefix="SCRAPER_",
        env_file=ENV_FILE,
        env_file_encoding="utf-8"
        extra="ignore",
    )

    def require_contact(self) -> None:
        if "contact:" not in self.user_agent.lower():
            raise ValueError("SCRAPER_USER_AGENT must include contact information")