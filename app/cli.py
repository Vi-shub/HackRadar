from __future__ import annotations

import argparse
import logging
from datetime import datetime
from zoneinfo import ZoneInfo

from app.config import get_settings
from app.db import OpportunityStore
from app.mailer import EmailSender
from app.search import TavilySearch
from app.verify import OpportunityVerifier, canonicalize_url
from app.whatsapp import fill_digest, split_digest


def determine_slot(requested: str, timezone_name: str, now: datetime | None = None) -> tuple[str, str]:
    moment = now or datetime.now(ZoneInfo(timezone_name))
    if requested == "auto":
        if moment.hour < 12:
            slot = "morning"
        elif moment.hour < 18:
            slot = "afternoon"
        else:
            slot = "night"
    elif requested == "evening":
        slot = "night"
    else:
        slot = requested
    return slot, f"{moment.date().isoformat()}:{slot}"


def report_config(settings) -> int:
    discovery = settings.missing_discovery()
    mail = settings.missing_mail()
    logger = logging.getLogger("opportunity_bot")
    logger.info(
        "DRY_RUN=%s timezone=%s models=%s",
        settings.dry_run,
        settings.timezone,
        ", ".join(settings.gemini_models()),
    )
    if discovery:
        logger.error("Discovery is not ready. Missing: %s", ", ".join(discovery))
    else:
        logger.info("Discovery configuration is present")
    if mail:
        logger.error("Gmail send is not ready. Missing: %s", ", ".join(mail))
    else:
        logger.info("Gmail configuration is present")
    return 1 if discovery or mail else 0


def configure_logging(level: str) -> None:
    logging.basicConfig(
        level=getattr(logging, level.upper(), logging.INFO),
        format="%(asctime)s %(levelname)s %(name)s %(message)s",
    )


def main() -> int:
    parser = argparse.ArgumentParser(description="Discover and WhatsApp verified developer opportunities")
    parser.add_argument("--slot", choices=["morning", "afternoon", "night", "evening", "auto"], default=None)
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
        previous = store.list_sent(settings.digest_max_items) if len(unsent) < settings.digest_max_items else []
        digest = fill_digest(unsent, previous, settings.digest_max_items)
        new_count = sum(1 for item in digest if not item.get("repeat"))
        logger.info(
            "Digest contains %d opportunities (%d new, %d sent before)",
            len(digest),
            new_count,
            len(digest) - new_count,
        )
        preview_chunks = split_digest(digest, settings.template_variable_max_chars)
        for index, chunk in enumerate(preview_chunks, start=1):
            logger.info("Digest preview part %d/%d:\n%s", index, len(preview_chunks), chunk)

        if settings.dry_run:
            logger.warning("DRY_RUN=true: no email sent and no opportunities marked as delivered")
            return 0
        if not digest:
            logger.info("No saved opportunities. No email sent.")
            store.complete_run(run_key, 0, [])
            return 0

        sender = EmailSender(settings)
        sids = sender.send_digest(slot, digest)
        store.mark_sent([item["id"] for item in digest if not item.get("repeat")])
        store.complete_run(run_key, len(digest), sids)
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
    seen_urls: set[str] = set()
    by_category: dict[str, list[dict]] = {}
    for result in results:
        canonical = canonicalize_url(result["url"])
        if canonical in seen_urls:
            continue
        seen_urls.add(canonical)
        by_category.setdefault(result["category"], []).append(result)

    # Spread pages across categories, then keep going until 10 are verified.
    ordered: list[dict] = []
    category_names = list(by_category)
    while any(by_category.values()):
        for name in category_names:
            bucket = by_category.get(name) or []
            if bucket:
                ordered.append(bucket.pop(0))

    verifier = OpportunityVerifier(settings)
    verified = []
    seen_verified: set[str] = set()
    page_budget = 40
    for result in ordered[:page_budget]:
        if len(verified) >= settings.digest_max_items:
            break
        item = verifier.verify_result(result)
        if not item or item.canonical_url in seen_verified:
            continue
        seen_verified.add(item.canonical_url)
        verified.append(item)
        logger.info("Verified %d/%d: %s (%s)", len(verified), settings.digest_max_items, item.title, item.category)
    return verified


if __name__ == "__main__":
    raise SystemExit(main())
