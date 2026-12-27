from functools import lru_cache
from pathlib import Path

from pydantic import Field
from pydantic_settings import BaseSettings, SettingsConfigDict

ROOT = Path(__file__).resolve().parents[2]


class Settings(BaseSettings):
    model_config = SettingsConfigDict(env_file=ROOT / ".env", extra="ignore")

    spreadsheet_id_hpmp: str = Field(pattern=r"^[A-Za-z0-9_-]{20,}$")
    google_application_credentials_hpmp: Path
    # Equipment spreadsheet (calibration, Tera Ditmet). Optional until those pages are used.
    spreadsheet_id_alat: str | None = Field(default=None, pattern=r"^[A-Za-z0-9_-]{20,}$")
    google_application_credentials_alat: Path | None = None  # falls back to the HPMP key
    cookie_secure: bool = False  # set true when served over HTTPS
    cache_ttl_seconds: int = Field(default=300, ge=10)
    request_timeout_seconds: int = Field(default=20, ge=1)

    def source(self, name: str) -> tuple[str, Path]:
        """Spreadsheet ID and key file for 'hpmp' or 'alat'."""
        if name == "hpmp":
            return self.spreadsheet_id_hpmp, self.google_application_credentials_hpmp
        if name == "alat" and self.spreadsheet_id_alat:
            return (self.spreadsheet_id_alat,
                    self.google_application_credentials_alat or self.google_application_credentials_hpmp)
        raise ValueError(f"The '{name}' spreadsheet is not configured.")


@lru_cache
def get_settings() -> Settings:
    return Settings()
