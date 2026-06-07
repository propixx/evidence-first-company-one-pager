from evidence_onepager.models import EvidenceBundle, Fact, Identity, SourceRecord, UNVERIFIABLE
from evidence_onepager.pipeline import build_profile
from evidence_onepager.renderers import render_markdown


def test_fixture_profile_has_citations_for_every_fact(microsoft_profile):
    source_ids = {source.id for source in microsoft_profile.sources}
    assert microsoft_profile.facts
    for fact in microsoft_profile.facts:
        assert fact.source_ids
        assert set(fact.source_ids) <= source_ids


def test_missing_fields_are_explicitly_unverifiable():
    source = SourceRecord(
        "src",
        "Example",
        "https://example.com",
        "official",
        "2026-06-07T00:00:00+00:00",
        "Example evidence",
    )
    profile = build_profile(
        Identity("Example", "Example", website="https://example.com"),
        [EvidenceBundle(facts=[Fact("website", "Website", "https://example.com", ["src"])], sources=[source])],
    )
    markdown = render_markdown(profile)
    assert profile.coverage_score == 17
    assert "Overview" in profile.unsupported_fields
    assert UNVERIFIABLE in markdown


def test_fixture_integration_produces_expected_coverage(microsoft_profile):
    assert microsoft_profile.coverage_score == 100
    assert microsoft_profile.fact("leadership").confidence == 0.80
    assert "Recent news" in microsoft_profile.unsupported_fields

