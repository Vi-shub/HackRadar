from __future__ import annotations

import re
from functools import lru_cache

from pydantic import Field, field_validator
from pydantic_settings import BaseSettings, SettingsConfigDict


def _blank(value: str) -> bool:
    text = (value or "").strip().lower()
    if not text:
        return True
    markers = ("replace-me", "your-project", "xxxxxxxx", "example.com", "sb_publishable_")
    return any(marker in text for marker in markers)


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
    gemini_fallback_models: str = "gemini-3.1-flash-lite,gemini-2.5-flash-lite"

    supabase_url: str = ""
    supabase_secret_key: str = ""
    supabase_service_role_key: str = ""

    gmail_address: str = ""
    gmail_app_password: str = ""
    mail_to: str = ""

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
            "SUPABASE_SECRET_KEY": self.supabase_key(),
        }.items() if _blank(value)]

    def missing_mail(self) -> list[str]:
        missing = []
        if _blank(self.gmail_address) or "@" not in self.gmail_address:
            missing.append("GMAIL_ADDRESS")
        if _blank(self.gmail_password()):
            missing.append("GMAIL_APP_PASSWORD")
        if self.mail_to and "@" not in self.mail_to:
            missing.append("MAIL_TO")
        return missing

    def gemini_models(self) -> list[str]:
        """Primary model, then other free models on the same API key."""
        names: list[str] = []
        for part in [self.gemini_model, *(self.gemini_fallback_models or "").split(",")]:
            name = part.strip()
            if name and name not in names:
                names.append(name)
        return names or ["gemini-3.5-flash-lite"]

    def gmail_password(self) -> str:
        return re.sub(r"\s+", "", self.gmail_app_password or "")

    def require_discovery(self) -> None:
        missing = self.missing_discovery()
        if missing:
            raise RuntimeError("Missing required discovery configuration: " + ", ".join(missing))

    def require_mail(self) -> None:
        missing = self.missing_mail()
        if missing:
            raise RuntimeError("Missing Gmail configuration: " + ", ".join(missing))

    def supabase_key(self) -> str:
        """Secret key (sb_secret_...) or the older service_role key."""
        if not _blank(self.supabase_secret_key):
            return self.supabase_secret_key.strip()
        return self.supabase_service_role_key.strip()

    def require_recipient(self) -> None:
        if not self.twilio_whatsapp_to.startswith("whatsapp:+"):
            raise RuntimeError(
                "Set TWILIO_WHATSAPP_TO to your WhatsApp number, for example whatsapp:+919876543210"
            )


@lru_cache(maxsize=1)
def get_settings() -> Settings:
    return Settings()
