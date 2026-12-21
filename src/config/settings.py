"""Application configuration, environment loading, and pricing defaults."""

from __future__ import annotations

import json
from pathlib import Path
from typing import Any

from dotenv import load_dotenv
from pydantic import Field
from pydantic_settings import BaseSettings, SettingsConfigDict

from src.core.models import PricingConfig
from src.core.security import LocalCredentialStore

PROJECT_ROOT = Path(__file__).resolve().parents[2]
load_dotenv(PROJECT_ROOT / ".env", override=False)


class AppSettings(BaseSettings):
    """Runtime settings loaded from environment variables / .env file."""

    model_config = SettingsConfigDict(
        env_file=str(PROJECT_ROOT / ".env"),
        env_file_encoding="utf-8",
        extra="ignore",
    )

    app_env: str = "development"
    app_log_level: str = "INFO"
    default_country_code: str = "IN"

    database_url: str = "sqlite:///./data/wa_automation.db"
    session_dir: str = "./sessions/whatsapp_web"
    log_file: str = "./data/logs/app.log"
    credentials_file: str = "./data/credentials.enc"
    encryption_key_file: str = "./data/.secret.key"

    # Mode A: Official Meta WhatsApp Cloud API
    meta_access_token: str = Field(default="")
    meta_phone_number_id: str = Field(default="")
    meta_waba_id: str = Field(default="")
    meta_graph_api_version: str = Field(default="v27.0")
    meta_app_secret: str = Field(default="")
    meta_webhook_verify_token: str = Field(default="")
    meta_request_timeout_seconds: int = 20

    webhook_host: str = "127.0.0.1"
    webhook_port: int = 8080

    # Mode B: Playwright WhatsApp Web
    playwright_headless: bool = False
    playwright_slow_mo_ms: int = 0
    playwright_login_timeout_seconds: int = 120
    playwright_action_timeout_seconds: int = 30
    playwright_per_message_delay_seconds: float = 3.0

    # Cost defaults
    pricing_default_country: str = "IN"
    pricing_gst_rate: float = 0.18
    pricing_bsp_markup_per_message: float = 0.0
    pricing_bsp_platform_fee_monthly: float = 0.0

    def resolve_path(self, raw: str) -> Path:
        p = Path(raw)
        return p if p.is_absolute() else (PROJECT_ROOT / p).resolve()

    @property
    def resolved_session_dir(self) -> Path:
        return self.resolve_path(self.session_dir)

    @property
    def resolved_log_file(self) -> Path:
        return self.resolve_path(self.log_file)

    @property
    def resolved_credentials_file(self) -> Path:
        return self.resolve_path(self.credentials_file)

    @property
    def resolved_encryption_key_file(self) -> Path:
        return self.resolve_path(self.encryption_key_file)

    @property
    def resolved_database_url(self) -> str:
        if self.database_url.startswith("sqlite:///./"):
            rel = self.database_url.replace("sqlite:///./", "", 1)
            return f"sqlite:///{(PROJECT_ROOT / rel).resolve()}"
        return self.database_url

    def get_credential_store(self) -> LocalCredentialStore:
        return LocalCredentialStore(
            self.resolved_credentials_file, self.resolved_encryption_key_file
        )

    def get_effective_meta_credentials(self) -> dict[str, str]:
        """Merge encrypted local credential store over .env defaults."""
        stored = self.get_credential_store().load()
        return {
            "access_token": stored.get("access_token") or self.meta_access_token,
            "phone_number_id": stored.get("phone_number_id") or self.meta_phone_number_id,
            "waba_id": stored.get("waba_id") or self.meta_waba_id,
            "graph_api_version": (
                stored.get("graph_api_version") or self.meta_graph_api_version or "v27.0"
            ),
            "app_secret": stored.get("app_secret") or self.meta_app_secret,
            "webhook_verify_token": (
                stored.get("webhook_verify_token") or self.meta_webhook_verify_token
            ),
        }

    def save_meta_credentials(self, creds: dict[str, Any]) -> None:
        clean = {k: str(v).strip() for k, v in creds.items() if v is not None}
        self.get_credential_store().save(clean)


def load_default_pricing() -> PricingConfig:
    """Load verified default India Meta pricing from src/config/pricing_defaults.json."""
    pricing_path = Path(__file__).resolve().parent / "pricing_defaults.json"
    raw = json.loads(pricing_path.read_text(encoding="utf-8"))
    return PricingConfig(
        country=raw["country"],
        country_name=raw["country_name"],
        currency=raw["currency"],
        currency_symbol=raw["currency_symbol"],
        effective_date=raw["effective_date"],
        verified_date=raw["verified_date"],
        billing_model=raw["billing_model"],
        source_url=raw["source_url"],
        notes=raw.get("notes", ""),
        marketing_rate=float(raw["rates"]["marketing"]),
        utility_rate=float(raw["rates"]["utility"]),
        authentication_rate=float(raw["rates"]["authentication"]),
        service_rate=float(raw["rates"]["service"]),
        free_service_messages_per_month=int(
            raw["free_allowances"]["service_messages_per_month_per_number"]
        ),
        gst_rate=float(raw["taxes"]["gst_rate"]),
        bsp_markup_per_message=float(raw["provider_fees"]["bsp_markup_per_message"]),
        bsp_monthly_platform_fee=float(raw["provider_fees"]["bsp_monthly_platform_fee"]),
        utility_volume_tiers=raw.get("volume_tiers", {}).get("utility", []),
    )


def get_settings() -> AppSettings:
    return AppSettings()
