from evidence_onepager.sources.mediawiki import MediaWikiSource


class FakeHttp:
    def get_json(self, url, **_kwargs):
        if "rest_v1" in url:
            return {
                "title": "Acme",
                "extract": "Acme is a fictional technology company headquartered in New York.",
                "content_urls": {
                    "desktop": {"page": "https://en.wikipedia.org/wiki/Acme"}
                },
            }
        return {
            "parse": {
                "text": {
                    "*": """
                    <table class="infobox">
                      <tr><th>Founded</th><td>2001</td></tr>
                      <tr><th>Headquarters</th><td>New York</td></tr>
                      <tr><th>Industry</th><td>Software</td></tr>
                      <tr><th>Key people</th><td>Alex Example (CEO)</td></tr>
                    </table>
                    """
                }
            }
        }


def test_mediawiki_extracts_summary_and_infobox_facts():
    bundle = MediaWikiSource(FakeHttp()).collect("Acme")
    values = {fact.key: fact.value for fact in bundle.facts}
    assert (
        values["overview"]
        == "Acme is a fictional technology company headquartered in New York."
    )
    assert values["founded"] == "2001"
    assert values["headquarters"] == "New York"
    assert values["industry"] == "Software"
    assert values["leadership"] == "Alex Example (CEO)"
