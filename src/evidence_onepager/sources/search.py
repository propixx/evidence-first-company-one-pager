from __future__ import annotations

from datetime import UTC, datetime
from difflib import SequenceMatcher
from urllib.parse import urlparse

from ..identity import IdentityCandidate
from ..models import EvidenceBundle, Fact, SourceRecord
from ..urls import domain_for_url, source_id_for_url, validate_public_url


EXCLUDED_OFFICIAL_DOMAINS = {
    "bloomberg.com",
    "crunchbase.com",
    "facebook.com",
    "forbes.com",
    "instagram.com",
    "linkedin.com",
    "reuters.com",
    "wikipedia.org",
    "x.com",
    "youtube.com",
}


class DDGSSource:
    def _client(self):
        from ddgs import DDGS

        return DDGS(timeout=10)

    def find_official_site(self, name: str) -> IdentityCandidate | None:
        try:
            results = list(
                self._client().text(
                    f'"{name}" official company website',
                    max_results=8,
                )
            )
        except Exception:
            return None
        ranked: list[tuple[float, dict, str]] = []
        for result in results:
            raw_url = result.get("href") or result.get("url")
            if not raw_url:
                continue
            try:
                url = validate_public_url(raw_url)
            except ValueError:
                continue
            domain = domain_for_url(url)
            if any(domain == item or domain.endswith(f".{item}") for item in EXCLUDED_OFFICIAL_DOMAINS):
                continue
            title = result.get("title", "")
            score = SequenceMatcher(None, name.casefold(), title.casefold()).ratio()
            if name.casefold() in title.casefold():
                score += 0.25
            ranked.append((score, result, url))
        if not ranked:
            return None
        ranked.sort(key=lambda item: item[0], reverse=True)
        _, result, url = ranked[0]
        return IdentityCandidate(
            name=name,
            description=result.get("body", "Official company website"),
            website=f"{urlparse(url).scheme}://{urlparse(url).netloc}/",
        )

    def collect_news(self, name: str, limit: int = 5) -> EvidenceBundle:
        try:
            results = list(self._client().news(name, max_results=limit))
        except Exception as exc:
            return EvidenceBundle(warnings=[f"Recent news search was unavailable: {exc}"])

        facts: list[Fact] = []
        sources: list[SourceRecord] = []
        seen_urls: set[str] = set()
        for index, result in enumerate(results, start=1):
            raw_url = result.get("url")
            title = " ".join(result.get("title", "").split())
            if not raw_url or not title:
                continue
            try:
                url = validate_public_url(raw_url)
            except ValueError:
                continue
            if url in seen_urls:
                continue
            seen_urls.add(url)
            source_id = source_id_for_url(url)
            publisher = result.get("source", "") or domain_for_url(url)
            date = result.get("date", "")
            value = f"{date}: {title}" if date else title
            sources.append(
                SourceRecord(
                    id=source_id,
                    title=title,
                    url=url,
                    source_type="news_search",
                    retrieved_at=datetime.now(UTC).replace(microsecond=0).isoformat(),
                    excerpt=" ".join(result.get("body", "").split())[:500],
                    publisher=publisher,
                )
            )
            facts.append(
                Fact(
                    key=f"news_{index}",
                    label="Recent headline",
                    value=value,
                    source_ids=[source_id],
                    category="news",
                )
            )
        if not facts:
            return EvidenceBundle(warnings=["No recent news links were returned."])
        return EvidenceBundle(facts=facts, sources=sources)

