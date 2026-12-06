from __future__ import annotations

import json
import logging
from datetime import datetime
from zoneinfo import ZoneInfo

from twilio.rest import Client

from app.config import Settings

logger = logging.getLogger(__name__)


def format_opportunity(item: dict, index: int) -> str:
    deadline = item.get("deadline") or ("Rolling" if item.get("rolling_applications") else "Not stated")
    if item.get("remote_mode") == "remote" and item.get("worldwide_remote"):
        location = "Global remote"
    else:
        location = item.get("event_location") or ("India eligible" if item.get("india_eligible") else "Location not stated")
    scope = item.get("payout_scope", "unknown")
    scope_label = {"project": "project funding", "team": "team prize", "employment": "employment", "individual": "individual payout"}.get(scope, "payout")
    return (
        f"{index}. {item.get('title', 'Opportunity')}\n"
        f"{item.get('payout_text', 'Paid opportunity')} ({scope_label}) | Deadline: {deadline} | {location}\n"
        f"Apply: {item.get('application_url', '')}"
    )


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
            block = f"{index}. {title}\n{item.get('payout_text', 'Paid opportunity')} | Deadline: {deadline}\nApply: {item.get('application_url', '')}"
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


class WhatsAppSender:
    def __init__(self, settings: Settings):
        settings.require_twilio()
        self.settings = settings
        self.client = Client(settings.twilio_account_sid, settings.twilio_auth_token)

    def send_digest(self, slot: str, items: list[dict]) -> list[str]:
        chunks = split_digest(items, self.settings.template_variable_max_chars)
        today = datetime.now(ZoneInfo(self.settings.timezone)).strftime("%d %b %Y")
        message_sids: list[str] = []

        for part, chunk in enumerate(chunks, start=1):
            slot_label = f"{today} {slot} ({part}/{len(chunks)})"
            variables = {
                "1": slot_label,
                "2": f"{len(items)} new matches",
                "3": chunk,
            }
            message = self.client.messages.create(
                from_=self.settings.twilio_whatsapp_from,
                to=self.settings.twilio_whatsapp_to,
                content_sid=self.settings.twilio_content_sid,
                content_variables=json.dumps(variables, ensure_ascii=False),
            )
            message_sids.append(message.sid)
            logger.info("Sent WhatsApp template part %s/%s; Twilio SID=%s", part, len(chunks), message.sid)
        return message_sids
