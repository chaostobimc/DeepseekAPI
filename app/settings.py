"""Small, dependency-free environment configuration."""
from __future__ import annotations

import os
from dataclasses import dataclass
from pathlib import Path


@dataclass(frozen=True)
class Settings:
    backend: str = os.getenv("BACKEND", "deepseek").lower()
    deepseek_api_key: str | None = os.getenv("DEEPSEEK_API_KEY")
    deepseek_base_url: str = os.getenv("DEEPSEEK_BASE_URL", "https://api.deepseek.com/v1")
    keys_file: Path = Path(os.getenv("API_KEYS_FILE", "./data/api_keys.json"))
    allow_no_auth: bool = os.getenv("ALLOW_NO_AUTH", "false").lower() == "true"
    request_timeout: float = float(os.getenv("REQUEST_TIMEOUT", "120"))


settings = Settings()
