from __future__ import annotations

import re
from datetime import UTC, datetime
from urllib.parse import quote

from bs4 import BeautifulSoup

from ..http import HttpClient
from ..models import EvidenceBundle, Fact, SourceRecord
from ..urls import source_id_for_url, validate_public_url


class MediaWikiSource:
    def __init__(self, http: HttpClient | None = None):
        self.http = http or HttpClient()

    def collect(self, title: str | None) -> EvidenceBundle:
        if not title:
            return EvidenceBundle(warnings=["No English Wikipedia page was identified."])
        endpoint = f"https://en.wikipedia.org/api/rest_v1/page/summary/{quote(title)}"
        warnings: list[str] = []
        payload = {}
        try:
            payload = self.http.get_json(endpoint)
        except Exception as exc:
            warnings.append(f"Wikipedia summary could not be retrieved: {exc}")
        extract = " ".join(payload.get("extract", "").split())
        page_url = (
            payload.get("content_urls", {})
            .get("desktop", {})
            .get("page", f"https://en.wikipedia.org/wiki/{quote(title.replace(' ', '_'))}")
        )
        source_id = source_id_for_url(page_url)
        facts: list[Fact] = []
        if extract:
            facts.append(
                Fact(
                    "overview",
                    "Overview",
                    extract[:700],
                    [source_id],
                    category="overview",
                )
            )
            facts.extend(_summary_facts(extract, source_id))
        else:
            warnings.append("Wikipedia returned no summary text.")

        infobox_facts, infobox_warning = self._infobox_facts(title, source_id)
        facts.extend(infobox_facts)
        if infobox_warning:
            warnings.append(infobox_warning)
        if not facts:
            return EvidenceBundle(warnings=warnings)

        source = SourceRecord(
            id=source_id,
            title=payload.get("title", title),
            url=page_url,
            source_type="wikipedia",
            retrieved_at=datetime.now(UTC).replace(microsecond=0).isoformat(),
            excerpt=(
                extract[:700]
                if extract
                else "Structured fields extracted from the page infobox."
            ),
            publisher="Wikipedia",
        )
        return EvidenceBundle(
            facts=facts,
            sources=[source],
            warnings=warnings,
        )

    def _infobox_facts(
        self, title: str, source_id: str
    ) -> tuple[list[Fact], str | None]:
        try:
            payload = self.http.get_json(
                "https://en.wikipedia.org/w/api.php",
                params={
                    "action": "parse",
                    "page": title,
                    "prop": "text",
                    "format": "json",
                    "origin": "*",
                },
            )
            html = payload["parse"]["text"]["*"]
        except Exception as api_exc:
            try:
                html, _ = self.http.get_text(
                    f"https://en.wikipedia.org/api/rest_v1/page/html/{quote(title)}"
                )
            except Exception as rest_exc:
                return (
                    [],
                    "Wikipedia infobox could not be retrieved: "
                    f"action API: {api_exc}; REST HTML: {rest_exc}",
                )

        soup = BeautifulSoup(html, "html.parser")
        table = soup.select_one("table.infobox")
        if not table:
            return [], "Wikipedia page did not contain an infobox."
        facts: list[Fact] = []
        mapping = {
            "founded": ("founded", "Founded"),
            "headquarters": ("headquarters", "Headquarters"),
            "industry": ("industry", "Industry"),
            "key people": ("leadership", "Leadership"),
        }
        for row in table.select("tr"):
            header = row.find("th")
            cell = row.find("td")
            if not header or not cell:
                continue
            key = _clean_text(header).casefold().rstrip(":")
            if key not in mapping:
                continue
            value = _clean_text(cell)
            if not value:
                continue
            fact_key, label = mapping[key]
            facts.append(Fact(fact_key, label, value[:500], [source_id]))
        website_row = next(
            (
                row
                for row in table.select("tr")
                if row.find("th")
                and _clean_text(row.find("th")).casefold().rstrip(":") == "website"
            ),
            None,
        )
        if website_row:
            link = website_row.find("a", href=True)
            if link:
                try:
                    website = validate_public_url(link["href"])
                    facts.append(Fact("website", "Website", website, [source_id]))
                except ValueError:
                    pass
        return facts, None


def _clean_text(tag) -> str:
    clone = BeautifulSoup(str(tag), "html.parser")
    for unwanted in clone.select("sup, style, script, .reference, .nowraplinks"):
        unwanted.decompose()
    for br in clone.find_all("br"):
        br.replace_with("; ")
    text = clone.get_text(" ", strip=True)
    return re.sub(r"\s+", " ", text).strip(" ;")


def _summary_facts(extract: str, source_id: str) -> list[Fact]:
    facts: list[Fact] = []
    first_sentence = extract.split(".", 1)[0]
    headquarters = re.search(
        r"\bheadquartered in ([^.;]+)", first_sentence, flags=re.IGNORECASE
    )
    if headquarters:
        facts.append(
            Fact(
                "headquarters",
                "Headquarters",
                headquarters.group(1).strip(),
                [source_id],
            )
        )

    industry_terms = [
        "financial services",
        "clean energy",
        "e-commerce",
        "telecommunications",
        "pharmaceutical",
        "manufacturing",
        "technology",
        "automotive",
        "software",
        "retail",
        "energy",
    ]
    lowered = first_sentence.casefold()
    industries = [term for term in industry_terms if term in lowered]
    if industries:
        facts.append(
            Fact(
                "industry",
                "Industry",
                ", ".join(dict.fromkeys(term.title() for term in industries)),
                [source_id],
            )
        )

    founded = re.search(
        r"\bfounded (?:on [A-Za-z]+ \d{1,2}, |in )?(\d{4})\b",
        extract,
        flags=re.IGNORECASE,
    )
    if founded:
        facts.append(Fact("founded", "Founded", founded.group(1), [source_id]))
    return facts
