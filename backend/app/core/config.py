"""Server configuration, read from environment variables or from backend/.env during development (SEC-05).

Values that differ between machines (addresses, passwords, model names) belong here, never in the code.
Not to be confused with the `settings` module, which holds settings an Admin changes in the app.
"""

from functools import lru_cache
from pathlib import Path

from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    # Each field is filled from the environment variable of the same name in capitals, e.g. OLLAMA_URL.
    # The defaults are for local development.
    model_config = SettingsConfigDict(env_file=".env", env_file_encoding="utf-8", extra="ignore")

    environment: str = "development"
    # No default: it contains a password. Code that needs the database reports a clear error if it's missing.
    database_url: str = ""
    # 127.0.0.1, not localhost: Ollama listens on IPv4 only, and Windows tries IPv6 first (a 2-second wait)
    ollama_url: str = "http://127.0.0.1:11434"
    ollama_model: str = "qwen3:1.7b"
    embedding_model: str = "sentence-transformers/all-MiniLM-L6-v2"
    # How long a sign-in lasts (AUTH-05)
    session_hours: int = 8
    # Send the session cookie over HTTPS only. Turn on once HTTPS is set up (Phase 9, ADR-004).
    session_cookie_secure: bool = False
    # Where uploaded files are kept (ADR-006): a folder outside anything the web server serves (SEC-04).
    # A relative path starts from the folder the server runs in (backend/). Git ignores storage/.
    upload_dir: Path = Path("storage/uploads")


@lru_cache
def get_settings() -> Settings:
    """Read the settings once and reuse them."""
    return Settings()
