from __future__ import annotations

import re
from datetime import UTC, datetime
from urllib.parse import urljoin, urlparse

from bs4 import BeautifulSoup

from ..http import HttpClient
from ..models import EvidenceBundle, Fact, SourceRecord
from ..urls import domain_for_url, same_domain, source_id_for_url, validate_public_url


RELEVANT_TERMS = {
    "about": 5,
    "company": 4,
    "leadership": 4,
    "products": 5,
    "product": 4,
    "services": 5,
    "solutions": 5,
    "platform": 4,
    "what-we-do": 5,
}
OFFERING_TERMS = {"products", "product", "services", "solutions", "platform", "what we do"}
REGULATOR_DOMAINS = {
    "sec.gov",
    "companieshouse.gov.uk",
    "asic.gov.au",
    "mca.gov.in",
}


class WebsiteSource:
    def __init__(self, http: HttpClient | None = None, max_pages: int = 5):
        self.http = http or HttpClient()
        self.max_pages = max_pages

    def collect(self, website: str | None) -> EvidenceBundle:
        if not website:
            return EvidenceBundle(warnings=["No official website was available to crawl."])
        try:
            root = validate_public_url(website)
        except ValueError as exc:
            return EvidenceBundle(warnings=[f"Official website URL was invalid: {exc}"])

        pages: list[tuple[str, BeautifulSoup, str]] = []
        warnings: list[str] = []
        try:
            html, final_url = self.http.get_text(root)
            pages.append((validate_public_url(final_url), BeautifulSoup(html, "html.parser"), html))
        except Exception as exc:
            return EvidenceBundle(warnings=[f"Official website could not be retrieved: {exc}"])

        links = self._ranked_links(pages[0][0], pages[0][1])
        for link in links[: self.max_pages - 1]:
            try:
                html, final_url = self.http.get_text(link)
                pages.append(
                    (validate_public_url(final_url), BeautifulSoup(html, "html.parser"), html)
                )
            except Exception as exc:
                warnings.append(f"Skipped {link}: {exc}")

        facts: list[Fact] = []
        sources: list[SourceRecord] = []
        offering_count = 0
        for index, (url, soup, _) in enumerate(pages):
            title = _page_title(soup, url)
            description = _description(soup)
            excerpt = description or _first_paragraph(soup)
            source_id = source_id_for_url(url)
            source_type = _source_type(url)
            sources.append(
                SourceRecord(
                    id=source_id,
                    title=title,
                    url=url,
                    source_type=source_type,
                    retrieved_at=datetime.now(UTC).replace(microsecond=0).isoformat(),
                    excerpt=excerpt[:700],
                    publisher=domain_for_url(url),
                )
            )
            if index == 0:
                facts.append(Fact("website", "Website", url, [source_id]))
                if excerpt:
                    facts.append(
                        Fact(
                            "official_description",
                            "Official description",
                            excerpt[:700],
                            [source_id],
                            category="overview",
                        )
                    )
            if _is_offering_page(url, title) and offering_count < 4:
                offering_count += 1
                facts.append(
                    Fact(
                        f"offering_{offering_count}",
                        "Offering",
                        title,
                        [source_id],
                        category="offering",
                    )
                )
        return EvidenceBundle(facts=facts, sources=sources, warnings=warnings, website=pages[0][0])

    @staticmethod
    def _ranked_links(base_url: str, soup: BeautifulSoup) -> list[str]:
        ranked: list[tuple[int, str]] = []
        seen: set[str] = set()
        for anchor in soup.find_all("a", href=True):
            raw = anchor.get("href", "").strip()
            if not raw or raw.startswith(("#", "mailto:", "tel:", "javascript:")):
                continue
            try:
                url = validate_public_url(urljoin(base_url, raw))
            except ValueError:
                continue
            if not same_domain(base_url, url) or url in seen:
                continue
            haystack = f"{urlparse(url).path} {anchor.get_text(' ', strip=True)}".casefold()
            score = sum(weight for term, weight in RELEVANT_TERMS.items() if term in haystack)
            if score:
                seen.add(url)
                ranked.append((score, url))
        ranked.sort(key=lambda item: (-item[0], len(item[1]), item[1]))
        return [url for _, url in ranked]


def _page_title(soup: BeautifulSoup, url: str) -> str:
    heading = soup.find("h1")
    if heading and heading.get_text(" ", strip=True):
        return " ".join(heading.get_text(" ", strip=True).split())[:160]
    if soup.title and soup.title.string:
        return " ".join(soup.title.string.split())[:160]
    return domain_for_url(url)


def _description(soup: BeautifulSoup) -> str:
    tag = soup.find("meta", attrs={"name": re.compile("^description$", re.I)})
    if not tag:
        tag = soup.find("meta", attrs={"property": "og:description"})
    return " ".join((tag.get("content", "") if tag else "").split())


def _first_paragraph(soup: BeautifulSoup) -> str:
    for tag in soup.find_all("p"):
        text = " ".join(tag.get_text(" ", strip=True).split())
        if 80 <= len(text) <= 1_200:
            return text
    return ""


def _is_offering_page(url: str, title: str) -> bool:
    haystack = f"{urlparse(url).path} {title}".casefold().replace("-", " ")
    return any(term in haystack for term in OFFERING_TERMS)


def _source_type(url: str) -> str:
    domain = domain_for_url(url)
    if any(domain == regulator or domain.endswith(f".{regulator}") for regulator in REGULATOR_DOMAINS):
        return "regulator"
    return "official"

