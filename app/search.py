from __future__ import annotations

import logging
import time
from datetime import datetime
from zoneinfo import ZoneInfo

import httpx

from app.config import Settings

logger = logging.getLogger(__name__)

SEARCH_QUERIES: dict[str, str] = {
    "Hackathons": (
        "hackathon with cash prizes registration open working professionals developers "
        "India OR worldwide remote official rules"
    ),
    "AI evaluation / RL environments": (
        "paid AI coding agent evaluation reinforcement learning environment benchmark "
        "task author software engineer remote India contractor application"
    ),
    "Open-source bounties": (
        "paid open source GitHub issue bounty Kubernetes eBPF Linux Rust Go maintainer "
        "official bounty active"
    ),
    "Paid fellowships and grants": (
        "paid software engineering fellowship open source developer grant stipend "
        "individual applications open worldwide India"
    ),
    "AI infrastructure contracts": (
        "part time contract AI infrastructure engineer GPU Kubernetes inference serving "
        "vLLM SGLang remote India freelance"
    ),
    "Bug bounties and security research": (
        "security research bug bounty program cloud Kubernetes container Linux AI "
        "open scope rewards researcher official"
    ),
    "Research grants and developer programs": (
        "research grant developer program funding AI infrastructure distributed systems "
        "open source individual applications open 2026 2027"
    ),
}


class TavilySearch:
    def __init__(self, settings: Settings):
        self.settings = settings
        self.client = httpx.Client(timeout=35.0)

    def search_all(self) -> list[dict]:
        now = datetime.now(ZoneInfo(self.settings.timezone))
        date_context = f"Current date {now.date().isoformat()}; upcoming {now.year} and {now.year + 1}."
        all_results: list[dict] = []
        successful_queries = 0

        for category, base_query in SEARCH_QUERIES.items():
            query = f"{base_query}. {date_context} Prioritize active application pages and official organizer sources."
            try:
                payload_json = {
                    "api_key": self.settings.tavily_api_key,
                    "query": query,
                    "topic": "general",
                    "search_depth": self.settings.tavily_search_depth,
                        "max_results": max(self.settings.tavily_max_results_per_query, 8),
                    "include_raw_content": False,
                    "include_answer": False,
                }
                response = self._post_search(payload_json)
                response.raise_for_status()
                payload = response.json()
                successful_queries += 1
                for item in payload.get("results", []):
                    url = item.get("url")
                    if not url:
                        continue
                    all_results.append({
                        "category": category,
                        "title": item.get("title") or "Untitled result",
                        "url": url,
                        "content": item.get("content") or "",
                        "raw_content": item.get("raw_content") or "",
                        "published_date": item.get("published_date"),
                        "score": item.get("score", 0),
                    })
            except httpx.HTTPError as exc:
                status = getattr(getattr(exc, "response", None), "status_code", None)
                logger.warning("Tavily search failed for %s: %s status=%s", category, exc.__class__.__name__, status)

        if successful_queries == 0:
            raise RuntimeError("All Tavily category searches failed; refusing to send an empty digest")
        return all_results

    def _post_search(self, payload: dict) -> httpx.Response:
        headers = {
            "Authorization": f"Bearer {self.settings.tavily_api_key}",
            "Content-Type": "application/json",
        }
        response = self.client.post("https://api.tavily.com/search", headers=headers, json=payload)
        if response.status_code in {429, 500, 502, 503}:
            time.sleep(2)
            response = self.client.post("https://api.tavily.com/search", headers=headers, json=payload)
        return response

    def close(self) -> None:
        self.client.close()
