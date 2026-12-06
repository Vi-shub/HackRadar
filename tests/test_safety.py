from datetime import datetime
from zoneinfo import ZoneInfo

import pytest

from app.cli import determine_slot
from app.config import normalize_whatsapp_address
from app.verify import _assert_public_https, parse_model_json


def test_indian_mobile_becomes_whatsapp_e164():
    assert normalize_whatsapp_address("9876543210") == "whatsapp:+919876543210"
    assert normalize_whatsapp_address("whatsapp:+14155238886") == "whatsapp:+14155238886"
    assert normalize_whatsapp_address("+91 98765 43210") == "whatsapp:+919876543210"


def test_auto_slot_follows_india_clock():
    morning = datetime(2026, 12, 7, 9, 0, tzinfo=ZoneInfo("Asia/Kolkata"))
    evening = datetime(2026, 12, 7, 19, 0, tzinfo=ZoneInfo("Asia/Kolkata"))
    assert determine_slot("auto", "Asia/Kolkata", morning) == ("morning", "2026-12-07:morning")
    assert determine_slot("auto", "Asia/Kolkata", evening) == ("evening", "2026-12-07:evening")
    assert determine_slot("evening", "Asia/Kolkata", morning) == ("evening", "2026-12-07:evening")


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
