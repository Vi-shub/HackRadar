from __future__ import annotations

import logging
from datetime import datetime, timedelta, timezone
from typing import Iterable

from supabase import Client, create_client

from app.config import Settings
from app.models import VerifiedOpportunity

logger = logging.getLogger(__name__)


def utc_now_iso() -> str:
    return datetime.now(timezone.utc).isoformat()


class OpportunityStore:
    def __init__(self, settings: Settings):
        self.client: Client = create_client(settings.supabase_url, settings.supabase_key())

    def save_verified(self, opportunities: Iterable[VerifiedOpportunity]) -> int:
        rows = []
        for item in opportunities:
            rows.append(item.model_dump())
        if not rows:
            return 0
        # canonical_url has a UNIQUE constraint. Existing rows are intentionally not overwritten,
        # so an already delivered opportunity is not accidentally made "new" again.
        response = self.client.table("opportunities").upsert(
            rows, on_conflict="canonical_url", ignore_duplicates=True
        ).execute()
        return len(response.data or [])

    def list_unsent(self, limit: int) -> list[dict]:
        response = (
            self.client.table("opportunities")
            .select("*")
            .is_("sent_at", "null")
            .order("fit_score", desc=True)
            .order("created_at", desc=True)
            .limit(limit)
            .execute()
        )
        return response.data or []

    def list_sent(self, limit: int) -> list[dict]:
        response = (
            self.client.table("opportunities")
            .select("*")
            .not_.is_("sent_at", "null")
            .order("sent_at", desc=True)
            .limit(limit)
            .execute()
        )
        return response.data or []

    def mark_sent(self, opportunity_ids: list[str]) -> None:
        if not opportunity_ids:
            return
        self.client.table("opportunities").update({"sent_at": utc_now_iso()}).in_("id", opportunity_ids).execute()

    def claim_run(self, run_key: str, stale_after_minutes: int = 45) -> bool:
        """Simple lease to reduce duplicate sends when Cloud Scheduler retries a run."""
        response = self.client.table("notification_runs").select("*").eq("run_key", run_key).limit(1).execute()
        rows = response.data or []
        if not rows:
            try:
                self.client.table("notification_runs").insert({
                    "run_key": run_key,
                    "status": "running",
                    "started_at": utc_now_iso(),
                }).execute()
                return True
            except Exception:
                # A concurrent invocation may have claimed this key.
                return False

        row = rows[0]
        if row.get("status") == "completed":
            logger.info("Run %s is already completed; skipping duplicate invocation", run_key)
            return False
        started_at = row.get("started_at")
        stale = True
        if started_at:
            try:
                started = datetime.fromisoformat(started_at.replace("Z", "+00:00"))
                stale = datetime.now(timezone.utc) - started > timedelta(minutes=stale_after_minutes)
            except ValueError:
                stale = True
        if row.get("status") == "running" and not stale:
            logger.info("Run %s is already in progress; skipping duplicate invocation", run_key)
            return False
        self.client.table("notification_runs").update({
            "status": "running",
            "started_at": utc_now_iso(),
            "completed_at": None,
            "error": None,
        }).eq("run_key", run_key).execute()
        return True

    def complete_run(self, run_key: str, sent_count: int, message_sids: list[str]) -> None:
        self.client.table("notification_runs").update({
            "status": "completed",
            "completed_at": utc_now_iso(),
            "sent_count": sent_count,
            "message_sids": message_sids,
            "error": None,
        }).eq("run_key", run_key).execute()

    def fail_run(self, run_key: str, error: str) -> None:
        self.client.table("notification_runs").update({
            "status": "failed",
            "error": error[:2000],
        }).eq("run_key", run_key).execute()

    def set_subscriber_opt_in(self, phone: str, opted_in: bool) -> None:
        self.client.table("subscribers").upsert({
            "phone_number": phone,
            "opted_in": opted_in,
            "opted_in_at": utc_now_iso() if opted_in else None,
            "opted_out_at": None if opted_in else utc_now_iso(),
        }, on_conflict="phone_number").execute()

    def is_subscriber_opted_in(self, phone: str) -> bool:
        response = self.client.table("subscribers").select("opted_in").eq("phone_number", phone).limit(1).execute()
        rows = response.data or []
        return bool(rows and rows[0].get("opted_in"))
