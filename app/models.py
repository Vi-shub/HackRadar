from __future__ import annotations

from typing import Literal
from pydantic import BaseModel, Field, field_validator


OpportunityCategory = Literal[
    "Hackathons",
    "AI evaluation / RL environments",
    "Open-source bounties",
    "Paid fellowships and grants",
    "AI infrastructure contracts",
    "Bug bounties and security research",
    "Research grants and developer programs",
]


class EvidenceExtraction(BaseModel):
    is_opportunity: bool = False
    title: str = ""
    organizer: str = "Unknown"
    category: OpportunityCategory
    summary: str = ""
    application_open: bool = False
    rolling_applications: bool = False
    deadline: str | None = None  # YYYY-MM-DD only; null if not explicitly stated.
    professionals_eligible: Literal["yes", "no", "unknown"] = "unknown"
    india_eligible: Literal["yes", "no", "unknown"] = "unknown"
    remote_mode: Literal["remote", "onsite", "hybrid", "unknown"] = "unknown"
    event_location: str = "unknown"
    worldwide_remote: bool = False
    payout_kind: Literal[
        "cash_prize", "stipend", "bounty", "contract", "grant", "paid_internship",
        "salary", "other_paid", "credits_only", "hardware_only", "unpaid", "unknown"
    ] = "unknown"
    payout_text: str | None = None
    payout_scope: Literal["individual", "team", "project", "employment", "unknown"] = "unknown"
    application_url: str | None = None
    evidence: dict[str, str] = Field(default_factory=dict)
    fit_score: int = Field(default=50, ge=0, le=100)
    fit_tags: list[str] = Field(default_factory=list)

    @field_validator("title", "summary", "event_location", mode="before")
    @classmethod
    def _blank_text(cls, value: object) -> str:
        if value is None:
            return ""
        return str(value)

    @field_validator("organizer", mode="before")
    @classmethod
    def _blank_organizer(cls, value: object) -> str:
        if value is None or not str(value).strip():
            return "Unknown"
        return str(value)

    @field_validator("evidence", mode="before")
    @classmethod
    def _drop_empty_quotes(cls, value: object) -> dict[str, str]:
        if not isinstance(value, dict):
            return {}
        return {
            str(key): item
            for key, item in value.items()
            if isinstance(item, str) and item.strip()
        }


class VerifiedOpportunity(BaseModel):
    title: str
    organizer: str
    category: OpportunityCategory
    summary: str
    payout_text: str
    payout_kind: str
    payout_scope: str
    deadline: str | None
    rolling_applications: bool
    professionals_eligible: bool
    india_eligible: bool
    remote_mode: str
    event_location: str
    worldwide_remote: bool
    source_url: str
    application_url: str
    canonical_url: str
    fit_score: int
    fit_tags: list[str]
    evidence: dict[str, str]
    verification_status: str = "verified"
