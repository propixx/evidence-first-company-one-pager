from __future__ import annotations

import re
from dataclasses import dataclass
from difflib import SequenceMatcher
from typing import Protocol

from .models import Identity
from .urls import validate_public_url


COMPANY_TERMS = {
    "business",
    "company",
    "corporation",
    "enterprise",
    "firm",
    "manufacturer",
    "organization",
    "startup",
    "technology",
}


@dataclass(slots=True)
class IdentityCandidate:
    name: str
    description: str
    wikidata_id: str | None = None
    website: str | None = None
    wikipedia_title: str | None = None


class WikidataSearch(Protocol):
    def search(self, name: str) -> list[IdentityCandidate]: ...


class WebSearch(Protocol):
    def find_official_site(self, name: str) -> IdentityCandidate | None: ...


class IdentityAmbiguousError(ValueError):
    def __init__(self, name: str, candidates: list[str] | None = None):
        self.candidates = candidates or []
        detail = f" Candidates: {', '.join(self.candidates)}." if self.candidates else ""
        super().__init__(
            f'Could not resolve "{name}" to one company with confidence.{detail} '
            "Provide the official website URL."
        )


def _normalized_name(value: str) -> str:
    value = value.casefold()
    value = re.sub(r"\b(inc|incorporated|corp|corporation|company|co|ltd|limited|llc|plc)\b", "", value)
    return re.sub(r"\W+", "", value)


def candidate_score(requested: str, candidate: IdentityCandidate) -> float:
    requested_name = _normalized_name(requested)
    candidate_name = _normalized_name(candidate.name)
    similarity = SequenceMatcher(None, requested_name, candidate_name).ratio()
    description_words = set(re.findall(r"[a-z]+", candidate.description.casefold()))
    company_bonus = 0.12 if description_words & COMPANY_TERMS else 0.0
    exact_bonus = 0.12 if requested_name == candidate_name else 0.0
    return min(1.0, similarity * 0.76 + company_bonus + exact_bonus)


class IdentityResolver:
    def __init__(self, wikidata: WikidataSearch, search: WebSearch):
        self.wikidata = wikidata
        self.search = search

    def resolve(self, name: str, website: str | None = None) -> Identity:
        clean_name = name.strip()
        if not clean_name:
            raise ValueError("Company name is required.")
        if website:
            return Identity(
                requested_name=clean_name,
                resolved_name=clean_name,
                website=validate_public_url(website),
                resolution_method="supplied website",
            )

        candidates = self.wikidata.search(clean_name)
        ranked = sorted(
            ((candidate_score(clean_name, candidate), candidate) for candidate in candidates),
            key=lambda item: item[0],
            reverse=True,
        )
        if ranked:
            top_score, top = ranked[0]
            margin = top_score - ranked[1][0] if len(ranked) > 1 else top_score
            exact = _normalized_name(clean_name) == _normalized_name(top.name)
            companyish = bool(
                set(re.findall(r"[a-z]+", top.description.casefold())) & COMPANY_TERMS
            )
            if top_score >= 0.78 and (margin >= 0.05 or (exact and companyish)):
                return Identity(
                    requested_name=clean_name,
                    resolved_name=top.name,
                    website=top.website,
                    wikidata_id=top.wikidata_id,
                    wikipedia_title=top.wikipedia_title,
                    resolution_method="Wikidata",
                    candidates=[candidate.name for _, candidate in ranked[:3]],
                )

        web_candidate = self.search.find_official_site(clean_name)
        if web_candidate and candidate_score(clean_name, web_candidate) >= 0.60:
            return Identity(
                requested_name=clean_name,
                resolved_name=web_candidate.name or clean_name,
                website=web_candidate.website,
                resolution_method="web search",
                candidates=[candidate.name for _, candidate in ranked[:3]],
            )

        raise IdentityAmbiguousError(
            clean_name, [candidate.name for _, candidate in ranked[:3]]
        )

