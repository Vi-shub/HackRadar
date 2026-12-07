from datetime import datetime
from zoneinfo import ZoneInfo

import pytest

from app.cli import determine_slot
from app.config import Settings, normalize_whatsapp_address
from app.verify import _assert_public_https, parse_model_json


def test_supabase_secret_key_replaces_the_old_service_role_name():
    current = Settings(_env_file=None, supabase_secret_key="sb_secret_real", supabase_service_role_key="eyJlegacy")
    legacy = Settings(_env_file=None, supabase_secret_key="", supabase_service_role_key="eyJlegacy")
    publishable = Settings(_env_file=None, supabase_secret_key="sb_publishable_real")
    assert current.supabase_key() == "sb_secret_real"
    assert legacy.supabase_key() == "eyJlegacy"
    assert "SUPABASE_SECRET_KEY" in publishable.missing_discovery()


def test_gemini_fallback_models_follow_the_primary():
    settings = Settings(
        _env_file=None,
        gemini_model="gemini-3.5-flash-lite",
        gemini_fallback_models="gemini-3.1-flash-lite, gemini-3.5-flash-lite, gemini-2.5-flash-lite",
    )
    assert settings.gemini_models() == [
        "gemini-3.5-flash-lite",
        "gemini-3.1-flash-lite",
        "gemini-2.5-flash-lite",
    ]


def test_gmail_app_password_ignores_spaces():
    settings = Settings(_env_file=None, gmail_app_password="abcd efgh ijkl mnop")
    assert settings.gmail_password() == "abcdefghijklmnop"


def test_indian_mobile_becomes_whatsapp_e164():
    assert normalize_whatsapp_address("9876543210") == "whatsapp:+919876543210"
    assert normalize_whatsapp_address("whatsapp:+14155238886") == "whatsapp:+14155238886"
    assert normalize_whatsapp_address("+91 98765 43210") == "whatsapp:+919876543210"


def test_auto_slot_follows_india_clock():
    zone = ZoneInfo("Asia/Kolkata")
    morning = datetime(2026, 12, 7, 9, 0, tzinfo=zone)
    afternoon = datetime(2026, 12, 7, 15, 0, tzinfo=zone)
    night = datetime(2026, 12, 7, 21, 0, tzinfo=zone)
    assert determine_slot("auto", "Asia/Kolkata", morning) == ("morning", "2026-12-07:morning")
    assert determine_slot("auto", "Asia/Kolkata", afternoon) == ("afternoon", "2026-12-07:afternoon")
    assert determine_slot("auto", "Asia/Kolkata", night) == ("night", "2026-12-07:night")
    assert determine_slot("evening", "Asia/Kolkata", morning) == ("night", "2026-12-07:night")


def test_gemini_json_accepts_a_fenced_object():
    payload = parse_model_json('```json\n{"is_opportunity": false}\n```')
    assert payload == {"is_opportunity": False}


def test_fetcher_rejects_local_and_non_https_urls():
    with pytest.raises(ValueError):
        _assert_public_https("https://localhost/admin")
    with pytest.raises(ValueError):
        _assert_public_https("http://example.com/apply")
    with pytest.raises(ValueError):
        _assert_public_https("https://169.254.169.254/latest")
