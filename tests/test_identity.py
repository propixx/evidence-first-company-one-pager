import pytest

from evidence_onepager.identity import (
    IdentityAmbiguousError,
    IdentityCandidate,
    IdentityResolver,
    candidate_score,
)


class FakeWikidata:
    def __init__(self, candidates):
        self.candidates = candidates

    def search(self, _name):
        return self.candidates


class FakeSearch:
    def __init__(self, candidate=None):
        self.candidate = candidate

    def find_official_site(self, _name):
        return self.candidate


def test_company_candidate_scores_above_unrelated_item():
    company = IdentityCandidate("Apple", "American technology company", "Q312")
    fruit = IdentityCandidate("Apple", "edible fruit", "Q89")
    assert candidate_score("Apple", company) > candidate_score("Apple", fruit)


def test_supplied_website_resolves_without_search():
    resolver = IdentityResolver(FakeWikidata([]), FakeSearch())
    identity = resolver.resolve("Acme", "acme.example")
    assert identity.website == "https://acme.example/"
    assert identity.resolution_method == "supplied website"


def test_ambiguous_identity_requests_website():
    resolver = IdentityResolver(
        FakeWikidata(
            [
                IdentityCandidate("Mercury", "planet", "Q1"),
                IdentityCandidate("Mercury", "chemical element", "Q2"),
            ]
        ),
        FakeSearch(),
    )
    with pytest.raises(IdentityAmbiguousError, match="official website"):
        resolver.resolve("Mercury")

