from __future__ import annotations

import os
from dataclasses import dataclass
from pathlib import Path

try:
    from dotenv import load_dotenv
except ImportError:  # pragma: no cover
    load_dotenv = None


@dataclass(frozen=True)
class Settings:
    openai_api_key: str | None
    openai_model: str
    project_root: Path


def load_settings(project_root: Path | None = None) -> Settings:
    root = project_root or Path.cwd()
    env_file = root / ".env"
    if load_dotenv and env_file.exists():
        load_dotenv(env_file)

    return Settings(
        openai_api_key=os.getenv("OPENAI_API_KEY"),
        openai_model=os.getenv("OPENAI_MODEL", "gpt-4o-mini"),
        project_root=root,
    )
