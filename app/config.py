from __future__ import annotations

import re
from functools import lru_cache

from pydantic import Field, field_validator
from pydantic_settings import BaseSettings, SettingsConfigDict


def _blank(value: str) -> bool:
    text = (value or "").strip().lower()
    if not text:
        return True
    return any(marker in text for marker in ("replace-me", "your-project", "xxxxxxxx", "example.com"))


def normalize_whatsapp_address(value: str) -> str:
    """Accept 9876543210, +919876543210, or whatsapp:+919876543210."""
    raw = (value or "").strip()
    if not raw:
        return ""
    number = raw.split(":", 1)[1] if raw.lower().startswith("whatsapp:") else raw
    number = re.sub(r"[\s()-]", "", number)
    if number.startswith("00"):
        number = "+" + number[2:]
    digits = re.sub(r"\D", "", number)
    if not digits or len(digits) < 8 or len(digits) > 15:
        return raw
    if number.startswith("+"):
        e164 = "+" + digits
    elif len(digits) == 10:
        e164 = "+91" + digits
    elif len(digits) == 12 and digits.startswith("91"):
        e164 = "+" + digits
    else:
        e164 = "+" + digits
    return f"whatsapp:{e164}"


class Settings(BaseSettings):
    model_config = SettingsConfigDict(env_file=".env", env_file_encoding="utf-8", extra="ignore")

    tavily_api_key: str = ""
    gemini_api_key: str = ""
    gemini_model: str = "gemini-3.5-flash-lite"

    supabase_url: str = ""
    supabase_service_role_key: str = ""

    twilio_account_sid: str = ""
    twilio_auth_token: str = ""
    twilio_whatsapp_from: str = ""
    twilio_whatsapp_to: str = ""
    twilio_content_sid: str = ""

    timezone: str = "Asia/Kolkata"
    digest_slot: str = "auto"
    digest_max_items: int = Field(default=10, ge=1, le=10)
    tavily_max_results_per_query: int = Field(default=5, ge=1, le=10)
    max_verify_per_category: int = Field(default=2, ge=1, le=5)
    template_variable_max_chars: int = Field(default=850, ge=300, le=950)
    dry_run: bool = True
    log_level: str = "INFO"
    public_webhook_url: str = ""
    tavily_search_depth: str = Field(default="advanced", pattern="^(basic|advanced)$")

    @field_validator("twilio_whatsapp_from", "twilio_whatsapp_to", mode="before")
    @classmethod
    def _normalize_whatsapp(cls, value: object) -> str:
        return normalize_whatsapp_address(str(value or ""))

    def missing_discovery(self) -> list[str]:
        return [name for name, value in {
            "TAVILY_API_KEY": self.tavily_api_key,
            "GEMINI_API_KEY": self.gemini_api_key,
            "SUPABASE_URL": self.supabase_url,
            "SUPABASE_SERVICE_ROLE_KEY": self.supabase_service_role_key,
        }.items() if _blank(value)]

    def missing_twilio(self) -> list[str]:
        return [name for name, value in {
            "TWILIO_ACCOUNT_SID": self.twilio_account_sid,
            "TWILIO_AUTH_TOKEN": self.twilio_auth_token,
            "TWILIO_WHATSAPP_FROM": self.twilio_whatsapp_from,
            "TWILIO_WHATSAPP_TO": self.twilio_whatsapp_to,
            "TWILIO_CONTENT_SID": self.twilio_content_sid,
        }.items() if _blank(value)]

    def require_discovery(self) -> None:
        missing = self.missing_discovery()
        if missing:
            raise RuntimeError("Missing required discovery configuration: " + ", ".join(missing))

    def require_twilio(self) -> None:
        missing = self.missing_twilio()
        if missing:
            raise RuntimeError("Missing Twilio configuration: " + ", ".join(missing))

    def require_recipient(self) -> None:
        if not self.twilio_whatsapp_to.startswith("whatsapp:+"):
            raise RuntimeError(
                "Set TWILIO_WHATSAPP_TO to your WhatsApp number, for example whatsapp:+919876543210"
            )


@lru_cache(maxsize=1)
def get_settings() -> Settings:
    return Settings()
