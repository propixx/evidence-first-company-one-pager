from __future__ import annotations

from collections.abc import Iterable

from .identity import IdentityResolver
from .models import CompanyProfile, EvidenceBundle, Fact, Identity
from .scoring import consolidate_facts, deduplicate_sources
from .sources import DDGSSource, MediaWikiSource, WebsiteSource, WikidataSource


REQUIRED_FIELDS = {
    "overview": "Overview",
    "founded": "Founded",
    "headquarters": "Headquarters",
    "industry": "Industry",
    "leadership": "Leadership",
    "website": "Website",
}


class ProfileGenerator:
    def __init__(
        self,
        wikidata: WikidataSource | None = None,
        mediawiki: MediaWikiSource | None = None,
        website_source: WebsiteSource | None = None,
        search: DDGSSource | None = None,
    ):
        self.wikidata = wikidata or WikidataSource()
        self.mediawiki = mediawiki or MediaWikiSource()
        self.website_source = website_source or WebsiteSource()
        self.search = search or DDGSSource()
        self.identity_resolver = IdentityResolver(self.wikidata, self.search)

    def generate(self, name: str, website: str | None = None) -> CompanyProfile:
        identity = self.identity_resolver.resolve(name, website)
        bundles: list[EvidenceBundle] = []

        wikidata_bundle = self.wikidata.collect(identity)
        bundles.append(wikidata_bundle)
        if not identity.website and wikidata_bundle.website:
            identity.website = wikidata_bundle.website
        if not identity.wikipedia_title and wikidata_bundle.wikipedia_title:
            identity.wikipedia_title = wikidata_bundle.wikipedia_title

        bundles.append(
            self.mediawiki.collect(identity.wikipedia_title or identity.resolved_name)
        )
        official_bundle = self.website_source.collect(identity.website)
        bundles.append(official_bundle)
        if official_bundle.website:
            identity.website = official_bundle.website
        bundles.append(self.search.collect_news(identity.resolved_name))

        return build_profile(identity, bundles)


def build_profile(identity: Identity, bundles: Iterable[EvidenceBundle]) -> CompanyProfile:
    raw_facts: list[Fact] = []
    raw_sources = []
    warnings: list[str] = []
    for bundle in bundles:
        raw_facts.extend(bundle.facts)
        raw_sources.extend(bundle.sources)
        warnings.extend(bundle.warnings)

    sources = deduplicate_sources(raw_sources)
    facts = consolidate_facts(raw_facts, sources)
    present = {fact.key for fact in facts}
    if "official_description" in present:
        present.add("overview")
    unsupported = [label for key, label in REQUIRED_FIELDS.items() if key not in present]
    supported_count = len(REQUIRED_FIELDS) - len(unsupported)
    coverage = round(supported_count / len(REQUIRED_FIELDS) * 100)
    if not any(fact.category == "offering" for fact in facts):
        unsupported.append("Offerings")
    if not any(fact.category == "news" for fact in facts):
        unsupported.append("Recent news")

    return CompanyProfile(
        input_name=identity.requested_name,
        resolved_name=identity.resolved_name,
        website=identity.website,
        facts=sorted(facts, key=_fact_sort_key),
        sources=sources,
        unsupported_fields=unsupported,
        warnings=list(dict.fromkeys(warnings)),
        coverage_score=coverage,
    )


def generate_company_profile(name: str, website: str | None = None) -> CompanyProfile:
    """Generate a cited profile using only deterministic public-source adapters."""
    return ProfileGenerator().generate(name, website)


def _fact_sort_key(fact: Fact) -> tuple[int, str]:
    category_order = {"overview": 0, "core": 1, "offering": 2, "news": 3}
    key_order = {
        "founded": 0,
        "headquarters": 1,
        "industry": 2,
        "leadership": 3,
        "website": 4,
    }
    return (category_order.get(fact.category, 9) * 10 + key_order.get(fact.key, 9), fact.key)
