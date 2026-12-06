from __future__ import annotations

import logging

from fastapi import FastAPI, Header, HTTPException, Request, Response
from twilio.request_validator import RequestValidator

from app.config import get_settings
from app.db import OpportunityStore

logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)
app = FastAPI(title="Opportunity Bot WhatsApp Webhook", version="1.0.0")

STOP_WORDS = {"stop", "stopall", "unsubscribe", "cancel", "end", "quit"}
START_WORDS = {"start", "unstop"}


@app.get("/healthz")
def healthz() -> dict[str, str]:
    return {"status": "ok"}


@app.post("/twilio/whatsapp")
async def inbound_whatsapp(
    request: Request,
    x_twilio_signature: str | None = Header(default=None),
) -> Response:
    settings = get_settings()
    if not settings.twilio_auth_token or not settings.supabase_url or not settings.supabase_service_role_key:
        raise HTTPException(status_code=500, detail="Webhook is not configured")
    if not x_twilio_signature:
        raise HTTPException(status_code=403, detail="Missing Twilio signature")

    form = await request.form()
    params = {key: str(value) for key, value in form.items()}
    validation_url = settings.public_webhook_url or str(request.url)
    validator = RequestValidator(settings.twilio_auth_token)
    if not validator.validate(validation_url, params, x_twilio_signature):
        raise HTTPException(status_code=403, detail="Invalid Twilio signature")

    sender = params.get("From", "").strip()
    body = params.get("Body", "").strip().lower()
    if not sender.startswith("whatsapp:+"):
        raise HTTPException(status_code=400, detail="Expected a WhatsApp sender")

    store = OpportunityStore(settings)
    if body in STOP_WORDS:
        store.set_subscriber_opt_in(sender, False)
        logger.info("Opt-out recorded for %s", sender)
    elif body in START_WORDS:
        # START is an explicit re-subscription command from the user's WhatsApp account.
        store.set_subscriber_opt_in(sender, True)
        logger.info("Opt-in recorded for %s", sender)

    # Twilio expects a valid TwiML response. Configure an optional auto-reply in the Console.
    return Response(content="<Response></Response>", media_type="application/xml")
