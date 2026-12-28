import json
from functools import lru_cache
from pathlib import Path
from typing import Any

from pydantic import Field
from pydantic_settings import BaseSettings, SettingsConfigDict

ROOT = Path(__file__).resolve().parents[2]


class Settings(BaseSettings):
    model_config = SettingsConfigDict(env_file=ROOT / ".env", extra="ignore")

    spreadsheet_id_hpmp: str = Field(pattern=r"^[A-Za-z0-9_-]{20,}$")
    google_application_credentials_hpmp: Path | None = None
    google_application_credentials_hpmp_json: str | None = Field(default=None, repr=False)
    # Equipment spreadsheet (calibration, Tera Ditmet). Optional until those pages are used.
    spreadsheet_id_alat: str | None = Field(default=None, pattern=r"^[A-Za-z0-9_-]{20,}$")
    google_application_credentials_alat: Path | None = None  # falls back to the HPMP key
    google_application_credentials_alat_json: str | None = Field(default=None, repr=False)
    # Signs login cookies. Required on serverless hosts (Vercel): every instance must share it.
    session_secret: str | None = Field(default=None, repr=False, min_length=32)
    cookie_secure: bool = False  # set true when served over HTTPS
    cache_ttl_seconds: int = Field(default=300, ge=10)
    request_timeout_seconds: int = Field(default=20, ge=1)

    @staticmethod
    def _credential_source(path: Path | None, raw_json: str | None) -> Path | dict[str, Any]:
        """Resolve a local key-file path or a JSON service-account secret."""
        if raw_json:
            try:
                value = json.loads(raw_json)
            except json.JSONDecodeError as exc:
                raise ValueError("The Google service-account JSON environment variable is invalid.") from exc
            if not isinstance(value, dict):
                raise ValueError("The Google service-account JSON must contain an object.")
            return value
        if path:
            return path
        raise ValueError("Google service-account credentials are not configured.")

    def source(self, name: str) -> tuple[str, Path | dict[str, Any]]:
        """Spreadsheet ID and credentials for 'hpmp' or 'alat'."""
        if name == "hpmp":
            return self.spreadsheet_id_hpmp, self._credential_source(
                self.google_application_credentials_hpmp, self.google_application_credentials_hpmp_json
            )
        if name == "alat" and self.spreadsheet_id_alat:
            path = self.google_application_credentials_alat or self.google_application_credentials_hpmp
            raw_json = self.google_application_credentials_alat_json or self.google_application_credentials_hpmp_json
            return self.spreadsheet_id_alat, self._credential_source(path, raw_json)
        raise ValueError(f"The '{name}' spreadsheet is not configured.")


@lru_cache
def get_settings() -> Settings:
    return Settings()
