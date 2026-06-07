import pytest

from evidence_onepager.urls import normalize_url, same_domain, validate_public_url


def test_normalize_url_removes_tracking_and_trailing_slash():
    assert (
        normalize_url("HTTPS://Example.COM/about/?utm_source=test&b=2&a=1")
        == "https://example.com/about?a=1&b=2"
    )


@pytest.mark.parametrize(
    "url",
    [
        "http://localhost:8000",
        "http://127.0.0.1",
        "http://10.0.0.5",
        "file:///etc/passwd",
    ],
)
def test_validate_public_url_rejects_non_public_targets(url):
    with pytest.raises(ValueError):
        validate_public_url(url)


def test_same_domain_accepts_subdomains():
    assert same_domain("https://example.com", "https://investors.example.com/about")

