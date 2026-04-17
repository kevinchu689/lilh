from __future__ import annotations

from pathlib import Path

from wellness.config import Settings


def load_settings(env_file: Path | None = None) -> Settings:
    if env_file is None:
        return Settings()
    return Settings(_env_file=str(env_file))
