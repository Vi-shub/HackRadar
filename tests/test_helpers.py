from app.verify import canonicalize_url, normalize_text
from app.whatsapp import fill_digest, split_digest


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


def test_fill_digest_keeps_new_items_and_pads_with_repeats():
    unsent = [{"id": "new-1", "title": "New role"}]
    previous = [
        {"id": "old-1", "title": "Old role"},
        {"id": "new-1", "title": "New role again"},
    ]
    digest = fill_digest(unsent, previous, 10)
    assert [item["id"] for item in digest] == ["new-1", "old-1"]
    assert digest[0]["repeat"] is False
    assert digest[1]["repeat"] is True
    assert "Sent before" in split_digest(digest, 850)[0]


def test_empty_digest_still_produces_informative_template_text():
    chunks = split_digest([], 850)
    assert len(chunks) == 1
    assert "No new verified opportunities" in chunks[0]
