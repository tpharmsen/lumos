"""All configuration comes from the environment and is validated once at startup."""

from functools import lru_cache
from ipaddress import IPv4Network
from pathlib import Path
from typing import Self
from zoneinfo import ZoneInfo

from pydantic import Field, SecretStr, field_validator, model_validator
from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    model_config = SettingsConfigDict(env_prefix="LUMOS_", extra="ignore", env_ignore_empty=True)

    # Auth
    password_hash: SecretStr
    session_secret: SecretStr = Field(min_length=32)
    session_ttl_seconds: int = Field(default=30 * 24 * 60 * 60, gt=0)
    cookie_secure: bool = True
    # Browser-visible origin. Leave unset when the app is opened on more than one
    # address; the Origin header is then compared with the Host header.
    public_origin: str | None = None

    data_dir: Path = Path("/data")

    # The home network that is searched for lamps, e.g. 192.168.1.0/24.
    lan_subnet: IPv4Network
    wiz_port: int = 38899
    scan_interval_seconds: int = Field(default=300, gt=0)

    # Schedules
    timezone: str = "Europe/Amsterdam"
    latitude: float | None = Field(default=None, ge=-90, le=90)
    longitude: float | None = Field(default=None, ge=-180, le=180)

    frontend_dir: Path | None = None
    log_level: str = "INFO"

    @field_validator("lan_subnet")
    @classmethod
    def _small_subnet(cls, value: IPv4Network) -> IPv4Network:
        if value.prefixlen < 22:
            raise ValueError("LUMOS_LAN_SUBNET must be /22 or smaller; every address is tried")
        return value

    @field_validator("public_origin")
    @classmethod
    def _strip_slash(cls, value: str | None) -> str | None:
        return value.rstrip("/") or None if value else None

    @field_validator("timezone")
    @classmethod
    def _known_timezone(cls, value: str) -> str:
        try:
            ZoneInfo(value)
        except (KeyError, ValueError) as exc:
            raise ValueError(f"Unknown time zone {value!r}") from exc
        return value

    @model_validator(mode="after")
    def _location_is_complete(self) -> Self:
        if (self.latitude is None) != (self.longitude is None):
            raise ValueError("Set both LUMOS_LATITUDE and LUMOS_LONGITUDE, or neither")
        return self

    @property
    def database_path(self) -> Path:
        return self.data_dir / "lumos.db"


@lru_cache
def get_settings() -> Settings:
    return Settings()  # type: ignore[call-arg]  # values come from the environment
