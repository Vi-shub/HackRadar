from __future__ import annotations


def format_opportunity(item: dict, index: int) -> str:
    deadline = item.get("deadline") or ("Rolling" if item.get("rolling_applications") else "Not stated")
    if item.get("remote_mode") == "remote" and item.get("worldwide_remote"):
        location = "Global remote"
    else:
        location = item.get("event_location") or ("India eligible" if item.get("india_eligible") else "Location not stated")
    scope = item.get("payout_scope", "unknown")
    scope_label = {"project": "project funding", "team": "team prize", "employment": "employment", "individual": "individual payout"}.get(scope, "payout")
    repeat = " | Sent before" if item.get("repeat") else ""
    return (
        f"{index}. {item.get('title', 'Opportunity')}\n"
        f"{item.get('payout_text', 'Paid opportunity')} ({scope_label}) | Deadline: {deadline} | {location}{repeat}\n"
        f"Apply: {item.get('application_url', '')}"
    )


def fill_digest(unsent: list[dict], previous: list[dict], limit: int) -> list[dict]:
    """New rows first. Older sent rows fill the list up to the limit so a mail is not empty."""
    chosen: list[dict] = []
    seen: set[str] = set()

    def take(item: dict, repeat: bool) -> None:
        key = str(item.get("id") or item.get("canonical_url") or "")
        if not key or key in seen or len(chosen) >= limit:
            return
        seen.add(key)
        row = dict(item)
        row["repeat"] = repeat
        chosen.append(row)

    for item in unsent:
        take(item, False)
    for item in previous:
        take(item, True)
    return chosen


def split_digest(items: list[dict], max_chars: int) -> list[str]:
    """Split at item boundaries so a single WhatsApp template variable stays bounded."""
    if not items:
        return ["No new verified opportunities in this search. The next search is at the next scheduled digest."]

    chunks: list[str] = []
    current: list[str] = []
    current_length = 0
    for index, item in enumerate(items, start=1):
        block = format_opportunity(item, index)
        if len(block) > max_chars:
            # Preserve title and link; shorten only the title if a URL or source field is unusually long.
            title = (item.get("title") or "Opportunity")[:100]
            deadline = item.get("deadline") or ("Rolling" if item.get("rolling_applications") else "Not stated")
            repeat = " | Sent before" if item.get("repeat") else ""
            block = f"{index}. {title}\n{item.get('payout_text', 'Paid opportunity')} | Deadline: {deadline}{repeat}\nApply: {item.get('application_url', '')}"
            block = block[:max_chars]
        added_length = len(block) + (2 if current else 0)
        if current and current_length + added_length > max_chars:
            chunks.append("\n\n".join(current))
            current = [block]
            current_length = len(block)
        else:
            current.append(block)
            current_length += added_length
    if current:
        chunks.append("\n\n".join(current))
    return chunks
