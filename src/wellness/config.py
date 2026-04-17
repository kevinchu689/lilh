from __future__ import annotations

from pathlib import Path

from pydantic import Field
from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    owner_chat_id: int = Field(validation_alias="OWNER_CHAT_ID")
    telegram_bot_token: str = Field(validation_alias="TELEGRAM_BOT_TOKEN")
    anthropic_api_key: str | None = Field(default=None, validation_alias="ANTHROPIC_API_KEY")
    sqlcipher_key: str = Field(min_length=64, max_length=64, validation_alias="SQLCIPHER_KEY")
    gocryptfs_passphrase: str = Field(validation_alias="GOCRYPTFS_PASSPHRASE")

    data_dir: Path = Field(default=Path("data"), validation_alias="WELLNESS_DATA_DIR")
    db_path: Path = Field(default=Path("data/wellness.db"), validation_alias="WELLNESS_DB_PATH")
    photo_dir: Path = Field(default=Path("data/photos"), validation_alias="WELLNESS_PHOTO_DIR")
    audit_log_path: Path = Field(
        default=Path("data/logs/audit.jsonl"),
        validation_alias="WELLNESS_AUDIT_LOG_PATH",
    )

    timezone: str = Field(default="Asia/Taipei", validation_alias="WELLNESS_TIMEZONE")
    bot_language: str = Field(default="zh-TW", validation_alias="WELLNESS_BOT_LANGUAGE")
    face_blur_enabled: bool = Field(default=True, validation_alias="WELLNESS_FACE_BLUR_ENABLED")
    anthropic_model: str = Field(
        default="claude-sonnet-4-5",
        validation_alias="WELLNESS_ANTHROPIC_MODEL",
    )
    max_egress_payload_bytes: int = Field(
        default=8192,
        ge=1024,
        le=65536,
        validation_alias="WELLNESS_MAX_EGRESS_PAYLOAD_BYTES",
    )
    session_pin: str | None = Field(default=None, validation_alias="WELLNESS_SESSION_PIN")

    model_config = SettingsConfigDict(
        env_file=(".env.local", ".env"),
        extra="ignore",
        case_sensitive=False,
    )

    def model_post_init(self, __context: object) -> None:
        root = self.project_root
        if not self.data_dir.is_absolute():
            self.data_dir = root / self.data_dir
        if not self.db_path.is_absolute():
            self.db_path = root / self.db_path
        if not self.photo_dir.is_absolute():
            self.photo_dir = root / self.photo_dir
        if not self.audit_log_path.is_absolute():
            self.audit_log_path = root / self.audit_log_path

    @property
    def project_root(self) -> Path:
        return Path(__file__).resolve().parents[2]
