from app.verify import canonicalize_url, normalize_text
from app.whatsapp import split_digest


def test_canonicalize_url_removes_tracking_parameters():
    actual = canonicalize_url("https://Example.com/Path/?utm_source=x&id=7&fbclid=abc#section")
    assert actual == "https://example.com/Path?id=7"


def test_normalize_text_collapses_whitespace_and_case():
    assert normalize_text("  Applications ARE\n OPEN ") == "applications are open"


def test_split_digest_keeps_each_item_and_respects_limit():
    items = [
        {
            "title": f"Opportunity {index}",
            "payout_text": "$500 cash prize",
            "deadline": "2027-01-10",
            "india_eligible": True,
            "application_url": f"https://example.com/apply/{index}",
        }
        for index in range(1, 6)
    ]
    chunks = split_digest(items, 170)
    assert len(chunks) > 1
    assert sum(chunk.count("Apply:") for chunk in chunks) == 5
    assert all(len(chunk) <= 170 for chunk in chunks)


def test_empty_digest_still_produces_informative_template_text():
    chunks = split_digest([], 850)
    assert len(chunks) == 1
    assert "No new verified opportunities" in chunks[0]
