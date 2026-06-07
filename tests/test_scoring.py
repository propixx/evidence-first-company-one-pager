from evidence_onepager.models import Fact, SourceRecord
from evidence_onepager.scoring import (
    confidence_for_sources,
    consolidate_facts,
    deduplicate_sources,
)


def source(source_id, url, source_type, excerpt="evidence"):
    return SourceRecord(
        source_id,
        source_id,
        url,
        source_type,
        "2026-06-07T00:00:00+00:00",
        excerpt,
    )


def test_independent_agreement_adds_five_points():
    sources = {
        "official": source("official", "https://acme.example/about", "official"),
        "wiki": source("wiki", "https://en.wikipedia.org/wiki/Acme", "wikipedia"),
    }
    assert confidence_for_sources(["official", "wiki"], sources) == 0.95


def test_duplicate_sources_keep_longest_excerpt():
    short = source("same", "https://example.com", "official", "short")
    long = source("same", "https://example.com", "official", "a much longer excerpt")
    result = deduplicate_sources([short, long])
    assert len(result) == 1
    assert result[0].excerpt == "a much longer excerpt"


def test_conflict_prefers_stronger_source_and_flags_alternative():
    official = source("official", "https://acme.example/about", "official")
    wiki = source("wiki", "https://en.wikipedia.org/wiki/Acme", "wikipedia")
    facts = [
        Fact("founded", "Founded", "2001", ["official"]),
        Fact("founded", "Founded", "2002", ["wiki"]),
    ]
    result = consolidate_facts(facts, [official, wiki])[0]
    assert result.value == "2001"
    assert result.status == "conflict"
    assert result.conflict_values == ["2002"]

