"""Send the digest through a free personal Gmail account."""

from __future__ import annotations

import smtplib
from datetime import datetime
from email.message import EmailMessage
from zoneinfo import ZoneInfo

from app.config import Settings
from app.whatsapp import split_digest


def build_email(settings: Settings, slot: str, items: list[dict]) -> EmailMessage:
    settings.require_mail()
    today = datetime.now(ZoneInfo(settings.timezone)).strftime("%d %b %Y")
    chunks = split_digest(items, settings.template_variable_max_chars)
    recipient = settings.mail_to or settings.gmail_address
    message = EmailMessage()
    message["From"] = settings.gmail_address
    message["To"] = recipient
    message["Subject"] = f"HackRadar {today} {slot}"
    message.set_content("\n\n-----\n\n".join(chunks))
    return message


class EmailSender:
    def __init__(self, settings: Settings):
        self.settings = settings

    def send_digest(self, slot: str, items: list[dict]) -> list[str]:
        message = build_email(self.settings, slot, items)
        with smtplib.SMTP("smtp.gmail.com", 587, timeout=30) as smtp:
            smtp.ehlo()
            smtp.starttls()
            smtp.ehlo()
            smtp.login(self.settings.gmail_address, self.settings.gmail_password())
            smtp.send_message(message)
        return ["gmail"]
