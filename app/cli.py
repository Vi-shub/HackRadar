from __future__ import annotations

import argparse
import logging
from datetime import datetime
from zoneinfo import ZoneInfo

from app.config import get_settings
from app.db import OpportunityStore
from app.search import TavilySearch
from app.verify import OpportunityVerifier, canonicalize_url
from app.whatsapp import WhatsAppSender, split_digest


def determine_slot(requested: str, timezone_name: str, now: datetime | None = None) -> tuple[str, str]:
    moment = now or datetime.now(ZoneInfo(timezone_name))
    if requested == "auto":
        slot = "morning" if moment.hour < 14 else "evening"
    else:
        slot = requested
    return slot, f"{moment.date().isoformat()}:{slot}"


def report_config(settings) -> int:
    discovery = settings.missing_discovery()
    twilio = settings.missing_twilio()
    logger = logging.getLogger("opportunity_bot")
    logger.info("DRY_RUN=%s timezone=%s model=%s", settings.dry_run, settings.timezone, settings.gemini_model)
    if discovery:
        logger.error("Discovery is not ready. Missing: %s", ", ".join(discovery))
    else:
        logger.info("Discovery configuration is present")
    if twilio:
        logger.error("WhatsApp send is not ready. Missing: %s", ", ".join(twilio))
    else:
        logger.info("Twilio configuration is present")
    if not settings.public_webhook_url:
        logger.warning("PUBLIC_WEBHOOK_URL is empty. WhatsApp STOP replies wait until the webhook is on the Linux server.")
    return 1 if discovery or twilio else 0


def configure_logging(level: str) -> None:
    logging.basicConfig(
        level=getattr(logging, level.upper(), logging.INFO),
        format="%(asctime)s %(levelname)s %(name)s %(message)s",
    )


def main() -> int:
    parser = argparse.ArgumentParser(description="Discover and WhatsApp verified developer opportunities")
    parser.add_argument("--slot", choices=["morning", "evening", "auto"], default=None)
    parser.add_argument("--force", action="store_true", help="Ignore an existing completed run key (use carefully)")
    parser.add_argument("--check", action="store_true", help="Report which accounts are configured, then exit")
    parser.add_argument("--subscribe", action="store_true", help="Record opt-in for TWILIO_WHATSAPP_TO, then exit")
    args = parser.parse_args()

    settings = get_settings()
    configure_logging(settings.log_level)
    logger = logging.getLogger("opportunity_bot")
    if args.check:
        return report_config(settings)

    settings.require_discovery()
    if args.subscribe:
        settings.require_recipient()
        OpportunityStore(settings).set_subscriber_opt_in(settings.twilio_whatsapp_to, True)
        logger.info("Opt-in recorded for %s", settings.twilio_whatsapp_to)
        return 0

    slot, run_key = determine_slot(args.slot or settings.digest_slot, settings.timezone)
    logger.info("Starting %s digest (%s); dry_run=%s", slot, run_key, settings.dry_run)

    store = OpportunityStore(settings)
    if not settings.dry_run:
        claimed = store.claim_run(run_key)
        if not claimed and not args.force:
            logger.info("Run was already claimed/completed; exiting")
            return 0

    try:
        verified = _discover(settings, logger)
        inserted = store.save_verified(verified)
        logger.info("Verified %d candidates; inserted %d new rows", len(verified), inserted)

        unsent = store.list_unsent(settings.digest_max_items)
        logger.info("Digest contains %d unsent opportunity/opportunities", len(unsent))
        preview_chunks = split_digest(unsent, settings.template_variable_max_chars)
        for index, chunk in enumerate(preview_chunks, start=1):
            logger.info("Digest preview part %d/%d:\n%s", index, len(preview_chunks), chunk)

        if settings.dry_run:
            logger.warning("DRY_RUN=true: no WhatsApp message sent and no opportunities marked as delivered")
            return 0

        if not store.is_subscriber_opted_in(settings.twilio_whatsapp_to):
            raise RuntimeError(
                "Recipient is not opted in. Run `python -m app.cli --subscribe` after you agree to the messages, "
                "or reply START on WhatsApp once the webhook is live."
            )
        sender = WhatsAppSender(settings)
        sids = sender.send_digest(slot, unsent)
        store.mark_sent([item["id"] for item in unsent])
        store.complete_run(run_key, len(unsent), sids)
        return 0
    except Exception as exc:
        logger.exception("Digest run failed")
        if not settings.dry_run:
            try:
                store.fail_run(run_key, str(exc))
            except Exception:
                logger.exception("Could not persist failure state")
        raise


def _discover(settings, logger) -> list:
    searcher = TavilySearch(settings)
    try:
        results = searcher.search_all()
    finally:
        searcher.close()

    results.sort(key=lambda item: float(item.get("score") or 0), reverse=True)
    per_category: dict[str, int] = {}
    seen_urls: set[str] = set()
    candidates = []
    for result in results:
        canonical = canonicalize_url(result["url"])
        category = result["category"]
        if canonical in seen_urls:
            continue
        seen_urls.add(canonical)
        if per_category.get(category, 0) >= settings.max_verify_per_category:
            continue
        per_category[category] = per_category.get(category, 0) + 1
        candidates.append(result)

    verifier = OpportunityVerifier(settings)
    verified = []
    for result in candidates:
        item = verifier.verify_result(result)
        if item:
            verified.append(item)
            logger.info("Verified: %s (%s)", item.title, item.category)

    unique_verified = {}
    for item in verified:
        existing = unique_verified.get(item.canonical_url)
        if existing is None or item.fit_score > existing.fit_score:
            unique_verified[item.canonical_url] = item
    return list(unique_verified.values())


if __name__ == "__main__":
    raise SystemExit(main())
