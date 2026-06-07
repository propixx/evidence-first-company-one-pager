from __future__ import annotations

import re
from collections import defaultdict

from .models import Fact, SourceRecord
from .urls import domain_for_url


BASE_SOURCE_SCORES = {
    "regulator": 0.95,
    "official": 0.90,
    "wikidata": 0.80,
    "wikipedia": 0.70,
    "news_search": 0.40,
    "search_snippet": 0.40,
}


def normalize_value(value: str) -> str:
    return re.sub(r"\W+", " ", value.casefold()).strip()


def source_score(source: SourceRecord) -> float:
    return BASE_SOURCE_SCORES.get(source.source_type, 0.30)


def independence_key(source: SourceRecord) -> str:
    if source.source_type in {"wikidata", "wikipedia"}:
        return source.source_type
    return domain_for_url(source.url)


def confidence_for_sources(source_ids: list[str], sources: dict[str, SourceRecord]) -> float:
    available = [sources[source_id] for source_id in source_ids if source_id in sources]
    if not available:
        return 0.0
    confidence = max(source_score(source) for source in available)
    independent = {independence_key(source) for source in available}
    if len(independent) > 1:
        confidence += 0.05
    return round(min(confidence, 1.0), 2)


def deduplicate_sources(sources: list[SourceRecord]) -> list[SourceRecord]:
    deduped: dict[str, SourceRecord] = {}
    for source in sources:
        current = deduped.get(source.id)
        if current is None:
            deduped[source.id] = source
            continue
        if len(source.excerpt) > len(current.excerpt):
            current.excerpt = source.excerpt
        if not current.publisher and source.publisher:
            current.publisher = source.publisher
    return list(deduped.values())


def consolidate_facts(raw_facts: list[Fact], sources: list[SourceRecord]) -> list[Fact]:
    source_map = {source.id: source for source in sources}
    grouped: dict[str, list[Fact]] = defaultdict(list)
    for fact in raw_facts:
        if fact.value.strip() and fact.source_ids:
            grouped[fact.key].append(fact)

    consolidated: list[Fact] = []
    for key, candidates in grouped.items():
        value_groups: dict[str, list[Fact]] = defaultdict(list)
        for candidate in candidates:
            value_groups[normalize_value(candidate.value)].append(candidate)

        ranked: list[tuple[float, int, str, list[Fact], list[str]]] = []
        for normalized, matches in value_groups.items():
            ids = list(dict.fromkeys(source_id for fact in matches for source_id in fact.source_ids))
            ranked.append(
                (
                    confidence_for_sources(ids, source_map),
                    len(ids),
                    normalized,
                    matches,
                    ids,
                )
            )
        ranked.sort(key=lambda item: (item[0], item[1], item[2]), reverse=True)
        confidence, _, _, winners, winning_source_ids = ranked[0]
        first = winners[0]
        conflicts = [group[3][0].value for group in ranked[1:]]
        status = "conflict" if conflicts else ("verified" if confidence >= 0.80 else "supported")
        all_source_ids = list(
            dict.fromkeys(source_id for group in ranked for source_id in group[4])
        )
        consolidated.append(
            Fact(
                key=key,
                label=first.label,
                value=first.value,
                source_ids=all_source_ids if conflicts else winning_source_ids,
                confidence=confidence,
                status=status,
                conflict_values=conflicts,
                category=first.category,
            )
        )
    return consolidated

